from pydantic import BaseModel, Field
from datetime import datetime, date
from typing import Optional
import uuid


class VideoTopicCreate(BaseModel):
    project_id: uuid.UUID
    topic_text: str
    source: str
    raw_mentions: int = 1
    score: float = 0


class VideoTopic(BaseModel):
    id: int
    project_id: uuid.UUID
    topic_text: str
    source: str
    raw_mentions: int
    score: float
    cluster_id: Optional[int]
    date_found: date
    used: bool

    class Config:
        from_attributes = True


class VideoCreate(BaseModel):
    project_id: uuid.UUID
    topic_id: Optional[int] = None
    title: Optional[str] = None
    script_text: Optional[str] = None


class Video(BaseModel):
    id: int
    project_id: uuid.UUID
    topic_id: Optional[int]
    title: Optional[str]
    script_text: Optional[str]
    audio_path: Optional[str]
    video_path: Optional[str]
    thumbnail_path: Optional[str]
    duration_seconds: Optional[int]
    status: str
    created_at: datetime
    posted_at: Optional[datetime]
    postiz_post_id: Optional[str]
    failure_reason: Optional[str] = None
    failed_stage: Optional[str] = None
    attempts: Optional[int] = 0
    content_hash: Optional[str] = None

    class Config:
        from_attributes = True


class VideoPerformance(BaseModel):
    id: int
    video_id: int
    platform: str
    views: int
    likes: int
    comments: int
    shares: int
    ctr: float
    pulled_at: datetime

    class Config:
        from_attributes = True
