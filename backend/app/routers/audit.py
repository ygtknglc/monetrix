from fastapi import APIRouter
from sqlalchemy import func, select

from app.ask import audit
from app.deps import Owner
from app.models import AuditEntry

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/verify")
def verify(context: Owner) -> dict:
    broken = audit.verify(context.session, context.org_id)
    entries = context.session.scalar(
        select(func.count()).select_from(AuditEntry).where(AuditEntry.org_id == context.org_id)
    )
    return {"ok": broken is None, "entries": entries, "broken_at": broken}
