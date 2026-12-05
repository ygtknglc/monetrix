"""LLM categorization. No database transaction is held open while the model is being called."""

import uuid

from sqlalchemy import func, select, update

from app.categorize.defaults import ensure_categories, fits
from app.categorize.llm import Categorizer, Item
from app.categorize.masking import mask, pseudonyms
from app.deps import open_org
from app.insights.scan import scan
from app.models import Transaction


def categorize_pending(
    user_id: uuid.UUID, org_id: uuid.UUID, categorizer: Categorizer, batch: int = 50, max_batches: int = 4
) -> dict:
    uncategorized = (Transaction.org_id == org_id, Transaction.category_id.is_(None))
    with open_org(user_id, org_id) as context:
        categories = {c.name: (c.id, c.kind) for c in ensure_categories(context.session, org_id)}
        pending = context.session.execute(
            select(Transaction.id, Transaction.description, Transaction.amount)
            .where(*uncategorized)
            .order_by(Transaction.booked_on.desc(), Transaction.id)
            .limit(batch * max_batches)
        ).all()
        names = pseudonyms(context.session, org_id)

    updated = 0
    for start in range(0, len(pending), batch):
        chunk = pending[start : start + batch]
        items = [
            Item(index, mask(row.description, names), "in" if row.amount > 0 else "out")
            for index, row in enumerate(chunk)
        ]
        answers = categorizer.categorize(items, list(categories))
        with open_org(user_id, org_id) as context:  # membership is checked again
            saved = 0
            for index, name in answers.items():
                # The model's answer is untrusted: accept only known rows, categories and directions.
                if not isinstance(index, int) or not 0 <= index < len(chunk) or name not in categories:
                    continue
                category_id, kind = categories[name]
                if not fits(kind, chunk[index].amount):
                    continue
                saved += context.session.execute(
                    update(Transaction)
                    .where(Transaction.id == chunk[index].id, *uncategorized)
                    .values(category_id=category_id, category_source="llm")
                ).rowcount
            if saved:
                scan(context.session, org_id)  # in the same transaction: a later batch may fail
            updated += saved

    with open_org(user_id, org_id) as context:
        remaining = context.session.scalar(select(func.count()).select_from(Transaction).where(*uncategorized))
    return {"updated": updated, "remaining": remaining}
