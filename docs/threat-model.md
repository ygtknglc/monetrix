# Threat model: questions and explanations sent to a model

## What is protected

- Each organization's transactions, accounts and counterparties.
- Credentials: password hashes, encrypted IBANs, database passwords, the API key.
- Personal data that must not reach the model provider.
- The record of what was asked and what ran.

## Trust boundaries

| Source | Trust |
|---|---|
| The user's question | untrusted |
| Statement descriptions and counterparty names | untrusted: anyone who sends a payment can write them |
| SQL and explanations written by the model | untrusted |
| The API process and its `finance_app` connection | trusted |
| PostgreSQL | trusted |

## Layers and the tests that exercise them

| Threat | Control | Tests |
|---|---|---|
| Model writes harmful SQL | Allowlist over the parsed syntax tree; `alias.name` must be a real column; the statement is regenerated from the checked tree | `test_guard.py`, `attacks.py` |
| The guard is bypassed and another tenant is targeted | Separate role; its organization comes from `query_grants`, which it cannot write, so changing session settings has no effect | `test_query_role.py` |
| The guard is bypassed to write or read secrets | `SELECT` on a handful of columns only; no `users`, no IBAN column, no temporary tables | `test_query_role.py`, `test_rls.py` |
| Stacked statements, long running queries, huge results | Extended query protocol, 5 s `statement_timeout`, 200-row cap, new connection per query | `test_runner.py` |
| Personal data sent to the provider | Question, result text and database error messages are masked; counterparties become pseudonyms | `test_ask.py`, `test_masking.py` |
| Prompt injection through statement text | Model calls have no tools; its SQL passes the same checks; its explanation is shown as plain text | `test_ask.py`, `ask.test.tsx` |
| Edited or removed history | Insert-only grant, trigger, per-organization HMAC chain; `GET /audit/verify` | `test_audit.py` |
| Password guessing, cost abuse | 10 failed logins per e-mail per 5 minutes; 10 model requests (questions, explanations, categorization runs) per user per organization per minute | `test_ratelimit.py`, `test_ask.py`, `test_llm.py` |
| A copied token is used after sign-out | Each token carries the user's token version; signing out raises it | `test_auth.py` |

## Anomaly explanations

Detection is local. Only when an owner presses "explain" on one finding, these fields are sent to the
provider: the kind of finding, the payment date and amount, the usual amount, the category name, the
masked description, the counterparty as a pseudonym, and for a double payment the earlier date.
The model has no tools and its reply is shown as plain text. Pseudonyms in it are turned back into names
locally. The same rate limit as for questions applies. Tests: `test_anomaly_api.py`, `insights.test.tsx`.
Explanations are not written to the audit log.

## Document answers

PDF text is extracted, chunked and embedded on the server; the embedding model runs locally. When a user
presses "Ask", the five nearest passages, the file names and the question are masked like statement data and
sent to the provider. A document can contain instructions aimed at the model, so passages are marked as
untrusted data, the model has no tools, can only answer in text and must list the passages it used; the
interface shows those passages next to the answer so a reader can check it. Masking finds IBANs, card, phone
and ID numbers, long digit runs and known counterparties; other names and free-text details in a document are
sent as they are. Chunks are protected by the same row-level security as transactions, and the role that
runs model-written SQL cannot read them. Document questions share the question rate limit and are not
written to the audit log. Tests: `test_documents.py`, `test_query_role.py`, `documents.test.tsx`.

## Audit page

Only owners can list the log (`GET /audit`); viewers get 403. Questions are shown exactly as typed,
including any personal data in them, next to the e-mail of whoever asked, also after that person has
been removed. Everything is rendered as plain text. A question that fails unexpectedly is still recorded.
Tests: `test_audit_api.py`, `test_ask.py`, `audit.test.tsx`.

## Residual risks

- Names of people that appear only inside a description or a question are not recognised and reach the provider.
  So do amounts, dates and category names.
- Database error messages are masked with the same rules and have the same gaps.
- Masking recognises personal data by its shape. SQL that reshapes it first (cutting an IBAN into pieces,
  casting digits to a number) gets it past masking into the explanation request. The model provider is the
  author of that SQL, but text planted in a statement could try to steer it.
- Removing the newest audit entries cannot be detected without anchoring the latest hash elsewhere.
- Rate limits live in memory: they reset on restart and assume one API process. Anyone can lock an e-mail
  out of logging in for five minutes by failing ten times.
- Whoever controls the API process or `finance_app` can name any organization. RLS is not a defence against that.
- PostgreSQL system catalogs are readable by every role. Only the guard keeps the query role away from them;
  if bypassed, it could read schema names and the text of other queries running at the same moment as the same role.
  It could also cancel those queries.
- A query within the limits can still use noticeable memory and CPU for up to 5 seconds.
- A correct-looking query can answer a different question. The SQL is shown so the user can check it.
- The audit log stores questions as typed, including any personal data in them.
- There is no CSV export yet; formula injection protection must come with it.
- Registration has no rate limit and, like adding a member, reveals whether an e-mail is registered.
- A stolen token that is never signed out stays valid until it expires (30 minutes).
- Local development setup only: no TLS.

## Reading an invoice

Only when an owner presses "read invoice", the whole text of that one document (at most 20,000 characters) is sent
to the provider, masked like document answers. The vendor of a first invoice is not yet a known counterparty, so its
name and address are sent as they are; the screen says so. A document can contain instructions aimed at the model:
it has no tools, its reply is limited to four fields that are validated, and nothing is saved until the owner checks
the form and adds the invoice. Tests: `test_read_invoice.py`, `read-invoice.test.tsx`.
