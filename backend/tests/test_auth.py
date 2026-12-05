import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from sqlalchemy import text

PASSWORD = "correct-horse-battery"


def register(client, email="ali@x.com", password=PASSWORD, org="Acme"):
    return client.post("/auth/register", json={"email": email, "password": password, "org_name": org})


def login(client, email="ali@x.com", password=PASSWORD):
    return client.post("/auth/login", json={"email": email, "password": password})


def test_register_then_login(client):
    created = register(client)
    assert created.status_code == 201
    response = login(client)
    assert response.status_code == 200
    assert response.json()["orgs"] == [{"id": created.json()["org_id"], "name": "Acme", "role": "owner"}]


def test_duplicate_email_case_insensitive(client, owner_conn):
    assert register(client, email="Ali@x.com").status_code == 201
    assert register(client, email="ali@x.com", org="Other").status_code == 409
    assert owner_conn.execute(text("select count(*) from users")).scalar_one() == 1
    assert login(client, email="ALI@x.com").json()["orgs"][0]["name"] == "Acme"


def test_wrong_password_and_unknown_email_look_same(client):
    register(client)
    wrong = login(client, password="wrong-password-123")
    unknown = login(client, email="nobody@x.com")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_short_password_rejected(client):
    assert register(client, password="x" * 11).status_code == 422


def test_password_not_stored_plain(client, owner_conn):
    register(client)
    stored = owner_conn.execute(text("select password_hash from users")).scalar_one()
    assert stored.startswith("$argon2")


def test_token_roundtrip():
    from app.security import create_token, decode_token

    user_id = uuid.uuid4()
    assert decode_token(create_token(user_id)) == user_id


@pytest.mark.parametrize("kind", ["expired", "wrong_key", "garbage", "no_expiry"])
def test_expired_and_tampered_token_rejected(kind):
    from app.config import get_settings
    from app.security import InvalidToken, decode_token

    key = get_settings().jwt_secret
    claims = {"sub": str(uuid.uuid4()), "exp": datetime.now(UTC) + timedelta(minutes=5)}
    if kind == "expired":
        claims["exp"] = datetime.now(UTC) - timedelta(minutes=1)
    if kind == "wrong_key":
        key = "k" * 48
    if kind == "no_expiry":
        del claims["exp"]
    token = "garbage" if kind == "garbage" else jwt.encode(claims, key, algorithm="HS256")
    with pytest.raises(InvalidToken):
        decode_token(token)


def bearer(response):
    return {"Authorization": f"Bearer {response.json()['token']}"}


def test_logout_revokes_every_token_of_that_user_only(client):
    created = register(client)
    org = {"X-Org-Id": created.json()["org_id"]}
    first, second = bearer(created), bearer(login(client))
    other = register(client, email="veli@x.com", org="Other")
    assert client.post("/auth/logout", headers=first).status_code == 204
    for token in (first, second):
        assert client.get("/accounts", headers={**token, **org}).status_code == 401
        assert client.post("/auth/logout", headers=token).status_code == 401
    assert client.get("/accounts", headers={**bearer(other), "X-Org-Id": other.json()["org_id"]}).status_code == 200
    assert client.get("/accounts", headers={**bearer(login(client)), **org}).status_code == 200


def test_logout_needs_a_token(client):
    assert client.post("/auth/logout").status_code == 401
