from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional
import uuid


class SocialAccountCreate(BaseModel):
    project_id: uuid.UUID
    platform: str = Field(..., pattern="^(tiktok|instagram|youtube|facebook)$")
    account_name: Optional[str] = None
    account_id: Optional[str] = None
    access_token: Optional[str] = None
    refresh_token: Optional[str] = None
    token_expires_at: Optional[datetime] = None
    auth_method: str = "password"
    session_data: Optional[str] = None


class SocialAccountUpdate(BaseModel):
    account_name: Optional[str] = None
    account_id: Optional[str] = None
    access_token: Optional[str] = None
    session_data: Optional[str] = None


class SocialAccount(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    platform: str
    account_name: Optional[str]
    account_id: Optional[str]
    access_token: Optional[str]
    refresh_token: Optional[str]
    token_expires_at: Optional[datetime]
    connected_at: datetime
    auth_method: Optional[str]
    session_data: Optional[str]

    class Config:
        from_attributes = True
