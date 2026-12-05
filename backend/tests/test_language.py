import pytest

from app.ask import llm
from app.ask.llm import ClaudeAnalyst, get_analyst
from app.config import Settings
from app.deps import language
from test_anomaly_api import Fake, data, listing, of_kind, use  # noqa: F401
from test_ask import Client, reply

ENGLISH = {"Accept-Language": "en"}


@pytest.mark.parametrize(("header", "expected"), [
    (None, "tr"), ("", "tr"), ("tr-TR,tr;q=0.9", "tr"), ("en", "en"), ("EN-gb,en;q=0.9", "en"), ("de", "tr"),
])
def test_language_from_header(header, expected):
    assert language(header) == expected


@pytest.mark.parametrize(("chosen", "name", "other"), [("tr", "Turkish", "English"), ("en", "English", "Turkish")])
def test_model_is_told_the_answer_language(chosen, name, other):
    fake = Client(reply('{"answerable": true, "sql": "SELECT 1"}'))
    analyst = ClaudeAnalyst("m", client=fake, language=chosen)
    analyst.write_sql("?", [], __import__("datetime").date(2026, 1, 1), None)
    analyst.explain("?", [], [])
    analyst.explain_anomaly({})
    for call in fake.calls:
        system = call["system"].replace("Turkish lira", "")
        assert name in system and other not in system and "{" not in system


def test_analyst_gets_the_request_language(monkeypatch):
    monkeypatch.setattr(llm, "get_settings", lambda: Settings(anthropic_api_key="x"))
    assert get_analyst("en").language == "en"


def test_explanation_is_kept_per_language(client, owner, data, use):  # noqa: F811
    english = {**owner, **ENGLISH}
    use(Fake("Türkçe metin."))
    found = of_kind(client, owner, "outlier")["id"]
    client.post(f"/anomalies/{found}/explain", headers=owner)
    assert of_kind(client, english, "outlier")["explanation"] is None

    analyst = use(Fake("English text."))
    for _ in range(2):  # the second time comes from the database
        assert client.post(f"/anomalies/{found}/explain", headers=english).json() == {"explanation": "English text."}
    assert len(analyst.facts) == 1
    assert of_kind(client, english, "outlier")["explanation"] == "English text."
    assert of_kind(client, owner, "outlier")["explanation"] is None
