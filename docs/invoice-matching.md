# Expense invoice matching

**Goal:** answer "which invoice have I not paid?" from the bank transactions already imported.

## Rules

Matching is deterministic and uses no model. A payment is a candidate for an invoice when:

- it is money out and equals the invoice amount exactly;
- it is booked from 3 days before the issue date to 60 days after the due date (issue date + 30 if there is none);
- it was not rejected for this invoice and is not confirmed for another one.

| Status | When |
|---|---|
| paid | confirmed by the owner, or exactly one candidate names the vendor and no other invoice claims it |
| possible | there are candidates, but the above does not hold |
| overdue / open | no candidate; overdue once the due date has passed |

"Names the vendor" means the first distinctive word of the vendor appears as a word in the payment's
counterparty or description. One payment settles one invoice. Suggestions are computed on each read;
only the owner's confirmations and rejections are stored.

## Out of scope

Sales invoices, partial payments, foreign currency, scanned PDFs.

## Reading an invoice

On the Documents page the owner can ask a model to propose vendor, total, invoice date and due date from one PDF.
The proposal fills the form on the Invoices page; nothing is saved until the owner adds it. A field the document
does not state, or that does not parse, is left empty.

## Steps

1. Manual entry, matching and the Invoices page (no API key needed).
2. "Read invoice": a model proposes the fields from an uploaded PDF, the owner confirms them.
3. Measure the reading on five synthetic invoices.

## Step 1 plan

1. `backend/app/invoices/match.py`: `match(invoices, payments, today) -> {invoice_id: Match}`; `tests/test_invoice_match.py`.
2. Migration `0009_invoices.py`, model `Invoice`, router `/invoices` (list, create, delete, confirm, reject);
   `tests/test_invoices_api.py`. Row-level security; `finance_query` gets no access.
3. `frontend/src/pages/Invoices.tsx`, menu entry, Turkish and English; `frontend/src/invoices.test.tsx`.

**Review focus:** the same amount every month (rent); a confirmed payment reused; another organization's
transaction id; deleting a statement upload that held a confirmed payment; vendor written with Turkish letters.
