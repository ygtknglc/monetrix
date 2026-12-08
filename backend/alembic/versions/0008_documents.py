"""Uploaded documents and their embedded text chunks.

Revision ID: 0008
"""

from alembic import op

revision = "0008"
down_revision = "0007"

CTX_ORG = "nullif(current_setting('app.org_id', true), '')::uuid"
DIMENSIONS = 384  # app.documents.embed.DIMENSIONS


def upgrade() -> None:
    # Installing the extension needs a superuser (db/init/02-vector.sh); here we only make sure it is present.
    op.execute("""
        do $$ begin
            if not exists (select 1 from pg_extension where extname = 'vector') then
                raise exception 'The vector extension is missing. Use the pgvector/pgvector:pg16 image; '
                    'an existing database needs docker compose down -v, which deletes its data.';
            end if;
        end $$
    """)
    op.execute("""
        create table documents (
            id uuid primary key,
            org_id uuid not null references organizations(id) on delete cascade,
            filename varchar(255) not null,
            pages integer not null,
            chunks integer not null,
            created_at timestamptz not null default now(),
            unique (org_id, id)
        )
    """)
    op.execute(f"""
        create table document_chunks (
            id uuid primary key,
            org_id uuid not null references organizations(id) on delete cascade,
            document_id uuid not null,
            ordinal integer not null,
            page integer not null,
            content text not null,
            embedding vector({DIMENSIONS}) not null,
            unique (document_id, ordinal),
            foreign key (org_id, document_id) references documents (org_id, id) on delete cascade
        )
    """)
    op.execute("create index ix_document_chunks_embedding on document_chunks using hnsw (embedding vector_cosine_ops)")
    for table in ("documents", "document_chunks"):
        op.execute(f"create index ix_{table}_org_id on {table} (org_id)")
        op.execute(f"alter table {table} enable row level security")
        op.execute(f"alter table {table} force row level security")
        op.execute(f"create policy org_isolation on {table} to finance_app, finance_owner "
                   f"using (org_id = {CTX_ORG}) with check (org_id = {CTX_ORG})")
        # finance_query, which runs model-written SQL, gets no access to documents.
        op.execute(f"grant select, insert, delete on {table} to finance_app")


def downgrade() -> None:
    op.execute("drop table document_chunks, documents")
