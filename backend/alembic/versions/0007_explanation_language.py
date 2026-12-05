"""Remember the language of a stored anomaly explanation.

Revision ID: 0007
"""

from alembic import op

revision = "0007"
down_revision = "0006"


def upgrade() -> None:
    op.execute("alter table anomalies add column explanation_lang varchar(2) not null default 'tr'")


def downgrade() -> None:
    op.execute("alter table anomalies drop column explanation_lang")
