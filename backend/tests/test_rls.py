import os

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session

from app.db import set_context


def names(session):
    return session.execute(text("select name from accounts order by name")).scalars().all()


def test_org_sees_only_own_accounts(app_engine, two_orgs):
    a, _ = two_orgs
    with Session(app_engine) as s, s.begin():
        set_context(s, org_id=a.org_id)
        assert names(s) == ["Account A"]


@pytest.mark.parametrize("empty_context", [False, True])
def test_no_context_returns_nothing(app_engine, two_orgs, empty_context):
    with Session(app_engine) as s, s.begin():
        if empty_context:
            s.execute(text("select set_config('app.org_id', '', true), set_config('app.user_id', '', true)"))
        for table in ("accounts", "organizations", "memberships"):
            assert s.execute(text(f"select count(*) from {table}")).scalar_one() == 0


def test_cannot_insert_into_other_org(app_engine, two_orgs):
    a, b = two_orgs
    with pytest.raises(ProgrammingError, match="row-level security"):
        with Session(app_engine) as s, s.begin():
            set_context(s, org_id=a.org_id)
            s.execute(
                text("insert into accounts(id, org_id, name, opening_balance) values (gen_random_uuid(), :o, 'x', 0)"),
                {"o": b.org_id},
            )


@pytest.mark.parametrize(
    "statement",
    ["update accounts set name = 'hacked' where org_id = :o", "delete from accounts where org_id = :o"],
)
def test_cannot_update_or_delete_other_org(app_engine, two_orgs, statement):
    a, b = two_orgs
    with Session(app_engine) as s, s.begin():
        set_context(s, org_id=a.org_id)
        assert s.execute(text(statement), {"o": b.org_id}).rowcount == 0


def test_user_cannot_add_self_to_other_org(app_engine, two_orgs):
    a, b = two_orgs
    with pytest.raises(ProgrammingError, match="row-level security"):
        with Session(app_engine) as s, s.begin():
            set_context(s, user_id=a.user_id)
            s.execute(
                text("insert into memberships(org_id, user_id, role) values (:o, :u, 'owner')"),
                {"o": b.org_id, "u": a.user_id},
            )


def test_user_sees_only_own_organizations(app_engine, two_orgs):
    a, _ = two_orgs
    with Session(app_engine) as s, s.begin():
        set_context(s, user_id=a.user_id)
        assert s.execute(text("select name from organizations")).scalars().all() == ["Org A"]


def test_context_does_not_survive_transaction(two_orgs):
    a, _ = two_orgs
    engine = create_engine(os.environ["DATABASE_URL"], pool_size=1, max_overflow=0)
    with Session(engine) as s, s.begin():
        set_context(s, org_id=a.org_id)
        pid = s.execute(text("select pg_backend_pid()")).scalar_one()
        assert names(s) == ["Account A"]
    with Session(engine) as s, s.begin():
        assert s.execute(text("select pg_backend_pid()")).scalar_one() == pid
        assert names(s) == []
    engine.dispose()


def test_every_org_table_forces_rls(owner_conn):
    rows = owner_conn.execute(text("""
        select c.relname, c.relrowsecurity, c.relforcerowsecurity
        from pg_class c join pg_attribute a on a.attrelid = c.oid
        where c.relnamespace = 'public'::regnamespace and c.relkind = 'r'
          and a.attname = 'org_id' and not a.attisdropped
    """)).all()
    assert {r[0] for r in rows} >= {
        "accounts", "memberships", "categories", "category_rules", "counterparties", "uploads", "transactions",
        "query_grants", "audit_log", "anomalies"}
    assert all(r[1] and r[2] for r in rows), rows


def test_query_role_has_only_the_reporting_columns(owner_conn):
    rows = owner_conn.execute(text("""
        select table_name, column_name, privilege_type from information_schema.column_privileges
        where grantee = 'finance_query' and table_schema = 'public'
    """)).all()
    assert {privilege for _, _, privilege in rows} == {"SELECT"}
    granted = {}
    for table, column, _ in rows:
        granted.setdefault(table, set()).add(column)
    assert granted == {
        "transactions": {"org_id", "account_id", "booked_on", "amount", "description", "counterparty_id", "category_id"},
        "accounts": {"id", "org_id", "name", "opening_balance"},
        "counterparties": {"id", "org_id", "name"},
        "categories": {"id", "org_id", "name", "kind"},
        "query_grants": {"pid", "org_id"},
    }
