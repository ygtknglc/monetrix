"""Token revocation: signing out invalidates every token issued before.

Revision ID: 0006
"""

from alembic import op

revision = "0006"
down_revision = "0005"


def upgrade() -> None:
    op.execute("alter table users add column token_version integer not null default 0")
    op.execute("grant update (token_version) on users to finance_app")


def downgrade() -> None:
    op.execute("alter table users drop column token_version")
