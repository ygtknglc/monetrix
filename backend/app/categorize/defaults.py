import uuid

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Category

DEFAULTS = {
    "income": ["Satış geliri", "Diğer gelir"],
    "expense": ["Kira", "Maaş", "Vergi ve SGK", "Tedarikçi", "Faturalar", "Ulaşım", "Yemek",
                "Banka masrafı", "Yazılım ve abonelik", "Diğer gider"],
    "transfer": ["Transfer"],
}


def ensure_categories(session: Session, org_id: uuid.UUID) -> list[Category]:
    """Create the default categories on first use; safe to call repeatedly."""
    query = select(Category).where(Category.org_id == org_id).order_by(Category.name)
    existing = list(session.scalars(query))
    if existing:
        return existing
    values = [
        {"id": uuid.uuid4(), "org_id": org_id, "name": name, "kind": kind}
        for kind, names in DEFAULTS.items() for name in names
    ]
    session.execute(insert(Category).values(values).on_conflict_do_nothing(index_elements=["org_id", "name"]))
    return list(session.scalars(query))


def fits(kind: str, amount) -> bool:
    """Whether a category kind makes sense for the direction of a transaction."""
    return kind == "transfer" or (kind == "income") == (amount > 0)
