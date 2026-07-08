"""
Inbound reply detection via IMAP.

Polls the configured mailbox for unseen messages, matches the sender against
known leads, records the reply, marks the originating email as replied, and moves
the lead out of the automated sequence into the manual follow-up queue (status
'replied'). This is what feeds the Reply Manager and stops the drip on responders.
"""
import email
import imaplib
import re
from email.header import decode_header
from typing import Optional

from app.core.config import settings
from app.core.database import db


def _decode(value: Optional[str]) -> str:
    if not value:
        return ""
    parts = decode_header(value)
    out = ""
    for text, enc in parts:
        if isinstance(text, bytes):
            out += text.decode(enc or "utf-8", errors="ignore")
        else:
            out += text
    return out


def _extract_address(from_header: str) -> str:
    match = re.search(r'[\w.+-]+@[\w.-]+\.\w+', from_header or "")
    return match.group(0).lower() if match else ""


def _plain_body(msg) -> str:
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                try:
                    return part.get_payload(decode=True).decode(errors="ignore")
                except Exception:
                    continue
        return ""
    try:
        return msg.get_payload(decode=True).decode(errors="ignore")
    except Exception:
        return msg.get_payload() or ""


def _fetch_unseen():
    """Synchronously pull unseen messages. Returns list of (from_addr, subject, body)."""
    if not (settings.IMAP_HOST and settings.IMAP_USER and settings.IMAP_PASSWORD):
        return []

    messages = []
    conn = imaplib.IMAP4_SSL(settings.IMAP_HOST, settings.IMAP_PORT)
    try:
        conn.login(settings.IMAP_USER, settings.IMAP_PASSWORD)
        conn.select("INBOX")
        status, data = conn.search(None, "UNSEEN")
        if status != "OK":
            return []
        for num in data[0].split():
            status, msg_data = conn.fetch(num, "(RFC822)")
            if status != "OK":
                continue
            msg = email.message_from_bytes(msg_data[0][1])
            from_addr = _extract_address(_decode(msg.get("From")))
            subject = _decode(msg.get("Subject"))
            body = _plain_body(msg)
            if from_addr:
                messages.append((from_addr, subject, body))
            conn.store(num, "+FLAGS", "\\Seen")
    finally:
        try:
            conn.logout()
        except Exception:
            pass
    return messages


async def poll_inbox_for_replies() -> dict:
    if not settings.IMAP_HOST:
        return {"skipped": "IMAP not configured"}

    try:
        messages = _fetch_unseen()
    except Exception as e:
        await db.execute(
            """INSERT INTO error_logs (error_type, error_message, severity, context)
               VALUES ($1, $2, $3, $4)""",
            "imap_poll_failed", str(e), "medium", {}
        )
        return {"error": str(e)}

    recorded = 0
    for from_addr, subject, body in messages:
        lead = await db.fetchrow(
            """SELECT id, project_id, status FROM leads
               WHERE lower(email) = $1
               ORDER BY last_email_sent DESC NULLS LAST
               LIMIT 1""",
            from_addr
        )
        if not lead:
            continue

        original = await db.fetchrow(
            "SELECT id FROM email_logs WHERE lead_id = $1 ORDER BY sent_at DESC LIMIT 1",
            lead['id']
        )

        content = (f"Subject: {subject}\n\n{body}").strip()[:8000]
        await db.execute(
            """INSERT INTO replies (lead_id, project_id, original_email_id, reply_content)
               VALUES ($1, $2, $3, $4)""",
            lead['id'], lead['project_id'],
            original['id'] if original else None,
            content
        )
        if original:
            await db.execute(
                "UPDATE email_logs SET replied = true, replied_at = NOW() WHERE id = $1",
                original['id']
            )
        # Stop the automated sequence — hand off to manual follow-up
        if lead['status'] not in ('converted', 'unsubscribed'):
            await db.execute("UPDATE leads SET status = 'replied' WHERE id = $1", lead['id'])
        recorded += 1

    return {"messages": len(messages), "replies_recorded": recorded}
