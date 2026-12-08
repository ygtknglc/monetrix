# MONETRIX architecture

## Components

```mermaid
flowchart LR
  B[Browser<br/>React, TypeScript] -->|"/api"| W[nginx<br/>static files, CSP, proxy]
  W --> A[API<br/>FastAPI]
  A -->|finance_app| D[(PostgreSQL 16<br/>pgvector)]
  A -->|"finance_query<br/>(model-written SQL only)"| D
  M[migrate<br/>Alembic, runs once] -->|finance_owner| D
  A -.->|"masked data, optional"| C[Claude API]
  A --- E[embedding model<br/>local, fastembed]
```

| Path | Contents |
|---|---|
| `backend/app/routers` | HTTP endpoints |
| `backend/app/ingest` | reading and parsing statements |
| `backend/app/categorize` | rules, masking, model categorization |
| `backend/app/ask` | SQL guard, read-only runner, model adapter, audit chain |
| `backend/app/insights` | forecast and anomaly detection (no model) |
| `backend/app/documents` | PDF text, chunking, local embeddings, vector search and answers from passages |
| `backend/alembic` | schema, roles' grants, row-level security |
| `db/init` | creates the database roles and the `vector` extension on first start |
| `frontend/src` | the interface |

## A question's path

```mermaid
sequenceDiagram
  participant U as User
  participant A as API
  participant C as Claude API
  participant D as PostgreSQL
  U->>A: question
  A->>C: masked question, category names, date
  C-->>A: one SELECT
  A->>A: guard checks the syntax tree and rewrites it
  A->>D: grant this backend one organization (finance_app)
  A->>D: run the SQL (finance_query, read-only, 5 s)
  D-->>A: at most 200 rows
  A->>C: first 50 rows, masked
  C-->>A: short explanation
  A->>D: append to the audit chain
  A-->>U: rows, SQL, explanation
```

A rejected statement is never run. A database error gives the model one retry, whose SQL passes the same
checks. No database transaction is held open while the model is being called.

## Database roles

| Role | Used by | Rights |
|---|---|---|
| `finance_owner` | migrations | owns the schema; row-level security is forced on it too |
| `finance_app` | API | limited DML under row-level security |
| `finance_query` | model-written SQL | `SELECT` on a few columns, through `reporting` views with `security_invoker` |

The query role cannot pick a tenant: its organization comes from `query_grants`, keyed by backend process
id, which only the API can write.

## Data model

```mermaid
erDiagram
  organizations ||--o{ memberships : has
  users ||--o{ memberships : joins
  organizations ||--o{ accounts : owns
  accounts ||--o{ uploads : receives
  accounts ||--o{ transactions : holds
  counterparties |o--o{ transactions : "paid or paying"
  categories |o--o{ transactions : classifies
  categories ||--o{ category_rules : "matched by"
  transactions ||--o{ anomalies : flagged
  organizations ||--o{ audit_log : records
```

Every table holding an organization's data carries `org_id`, and references between such tables include it,
so a row cannot point into another organization. Money is `NUMERIC(18, 2)`.

## A document question's path

```mermaid
sequenceDiagram
  participant U as User
  participant A as API
  participant E as Embedding model (local)
  participant D as PostgreSQL + pgvector
  participant C as Claude API
  U->>A: question
  A->>E: question
  E-->>A: 384-dimension vector
  A->>D: five nearest chunks by cosine distance (finance_app, RLS)
  D-->>A: passages with file name and page
  A->>C: masked question and numbered, masked passages
  C-->>A: answer and the passage numbers it used
  A-->>U: answer (names restored) and the cited passages
```

"Search only" stops after the database step and returns the passages; nothing is sent to the provider.
