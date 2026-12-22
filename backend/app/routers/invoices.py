import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StringConstraints, model_validator
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError

from app.deps import Org, OrgContext, Owner
from app.invoices.match import EARLY, Invoice as ToMatch, Match, Payment, match
from app.models import Counterparty, Invoice, InvoiceRejection, Transaction

router = APIRouter(prefix="/invoices", tags=["invoices"])

Vendor = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200, pattern=r"^[^\x00]*$")]


class InvoiceIn(BaseModel):
    vendor: Vendor
    amount: Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=2)]
    issued_on: Annotated[date, Field(ge=date(2000, 1, 1), le=date(2100, 1, 1))]
    due_on: Annotated[date, Field(le=date(2100, 1, 1))] | None = None

    @model_validator(mode="after")
    def due_after_issue(self):
        if self.due_on and self.due_on < self.issued_on:
            raise ValueError("Due date is before the invoice date")
        return self


class PaymentIn(BaseModel):
    transaction_id: uuid.UUID


def _matched(context: OrgContext) -> tuple[list[Invoice], dict[uuid.UUID, Match]]:
    invoices = list(context.session.scalars(
        select(Invoice).where(Invoice.org_id == context.org_id).order_by(Invoice.issued_on.desc(), Invoice.id)
    ))
    if not invoices:
        return [], {}
    rejected: dict[uuid.UUID, set[uuid.UUID]] = {}
    for row in context.session.scalars(select(InvoiceRejection).where(InvoiceRejection.org_id == context.org_id)):
        rejected.setdefault(row.invoice_id, set()).add(row.transaction_id)
    confirmed = [invoice.transaction_id for invoice in invoices if invoice.transaction_id]
    earliest = min(invoice.issued_on for invoice in invoices) - timedelta(days=EARLY.days)
    rows = context.session.execute(
        select(Transaction.id, Transaction.booked_on, Transaction.amount, Transaction.description, Counterparty.name)
        .outerjoin(Counterparty, Counterparty.id == Transaction.counterparty_id)
        .where(Transaction.org_id == context.org_id, Transaction.amount < 0,
               (Transaction.booked_on >= earliest) | Transaction.id.in_(confirmed))
        .order_by(Transaction.booked_on, Transaction.id)
    )
    wanted = [
        ToMatch(i.id, i.vendor, i.amount, i.issued_on, i.due_on, i.transaction_id, frozenset(rejected.get(i.id, ())))
        for i in invoices
    ]
    return invoices, match(wanted, [Payment(*row) for row in rows], date.today())


def _shown(invoice: Invoice, found: Match) -> dict:
    return {
        "id": str(invoice.id), "vendor": invoice.vendor, "amount": str(invoice.amount),
        "issued_on": invoice.issued_on, "due_on": invoice.due_on,
        "status": found.status, "confirmed": found.confirmed,
        "payments": [
            {"id": str(p.id), "booked_on": p.booked_on, "description": p.description, "counterparty": p.counterparty}
            for p in found.candidates
        ],
    }


def _get(context: OrgContext, invoice_id: uuid.UUID) -> Invoice:
    invoice = context.session.scalar(
        select(Invoice).where(Invoice.id == invoice_id, Invoice.org_id == context.org_id)
    )
    if invoice is None:
        raise HTTPException(404, "Invoice not found")
    return invoice


@router.get("")
def list_invoices(context: Org) -> list[dict]:
    invoices, matches = _matched(context)
    return [_shown(invoice, matches[invoice.id]) for invoice in invoices]


@router.post("", status_code=201)
def add_invoice(body: InvoiceIn, context: Owner) -> dict:
    invoice = Invoice(org_id=context.org_id, **body.model_dump())
    context.session.add(invoice)
    context.session.flush()
    return {"id": str(invoice.id)}


@router.delete("/{invoice_id}", status_code=204)
def delete_invoice(invoice_id: uuid.UUID, context: Owner) -> None:
    context.session.delete(_get(context, invoice_id))


@router.post("/{invoice_id}/confirm", status_code=204)
def confirm_payment(invoice_id: uuid.UUID, body: PaymentIn, context: Owner) -> None:
    invoice = _get(context, invoice_id)
    _, matches = _matched(context)
    if body.transaction_id not in {payment.id for payment in matches[invoice.id].candidates}:
        raise HTTPException(409, "This payment is not available for the invoice")
    invoice.transaction_id = body.transaction_id
    try:
        context.session.flush()
    except IntegrityError:  # confirmed for another invoice by a request running at the same time
        raise HTTPException(409, "This payment is not available for the invoice") from None


@router.post("/{invoice_id}/reject", status_code=204)
def reject_payment(invoice_id: uuid.UUID, body: PaymentIn, context: Owner) -> None:
    invoice = _get(context, invoice_id)
    exists = context.session.scalar(
        select(Transaction.id).where(Transaction.id == body.transaction_id, Transaction.org_id == context.org_id)
    )
    if exists is None:
        raise HTTPException(404, "Transaction not found")
    if invoice.transaction_id == body.transaction_id:
        invoice.transaction_id = None
    context.session.execute(
        insert(InvoiceRejection)
        .values(org_id=context.org_id, invoice_id=invoice.id, transaction_id=body.transaction_id)
        .on_conflict_do_nothing()
    )
