from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional
from enum import Enum
import uuid


class LeadStatus(str, Enum):
    new = "new"
    contacted = "contacted"
    replied = "replied"
    unsubscribed = "unsubscribed"
    converted = "converted"
    bounced = "bounced"


class LeadScore(str, Enum):
    high = "high"
    medium = "medium"
    low = "low"


class LeadCreate(BaseModel):
    project_id: uuid.UUID
    name: str = Field(..., min_length=1, max_length=255)
    email: str = Field(..., min_length=1)
    source_url: str = Field(..., min_length=1)
    source_type: str = Field(..., min_length=1, max_length=50)
    context: Optional[str] = None
    score: LeadScore


class LeadUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    status: Optional[LeadStatus] = None
    score: Optional[LeadScore] = None
    validated: Optional[bool] = None
    validation_score: Optional[int] = None
    verification_detail: Optional[str] = None
    next_email_number: Optional[int] = None
    company: Optional[str] = None
    company_domain: Optional[str] = None
    company_size: Optional[str] = None
    company_industry: Optional[str] = None
    domain_reputation: Optional[int] = None
    enriched_title: Optional[str] = None


class Lead(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    name: str
    email: str
    source_url: str
    source_type: str
    context: Optional[str]
    score: LeadScore
    status: LeadStatus
    created_at: datetime
    validated: bool
    validation_score: Optional[int]
    verification_detail: Optional[str]
    next_email_number: int
    last_email_sent: Optional[datetime]
    company: Optional[str]
    company_domain: Optional[str]
    company_size: Optional[str]
    company_industry: Optional[str]
    domain_reputation: Optional[int]
    enriched_title: Optional[str]

    class Config:
        from_attributes = True
