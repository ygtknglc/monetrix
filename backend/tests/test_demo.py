import hashlib
import uuid
from pathlib import Path

from app.categorize.rules import normalize
from app.ingest.parse import Mapping, parse_rows
from app.ingest.reader import read_rows
from app.insights.anomaly import Payment, detect
from scripts.generate_demo import generate


def test_demo_statement_is_deterministic_and_clean():
    text = generate(seed=1)
    assert text == generate(seed=1) != generate(seed=2)
    mapping = Mapping(header_row=1, date="Tarih", date_format="dmy", description="Açıklama", decimal=",",
                      amount="Tutar", counterparty="Karşı Taraf")
    rows, errors = parse_rows(read_rows(text.encode(), "demo.csv"), mapping)
    assert not errors
    assert len({(r.booked_on.year, r.booked_on.month) for r in rows}) == 12
    assert any(r.amount > 0 for r in rows) and any(r.amount < 0 for r in rows)


def test_demo_business_stays_roughly_healthy():
    mapping = Mapping(header_row=1, date="Tarih", date_format="dmy", description="Açıklama", decimal=",",
                      amount="Tutar", counterparty="Karşı Taraf")
    for seed in (1, 2, 3):
        rows, _ = parse_rows(read_rows(generate(seed).encode(), "demo.csv"), mapping)
        assert -50_000 < sum(r.amount for r in rows) < 600_000


def payments(seed, **options):
    mapping = Mapping(header_row=1, date="Tarih", date_format="dmy", description="Açıklama", decimal=",",
                      amount="Tutar", counterparty="Karşı Taraf")
    rows, errors = parse_rows(read_rows(generate(seed, **options).encode(), "demo.csv"), mapping)
    assert not errors
    return [Payment(uuid.uuid4(), r.booked_on, r.amount, normalize(r.counterparty or r.description),
                    normalize(r.counterparty or r.description)) for r in rows]


def test_demo_anomalies_are_found():
    rows = payments(1, anomalies=True)
    by_id = {p.id: p for p in rows}
    found = {(by_id[f.transaction_id].booked_on.month, f.kind) for f in detect(rows)}
    assert {(11, "duplicate"), (11, "outlier")} <= found
    assert sum(len(detect(payments(seed))) for seed in range(1, 21)) < 20


def test_default_demo_output_unchanged():
    assert generate(1) == generate(1, anomalies=False)
    plain, injected = generate(1).splitlines(), generate(1, anomalies=True).splitlines()
    assert len(injected) == len(plain) + 3 and not set(plain) - set(injected)
    assert hashlib.sha256(generate(1).encode()).hexdigest() == "444d0cbe80b68c1123658dcf44f0746750aa3738127776e9d82bbc155c2fdc9e"  # taken before the anomaly flag was added


def test_committed_sample_matches_the_generator():
    sample = Path(__file__).resolve().parents[2] / "docs" / "sample" / "demo.csv"
    assert sample.read_text(encoding="utf-8") == generate(1, anomalies=True)


def test_english_demo_is_the_same_statement_in_english():
    text = generate(1, anomalies=True, english=True)
    assert text.splitlines()[0] == "Date;Description;Amount;Counterparty"
    assert text.isascii()
    mapping = Mapping(header_row=1, date="Date", date_format="dmy", description="Description", decimal=".",
                      amount="Amount", counterparty="Counterparty")
    english, errors = parse_rows(read_rows(text.encode(), "demo.csv"), mapping)
    assert not errors
    turkish = payments(1, anomalies=True)
    assert [(r.booked_on, r.amount) for r in english] == [(p.booked_on, p.amount) for p in turkish]


def test_committed_english_sample_matches_the_generator():
    sample = Path(__file__).resolve().parents[2] / "docs" / "sample" / "demo-en.csv"
    assert sample.read_text(encoding="utf-8") == generate(1, anomalies=True, english=True)
