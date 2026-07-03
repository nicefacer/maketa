from typing import Dict, Optional, List
from datetime import time, datetime, timedelta
import random
import uuid
import json
import aiosmtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import httpx
from app.core.config import settings
from app.services.compliance_service import ComplianceManager


class EmailThrottler:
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

    def get_next_send_time(self) -> datetime:
        now = datetime.now()
        if not self._is_in_sending_window(now):
            tomorrow = now + timedelta(days=1)
            return datetime.combine(tomorrow, self.window_start)
        base_interval = 3600 / self.emails_per_hour
        randomization = base_interval * 0.2
        interval = base_interval + random.uniform(-randomization, randomization)
        return now + timedelta(seconds=interval)

    def _is_in_sending_window(self, dt: datetime) -> bool:
        current_time = dt.time()
        if self.window_start <= self.window_end:
            return self.window_start <= current_time <= self.window_end
        return current_time >= self.window_start or current_time <= self.window_end


class EmailSender:
    def __init__(self, smtp_config: Dict = None):
        self.smtp_host = (smtp_config or {}).get('host', settings.SMTP_HOST)
        self.smtp_port = (smtp_config or {}).get('port', settings.SMTP_PORT)
        self.smtp_user = (smtp_config or {}).get('user', settings.SMTP_USER)
        self.smtp_password = (smtp_config or {}).get('password', settings.SMTP_PASSWORD)

    async def send_email(self, to_email: str, subject: str, body: str,
                          lead_id: uuid.UUID, project: dict = None) -> bool:
        """Send email with tracking, compliance footer, and fallback providers"""
        # Check suppression
        if await ComplianceManager.is_suppressed(to_email):
            print(f"[email] Suppressed email skipped: {to_email}")
            return False

        # Build tracked email with footer
        api_url = settings.API_URL
        tracking_pixel = f'<img src="{api_url}/track/open/{lead_id}" width="1" height="1" alt="" />'
        unsubscribe_url = f"{api_url}/unsubscribe/{lead_id}"
        footer = await ComplianceManager.get_compliance_footer(project or {}, unsubscribe_url)
        tracked_body = body + "<br>" + tracking_pixel + footer

        # Try primary SMTP
        if self.smtp_host and self.smtp_user:
            try:
                success = await self._send_via_smtp(to_email, subject, tracked_body)
                if success:
                    await self._log_email_sent(lead_id, "smtp", subject, body, project)
                    return True
            except Exception as e:
                print(f"[email] Primary SMTP failed: {e}")

        # Try Mailjet
        if settings.MAILJET_API_KEY and settings.MAILJET_SECRET_KEY:
            try:
                success = await self._send_via_mailjet(to_email, subject, tracked_body)
                if success:
                    await self._log_email_sent(lead_id, "mailjet", subject, body, project)
                    return True
            except Exception as e:
                print(f"[email] Mailjet failed: {e}")

        # Try SMTP2GO
        if settings.SMTP2GO_API_KEY:
            try:
                success = await self._send_via_smtp2go(to_email, subject, tracked_body)
                if success:
                    await self._log_email_sent(lead_id, "smtp2go", subject, body, project)
                    return True
            except Exception as e:
                print(f"[email] SMTP2GO failed: {e}")

        return False

    async def _send_via_smtp(self, to_email: str, subject: str, body: str) -> bool:
        message = MIMEMultipart('alternative')
        message['From'] = self.smtp_user
        message['To'] = to_email
        message['Subject'] = subject
        html_part = MIMEText(body, 'html')
        message.attach(html_part)
        await aiosmtplib.send(
            message, hostname=self.smtp_host, port=self.smtp_port,
            username=self.smtp_user, password=self.smtp_password, use_tls=True
        )
        return True

    async def _send_via_mailjet(self, to_email: str, subject: str, body: str) -> bool:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                "https://api.mailjet.com/v3.1/send",
                auth=(settings.MAILJET_API_KEY, settings.MAILJET_SECRET_KEY),
                json={
                    "Messages": [{
                        "From": {"Email": self.smtp_user or settings.MAILJET_API_KEY, "Name": "Outreach"},
                        "To": [{"Email": to_email}],
                        "Subject": subject,
                        "HTMLPart": body,
                    }]
                },
                timeout=30
            )
            return resp.status_code == 200

    async def _send_via_smtp2go(self, to_email: str, subject: str, body: str) -> bool:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                "https://api.smtp2go.com/v3/email/send",
                json={
                    "api_key": settings.SMTP2GO_API_KEY,
                    "to": [to_email],
                    "sender": self.smtp_user or "outreach@example.com",
                    "subject": subject,
                    "html_body": body,
                },
                timeout=30
            )
            return resp.status_code == 200

    async def _log_email_sent(self, lead_id: uuid.UUID, provider: str,
                               subject: str, body: str, project: dict = None):
        from app.core.database import db
        lead = await db.fetchrow("SELECT * FROM leads WHERE id = $1", lead_id)
        if not lead:
            return
        await db.execute(
            """INSERT INTO email_logs (lead_id, project_id, source_type, source_url,
                                       email_number, subject, body, sent_at)
               VALUES ($1, $2, $3, $4, $5, $6, $7, $8)""",
            lead_id, lead['project_id'], provider, lead['source_url'],
            lead['next_email_number'], subject, body, datetime.utcnow()
        )
        await db.execute(
            "UPDATE leads SET last_email_sent = NOW() WHERE id = $1",
            lead_id
        )


class BounceMonitor:
    def __init__(self, threshold: float = 5.0):
        self.threshold = threshold

    async def check_bounce_rate(self, project_id: uuid.UUID) -> bool:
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
            await db.execute(
                "UPDATE projects SET status = 'paused' WHERE id = $1",
                project_id
            )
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
