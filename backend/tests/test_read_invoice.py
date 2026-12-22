import json

import anthropic
import httpx2
import pytest
from helpers import add_viewer, new_account, pdf, statement, upload
from test_documents import Client, WordEmbedder, reply

from app.ask.llm import ClaudeAnalyst, get_analyst
from app.categorize.llm import LLMError
from app.documents.embed import get_embedder
from app.main import app

IBAN = "TR33 0006 1005 1978 6457 8413 26"
TEXT = f"Invoice from Deneme Toptan Gida. Date 01.12.2026. Total 8.400,00 TRY. Pay to {IBAN} by 15.12.2026."
FIELDS = {"vendor": "Deneme Toptan Gida", "amount": "8400.00", "issued_on": "2026-12-01", "due_on": "2026-12-15"}


class Reader:
    def __init__(self, result=FIELDS):
        self.result, self.calls = result, []

    def read_invoice(self, text):
        self.calls.append(text)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


@pytest.fixture
def reader():
    fake = Reader()
    app.dependency_overrides[get_embedder] = WordEmbedder
    app.dependency_overrides[get_analyst] = lambda: fake
    yield fake
    app.dependency_overrides.clear()


def add(client, headers, *pages):
    response = client.post("/documents", headers=headers, files={"file": ("f.pdf", pdf(*(pages or (TEXT,))))})
    return response.json()["id"]


def read(client, headers, document_id):
    return client.post(f"/documents/{document_id}/read-invoice", headers=headers)


def test_fields_are_proposed_and_nothing_is_saved(client, owner, reader):
    response = read(client, owner, add(client, owner))
    assert (response.status_code, response.json()) == (200, FIELDS)
    assert client.get("/invoices", headers=owner).json() == []


def test_the_text_is_masked_and_keeps_amount_and_dates(client, owner, reader):
    read(client, owner, add(client, owner))
    [sent] = reader.calls
    assert IBAN not in sent and "[IBAN]" in sent
    assert "8.400,00" in sent and "01.12.2026" in sent and "15.12.2026" in sent


def test_a_known_vendor_is_hidden_from_the_model_and_restored(client, owner, reader):
    account = new_account(client, owner, "1000")
    upload(client, owner, account, statement(("01.11.2026", "ODEME", "-10,00", "Deneme Toptan Gida")))
    reader.result = {**FIELDS, "vendor": "CP_1"}
    response = read(client, owner, add(client, owner))
    assert "Deneme Toptan" not in reader.calls[0] and "CP_1" in reader.calls[0]
    assert response.json()["vendor"] == "Deneme Toptan Gida"


@pytest.mark.parametrize("result, status", [(None, 422), (LLMError("x"), 502)])
def test_model_problems(client, owner, reader, result, status):
    reader.result = result
    assert read(client, owner, add(client, owner)).status_code == status


def test_without_a_key(client, owner, reader):
    document = add(client, owner)
    app.dependency_overrides[get_analyst] = lambda: None
    assert read(client, owner, document).status_code == 503


def test_only_the_owner_of_the_document(client, owner, other, reader):
    theirs = add(client, other)
    assert read(client, owner, theirs).status_code == 404
    assert read(client, add_viewer(client, owner), add(client, owner)).status_code == 403
    assert reader.calls == []


def test_a_long_document_is_refused_not_cut(client, owner, reader):
    document = add(client, owner, *["fatura kalemi " * 200] * 10)
    assert read(client, owner, document).status_code == 422
    assert reader.calls == []


def test_the_request_to_claude():
    fake = Client(reply(json.dumps({"is_invoice": True, **FIELDS})))
    assert ClaudeAnalyst("m", client=fake).read_invoice("metin") == FIELDS
    call = fake.calls[0]
    assert "tools" not in call and "untrusted" in call["system"]
    assert json.loads(call["messages"][0]["content"]) == {"document": "metin"}


def test_fields_that_do_not_parse_come_back_empty():
    body = {"is_invoice": True, "vendor": " ", "amount": "-5", "issued_on": "01.12.2026", "due_on": ""}
    result = ClaudeAnalyst("m", client=Client(reply(json.dumps(body)))).read_invoice("x")
    assert result == {"vendor": None, "amount": None, "issued_on": None, "due_on": None}
    for amount in ("8,400", "1.234", "NaN", "1e30"):
        client_ = Client(reply(json.dumps({**body, "amount": amount})))
        assert ClaudeAnalyst("m", client=client_).read_invoice("x")["amount"] is None, amount


def test_not_an_invoice_and_broken_replies():
    body = {"is_invoice": False, **FIELDS}
    assert ClaudeAnalyst("m", client=Client(reply(json.dumps(body)))).read_invoice("x") is None
    for client_ in (Client(reply("not json")), Client(reply("{}")),
                    Client(error=anthropic.APIConnectionError(request=httpx2.Request("POST", "http://x")))):
        with pytest.raises(LLMError):
            ClaudeAnalyst("m", client=client_).read_invoice("x")
