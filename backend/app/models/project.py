from pydantic import BaseModel, Field
from datetime import datetime, time
from typing import Optional, List, Dict, Any
from enum import Enum
import uuid


class ProjectStatus(str, Enum):
    draft = "draft"
    active = "active"
    paused = "paused"
    stopped = "stopped"
    completed = "completed"


class ProjectType(str, Enum):
    email = "email"
    video = "video"
    hybrid = "hybrid"


class SourceConfig(BaseModel):
    source_type: str
    urls: List[str] = []
    prompt: Optional[str] = None


class EmailTemplate(BaseModel):
    email_number: int = Field(ge=1, le=6)
    subject: str
    body: str


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    project_type: ProjectType = ProjectType.email
    campaign_prompt: Optional[str] = None
    daily_email_volume: Optional[int] = Field(None, ge=200, le=390)
    sending_window_start: Optional[time] = None
    sending_window_end: Optional[time] = None
    video_niche: Optional[str] = None
    target_platforms: Optional[str] = "tiktok,instagram,youtube"
    voice_id: Optional[str] = "en-US-JennyNeural"
    daily_video_target: Optional[int] = 1
    sources_config: Optional[List[Dict[str, Any]]] = None
    email_templates: Optional[List[Dict[str, Any]]] = None
    created_by: str = Field(..., min_length=1)
    enable_calcom: bool = False
    enable_whatsapp: bool = False
    physical_address: Optional[str] = None


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    campaign_prompt: Optional[str] = Field(None, min_length=1)
    daily_email_volume: Optional[int] = Field(None, ge=200, le=390)
    sending_window_start: Optional[time] = None
    sending_window_end: Optional[time] = None
    video_niche: Optional[str] = None
    target_platforms: Optional[str] = None
    voice_id: Optional[str] = None
    daily_video_target: Optional[int] = None
    sources_config: Optional[List[Dict[str, Any]]] = None
    email_templates: Optional[List[Dict[str, Any]]] = None
    enable_calcom: Optional[bool] = None
    enable_whatsapp: Optional[bool] = None
    physical_address: Optional[str] = None


class Project(BaseModel):
    id: uuid.UUID
    name: str
    project_type: ProjectType
    campaign_prompt: Optional[str]
    daily_email_volume: Optional[int]
    sending_window_start: Optional[time]
    sending_window_end: Optional[time]
    video_niche: Optional[str]
    target_platforms: Optional[str]
    voice_id: Optional[str]
    daily_video_target: Optional[int]
    sources_config: Optional[List[Dict[str, Any]]]
    email_templates: Optional[List[Dict[str, Any]]]
    status: ProjectStatus
    created_at: datetime
    updated_at: datetime
    created_by: str
    enable_calcom: bool
    enable_whatsapp: bool
    physical_address: Optional[str]

    class Config:
        from_attributes = True
