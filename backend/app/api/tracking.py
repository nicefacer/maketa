"""
Tracking, unsubscribe, and webhook endpoints
"""
from fastapi import APIRouter, HTTPException, Request, Depends
from fastapi.responses import Response, RedirectResponse, HTMLResponse
from typing import Dict
from urllib.parse import unquote
import uuid
from app.core.database import db
from app.core.config import settings
from app.services.compliance_service import ComplianceManager
from app.api.auth import get_current_user

router = APIRouter(tags=["tracking"])


def _verify_webhook(request: Request):
    """If a WEBHOOK_SECRET is configured, require it on inbound provider webhooks."""
    if not settings.WEBHOOK_SECRET:
        return
    provided = request.query_params.get("secret") or request.headers.get("X-Webhook-Secret")
    if provided != settings.WEBHOOK_SECRET:
        raise HTTPException(status_code=401, detail="Invalid webhook secret")


@router.get("/track/open/{lead_id}")
async def track_open(lead_id: uuid.UUID):
    """Tracking pixel - marks the lead's most recent email as opened."""
    try:
        await db.execute(
            """UPDATE email_logs SET opened = true, opened_at = NOW()
               WHERE id = (
                   SELECT id FROM email_logs WHERE lead_id = $1 AND opened = false
                   ORDER BY sent_at DESC LIMIT 1
               )""",
            lead_id
        )
    except Exception:
        pass
    gif = b'\x47\x49\x46\x38\x39\x61\x01\x00\x01\x00\x80\x00\x00\xff\xff\xff\x00\x00\x00\x21\xf9\x04\x00\x00\x00\x00\x00\x2c\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02\x44\x01\x00\x3b'
    return Response(content=gif, media_type="image/gif")


@router.get("/track/click/{lead_id}")
async def track_click(lead_id: uuid.UUID, u: str = ""):
    """Record a link click on the lead's most recent email, then redirect."""
    target = unquote(u) if u else None
    if not target or not target.startswith(("http://", "https://")):
        target = "https://example.com"
    try:
        await db.execute(
            """UPDATE email_logs SET clicked = true, clicked_at = NOW(), clicked_link = $2
               WHERE id = (
                   SELECT id FROM email_logs WHERE lead_id = $1
                   ORDER BY sent_at DESC LIMIT 1
               )""",
            lead_id, target
        )
    except Exception:
        pass
    return RedirectResponse(url=target, status_code=302)


@router.get("/unsubscribe/{lead_id}")
async def unsubscribe_page(lead_id: uuid.UUID):
    """One-click unsubscribe page"""
    from fastapi.responses import HTMLResponse
    try:
        lead = await db.fetchrow("SELECT name, email FROM leads WHERE id = $1", lead_id)
        if lead:
            await ComplianceManager.unsubscribe_lead(lead_id, reason="one_click_unsubscribe")
            await db.execute(
                """UPDATE email_logs SET unsubscribed = true, unsubscribed_at = NOW()
                   WHERE lead_id = $1 AND unsubscribed = false""",
                lead_id
            )
    except Exception:
        pass
    html = f"""
    <!DOCTYPE html>
    <html>
    <head><title>Unsubscribed</title>
    <style>body{{font-family:sans-serif;display:flex;justify-content:center;align-items:center;height:100vh;margin:0;background:#f5f5f5}}
    .card{{background:#fff;padding:40px;border-radius:12px;box-shadow:0 2px 10px rgba(0,0,0,0.1);text-align:center;max-width:400px}}
    h1{{color:#333}}p{{color:#666}}</style></head>
    <body><div class="card"><h1>✅ Unsubscribed</h1>
    <p>You have been unsubscribed from all future emails.</p></div></body>
    </html>
    """
    return HTMLResponse(content=html)


@router.post("/webhooks/bounce")
async def handle_bounce(request: Request):
    """Handle bounce notification from email provider"""
    _verify_webhook(request)
    try:
        data = await request.json()
        email = data.get("email", data.get("bounce", {}).get("email", ""))
        reason = data.get("reason", data.get("bounce", {}).get("reason", "unknown"))

        if email:
            lead = await db.fetchrow("SELECT id FROM leads WHERE email = $1", email)
            if lead:
                await db.execute(
                    """UPDATE email_logs SET bounced = true, bounced_at = NOW(), bounce_reason = $1
                       WHERE lead_id = $2 AND bounced = false""",
                    reason, lead['id']
                )
                await db.execute(
                    "UPDATE leads SET status = 'bounced', next_email_number = 99 WHERE id = $1",
                    lead['id']
                )
                await ComplianceManager.add_to_suppression_list(email, f"bounced: {reason}")
        return {"status": "ok"}
    except Exception as e:
        print(f"[webhook] Bounce error: {e}")
        return {"status": "error"}


@router.post("/webhooks/purchase")
async def handle_purchase(request: Request):
    """Mark a lead converted when a purchase webhook (e.g. Whop) fires.

    Stops the sequence and records revenue attribution. Accepts either a flat
    {"email": ...} body or a nested provider payload.
    """
    _verify_webhook(request)
    try:
        data = await request.json()
        email = (
            data.get("email")
            or data.get("customer", {}).get("email")
            or data.get("data", {}).get("email")
            or ""
        ).strip().lower()
        if not email:
            return {"status": "ignored", "reason": "no email"}

        lead = await db.fetchrow("SELECT id FROM leads WHERE lower(email) = $1 ORDER BY created_at DESC LIMIT 1", email)
        if lead:
            await db.execute(
                "UPDATE leads SET status = 'converted', converted_at = NOW() WHERE id = $1",
                lead['id']
            )
        return {"status": "ok", "matched": bool(lead)}
    except Exception as e:
        print(f"[webhook] Purchase error: {e}")
        return {"status": "error"}


@router.get("/api/projects/{project_id}/email-logs", dependencies=[Depends(get_current_user)])
async def get_email_logs(project_id: uuid.UUID, limit: int = 100, offset: int = 0):
    """Get email logs for a project"""
    rows = await db.fetch(
        """SELECT el.*, l.name as lead_name, l.email as lead_email
           FROM email_logs el
           JOIN leads l ON el.lead_id = l.id
           WHERE el.project_id = $1
           ORDER BY el.sent_at DESC
           LIMIT $2 OFFSET $3""",
        project_id, limit, offset
    )
    return [dict(r) for r in rows]


@router.get("/api/projects/{project_id}/error-logs", dependencies=[Depends(get_current_user)])
async def get_error_logs(project_id: uuid.UUID, severity: str = None, limit: int = 100):
    """Get error logs for a project"""
    if severity:
        rows = await db.fetch(
            """SELECT * FROM error_logs
               WHERE context->>'project_id' = $1 AND severity = $2
               ORDER BY occurred_at DESC LIMIT $3""",
            str(project_id), severity, limit
        )
    else:
        rows = await db.fetch(
            """SELECT * FROM error_logs
               WHERE context->>'project_id' = $1
               ORDER BY occurred_at DESC LIMIT $2""",
            str(project_id), limit
        )
    return [dict(r) for r in rows]


@router.get("/api/suppression-list", dependencies=[Depends(get_current_user)])
async def get_suppression_list():
    """Get global suppression list"""
    rows = await db.fetch("SELECT * FROM suppression_list ORDER BY added_at DESC")
    return [dict(r) for r in rows]


@router.put("/api/error-logs/{error_id}/resolve", dependencies=[Depends(get_current_user)])
async def resolve_error(error_id: uuid.UUID, request: Request):
    """Mark an error log resolved (used by the Error Log viewer)."""
    body = {}
    try:
        body = await request.json()
    except Exception:
        pass
    from app.services.error_service import ErrorHandler
    await ErrorHandler().resolve_error(error_id, body.get("resolution_notes", ""))
    return {"status": "resolved"}
