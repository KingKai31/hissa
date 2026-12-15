"""event-centred ontology, parcel lineage, interests, append-only audit log

Revision ID: 0005
Revises: 0004
"""
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

EVENT_KINDS = ("death", "birth", "marriage", "adoption", "partition", "grant", "transfer",
               "will", "court_order", "mutation", "resurvey")
TRANSITION_KINDS = ("split", "merge", "resurvey", "renumber")
STANCES = ("supports", "contradicts")


def _created_at() -> sa.Column:
    return sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False)


def _in_list(column: str, values: tuple[str, ...]) -> str:
    return column + " IN (" + ", ".join("'" + v + "'" for v in values) + ")"


def upgrade() -> None:
    op.create_table(
        "juridical_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("case_id", sa.Uuid(), sa.ForeignKey("cases.id"), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("subject_person_id", sa.Uuid(), sa.ForeignKey("persons.id"), nullable=True),
        sa.Column("alleged_occurred_on", sa.Date(), nullable=True),
        sa.Column("document_created_on", sa.Date(), nullable=True),
        sa.Column("authority_recorded_on", sa.Date(), nullable=True),
        sa.Column("system_learned_on", sa.Date(), nullable=True),
        sa.Column("independently_verified_on", sa.Date(), nullable=True),
        _created_at(),
        sa.CheckConstraint(_in_list("kind", EVENT_KINDS), name="juridical_event_kind"),
    )
    op.create_index("ix_juridical_events_case_id", "juridical_events", ["case_id"])

    op.create_table(
        "propositions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("case_id", sa.Uuid(), sa.ForeignKey("cases.id"), nullable=False),
        sa.Column("event_id", sa.Uuid(), sa.ForeignKey("juridical_events.id"), nullable=False),
        sa.Column("predicate", sa.String(100), nullable=False),
        sa.Column("asserted_value", postgresql.JSONB(), nullable=True),
        _created_at(),
    )
    op.create_index("ix_propositions_case_id", "propositions", ["case_id"])
    op.create_index("ix_propositions_event_id", "propositions", ["event_id"])

    op.create_table(
        "evidence_links",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("case_id", sa.Uuid(), sa.ForeignKey("cases.id"), nullable=False),
        sa.Column("proposition_id", sa.Uuid(), sa.ForeignKey("propositions.id"), nullable=False),
        sa.Column("document_id", sa.Uuid(), sa.ForeignKey("documents.id"), nullable=False),
        sa.Column("stance", sa.String(20), nullable=False),
        sa.Column("locator", sa.String(200), nullable=True),
        _created_at(),
        sa.CheckConstraint(_in_list("stance", STANCES), name="evidence_link_stance"),
    )
    op.create_index("ix_evidence_links_case_id", "evidence_links", ["case_id"])
    op.create_index("ix_evidence_links_document_id", "evidence_links", ["document_id"])
    op.create_index(
        "uq_evidence_link", "evidence_links",
        ["proposition_id", "document_id", "stance", "locator"],
        unique=True, postgresql_nulls_not_distinct=True,
    )

    op.create_table(
        "parcel_versions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("case_id", sa.Uuid(), sa.ForeignKey("cases.id"), nullable=False),
        sa.Column("lineage_id", sa.Uuid(), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=True),
        sa.Column("valid_to", sa.Date(), nullable=True),
        _created_at(),
        sa.CheckConstraint("valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from",
                           name="parcel_version_interval"),
    )
    op.create_index("ix_parcel_versions_case_id", "parcel_versions", ["case_id"])
    op.create_index("ix_parcel_versions_lineage_id", "parcel_versions", ["lineage_id"])

    op.create_table(
        "parcel_version_parents",
        sa.Column("child_id", sa.Uuid(), sa.ForeignKey("parcel_versions.id"), nullable=False),
        sa.Column("parent_id", sa.Uuid(), sa.ForeignKey("parcel_versions.id"), nullable=False),
        sa.Column("transition_kind", sa.String(20), nullable=False),
        sa.Column("effective_on", sa.Date(), nullable=True),
        sa.PrimaryKeyConstraint("child_id", "parent_id"),
        sa.CheckConstraint("child_id <> parent_id", name="parcel_edge_not_self"),
        sa.CheckConstraint(_in_list("transition_kind", TRANSITION_KINDS), name="parcel_edge_kind"),
    )
    op.create_index("ix_parcel_version_parents_parent_id", "parcel_version_parents", ["parent_id"])
    op.execute("""
        CREATE FUNCTION parcel_edge_acyclic() RETURNS trigger AS $$
        BEGIN
          IF EXISTS (
            WITH RECURSIVE ancestors(id) AS (
              SELECT parent_id FROM parcel_version_parents WHERE child_id = NEW.parent_id
              UNION
              SELECT p.parent_id FROM parcel_version_parents p JOIN ancestors a ON p.child_id = a.id
            )
            SELECT 1 FROM ancestors WHERE id = NEW.child_id
          ) THEN
            RAISE EXCEPTION 'parcel lineage must be acyclic';
          END IF;
          RETURN NEW;
        END; $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE TRIGGER parcel_edge_acyclic BEFORE INSERT OR UPDATE ON parcel_version_parents
        FOR EACH ROW EXECUTE FUNCTION parcel_edge_acyclic()
    """)

    op.create_table(
        "survey_labels",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("parcel_version_id", sa.Uuid(), sa.ForeignKey("parcel_versions.id"), nullable=False),
        sa.Column("survey_no", sa.String(50), nullable=False),
        sa.Column("hissa_no", sa.String(50), nullable=True),
        sa.Column("valid_from", sa.Date(), nullable=True),
        sa.Column("valid_to", sa.Date(), nullable=True),
        sa.CheckConstraint("valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from",
                           name="survey_label_interval"),
    )
    op.create_index("ix_survey_labels_parcel_version_id", "survey_labels", ["parcel_version_id"])
    op.create_index("ix_survey_labels_survey_no", "survey_labels", ["survey_no"])

    op.create_table(
        "interests",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("case_id", sa.Uuid(), sa.ForeignKey("cases.id"), nullable=False),
        sa.Column("person_id", sa.Uuid(), sa.ForeignKey("persons.id"), nullable=False),
        sa.Column("parcel_version_id", sa.Uuid(), sa.ForeignKey("parcel_versions.id"), nullable=False),
        sa.Column("right_kind", sa.String(50), nullable=False),
        sa.Column("held_from", sa.Date(), nullable=True),
        sa.Column("held_to", sa.Date(), nullable=True),
        sa.Column("basis_proposition_id", sa.Uuid(), sa.ForeignKey("propositions.id"), nullable=True),
        _created_at(),
        sa.CheckConstraint("held_to IS NULL OR held_from IS NULL OR held_to >= held_from",
                           name="interest_interval"),
    )
    op.create_index("ix_interests_case_id", "interests", ["case_id"])
    op.create_index("ix_interests_parcel_version_id", "interests", ["parcel_version_id"])

    op.create_table(
        "audit_log",
        sa.Column("id", sa.BigInteger(), autoincrement=True, primary_key=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor", sa.String(100), nullable=False),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("object_type", sa.String(50), nullable=False),
        sa.Column("object_id", sa.String(100), nullable=True),
        sa.Column("case_id", sa.Uuid(), nullable=True),
        sa.Column("correlation_id", sa.String(64), nullable=False),
    )
    op.create_index("ix_audit_log_case_id", "audit_log", ["case_id"])
    op.execute("""
        CREATE FUNCTION audit_log_append_only() RETURNS trigger AS $$
        BEGIN RAISE EXCEPTION 'audit_log is append-only'; END; $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE TRIGGER audit_log_no_mutation BEFORE UPDATE OR DELETE ON audit_log
        FOR EACH ROW EXECUTE FUNCTION audit_log_append_only()
    """)
    op.execute("""
        CREATE TRIGGER audit_log_no_truncate BEFORE TRUNCATE ON audit_log
        FOR EACH STATEMENT EXECUTE FUNCTION audit_log_append_only()
    """)

    _grant_and_scope()
    _backfill_parcel_versions()


def _grant_and_scope() -> None:
    """hissa_app gets the same least-privilege and per-case row security as 0002."""
    op.execute("GRANT SELECT, INSERT, UPDATE ON juridical_events, propositions, evidence_links, "
               "parcel_versions, parcel_version_parents, survey_labels, interests TO hissa_app")
    op.execute("GRANT SELECT, INSERT ON audit_log TO hissa_app")
    op.execute("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO hissa_app")
    for table in ("juridical_events", "propositions", "evidence_links", "parcel_versions", "interests"):
        _enable_case_rls(table)
    op.execute("ALTER TABLE parcel_version_parents ENABLE ROW LEVEL SECURITY")
    op.execute("CREATE POLICY own_case ON parcel_version_parents "
               "USING (child_id IN (SELECT id FROM parcel_versions)) "
               "WITH CHECK (child_id IN (SELECT id FROM parcel_versions))")
    op.execute("ALTER TABLE survey_labels ENABLE ROW LEVEL SECURITY")
    op.execute("CREATE POLICY own_case ON survey_labels "
               "USING (parcel_version_id IN (SELECT id FROM parcel_versions)) "
               "WITH CHECK (parcel_version_id IN (SELECT id FROM parcel_versions))")
    op.execute("ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY")
    op.execute("CREATE POLICY read_own_case ON audit_log FOR SELECT "
               "USING (case_id IN (SELECT id FROM cases))")
    op.execute("CREATE POLICY append_any ON audit_log FOR INSERT WITH CHECK (true)")


_RLS_STATEMENTS = {
    "juridical_events": ("ALTER TABLE juridical_events ENABLE ROW LEVEL SECURITY",
                         "CREATE POLICY own_case ON juridical_events USING (case_id IN (SELECT id FROM cases)) "
                         "WITH CHECK (case_id IN (SELECT id FROM cases))"),
    "propositions": ("ALTER TABLE propositions ENABLE ROW LEVEL SECURITY",
                     "CREATE POLICY own_case ON propositions USING (case_id IN (SELECT id FROM cases)) "
                     "WITH CHECK (case_id IN (SELECT id FROM cases))"),
    "evidence_links": ("ALTER TABLE evidence_links ENABLE ROW LEVEL SECURITY",
                       "CREATE POLICY own_case ON evidence_links USING (case_id IN (SELECT id FROM cases)) "
                       "WITH CHECK (case_id IN (SELECT id FROM cases))"),
    "parcel_versions": ("ALTER TABLE parcel_versions ENABLE ROW LEVEL SECURITY",
                        "CREATE POLICY own_case ON parcel_versions USING (case_id IN (SELECT id FROM cases)) "
                        "WITH CHECK (case_id IN (SELECT id FROM cases))"),
    "interests": ("ALTER TABLE interests ENABLE ROW LEVEL SECURITY",
                  "CREATE POLICY own_case ON interests USING (case_id IN (SELECT id FROM cases)) "
                  "WITH CHECK (case_id IN (SELECT id FROM cases))"),
}


def _enable_case_rls(table: str) -> None:
    enable, policy = _RLS_STATEMENTS[table]
    op.execute(enable)
    op.execute(policy)


def _backfill_parcel_versions() -> None:
    """Each existing parcel row becomes one lineage root with its survey number as a label."""
    op.execute("""
        INSERT INTO parcel_versions (id, case_id, lineage_id)
        SELECT id, case_id, gen_random_uuid() FROM parcels
    """)
    op.execute("""
        INSERT INTO survey_labels (id, parcel_version_id, survey_no, hissa_no)
        SELECT gen_random_uuid(), id, survey_no, hissa_no FROM parcels
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER audit_log_no_truncate ON audit_log")
    op.execute("DROP TRIGGER audit_log_no_mutation ON audit_log")
    op.execute("DROP FUNCTION audit_log_append_only()")
    op.drop_table("audit_log")
    op.drop_table("interests")
    op.drop_table("survey_labels")
    op.execute("DROP TRIGGER parcel_edge_acyclic ON parcel_version_parents")
    op.execute("DROP FUNCTION parcel_edge_acyclic()")
    op.drop_table("parcel_version_parents")
    op.drop_table("parcel_versions")
    op.drop_table("evidence_links")
    op.drop_table("propositions")
    op.drop_table("juridical_events")
