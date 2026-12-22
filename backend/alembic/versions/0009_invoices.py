"""Expense invoices entered by the owner, and the payments confirmed or rejected for them.

Revision ID: 0009
"""

from alembic import op

revision = "0009"
down_revision = "0008"

CTX_ORG = "nullif(current_setting('app.org_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
        create table invoices (
            id uuid primary key,
            org_id uuid not null references organizations(id) on delete cascade,
            vendor varchar(200) not null,
            amount numeric(18, 2) not null check (amount > 0),
            issued_on date not null,
            due_on date check (due_on >= issued_on),
            transaction_id uuid,
            created_at timestamptz not null default now(),
            unique (org_id, id),
            unique (org_id, transaction_id),
            foreign key (org_id, transaction_id) references transactions (org_id, id)
                on delete set null (transaction_id)
        )
    """)
    op.execute("""
        create table invoice_rejections (
            org_id uuid not null references organizations(id) on delete cascade,
            invoice_id uuid not null,
            transaction_id uuid not null,
            primary key (invoice_id, transaction_id),
            foreign key (org_id, invoice_id) references invoices (org_id, id) on delete cascade,
            foreign key (org_id, transaction_id) references transactions (org_id, id) on delete cascade
        )
    """)
    for table in ("invoices", "invoice_rejections"):
        op.execute(f"create index ix_{table}_org_id on {table} (org_id)")
        op.execute(f"alter table {table} enable row level security")
        op.execute(f"alter table {table} force row level security")
        op.execute(f"create policy org_isolation on {table} to finance_app, finance_owner "
                   f"using (org_id = {CTX_ORG}) with check (org_id = {CTX_ORG})")
    # finance_query, which runs model-written SQL, gets no access to invoices.
    op.execute("grant select, insert, update, delete on invoices to finance_app")
    op.execute("grant select, insert on invoice_rejections to finance_app")


def downgrade() -> None:
    op.execute("drop table invoice_rejections, invoices")
