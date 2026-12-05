"""Append-only audit log of natural language questions.

Revision ID: 0004
"""

from alembic import op

revision = "0004"
down_revision = "0003"

CTX_ORG = "nullif(current_setting('app.org_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
        create table audit_log (
            org_id uuid not null references organizations(id),
            seq integer not null,
            user_id uuid not null,  -- no foreign key: the record outlives the user
            created_at timestamptz not null,
            question text not null,
            sql text,
            status varchar(12) not null check (status in ('ok', 'rejected', 'error', 'unanswerable')),
            reason text,
            row_count integer,
            prev_hash char(64) not null,
            hash char(64) not null,
            primary key (org_id, seq)
        )
    """)
    op.execute("alter table audit_log enable row level security")
    op.execute("alter table audit_log force row level security")
    op.execute(f"create policy org_isolation on audit_log to finance_app, finance_owner "
               f"using (org_id = {CTX_ORG}) with check (org_id = {CTX_ORG})")
    op.execute("grant select, insert on audit_log to finance_app")
    op.execute("""
        create function audit_log_refuse_change() returns trigger language plpgsql as $$
        begin
            raise exception 'audit_log is append-only';
        end $$
    """)
    op.execute("""
        create trigger audit_log_append_only before update or delete on audit_log
        for each row execute function audit_log_refuse_change()
    """)


def downgrade() -> None:
    op.execute("drop table audit_log")
    op.execute("drop function audit_log_refuse_change()")
