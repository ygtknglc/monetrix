"""Core schema with row-level security.

Revision ID: 0001
"""

from alembic import op

revision = "0001"
down_revision = None

CTX_ORG = "nullif(current_setting('app.org_id', true), '')::uuid"
CTX_USER = "nullif(current_setting('app.user_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
        create table organizations (
            id uuid primary key,
            name varchar(200) not null
        )
    """)
    # users is global (no org_id): login needs it before any tenant context exists.
    op.execute("""
        create table users (
            id uuid primary key,
            email varchar(320) not null,
            password_hash varchar(255) not null
        )
    """)
    op.execute("create unique index users_email_lower on users (lower(email))")
    op.execute("""
        create table memberships (
            org_id uuid not null references organizations(id) on delete cascade,
            user_id uuid not null references users(id) on delete cascade,
            role varchar(10) not null constraint memberships_role check (role in ('owner', 'viewer')),
            primary key (org_id, user_id)
        )
    """)
    op.execute("""
        create table accounts (
            id uuid primary key,
            org_id uuid not null references organizations(id) on delete cascade,
            name varchar(200) not null,
            iban_encrypted varchar(500),
            currency varchar(3) not null default 'TRY' constraint accounts_currency check (currency = 'TRY'),
            opening_balance numeric(18, 2) not null
        )
    """)
    op.execute("create index ix_accounts_org_id on accounts (org_id)")

    for table in ("organizations", "memberships", "accounts"):
        op.execute(f"alter table {table} enable row level security")
        op.execute(f"alter table {table} force row level security")

    op.execute(f"create policy org_isolation on accounts using (org_id = {CTX_ORG}) with check (org_id = {CTX_ORG})")

    # Reading your own memberships is allowed; writing always requires the org context.
    op.execute(f"create policy member_read on memberships for select using (org_id = {CTX_ORG} or user_id = {CTX_USER})")
    op.execute(f"create policy member_insert on memberships for insert with check (org_id = {CTX_ORG})")
    op.execute(f"create policy member_update on memberships for update using (org_id = {CTX_ORG}) with check (org_id = {CTX_ORG})")
    op.execute(f"create policy member_delete on memberships for delete using (org_id = {CTX_ORG})")

    op.execute(f"""
        create policy org_read on organizations for select using (
            id = {CTX_ORG}
            or exists (select 1 from memberships m where m.org_id = organizations.id and m.user_id = {CTX_USER})
        )
    """)
    op.execute(f"create policy org_insert on organizations for insert with check (id = {CTX_ORG})")
    op.execute(f"create policy org_update on organizations for update using (id = {CTX_ORG}) with check (id = {CTX_ORG})")

    op.execute("grant select, insert on users to finance_app")
    op.execute("grant select, insert, update on organizations to finance_app")
    op.execute("grant select, insert, update, delete on memberships, accounts to finance_app")


def downgrade() -> None:
    op.execute("drop table accounts, memberships, users, organizations")
