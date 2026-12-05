import hashlib
import uuid
from collections import Counter

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.categorize.defaults import ensure_categories
from app.categorize.rules import apply_rules, normalize
from app.ingest.parse import ParsedRow, RowError, clean_text
from app.insights.scan import scan
from app.models import Counterparty, Transaction, Upload


def _counterparty_ids(session: Session, org_id: uuid.UUID, parsed: list[ParsedRow]) -> dict[str, uuid.UUID]:
    names = {}
    for row in parsed:
        if row.counterparty:
            names.setdefault(normalize(row.counterparty)[:200], row.counterparty)
    if not names:
        return {}
    session.execute(
        insert(Counterparty)
        .values([{"id": uuid.uuid4(), "org_id": org_id, "name": name, "normalized": key} for key, name in names.items()])
        .on_conflict_do_nothing(index_elements=["org_id", "normalized"])
    )
    query = select(Counterparty.normalized, Counterparty.id).where(
        Counterparty.org_id == org_id, Counterparty.normalized.in_(names)
    )
    return dict(session.execute(query).all())


def import_rows(
    session: Session, org_id: uuid.UUID, account_id: uuid.UUID, filename: str,
    parsed: list[ParsedRow], errors: list[RowError],
) -> Upload:
    upload = Upload(
        org_id=org_id, account_id=account_id, filename=clean_text(filename, 255),
        imported=0, skipped=0, failed=len(errors),
    )
    session.add(upload)
    session.flush()
    counterparties = _counterparty_ids(session, org_id, parsed)
    seen: Counter[str] = Counter()
    values = []
    for row in parsed:
        key = f"{row.booked_on.isoformat()}|{row.amount:.2f}|{normalize(row.description)}"
        fingerprint = hashlib.sha256(key.encode()).hexdigest()
        values.append({
            "id": uuid.uuid4(), "org_id": org_id, "account_id": account_id, "upload_id": upload.id,
            "booked_on": row.booked_on, "amount": row.amount, "description": row.description,
            "counterparty_id": counterparties.get(normalize(row.counterparty)[:200]) if row.counterparty else None,
            "fingerprint": fingerprint,
            # n-th identical row in this file: genuine repeats are kept, re-uploads collide.
            "occurrence": seen[fingerprint],
        })
        seen[fingerprint] += 1
    if values:
        statement = (
            insert(Transaction)
            .on_conflict_do_nothing(index_elements=["account_id", "fingerprint", "occurrence"])
            .returning(Transaction.id)
        )
        upload.imported = len(session.execute(statement, values).all())
    upload.skipped = len(values) - upload.imported
    session.flush()
    ensure_categories(session, org_id)
    apply_rules(session, org_id)
    scan(session, org_id)
    return upload
