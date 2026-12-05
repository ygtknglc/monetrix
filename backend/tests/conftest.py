import os
from pathlib import Path

import pytest
from dotenv import dotenv_values
from sqlalchemy import create_engine

ROOT = Path(__file__).resolve().parents[2]
ENV = {**dotenv_values(ROOT / ".env"), **os.environ}

# Point the application at the test database before any app module reads settings.
os.environ["DATABASE_URL"] = ENV["TEST_DATABASE_URL"]
os.environ["MIGRATION_DATABASE_URL"] = ENV["TEST_MIGRATION_DATABASE_URL"]
os.environ["JWT_SECRET"] = ENV["JWT_SECRET"]
os.environ["FIELD_KEY"] = ENV["FIELD_KEY"]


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
