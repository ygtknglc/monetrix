import io
import zipfile
from datetime import date, datetime
from decimal import Decimal

import pytest

from app.ingest.parse import Mapping, parse_amount, parse_rows
from app.ingest.reader import UnreadableFile, read_rows


def mapping(**overrides):
    values = dict(header_row=1, date="Tarih", date_format="dmy", description="Açıklama", decimal=",", amount="Tutar")
    return Mapping(**{**values, **overrides})


HEADER = ["Tarih", "Açıklama", "Tutar"]


@pytest.mark.parametrize("raw,decimal,expected", [
    ("1.234,56", ",", "1234.56"), ("-1.234,56", ",", "-1234.56"), ("1.234,56-", ",", "-1234.56"),
    ("1.234", ",", "1234.00"), ("1,234.56", ".", "1234.56"), ("₺ 50,00", ",", "50.00"),
    ("50,00 TL", ",", "50.00"), ("+5,5", ",", "5.50"), (1234.5, ",", "1234.50"), (-3, ",", "-3.00"),
])
def test_parse_amount(raw, decimal, expected):
    assert parse_amount(raw, decimal) == Decimal(expected)


@pytest.mark.parametrize("raw", ["12,345", "abc", "", None, "1,2,3", "NaN", "1" * 20, 0.123, "1.2", True,
                                 float("inf"), "--5", "-5-", "١٢"])
def test_parse_amount_rejects(raw):
    with pytest.raises(ValueError):
        parse_amount(raw, ",")


@pytest.mark.parametrize("raw,fmt", [("05.12.2026", "dmy"), ("5/12/2026", "dmy"), ("2026-12-05", "ymd"),
                                     ("05.12.2026 14:30", "dmy"), (datetime(2026, 12, 5, 10), "dmy")])
def test_dates(raw, fmt):
    rows, errors = parse_rows([HEADER, [raw, "x", "1,00"]], mapping(date_format=fmt))
    assert not errors and rows[0].booked_on == date(2026, 12, 5)


def test_impossible_date_is_row_error():
    rows, errors = parse_rows([HEADER, ["31.02.2026", "x", "1,00"]], mapping())
    assert not rows and errors[0].line == 2


def test_debit_credit_columns():
    header = ["Tarih", "Açıklama", "Borç", "Alacak"]
    data = [["01.01.2026", "a", "100,00", ""], ["01.01.2026", "b", "0,00", "100,00"],
            ["01.01.2026", "c", "1,00", "1,00"], ["01.01.2026", "d", "", ""]]
    rows, errors = parse_rows([header, *data], mapping(amount=None, debit="Borç", credit="Alacak"))
    assert [r.amount for r in rows] == [Decimal("-100.00"), Decimal("100.00")]
    assert [e.line for e in errors] == [4, 5]


@pytest.mark.parametrize("columns", [dict(amount=None), dict(debit="Borç"), dict(amount=None, debit="Borç")])
def test_mapping_needs_exactly_one_amount_style(columns):
    with pytest.raises(ValueError):
        mapping(**columns)


def test_preamble_and_total_row():
    data = [["Banka"], ["Hesap: 123"], HEADER, ["01.01.2026", "x", "1,00"], ["", "", ""], ["TOPLAM", "", "1,00"]]
    rows, errors = parse_rows(data, mapping(header_row=3))
    assert [r.line for r in rows] == [4]
    assert [e.line for e in errors] == [6]


def test_unknown_column():
    with pytest.raises(ValueError, match="Yok"):
        parse_rows([HEADER], mapping(amount="Yok"))


def test_cp1254_csv():
    data = "Açıklama;Tutar\nÖdeme ŞİŞLİ;-1,00".encode("cp1254")
    assert read_rows(data, "a.csv") == [["Açıklama", "Tutar"], ["Ödeme ŞİŞLİ", "-1,00"]]


@pytest.mark.parametrize("text", ["a,b\n1,2", "a\tb\n1\t2", "a;b\n1;2"])
def test_delimiters(text):
    assert read_rows(text.encode("utf-8-sig"), "a.csv") == [["a", "b"], ["1", "2"]]


def test_xlsx():
    from openpyxl import Workbook

    book, buffer = Workbook(), io.BytesIO()
    book.active.append(HEADER)
    book.active.append([datetime(2026, 12, 5), "x", -12.5])
    book.save(buffer)
    rows, errors = parse_rows(read_rows(buffer.getvalue(), "a.XLSX"), mapping())
    assert not errors and rows[0].amount == Decimal("-12.50")


def test_too_many_rows():
    data = [HEADER] + [["01.01.2026", "x", "1,00"]] * 10_001
    with pytest.raises(UnreadableFile):
        parse_rows(data, mapping())
    with pytest.raises(UnreadableFile):
        read_rows(b"a;b\n" * 20_000, "a.csv")


def test_zip_bomb_rejected():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("xl/worksheets/sheet1.xml", b"0" * (51 * 1024 * 1024))
    with pytest.raises(UnreadableFile, match="büyük"):
        read_rows(buffer.getvalue(), "a.xlsx")


@pytest.mark.parametrize("data,name", [(b"x", "a.pdf"), (b"\x00\x01\x02", "a.csv"), (b"not a zip", "a.xlsx")])
def test_unreadable(data, name):
    with pytest.raises(UnreadableFile):
        read_rows(data, name)


def test_description_cleaned():
    rows, _ = parse_rows([HEADER, ["01.01.2026", "a\x00b\x07  c" + "z" * 600, "1,00"]], mapping())
    assert rows[0].description.startswith("ab c") and len(rows[0].description) == 500
