"""Lead management: list with filters and search, create, update, delete."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.deps import get_current_user, get_lead_or_404, scope_leads
from app.models import Call, FollowUp, Lead, LeadSource, LeadStatus, Role, User
from app.schemas import LeadCreate, LeadOut, LeadPage, LeadUpdate

router = APIRouter(prefix="/api/leads", tags=["leads"])


def build_lead_outs(db: Session, leads: list[Lead]) -> list[LeadOut]:
    """Attach call stats and pending follow-ups in two grouped queries (no N+1)."""
    ids = [lead.id for lead in leads]
    call_stats, pending = {}, {}
    if ids:
        call_stats = {
            lead_id: (count, last)
            for lead_id, count, last in db.execute(
                select(Call.lead_id, func.count(Call.id), func.max(Call.called_at))
                .where(Call.lead_id.in_(ids))
                .group_by(Call.lead_id)
            )
        }
        pending = dict(db.execute(
            select(FollowUp.lead_id, func.count(FollowUp.id))
            .where(FollowUp.lead_id.in_(ids), FollowUp.completed.is_(False))
            .group_by(FollowUp.lead_id)
        ).all())

    out = []
    for lead in leads:
        count, last = call_stats.get(lead.id, (0, None))
        out.append(LeadOut(
            id=lead.id, name=lead.name, phone=lead.phone, email=lead.email, company=lead.company,
            source=lead.source, notes=lead.notes, status=lead.status, owner_id=lead.owner_id,
            owner_name=lead.owner.full_name if lead.owner else None,
            created_at=lead.created_at, updated_at=lead.updated_at,
            last_call_at=last, call_count=count, pending_followups=pending.get(lead.id, 0),
        ))
    return out


def _resolve_owner(db: Session, user: User, owner_id: int | None) -> int:
    if owner_id is None or owner_id == user.id:
        return user.id
    if user.role != Role.admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only admins can assign leads to other users")
    owner = db.get(User, owner_id)
    if not owner or not owner.is_active:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Assigned user does not exist or is inactive")
    return owner_id


@router.get("", response_model=LeadPage)
def list_leads(
    status_: LeadStatus | None = Query(None, alias="status"),
    source: LeadSource | None = None,
    owner_id: int | None = None,
    search: str | None = Query(None, max_length=100),
    sort: Literal["newest", "oldest", "name", "updated"] = "newest",
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    stmt = scope_leads(select(Lead), user)
    if status_:
        stmt = stmt.where(Lead.status == status_)
    if source:
        stmt = stmt.where(Lead.source == source)
    if owner_id:
        stmt = stmt.where(Lead.owner_id == owner_id)
    if search and search.strip():
        term = f"%{search.strip()}%"
        stmt = stmt.where(or_(Lead.name.ilike(term), Lead.phone.ilike(term),
                              Lead.email.ilike(term), Lead.company.ilike(term)))

    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    order = {
        "newest": Lead.created_at.desc(), "oldest": Lead.created_at.asc(),
        "name": Lead.name.asc(), "updated": Lead.updated_at.desc(),
    }[sort]
    leads = db.scalars(
        stmt.options(selectinload(Lead.owner)).order_by(order, Lead.id.desc())
        .offset((page - 1) * size).limit(size)
    ).all()
    return LeadPage(items=build_lead_outs(db, list(leads)), total=total, page=page, size=size)


@router.post("", response_model=LeadOut, status_code=status.HTTP_201_CREATED)
def create_lead(data: LeadCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    lead = Lead(**data.model_dump(exclude={"owner_id"}), owner_id=_resolve_owner(db, user, data.owner_id))
    db.add(lead)
    db.commit()
    db.refresh(lead)
    return build_lead_outs(db, [lead])[0]


@router.get("/{lead_id}", response_model=LeadOut)
def get_lead(lead_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return build_lead_outs(db, [get_lead_or_404(db, lead_id, user)])[0]


@router.patch("/{lead_id}", response_model=LeadOut)
def update_lead(lead_id: int, data: LeadUpdate, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    lead = get_lead_or_404(db, lead_id, user)
    changes = data.model_dump(exclude_unset=True)
    if "owner_id" in changes:
        changes["owner_id"] = _resolve_owner(db, user, changes["owner_id"])
    for required in ("name", "phone", "source", "status"):
        if required in changes and changes[required] is None:
            changes.pop(required)
    for field, value in changes.items():
        setattr(lead, field, value)
    db.commit()
    db.refresh(lead)
    return build_lead_outs(db, [lead])[0]


@router.delete("/{lead_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lead(lead_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    db.delete(get_lead_or_404(db, lead_id, user))
    db.commit()
