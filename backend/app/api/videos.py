from fastapi import APIRouter, HTTPException, status, BackgroundTasks
from typing import List
import uuid
from app.models.video import Video, VideoTopic, VideoPerformance
from app.services.video_service import VideoService

# Project-scoped routes: /api/projects/{project_id}/videos/...
project_router = APIRouter(prefix="/api/projects/{project_id}/videos", tags=["videos"])

# Global routes: /api/videos/...
global_router = APIRouter(prefix="/api/videos", tags=["videos"])


@project_router.get("/topics", response_model=List[VideoTopic])
async def list_topics(project_id: uuid.UUID, used: bool = None):
    return await VideoService.get_topics(project_id, used)


@project_router.get("/topics/unused", response_model=List[VideoTopic])
async def list_unused_topics(project_id: uuid.UUID, limit: int = 10):
    return await VideoService.get_unused_topics(project_id, limit)


@project_router.get("", response_model=List[Video])
async def list_videos(project_id: uuid.UUID, status: str = None):
    return await VideoService.get_videos(project_id, status)


@project_router.get("/{video_id}", response_model=Video)
async def get_video(project_id: uuid.UUID, video_id: int):
    video = await VideoService.get_video(video_id)
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    return video


@project_router.get("/{video_id}/performance", response_model=List[VideoPerformance])
async def get_video_performance(project_id: uuid.UUID, video_id: int):
    return await VideoService.get_performance(video_id)


@project_router.post("/generate", status_code=status.HTTP_202_ACCEPTED)
async def trigger_video_generation(project_id: uuid.UUID, background_tasks: BackgroundTasks):
    from video_engine.run_daily import run_daily_pipeline
    background_tasks.add_task(run_daily_pipeline, project_id)
    return {
        "message": "Video generation pipeline started",
        "project_id": str(project_id),
    }


@global_router.get("/all", response_model=List[Video])
async def list_all_videos():
    return await VideoService.get_all_videos()
