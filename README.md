# Secure Financial Intelligence Platform

Cash-flow insights for small businesses, with a security layer between every question and the database.

**Status:** phase 1 of 5 (backend foundation). Statement upload, dashboard, natural-language queries,
forecasting and anomaly detection are not built yet.

## What works today

- Registration and login (Argon2 password hashes, 30-minute JWT)
- Organizations with `owner` and `viewer` roles
- Bank accounts with IBAN encrypted in the application layer and masked in responses
- Tenant isolation enforced by PostgreSQL row-level security, covered by tests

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

The API is at http://localhost:8000, interactive docs at http://localhost:8000/docs.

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
| `finance_query` | reserved for natural-language queries | read-only by default, no table grants yet |

Each request is one transaction. The API verifies membership in the database, then sets
`app.user_id` and `app.org_id` with transaction-local `set_config`. Policies read those settings;
without them no tenant row is visible. `FORCE ROW LEVEL SECURITY` applies the policies to the table owner too.

## Known limitations

- RLS trusts the context set by the API. It protects against missing filters, not against an attacker
  who can run arbitrary SQL as `finance_app`.
- The `users` table is global and not covered by RLS.
- No rate limiting, audit log or token revocation yet. Removed members lose access immediately.
- Registration (409) and adding a member (404) reveal whether an email is registered.
- Local development setup only: no TLS.
