"""Cash forecast from recurring payments plus the average of everything else. No model is involved.

The band is an 80% interval under a simple assumption: weekly noise is independent and roughly
normal. It describes past variation and knows nothing about changes the business has not shown yet.
"""

import calendar
import math
import re
import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from app.categorize.rules import normalize

MINIMUM_HISTORY_DAYS = 90
LOOKBACK_DAYS = 365
Z80 = 1.2816
_CADENCES = {"weekly": (7, 6, 8), "monthly": (30, 26, 35)}  # period, shortest and longest accepted gap


@dataclass
class Movement:
    booked_on: date
    amount: Decimal
    description: str
    counterparty: str | None


@dataclass
class Recurring:
    label: str
    amount: Decimal
    cadence: str  # 'weekly' or 'monthly'
    next_date: date


@dataclass
class Point:
    date: date
    expected: Decimal
    low: Decimal
    high: Decimal


@dataclass
class Forecast:
    status: str  # 'ok' or 'insufficient_history'
    as_of: date | None
    balance: Decimal
    series: list[Point] = field(default_factory=list)
    recurring: list[Recurring] = field(default_factory=list)

    def at(self, days: int) -> Point:
        return self.series[days - 1]

    def first_below_zero(self, name: str) -> date | None:
        return next((point.date for point in self.series if getattr(point, name) < 0), None)


def forecast(opening: Decimal, movements: list[Movement], horizon: int = 90) -> Forecast:
    balance = _money(opening + sum((m.amount for m in movements), Decimal(0)))
    if not movements:
        return Forecast("insufficient_history", None, balance)
    first = min(m.booked_on for m in movements)
    as_of = max(m.booked_on for m in movements)
    if (as_of - first).days + 1 < MINIMUM_HISTORY_DAYS:
        return Forecast("insufficient_history", as_of, balance)

    end = as_of + timedelta(days=horizon)
    recurring, due, others = [], defaultdict(list), []
    for group in _groups(movements):
        found = _recurrence(group, as_of)
        if found is None:
            others += group
            continue
        cadence, amount, spread, day = found
        dates = _schedule(cadence, day, group[-1].booked_on, as_of, end)
        label = group[-1].counterparty or group[-1].description
        recurring.append(Recurring(label, _money(amount), cadence, dates[0]))
        for when in dates:
            due[when].append((float(amount), spread**2))

    weeks = _weekly_totals(others, max(first, as_of - timedelta(days=LOOKBACK_DAYS - 1)), as_of)
    mean, deviation = statistics.mean(weeks), statistics.stdev(weeks)

    series, scheduled, variance = [], 0.0, 0.0
    for days in range(1, horizon + 1):
        when = as_of + timedelta(days=days)
        for amount, spread in due.get(when, ()):
            scheduled += amount
            variance += spread
        passed = days / 7
        expected = float(balance) + scheduled + mean * passed
        # noise of the coming weeks, uncertainty of the average itself, and varying recurring amounts
        half = Z80 * math.sqrt(deviation**2 * passed + deviation**2 / len(weeks) * passed**2 + variance)
        series.append(Point(when, _money(expected), _money(expected - half), _money(expected + half)))
    recurring.sort(key=lambda r: (r.next_date, r.label))
    return Forecast("ok", as_of, balance, series, recurring)


def _money(value: Decimal | float) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"))


def _groups(movements: list[Movement]) -> list[list[Movement]]:
    """Payments that look like the same thing: same payee, same text apart from numbers, same direction."""
    groups = defaultdict(list)
    for movement in sorted(movements, key=lambda m: m.booked_on):
        text = normalize(re.sub(r"[0-9]+", " ", movement.description))
        groups[normalize(movement.counterparty or ""), text, movement.amount > 0].append(movement)
    return list(groups.values())


def _recurrence(group: list[Movement], as_of: date) -> tuple[str, float, float, int] | None:
    """(cadence, typical amount, spread of the amount, usual day of month), or None."""
    if len(group) < 3:
        return None
    gaps = [(b.booked_on - a.booked_on).days for a, b in zip(group, group[1:])]
    for cadence, (period, shortest, longest) in _CADENCES.items():
        regular = sum(shortest <= gap <= longest for gap in gaps) >= 0.8 * len(gaps)
        if regular and (as_of - group[-1].booked_on).days <= 1.5 * period:
            recent = [float(m.amount) for m in group[-6:]]
            days = Counter(m.booked_on.day for m in reversed(group))  # ties go to the latest
            return cadence, statistics.median(recent), statistics.stdev(recent), days.most_common(1)[0][0]
    return None


def _schedule(cadence: str, day: int, last: date, as_of: date, end: date) -> list[date]:
    """Expected dates after `as_of`; one that is already overdue is expected the next day."""
    dates, step = [], -1
    while True:
        step += 1
        if cadence == "weekly":
            when = last + timedelta(weeks=step)
        else:
            year, month = divmod(last.year * 12 + last.month - 1 + step, 12)
            when = date(year, month + 1, min(day, calendar.monthrange(year, month + 1)[1]))
        # A date this close to the last payment is the one it already settled, paid early or late
        # (a weekend can move it across the end of a month).
        if (when - last).days < _CADENCES[cadence][0] // 2:
            continue
        when = max(when, as_of + timedelta(days=1))
        if when > end and dates:
            return dates
        if when not in dates:
            dates.append(when)
        if when > end:
            return dates


def _weekly_totals(movements: list[Movement], start: date, as_of: date) -> list[float]:
    """Totals of whole weeks counted back from `as_of`; a week without movements counts as zero."""
    totals = [0.0] * (((as_of - start).days + 1) // 7)
    for movement in movements:
        index = (as_of - movement.booked_on).days // 7
        if 0 <= index < len(totals):
            totals[index] += float(movement.amount)
    return totals
