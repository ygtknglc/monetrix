import uuid
from datetime import date

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import set_context
from app.models import Account, Category, Counterparty, Transaction, Upload


def seed(app_engine, org_id):
    """One category, counterparty, upload and transaction inside an organization."""
    with Session(app_engine, expire_on_commit=False) as s, s.begin():
        set_context(s, org_id=org_id)
        account = s.query(Account).one()
        category = Category(org_id=org_id, name="Kira", kind="expense")
        counterparty = Counterparty(org_id=org_id, name="Acme", normalized="acme")
        upload = Upload(org_id=org_id, account_id=account.id, filename="a.csv", imported=1, skipped=0, failed=0)
        s.add_all([category, counterparty, upload])
        s.flush()
        s.add(row(org_id, account.id, upload.id))
    return {"account_id": account.id, "upload_id": upload.id, "category_id": category.id,
            "counterparty_id": counterparty.id}


def row(org_id, account_id, upload_id, **extra):
    values = dict(org_id=org_id, account_id=account_id, upload_id=upload_id, booked_on=date(2026, 1, 1),
                  amount=-1, description="x", fingerprint=uuid.uuid4().hex * 2, occurrence=0)
    return Transaction(**{**values, **extra})


@pytest.mark.parametrize("column", ["account_id", "upload_id", "category_id", "counterparty_id"])
def test_transaction_cannot_reference_other_orgs_rows(app_engine, two_orgs, column):
    a, b = two_orgs
    mine, theirs = seed(app_engine, a.org_id), seed(app_engine, b.org_id)
    values = {**mine, column: theirs[column]}
    with pytest.raises(IntegrityError, match="foreign key"):
        with Session(app_engine) as s, s.begin():
            set_context(s, org_id=a.org_id)
            s.add(row(a.org_id, **values))


def test_other_org_data_invisible(app_engine, two_orgs):
    a, b = two_orgs
    seed(app_engine, b.org_id)
    with Session(app_engine) as s, s.begin():
        set_context(s, org_id=a.org_id)
        for table in ("transactions", "uploads", "categories", "counterparties", "category_rules"):
            assert s.execute(text(f"select count(*) from {table}")).scalar_one() == 0
