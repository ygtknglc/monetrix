"""Which bank payment settled which invoice. Deterministic, no model: see docs/invoice-matching.md."""

import re
import uuid
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from app.categorize.rules import fold

EARLY = timedelta(days=3)
LATE = timedelta(days=60)
TERM = timedelta(days=30)  # assumed when the invoice has no due date


@dataclass(frozen=True)
class Invoice:
    id: uuid.UUID
    vendor: str
    amount: Decimal
    issued_on: date
    due_on: date | None
    confirmed: uuid.UUID | None = None  # the payment the owner confirmed
    rejected: frozenset[uuid.UUID] = frozenset()


@dataclass(frozen=True)
class Payment:
    id: uuid.UUID
    booked_on: date
    amount: Decimal  # negative: money out
    description: str
    counterparty: str | None


@dataclass
class Match:
    status: str  # 'paid', 'possible', 'open' or 'overdue'
    confirmed: bool = False
    candidates: list[Payment] = field(default_factory=list)


def _words(value: str) -> list[str]:
    return re.findall(r"\w+", fold(value))


def _names(invoice: Invoice, payment: Payment) -> bool:
    words = _words(invoice.vendor)
    first = next((word for word in words if len(word) >= 3), None)
    return first is not None and first in _words(f"{payment.counterparty or ''} {payment.description}")


def match(invoices: list[Invoice], payments: list[Payment], today: date) -> dict[uuid.UUID, Match]:
    by_id = {payment.id: payment for payment in payments}
    used = {invoice.confirmed for invoice in invoices if invoice.confirmed}
    free = [payment for payment in payments if payment.id not in used]
    candidates, named = {}, {}
    for invoice in invoices:
        if invoice.confirmed:
            continue
        last = (invoice.due_on or invoice.issued_on + TERM) + LATE
        candidates[invoice.id] = [
            payment for payment in free
            if payment.amount == -invoice.amount
            and invoice.issued_on - EARLY <= payment.booked_on <= last
            and payment.id not in invoice.rejected
        ]
        named[invoice.id] = [payment for payment in candidates[invoice.id] if _names(invoice, payment)]
    claims = Counter(payment.id for found in named.values() for payment in found)

    result = {}
    for invoice in invoices:
        if invoice.confirmed:
            paid = [by_id[invoice.confirmed]] if invoice.confirmed in by_id else []
            result[invoice.id] = Match("paid", True, paid)
            continue
        sure = named[invoice.id]
        if len(sure) == 1 and claims[sure[0].id] == 1:
            result[invoice.id] = Match("paid", candidates=sure)
        elif candidates[invoice.id]:
            result[invoice.id] = Match("possible", candidates=candidates[invoice.id])
        else:
            late = today > (invoice.due_on or invoice.issued_on + TERM)
            result[invoice.id] = Match("overdue" if late else "open")
    return result
