"""Stored anomaly findings.

Revision ID: 0005
"""

from alembic import op

revision = "0005"
down_revision = "0004"

CTX_ORG = "nullif(current_setting('app.org_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("alter table transactions add constraint transactions_org_id_id unique (org_id, id)")
    op.execute("""
        create table anomalies (
            id uuid primary key,
            org_id uuid not null references organizations(id) on delete cascade,
            transaction_id uuid not null,
            related_transaction_id uuid,
            kind varchar(10) not null check (kind in ('outlier', 'duplicate')),
            baseline numeric(18, 2) not null,
            score numeric(18, 2) not null,
            dismissed boolean not null default false,
            explanation text,
            detected_at timestamptz not null default now(),
            unique (org_id, transaction_id, kind),
            foreign key (org_id, transaction_id) references transactions (org_id, id) on delete cascade,
            foreign key (org_id, related_transaction_id) references transactions (org_id, id) on delete cascade
        )
    """)
    op.execute("alter table anomalies enable row level security")
    op.execute("alter table anomalies force row level security")
    op.execute(f"create policy org_isolation on anomalies to finance_app, finance_owner "
               f"using (org_id = {CTX_ORG}) with check (org_id = {CTX_ORG})")
    op.execute("grant select, insert, update, delete on anomalies to finance_app")


def downgrade() -> None:
    op.execute("drop table anomalies")
    op.execute("alter table transactions drop constraint transactions_org_id_id")
