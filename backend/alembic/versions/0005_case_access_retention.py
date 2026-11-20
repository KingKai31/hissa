"""case_access (lender grants) + cases.erased_at (retention)

Revision ID: 0005
Revises: 0004
"""
from alembic import op
import sqlalchemy as sa

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "case_access",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("case_id", sa.Uuid(), sa.ForeignKey("cases.id"), nullable=False),
        sa.Column("lender_id", sa.Uuid(), sa.ForeignKey("operators.id"), nullable=False),
        sa.Column("granted_by", sa.Uuid(), sa.ForeignKey("operators.id"), nullable=False),
        sa.Column("granted_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("case_id", "lender_id", name="uq_case_access"),
    )
    op.create_index("ix_case_access_case_id", "case_access", ["case_id"])
    op.create_index("ix_case_access_lender_id", "case_access", ["lender_id"])
    op.add_column("cases", sa.Column("erased_at", sa.DateTime(timezone=True), nullable=True))

    # operators manage grants for their own cases only (RLS); lenders read as table owner via card_session.
    op.execute("GRANT SELECT, INSERT, UPDATE ON case_access TO hissa_app")
    op.execute("ALTER TABLE case_access ENABLE ROW LEVEL SECURITY")
    op.execute("CREATE POLICY own_case ON case_access USING (case_id IN (SELECT id FROM cases)) "
               "WITH CHECK (case_id IN (SELECT id FROM cases))")


def downgrade() -> None:
    raise NotImplementedError("forward-only migration")
