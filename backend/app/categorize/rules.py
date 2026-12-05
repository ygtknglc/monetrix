import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.categorize.defaults import fits
from app.models import Category, CategoryRule, Counterparty, Transaction

_FOLD = str.maketrans("İIıŞşĞğÜüÖöÇçÂâÎîÛû", "iiissgguuooccaaiiuu")


def fold(s: str) -> str:
    """Case- and Turkish-diacritic-insensitive form with the same length as the input."""
    return "".join(c.lower()[0] for c in s.translate(_FOLD))


def normalize(s: str) -> str:
    return " ".join(fold(s).split())


def apply_rules(session: Session, org_id: uuid.UUID) -> int:
    """Categorize uncategorized transactions only; the longest matching pattern wins."""
    rules = session.execute(
        select(CategoryRule.pattern, Category.id, Category.kind)
        .join(Category, Category.id == CategoryRule.category_id)
        .where(CategoryRule.org_id == org_id)
    ).all()
    if not rules:
        return 0
    rules = sorted(((normalize(p), cid, kind) for p, cid, kind in rules), key=lambda r: (-len(r[0]), r[0]))
    pending = session.execute(
        select(Transaction, Counterparty.normalized)
        .outerjoin(Counterparty, Counterparty.id == Transaction.counterparty_id)
        .where(Transaction.org_id == org_id, Transaction.category_id.is_(None))
    ).all()
    updated = 0
    for transaction, counterparty in pending:
        haystacks = (normalize(transaction.description), counterparty or "")
        for pattern, category_id, kind in rules:
            if fits(kind, transaction.amount) and any(pattern in text for text in haystacks):
                transaction.category_id, transaction.category_source = category_id, "rule"
                updated += 1
                break
    session.flush()
    return updated
