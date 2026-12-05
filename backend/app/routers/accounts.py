from decimal import Decimal

from fastapi import APIRouter
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select

from app.crypto import decrypt, encrypt, mask_iban, normalize_iban
from app.deps import Org, Owner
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
