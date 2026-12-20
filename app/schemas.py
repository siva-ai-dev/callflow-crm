"""Request and response models (Pydantic v2)."""
from datetime import UTC, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, PlainSerializer, field_validator

from app.models import CallDirection, CallOutcome, LeadSource, LeadStatus, Role


def _to_iso_z(d: datetime | None) -> str | None:
    if d is None:
        return None
    return d.replace(tzinfo=UTC).isoformat().replace("+00:00", "Z")


# Stored as naive UTC; sent to clients as ISO-8601 with a trailing Z.
UTCDateTime = Annotated[datetime, PlainSerializer(_to_iso_z, return_type=str)]
OptUTCDateTime = Annotated[datetime | None, PlainSerializer(_to_iso_z, return_type=str | None)]


def to_naive_utc(d: datetime | None) -> datetime | None:
    if d is not None and d.tzinfo is not None:
        return d.astimezone(UTC).replace(tzinfo=None)
    return d


PHONE_PATTERN = r"^[0-9+()\-\s]{6,20}$"


# ---------------------------------------------------------------- users / auth
class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=72)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    full_name: str
    role: Role
    is_active: bool
    created_at: UTCDateTime


class UserUpdate(BaseModel):
    role: Role | None = None
    is_active: bool | None = None


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------------------------------------------------------------------- leads
class LeadBase(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(pattern=PHONE_PATTERN)
    email: EmailStr | None = None
    company: str | None = Field(default=None, max_length=120)
    source: LeadSource = LeadSource.website
    notes: str | None = Field(default=None, max_length=5000)

    @field_validator("email", "company", "notes", mode="before")
    @classmethod
    def blank_to_none(cls, v):
        return None if isinstance(v, str) and not v.strip() else v


class LeadCreate(LeadBase):
    status: LeadStatus = LeadStatus.new
    owner_id: int | None = None  # admins may assign; agents always own their leads


class LeadUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    phone: str | None = Field(default=None, pattern=PHONE_PATTERN)
    email: EmailStr | None = None
    company: str | None = Field(default=None, max_length=120)
    source: LeadSource | None = None
    status: LeadStatus | None = None
    notes: str | None = Field(default=None, max_length=5000)
    owner_id: int | None = None

    @field_validator("email", "company", "notes", mode="before")
    @classmethod
    def blank_to_none(cls, v):
        return None if isinstance(v, str) and not v.strip() else v


class LeadOut(LeadBase):
    id: int
    status: LeadStatus
    owner_id: int
    owner_name: str | None = None
    created_at: UTCDateTime
    updated_at: UTCDateTime
    last_call_at: OptUTCDateTime = None
    call_count: int = 0
    pending_followups: int = 0


class LeadPage(BaseModel):
    items: list[LeadOut]
    total: int
    page: int
    size: int


# ---------------------------------------------------------------------- calls
class CallCreate(BaseModel):
    direction: CallDirection = CallDirection.outbound
    outcome: CallOutcome
    duration_seconds: int = Field(default=0, ge=0, le=86400)
    notes: str | None = Field(default=None, max_length=5000)
    called_at: datetime | None = None

    @field_validator("called_at")
    @classmethod
    def _utc(cls, v):
        return to_naive_utc(v)


class CallOut(BaseModel):
    id: int
    lead_id: int
    lead_name: str | None = None
    user_id: int
    user_name: str | None = None
    direction: CallDirection
    outcome: CallOutcome
    duration_seconds: int
    notes: str | None
    called_at: UTCDateTime


# ------------------------------------------------------------------ follow-ups
class FollowUpCreate(BaseModel):
    due_at: datetime
    note: str = Field(min_length=1, max_length=500)

    @field_validator("due_at")
    @classmethod
    def _utc(cls, v):
        return to_naive_utc(v)


class FollowUpOut(BaseModel):
    id: int
    lead_id: int
    lead_name: str | None = None
    user_id: int
    due_at: UTCDateTime
    note: str
    completed: bool
    completed_at: OptUTCDateTime = None
    overdue: bool = False
