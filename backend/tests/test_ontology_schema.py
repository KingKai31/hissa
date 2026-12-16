"""Schema: events are roots; documents are evidence; parcels are lineage; no share/estate."""
import re
import uuid
from datetime import date

import pytest
import sqlalchemy as sa
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.db import get_engine
from app.domain.events import EventKind
from app.infrastructure.data_classification import CLASSIFICATION
from tests.conftest import new_case

BANNED_NAME = re.compile(r"share|estate", re.IGNORECASE)


def _ins(conn: sa.Connection, table: str, **cols: object) -> uuid.UUID:
    row_id = cols.setdefault("id", uuid.uuid4())
    t = sa.Table(table, sa.MetaData(), autoload_with=conn)
    conn.execute(sa.insert(t).values(**cols))
    return row_id  # type: ignore[return-value]


def _document(conn: sa.Connection, case_id: uuid.UUID) -> uuid.UUID:
    return _ins(conn, "documents", case_id=case_id, type="death_certificate", sha256="a" * 64, source="upload")


def _event(conn: sa.Connection, case_id: uuid.UUID, kind: str = "death", **dates: date) -> uuid.UUID:
    return _ins(conn, "juridical_events", case_id=case_id, kind=kind, **dates)


def _prop(conn: sa.Connection, case_id: uuid.UUID, event_id: uuid.UUID, predicate: str) -> uuid.UUID:
    return _ins(conn, "propositions", case_id=case_id, event_id=event_id, predicate=predicate)


def _version(conn: sa.Connection, case_id: uuid.UUID) -> uuid.UUID:
    return _ins(conn, "parcel_versions", case_id=case_id, lineage_id=uuid.uuid4())


def test_event_exists_with_no_document_and_no_dates() -> None:
    case_id = new_case()
    with get_engine().begin() as conn:
        eid = _event(conn, case_id)
        assert conn.execute(sa.text("select count(*) from evidence_links")).scalar_one() == 0
        row = conn.execute(sa.text("select * from juridical_events where id = :i"), {"i": eid}).mappings().one()
    assert all(row[c] is None for c in (
        "alleged_occurred_on", "document_created_on", "authority_recorded_on",
        "system_learned_on", "independently_verified_on"))


def test_five_dates_are_independent_columns() -> None:
    case_id = new_case()
    dates = dict(alleged_occurred_on=date(2001, 1, 1), document_created_on=date(2002, 2, 2),
                 authority_recorded_on=date(2003, 3, 3), system_learned_on=date(2004, 4, 4),
                 independently_verified_on=date(2005, 5, 5))
    with get_engine().begin() as conn:
        eid = _event(conn, case_id, **dates)
        row = conn.execute(sa.text("select * from juridical_events where id = :i"), {"i": eid}).mappings().one()
    assert {k: row[k] for k in dates} == dates


def test_every_event_kind_accepted_and_unknown_rejected() -> None:
    case_id = new_case()
    with get_engine().begin() as conn:
        for kind in EventKind:
            _event(conn, case_id, kind.value)
    with pytest.raises(IntegrityError), get_engine().begin() as conn:
        _event(conn, case_id, "gift")


def test_same_document_supports_one_proposition_and_contradicts_another() -> None:
    case_id = new_case()
    with get_engine().begin() as conn:
        doc = _document(conn, case_id)
        ev = _event(conn, case_id)
        p1, p2 = _prop(conn, case_id, ev, "died_on_2001"), _prop(conn, case_id, ev, "died_on_2003")
        _ins(conn, "evidence_links", case_id=case_id, proposition_id=p1, document_id=doc, stance="supports")
        _ins(conn, "evidence_links", case_id=case_id, proposition_id=p2, document_id=doc, stance="contradicts")
        stances = conn.execute(sa.text("select stance from evidence_links where document_id=:d order by stance"),
                               {"d": doc}).scalars().all()
    assert stances == ["contradicts", "supports"]


def test_invalid_stance_and_duplicate_link_rejected() -> None:
    case_id = new_case()
    with get_engine().begin() as conn:
        doc, ev = _document(conn, case_id), _event(conn, case_id)
        prop = _prop(conn, case_id, ev, "p")
        _ins(conn, "evidence_links", case_id=case_id, proposition_id=prop, document_id=doc, stance="supports")
    with pytest.raises(IntegrityError), get_engine().begin() as conn:
        _ins(conn, "evidence_links", case_id=case_id, proposition_id=prop, document_id=doc, stance="supports")
    with pytest.raises(IntegrityError), get_engine().begin() as conn:
        _ins(conn, "evidence_links", case_id=case_id, proposition_id=prop, document_id=doc, stance="maybe")


def test_survey_number_is_not_an_identity() -> None:
    case_id = new_case()
    with get_engine().begin() as conn:
        v1, v2 = _version(conn, case_id), _version(conn, case_id)
        _ins(conn, "survey_labels", parcel_version_id=v1, survey_no="12", valid_to=date(2010, 1, 1))
        _ins(conn, "survey_labels", parcel_version_id=v2, survey_no="12", valid_from=date(2010, 1, 2))
        _ins(conn, "survey_labels", parcel_version_id=v2, survey_no="12")
    insp = sa.inspect(get_engine())
    pk = insp.get_pk_constraint("survey_labels")["constrained_columns"]
    unique_cols = [c for u in insp.get_unique_constraints("survey_labels") for c in u["column_names"]]
    unique_cols += [c for i in insp.get_indexes("survey_labels") if i["unique"] for c in i["column_names"]]
    assert "survey_no" not in pk and "survey_no" not in unique_cols


def test_split_and_merge_are_representable_and_cycles_refused() -> None:
    case_id = new_case()
    with get_engine().begin() as conn:
        root, a, b, merged = (_version(conn, case_id) for _ in range(4))
        for child, kind in ((a, "split"), (b, "split")):
            conn.execute(sa.text("insert into parcel_version_parents(child_id,parent_id,transition_kind) "
                                 "values (:c,:p,:k)"), {"c": child, "p": root, "k": kind})
        for parent in (a, b):
            conn.execute(sa.text("insert into parcel_version_parents(child_id,parent_id,transition_kind) "
                                 "values (:c,:p,'merge')"), {"c": merged, "p": parent})
    for child, parent in ((root, merged), (a, a)):
        with pytest.raises((DBAPIError, IntegrityError)), get_engine().begin() as conn:
            conn.execute(sa.text("insert into parcel_version_parents(child_id,parent_id,transition_kind) "
                                 "values (:c,:p,'resurvey')"), {"c": child, "p": parent})


def test_interest_binds_person_to_a_parcel_version() -> None:
    case_id = new_case()
    with get_engine().begin() as conn:
        person = _ins(conn, "persons", case_id=case_id, role="heir", name_enc="x", alive=True, is_minor=False)
        version = _version(conn, case_id)
        _ins(conn, "interests", case_id=case_id, person_id=person, parcel_version_id=version, right_kind="co-holder")
    with pytest.raises(IntegrityError), get_engine().begin() as conn:
        _ins(conn, "interests", case_id=case_id, person_id=person, parcel_version_id=uuid.uuid4(), right_kind="x")


def test_no_share_or_estate_name_anywhere_in_the_database() -> None:
    insp = sa.inspect(get_engine())
    tables = [t for t in insp.get_table_names() if t != "alembic_version"]
    names = list(tables)
    for table in tables:
        names += [c["name"] for c in insp.get_columns(table)]
        names += [c["name"] for c in insp.get_check_constraints(table) if c["name"]]
        names += [i["name"] for i in insp.get_indexes(table) if i["name"]]
    assert [n for n in names if n and BANNED_NAME.search(n)] == []


def test_every_column_is_classified_exactly() -> None:
    insp = sa.inspect(get_engine())
    actual = {t: {c["name"] for c in insp.get_columns(t)} for t in insp.get_table_names() if t != "alembic_version"}
    registered = {t: set(cols) for t, cols in CLASSIFICATION.items()}
    assert actual == registered


def test_new_case_tables_are_scoped_to_operator_by_row_security() -> None:
    from tests.conftest import CTX, make_operator
    case_id = new_case()
    with get_engine().begin() as conn:
        _event(conn, case_id)
    other = make_operator("B")

    def visible(op: dict) -> int:
        with get_engine().begin() as conn:
            conn.execute(sa.text("SET LOCAL ROLE hissa_app"))
            conn.execute(sa.text("SELECT set_config('app.operator_id', :o, true)"), {"o": str(op["id"])})
            return conn.execute(sa.text("select count(*) from juridical_events")).scalar_one()

    assert visible(CTX["op_a"]) == 1 and visible(other) == 0
