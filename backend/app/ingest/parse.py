import math
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.ingest.reader import MAX_DATA_ROWS, UnreadableFile

_LIMIT = Decimal(10) ** 16  # NUMERIC(18, 2)
_CENT = Decimal("0.01")
_DATES = {
    "dmy": re.compile(r"(?P<d>[0-9]{1,2})[./-](?P<m>[0-9]{1,2})[./-](?P<y>[0-9]{4})(?:[ T].*)?"),
    "ymd": re.compile(r"(?P<y>[0-9]{4})[./-](?P<m>[0-9]{1,2})[./-](?P<d>[0-9]{1,2})(?:[ T].*)?"),
}


class Mapping(BaseModel):
    header_row: int = Field(ge=1, le=50)
    date: str
    date_format: Literal["dmy", "ymd"]
    description: str
    decimal: Literal[",", "."]
    amount: str | None = None
    debit: str | None = None
    credit: str | None = None
    counterparty: str | None = None

    @model_validator(mode="after")
    def _one_amount_style(self):
        single, pair = bool(self.amount), bool(self.debit) or bool(self.credit)
        if single == pair or (pair and not (self.debit and self.credit)):
            raise ValueError("Tutar sütunu ya da borç ve alacak sütunları seçilmeli")
        return self


@dataclass
class ParsedRow:
    line: int
    booked_on: date
    amount: Decimal
    description: str
    counterparty: str | None


@dataclass
class RowError:
    line: int
    reason: str


def parse_amount(value: object, decimal: str) -> Decimal:
    invalid = ValueError("Tutar okunamadı")
    if isinstance(value, bool) or value is None:
        raise invalid
    if isinstance(value, (int, float)):
        if not math.isfinite(value):
            raise invalid
        number = Decimal(str(value))
        if abs(number) >= _LIMIT or abs(number - number.quantize(_CENT)) > Decimal("0.000001"):
            raise invalid
        return number.quantize(_CENT)
    text = re.sub(r"\s|₺|TRY|TL", "", str(value))
    sign = 1
    if text[:1] in ("-", "+"):
        sign, text = (-1 if text[0] == "-" else 1), text[1:]
    elif text.endswith("-"):
        sign, text = -1, text[:-1]
    thousands = "." if decimal == "," else ","
    # Thousands separators are only accepted between groups of exactly three digits.
    pattern = rf"([0-9]{{1,3}}(?:{re.escape(thousands)}[0-9]{{3}})+|[0-9]+)(?:{re.escape(decimal)}([0-9]{{1,2}}))?"
    match = re.fullmatch(pattern, text)
    if not match:
        raise invalid
    number = Decimal(f"{match[1].replace(thousands, '')}.{match[2] or '0'}")
    if number >= _LIMIT:
        raise invalid
    return sign * number.quantize(_CENT)


def parse_date(value: object, date_format: str) -> date:
    invalid = ValueError("Tarih okunamadı")
    if isinstance(value, datetime):
        result = value.date()
    elif isinstance(value, date):
        result = value
    else:
        match = _DATES[date_format].fullmatch(str(value or "").strip())
        if not match:
            raise invalid
        try:
            result = date(int(match["y"]), int(match["m"]), int(match["d"]))
        except ValueError:
            raise invalid from None
    if not 1990 <= result.year <= 2100:
        raise invalid
    return result


def clean_text(value: object, limit: int) -> str:
    text = "".join(c if not c.isspace() else " " for c in str(value if value is not None else ""))
    text = "".join(c for c in text if not unicodedata.category(c).startswith("C"))
    return " ".join(text.split())[:limit]


def column_names(rows: list[list[object]], header_row: int) -> list[str]:
    if header_row > len(rows):
        raise ValueError("Başlık satırı dosyada yok")
    return [clean_text(cell, 200) for cell in rows[header_row - 1]]


def parse_rows(rows: list[list[object]], mapping: Mapping) -> tuple[list[ParsedRow], list[RowError]]:
    header = column_names(rows, mapping.header_row)
    wanted = ("date", "description", "amount", "debit", "credit", "counterparty")
    index: dict[str, int] = {}
    for field in wanted:
        name = getattr(mapping, field)
        if name:
            if name not in header:
                raise ValueError(f"Sütun bulunamadı: {name}")
            index[field] = header.index(name)

    data = [
        (line, row) for line, row in enumerate(rows[mapping.header_row:], start=mapping.header_row + 1)
        if any(clean_text(cell, 1) for cell in row)
    ]
    if len(data) > MAX_DATA_ROWS:
        raise UnreadableFile(f"Dosyada en fazla {MAX_DATA_ROWS} işlem satırı olabilir")

    parsed, errors = [], []
    for line, row in data:
        def cell(field: str) -> object:
            position = index.get(field)
            return row[position] if position is not None and position < len(row) else None

        try:
            booked_on = parse_date(cell("date"), mapping.date_format)
            if mapping.amount:
                amount = parse_amount(cell("amount"), mapping.decimal)
            else:
                amount = _debit_credit(cell("debit"), cell("credit"), mapping.decimal)
            description = clean_text(cell("description"), 500)
            if not description:
                raise ValueError("Açıklama boş")
        except ValueError as error:
            errors.append(RowError(line, str(error)))
            continue
        parsed.append(ParsedRow(line, booked_on, amount, description, clean_text(cell("counterparty"), 200) or None))
    return parsed, errors


def _debit_credit(debit: object, credit: object, decimal: str) -> Decimal:
    values = [Decimal(0) if clean_text(v, 1) == "" else abs(parse_amount(v, decimal)) for v in (debit, credit)]
    if bool(values[0]) == bool(values[1]):
        raise ValueError("Borç ve alacaktan tam olarak biri dolu olmalı")
    return -values[0] if values[0] else values[1]
