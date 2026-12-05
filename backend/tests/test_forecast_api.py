from datetime import date, timedelta

import pytest

from helpers import add_viewer, new_account, statement, upload
from scripts.generate_demo import generate


@pytest.fixture
def demo(client, owner):
    account = new_account(client, owner, opening="150000")
    assert upload(client, owner, account, generate(seed=1).encode()).status_code == 201
    return account


def get(client, headers, **params):
    return client.get("/forecast", headers=headers, params=params)


def history(client, headers, account, end, days=120):
    rows = [((end - timedelta(days=n)).strftime("%d.%m.%Y"), "satış", "10,00", "Banka") for n in range(0, days, 3)]
    assert upload(client, headers, account, statement(*rows)).status_code == 201


def test_forecast_for_demo_data(client, owner, demo):
    body = get(client, owner).json()
    assert body["status"] == "ok"
    assert [h["days"] for h in body["horizons"]] == [30, 60, 90]
    assert len(body["series"]) == 90 and body["series"][29]["expected"] == body["horizons"][0]["expected"]
    first = body["horizons"][0]
    assert float(first["low"]) < float(first["expected"]) < float(first["high"])
    assert first["date"] == str(date.fromisoformat(body["as_of"]) + timedelta(days=30))
    rent = next(r for r in body["recurring"] if r["label"] == "Örnek Gayrimenkul")
    assert (rent["amount"], rent["cadence"]) == ("-28000.00", "monthly")
    assert set(body["negative"]) == {"expected", "low"}


def test_balance_matches_dashboard(client, owner, demo):
    dashboard = client.get("/dashboard/balance", headers=owner).json()
    assert get(client, owner).json()["balance"] == dashboard[-1]["balance"]


def test_account_filter(client, owner, demo):
    other = new_account(client, owner, opening="5")
    history(client, owner, other, date(2026, 11, 20))
    body = get(client, owner, account_id=other).json()
    assert body["balance"] == "405.00" and body["as_of"] == "2026-11-20"
    assert {r["label"] for r in body["recurring"]} <= {"Banka"}


def test_other_orgs_account_is_404(client, owner, other, demo):
    assert get(client, other, account_id=demo).status_code == 404
    assert get(client, other).json()["balance"] == "0.00"


def test_viewer_can_read(client, owner, demo):
    assert get(client, add_viewer(client, owner)).json()["status"] == "ok"


def test_empty_org_and_short_history(client, owner):
    empty = get(client, owner).json()
    assert (empty["status"], empty["as_of"], empty["series"], empty["horizons"]) == ("insufficient_history", None, [], [])
    account = new_account(client, owner)
    history(client, owner, account, date.today(), days=40)
    assert get(client, owner).json()["status"] == "insufficient_history"


@pytest.mark.parametrize("age, stale", [(10, False), (45, False), (46, True)])
def test_stale_flag(client, owner, age, stale):
    history(client, owner, new_account(client, owner), date.today() - timedelta(days=age))
    assert get(client, owner).json()["stale"] is stale
