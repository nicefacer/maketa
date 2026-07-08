from fastapi import APIRouter, HTTPException, status, Depends
from typing import List, Dict
import uuid
from app.models.project import Project, ProjectCreate, ProjectUpdate
from app.services.project_service import ProjectService
from app.api.auth import require_admin

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.post("", response_model=Project, status_code=status.HTTP_201_CREATED)
async def create_project(project: ProjectCreate, _: Dict = Depends(require_admin)):
    """Create a new project (admin only)."""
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
async def update_project(project_id: uuid.UUID, project_update: ProjectUpdate, _: Dict = Depends(require_admin)):
    """Update a project (admin only)."""
    project = await ProjectService.update(project_id, project_update)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.post("/{project_id}/start", response_model=Project)
async def start_project(project_id: uuid.UUID, _: Dict = Depends(require_admin)):
    """Start a project (admin only)."""
    project = await ProjectService.start(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.post("/{project_id}/pause", response_model=Project)
async def pause_project(project_id: uuid.UUID, _: Dict = Depends(require_admin)):
    """Pause a project (admin only)."""
    project = await ProjectService.pause(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.post("/{project_id}/stop", response_model=Project)
async def stop_project(project_id: uuid.UUID, _: Dict = Depends(require_admin)):
    """Stop a project (admin only) — this is the admin kill switch."""
    project = await ProjectService.stop(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(project_id: uuid.UUID, _: Dict = Depends(require_admin)):
    """Delete a project (admin only)."""
    success = await ProjectService.delete(project_id)
    if not success:
        raise HTTPException(status_code=404, detail="Project not found")


@router.post("/{project_id}/scrape")
async def scrape_project(project_id: uuid.UUID, _: Dict = Depends(require_admin)):
    """Trigger scraping for a project now (admin only)."""
    from app.services.sending import scrape_and_store
    project = await ProjectService.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return await scrape_and_store(project_id)


@router.post("/{project_id}/send")
async def send_emails(project_id: uuid.UUID, _: Dict = Depends(require_admin)):
    """Trigger a due send batch for a project now (admin only).

    Ignores the sending window for manual sends but still respects the daily
    cap, bounce guard, sequence timing and suppression list.
    """
    from app.services.sending import send_due_batch
    project = await ProjectService.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if project.status != 'active':
        raise HTTPException(status_code=400, detail="Project must be active to send emails")
    return await send_due_batch(project_id, respect_window=False)
