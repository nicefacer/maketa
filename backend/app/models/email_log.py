from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional
import uuid


class EmailLogCreate(BaseModel):
    lead_id: uuid.UUID
    project_id: uuid.UUID
    source_type: str = Field(..., min_length=1, max_length=50)
    source_url: str = Field(..., min_length=1)
    email_number: int = Field(..., ge=1)
    subject: str = Field(..., min_length=1, max_length=500)
    body: str = Field(..., min_length=1)


class EmailLogUpdate(BaseModel):
    opened: Optional[bool] = None
    opened_at: Optional[datetime] = None
    clicked: Optional[bool] = None
    clicked_at: Optional[datetime] = None
    clicked_link: Optional[str] = None
    replied: Optional[bool] = None
    replied_at: Optional[datetime] = None
    bounced: Optional[bool] = None
    bounced_at: Optional[datetime] = None
    bounce_reason: Optional[str] = None
    unsubscribed: Optional[bool] = None
    unsubscribed_at: Optional[datetime] = None


class EmailLog(BaseModel):
    id: uuid.UUID
    lead_id: uuid.UUID
    project_id: uuid.UUID
    source_type: str
    source_url: str
    email_number: int
    subject: str
    body: str
    sent_at: datetime
    opened: bool
    opened_at: Optional[datetime]
    clicked: bool
    clicked_at: Optional[datetime]
    clicked_link: Optional[str]
    replied: bool
    replied_at: Optional[datetime]
    bounced: bool
    bounced_at: Optional[datetime]
    bounce_reason: Optional[str]
    unsubscribed: bool
    unsubscribed_at: Optional[datetime]

    class Config:
        from_attributes = True
