# Secure Financial Intelligence Platform

Cash-flow insights for small businesses, with a security layer between every question and the database.

**Status:** phase 4 of 5 (forecast and anomaly detection). All screenshots show synthetic data.

![Dashboard with synthetic data](docs/screenshots/dashboard.jpg)

![Monthly totals and spending by category](docs/screenshots/spending.jpg)

![90-day cash forecast with an 80% band](docs/screenshots/forecast.jpg)

![Flagged payments](docs/screenshots/anomalies.jpg)

More: [login](docs/screenshots/login.jpg), [transactions](docs/screenshots/transactions.jpg).

## What works today

- Registration and login (Argon2 password hashes, 30-minute JWT)
- Organizations with `owner` and `viewer` roles
- Bank accounts with IBAN encrypted in the application layer and masked in responses
- Tenant isolation enforced by PostgreSQL row-level security, covered by tests
- CSV/XLSX statement upload with column mapping, Turkish number and date formats, duplicate detection
- Categories from your own correction rules, optionally from an LLM
- Dashboard: balance over time, monthly income and expense, spending by category (UI in Turkish)
- Questions in natural language, answered through an allowlist SQL guard and a read-only database role
- Append-only, hash-chained audit log of every question; rate limits on questions and failed logins
- 30/60/90-day cash forecast and detection of unusual or double payments, both plain statistics

## Setup

Requires Docker and, for tests, Python 3.12.

```bash
cp .env.example .env
```

Replace every `change-me-*` value, keeping the passwords inside the URLs in sync (use URL-safe characters), then generate the two keys:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"                        # JWT_SECRET
python3 -c "import base64,os; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"  # FIELD_KEY
```

```bash
docker compose up -d --build
```

The app is at http://localhost:8080. The API is at http://localhost:8000, interactive docs at http://localhost:8000/docs.

### Try it with synthetic data

```bash
python3 backend/scripts/generate_demo.py > demo.csv
```

Register, add an account, upload `demo.csv`. Add `--anomalies` to the command to include a double payment
and an unusually large bill.

## Cash forecast

No model is involved.

- Needs at least 90 days of history.
- A payment is recurring when it has the same payee, text (apart from numbers) and direction at least
  three times, at least 80% of the gaps are weekly (6–8 days) or monthly (26–35 days), and the last one
  is no older than 1.5 periods. Its expected amount is the median of the last six.
  A monthly payment made early or late (a weekend moving it across a month end) still counts for the
  month it settles.
- Everything else is averaged per week over up to the last 365 days.
- The shaded band is an 80% interval that assumes independent, roughly normal weekly noise.

Limits: it knows nothing about changes that have not shown up in the history yet, such as a lost
customer or a new loan, and it models no seasons. In backtests on 40 synthetic datasets the real balance
fell inside the band 30 days ahead in 39. The central estimate was clearly better than assuming "nothing
changes" over an 8-day window containing rent and salaries, but **not** over a whole month, where the
synthetic business roughly breaks even. It has not been tested on real bank data.

## Anomaly detection

Runs after every upload; an owner can also rescan. Only expenses are checked, transfers are skipped.

- **Unusually large:** within a category (or a payee, if uncategorized) with at least 8 payments, the
  modified z-score (median and median absolute deviation) is above 3.5 **and** the amount is more than
  1.5 times the median.
- **Possible double payment:** the same amount to the same payee within 3 days.

These are hints, not proof: a legitimate second delivery looks like a double payment. "Sorun yok"
dismisses a finding and the dismissal survives later scans.

An owner can ask for an explanation of one finding (needs an API key, billed). The answer is stored and
reused. See the [threat model](docs/threat-model.md) for what is sent.

## Screenshots

With the stack running locally and Google Chrome installed:

```bash
cd frontend && npm run screenshots
```

Each run registers a new throwaway synthetic organization in the local database. `npm run screenshots -- --with-ask`
also asks one real question and writes `ask.jpg` (needs an API key, billed).

## Asking questions (needs an API key)

The question is masked, the model writes one `SELECT`, the guard checks and rewrites it, and a read-only
role runs it. The first 50 result rows are masked and sent back to the model for a short explanation.
The SQL that ran is shown next to the answer. See [the threat model](docs/threat-model.md).

To measure SQL quality on the synthetic data (real API calls, billed to your key):

```bash
cd backend && .venv/bin/python -m scripts.evaluate --email you@example.com
```

## AI categorization (optional)

Without `ANTHROPIC_API_KEY` in `.env` nothing leaves your machine. With it, an owner can press
"categorize with AI". Only then, for uncategorized rows, the masked description and the direction
(money in or out) are sent to the Anthropic API, along with the category names. Usage is billed to
your key. After editing `.env`, run `docker compose up -d` (a plain restart does not reload it).
The model is set by `LLM_MODEL`. A key exported in your shell overrides `.env`.

Masking replaces IBANs, Turkish ID numbers, phone and card numbers, e-mail addresses, long digit runs
and **known** counterparty names (from the counterparty column). Personal names that appear only inside
a description, addresses and abbreviated company names are **not** detected. Amounts and dates written
inside a description are sent as they are.

The model's reply is treated as untrusted: only known rows and categories matching the payment direction
are applied, and your own choices are never overwritten.

If your `.env` predates this phase, add `QUERY_DATABASE_URL` and `TEST_QUERY_DATABASE_URL` from `.env.example`.

Database roles are created only when the volume is first initialized. After changing database
passwords, run `docker compose down -v` (this deletes all local data).

## Tests

Tests run against the real `finance_test` database.

```bash
cd backend && python3 -m venv .venv && .venv/bin/pip install -e '.[dev]' && .venv/bin/pytest
```

## Tenant isolation

| Role | Used by | Rights |
|---|---|---|
| `finance_owner` | migrations only | owns the tables |
| `finance_app` | API | limited DML, cannot bypass RLS |
| `finance_query` | model-written SQL | `SELECT` on a few columns; its organization comes from a table it cannot write |

Each request is one transaction. The API verifies membership in the database, then sets
`app.user_id` and `app.org_id` with transaction-local `set_config`. Policies read those settings;
without them no tenant row is visible. `FORCE ROW LEVEL SECURITY` applies the policies to the table owner too.

## Known limitations

- RLS trusts the context set by the API. It protects against missing filters, not against an attacker
  who can run arbitrary SQL as `finance_app`.
- The `users` table is global and not covered by RLS.
- Uploaded files are not stored; only parsed transactions are.
- Single currency (TRY). Opening balance means the balance before the oldest transaction.
- Member management has no UI yet.
- No token revocation yet. Removed members lose access immediately.
- More limits of the question feature are listed in the [threat model](docs/threat-model.md).
- Registration (409) and adding a member (404) reveal whether an email is registered.
- Local development setup only: no TLS.
