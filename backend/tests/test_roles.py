import pytest
from cryptography.fernet import Fernet
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError


@pytest.mark.parametrize("role", ["finance_app", "finance_query"])
def test_runtime_roles_cannot_bypass_rls(owner_conn, role):
    row = owner_conn.execute(
        text("select rolsuper, rolbypassrls, rolcreaterole from pg_roles where rolname=:r"),
        {"r": role},
    ).one()
    assert tuple(row) == (False, False, False)


def test_app_role_cannot_create_tables(app_conn):
    with pytest.raises(ProgrammingError):
        app_conn.execute(text("create table x(i int)"))


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_short_jwt_secret_rejected():
    from app.config import Settings

    with pytest.raises(ValidationError):
        Settings(jwt_secret="short", database_url="x", migration_database_url="x", query_database_url="x", field_key="x")


def test_api_settings_do_not_need_owner_credentials(monkeypatch):
    from app.config import Settings

    monkeypatch.delenv("MIGRATION_DATABASE_URL", raising=False)
    key = Fernet.generate_key().decode()
    settings = Settings(_env_file=None, jwt_secret="s" * 32, database_url="x", query_database_url="x", field_key=key)
    assert settings.database_url == "x"


def test_invalid_field_key_rejected_at_startup():
    from app.config import Settings

    with pytest.raises(ValidationError, match="Fernet"):
        Settings(_env_file=None, jwt_secret="s" * 32, database_url="x", query_database_url="x", field_key="change-me")
