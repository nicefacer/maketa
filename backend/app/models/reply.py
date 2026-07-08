from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional
from enum import Enum
import uuid


class ReplyTag(str, Enum):
    interested = "interested"
    not_interested = "not_interested"
    question = "question"
    unsubscribe = "unsubscribe"


class ReplyCreate(BaseModel):
    lead_id: uuid.UUID
    project_id: uuid.UUID
    original_email_id: uuid.UUID
    reply_content: str = Field(..., min_length=1)


class ReplyUpdate(BaseModel):
    tag: Optional[ReplyTag] = None
    admin_response: Optional[str] = Field(None, min_length=1)
    admin_responded_by: Optional[str] = Field(None, min_length=1)


class Reply(BaseModel):
    id: uuid.UUID
    lead_id: uuid.UUID
    project_id: uuid.UUID
    original_email_id: Optional[uuid.UUID]
    reply_content: str
    received_at: datetime
    tag: Optional[ReplyTag]
    admin_response: Optional[str]
    admin_responded_at: Optional[datetime]
    admin_responded_by: Optional[str]

    class Config:
        from_attributes = True
