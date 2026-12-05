import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.categorize.rules import apply_rules, normalize
from app.deps import Org, Owner
from app.insights.scan import scan
from app.models import Category, CategoryRule, Counterparty, Transaction

router = APIRouter(prefix="/transactions", tags=["transactions"])

MONTH = r"^(19|20)[0-9]{2}-(0[1-9]|1[0-2])$"


def month_range(month: str) -> tuple[date, date]:
    year, number = int(month[:4]), int(month[5:])
    return date(year, number, 1), date(year + number // 12, number % 12 + 1, 1)


class CategoryPatch(BaseModel):
    category_id: uuid.UUID
    rule_pattern: str | None = Field(default=None, max_length=100)


def _out(transaction: Transaction, counterparty: str | None) -> dict:
    return {
        "id": str(transaction.id), "account_id": str(transaction.account_id),
        "booked_on": transaction.booked_on.isoformat(), "amount": f"{transaction.amount:.2f}",
        "description": transaction.description, "counterparty": counterparty,
        "category_id": str(transaction.category_id) if transaction.category_id else None,
        "category_source": transaction.category_source,
    }


@router.get("")
def list_transactions(
    context: Org,
    account_id: uuid.UUID | None = None,
    month: Annotated[str | None, Query(pattern=MONTH)] = None,
    category_id: uuid.UUID | None = None,
    uncategorized: bool = False,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> dict:
    filters = [Transaction.org_id == context.org_id]
    if account_id:
        filters.append(Transaction.account_id == account_id)
    if month:
        start, end = month_range(month)
        filters += [Transaction.booked_on >= start, Transaction.booked_on < end]
    if category_id:
        filters.append(Transaction.category_id == category_id)
    if uncategorized:
        filters.append(Transaction.category_id.is_(None))
    total = context.session.scalar(select(func.count()).select_from(Transaction).where(*filters))
    rows = context.session.execute(
        select(Transaction, Counterparty.name)
        .outerjoin(Counterparty, Counterparty.id == Transaction.counterparty_id)
        .where(*filters)
        .order_by(Transaction.booked_on.desc(), Transaction.id)
        .limit(limit).offset(offset)
    )
    return {"items": [_out(t, name) for t, name in rows], "total": total}


@router.patch("/{transaction_id}")
def set_category(transaction_id: uuid.UUID, body: CategoryPatch, context: Owner) -> dict:
    session = context.session
    transaction = session.scalar(
        select(Transaction).where(Transaction.id == transaction_id, Transaction.org_id == context.org_id)
    )
    if transaction is None:
        raise HTTPException(404, "İşlem bulunamadı")
    category = session.scalar(
        select(Category.id).where(Category.id == body.category_id, Category.org_id == context.org_id)
    )
    if category is None:
        raise HTTPException(422, "Kategori bulunamadı")
    pattern = None
    if body.rule_pattern is not None:
        pattern = normalize(body.rule_pattern)
        if len(pattern) < 3 or "\x00" in pattern:
            raise HTTPException(422, "Kural deseni en az 3 karakter olmalı")
    transaction.category_id, transaction.category_source = category, "user"
    session.flush()
    if pattern:
        session.execute(
            insert(CategoryRule)
            .values(id=uuid.uuid4(), org_id=context.org_id, pattern=pattern, category_id=category)
            .on_conflict_do_update(index_elements=["org_id", "pattern"], set_={"category_id": category})
        )
        apply_rules(session, context.org_id)
    scan(session, context.org_id)  # categories decide what a payment is compared with
    name = session.scalar(select(Counterparty.name).where(Counterparty.id == transaction.counterparty_id))
    return _out(transaction, name)
