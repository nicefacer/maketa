from fastapi import APIRouter, HTTPException, status
from typing import List
import uuid
from app.models.lead import Lead, LeadUpdate, LeadStatus
from app.services.lead_service import LeadService

router = APIRouter(tags=["leads"])


@router.get("/api/projects/{project_id}/leads", response_model=List[Lead])
async def list_leads(project_id: uuid.UUID):
    return await LeadService.get_by_project(project_id)


@router.get("/api/leads/{lead_id}", response_model=Lead)
async def get_lead(lead_id: uuid.UUID):
    lead = await LeadService.get(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    return lead


@router.delete("/api/leads/{lead_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_lead(lead_id: uuid.UUID):
    from app.core.database import db
    await db.execute("DELETE FROM leads WHERE id = $1", lead_id)


@router.post("/api/leads/{lead_id}/resend")
async def resend_email(lead_id: uuid.UUID):
    """Reset lead to 'new' status so it will be re-sent"""
    lead = await LeadService.get(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    await LeadService.update(lead_id, LeadUpdate(status=LeadStatus.new, next_email_number=1))
    return {"status": "queued"}
