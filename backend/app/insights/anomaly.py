"""Unusual expenses: unusually large ones within a group, and apparent double payments."""

import statistics
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

MINIMUM_GROUP = 8
ROBUST_Z = Decimal("3.5")
PRACTICAL = Decimal("1.5")  # statistically odd but only slightly larger is not worth anyone's time
DUPLICATE_DAYS = 3
MAX_SCORE = Decimal("9999999999999999.99")  # NUMERIC(18, 2)


@dataclass
class Payment:
    id: uuid.UUID
    booked_on: date
    amount: Decimal
    group: str  # what it is compared with
    payee: str


@dataclass
class Finding:
    transaction_id: uuid.UUID
    kind: str  # 'outlier' or 'duplicate'
    baseline: Decimal  # the usual amount, or the repeated one
    score: Decimal  # multiple of the baseline
    related_id: uuid.UUID | None = None


def detect(payments: list[Payment]) -> list[Finding]:
    expenses = sorted((p for p in payments if p.amount < 0), key=lambda p: p.booked_on)
    return _outliers(expenses) + _duplicates(expenses)


def _outliers(expenses: list[Payment]) -> list[Finding]:
    groups = defaultdict(list)
    for payment in expenses:
        groups[payment.group].append(payment)
    findings = []
    for members in groups.values():
        if len(members) < MINIMUM_GROUP:
            continue
        amounts = [-p.amount for p in members]
        median = statistics.median(amounts)
        spread = statistics.median([abs(a - median) for a in amounts])  # median absolute deviation
        for payment, amount in zip(members, amounts):
            odd = spread == 0 or Decimal("0.6745") * (amount - median) / spread > ROBUST_Z
            if odd and amount > PRACTICAL * median:
                findings.append(Finding(payment.id, "outlier", _two(median), _two(min(amount / median, MAX_SCORE))))
    return findings


def _duplicates(expenses: list[Payment]) -> list[Finding]:
    previous: dict[tuple[str, Decimal], Payment] = {}
    findings = []
    for payment in expenses:
        key = (payment.payee, payment.amount)
        earlier = previous.get(key)
        if earlier and (payment.booked_on - earlier.booked_on).days <= DUPLICATE_DAYS:
            findings.append(Finding(payment.id, "duplicate", _two(-payment.amount), _two(Decimal(1)), earlier.id))
        previous[key] = payment
    return findings


def _two(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"))
