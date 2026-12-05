from datetime import date
from decimal import Decimal

import pytest
from fastapi import HTTPException
from sqlalchemy import text

from app.ask.runner import QueryFailed, run_query
from test_data_rls import seed


@pytest.fixture
def org(app_engine, two_orgs):
    for ids in two_orgs:
        seed(app_engine, ids.org_id)
    return two_orgs[0]


def grants(owner_conn):
    # the owner has no policy on query_grants, so look through the application role's eyes
    from app.db import session_scope

    with session_scope() as s:
        return s.execute(text("select count(*) from query_grants")).scalar_one()


def test_run_query_returns_rows_and_removes_grant(org, owner_conn):
    result = run_query(org.user_id, org.org_id, "select booked_on, amount, account from transactions")
    assert result.columns == ["booked_on", "amount", "account"]
    assert result.rows == [[date(2026, 1, 1), Decimal("-1.00"), "Account A"]]
    assert result.truncated is False
    assert grants(owner_conn) == 0


def test_run_query_truncates_at_max_rows(org):
    result = run_query(org.user_id, org.org_id, "select * from generate_series(1, 10)", max_rows=3)
    assert len(result.rows) == 3 and result.truncated is True


def test_run_query_keeps_percent_signs(org):
    sql = "select account from transactions where account ilike '%count%'"
    assert run_query(org.user_id, org.org_id, sql).rows == [["Account A"]]


def test_run_query_times_out(org, owner_conn):
    with pytest.raises(QueryFailed, match="statement timeout"):
        run_query(org.user_id, org.org_id, "select pg_sleep(2)", timeout_ms=100)
    assert grants(owner_conn) == 0


def test_run_query_refuses_two_statements(org):
    with pytest.raises(QueryFailed, match="multiple commands"):
        run_query(org.user_id, org.org_id, "select 1; select 2")


def test_run_query_requires_membership(two_orgs):
    a, b = two_orgs
    with pytest.raises(HTTPException) as error:
        run_query(a.user_id, b.org_id, "select 1")
    assert error.value.status_code == 403
