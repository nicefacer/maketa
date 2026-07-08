from typing import List, Dict, Optional
import uuid
from app.core.database import db


class ComplianceManager:
    @staticmethod
    async def unsubscribe_lead(lead_id: uuid.UUID, reason: str = "user_request"):
        """Unsubscribe lead globally from all projects"""
        lead = await db.fetchrow("SELECT * FROM leads WHERE id = $1", lead_id)
        if not lead:
            return None

        await db.execute(
            "UPDATE leads SET status = 'unsubscribed' WHERE id = $1",
            lead_id
        )
        await ComplianceManager.add_to_suppression_list(lead['email'], reason)
        await db.execute(
            """INSERT INTO error_logs (error_type, error_message, severity, context)
               VALUES ($1, $2, $3, $4)""",
            "unsubscribe",
            f"Lead {lead_id} unsubscribed: {reason}",
            "low",
            {"lead_id": str(lead_id), "email": lead['email']}
        )
        return lead

    @staticmethod
    async def add_to_suppression_list(email: str, reason: str):
        await db.execute(
            "INSERT INTO suppression_list (email, reason, added_at) VALUES ($1, $2, NOW()) ON CONFLICT (email) DO UPDATE SET reason = $2, added_at = NOW()",
            email, reason
        )

    @staticmethod
    async def is_suppressed(email: str) -> bool:
        result = await db.fetchrow("SELECT 1 FROM suppression_list WHERE email = $1", email)
        return result is not None

    @staticmethod
    async def export_suppression_list() -> List[Dict]:
        rows = await db.fetch("SELECT * FROM suppression_list ORDER BY added_at DESC")
        return [dict(row) for row in rows]

    @staticmethod
    async def get_compliance_footer(project: dict, unsubscribe_url: str) -> str:
        """CAN-SPAM compliant footer using the project's real physical address.

        Callers must not invoke this without a physical address — EmailSender
        blocks sends when it is missing rather than shipping a fake one.
        """
        business_name = project.get('name', 'Our Business')
        address = (project.get('physical_address') or '').strip()

        footer = f"""
        <br><br>
        <hr style="border:none;border-top:1px solid #ccc;margin:20px 0">
        <table cellpadding="0" cellspacing="0" border="0" style="font-size:12px;color:#888;font-family:sans-serif">
          <tr><td style="padding-bottom:8px">
            <strong>{business_name}</strong>
          </td></tr>
          <tr><td style="padding-bottom:4px">
            {address}
          </td></tr>
          <tr><td>
            You are receiving this because you were identified as a potential fit.
            <a href="{unsubscribe_url}" style="color:#888;text-decoration:underline">Unsubscribe</a>
          </td></tr>
        </table>
        """
        return footer

    @staticmethod
    async def check_suppression_before_send(email: str) -> bool:
        return await ComplianceManager.is_suppressed(email)
