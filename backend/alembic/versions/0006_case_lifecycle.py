"""case lifecycle state alongside the legacy cases.state column

Revision ID: 0006
Revises: 0005
"""
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("cases", sa.Column("lifecycle", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("cases", "lifecycle")
