"""Call history and follow-up tracking."""
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.deps import get_current_user, get_lead_or_404, scope_leads
from app.models import Call, FollowUp, Lead, LeadStatus, Role, User, utcnow
from app.schemas import CallCreate, CallOut, FollowUpCreate, FollowUpOut

router = APIRouter(prefix="/api", tags=["calls & follow-ups"])


def call_out(c: Call) -> CallOut:
    return CallOut(
        id=c.id, lead_id=c.lead_id, lead_name=c.lead.name if c.lead else None,
        user_id=c.user_id, user_name=c.user.full_name if c.user else None,
        direction=c.direction, outcome=c.outcome, duration_seconds=c.duration_seconds,
        notes=c.notes, called_at=c.called_at,
    )


def followup_out(f: FollowUp) -> FollowUpOut:
    return FollowUpOut(
        id=f.id, lead_id=f.lead_id, lead_name=f.lead.name if f.lead else None, user_id=f.user_id,
        due_at=f.due_at, note=f.note, completed=f.completed, completed_at=f.completed_at,
        overdue=not f.completed and f.due_at < utcnow(),
    )


# ---------------------------------------------------------------------- calls
@router.post("/leads/{lead_id}/calls", response_model=CallOut, status_code=status.HTTP_201_CREATED)
def log_call(lead_id: int, data: CallCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    lead = get_lead_or_404(db, lead_id, user)
    call = Call(lead_id=lead.id, user_id=user.id, **data.model_dump(exclude={"called_at"}),
                called_at=data.called_at or utcnow())
    # Workflow rule: the first logged call moves a brand-new lead to "contacted".
    if lead.status == LeadStatus.new:
        lead.status = LeadStatus.contacted
    lead.updated_at = utcnow()
    db.add(call)
    db.commit()
    db.refresh(call)
    return call_out(call)


@router.get("/leads/{lead_id}/calls", response_model=list[CallOut])
def lead_calls(lead_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    get_lead_or_404(db, lead_id, user)
    calls = db.scalars(
        select(Call).options(joinedload(Call.user), joinedload(Call.lead))
        .where(Call.lead_id == lead_id).order_by(Call.called_at.desc())
    ).all()
    return [call_out(c) for c in calls]


@router.get("/calls", response_model=list[CallOut])
def recent_calls(days: int = Query(7, ge=1, le=365), limit: int = Query(50, ge=1, le=500),
                 db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    stmt = (select(Call).join(Lead).options(joinedload(Call.user), joinedload(Call.lead))
            .where(Call.called_at >= utcnow() - timedelta(days=days)))
    if user.role != Role.admin:
        stmt = stmt.where(Lead.owner_id == user.id)
    calls = db.scalars(stmt.order_by(Call.called_at.desc()).limit(limit)).all()
    return [call_out(c) for c in calls]


@router.delete("/calls/{call_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_call(call_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    call = db.get(Call, call_id)
    if not call:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Call not found")
    get_lead_or_404(db, call.lead_id, user)
    db.delete(call)
    db.commit()


# ------------------------------------------------------------------ follow-ups
@router.post("/leads/{lead_id}/followups", response_model=FollowUpOut, status_code=status.HTTP_201_CREATED)
def add_followup(lead_id: int, data: FollowUpCreate, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    lead = get_lead_or_404(db, lead_id, user)
    f = FollowUp(lead_id=lead.id, user_id=user.id, due_at=data.due_at, note=data.note.strip())
    db.add(f)
    db.commit()
    db.refresh(f)
    return followup_out(f)


@router.get("/leads/{lead_id}/followups", response_model=list[FollowUpOut])
def lead_followups(lead_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    lead = get_lead_or_404(db, lead_id, user)
    return [followup_out(f) for f in lead.followups]


@router.get("/followups", response_model=list[FollowUpOut])
def list_followups(
    state: Literal["pending", "overdue", "today", "completed", "all"] = "pending",
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    now = utcnow()
    stmt = scope_leads(select(FollowUp).join(Lead), user).options(joinedload(FollowUp.lead))
    if state == "pending":
        stmt = stmt.where(FollowUp.completed.is_(False))
    elif state == "overdue":
        stmt = stmt.where(FollowUp.completed.is_(False), FollowUp.due_at < now)
    elif state == "today":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        stmt = stmt.where(FollowUp.completed.is_(False), FollowUp.due_at >= start,
                          FollowUp.due_at < start + timedelta(days=1))
    elif state == "completed":
        stmt = stmt.where(FollowUp.completed.is_(True))
    order = FollowUp.completed_at.desc() if state == "completed" else FollowUp.due_at.asc()
    return [followup_out(f) for f in db.scalars(stmt.order_by(order).limit(limit)).all()]


def _get_followup(db: Session, followup_id: int, user: User) -> FollowUp:
    f = db.get(FollowUp, followup_id)
    if not f:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Follow-up not found")
    get_lead_or_404(db, f.lead_id, user)
    return f


@router.post("/followups/{followup_id}/complete", response_model=FollowUpOut)
def complete_followup(followup_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    f = _get_followup(db, followup_id, user)
    if not f.completed:
        f.completed, f.completed_at = True, utcnow()
        db.commit()
        db.refresh(f)
    return followup_out(f)


@router.delete("/followups/{followup_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_followup(followup_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    db.delete(_get_followup(db, followup_id, user))
    db.commit()
