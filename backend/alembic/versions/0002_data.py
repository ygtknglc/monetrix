"""Statement data tables.

Revision ID: 0002
"""

from alembic import op

revision = "0002"
down_revision = "0001"

CTX_ORG = "nullif(current_setting('app.org_id', true), '')::uuid"
ORG = "org_id uuid not null references organizations(id) on delete cascade"
TABLES = ("categories", "category_rules", "counterparties", "uploads", "transactions")


def upgrade() -> None:
    # Foreign key checks bypass RLS, so every reference between tenant tables includes org_id.
    op.execute("alter table accounts add constraint accounts_org_id_id unique (org_id, id)")
    op.execute(f"""
        create table categories (
            id uuid primary key, {ORG},
            name varchar(100) not null,
            kind varchar(10) not null check (kind in ('income', 'expense', 'transfer')),
            unique (org_id, name), unique (org_id, id)
        )
    """)
    op.execute(f"""
        create table category_rules (
            id uuid primary key, {ORG},
            pattern varchar(100) not null,
            category_id uuid not null,
            unique (org_id, pattern),
            foreign key (org_id, category_id) references categories (org_id, id) on delete cascade
        )
    """)
    op.execute(f"""
        create table counterparties (
            id uuid primary key, {ORG},
            name varchar(200) not null,
            normalized varchar(200) not null,
            unique (org_id, normalized), unique (org_id, id)
        )
    """)
    op.execute(f"""
        create table uploads (
            id uuid primary key, {ORG},
            account_id uuid not null,
            filename varchar(255) not null,
            created_at timestamptz not null default now(),
            imported integer not null,
            skipped integer not null,
            failed integer not null,
            unique (org_id, id),
            foreign key (org_id, account_id) references accounts (org_id, id) on delete cascade
        )
    """)
    op.execute(f"""
        create table transactions (
            id uuid primary key, {ORG},
            account_id uuid not null,
            upload_id uuid not null,
            booked_on date not null,
            amount numeric(18, 2) not null,
            description varchar(500) not null,
            counterparty_id uuid,
            category_id uuid,
            category_source varchar(4) check (category_source in ('rule', 'llm', 'user')),
            fingerprint varchar(64) not null,
            occurrence integer not null,
            unique (account_id, fingerprint, occurrence),
            foreign key (org_id, account_id) references accounts (org_id, id) on delete cascade,
            foreign key (org_id, upload_id) references uploads (org_id, id) on delete cascade,
            foreign key (org_id, counterparty_id) references counterparties (org_id, id),
            foreign key (org_id, category_id) references categories (org_id, id)
        )
    """)
    op.execute("create index ix_transactions_org_date on transactions (org_id, booked_on)")

    for table in TABLES:
        op.execute(f"create index ix_{table}_org_id on {table} (org_id)")
        op.execute(f"alter table {table} enable row level security")
        op.execute(f"alter table {table} force row level security")
        op.execute(f"create policy org_isolation on {table} using (org_id = {CTX_ORG}) with check (org_id = {CTX_ORG})")
        op.execute(f"grant select, insert, update, delete on {table} to finance_app")


def downgrade() -> None:
    op.execute("drop table transactions, uploads, counterparties, category_rules, categories")
    op.execute("alter table accounts drop constraint accounts_org_id_id")
