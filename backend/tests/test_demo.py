from app.ingest.parse import Mapping, parse_rows
from app.ingest.reader import read_rows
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
