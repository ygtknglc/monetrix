"""A question's path: mask, write SQL, check, run, mask the result, explain.

No database transaction is held open while the model is being called.
"""

import logging
import uuid
from dataclasses import dataclass, field
from datetime import date, time, timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select

from app.ask import audit
from app.ask.guard import Rejected, check
from app.ask.llm import Analyst
from app.ask.runner import QueryFailed, QueryResult, run_query
from app.categorize.llm import LLMError
from app.categorize.masking import mask, pseudonyms, unmask
from app.deps import open_org
from app.models import Category

log = logging.getLogger(__name__)

EXPLAINED_ROWS = 50
_NOT_TEXT = (type(None), bool, int, float, Decimal, date, time, timedelta)  # datetime is a date


@dataclass
class Answer:
    status: str  # 'ok', 'rejected', 'error' or 'unanswerable'
    sql: str | None = None
    columns: list[str] = field(default_factory=list)
    rows: list[list] = field(default_factory=list)
    truncated: bool = False
    explanation: str | None = None
    reason: str | None = None


def ask(user_id: uuid.UUID, org_id: uuid.UUID, question: str, analyst: Analyst) -> Answer:
    with open_org(user_id, org_id) as context:
        names = pseudonyms(context.session, org_id)
        categories = list(context.session.scalars(
            select(Category.name).where(Category.org_id == org_id).order_by(Category.name)
        ))
    real = {pseudonym: name for name, pseudonym in names.items()}
    masked_question = mask(question, names)

    def note(status: str, **details) -> None:
        with open_org(user_id, org_id) as context:
            audit.record(context.session, org_id, user_id, question=question, status=status, **details)

    written = None
    try:
        failed = None
        for attempt in (1, 2):
            try:
                written = analyst.write_sql(masked_question, categories, date.today(), failed)
            except LLMError:
                note("error", reason="Model isteği başarısız oldu.")
                raise
            if written is None:
                reason = "Bu soru eldeki verilerle cevaplanamıyor."
                note("unanswerable", reason=reason)
                return Answer("unanswerable", reason=reason)
            try:
                sql = check(written, literals=real)
            except Rejected as rejected:
                note("rejected", sql=written, reason=rejected.reason)
                return Answer("rejected", sql=written, reason=rejected.reason)
            try:
                result = run_query(user_id, org_id, sql)
                break
            except QueryFailed as error:
                note("error", sql=sql, reason=str(error))
                # database messages quote values, so they are masked like any other data
                failed = (written, mask(str(error), names))
        else:
            return Answer("error", sql=sql, reason="Sorgu veritabanında çalıştırılamadı.")

        rows = [[_plain(value) for value in row] for row in result.rows]
        explanation = _explain(analyst, masked_question, result, rows, names, real)
        note("ok", sql=sql, row_count=len(rows))
        return Answer("ok", sql, result.columns, rows, result.truncated, explanation)
    except (LLMError, HTTPException):
        raise  # already recorded, or the caller no longer has access
    except Exception:
        # Whatever went wrong, the question must not vanish from the record.
        log.exception("Question failed unexpectedly")
        reason = "Soru beklenmeyen bir hata nedeniyle cevaplanamadı."
        note("error", sql=written, reason=reason)
        return Answer("error", sql=written, reason=reason)


def _plain(value: object) -> object:
    """A JSON-safe value; exact decimals travel as text."""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


def _explain(
    analyst: Analyst, question: str, result: QueryResult, rows: list[list], names: dict, real: dict
) -> str | None:
    # Numbers and dates are left alone, so a large total is not mistaken for an ID number. Everything else,
    # including composite values, is masked.
    masked = [
        [shown if isinstance(raw, _NOT_TEXT) else mask(shown, names) for raw, shown in zip(raw_row, row)]
        for raw_row, row in zip(result.rows[:EXPLAINED_ROWS], rows)
    ]
    try:
        text = analyst.explain(question, [mask(column, names) for column in result.columns], masked)
    except LLMError:
        return None
    return unmask(text, real)
