import uuid
from datetime import date, timedelta
from decimal import Decimal

from app.insights.anomaly import Payment, detect

START = date(2026, 1, 1)


def pay(amount, day=0, group="elektrik", payee="elektrik a.s."):
    return Payment(uuid.uuid4(), START + timedelta(days=day), Decimal(str(amount)), group, payee)


def usual(amounts, **extra):
    return [pay(amount, day=30 * n, **extra) for n, amount in enumerate(amounts)]


BILLS = [-90, -95, -100, -100, -105, -110, -98, -102]


def test_large_payment_is_an_outlier():
    big = pay(-400, day=400)
    [finding] = detect(usual(BILLS) + [big])
    assert (finding.transaction_id, finding.kind, finding.related_id) == (big.id, "outlier", None)
    assert (finding.baseline, finding.score) == (Decimal("100.00"), Decimal("4.00"))


def test_small_amount_and_modest_rise_are_not_flagged():
    assert detect(usual(BILLS) + [pay(-1, day=400), pay(-140, day=430)]) == []


def test_group_needs_eight_payments():
    assert detect(usual(BILLS[:6]) + [pay(-900, day=400)]) == []
    assert len(detect(usual(BILLS[:7]) + [pay(-900, day=400)])) == 1


def test_income_is_ignored():
    sales = usual([100] * 9) + [pay(10000, day=400), pay(10000, day=401)]
    assert detect(sales) == []


def test_groups_are_judged_separately():
    rent = usual([-5000] * 9, group="kira", payee="ev sahibi")
    assert detect(rent + usual(BILLS)) == []


def test_constant_amounts():
    assert detect(usual([-100] * 9) + [pay(-110, day=400)]) == []
    assert len(detect(usual([-100] * 9) + [pay(-200, day=400)])) == 1


def test_same_amount_same_payee_within_three_days_is_duplicate():
    first, second = pay(-750, day=3), pay(-750, day=6)
    [finding] = detect([second, first])
    assert (finding.transaction_id, finding.kind, finding.related_id) == (second.id, "duplicate", first.id)
    assert finding.baseline == Decimal("750.00")


def test_four_days_apart_or_another_payee_or_amount_is_not():
    assert detect([pay(-750, day=3), pay(-750, day=7)]) == []
    assert detect([pay(-750, day=3), pay(-750, day=3, payee="başka")]) == []
    assert detect([pay(-750, day=3), pay("-750.01", day=3)]) == []


def test_monthly_fee_is_not_a_duplicate():
    assert detect(usual([-120] * 12)) == []


def test_three_copies_give_two_findings():
    copies = [pay(-80, day=1), pay(-80, day=2), pay(-80, day=3)]
    assert [f.related_id for f in detect(copies)] == [copies[0].id, copies[1].id]


def test_huge_ratio_score_is_capped():
    [finding] = detect(usual([-0.01] * 8) + [pay("-9000000000000000.00", day=400)])
    assert finding.score == Decimal("9999999999999999.99")  # the most the column holds
