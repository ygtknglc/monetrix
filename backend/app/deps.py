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
from app.models import Membership
from app.security import InvalidToken, decode_token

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


def identity(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    x_org_id: Annotated[str | None, Header()] = None,
) -> Identity:
    """Authenticate the token and read the requested organization. Membership is not yet checked."""
    unauthorized = HTTPException(401, "Not authenticated", headers={"WWW-Authenticate": "Bearer"})
    if credentials is None:
        raise unauthorized
    try:
        user_id = decode_token(credentials.credentials)
    except InvalidToken:
        raise unauthorized from None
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
