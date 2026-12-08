import hashlib
import json
import math
from types import SimpleNamespace

import anthropic
import httpx2
import pytest
from helpers import add_viewer, new_account, pdf, statement, upload
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.ask.llm import ClaudeAnalyst, get_analyst
from app.categorize.llm import LLMError
from app.db import set_context
from app.documents.embed import DIMENSIONS, EmbeddingUnavailable, get_embedder
from app.main import app

IBAN = "TR33 0006 1005 1978 6457 8413 26"
CONTRACT = pdf(
    "Rental agreement for the shop at Alsancak. Monthly rent is 45000 TRY, paid by the 5th of each month.",
    "Either party may end the agreement with 60 days written notice.",
)
INVOICE = pdf(f"Invoice from Deneme Toptan Gida for flour delivery. Pay to {IBAN} within 30 days.")


class WordEmbedder:
    """Hashes words into a fixed-size vector: texts that share words end up close. Stands in for the model."""

    def __init__(self):
        self.calls = []

    def embed(self, texts):
        self.calls.append(texts)
        vectors = []
        for value in texts:
            vector = [0.0] * DIMENSIONS
            for word in value.lower().replace(".", " ").replace(",", " ").split():
                vector[int(hashlib.sha256(word.encode()).hexdigest(), 16) % DIMENSIONS] += 1.0
            norm = math.sqrt(sum(x * x for x in vector)) or 1.0
            vectors.append([x / norm for x in vector])
        return vectors


class Broken:
    def embed(self, texts):
        raise EmbeddingUnavailable("no model")


class FakeAnalyst:
    def __init__(self, reply=("Kira ayda 45000 TRY.", [1])):
        self.reply, self.calls = reply, []

    def answer_documents(self, question, excerpts):
        self.calls.append(SimpleNamespace(question=question, excerpts=excerpts))
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


@pytest.fixture
def embedder():
    fake = WordEmbedder()
    app.dependency_overrides[get_embedder] = lambda: fake
    yield fake
    app.dependency_overrides.clear()


@pytest.fixture
def use(embedder):
    def install(analyst):
        app.dependency_overrides[get_analyst] = lambda: analyst
        return analyst

    return install


def send(client, headers, data=CONTRACT, filename="kira.pdf"):
    return client.post("/documents", headers=headers, files={"file": (filename, data, "application/pdf")})


def search(client, headers, query):
    return client.post("/documents/search", headers=headers, json={"query": query})


def test_upload_lists_document(client, owner, embedder):
    created = send(client, owner)
    assert created.status_code == 201
    body = created.json()
    assert (body["filename"], body["pages"], body["chunks"]) == ("kira.pdf", 2, 2)
    assert [d["id"] for d in client.get("/documents", headers=owner).json()] == [body["id"]]


def test_search_finds_the_right_page(client, owner, embedder):
    send(client, owner)
    send(client, owner, INVOICE, "fatura.pdf")
    hits = search(client, owner, "how many days notice to end the agreement").json()["hits"]
    assert (hits[0]["filename"], hits[0]["page"]) == ("kira.pdf", 2)
    assert "60 days" in hits[0]["content"]
    assert hits == sorted(hits, key=lambda hit: -hit["score"])
    assert search(client, owner, "flour delivery invoice").json()["hits"][0]["filename"] == "fatura.pdf"


def test_viewer_can_search_but_not_upload_or_delete(client, owner, embedder):
    document = send(client, owner).json()
    viewer = add_viewer(client, owner)
    assert search(client, viewer, "monthly rent").json()["hits"]
    assert send(client, viewer).status_code == 403
    assert client.delete(f"/documents/{document['id']}", headers=viewer).status_code == 403


def test_other_business_sees_nothing(client, owner, other, embedder):
    document = send(client, owner).json()
    assert client.get("/documents", headers=other).json() == []
    assert search(client, other, "monthly rent").json() == {"hits": []}
    assert client.delete(f"/documents/{document['id']}", headers=other).status_code == 404
    stranger = {**other, "X-Org-Id": owner["X-Org-Id"]}
    assert send(client, stranger).status_code == 403
    assert search(client, stranger, "monthly rent").status_code == 403


def test_rls_hides_chunks_of_other_orgs(client, owner, other, embedder, app_engine):
    send(client, owner)
    with Session(app_engine) as s, s.begin():
        set_context(s, org_id=other["X-Org-Id"])
        assert s.execute(text("select count(*) from document_chunks")).scalar_one() == 0
        assert s.execute(text("select count(*) from documents")).scalar_one() == 0
    with Session(app_engine) as s, s.begin():
        set_context(s, org_id=owner["X-Org-Id"])
        assert s.execute(text("select count(*) from document_chunks")).scalar_one() == 2


def test_delete_removes_chunks(client, owner, embedder):
    document = send(client, owner).json()
    assert client.delete(f"/documents/{document['id']}", headers=owner).status_code == 204
    assert client.get("/documents", headers=owner).json() == []
    assert search(client, owner, "monthly rent").json() == {"hits": []}


@pytest.mark.parametrize(("data", "message"), [
    (b"Tarih;Tutar\n01.01.2026;5", "PDF"),
    (pdf("", ""), "metin yok"),
])
def test_unreadable_documents_rejected(client, owner, embedder, data, message):
    response = send(client, owner, data)
    assert response.status_code == 422 and message in response.json()["detail"]
    assert client.get("/documents", headers=owner).json() == []


def test_too_large_rejected(client, owner, embedder):
    assert send(client, owner, b"%PDF-" + b"0" * (10 * 1024 * 1024)).status_code == 413


def test_embedding_model_missing(client, owner):
    app.dependency_overrides[get_embedder] = lambda: Broken()
    try:
        assert send(client, owner).status_code == 503
        assert search(client, owner, "monthly rent").status_code == 503
    finally:
        app.dependency_overrides.clear()
    assert client.get("/documents", headers=owner).json() == []


def test_ask_needs_a_key(client, owner, embedder):
    send(client, owner)
    response = client.post("/documents/ask", headers=owner, json={"question": "what is the monthly rent"})
    assert response.status_code == 503


def test_ask_answers_from_cited_excerpts(client, owner, use):
    analyst = use(FakeAnalyst(("Monthly rent is 45000 TRY.", [1])))
    send(client, owner)
    body = client.post("/documents/ask", headers=owner, json={"question": "what is the monthly rent"}).json()
    assert body["status"] == "ok" and body["answer"] == "Monthly rent is 45000 TRY."
    assert [(s["filename"], s["page"]) for s in body["sources"]] == [("kira.pdf", 1)]
    sent = analyst.calls[0].excerpts
    assert [e["number"] for e in sent] == list(range(1, len(sent) + 1))
    assert "45000" in sent[0]["text"]


def test_ask_masks_personal_data_and_restores_names(client, owner, use):
    account = new_account(client, owner)
    upload(client, owner, account, statement(("01.01.2026", "un", "-1,00", "Deneme Toptan Gida")))
    analyst = use(FakeAnalyst(("Pay CP_1 within 30 days.", [1])))
    send(client, owner, INVOICE, "fatura.pdf")
    body = client.post("/documents/ask", headers=owner, json={"question": "when do I pay Deneme Toptan Gida"}).json()
    sent = json.dumps([analyst.calls[0].question, analyst.calls[0].excerpts])
    for secret in ("6457", "Deneme", "TR33"):
        assert secret not in sent
    assert "[IBAN]" in sent and "CP_1" in sent
    assert body["answer"] == "Pay Deneme Toptan Gida within 30 days."
    assert IBAN in body["sources"][0]["content"]  # the owner sees their own document unmasked


def test_ask_unanswerable_and_empty(client, owner, use):
    use(FakeAnalyst(None))
    question = {"question": "who is the landlord's lawyer"}
    assert client.post("/documents/ask", headers=owner, json=question).json() == {
        "status": "empty", "answer": None, "sources": []}
    send(client, owner)
    body = client.post("/documents/ask", headers=owner, json=question).json()
    assert body["status"] == "unanswerable" and body["answer"] is None and body["sources"]


def test_ask_ignores_invalid_citations(client, owner, use):
    use(FakeAnalyst(("Cevap.", [0, 99])))
    send(client, owner)
    body = client.post("/documents/ask", headers=owner, json={"question": "monthly rent"}).json()
    assert len(body["sources"]) == 2  # nothing valid was cited, so every excerpt that was sent is shown


def test_ask_model_failure_and_rate_limit(client, owner, use):
    use(FakeAnalyst(LLMError("down")))
    send(client, owner)
    question = {"question": "monthly rent"}
    assert client.post("/documents/ask", headers=owner, json=question).status_code == 502
    codes = [client.post("/documents/ask", headers=owner, json=question).status_code for _ in range(10)]
    assert codes[-1] == 429


class Client:
    def __init__(self, response=None, error=None):
        self.calls = []

        def create(**kwargs):
            self.calls.append(kwargs)
            if error:
                raise error
            return response

        self.beta = SimpleNamespace(messages=SimpleNamespace(create=create))


def reply(text_, stop="end_turn"):
    return SimpleNamespace(stop_reason=stop, content=[SimpleNamespace(type="text", text=text_)])


def test_claude_document_answer():
    excerpts = [{"number": 1, "document": "kira.pdf", "page": 1, "text": "Rent is 45000 TRY."}]
    fake = Client(reply(json.dumps({"answerable": True, "answer": " Rent is 45000 TRY. ", "sources": [1]})))
    assert ClaudeAnalyst("m", client=fake).answer_documents("rent?", excerpts) == ("Rent is 45000 TRY.", [1])
    call = fake.calls[0]
    assert "tools" not in call and "untrusted" in call["system"]
    assert json.loads(call["messages"][0]["content"]) == {"question": "rent?", "excerpts": excerpts}
    assert call["output_config"]["format"]["type"] == "json_schema"

    no = Client(reply(json.dumps({"answerable": False, "answer": "", "sources": []})))
    assert ClaudeAnalyst("m", client=no).answer_documents("x", excerpts) is None
    broken = [Client(reply("not json")), Client(reply(json.dumps({"answerable": True, "answer": " ", "sources": []}))),
              Client(reply("{}")), Client(reply("x", stop="max_tokens")),
              Client(error=anthropic.APIConnectionError(request=httpx2.Request("POST", "http://x")))]
    for client_ in broken:
        with pytest.raises(LLMError):
            ClaudeAnalyst("m", client=client_).answer_documents("x", excerpts)
