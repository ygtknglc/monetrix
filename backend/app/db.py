import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session

from app.config import get_settings


@lru_cache
def get_engine() -> Engine:
    return create_engine(get_settings().database_url, pool_pre_ping=True)


@contextmanager
def session_scope() -> Iterator[Session]:
    """One transaction per scope: commit on success, roll back on error."""
    with Session(get_engine()) as session, session.begin():
        yield session


def set_context(session: Session, *, user_id: uuid.UUID | None = None, org_id: uuid.UUID | None = None) -> None:
    """Set the identity that RLS policies read. Local to the current transaction."""
    for name, value in (("app.user_id", user_id), ("app.org_id", org_id)):
        if value is not None:
            session.execute(text("select set_config(:name, :value, true)"), {"name": name, "value": str(value)})
