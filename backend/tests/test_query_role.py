"""The database layer must hold even if the SQL guard is bypassed: these tests run raw SQL."""

import os

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.db import set_context
from test_data_rls import seed

VIEWS = ("reporting.transactions", "reporting.accounts")


@pytest.fixture
def query_engine():
    engine = create_engine(os.environ["QUERY_DATABASE_URL"])
    yield engine
    engine.dispose()


@pytest.fixture
def seeded(app_engine, two_orgs):
    for ids in two_orgs:
        created = seed(app_engine, ids.org_id)
        with Session(app_engine) as s, s.begin():
            set_context(s, org_id=ids.org_id)
            s.execute(text("update transactions set category_id = :c, counterparty_id = :p"),
                      {"c": created["category_id"], "p": created["counterparty_id"]})
    return two_orgs


def grant(app_engine, pid, org_id):
    with Session(app_engine) as s, s.begin():
        set_context(s, org_id=org_id)
        s.execute(text("insert into query_grants (pid, org_id) values (:p, :o)"), {"p": pid, "o": org_id})


def accounts(conn):
    return conn.execute(text("select name from reporting.accounts order by name")).scalars().all()


def pid_of(conn):
    return conn.execute(text("select pg_backend_pid()")).scalar_one()


def test_query_sees_nothing_without_grant(query_engine, seeded):
    with query_engine.connect() as conn:
        for view in VIEWS:
            assert conn.execute(text(f"select count(*) from {view}")).scalar_one() == 0


def test_query_sees_only_granted_org(app_engine, query_engine, seeded):
    a, _ = seeded
    with query_engine.connect() as conn:
        grant(app_engine, pid_of(conn), a.org_id)
        assert accounts(conn) == ["Account A"]
        row = conn.execute(text("select account, category, counterparty from reporting.transactions")).one()
        assert tuple(row) == ("Account A", "Kira", "Acme")


@pytest.mark.parametrize("granted", [True, False])
def test_forged_setting_does_not_widen_access(app_engine, query_engine, seeded, granted):
    a, b = seeded
    with query_engine.connect() as conn:
        if granted:
            grant(app_engine, pid_of(conn), a.org_id)
        for name in ("app.org_id", "app.user_id"):
            conn.execute(text("select set_config(:n, :v, true)"), {"n": name, "v": str(b.org_id)})
        assert accounts(conn) == (["Account A"] if granted else [])
        assert conn.execute(text("select count(*) from reporting.transactions")).scalar_one() == int(granted)


@pytest.mark.parametrize("statement", [
    "insert into query_grants (pid, org_id) values (pg_backend_pid(), gen_random_uuid())",
    "update query_grants set org_id = gen_random_uuid()",
    "delete from query_grants",
    "delete from reporting.transactions",
    "update transactions set amount = 0",
    "update reporting.accounts set opening_balance = 0",
    "create table x (i int)",
    "create table reporting.x (i int)",
    "create temp table x (i int)",
])
def test_query_role_cannot_write_or_grant_itself(query_engine, seeded, statement):
    with query_engine.connect() as conn:
        conn.execute(text("set transaction read write"))  # the read-only default is not the protection
        with pytest.raises(DBAPIError, match="permission denied|cannot delete from view"):
            conn.execute(text(statement))


@pytest.mark.parametrize("source", [
    "users", "memberships", "organizations", "uploads", "category_rules", "audit_log", "anomalies",
    "documents", "document_chunks", "invoices", "invoice_rejections",
])
def test_query_role_cannot_read_other_tables(query_engine, source):
    with query_engine.connect() as conn:
        with pytest.raises(DBAPIError, match="permission denied"):
            conn.execute(text(f"select * from public.{source}"))


def test_query_role_cannot_read_ibans(query_engine):
    with query_engine.connect() as conn:
        with pytest.raises(DBAPIError, match="permission denied"):
            conn.execute(text("select iban_encrypted from public.accounts"))


def test_query_role_sees_only_own_grant_row(app_engine, query_engine, seeded):
    a, b = seeded
    with query_engine.connect() as conn:
        pid = pid_of(conn)
        grant(app_engine, pid, a.org_id)
        grant(app_engine, pid + 100000, b.org_id)
        assert conn.execute(text("select pid from public.query_grants")).scalars().all() == [pid]
