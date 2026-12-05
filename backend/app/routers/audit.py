from typing import Annotated, Literal

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from app.ask import audit
from app.deps import Owner
from app.models import AuditEntry, User

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("")
def entries(
    context: Owner,
    status: Literal["ok", "rejected", "error", "unanswerable"] | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> dict:
    """Newest first. Questions are shown as typed; only owners may read them."""
    filters = [AuditEntry.org_id == context.org_id]
    if status:
        filters.append(AuditEntry.status == status)
    total = context.session.scalar(select(func.count()).select_from(AuditEntry).where(*filters))
    rows = context.session.execute(
        select(AuditEntry, User.email)
        .outerjoin(User, User.id == AuditEntry.user_id)
        .where(*filters)
        .order_by(AuditEntry.seq.desc())
        .limit(limit).offset(offset)
    )
    return {
        "total": total,
        "items": [
            {"seq": e.seq, "created_at": e.created_at, "user_email": email, "question": e.question,
             "sql": e.sql, "status": e.status, "reason": e.reason, "row_count": e.row_count}
            for e, email in rows
        ],
    }


@router.get("/verify")
def verify(context: Owner) -> dict:
    broken = audit.verify(context.session, context.org_id)
    count = context.session.scalar(
        select(func.count()).select_from(AuditEntry).where(AuditEntry.org_id == context.org_id)
    )
    return {"ok": broken is None, "entries": count, "broken_at": broken}
