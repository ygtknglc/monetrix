import uuid
from types import SimpleNamespace

import pytest
from sqlalchemy import text

from app.ask import audit
from app.db import session_scope, set_context
from app.security import decode_token
from helpers import add_viewer


def ids(headers):
    return SimpleNamespace(org_id=uuid.UUID(headers["X-Org-Id"]),
                           user_id=decode_token(headers["Authorization"].split()[1]))


def add(org_id, user_id, question="soru", status="ok", **extra):
    with session_scope() as s:
        set_context(s, org_id=org_id)
        audit.record(s, org_id, user_id, question=question, status=status, **extra)


def listing(client, headers, query=""):
    return client.get(f"/audit{query}", headers=headers)


def test_owner_sees_newest_first(client, owner):
    me = ids(owner)
    add(me.org_id, me.user_id, "birinci", sql="select 1", row_count=1)
    add(me.org_id, me.user_id, "ikinci", "rejected", reason="neden")
    body = listing(client, owner).json()
    assert body["total"] == 2 and [i["seq"] for i in body["items"]] == [2, 1]
    newest = body["items"][0]
    assert newest.pop("created_at").startswith("20")
    assert newest == {"seq": 2, "user_email": "owner@x.com", "question": "ikinci", "sql": None,
                      "status": "rejected", "reason": "neden", "row_count": None}


def test_status_filter_and_paging(client, owner):
    me = ids(owner)
    for status in ("ok", "rejected", "ok"):
        add(me.org_id, me.user_id, status=status)
    body = listing(client, owner, "?status=rejected").json()
    assert (body["total"], [i["seq"] for i in body["items"]]) == (1, [2])
    body = listing(client, owner, "?limit=1&offset=1").json()
    assert (body["total"], [i["seq"] for i in body["items"]]) == (3, [2])


def test_viewer_gets_403(client, owner):
    assert listing(client, add_viewer(client, owner)).status_code == 403


def test_other_org_sees_nothing(client, owner, other):
    me = ids(owner)
    add(me.org_id, me.user_id)
    assert listing(client, other).json() == {"total": 0, "items": []}
    assert listing(client, {**other, "X-Org-Id": owner["X-Org-Id"]}).status_code == 403


def test_removed_member_entry_stays(client, owner, owner_conn):
    viewer = ids(add_viewer(client, owner))
    add(viewer.org_id, viewer.user_id)
    owner_conn.execute(text("select set_config('app.org_id', :o, true)"), {"o": str(viewer.org_id)})
    owner_conn.execute(text("delete from memberships where user_id = :u and org_id = :o"),
                       {"u": viewer.user_id, "o": viewer.org_id})
    owner_conn.commit()
    [item] = listing(client, owner).json()["items"]
    assert item["user_email"] == "v@x.com"


@pytest.mark.parametrize("query", ["?status=nope", "?limit=0", "?limit=201", "?offset=-1"])
def test_bad_status_and_limit_are_422(client, owner, query):
    assert listing(client, owner, query).status_code == 422
