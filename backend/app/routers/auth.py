import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from app import ratelimit
from app.db import session_scope, set_context
from app.deps import current_user
from app.models import Membership, Organization, User
from app.security import create_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])

# Verified when the email is unknown, so both failure paths cost the same time.
_DUMMY_HASH = hash_password(uuid.uuid4().hex)


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    org_name: str = Field(min_length=1, max_length=200)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


@router.post("/register", status_code=201)
def register(body: RegisterIn) -> dict:
    user_id, org_id = uuid.uuid4(), uuid.uuid4()
    password_hash = hash_password(body.password)
    try:
        with session_scope() as session:
            set_context(session, user_id=user_id, org_id=org_id)
            session.add(User(id=user_id, email=body.email, password_hash=password_hash))
            session.add(Organization(id=org_id, name=body.org_name))
            session.flush()
            session.add(Membership(org_id=org_id, user_id=user_id, role="owner"))
    except IntegrityError as error:
        if getattr(error.orig.diag, "constraint_name", None) != "users_email_lower":
            raise
        raise HTTPException(409, "Email already registered") from None
    return {"token": create_token(user_id), "org_id": str(org_id)}


@router.post("/login")
def login(body: LoginIn) -> dict:
    # Counted before checking, so parallel guesses cannot slip past; a success gives the slot back.
    key = body.email.lower()
    if not ratelimit.failed_logins.allow(key):
        window = int(ratelimit.failed_logins.window_s)
        raise HTTPException(429, "Too many failed logins, try again later", headers={"Retry-After": str(window)})
    with session_scope() as session:
        user = session.scalar(select(User).where(func.lower(User.email) == body.email.lower()))
        if not verify_password(body.password, user.password_hash if user else _DUMMY_HASH) or user is None:
            raise HTTPException(401, "Invalid email or password")
        ratelimit.failed_logins.release(key)
        set_context(session, user_id=user.id)
        rows = session.execute(
            select(Organization.id, Organization.name, Membership.role)
            .join(Membership, Membership.org_id == Organization.id)
            .where(Membership.user_id == user.id)
            .order_by(Organization.name)
        ).all()
        return {
            "token": create_token(user.id, user.token_version),
            "orgs": [{"id": str(r.id), "name": r.name, "role": r.role} for r in rows],
        }


@router.post("/logout", status_code=204)
def logout(user_id: Annotated[uuid.UUID, Depends(current_user)]) -> None:
    """Revoke every token issued to this user so far, on all devices."""
    with session_scope() as session:
        session.execute(update(User).where(User.id == user_id).values(token_version=User.token_version + 1))
