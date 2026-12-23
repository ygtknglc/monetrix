import asyncio
import json

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from helpers import PASSWORD, new_account, register, statement, upload
from test_invoices_api import INVOICE

from app import mcp_server

IBAN = "TR330006100519786457841326"


def call(server, name, **arguments):
    result = asyncio.run(server.call_tool(name, arguments))
    assert not result.is_error, result.content
    return json.loads(result.content[0].text)


def company(client):
    headers = register(client, "owner@x.com", "Deneme")
    account = new_account(client, headers, "100000")
    upload(client, headers, account, statement(("10.12.2026", f"HAVALE {IBAN}", "-500,00", "Baska Firma")))
    client.post("/invoices", headers=headers, json=INVOICE)
    return headers


def connect(client, password=PASSWORD):
    return mcp_server.build(mcp_server.Api(client, "owner@x.com", password))


def test_only_reading_tools_are_offered(client):
    tools = asyncio.run(connect(client).list_tools())
    assert {t.name for t in tools} == {
        "unpaid_invoices", "monthly_totals", "spending_by_category", "balance_history", "anomalies", "cash_forecast"}
    assert all(t.annotations.read_only_hint for t in tools)


def test_unpaid_invoices_come_from_the_signed_in_company(client):
    company(client)
    other = register(client, "other@x.com", "Other")
    client.post("/invoices", headers=other, json={**INVOICE, "vendor": "Yabanci Firma"})
    [invoice] = call(connect(client), "unpaid_invoices")["invoices"]
    assert (invoice["vendor"], invoice["amount"]) == ("Deneme Toptan", "8400.00")
    assert invoice["status"] in ("open", "overdue")


def test_account_numbers_do_not_reach_the_model(client):
    company(client)
    server = connect(client)
    for name in ("unpaid_invoices", "anomalies", "cash_forecast", "monthly_totals"):
        assert IBAN not in json.dumps(call(server, name))


def test_a_wrong_password_is_reported_not_retried_forever(client):
    company(client)
    with pytest.raises(ToolError, match="Could not sign in"):
        asyncio.run(connect(client, "wrong-password-here").call_tool("monthly_totals", {}))


def test_signing_in_again_after_the_token_is_revoked(client):
    headers = company(client)
    server = connect(client)
    call(server, "monthly_totals")
    client.post("/auth/logout", headers=headers)
    assert call(server, "monthly_totals")["months"]


def test_large_amounts_are_kept_and_identifiers_are_still_masked():
    cleaned = mcp_server._clean({"amount": "12345678.90", "expense": "-10000000146.00", "note": "TCKN 10000000146"})
    assert cleaned == {"amount": "12345678.90", "expense": "-10000000146.00", "note": "TCKN [TCKN]"}
