"""
Tracking, unsubscribe, and webhook endpoints
"""
from fastapi import APIRouter, HTTPException, Request
from typing import Dict
import uuid
from app.core.database import db
from app.services.compliance_service import ComplianceManager

router = APIRouter(tags=["tracking"])


@router.get("/track/open/{lead_id}")
async def track_open(lead_id: uuid.UUID):
    """Tracking pixel - 1x1 transparent GIF"""
    from app.services.lead_service import LeadService
    try:
        lead = await db.fetchrow("SELECT project_id FROM leads WHERE id = $1", lead_id)
        if lead:
            await db.execute(
                """UPDATE email_logs SET opened = true, opened_at = NOW()
                   WHERE lead_id = $1 AND opened = false""",
                lead_id
            )
    except Exception:
        pass
    # Return 1x1 transparent GIF
    gif = b'\x47\x49\x46\x38\x39\x61\x01\x00\x01\x00\x80\x00\x00\xff\xff\xff\x00\x00\x00\x21\xf9\x04\x00\x00\x00\x00\x00\x2c\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02\x44\x01\x00\x3b'
    from fastapi.responses import Response
    return Response(content=gif, media_type="image/gif")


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


@router.post("/webhooks/click")
async def handle_click(request: Request):
    """Handle link click tracking"""
    try:
        data = await request.json()
        lead_id = data.get("lead_id")
        link = data.get("link", "")
        if lead_id:
            await db.execute(
                """UPDATE email_logs SET clicked = true, clicked_at = NOW(), clicked_link = $1
                   WHERE lead_id = $2 AND clicked = false""",
                link, uuid.UUID(lead_id)
            )
        return {"status": "ok"}
    except Exception as e:
        print(f"[webhook] Click error: {e}")
        return {"status": "error"}


@router.get("/api/projects/{project_id}/email-logs")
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


@router.get("/api/projects/{project_id}/error-logs")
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


@router.get("/api/suppression-list")
async def get_suppression_list():
    """Get global suppression list"""
    rows = await db.fetch("SELECT * FROM suppression_list ORDER BY added_at DESC")
    return [dict(r) for r in rows]
