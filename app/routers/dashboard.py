"""Dashboard analytics and CSV export."""
import csv
import io
from collections import Counter
from datetime import timedelta

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select, true
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.deps import get_current_user, scope_leads
from app.models import Call, CallOutcome, FollowUp, Lead, LeadSource, LeadStatus, Role, User, utcnow

router = APIRouter(prefix="/api", tags=["dashboard & export"])


@router.get("/dashboard/summary")
def summary(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    now = utcnow()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = today - timedelta(days=6)
    own = (Lead.owner_id == user.id) if user.role != Role.admin else true()

    by_status = {s.value: 0 for s in LeadStatus}
    by_status.update({s.value: n for s, n in db.execute(
        select(Lead.status, func.count(Lead.id)).where(own).group_by(Lead.status))})
    by_source = {s.value: 0 for s in LeadSource}
    by_source.update({s.value: n for s, n in db.execute(
        select(Lead.source, func.count(Lead.id)).where(own).group_by(Lead.source))})
    total_leads = sum(by_status.values())
    new_this_week = db.scalar(select(func.count(Lead.id)).where(own, Lead.created_at >= week_start))

    # Calls in the last 7 days, aggregated in Python so it works on any SQL backend.
    recent = db.execute(
        select(Call.called_at, Call.outcome, Call.duration_seconds).join(Lead)
        .where(own, Call.called_at >= week_start)
    ).all()
    days = [(week_start + timedelta(days=i)).date() for i in range(7)]
    per_day = Counter(c.called_at.date() for c in recent)
    outcomes = Counter(c.outcome.value for c in recent)
    connected = outcomes.get(CallOutcome.connected.value, 0)

    pending_q = select(func.count(FollowUp.id)).join(Lead).where(own, FollowUp.completed.is_(False))
    won, lost = by_status["won"], by_status["lost"]

    return {
        "total_leads": total_leads,
        "new_leads_this_week": new_this_week,
        "open_leads": total_leads - won - lost,
        "leads_by_status": by_status,
        "leads_by_source": by_source,
        "win_rate": round(won / (won + lost) * 100, 1) if (won + lost) else 0.0,
        "calls_last_7_days": len(recent),
        "calls_today": per_day.get(today.date(), 0),
        "connect_rate": round(connected / len(recent) * 100, 1) if recent else 0.0,
        "avg_call_duration_seconds": round(sum(c.duration_seconds for c in recent) / len(recent)) if recent else 0,
        "calls_per_day": [{"date": d.isoformat(), "count": per_day.get(d, 0)} for d in days],
        "call_outcomes": {o.value: outcomes.get(o.value, 0) for o in CallOutcome},
        "followups_pending": db.scalar(pending_q),
        "followups_overdue": db.scalar(pending_q.where(FollowUp.due_at < now)),
        "followups_due_today": db.scalar(
            pending_q.where(FollowUp.due_at >= today, FollowUp.due_at < today + timedelta(days=1))),
    }


def _csv_response(filename: str, header: list[str], rows) -> StreamingResponse:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(header)
    writer.writerows(rows)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]), media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/export/leads.csv")
def export_leads(status: LeadStatus | None = None, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    stmt = scope_leads(select(Lead), user).options(joinedload(Lead.owner)).order_by(Lead.created_at.desc())
    if status:
        stmt = stmt.where(Lead.status == status)
    rows = (
        [lead.id, lead.name, lead.phone, lead.email or "", lead.company or "", lead.source.value,
         lead.status.value, lead.owner.full_name if lead.owner else "", lead.created_at.isoformat(),
         (lead.notes or "").replace("\n", " ")]
        for lead in db.scalars(stmt).unique()
    )
    return _csv_response("leads.csv", ["id", "name", "phone", "email", "company", "source", "status",
                                       "owner", "created_at_utc", "notes"], rows)


@router.get("/export/calls.csv")
def export_calls(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    stmt = (select(Call).join(Lead).options(joinedload(Call.lead), joinedload(Call.user))
            .order_by(Call.called_at.desc()))
    if user.role != Role.admin:
        stmt = stmt.where(Lead.owner_id == user.id)
    rows = (
        [c.id, c.lead_id, c.lead.name, c.user.full_name, c.direction.value, c.outcome.value,
         c.duration_seconds, c.called_at.isoformat(), (c.notes or "").replace("\n", " ")]
        for c in db.scalars(stmt).unique()
    )
    return _csv_response("calls.csv", ["id", "lead_id", "lead_name", "agent", "direction", "outcome",
                                       "duration_seconds", "called_at_utc", "notes"], rows)
