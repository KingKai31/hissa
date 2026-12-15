"""consent, notices, women protections, api keys, row-level security

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

CASE_TABLES = ["parcels", "persons", "relations", "documents", "consents", "stall_codes",
               "packets", "events", "notices"]
OPERATOR = "NULLIF(current_setting('app.operator_id', true), '')::uuid"


def upgrade() -> None:
    # --- cases: protection flags + retention snapshots
    op.add_column("cases", sa.Column("fee_eligible", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.add_column("cases", sa.Column("dlsa_flag", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("cases", sa.Column("cool_off_until", sa.DateTime(timezone=True), nullable=True))
    op.add_column("cases", sa.Column("women_baseline", sa.Integer(), nullable=True))
    op.add_column("cases", sa.Column("women_at_packet", sa.Integer(), nullable=True))
    op.add_column("cases", sa.Column("women_at_certification", sa.Integer(), nullable=True))
    op.add_column("persons", sa.Column("listed", sa.Boolean(), nullable=False, server_default=sa.true()))

    # --- consents: per heir, per purpose
    op.drop_constraint("consents_person_id_key", "consents", type_="unique")
    op.add_column("consents", sa.Column("purpose", sa.String(50), nullable=False,
                                        server_default="succession_processing"))
    op.add_column("consents", sa.Column("guardian_person_id", sa.Uuid(), nullable=True))
    op.create_foreign_key("consents_guardian_fk", "consents", "persons", ["guardian_person_id"], ["id"])
    op.create_unique_constraint("uq_consents_person_purpose", "consents", ["person_id", "purpose"])
    op.drop_constraint("consent_channel", "consents", type_="check")
    op.create_check_constraint(
        "consent_channel", "consents",
        "channel IN ('ivr','whatsapp','in_person','sms','sakhi')")

    # --- notices
    op.create_table(
        "notices",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("case_id", sa.Uuid(), sa.ForeignKey("cases.id"), nullable=False),
        sa.Column("person_id", sa.Uuid(), sa.ForeignKey("persons.id"), nullable=False),
        sa.Column("channel", sa.String(32), nullable=False),
        sa.Column("via_initiator", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("channel IN ('ivr','whatsapp','in_person','sms','sakhi')", name="notice_channel"),
    )
    op.create_index("ix_notices_case_id", "notices", ["case_id"])
    op.create_index("ix_notices_person_id", "notices", ["person_id"])

    # --- api keys (hash only)
    op.create_table(
        "api_keys",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("operator_id", sa.Uuid(), sa.ForeignKey("operators.id"), nullable=False),
        sa.Column("key_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    )

    # --- row-level security: the API runs as hissa_app (no BYPASSRLS, no DELETE)
    op.execute("""
        DO $$ BEGIN
          IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'hissa_app') THEN
            CREATE ROLE hissa_app NOLOGIN NOSUPERUSER NOBYPASSRLS;
          END IF;
          EXECUTE format('GRANT hissa_app TO %I', current_user);
        END $$""")
    op.execute("GRANT USAGE ON SCHEMA public TO hissa_app")
    for t in ["operators", "cases"] + CASE_TABLES:
        priv = "SELECT, INSERT" if t == "events" else "SELECT, INSERT, UPDATE"
        op.execute(f"GRANT {priv} ON {t} TO hissa_app")
    op.execute("GRANT SELECT, INSERT ON outbox TO hissa_app")
    op.execute("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO hissa_app")
    # api_keys: deliberately no grant to hissa_app.

    op.execute("ALTER TABLE operators ENABLE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY own_row ON operators USING (id = {OPERATOR})")
    op.execute("ALTER TABLE cases ENABLE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY own_cases ON cases USING (operator_id = {OPERATOR}) "
               f"WITH CHECK (operator_id = {OPERATOR})")
    for t in CASE_TABLES:
        op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY own_case ON {t} USING (case_id IN (SELECT id FROM cases)) "
                   f"WITH CHECK (case_id IN (SELECT id FROM cases))")
    op.execute("ALTER TABLE outbox ENABLE ROW LEVEL SECURITY")
    op.execute("CREATE POLICY own_case ON outbox USING (event_id IN (SELECT id FROM events)) "
               "WITH CHECK (event_id IN (SELECT id FROM events))")


def downgrade() -> None:
    op.execute("DROP POLICY own_case ON outbox")
    op.execute("ALTER TABLE outbox DISABLE ROW LEVEL SECURITY")
    for t in CASE_TABLES:
        op.execute(f"DROP POLICY own_case ON {t}")
        op.execute(f"ALTER TABLE {t} DISABLE ROW LEVEL SECURITY")
    op.execute("DROP POLICY own_cases ON cases")
    op.execute("ALTER TABLE cases DISABLE ROW LEVEL SECURITY")
    op.execute("DROP POLICY own_row ON operators")
    op.execute("ALTER TABLE operators DISABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM hissa_app")
    op.execute("REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM hissa_app")
    op.execute("REVOKE USAGE ON SCHEMA public FROM hissa_app")
    op.drop_table("api_keys")
    op.drop_index("ix_notices_person_id", table_name="notices")
    op.drop_index("ix_notices_case_id", table_name="notices")
    op.drop_table("notices")
    op.drop_constraint("consent_channel", "consents", type_="check")
    op.create_check_constraint("consent_channel", "consents", "channel IN ('ivr','whatsapp','in_person','sms')")
    op.drop_constraint("uq_consents_person_purpose", "consents", type_="unique")
    op.drop_constraint("consents_guardian_fk", "consents", type_="foreignkey")
    op.drop_column("consents", "guardian_person_id")
    op.drop_column("consents", "purpose")
    op.create_unique_constraint("consents_person_id_key", "consents", ["person_id"])
    op.drop_column("persons", "listed")
    for col in ("women_at_certification", "women_at_packet", "women_baseline",
                "cool_off_until", "dlsa_flag", "fee_eligible"):
        op.drop_column("cases", col)
