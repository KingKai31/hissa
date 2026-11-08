"""persons.migrated/residence (stall-code inputs); outbox retry columns

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("persons", sa.Column("migrated", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("persons", sa.Column("residence", sa.String(100), nullable=True))
    op.add_column("outbox", sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("outbox", sa.Column("last_error", sa.String(200), nullable=True))
    op.create_index("ix_outbox_pending", "outbox", ["id"], postgresql_where=sa.text("delivered_at IS NULL"))


def downgrade() -> None:
    op.drop_index("ix_outbox_pending", table_name="outbox")
    op.drop_column("outbox", "last_error")
    op.drop_column("outbox", "next_attempt_at")
    op.drop_column("persons", "residence")
    op.drop_column("persons", "migrated")
