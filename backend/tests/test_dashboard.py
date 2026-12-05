import pytest
from helpers import add_viewer, new_account, statement, upload


@pytest.fixture
def account(client, owner):
    account_id = new_account(client, owner, opening="1000.00")
    upload(client, owner, account_id, statement(
        ("10.01.2026", "satış", "500,00", ""), ("11.01.2026", "kira", "-200,00", ""),
        ("11.01.2026", "market", "-50,00", ""), ("12.01.2026", "virman", "-100,00", ""),
        ("05.03.2026", "satış mart", "300,00", ""), ("06.03.2026", "kira mart", "-200,00", "")))
    categories = {c["name"]: c["id"] for c in client.get("/categories", headers=owner).json()}
    for item in client.get("/transactions", headers=owner).json()["items"]:
        name = "Kira" if item["description"].startswith("kira") else "Transfer" if item["description"] == "virman" else None
        if name:
            client.patch(f"/transactions/{item['id']}", headers=owner, json={"category_id": categories[name]})
    return account_id


def get(client, headers, path, **params):
    return client.get(f"/dashboard/{path}", headers=headers, params=params)


def test_monthly_fills_gaps_and_excludes_transfers(client, owner, account):
    assert get(client, owner, "monthly", months=3).json() == [
        {"month": "2026-01", "income": "500.00", "expense": "250.00"},
        {"month": "2026-02", "income": "0.00", "expense": "0.00"},
        {"month": "2026-03", "income": "300.00", "expense": "200.00"},
    ]


def test_categories(client, owner, account):
    assert get(client, owner, "categories", month="2026-01").json() == [
        {"category": "Kira", "total": "200.00"}, {"category": "Kategorisiz", "total": "50.00"}]
    assert get(client, owner, "categories").json()[0] == {"category": "Kira", "total": "400.00"}


def test_balance_includes_opening_and_transfers(client, owner, account):
    assert get(client, owner, "balance").json() == [
        {"date": "2026-01-10", "balance": "1500.00"}, {"date": "2026-01-11", "balance": "1250.00"},
        {"date": "2026-01-12", "balance": "1150.00"}, {"date": "2026-03-05", "balance": "1450.00"},
        {"date": "2026-03-06", "balance": "1250.00"},
    ]
    # The window hides older points but the balance still includes them.
    assert get(client, owner, "balance", months=1).json()[0] == {"date": "2026-03-05", "balance": "1450.00"}


@pytest.mark.parametrize("path", ["monthly", "categories", "balance"])
def test_empty_org_and_foreign_account(client, owner, other, account, path):
    assert get(client, other, path).json() == []
    assert get(client, other, path, account_id=account).status_code == 404
    assert get(client, owner, path, months=61).status_code == 422


def test_viewer_can_read(client, owner, account):
    assert get(client, add_viewer(client, owner), "monthly").status_code == 200
