from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, ProgrammingError
from sqlalchemy.orm import Session

from app.ask import audit
from app.db import session_scope, set_context
from helpers import add_viewer


def add(ids, question="soru", **extra):
    with session_scope() as s:
        set_context(s, org_id=ids.org_id)
        entry = audit.record(s, ids.org_id, ids.user_id, question=question, **{"status": "ok", **extra})
        return entry.seq, entry.prev_hash, entry.hash


def broken_at(ids):
    with session_scope() as s:
        set_context(s, org_id=ids.org_id)
        return audit.verify(s, ids.org_id)


@contextmanager
def tampering(owner_conn, org_id):
    """Someone with owner access who switches the protection off."""
    owner_conn.execute(text("alter table audit_log disable trigger audit_log_append_only"))
    owner_conn.execute(text("select set_config('app.org_id', :o, true)"), {"o": str(org_id)})
    yield owner_conn
    owner_conn.execute(text("alter table audit_log enable trigger audit_log_append_only"))
    owner_conn.commit()


def test_entries_chain(two_orgs):
    a, _ = two_orgs
    first = add(a, sql="select 1", row_count=1)
    second = add(a, status="rejected", reason="neden")
    assert (first[0], second[0]) == (1, 2)
    assert first[1] == "0" * 64 and second[1] == first[2] and len(second[2]) == 64
    assert broken_at(a) is None


def test_nul_characters_do_not_lose_the_entry(two_orgs):
    a, _ = two_orgs
    add(a, question="a\x00b", sql="select\x00 1", reason="\x00")
    assert broken_at(a) is None


@pytest.mark.parametrize("statement", ["update audit_log set question = 'x'", "delete from audit_log"])
def test_app_role_cannot_change_entries(app_engine, two_orgs, statement):
    a, _ = two_orgs
    add(a)
    with pytest.raises(ProgrammingError, match="permission denied"):
        with Session(app_engine) as s, s.begin():
            set_context(s, org_id=a.org_id)
            s.execute(text(statement))


@pytest.mark.parametrize("statement", ["update audit_log set question = 'x'", "delete from audit_log"])
def test_owner_role_is_stopped_by_trigger(owner_conn, two_orgs, statement):
    a, _ = two_orgs
    add(a)
    owner_conn.execute(text("select set_config('app.org_id', :o, true)"), {"o": str(a.org_id)})
    with pytest.raises(DBAPIError, match="append-only"):
        owner_conn.execute(text(statement))


@pytest.mark.parametrize("statement, expected", [
    ("update audit_log set sql = 'select 2' where seq = 2", 2),
    ("update audit_log set created_at = created_at - interval '1 day' where seq = 3", 3),
    ("delete from audit_log where seq = 2", 2),
])
def test_tampering_is_detected(owner_conn, two_orgs, statement, expected):
    a, _ = two_orgs
    for _ in range(3):
        add(a, sql="select 1")
    with tampering(owner_conn, a.org_id) as conn:
        assert conn.execute(text(statement)).rowcount == 1
    assert broken_at(a) == expected


def test_concurrent_records_keep_one_chain(two_orgs):
    a, _ = two_orgs
    with ThreadPoolExecutor(2) as pool:
        sequences = [seq for seq, _, _ in pool.map(lambda n: add(a), range(20))]
    assert sorted(sequences) == list(range(1, 21))
    assert broken_at(a) is None


def test_other_org_cannot_see_entries(two_orgs):
    a, b = two_orgs
    add(a)
    assert add(b)[0] == 1
    with session_scope() as s:
        set_context(s, org_id=b.org_id)
        assert s.execute(text("select count(*) from audit_log")).scalar_one() == 1


def test_verify_endpoint_is_for_owners(client, owner):
    assert client.get("/audit/verify", headers=owner).json() == {"ok": True, "entries": 0, "broken_at": None}
    assert client.get("/audit/verify", headers=add_viewer(client, owner)).status_code == 403
