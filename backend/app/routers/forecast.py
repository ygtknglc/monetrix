import uuid
from datetime import date
from decimal import Decimal

from fastapi import APIRouter
from sqlalchemy import func, select

from app.deps import Org
from app.insights.forecast import Movement, Point, forecast
from app.models import Account, Counterparty, Transaction
from app.routers.accounts import get_account

router = APIRouter(tags=["forecast"])
HORIZONS = (30, 60, 90)
STALE_AFTER_DAYS = 45


@router.get("/forecast")
def read_forecast(context: Org, account_id: uuid.UUID | None = None) -> dict:
    accounts = [Account.org_id == context.org_id]
    transactions = [Transaction.org_id == context.org_id]
    if account_id:
        get_account(context, account_id)
        accounts.append(Account.id == account_id)
        transactions.append(Transaction.account_id == account_id)
    opening = context.session.scalar(select(func.sum(Account.opening_balance)).where(*accounts)) or Decimal(0)
    rows = context.session.execute(
        select(Transaction.booked_on, Transaction.amount, Transaction.description, Counterparty.name)
        .outerjoin(Counterparty, Counterparty.id == Transaction.counterparty_id)
        .where(*transactions)
        .order_by(Transaction.booked_on, Transaction.id)
    )
    result = forecast(opening, [Movement(*row) for row in rows])
    ok = result.status == "ok"
    return {
        "status": result.status,
        "as_of": result.as_of,
        "stale": result.as_of is not None and (date.today() - result.as_of).days > STALE_AFTER_DAYS,
        "balance": str(result.balance),
        "horizons": [{"days": days, **_point(result.at(days))} for days in HORIZONS] if ok else [],
        "series": [_point(point) for point in result.series],
        "recurring": [
            {"label": r.label, "amount": str(r.amount), "cadence": r.cadence, "next_date": r.next_date}
            for r in result.recurring
        ],
        "negative": {name: result.first_below_zero(name) for name in ("expected", "low")},
    }


def _point(point: Point) -> dict:
    return {"date": point.date, "expected": str(point.expected), "low": str(point.low), "high": str(point.high)}
