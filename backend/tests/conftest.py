import os
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
from dotenv import dotenv_values
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[2]
ENV = {**dotenv_values(ROOT / ".env"), **os.environ}

# Point the application at the test database before any app module reads settings.
os.environ["DATABASE_URL"] = ENV["TEST_DATABASE_URL"]
os.environ["MIGRATION_DATABASE_URL"] = ENV["TEST_MIGRATION_DATABASE_URL"]
os.environ["QUERY_DATABASE_URL"] = ENV["TEST_QUERY_DATABASE_URL"]
os.environ["JWT_SECRET"] = ENV["JWT_SECRET"]
os.environ["FIELD_KEY"] = ENV["FIELD_KEY"]
os.environ["ANTHROPIC_API_KEY"] = ""  # tests never call the real API


@pytest.fixture
def owner_conn():
    engine = create_engine(os.environ["MIGRATION_DATABASE_URL"])
    with engine.connect() as conn:
        yield conn
    engine.dispose()


@pytest.fixture
def app_conn():
    engine = create_engine(os.environ["DATABASE_URL"])
    with engine.connect() as conn:
        yield conn
    engine.dispose()


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="session", autouse=True)
def migrated_database():
    from alembic import command
    from alembic.config import Config

    command.upgrade(Config(str(ROOT / "backend" / "alembic.ini")), "head")


@pytest.fixture(autouse=True)
def clean_database(migrated_database):
    yield
    engine = create_engine(os.environ["MIGRATION_DATABASE_URL"])
    with engine.begin() as conn:
        conn.execute(text("truncate organizations, users, memberships, accounts, categories, category_rules, "
                          "counterparties, uploads, transactions, query_grants, audit_log, anomalies, documents, "
                          "document_chunks cascade"))
    engine.dispose()


@pytest.fixture
def app_engine():
    engine = create_engine(os.environ["DATABASE_URL"])
    yield engine
    engine.dispose()


@pytest.fixture
def two_orgs(app_engine):
    from app.db import set_context
    from app.models import Account, Membership, Organization, User

    created = []
    for letter in "AB":
        ids = SimpleNamespace(org_id=uuid.uuid4(), user_id=uuid.uuid4())
        with Session(app_engine) as s, s.begin():
            set_context(s, user_id=ids.user_id, org_id=ids.org_id)
            s.add(User(id=ids.user_id, email=f"{letter.lower()}@example.com", password_hash="x"))
            s.add(Organization(id=ids.org_id, name=f"Org {letter}"))
            s.flush()
            s.add(Membership(org_id=ids.org_id, user_id=ids.user_id, role="owner"))
            s.add(Account(org_id=ids.org_id, name=f"Account {letter}", opening_balance=0))
        created.append(ids)
    return created


@pytest.fixture
def owner(client):
    from helpers import register

    return register(client, "owner@x.com", "Acme")


@pytest.fixture
def other(client):
    from helpers import register

    return register(client, "other@x.com", "Other")


@pytest.fixture(autouse=True)
def fresh_rate_limits():
    from app import ratelimit

    ratelimit.questions.reset()
    ratelimit.failed_logins.reset()
