"""api_keys.role: 'operator' (default) or 'lender'

Revision ID: 0004
Revises: 0003
"""
from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("api_keys", sa.Column("role", sa.String(20), nullable=False, server_default="operator"))
    op.create_check_constraint("api_key_role", "api_keys", "role IN ('operator','lender')")


def downgrade() -> None:
    op.drop_constraint("api_key_role", "api_keys")
    op.drop_column("api_keys", "role")
