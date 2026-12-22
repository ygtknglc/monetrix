from helpers import add_viewer, new_account, statement, upload

INVOICE = {"vendor": "Deneme Toptan", "amount": "8400.00", "issued_on": "2026-12-01", "due_on": "2026-12-15"}
UNCLEAR = ("10.12.2026", "HAVALE 991", "-8400,00", "")


def import_rows(client, headers, *rows):
    account = new_account(client, headers, "100000")
    return upload(client, headers, account, statement(*rows)).json()


def add(client, headers, **changes):
    return client.post("/invoices", headers=headers, json={**INVOICE, **changes})


def shown(client, headers):
    return client.get("/invoices", headers=headers).json()


def test_owner_adds_an_invoice_and_sees_the_payment(client, owner):
    import_rows(client, owner, ("10.12.2026", "FATURA ODEMESI", "-8400,00", "Deneme Toptan"))
    assert add(client, owner).status_code == 201
    [invoice] = shown(client, owner)
    assert (invoice["vendor"], invoice["amount"], invoice["status"], invoice["confirmed"]) == (
        "Deneme Toptan", "8400.00", "paid", False)
    assert invoice["payments"][0]["booked_on"] == "2026-12-10"


def test_confirm_then_reject(client, owner):
    import_rows(client, owner, UNCLEAR)
    invoice = add(client, owner).json()
    [candidate] = shown(client, owner)[0]["payments"]
    body = {"transaction_id": candidate["id"]}
    assert client.post(f"/invoices/{invoice['id']}/confirm", headers=owner, json=body).status_code == 204
    assert [shown(client, owner)[0][key] for key in ("status", "confirmed")] == ["paid", True]
    assert client.post(f"/invoices/{invoice['id']}/reject", headers=owner, json=body).status_code == 204
    [after] = shown(client, owner)
    assert (after["confirmed"], after["payments"]) == (False, [])
    assert after["status"] in ("open", "overdue")


def test_one_payment_cannot_settle_two_invoices(client, owner):
    import_rows(client, owner, UNCLEAR)
    first, second = add(client, owner).json(), add(client, owner).json()
    body = {"transaction_id": shown(client, owner)[0]["payments"][0]["id"]}
    assert client.post(f"/invoices/{first['id']}/confirm", headers=owner, json=body).status_code == 204
    assert client.post(f"/invoices/{second['id']}/confirm", headers=owner, json=body).status_code == 409


def test_another_organization_sees_and_touches_nothing(client, owner, other):
    import_rows(client, other, UNCLEAR)
    theirs = add(client, other).json()
    their_payment = shown(client, other)[0]["payments"][0]["id"]
    mine = add(client, owner).json()
    assert [row["id"] for row in shown(client, owner)] == [mine["id"]]
    body = {"transaction_id": their_payment}
    assert client.post(f"/invoices/{mine['id']}/confirm", headers=owner, json=body).status_code == 409
    assert client.post(f"/invoices/{mine['id']}/reject", headers=owner, json=body).status_code == 404
    assert client.post(f"/invoices/{theirs['id']}/confirm", headers=owner, json=body).status_code == 404
    assert client.delete(f"/invoices/{theirs['id']}", headers=owner).status_code == 404


def test_viewer_reads_but_cannot_change(client, owner):
    invoice = add(client, owner).json()
    viewer = add_viewer(client, owner)
    assert len(shown(client, viewer)) == 1
    assert add(client, viewer).status_code == 403
    assert client.delete(f"/invoices/{invoice['id']}", headers=viewer).status_code == 403


def test_delete(client, owner):
    invoice = add(client, owner).json()
    assert client.delete(f"/invoices/{invoice['id']}", headers=owner).status_code == 204
    assert shown(client, owner) == []


def test_bad_input_is_refused(client, owner):
    for changes in ({"amount": "0"}, {"amount": "-5"}, {"amount": "1.234"}, {"vendor": " "},
                    {"due_on": "2026-11-30"}, {"issued_on": "yarin"}):
        assert add(client, owner, **changes).status_code == 422, changes


def test_removing_the_statement_keeps_the_invoice(client, owner, owner_conn):
    import_rows(client, owner, UNCLEAR)
    invoice = add(client, owner).json()
    body = {"transaction_id": shown(client, owner)[0]["payments"][0]["id"]}
    client.post(f"/invoices/{invoice['id']}/confirm", headers=owner, json=body)
    from sqlalchemy import text

    owner_conn.execute(text("select set_config('app.org_id', :org, true)"), {"org": owner["X-Org-Id"]})
    assert owner_conn.execute(text("delete from transactions")).rowcount == 1
    owner_conn.commit()
    [after] = shown(client, owner)
    assert (after["confirmed"], after["payments"]) == (False, [])
