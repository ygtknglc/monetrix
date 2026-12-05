import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

PASSWORD = "correct-horse-battery"
IBAN = "TR330006100519786457841326"


def register(client, email, org):
    body = client.post("/auth/register", json={"email": email, "password": PASSWORD, "org_name": org}).json()
    return {"Authorization": f"Bearer {body['token']}", "X-Org-Id": body["org_id"]}


@pytest.fixture
def owner_a(client):
    return register(client, "a@x.com", "A")


@pytest.fixture
def owner_b(client):
    return register(client, "b@x.com", "B")


def create(client, headers, **overrides):
    return client.post("/accounts", headers=headers, json={"name": "Main", "opening_balance": "100.50", **overrides})


def add_viewer(client, owner, email="v@x.com"):
    viewer = register(client, email, "V")
    response = client.post("/members", headers=owner, json={"email": email, "role": "viewer"})
    assert response.status_code == 201
    return {**viewer, "X-Org-Id": owner["X-Org-Id"]}, response.json()["user_id"]


def test_owner_creates_and_lists_account(client, owner_a):
    created = create(client, owner_a, iban=IBAN)
    assert created.status_code == 201
    listed = client.get("/accounts", headers=owner_a)
    assert listed.json()[0]["iban_masked"] == "TR33" + "*" * 18 + "1326"
    assert listed.json()[0]["opening_balance"] == "100.50"
    assert IBAN not in created.text + listed.text


def test_iban_encrypted_at_rest(client, owner_a, app_engine):
    from app.db import set_context

    create(client, owner_a, iban=IBAN)
    with Session(app_engine) as s, s.begin():
        set_context(s, org_id=owner_a["X-Org-Id"])
        stored = s.execute(text("select iban_encrypted from accounts")).scalar_one()
    assert IBAN not in stored


def test_iban_normalized(client, owner_a):
    response = create(client, owner_a, iban="tr33 0006 1005 1978 6457 8413 26")
    assert response.status_code == 201
    assert response.json()["iban_masked"].startswith("TR33")


@pytest.mark.parametrize("iban", ["TR340006100519786457841326", "DE89370400440532013000", "TR33", "abc"])
def test_bad_iban_422(client, owner_a, iban):
    assert create(client, owner_a, iban=iban).status_code == 422


@pytest.mark.parametrize("balance", ["1.005", "NaN", "Infinity", "12345678901234567.00"])
def test_balance_three_decimals_422(client, owner_a, balance):
    assert create(client, owner_a, opening_balance=balance).status_code == 422


def test_foreign_org_header_403(client, owner_a, owner_b):
    create(client, owner_b)
    spoofed = {**owner_a, "X-Org-Id": owner_b["X-Org-Id"]}
    assert client.get("/accounts", headers=spoofed).status_code == 403
    assert create(client, spoofed).status_code == 403
    assert client.get("/accounts", headers=owner_a).json() == []


@pytest.mark.parametrize("org_header", [None, "not-a-uuid"])
def test_missing_or_bad_org_header_403(client, owner_a, org_header):
    headers = {"Authorization": owner_a["Authorization"]}
    if org_header:
        headers["X-Org-Id"] = org_header
    assert client.get("/accounts", headers=headers).status_code == 403


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer garbage"}])
def test_missing_token_401(client, headers):
    assert client.get("/accounts", headers=headers).status_code == 401


def test_viewer_can_read_not_write(client, owner_a):
    viewer, viewer_id = add_viewer(client, owner_a)
    assert client.get("/accounts", headers=viewer).status_code == 200
    assert create(client, viewer).status_code == 403
    assert client.post("/members", headers=viewer, json={"email": "a@x.com", "role": "owner"}).status_code == 403
    assert client.delete(f"/members/{viewer_id}", headers=viewer).status_code == 403


def test_removed_member_token_403(client, owner_a):
    viewer, viewer_id = add_viewer(client, owner_a)
    assert client.delete(f"/members/{viewer_id}", headers=owner_a).status_code == 204
    assert client.get("/accounts", headers=viewer).status_code == 403


def test_member_errors(client, owner_a, owner_b):
    unknown = client.post("/members", headers=owner_a, json={"email": "no@x.com", "role": "viewer"})
    assert unknown.status_code == 404
    add_viewer(client, owner_a)
    again = client.post("/members", headers=owner_a, json={"email": "v@x.com", "role": "viewer"})
    assert again.status_code == 409
    outsider = client.post("/members", headers=owner_a, json={"email": "b@x.com", "role": "admin"})
    assert outsider.status_code == 422


def test_cannot_remove_last_owner(client, owner_a):
    from app.security import decode_token

    user_id = decode_token(owner_a["Authorization"].split()[1])
    assert client.delete(f"/members/{user_id}", headers=owner_a).status_code == 409
