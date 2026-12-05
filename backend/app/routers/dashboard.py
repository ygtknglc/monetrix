import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select

from app.deps import Org
from app.models import Account, Category, Transaction
from app.routers.accounts import get_account
from app.routers.transactions import MONTH, month_range

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


class Scope:
    """The transactions a dashboard request covers: organization, optional account, trailing months."""

    def __init__(
        self, context: Org, account_id: uuid.UUID | None = None,
        months: Annotated[int, Query(ge=1, le=60)] = 12,
    ):
        self.context, self.months = context, months
        self.filters = [Transaction.org_id == context.org_id]
        self.accounts = [Account.org_id == context.org_id]
        if account_id:
            get_account(context, account_id)
            self.filters.append(Transaction.account_id == account_id)
            self.accounts.append(Account.id == account_id)
        self.last = context.session.scalar(select(func.max(Transaction.booked_on)).where(*self.filters))

    def window(self) -> list[date]:
        """First day of each month, ending at the month of the latest transaction."""
        end = self.last.year * 12 + self.last.month - 1
        return [date(n // 12, n % 12 + 1, 1) for n in range(end - self.months + 1, end + 1)]


Scoped = Annotated[Scope, Depends(Scope, scope="function")]


def _money(value: Decimal | None) -> str:
    return f"{value or Decimal(0):.2f}"


def _not_transfer():
    return or_(Category.kind.is_(None), Category.kind != "transfer")


@router.get("/monthly")
def monthly(scope: Scoped) -> list[dict]:
    if scope.last is None:
        return []
    window = scope.window()
    month = func.to_char(Transaction.booked_on, "YYYY-MM")
    rows = scope.context.session.execute(
        select(
            month,
            func.sum(Transaction.amount).filter(Transaction.amount > 0),
            -func.sum(Transaction.amount).filter(Transaction.amount < 0),
        )
        .outerjoin(Category, Category.id == Transaction.category_id)
        .where(*scope.filters, _not_transfer(), Transaction.booked_on >= window[0])
        .group_by(month)
    )
    totals = {key: (income, expense) for key, income, expense in rows}
    return [
        {"month": key, "income": _money(totals.get(key, (0, 0))[0]), "expense": _money(totals.get(key, (0, 0))[1])}
        for key in (f"{first:%Y-%m}" for first in window)
    ]


@router.get("/categories")
def categories(scope: Scoped, month: Annotated[str | None, Query(pattern=MONTH)] = None) -> list[dict]:
    if scope.last is None:
        return []
    if month:
        start, end = month_range(month)
        period = [Transaction.booked_on >= start, Transaction.booked_on < end]
    else:
        period = [Transaction.booked_on >= scope.window()[0]]
    name = func.coalesce(Category.name, "Kategorisiz")
    total = -func.sum(Transaction.amount)
    rows = scope.context.session.execute(
        select(name, total)
        .outerjoin(Category, Category.id == Transaction.category_id)
        .where(*scope.filters, *period, _not_transfer(), Transaction.amount < 0)
        .group_by(name)
        .order_by(total.desc(), name)
    )
    return [{"category": category, "total": _money(value)} for category, value in rows]


@router.get("/balance")
def balance(scope: Scoped) -> list[dict]:
    if scope.last is None:
        return []
    session = scope.context.session
    opening = session.scalar(select(func.sum(Account.opening_balance)).where(*scope.accounts))
    daily = (
        select(Transaction.booked_on.label("day"), func.sum(Transaction.amount).label("change"))
        .where(*scope.filters)
        .group_by(Transaction.booked_on)
        .subquery()
    )
    running = select(daily.c.day, func.sum(daily.c.change).over(order_by=daily.c.day).label("total")).subquery()
    rows = session.execute(select(running).where(running.c.day >= scope.window()[0]).order_by(running.c.day))
    return [{"date": day.isoformat(), "balance": _money(opening + total)} for day, total in rows]
