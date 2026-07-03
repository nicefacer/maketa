from fastapi import APIRouter, HTTPException, status
from typing import List, Dict
import uuid
from app.models.project import Project, ProjectCreate, ProjectUpdate
from app.services.project_service import ProjectService
from app.services.lead_scraper import LeadScraper
from app.services.email_service import EmailSender
from app.services.email_personalizer import EmailPersonalizer
from app.core.config import settings

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.post("", response_model=Project, status_code=status.HTTP_201_CREATED)
async def create_project(project: ProjectCreate):
    """Create a new project"""
    return await ProjectService.create(project)


@router.get("", response_model=List[Project])
async def list_projects():
    """Get all projects"""
    return await ProjectService.get_all()


@router.get("/{project_id}", response_model=Project)
async def get_project(project_id: uuid.UUID):
    """Get a single project by ID"""
    project = await ProjectService.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.put("/{project_id}", response_model=Project)
async def update_project(project_id: uuid.UUID, project_update: ProjectUpdate):
    """Update a project"""
    project = await ProjectService.update(project_id, project_update)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.post("/{project_id}/start", response_model=Project)
async def start_project(project_id: uuid.UUID):
    """Start a project"""
    project = await ProjectService.start(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.post("/{project_id}/pause", response_model=Project)
async def pause_project(project_id: uuid.UUID):
    """Pause a project"""
    project = await ProjectService.pause(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.post("/{project_id}/stop", response_model=Project)
async def stop_project(project_id: uuid.UUID):
    """Stop a project"""
    project = await ProjectService.stop(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(project_id: uuid.UUID):
    """Delete a project"""
    success = await ProjectService.delete(project_id)
    if not success:
        raise HTTPException(status_code=404, detail="Project not found")


@router.post("/{project_id}/scrape")
async def scrape_project(project_id: uuid.UUID):
    """Trigger scraping for a project"""
    from app.services.lead_service import LeadService
    project = await ProjectService.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    scraper = LeadScraper()
    config = project.sources_config or []
    leads = await scraper.scrape(config, project.campaign_prompt or "")
    count = 0
    for lead_data in leads:
        if scraper.validate_email(lead_data.get('email', '')):
            try:
                await LeadService.create_lead(project.id, lead_data)
                count += 1
            except Exception:
                pass
    return {"project_id": str(project_id), "leads_found": len(leads), "leads_added": count}


@router.post("/{project_id}/send")
async def send_emails(project_id: uuid.UUID):
    """Trigger email sending for a project"""
    from app.core.database import db
    from datetime import datetime

    project = await ProjectService.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if project.status != 'active':
        raise HTTPException(status_code=400, detail="Project must be active to send emails")

    leads = await db.fetch(
        """SELECT * FROM leads WHERE project_id = $1 AND status = 'new' AND validated = true
           AND next_email_number <= 6 ORDER BY score DESC, created_at ASC LIMIT 20""",
        project.id
    )
    sender = EmailSender()
    personalizer = EmailPersonalizer(api_key=settings.ANTHROPIC_API_KEY)
    sent = 0
    for lead in leads:
        email = personalizer.generate_email(dict(lead), dict(project), lead['next_email_number'])
        success = await sender.send_email(lead['email'], email['subject'], email['body'], lead['id'], dict(project))
        if success:
            await db.execute(
                "UPDATE leads SET status = 'contacted', next_email_number = next_email_number + 1, last_email_sent = NOW() WHERE id = $1",
                lead['id']
            )
            sent += 1
    return {"project_id": str(project_id), "batch_size": len(leads), "sent": sent}
