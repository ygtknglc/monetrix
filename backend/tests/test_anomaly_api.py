import uuid

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import ratelimit
from app.ask.llm import ClaudeAnalyst, get_analyst
from app.categorize.llm import LLMError, get_categorizer
from app.db import set_context
from app.main import app
from app.models import Anomaly, Transaction
from helpers import add_viewer, new_account, statement, upload
from test_ask import Client, reply
from test_data_rls import seed

IBAN = "TR33 0006 1005 1978 6457 8413 26"
SUPPLIER = "Gizli Tedarik"


@pytest.fixture
def data(client, owner):
    rows = [(f"05.{m:02d}.2026", "Fatura", "-100,00", SUPPLIER) for m in range(1, 9)]
    rows += [("05.09.2026", f"Fatura {IBAN}", "-900,00", SUPPLIER)]
    rows += [("10.09.2026", "Mal", "-750,00", "Depo"), ("11.09.2026", "Mal", "-750,00", "Depo")]
    assert upload(client, owner, new_account(client, owner), statement(*rows)).status_code == 201


class Fake:
    def __init__(self, answer="Açıklama."):
        self.answer, self.facts = answer, []

    def explain_anomaly(self, facts):
        self.facts.append(facts)
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


@pytest.fixture
def use():
    def install(analyst):
        app.dependency_overrides[get_analyst] = lambda: analyst
        return analyst

    yield install
    app.dependency_overrides.clear()


def listing(client, headers):
    response = client.get("/anomalies", headers=headers)
    assert response.status_code == 200
    return response.json()


def of_kind(client, headers, kind):
    return next(a for a in listing(client, headers) if a["kind"] == kind)


def test_upload_scans(client, owner, data):
    outlier, double = of_kind(client, owner, "outlier"), of_kind(client, owner, "duplicate")
    assert len(listing(client, owner)) == 2
    assert (outlier["baseline"], outlier["score"], outlier["dismissed"], outlier["explanation"]) == ("100.00", "9.00", False, None)
    assert outlier["transaction"]["amount"] == "-900.00" and outlier["transaction"]["counterparty"] == SUPPLIER
    assert (double["transaction"]["booked_on"], double["related_booked_on"]) == ("2026-09-11", "2026-09-10")


def test_scan_is_idempotent(client, owner, data):
    before = listing(client, owner)
    assert client.post("/anomalies/scan", headers=owner).json() == {"open": 2}
    assert listing(client, owner) == before


def test_rescan_keeps_dismissal_and_explanation(client, owner, data, use):
    use(Fake())
    found = of_kind(client, owner, "outlier")["id"]
    client.post(f"/anomalies/{found}/explain", headers=owner)
    assert client.patch(f"/anomalies/{found}", headers=owner, json={"dismissed": True}).status_code == 200
    assert client.post("/anomalies/scan", headers=owner).json() == {"open": 1}
    again = of_kind(client, owner, "outlier")
    assert (again["id"], again["dismissed"], again["explanation"]) == (found, True, "Açıklama.")
    assert [a["dismissed"] for a in listing(client, owner)] == [False, True]  # open ones first


def test_finding_that_disappears_is_removed(client, owner, data):
    transaction = of_kind(client, owner, "outlier")["transaction"]["id"]
    category = next(c["id"] for c in client.get("/categories", headers=owner).json() if c["name"] == "Kira")
    assert client.patch(f"/transactions/{transaction}", headers=owner, json={"category_id": category}).status_code == 200
    assert client.post("/anomalies/scan", headers=owner).json() == {"open": 1}
    assert [a["kind"] for a in listing(client, owner)] == ["duplicate"]


def category_id(client, headers, name):
    return next(c["id"] for c in client.get("/categories", headers=headers).json() if c["name"] == name)


def test_category_change_rescans(client, owner, data):
    transaction = of_kind(client, owner, "outlier")["transaction"]["id"]
    body = {"category_id": category_id(client, owner, "Kira")}
    assert client.patch(f"/transactions/{transaction}", headers=owner, json=body).status_code == 200
    assert [a["kind"] for a in listing(client, owner)] == ["duplicate"]


class Categorize:
    """Moves only the unusual payment into a category of its own."""

    def categorize(self, items, categories):
        return {i.index: "Kira" for i in items if "[IBAN]" in i.description}


def test_model_categorization_rescans(client, owner, data):
    app.dependency_overrides[get_categorizer] = Categorize
    try:
        assert client.post("/categorize", headers=owner).json()["updated"] == 1
    finally:
        app.dependency_overrides.clear()
    assert [a["kind"] for a in listing(client, owner)] == ["duplicate"]


def test_explanation_is_dropped_when_the_usual_amount_changes(client, owner, data, use):
    use(Fake())
    found = of_kind(client, owner, "outlier")["id"]
    client.post(f"/anomalies/{found}/explain", headers=owner)
    client.patch(f"/anomalies/{found}", headers=owner, json={"dismissed": True})
    rows = [(f"06.{m:02d}.2025", "Fatura", "-120,00", SUPPLIER) for m in range(1, 10)]
    account = client.get("/accounts", headers=owner).json()[0]["id"]
    assert upload(client, owner, account, statement(*rows)).status_code == 201
    again = of_kind(client, owner, "outlier")
    assert (again["id"], again["baseline"], again["explanation"], again["dismissed"]) == (found, "120.00", None, True)


def test_explanation_of_numbers_that_changed_meanwhile_is_not_stored(client, owner, data, use):
    account = client.get("/accounts", headers=owner).json()[0]["id"]

    class Slow(Fake):
        def explain_anomaly(self, facts):
            rows = [(f"06.{m:02d}.2025", "Fatura", "-120,00", SUPPLIER) for m in range(1, 10)]
            assert upload(client, owner, account, statement(*rows)).status_code == 201
            return super().explain_anomaly(facts)

    use(Slow())
    found = of_kind(client, owner, "outlier")["id"]
    assert client.post(f"/anomalies/{found}/explain", headers=owner).status_code == 409
    assert of_kind(client, owner, "outlier")["explanation"] is None


@pytest.mark.parametrize("column", ["transaction_id", "related_transaction_id"])
def test_anomaly_cannot_reference_other_orgs_transaction(app_engine, two_orgs, column):
    a, b = two_orgs
    ids = {}
    for org in two_orgs:
        seed(app_engine, org.org_id)
        with Session(app_engine) as s, s.begin():
            set_context(s, org_id=org.org_id)
            ids[org.org_id] = s.query(Transaction.id).scalar()
    values = {"transaction_id": ids[a.org_id], "related_transaction_id": ids[a.org_id], column: ids[b.org_id]}
    with pytest.raises(IntegrityError, match="foreign key"):
        with Session(app_engine) as s, s.begin():
            set_context(s, org_id=a.org_id)
            s.add(Anomaly(org_id=a.org_id, kind="duplicate", baseline=1, score=1, **values))


def test_other_org_cannot_read_or_change(client, owner, other, data, use):
    use(Fake())
    found = of_kind(client, owner, "outlier")["id"]
    assert listing(client, other) == []
    assert client.patch(f"/anomalies/{found}", headers=other, json={"dismissed": True}).status_code == 404
    assert client.post(f"/anomalies/{found}/explain", headers=other).status_code == 404


def test_viewer_reads_only(client, owner, data, use):
    use(Fake())
    viewer = add_viewer(client, owner)
    found = of_kind(client, viewer, "outlier")["id"]
    assert client.post("/anomalies/scan", headers=viewer).status_code == 403
    assert client.patch(f"/anomalies/{found}", headers=viewer, json={"dismissed": True}).status_code == 403
    assert client.post(f"/anomalies/{found}/explain", headers=viewer).status_code == 403


def test_explanation_gets_masked_facts(client, owner, data, use):
    analyst = use(Fake())
    found = of_kind(client, owner, "outlier")["id"]
    client.post(f"/anomalies/{found}/explain", headers=owner)
    [facts] = analyst.facts
    assert "Gizli" not in str(facts) and "6457" not in str(facts)
    assert (facts["kind"], facts["amount"], facts["usual_amount"]) == ("outlier", "-900.00", "100.00")
    assert facts["description"] == "Fatura [IBAN]" and facts["counterparty"].startswith("CP_")


def test_explanation_is_unmasked_stored_and_reused(client, owner, data, use):
    pseudonym = "CP_2"  # counterparties are numbered alphabetically: Depo, Gizli Tedarik
    analyst = use(Fake(f"{pseudonym} faturası yüksek."))
    found = of_kind(client, owner, "outlier")["id"]
    first = client.post(f"/anomalies/{found}/explain", headers=owner).json()
    assert first == {"explanation": f"{SUPPLIER} faturası yüksek."}
    assert client.post(f"/anomalies/{found}/explain", headers=owner).json() == first
    use(None)  # a stored explanation needs no model
    assert client.post(f"/anomalies/{found}/explain", headers=owner).json() == first
    assert len(analyst.facts) == 1 and of_kind(client, owner, "outlier")["explanation"] == first["explanation"]


def test_explain_without_key_503_and_list_still_works(client, owner, data, use):
    use(None)
    found = of_kind(client, owner, "outlier")["id"]
    assert client.post(f"/anomalies/{found}/explain", headers=owner).status_code == 503


def test_explain_failure_502(client, owner, data, use):
    use(Fake(LLMError("x")))
    found = of_kind(client, owner, "outlier")["id"]
    assert client.post(f"/anomalies/{found}/explain", headers=owner).status_code == 502
    assert of_kind(client, owner, "outlier")["explanation"] is None


def test_explain_is_rate_limited(client, owner, data, use):
    use(Fake(LLMError("x")))
    found = of_kind(client, owner, "outlier")["id"]
    codes = [client.post(f"/anomalies/{found}/explain", headers=owner).status_code for _ in range(11)]
    assert codes == [502] * 10 + [429]


def test_claude_anomaly_request_shape():
    fake = Client(reply(" Metin. "))
    assert ClaudeAnalyst("m", client=fake).explain_anomaly({"kind": "outlier"}) == "Metin."
    assert "tools" not in fake.calls[0] and "untrusted" in fake.calls[0]["system"]
    with pytest.raises(LLMError):
        ClaudeAnalyst("m", client=Client(reply(" "))).explain_anomaly({})
