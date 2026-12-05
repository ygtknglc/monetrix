"""Run one already-checked statement as the read-only role, scoped to one organization."""

import uuid
from dataclasses import dataclass
from functools import lru_cache

import psycopg
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.pool import NullPool

from app.config import get_settings
from app.db import session_scope, set_context
from app.deps import open_org


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[list]
    truncated: bool


class QueryFailed(Exception):
    """Carries PostgreSQL's primary error message, which may quote values from the data."""


@lru_cache
def _engine() -> Engine:
    # No pooling: every query gets its own backend, so nothing a statement changes can leak forward.
    return create_engine(get_settings().query_database_url, poolclass=NullPool)


def run_query(
    user_id: uuid.UUID, org_id: uuid.UUID, sql: str, timeout_ms: int = 5000, max_rows: int = 200
) -> QueryResult:
    connection = _engine().raw_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute("select pg_backend_pid()")
            pid = cursor.fetchone()[0]
            _grant(user_id, org_id, pid)
            try:
                cursor.execute(f"set local statement_timeout = {int(timeout_ms)}")
                cursor.execute("set local search_path = reporting")
                # prepare=True uses the extended protocol, which accepts exactly one statement.
                cursor.execute(sql, prepare=True)
                rows = cursor.fetchmany(max_rows + 1)
                columns = [column.name for column in cursor.description or ()]
            except psycopg.Error as error:
                raise QueryFailed(error.diag.message_primary or "query failed") from error
            finally:
                _revoke(org_id, pid)
    finally:
        connection.close()
    return QueryResult(columns, [list(row) for row in rows[:max_rows]], len(rows) > max_rows)


def _grant(user_id: uuid.UUID, org_id: uuid.UUID, pid: int) -> None:
    with open_org(user_id, org_id) as context:  # checks membership
        context.session.execute(text("delete from query_grants where pid = :p"), {"p": pid})
        context.session.execute(
            text("insert into query_grants (pid, org_id) values (:p, :o)"), {"p": pid, "o": org_id}
        )


def _revoke(org_id: uuid.UUID, pid: int) -> None:
    with session_scope() as session:  # no membership check: the grant must go even if access was removed
        set_context(session, org_id=org_id)
        session.execute(text("delete from query_grants where pid = :p"), {"p": pid})
