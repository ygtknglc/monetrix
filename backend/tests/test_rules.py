import pytest
from helpers import add_viewer, new_account, statement, upload

RENT = ("01.01.2026", "ŞİŞLİ KİRA ÖDEMESİ", "-1.000,00", "")
SALE = ("02.01.2026", "Satış tahsilatı", "500,00", "")


@pytest.fixture
def account(client, owner):
    return new_account(client, owner)


def categories(client, headers):
    return {c["name"]: c["id"] for c in client.get("/categories", headers=headers).json()}


def listed(client, headers, **params):
    return client.get("/transactions", headers=headers, params=params).json()


def by_text(client, headers, needle):
    return next(t for t in listed(client, headers)["items"] if needle in t["description"])


def correct(client, headers, transaction, category, **extra):
    return client.patch(f"/transactions/{transaction['id']}", headers=headers,
                        json={"category_id": categories(client, headers)[category], **extra})


def test_defaults_seeded_once(client, owner):
    first, second = categories(client, owner), categories(client, owner)
    assert first == second and len(first) == 13 and "Transfer" in first


def test_correction_creates_rule_and_applies(client, owner, account):
    upload(client, owner, account, statement(RENT, ("01.02.2026", "şişli kira şubat", "-1.000,00", "")))
    response = correct(client, owner, by_text(client, owner, "ÖDEMESİ"), "Kira", rule_pattern="Şişli Kira")
    assert response.status_code == 200 and response.json()["category_source"] == "user"
    assert by_text(client, owner, "şubat")["category_source"] == "rule"
    assert listed(client, owner, uncategorized=True)["total"] == 0


def test_upload_applies_rules_with_turkish_case_matching(client, owner, account):
    upload(client, owner, account, statement(RENT))
    correct(client, owner, by_text(client, owner, "ÖDEMESİ"), "Kira", rule_pattern="sisli kira")
    upload(client, owner, account, statement(("05.03.2026", "Şişli KIRA mart", "-1,00", "")))
    assert by_text(client, owner, "mart")["category_id"] == categories(client, owner)["Kira"]


def test_rule_respects_direction(client, owner, account):
    upload(client, owner, account, statement(RENT))
    correct(client, owner, by_text(client, owner, "ÖDEMESİ"), "Kira", rule_pattern="kira")
    upload(client, owner, account, statement(("05.03.2026", "kira iadesi", "10,00", "")))
    assert by_text(client, owner, "iadesi")["category_id"] is None


def test_longest_pattern_wins(client, owner, account):
    upload(client, owner, account, statement(("01.01.2026", "aaa", "-1,00", ""), ("01.01.2026", "bbb", "-1,00", "")))
    correct(client, owner, by_text(client, owner, "aaa"), "Faturalar", rule_pattern="elektrik")
    correct(client, owner, by_text(client, owner, "bbb"), "Kira", rule_pattern="elektrik depo kirası")
    upload(client, owner, account, statement(("02.01.2026", "ELEKTRİK DEPO KİRASI", "-1,00", "")))
    assert by_text(client, owner, "DEPO")["category_id"] == categories(client, owner)["Kira"]


def test_user_choice_never_overwritten(client, owner, account):
    upload(client, owner, account, statement(RENT, ("01.02.2026", "şişli kira şubat", "-1,00", "")))
    correct(client, owner, by_text(client, owner, "şubat"), "Faturalar")
    correct(client, owner, by_text(client, owner, "ÖDEMESİ"), "Kira", rule_pattern="şişli")
    assert by_text(client, owner, "şubat")["category_id"] == categories(client, owner)["Faturalar"]


def test_list_filters(client, owner, account):
    upload(client, owner, account, statement(RENT, SALE, ("01.02.2026", "x", "-1,00", "Acme")))
    january = listed(client, owner, month="2026-01")
    assert january["total"] == 2 and january["items"][0]["booked_on"] == "2026-01-02"
    assert listed(client, owner, limit=1)["items"][0]["counterparty"] == "Acme"
    assert client.get("/transactions", headers=owner, params={"month": "2026-13"}).status_code == 422
    assert client.get("/transactions", headers=owner, params={"limit": 201}).status_code == 422


def test_other_orgs_category_422_and_transaction_404(client, owner, other, account):
    upload(client, owner, account, statement(RENT))
    mine = by_text(client, owner, "ÖDEMESİ")
    foreign = categories(client, other)["Kira"]
    patch = client.patch(f"/transactions/{mine['id']}", headers=owner, json={"category_id": foreign})
    assert patch.status_code == 422
    stolen = client.patch(f"/transactions/{mine['id']}", headers=other, json={"category_id": foreign})
    assert stolen.status_code == 404
    assert listed(client, other)["total"] == 0


def test_viewer_cannot_patch(client, owner, account):
    upload(client, owner, account, statement(RENT))
    viewer = add_viewer(client, owner)
    assert correct(client, viewer, by_text(client, viewer, "ÖDEMESİ"), "Kira").status_code == 403


@pytest.mark.parametrize("pattern", ["ab", "   a   "])
def test_short_pattern_422(client, owner, account, pattern):
    upload(client, owner, account, statement(RENT))
    assert correct(client, owner, by_text(client, owner, "ÖDEMESİ"), "Kira", rule_pattern=pattern).status_code == 422
