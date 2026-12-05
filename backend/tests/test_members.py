from helpers import add_viewer, register


def listing(client, headers):
    response = client.get("/members", headers=headers)
    assert response.status_code == 200
    return response.json()


def test_owner_lists_members_with_self_marked(client, owner):
    add_viewer(client, owner)
    members = listing(client, owner)
    assert [(m["email"], m["role"], m["you"]) for m in members] == [
        ("owner@x.com", "owner", True), ("v@x.com", "viewer", False),
    ]


def test_viewer_cannot_list(client, owner):
    assert client.get("/members", headers=add_viewer(client, owner)).status_code == 403


def test_other_organizations_members_are_not_listed(client, owner, other):
    assert [m["email"] for m in listing(client, other)] == ["other@x.com"]
    assert client.get("/members", headers={**other, "X-Org-Id": owner["X-Org-Id"]}).status_code == 403


def test_removed_member_loses_access_and_disappears(client, owner):
    viewer = add_viewer(client, owner)
    target = next(m["user_id"] for m in listing(client, owner) if not m["you"])
    assert client.delete(f"/members/{target}", headers=owner).status_code == 204
    assert [m["you"] for m in listing(client, owner)] == [True]
    assert client.get("/accounts", headers=viewer).status_code == 403


def test_adding_an_unknown_email_is_404(client, owner):
    register(client, "known@x.com", "K")
    body = {"email": "unknown@x.com", "role": "viewer"}
    assert client.post("/members", headers=owner, json=body).status_code == 404
