"""Database tables: users, leads, calls and follow-ups."""
import enum
from datetime import UTC, datetime

from sqlalchemy import Enum as SAEnum
from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    """Naive UTC timestamp (portable across SQLite and PostgreSQL)."""
    return datetime.now(UTC).replace(tzinfo=None)


class Role(enum.StrEnum):
    admin = "admin"
    agent = "agent"


class LeadStatus(enum.StrEnum):
    new = "new"
    contacted = "contacted"
    qualified = "qualified"
    proposal = "proposal"
    won = "won"
    lost = "lost"


class LeadSource(enum.StrEnum):
    website = "website"
    referral = "referral"
    cold_call = "cold_call"
    campaign = "campaign"
    social = "social"
    other = "other"


class CallDirection(enum.StrEnum):
    inbound = "inbound"
    outbound = "outbound"


class CallOutcome(enum.StrEnum):
    connected = "connected"
    no_answer = "no_answer"
    voicemail = "voicemail"
    busy = "busy"
    callback_requested = "callback_requested"
    wrong_number = "wrong_number"


def _enum(e):
    return SAEnum(e, native_enum=False, length=30)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(_enum(Role), default=Role.agent)
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    leads: Mapped[list["Lead"]] = relationship(back_populates="owner")


class Lead(Base):
    __tablename__ = "leads"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), index=True)
    phone: Mapped[str] = mapped_column(String(30), index=True)
    email: Mapped[str | None] = mapped_column(String(255))
    company: Mapped[str | None] = mapped_column(String(120))
    source: Mapped[LeadSource] = mapped_column(_enum(LeadSource), default=LeadSource.website)
    status: Mapped[LeadStatus] = mapped_column(_enum(LeadStatus), default=LeadStatus.new, index=True)
    notes: Mapped[str | None] = mapped_column(Text)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

    owner: Mapped[User] = relationship(back_populates="leads")
    calls: Mapped[list["Call"]] = relationship(
        back_populates="lead", cascade="all, delete-orphan", order_by="desc(Call.called_at)"
    )
    followups: Mapped[list["FollowUp"]] = relationship(
        back_populates="lead", cascade="all, delete-orphan", order_by="FollowUp.due_at"
    )


class Call(Base):
    __tablename__ = "calls"

    id: Mapped[int] = mapped_column(primary_key=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    direction: Mapped[CallDirection] = mapped_column(_enum(CallDirection), default=CallDirection.outbound)
    outcome: Mapped[CallOutcome] = mapped_column(_enum(CallOutcome))
    duration_seconds: Mapped[int] = mapped_column(default=0)
    notes: Mapped[str | None] = mapped_column(Text)
    called_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)

    lead: Mapped[Lead] = relationship(back_populates="calls")
    user: Mapped[User] = relationship()


class FollowUp(Base):
    __tablename__ = "followups"

    id: Mapped[int] = mapped_column(primary_key=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    due_at: Mapped[datetime] = mapped_column(index=True)
    note: Mapped[str] = mapped_column(String(500))
    completed: Mapped[bool] = mapped_column(default=False, index=True)
    completed_at: Mapped[datetime | None] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    lead: Mapped[Lead] = relationship(back_populates="followups")
    user: Mapped[User] = relationship()
