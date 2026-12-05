import uuid
from decimal import Decimal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select

from app.crypto import decrypt, encrypt, mask_iban, normalize_iban
from app.deps import Org, OrgContext, Owner
from app.models import Account

router = APIRouter(prefix="/accounts", tags=["accounts"])


class AccountIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    iban: str | None = Field(default=None, max_length=64)
    opening_balance: Decimal = Field(max_digits=18, decimal_places=2)

    @field_validator("iban")
    @classmethod
    def _iban(cls, value: str | None) -> str | None:
        return None if value is None else normalize_iban(value)


class AccountOut(BaseModel):
    id: str
    name: str
    iban_masked: str | None
    currency: str
    opening_balance: Decimal


def _out(account: Account) -> AccountOut:
    return AccountOut(
        id=str(account.id),
        name=account.name,
        iban_masked=mask_iban(decrypt(account.iban_encrypted)) if account.iban_encrypted else None,
        currency=account.currency,
        opening_balance=account.opening_balance,
    )


class AccountPatch(BaseModel):
    # Omitted fields stay unchanged; explicit null is rejected by validation.
    name: str = Field(default="", min_length=1, max_length=200)
    opening_balance: Decimal = Field(default=Decimal(0), max_digits=18, decimal_places=2)


def get_account(context: OrgContext, account_id: uuid.UUID) -> Account:
    account = context.session.scalar(
        select(Account).where(Account.id == account_id, Account.org_id == context.org_id)
    )
    if account is None:
        raise HTTPException(404, "Hesap bulunamadı")
    return account


@router.get("")
def list_accounts(context: Org) -> list[AccountOut]:
    query = select(Account).where(Account.org_id == context.org_id).order_by(Account.name)
    return [_out(account) for account in context.session.scalars(query)]


@router.post("", status_code=201)
def create_account(body: AccountIn, context: Owner) -> AccountOut:
    account = Account(
        org_id=context.org_id,
        name=body.name,
        iban_encrypted=encrypt(body.iban) if body.iban else None,
        opening_balance=body.opening_balance,
    )
    context.session.add(account)
    context.session.flush()
    context.session.refresh(account)
    return _out(account)


@router.patch("/{account_id}")
def update_account(account_id: uuid.UUID, body: AccountPatch, context: Owner) -> AccountOut:
    account = get_account(context, account_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(account, field, value)
    context.session.flush()
    context.session.refresh(account)
    return _out(account)
