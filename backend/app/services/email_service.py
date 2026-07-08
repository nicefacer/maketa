from typing import Dict, Optional
from datetime import time, datetime, timedelta
import re
import random
import uuid
import html as html_lib
import aiosmtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from urllib.parse import quote
import httpx
from app.core.config import settings
from app.services.compliance_service import ComplianceManager


# Delay (in days from the previous email) before each follow-up in the sequence.
# Email 1 goes out immediately; 2 after 3 days, etc. Matches the 6-email spec.
SEQUENCE_DELAYS_DAYS = {1: 0, 2: 3, 3: 6, 4: 10, 5: 14, 6: 21}
MAX_SEQUENCE_EMAIL = 6


class EmailThrottler:
    """Spreads a project's daily volume evenly across its sending window."""

    def __init__(self, daily_volume: int, window_start: time, window_end: time):
        self.daily_volume = daily_volume
        self.window_start = window_start
        self.window_end = window_end
        self.window_duration = self._calculate_window_duration()
        self.emails_per_hour = daily_volume / self.window_duration if self.window_duration > 0 else daily_volume

    def _calculate_window_duration(self) -> float:
        start = datetime.combine(datetime.today(), self.window_start)
        end = datetime.combine(datetime.today(), self.window_end)
        if end < start:
            end += timedelta(days=1)
        return (end - start).total_seconds() / 3600

    def is_in_sending_window(self, dt: datetime = None) -> bool:
        current_time = (dt or datetime.now()).time()
        if self.window_start <= self.window_end:
            return self.window_start <= current_time <= self.window_end
        return current_time >= self.window_start or current_time <= self.window_end

    def batch_size_for_interval(self, interval_minutes: int) -> int:
        """How many emails to send in one scheduler tick to stay on pace."""
        per_minute = self.emails_per_hour / 60.0
        return max(1, round(per_minute * interval_minutes))


def _html_to_text(html: str) -> str:
    """Cheap HTML -> plain text for the multipart alternative part."""
    text = re.sub(r"<br\s*/?>", "\n", html, flags=re.I)
    text = re.sub(r"</p>", "\n\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    return html_lib.unescape(text).strip()


class EmailSender:
    def __init__(self, smtp_config: Dict = None):
        self.smtp_host = (smtp_config or {}).get('host', settings.SMTP_HOST)
        self.smtp_port = (smtp_config or {}).get('port', settings.SMTP_PORT)
        self.smtp_user = (smtp_config or {}).get('user', settings.SMTP_USER)
        self.smtp_password = (smtp_config or {}).get('password', settings.SMTP_PASSWORD)

    def _rewrite_links_for_tracking(self, body: str, lead_id: uuid.UUID) -> str:
        """Route every http(s) link through the click-tracking redirect."""
        api_url = settings.API_URL.rstrip("/")

        def repl(match):
            quote_char = match.group(1)
            url = match.group(2)
            if "/track/click/" in url or "/unsubscribe/" in url:
                return match.group(0)
            tracked = f"{api_url}/track/click/{lead_id}?u={quote(url, safe='')}"
            return f"href={quote_char}{tracked}{quote_char}"

        return re.sub(r'href=(["\'])(https?://[^"\']+)\1', repl, body)

    async def send_email(self, to_email: str, subject: str, body: str,
                         lead_id: uuid.UUID, project: dict = None,
                         email_number: int = None) -> bool:
        """Send one email with click/open tracking, compliant footer and fallbacks."""
        project = project or {}

        # Never email a suppressed address
        if await ComplianceManager.is_suppressed(to_email):
            print(f"[email] Suppressed email skipped: {to_email}")
            return False

        # CAN-SPAM requires a real physical postal address — refuse rather than fabricate one
        if not (project.get("physical_address") or "").strip():
            await self._log_block(project, "missing_physical_address",
                                  f"Send blocked: project '{project.get('name')}' has no physical_address")
            print("[email] Blocked send: project has no physical_address (CAN-SPAM)")
            return False

        api_url = settings.API_URL.rstrip("/")
        unsubscribe_url = f"{api_url}/unsubscribe/{lead_id}"
        tracking_pixel = f'<img src="{api_url}/track/open/{lead_id}" width="1" height="1" alt="" />'
        footer = await ComplianceManager.get_compliance_footer(project, unsubscribe_url)

        html_body = self._rewrite_links_for_tracking(body, lead_id)
        html_body = html_body + "<br>" + tracking_pixel + footer
        text_body = _html_to_text(body) + f"\n\n---\nUnsubscribe: {unsubscribe_url}"

        headers = {
            "List-Unsubscribe": f"<{unsubscribe_url}>",
            "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
        }

        providers = [
            ("smtp", self.smtp_host and self.smtp_user, self._send_via_smtp),
            ("mailjet", settings.MAILJET_API_KEY and settings.MAILJET_SECRET_KEY, self._send_via_mailjet),
            ("smtp2go", bool(settings.SMTP2GO_API_KEY), self._send_via_smtp2go),
        ]

        for name, enabled, fn in providers:
            if not enabled:
                continue
            try:
                ok = await fn(to_email, subject, html_body, text_body, headers)
                if ok:
                    await self._log_email_sent(lead_id, name, subject, body, email_number)
                    return True
            except Exception as e:
                print(f"[email] {name} failed: {e}")

        return False

    async def _send_via_smtp(self, to_email, subject, html_body, text_body, headers) -> bool:
        message = MIMEMultipart('alternative')
        message['From'] = f"{settings.SMTP_FROM_NAME} <{self.smtp_user}>"
        message['To'] = to_email
        message['Subject'] = subject
        for k, v in headers.items():
            message[k] = v
        message.attach(MIMEText(text_body, 'plain'))
        message.attach(MIMEText(html_body, 'html'))
        await aiosmtplib.send(
            message, hostname=self.smtp_host, port=self.smtp_port,
            username=self.smtp_user, password=self.smtp_password, start_tls=True
        )
        return True

    async def _send_via_mailjet(self, to_email, subject, html_body, text_body, headers) -> bool:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                "https://api.mailjet.com/v3.1/send",
                auth=(settings.MAILJET_API_KEY, settings.MAILJET_SECRET_KEY),
                json={"Messages": [{
                    "From": {"Email": self.smtp_user, "Name": settings.SMTP_FROM_NAME},
                    "To": [{"Email": to_email}],
                    "Subject": subject,
                    "TextPart": text_body,
                    "HTMLPart": html_body,
                    "Headers": headers,
                }]},
                timeout=30
            )
            return resp.status_code == 200

    async def _send_via_smtp2go(self, to_email, subject, html_body, text_body, headers) -> bool:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                "https://api.smtp2go.com/v3/email/send",
                json={
                    "api_key": settings.SMTP2GO_API_KEY,
                    "to": [to_email],
                    "sender": self.smtp_user,
                    "subject": subject,
                    "text_body": text_body,
                    "html_body": html_body,
                    "custom_headers": [{"header": k, "value": v} for k, v in headers.items()],
                },
                timeout=30
            )
            return resp.status_code == 200

    async def _log_email_sent(self, lead_id: uuid.UUID, provider: str,
                              subject: str, body: str, email_number: int = None):
        from app.core.database import db
        lead = await db.fetchrow("SELECT * FROM leads WHERE id = $1", lead_id)
        if not lead:
            return
        number = email_number if email_number is not None else lead['next_email_number']
        await db.execute(
            """INSERT INTO email_logs (lead_id, project_id, source_type, provider, source_url,
                                       email_number, subject, body, sent_at)
               VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)""",
            lead_id, lead['project_id'], lead['source_type'], provider, lead['source_url'],
            number, subject, body, datetime.utcnow()
        )
        await db.execute("UPDATE leads SET last_email_sent = NOW() WHERE id = $1", lead_id)

    async def _log_block(self, project: dict, error_type: str, message: str):
        from app.core.database import db
        try:
            await db.execute(
                """INSERT INTO error_logs (error_type, error_message, severity, context)
                   VALUES ($1, $2, $3, $4)""",
                error_type, message, "high",
                {"project_id": str(project.get("id", ""))}
            )
        except Exception:
            pass


class BounceMonitor:
    def __init__(self, threshold: float = None):
        self.threshold = threshold if threshold is not None else settings.BOUNCE_THRESHOLD

    async def check_bounce_rate(self, project_id: uuid.UUID) -> bool:
        """Returns True if healthy; auto-pauses the project and returns False if not."""
        from app.core.database import db
        row = await db.fetchrow(
            """SELECT COUNT(*) as total,
                      SUM(CASE WHEN bounced THEN 1 ELSE 0 END) as bounces
               FROM email_logs WHERE project_id = $1""",
            project_id
        )
        if not row or row['total'] == 0:
            return True
        bounce_rate = (row['bounces'] / row['total']) * 100
        if bounce_rate >= self.threshold:
            await db.execute("UPDATE projects SET status = 'paused' WHERE id = $1", project_id)
            await db.execute(
                """INSERT INTO error_logs (error_type, error_message, severity, context)
                   VALUES ($1, $2, $3, $4)""",
                "bounce_rate_exceeded",
                f"Project {project_id} auto-paused: bounce rate {bounce_rate:.1f}% exceeds {self.threshold}%",
                "high",
                {"project_id": str(project_id), "bounce_rate": bounce_rate}
            )
            return False
        return True
