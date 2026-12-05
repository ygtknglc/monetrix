import statistics
from datetime import date, timedelta
from decimal import Decimal

from app.ingest.parse import Mapping, parse_rows
from app.ingest.reader import read_rows
from app.insights.forecast import Movement, forecast
from scripts.generate_demo import generate


def move(day, amount, description="x", counterparty=None):
    return Movement(day, Decimal(str(amount)), description, counterparty)


def monthly(months, amount, day=1, description="Kira", year=2026):
    return [move(date(year, month, day), amount, description, "Ev sahibi") for month in months]


def changes(result):
    """date -> expected change on that day"""
    previous = result.balance
    out = {}
    for point in result.series:
        if point.expected != previous:
            out[point.date] = point.expected - previous
        previous = point.expected
    return out


def test_short_history_gives_no_numbers():
    result = forecast(Decimal(100), [move(date(2026, 1, 1), -1), move(date(2026, 3, 30), -1)])  # 89 days
    assert (result.status, result.series, result.recurring) == ("insufficient_history", [], [])
    assert (result.as_of, result.balance) == (date(2026, 3, 30), Decimal("98.00"))
    assert forecast(Decimal(100), [move(date(2026, 1, 1), -1), move(date(2026, 3, 31), -1)]).status == "ok"
    empty = forecast(Decimal(5), [])
    assert (empty.status, empty.as_of, empty.balance) == ("insufficient_history", None, Decimal("5.00"))


def test_monthly_payment_is_detected_and_scheduled():
    result = forecast(Decimal(10000), monthly(range(1, 7), -1000))
    [rent] = result.recurring
    assert (rent.cadence, rent.amount, rent.next_date) == ("monthly", Decimal("-1000.00"), date(2026, 7, 1))
    assert rent.label == "Ev sahibi"
    assert changes(result) == {date(2026, month, 1): Decimal("-1000.00") for month in (7, 8)}
    assert all(point.low == point.expected == point.high for point in result.series)
    assert len(result.series) == 90 and result.at(30).date == result.as_of + timedelta(days=30)


def test_weekly_payment_is_detected():
    rows = [move(date(2026, 1, 5) + timedelta(weeks=n), -70, "Temizlik") for n in range(16)]
    result = forecast(Decimal(5000), rows)
    assert [(r.cadence, r.next_date) for r in result.recurring] == [("weekly", rows[-1].booked_on + timedelta(7))]
    assert result.at(28).expected == result.balance - 280


def test_descriptions_that_differ_only_in_numbers_are_one_payment():
    rows = [move(date(2026, month, 3), -50, f"Abonelik 2026/{month:02d} no {month * 917}") for month in range(1, 6)]
    assert len(forecast(Decimal(0), rows).recurring) == 1


def test_month_end_payment_keeps_its_day():
    days = [date(2025, 10, 31), date(2025, 11, 30), date(2025, 12, 31), date(2026, 1, 31)]
    result = forecast(Decimal(0), [move(day, -100, "Kira") for day in days])
    assert list(changes(result)) == [date(2026, 2, 28), date(2026, 3, 31), date(2026, 4, 30)]


def test_payment_made_early_is_not_charged_twice():
    rows = monthly(range(5, 11), -1000) + [move(date(2026, 10, 30), -1000, "Kira", "Ev sahibi")]  # for November
    result = forecast(Decimal(100000), rows)
    assert list(changes(result))[:2] == [date(2026, 12, 1), date(2027, 1, 1)]


def test_payment_made_late_does_not_skip_the_next_one():
    days = [date(2026, 5, 31), date(2026, 6, 30), date(2026, 7, 31), date(2026, 8, 31), date(2026, 9, 30),
            date(2026, 10, 31), date(2026, 12, 2)]  # the last one is November's
    result = forecast(Decimal(100000), [move(day, -100, "Maaş") for day in days])
    assert list(changes(result))[:2] == [date(2026, 12, 31), date(2027, 1, 31)]


def test_overdue_payment_is_expected_next_day():
    rows = monthly(range(1, 6), -100, day=10) + [move(date(2026, 6, 20), -1, "tek")]
    assert forecast(Decimal(0), rows).recurring[0].next_date == date(2026, 6, 21)


def test_ended_subscription_is_not_projected():
    rows = monthly(range(1, 5), -300, description="Eski abonelik") + [move(date(2026, 8, 15), -1, "tek")]
    assert forecast(Decimal(0), rows).recurring == []


def test_irregular_payments_are_not_recurring():
    days = (1, 3, 20, 24, 55, 120, 121)
    rows = [move(date(2026, 1, 1) + timedelta(days=n), -10, "Rastgele") for n in days]
    assert forecast(Decimal(0), rows).recurring == []


def test_changing_amount_uses_recent_median_and_widens_band():
    amounts = [-900, -100, -110, -120, -130, -140, -150]  # the oldest falls out of the last six
    rows = [move(date(2026, n, 12), amount, "Elektrik") for n, amount in enumerate(amounts, start=1)]
    result = forecast(Decimal(1000), rows)
    assert result.recurring[0].amount == Decimal("-125.00")
    point = result.at(31)  # the next payment is on day 31
    assert point.low < point.expected < point.high


def test_band_contains_expected_and_widens_with_time():
    rows = [move(date(2026, 1, 1) + timedelta(days=n), (n * 37) % 101 - 50, f"satış", "Banka") for n in range(0, 150, 2)]
    result = forecast(Decimal(1000), rows)
    assert all(p.low <= p.expected <= p.high for p in result.series)
    assert result.at(90).high - result.at(90).low > result.at(30).high - result.at(30).low > 0


def test_first_below_zero():
    result = forecast(Decimal(7000), monthly(range(1, 7), -1000))
    assert result.balance == 1000
    assert result.first_below_zero("expected") == date(2026, 8, 1) == result.first_below_zero("low")
    assert forecast(Decimal(100000), monthly(range(1, 7), -1000)).first_below_zero("low") is None


def demo(seed):
    mapping = Mapping(header_row=1, date="Tarih", date_format="dmy", description="Açıklama", decimal=",",
                      amount="Tutar", counterparty="Karşı Taraf")
    rows, _ = parse_rows(read_rows(generate(seed).encode(), "demo.csv"), mapping)
    return [Movement(r.booked_on, r.amount, r.description, r.counterparty) for r in rows]


def backtest(cut, days):
    """Per seed: was the real balance inside the band, and the errors of the forecast and of 'nothing changes'."""
    opening = Decimal(150000)
    for seed in range(1, 41):
        rows = demo(seed)
        result = forecast(opening, [r for r in rows if r.booked_on <= cut(rows)])
        point = result.at(days)
        actual = opening + sum(r.amount for r in rows if r.booked_on <= point.date)
        yield point.low <= actual <= point.high, abs(actual - point.expected), abs(actual - result.balance)


def test_backtest_band_covers_the_last_month():
    inside = sum(hit for hit, _, _ in backtest(lambda rows: max(r.booked_on for r in rows) - timedelta(days=30), 30))
    assert inside >= 26, inside


def test_backtest_beats_assuming_no_change_when_large_payments_are_due():
    # Over a whole month the synthetic business roughly breaks even, so "nothing changes" is hard to beat
    # there. The forecast has to earn its keep inside the month, when rent and salaries fall due.
    results = list(backtest(lambda rows: date(2026, 10, 31), 8))
    forecast_error, no_change = (statistics.mean(r[i] for r in results) for i in (1, 2))
    assert forecast_error < no_change * Decimal("0.6"), (forecast_error, no_change)
