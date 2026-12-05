"""Read-only query layer for natural language questions.

The query role runs SQL written by a model. It must not be able to choose its tenant: a session
setting can be changed by any SQL, so its organization is read from a table it cannot write.

Revision ID: 0003
"""

from alembic import op

revision = "0003"
down_revision = "0002"

CTX_ORG = "nullif(current_setting('app.org_id', true), '')::uuid"
GRANTED = "(select g.org_id from public.query_grants g where g.pid = pg_backend_pid())"
COLUMNS = {
    "transactions": "org_id, account_id, booked_on, amount, description, counterparty_id, category_id",
    "accounts": "id, org_id, name, opening_balance",
    "counterparties": "id, org_id, name",
    "categories": "id, org_id, name, kind",
}


def upgrade() -> None:
    op.execute("create table query_grants (pid integer primary key, org_id uuid not null)")
    op.execute("alter table query_grants enable row level security")
    op.execute("alter table query_grants force row level security")
    # The application role is trusted to name the organization; it can only insert the current one.
    op.execute(f"create policy app_manage on query_grants to finance_app using (true) with check (org_id = {CTX_ORG})")
    op.execute("create policy own_grant on query_grants for select to finance_query using (pid = pg_backend_pid())")
    op.execute("grant select, insert, delete on query_grants to finance_app")
    op.execute("grant select on query_grants to finance_query")

    for table, columns in COLUMNS.items():
        # Permissive policies are OR-ed, so the setting-based policy must not apply to the query role.
        op.execute(f"alter policy org_isolation on {table} to finance_app, finance_owner")
        op.execute(f"create policy query_isolation on {table} for select to finance_query using (org_id = {GRANTED})")
        op.execute(f"grant select ({columns}) on {table} to finance_query")

    op.execute("create schema reporting")
    op.execute("""
        create view reporting.transactions with (security_invoker = true) as
        select t.booked_on, t.amount, t.description, p.name as counterparty,
               c.name as category, c.kind as category_kind, a.name as account
        from public.transactions t
        join public.accounts a on a.org_id = t.org_id and a.id = t.account_id
        left join public.counterparties p on p.org_id = t.org_id and p.id = t.counterparty_id
        left join public.categories c on c.org_id = t.org_id and c.id = t.category_id
    """)
    op.execute("""
        create view reporting.accounts with (security_invoker = true) as
        select name, opening_balance from public.accounts
    """)
    op.execute("grant usage on schema reporting to finance_query")
    op.execute("grant select on reporting.transactions, reporting.accounts to finance_query")


def downgrade() -> None:
    op.execute("drop schema reporting cascade")
    for table, columns in COLUMNS.items():
        op.execute(f"revoke select ({columns}) on {table} from finance_query")
        op.execute(f"drop policy query_isolation on {table}")
        op.execute(f"alter policy org_isolation on {table} to public")
    op.execute("drop table query_grants")
