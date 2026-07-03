from fastapi import APIRouter, HTTPException, status, BackgroundTasks
from typing import List
import uuid
from app.models.social_account import SocialAccount, SocialAccountCreate
from app.services.social_service import SocialService

router = APIRouter(prefix="/api/projects/{project_id}/social", tags=["social"])


@router.get("/accounts", response_model=List[SocialAccount])
async def list_accounts(project_id: uuid.UUID):
    return await SocialService.get_accounts(project_id)


@router.post("/connect", response_model=SocialAccount, status_code=status.HTTP_201_CREATED)
async def connect_account(project_id: uuid.UUID, account: SocialAccountCreate):
    if account.project_id != project_id:
        raise HTTPException(status_code=400, detail="Project ID mismatch")
    return await SocialService.connect(account)


@router.delete("/accounts/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
async def disconnect_account(project_id: uuid.UUID, account_id: uuid.UUID):
    success = await SocialService.disconnect_by_id(account_id)
    if not success:
        raise HTTPException(status_code=404, detail="Account not found")


@router.post("/post", status_code=status.HTTP_202_ACCEPTED)
async def post_to_social(project_id: uuid.UUID, video_id: int, background_tasks: BackgroundTasks):
    """Post a rendered video to all connected social accounts"""
    from app.models.video import Video
    from app.core.database import db

    row = await db.fetchrow("SELECT * FROM videos WHERE id = $1 AND project_id = $2", video_id, project_id)
    if not row:
        raise HTTPException(status_code=404, detail="Video not found")
    if not row["video_path"]:
        raise HTTPException(status_code=400, detail="Video has no rendered file")

    project = await db.fetchrow("SELECT target_platforms FROM projects WHERE id = $1", project_id)
    platforms = [p.strip() for p in (project["target_platforms"] or "tiktok,instagram,youtube").split(",")] if project else []

    from app.services.social_service import SocialService
    background_tasks.add_task(
        SocialService.post_video, project_id, row["video_path"],
        row["title"] or "Untitled", platforms
    )

    return {"message": f"Posting video {video_id} to {platforms}"}
