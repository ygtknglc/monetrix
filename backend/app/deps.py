import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import session_scope, set_context
from app.models import Membership, User
from app.security import InvalidToken, read_token

_bearer = HTTPBearer(auto_error=False)


@dataclass
class OrgContext:
    session: Session
    user_id: uuid.UUID
    org_id: uuid.UUID
    role: str


@dataclass
class Identity:
    user_id: uuid.UUID
    org_id: uuid.UUID


def language(accept_language: Annotated[str | None, Header()] = None) -> str:
    """The interface language of the caller: English if asked for first, otherwise Turkish."""
    return "en" if isinstance(accept_language, str) and accept_language.lower().startswith("en") else "tr"


Language = Annotated[str, Depends(language)]


def current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> uuid.UUID:
    """Authenticate the token, and refuse one that was revoked by signing out."""
    unauthorized = HTTPException(401, "Not authenticated", headers={"WWW-Authenticate": "Bearer"})
    if credentials is None:
        raise unauthorized
    try:
        user_id, version = read_token(credentials.credentials)
    except InvalidToken:
        raise unauthorized from None
    with session_scope() as session:
        current = session.scalar(select(User.token_version).where(User.id == user_id))
    if current is None or version != current:
        raise unauthorized
    return user_id


def identity(
    user_id: Annotated[uuid.UUID, Depends(current_user)],
    x_org_id: Annotated[str | None, Header()] = None,
) -> Identity:
    """Read the requested organization. Membership is not yet checked."""
    try:
        return Identity(user_id, uuid.UUID(x_org_id or ""))
    except ValueError:
        raise _forbidden() from None


def _forbidden() -> HTTPException:
    return HTTPException(403, "No access to this organization")


@contextmanager
def open_org(user_id: uuid.UUID, org_id: uuid.UUID) -> Iterator[OrgContext]:
    """Check membership in the database, then scope one transaction to the organization."""
    with session_scope() as session:
        set_context(session, user_id=user_id)
        role = session.scalar(
            select(Membership.role).where(Membership.org_id == org_id, Membership.user_id == user_id)
        )
        if role is None:
            raise _forbidden()
        set_context(session, org_id=org_id)
        yield OrgContext(session, user_id, org_id, role)


def org_context(who: Annotated[Identity, Depends(identity)]) -> Iterator[OrgContext]:
    with open_org(who.user_id, who.org_id) as context:
        yield context


# scope="function": the transaction commits before the response is sent.
Org = Annotated[OrgContext, Depends(org_context, scope="function")]


def require_owner(context: Org) -> OrgContext:
    if context.role != "owner":
        raise HTTPException(403, "Owner role required")
    return context


Owner = Annotated[OrgContext, Depends(require_owner, scope="function")]
