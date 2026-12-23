<h1 align="center">MONETRIX</h1>

<p align="center"><i>Monetary intelligence, reimagined.</i></p>

<p align="center">
  <b>Shows a small business where its money goes.</b><br>
  Upload a bank statement to see your spending, an estimate of your balance for the next 90 days,<br>
  and payments that look unusual. You can also ask questions in everyday language.
</p>

<p align="center"><b>English</b> · <a href="README.tr.md">Türkçe</a></p>

<p align="center">
  <a href="https://github.com/ygtknglc/monetrix/actions/workflows/ci.yml"><img src="https://github.com/ygtknglc/monetrix/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License: MIT"></a>
</p>

![Dashboard with income, expenses and balance over time](docs/screenshots/dashboard.jpg)

<p align="center"><sub>All screenshots show synthetic data. A portfolio project meant to run on your own computer.</sub></p>

## What you can do with it

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/spending-detail.jpg" alt="Spending by category"></td>
    <td><b>See where the money goes</b><br>Your payments are grouped into categories such as rent, salaries and suppliers. Correct one, and similar payments can follow.</td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/forecast-detail.jpg" alt="Expected balance in 30, 60 and 90 days"></td>
    <td><b>Look ahead 90 days</b><br>Monetrix finds your regular payments and estimates your balance. It warns you if the balance may drop below zero. This is an estimate, not a guarantee.</td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/anomalies-detail.jpg" alt="An unusually large bill and a possible double payment"></td>
    <td><b>Catch unusual payments</b><br>It points out bills far above the usual amount and payments that may have been made twice. You decide whether they are fine.</td>
  </tr>
</table>

- **Ask in your own words:** for example, "How much did I spend on rent this year?" (needs an API key)
- **Search your documents:** upload invoices and contracts as PDFs and find the passage you need.
- **See which invoices are unpaid:** enter the invoices you received; MONETRIX looks for the matching bank payment ([how it decides](docs/invoice-matching.md)).
- **Use it in English or Turkish.**

## Is my data safe?

- **It runs on your computer.** Your data stays in your own local database unless you turn on the AI features.
- **Before anything goes to the AI, sensitive details are hidden:** account, ID, card and phone numbers, e-mail addresses and known company names. Names that appear only inside a payment description can be missed.
- **Businesses are kept apart.** The database itself blocks one business from reading another's records.
- **Every question is logged** in a record that shows if someone changed it.

## Quick start

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/) (running), Git and Python 3.
No API key is needed.

```bash
git clone https://github.com/ygtknglc/monetrix.git
```

```bash
cd monetrix
```

```bash
python3 scripts/make_env.py
```

```bash
docker compose up -d --build
```

On Windows, type `python` instead of `python3`. The first build downloads images and takes a few minutes.

Then open http://localhost:8080. The language follows your browser; the **TR / EN** switch changes it.

1. Create an account with "Create a new account" (any e-mail address, a password of at least 12
   characters). It is stored only in your local database.
2. Under **Accounts**, add a bank account with an opening balance of `150000`.
3. Under **Upload**, choose [`docs/sample/demo-en.csv`](docs/sample/demo-en.csv) (synthetic data), press
   "Read columns", then "Import". With the interface in Turkish, use [`demo.csv`](docs/sample/demo.csv).
4. Look at the **Dashboard**, **Forecast** and **Anomalies**.

The sample is not categorized yet: pick a category for a row under **Transactions** and apply it to similar rows.

Stop the app with `docker compose down`. `docker compose down -v` also deletes all of its data.

### Enable the AI features (optional)

Put your own Anthropic API key in `ANTHROPIC_API_KEY` in `.env`, then run `docker compose up -d`.
Usage is billed to your key. Never commit `.env`.

### Troubleshooting

- **A port is already in use** (often 5432, if PostgreSQL is installed): add `DB_PORT=5433`,
  `API_PORT=8001` or `WEB_PORT=8081` to `.env` and start again. The tests expect the database on 5432.
- **502 right after starting:** the API is still starting. Reload after a few seconds.
- **Password authentication failed:** `.env` was recreated after the database. Run
  `docker compose down -v`, which deletes the local data, then start again.

> **Do not put this on the public internet.** There is no TLS and registration is not rate limited.

## What is AI and what is not

| Feature | How it works | Without an API key |
|---|---|---|
| Categorizing transactions | your correction rules first; optionally an LLM for the rest | rules only |
| Questions in natural language | an LLM writes SQL and explains the result | unavailable |
| Explaining a flagged payment | an LLM, on request | unavailable |
| Document search | a local embedding model and pgvector; nothing leaves the server | works |
| Answers from documents | retrieved passages, masked, go to an LLM that cites them | unavailable |
| Reading an invoice | on request, an LLM proposes the fields from a PDF; you confirm them | enter them by hand |
| Cash forecast | statistics, no model | works |
| Anomaly detection | statistics, no model | works |

In the interface a violet spark marks everything that uses a model, and the statistical pages say that
no model decides what they show.

The automated tests use fake model clients, so they run without an API key and cost nothing.

---

## Technical details

A financial intelligence platform for small businesses, with a security layer between every question and
the database, so model-written SQL gets nowhere near anyone else's data. Document questions use
retrieval-augmented generation on pgvector.

Built with FastAPI, PostgreSQL 16 (row-level security, pgvector), React, TypeScript and the Claude API.

Full screenshots: [dashboard](docs/screenshots/dashboard.jpg), [spending](docs/screenshots/spending.jpg),
[forecast](docs/screenshots/forecast.jpg), [anomalies](docs/screenshots/anomalies.jpg),
[transactions](docs/screenshots/transactions.jpg), [login](docs/screenshots/login.jpg).

### Security in short

- Model-written SQL passes an allowlist check on its syntax tree, then runs as a role that can only
  `SELECT` a few columns and cannot choose its organization.
- PostgreSQL row-level security separates organizations.
- Personal data is masked before anything is sent to the model; counterparties become pseudonyms.
- Every question is written to an append-only, HMAC hash-chained audit log.

Details and what is *not* protected: [threat model](docs/threat-model.md), [architecture](docs/architecture.md).

### Features

- Registration and login (Argon2 password hashes, 30-minute JWT, server-side sign-out), `owner` and `viewer` roles
- Member management: an owner adds registered users by e-mail and removes them
- Bank accounts with IBAN encrypted in the application layer and masked in responses
- CSV/XLSX statement upload with column mapping, Turkish and English number formats, duplicate detection
- Dashboard: balance over time, monthly income and expense, spending by category
- Questions, 30/60/90-day forecast, unusual and double payments, audit page
- PDF invoices and contracts: semantic search and answers with page-level sources
- Rate limits on model requests and failed logins
- English and Turkish interface; AI answers follow the chosen language. Amounts are in Turkish lira

### Configuration notes

`make_env.py` writes `.env` with new random passwords and keys and never replaces an existing file.
Database roles are created only when the volume is first initialized, so keep that file. The API is at
http://localhost:8000, with interactive docs at http://localhost:8000/docs.

To generate other synthetic statements:

```bash
python3 backend/scripts/generate_demo.py 7 --anomalies --english > my-demo.csv
```

In Windows PowerShell 5 this redirect produces an encoding the upload rejects; use the committed sample there.

### Asking questions (needs an API key)

The question is masked, the model writes one `SELECT`, the guard checks and rewrites it, and a read-only
role runs it. The first 50 result rows are masked and sent back to the model for a short explanation.
The SQL that ran is shown next to the answer. See [the threat model](docs/threat-model.md).

Owners can read every question, its SQL and its outcome on the audit page, which also verifies the
hash chain.

To measure SQL quality on the synthetic data (real API calls, billed to your key):

```bash
cd backend && .venv/bin/python -m scripts.evaluate --email you@example.com
```

To measure how well invoices are read, on five synthetic ones (real API calls, billed to your key):

```bash
cd backend && .venv/bin/python -m scripts.evaluate_invoices
```

### Documents: search and answers (RAG)

Owners upload PDFs (invoices, contracts; up to 10 MB and 200 pages). Scanned pages without a text layer are recognised on the server with Tesseract (Turkish and English, the first 10 such pages), so their text is masked like any other before a model sees it; accuracy on real scans has not been measured. The API reads the
text page by page with `pypdf`, splits it into overlapping chunks of about 900 characters, and embeds each
chunk with [`paraphrase-multilingual-MiniLM-L12-v2`](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2)
(384 dimensions, Turkish and English) through `fastembed`, on the server. The vectors go into a
`vector(384)` column with an HNSW index.

- **Search only** embeds the query and returns the nearest passages by cosine distance. It needs no API key and
  sends nothing out.
- **Ask** takes the five nearest passages, masks them like everything else that reaches the model, and
  asks the LLM to answer from them alone and to cite the passages it used. The interface shows the answer
  with the cited file names, pages and text.

Both tables use the same row-level security as the rest of the data, so a search can only reach the caller's
organization; `finance_query` has no access to them. The PDF itself is not stored, only its text chunks.

The model (about 220 MB) is downloaded on first use into the `models` volume. Scanned PDFs without a text
layer are rejected; there is no OCR.

If your database volume was created before this feature, it has no `vector` extension and the migration
stops with a message: run `docker compose down -v` (deletes local data) and start again.

### AI categorization (optional)

Without `ANTHROPIC_API_KEY` in `.env` nothing leaves your machine. With it, an owner can press
"Categorize with AI". Only then, for uncategorized rows, the masked description and the direction
(money in or out) are sent to the Anthropic API, along with the category names. Usage is billed to
your key. After editing `.env`, run `docker compose up -d` (a plain restart does not reload it).
The model is set by `LLM_MODEL`. A key exported in your shell overrides `.env`.

Masking replaces IBANs, Turkish ID numbers, phone and card numbers, e-mail addresses, long digit runs
and **known** counterparty names (from the counterparty column). Personal names that appear only inside
a description, addresses and abbreviated company names are **not** detected. Amounts and dates written
inside a description are sent as they are.

The model's reply is treated as untrusted: only known rows and categories matching the payment direction
are applied, and your own choices are never overwritten.

### Ask from your own assistant (MCP)

`app/mcp_server.py` lets Claude or another MCP client answer "which invoices are unpaid?" from your data. It offers six read-only tools and signs in as you, so roles and tenant isolation apply. Account, card and ID numbers are removed from the answers; company names and amounts are sent to the assistant you connect.

```bash
cd backend && pip install -e '.[mcp]'
```

```bash
claude mcp add monetrix -e MONETRIX_EMAIL=you@example.com -e MONETRIX_PASSWORD=your-password -- "$PWD/.venv/bin/python" -m app.mcp_server
```

Run the second command inside `backend/`. It stores the password in your Claude Code settings, so use a viewer account. `MONETRIX_URL` defaults to `http://localhost:8080/api`; set `MONETRIX_ORG` if you belong to several companies.

### Cash forecast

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

### Anomaly detection

Runs after every upload and category change; an owner can also rescan. Only expenses are checked, transfers are skipped.

- **Unusually large:** within a category (or a payee, if uncategorized) with at least 8 payments, the
  modified z-score (median and median absolute deviation) is above 3.5 **and** the amount is more than
  1.5 times the median.
- **Possible double payment:** the same amount to the same payee within 3 days.

These are hints, not proof: a legitimate second delivery looks like a double payment. "It is fine"
dismisses a finding and the dismissal survives later scans.

An owner can ask for an explanation of one finding (needs an API key, billed). The answer is stored and
reused until the numbers behind the finding change. See the [threat model](docs/threat-model.md) for what is sent.

### Tenant isolation

| Role | Used by | Rights |
|---|---|---|
| `finance_owner` | migrations only | owns the tables |
| `finance_app` | API | limited DML, cannot bypass RLS |
| `finance_query` | model-written SQL | `SELECT` on a few columns; its organization comes from a table it cannot write |

Each request is one transaction. The API verifies membership in the database, then sets
`app.user_id` and `app.org_id` with transaction-local `set_config`. Policies read those settings;
without them no tenant row is visible. `FORCE ROW LEVEL SECURITY` applies the policies to the table owner too.

### Screenshots

With the stack running locally and Google Chrome installed:

```bash
cd frontend && npm run screenshots
```

Each run registers two throwaway synthetic organizations in the local database and writes English images to
`docs/screenshots` and Turkish ones to `docs/screenshots/tr`. `npm run screenshots -- --with-ask`
also asks one real question and writes `ask.jpg` and `audit.jpg` (needs an API key, billed).

### Tests

Tests run against the real `finance_test` database, so the stack's database must be running. They never
call the model API.

```bash
cd backend && python3 -m venv .venv && .venv/bin/pip install -e '.[dev]' && .venv/bin/pytest
```

```bash
cd frontend && npm ci && npm test && npm run build
```

[CI](.github/workflows/ci.yml) runs both, and starts the whole Compose stack once as a smoke test.

### Known limitations

- RLS trusts the context set by the API. It protects against missing filters, not against an attacker
  who can run arbitrary SQL as `finance_app`.
- The `users` table is global and not covered by RLS.
- Uploaded files are not stored; only parsed transactions and document text chunks are.
- Document search has no OCR and does not read tables or images inside PDFs.
- Single currency (TRY). Opening balance means the balance before the oldest transaction.
- Signing out revokes all of a user's tokens, so it signs them out on every device.
- Changing a member's role means removing and adding them again. A newly added member sees the
  organization after signing in again.
- Registration is not rate limited.
- More limits of the question feature are listed in the [threat model](docs/threat-model.md).
- Registration (409) and adding a member (404) reveal whether an email is registered.
- Local development setup only: no TLS.

## License

[MIT](LICENSE): you may use, change and share it. Provided as is, without warranty; it is not financial advice.

## Author

Yiğit Kangalcı ([@ygtknglc](https://github.com/ygtknglc))
