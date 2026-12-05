"""Hash-chained audit log, one chain per organization.

Each hash is keyed with a secret the database never sees, so someone who can edit rows cannot
recompute the chain. Removing entries from the end is not detectable without an external anchor.
"""

import hashlib
import hmac
import json
import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AuditEntry

GENESIS = "0" * 64


def record(
    session: Session, org_id: uuid.UUID, user_id: uuid.UUID, *, question: str, status: str,
    sql: str | None = None, reason: str | None = None, row_count: int | None = None,
) -> AuditEntry:
    """Append inside the caller's transaction, which must already be scoped to the organization."""
    # Serializes writers of one organization until commit, so the chain cannot fork.
    session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(f"audit:{org_id}", 0))))
    last = session.scalar(
        select(AuditEntry).where(AuditEntry.org_id == org_id).order_by(AuditEntry.seq.desc()).limit(1)
    )
    entry = AuditEntry(
        org_id=org_id, seq=last.seq + 1 if last else 1, user_id=user_id, created_at=datetime.now(UTC),
        question=_storable(question), sql=_storable(sql), status=status, reason=_storable(reason),
        row_count=row_count, prev_hash=last.hash if last else GENESIS,
    )
    entry.hash = _digest(entry)
    session.add(entry)
    session.flush()
    return entry


def verify(session: Session, org_id: uuid.UUID) -> int | None:
    """Return the sequence number of the first broken entry, or None when the chain is intact."""
    previous = GENESIS
    entries = session.scalars(
        select(AuditEntry).where(AuditEntry.org_id == org_id).order_by(AuditEntry.seq)
        .execution_options(yield_per=500)
    )
    for expected, entry in enumerate(entries, start=1):
        if entry.seq != expected or entry.prev_hash != previous or not hmac.compare_digest(entry.hash, _digest(entry)):
            return expected
        previous = entry.hash
    return None


def _storable(value: str | None) -> str | None:
    return None if value is None else value.replace("\x00", "")  # PostgreSQL text cannot hold NUL


def _digest(entry: AuditEntry) -> str:
    key = hmac.digest(get_settings().field_key.encode(), b"audit-log-v1", hashlib.sha256)
    payload = [
        str(entry.org_id), entry.seq, str(entry.user_id), entry.created_at.astimezone(UTC).isoformat(),
        entry.question, entry.sql, entry.status, entry.reason, entry.row_count, entry.prev_hash,
    ]
    return hmac.new(key, json.dumps(payload, ensure_ascii=False).encode(), hashlib.sha256).hexdigest()
