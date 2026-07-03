from fastapi import APIRouter, HTTPException, status
from typing import List
import uuid
from app.models.reply import Reply, ReplyCreate, ReplyUpdate, ReplyTag
from app.services.reply_service import ReplyService

router = APIRouter(prefix="/api/replies", tags=["replies"])


@router.post("", response_model=Reply, status_code=status.HTTP_201_CREATED)
async def create_reply(reply: ReplyCreate):
    """Create a new reply"""
    return await ReplyService.create(reply)


@router.get("/project/{project_id}", response_model=List[Reply])
async def get_project_replies(project_id: uuid.UUID):
    """Get all replies for a project"""
    return await ReplyService.get_by_project(project_id)


@router.get("/project/{project_id}/untagged", response_model=List[Reply])
async def get_untagged_replies(project_id: uuid.UUID):
    """Get untagged replies for a project"""
    return await ReplyService.get_untagged_replies(project_id)


@router.get("/project/{project_id}/tag/{tag}", response_model=List[Reply])
async def get_replies_by_tag(project_id: uuid.UUID, tag: ReplyTag):
    """Get replies by tag for a project"""
    return await ReplyService.get_by_tag(project_id, tag)


@router.get("/{reply_id}", response_model=Reply)
async def get_reply(reply_id: uuid.UUID):
    """Get a single reply by ID"""
    reply = await ReplyService.get(reply_id)
    if not reply:
        raise HTTPException(status_code=404, detail="Reply not found")
    return reply


@router.put("/{reply_id}", response_model=Reply)
async def update_reply(reply_id: uuid.UUID, reply_update: ReplyUpdate):
    """Update a reply (tag, respond)"""
    reply = await ReplyService.update(reply_id, reply_update)
    if not reply:
        raise HTTPException(status_code=404, detail="Reply not found")
    return reply
