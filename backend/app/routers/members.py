import uuid
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, EmailStr
from sqlalchemy import func, select

from app.deps import Owner
from app.models import Membership, User

router = APIRouter(prefix="/members", tags=["members"])


class MemberIn(BaseModel):
    email: EmailStr
    role: Literal["owner", "viewer"]


@router.get("")
def list_members(context: Owner) -> list[dict]:
    rows = context.session.execute(
        select(Membership.user_id, User.email, Membership.role)
        .join(User, User.id == Membership.user_id)
        .where(Membership.org_id == context.org_id)
        .order_by(Membership.role, func.lower(User.email))
    )
    return [
        {"user_id": str(user_id), "email": email, "role": role, "you": user_id == context.user_id}
        for user_id, email, role in rows
    ]


@router.post("", status_code=201)
def add_member(body: MemberIn, context: Owner) -> dict:
    session = context.session
    user_id = session.scalar(select(User.id).where(func.lower(User.email) == body.email.lower()))
    if user_id is None:
        raise HTTPException(404, "No registered user with this email")
    if session.get(Membership, (context.org_id, user_id)) is not None:
        raise HTTPException(409, "Already a member")
    session.add(Membership(org_id=context.org_id, user_id=user_id, role=body.role))
    session.flush()
    return {"user_id": str(user_id), "role": body.role}


@router.delete("/{user_id}", status_code=204)
def remove_member(user_id: uuid.UUID, context: Owner) -> None:
    session = context.session
    # Lock the owner rows so two concurrent removals cannot leave the organization without an owner.
    owners = session.scalars(
        select(Membership.user_id)
        .where(Membership.org_id == context.org_id, Membership.role == "owner")
        .order_by(Membership.user_id)
        .with_for_update()
    ).all()
    if context.user_id not in owners:
        raise HTTPException(403, "Owner role required")
    member = session.get(Membership, (context.org_id, user_id))
    if member is None:
        raise HTTPException(404, "Not a member")
    if member.role == "owner" and len(owners) == 1:
        raise HTTPException(409, "Cannot remove the last owner")
    session.delete(member)
