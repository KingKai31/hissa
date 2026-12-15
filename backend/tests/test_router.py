"""Stream C: rule-pack loader, route table, router, refusal catalogue."""
import copy
import json
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.domain.jurisdictions import ALL_JURISDICTIONS, STATES, UNION_TERRITORIES
from app.domain.refusals import CATALOGUE
from app.domain.refusals import RefusalCode as R
from app.domain.router import JurisdictionRouter, refusal_codes
from app.domain.routetable import ROUTE_TABLE, Row, partition_defects
from app.domain.routing import LandClass, PersonalLaw, Refused, Resolved, RouteRequest, SixthSchedule, TribalStatus
from app.domain.rulepack import PackError, Provision, RecordKind, build_pack
from app.infrastructure.rulepack_loader import LEDGER_NAME, MANIFEST_NAME, load_pack
from app.infrastructure.safe_paths import PathEscapeError, resolve_within

LEGAL = Path(__file__).resolve().parents[2] / "data" / "legal"
LEDGER = [json.loads(ln) for ln in (LEGAL / LEDGER_NAME).read_text(encoding="utf-8").splitlines() if ln.strip()]
MANIFEST = json.loads((LEGAL / MANIFEST_NAME).read_text(encoding="utf-8"))
NEG = frozenset(MANIFEST["negative_finding_ids"])
COUNTS = {RecordKind(k): v for k, v in MANIFEST["expected_counts"].items()}
POST, PRE = date(2010, 1, 1), date(2000, 1, 1)
_SHARED = JurisdictionRouter(load_pack(LEGAL))


@pytest.fixture(scope="module")
def pack():  # type: ignore[no-untyped-def]
    return load_pack(LEGAL)


@pytest.fixture(scope="module")
def router(pack):  # type: ignore[no-untyped-def]
    return JurisdictionRouter(pack)


def req(**kw: object) -> RouteRequest:
    base = dict(state="Karnataka", land_class=LandClass.AGRICULTURAL, personal_law=PersonalLaw.HINDU,
                tribal_status=TribalStatus.NOT_SCHEDULED_TRIBE, sixth_schedule=SixthSchedule.NO, alleged_occurred_on=POST)
    base.update(kw)
    return RouteRequest(**base)  # type: ignore[arg-type]


def codes(out: Resolved | Refused) -> tuple[R, ...]:
    return refusal_codes(out)


# ---- loader ----
def test_pack_counts_and_flags(pack) -> None:  # type: ignore[no-untyped-def]
    assert len(pack.records) == 38
    assert {k: len(pack.of_kind(k)) for k in RecordKind} == {
        RecordKind.EXECUTABLE: 32, RecordKind.NEGATIVE_FINDING: 2, RecordKind.UNVERIFIED: 4}
    assert {r.record_id for r in pack.of_kind(RecordKind.NEGATIVE_FINDING)} == NEG
    assert len(pack.settling_documents()) == 4


def _mut(i: int, **kw: object) -> list[dict[str, object]]:
    rows = copy.deepcopy(LEDGER)
    rows[i].update(kw)
    return rows


@pytest.mark.parametrize("rows", [
    _mut(0, retrieval_date="15-12-2026"),
    _mut(0, retrieval_date="2026-13-45"),
    _mut(0, source_url="http://evil.example/x"),
    _mut(0, verification_status="MAYBE"),
    _mut(0, instrument="The Unknown Act, 1900"),
    _mut(0, effective_interval="whenever"),
    _mut(0, effective_interval="2005-01-01 to 1999-01-01"),
    _mut(0, operative_quotation=""),
    _mut(0, unverified_settling_document="x"),
    _mut(23, unverified_settling_document=None),
    _mut(23, effective_interval="2000-01-01 to null"),
    _mut(0, extra_field="x"),
], ids=lambda r: "case")
def test_malformed_record_refuses_start(rows) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(PackError):
        build_pack(rows, NEG, COUNTS)


def test_missing_field_refuses_start() -> None:
    rows = copy.deepcopy(LEDGER)
    del rows[3]["amendment_history"]
    with pytest.raises(PackError):
        build_pack(rows, NEG, COUNTS)


def test_count_mismatch_and_bad_negative_id_refuse() -> None:
    with pytest.raises(PackError):
        build_pack(LEDGER, frozenset({"Central:HSA:24"}), COUNTS)
    with pytest.raises(PackError):
        build_pack(LEDGER, NEG | {"Central:HSA:nope"}, COUNTS)
    with pytest.raises(PackError):
        build_pack(LEDGER[:-1], NEG, COUNTS)


def test_unverified_cannot_be_flagged_negative() -> None:
    with pytest.raises(PackError):
        build_pack(LEDGER, NEG | {"Karnataka:HSA:6A (Karnataka amendment)"}, COUNTS)


def test_duplicate_ids_refuse() -> None:
    with pytest.raises(PackError):
        build_pack(LEDGER + [LEDGER[0]], NEG, COUNTS)


def test_loader_rejects_malformed_file(tmp_path: Path) -> None:
    (tmp_path / MANIFEST_NAME).write_text((LEGAL / MANIFEST_NAME).read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / LEDGER_NAME).write_text("not json\n", encoding="utf-8")
    with pytest.raises(PackError):
        load_pack(tmp_path)
    with pytest.raises(PackError):
        load_pack(tmp_path / "missing")


def test_loader_path_traversal(tmp_path: Path) -> None:
    with pytest.raises(PathEscapeError):
        resolve_within(LEGAL, "..", "..", "pyproject.toml")


def test_ledger_file_not_modified_by_loader() -> None:
    before = (LEGAL / LEDGER_NAME).read_bytes()
    load_pack(LEGAL)
    assert (LEGAL / LEDGER_NAME).read_bytes() == before


def test_unverified_and_negative_never_load_executable(pack) -> None:  # type: ignore[no-untyped-def]
    for r in pack.of_kind(RecordKind.UNVERIFIED):
        assert r.kind is not RecordKind.EXECUTABLE and r.status_on(date(2100, 1, 1)) is Provision.NOT_YET_IN_FORCE
        assert r.unverified_settling_document
    assert all(r.kind is not RecordKind.EXECUTABLE for r in pack.of_kind(RecordKind.NEGATIVE_FINDING))


# ---- route table ----
def test_table_partitions_and_covers_all_jurisdictions() -> None:
    assert partition_defects() == []
    assert len(STATES) == 28 and len(UNION_TERRITORIES) == 8
    assert {r.state for r in ROUTE_TABLE} == set(ALL_JURISDICTIONS)


def test_partition_check_detects_gap_and_overlap() -> None:
    assert partition_defects(ROUTE_TABLE[1:])
    assert partition_defects(ROUTE_TABLE + (ROUTE_TABLE[0],))


def test_router_refuses_to_start_on_bad_table(pack, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import app.domain.router as rt
    from app.domain.router import RouterStartupError
    monkeypatch.setattr(rt, "partition_defects", lambda: ["gap"])
    with pytest.raises(RouterStartupError):
        JurisdictionRouter(pack)


def test_zero_and_multiple_matches_refuse(router, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import app.domain.router as rt
    monkeypatch.setattr(rt, "rows_matching", lambda *a: ())
    assert codes(router.resolve(req())) == (R.NO_ROUTE,)
    row = ROUTE_TABLE[0]
    monkeypatch.setattr(rt, "rows_matching", lambda *a: (row, replace(row)))
    assert codes(router.resolve(req())) == (R.MULTIPLE_ROUTES,)


# ---- routing outcomes ----
def test_karnataka_hindu_post_2005_resolves_both_land_classes(router) -> None:  # type: ignore[no-untyped-def]
    for land in (LandClass.AGRICULTURAL, LandClass.NON_AGRICULTURAL):
        out = router.resolve(req(land_class=land))
        assert isinstance(out, Resolved) and out.module_id == "ka.hsa_intestate.post_2005"
        assert len(out.record_ids) == 31 and len(out.negative_finding_ids) == 1
        assert out.parked_unverified and "Karnataka Gazette" in out.parked_unverified[0][1]


def test_only_karnataka_hindu_post_2005_ever_resolves(router) -> None:  # type: ignore[no-untyped-def]
    for s in ALL_JURISDICTIONS:
        for law in (PersonalLaw.HINDU, PersonalLaw.MUSLIM, PersonalLaw.CHRISTIAN):
            for land in (LandClass.AGRICULTURAL, LandClass.NON_AGRICULTURAL):
                for d in (date(1950, 1, 1), PRE, POST):
                    out = router.resolve(req(state=s, personal_law=law, land_class=land, alleged_occurred_on=d))
                    ok = (s == "Karnataka" and law is PersonalLaw.HINDU and d == POST)
                    assert isinstance(out, Resolved) == ok, (s, law, land, d)


@pytest.mark.parametrize("state,land,code", [
    ("Kerala", LandClass.AGRICULTURAL, R.KERALA_JHF_ABOLISHED),
    ("Goa", LandClass.NON_AGRICULTURAL, R.GOA_CIVIL_CODE_ROUTE),
    ("Uttar Pradesh", LandClass.AGRICULTURAL, R.UP_REVENUE_CODE_S108),
    ("Uttar Pradesh", LandClass.NON_AGRICULTURAL, R.STATE_NOT_VERIFIED),
    ("Nagaland", LandClass.AGRICULTURAL, R.ART_371A_NAGALAND),
    ("Mizoram", LandClass.AGRICULTURAL, R.ART_371G_MIZORAM),
    ("Delhi", LandClass.AGRICULTURAL, R.HSA_S4_2_UNSETTLED_BETWEEN_HIGH_COURTS),
    ("Himachal Pradesh", LandClass.AGRICULTURAL, R.HSA_S4_2_UNSETTLED_BETWEEN_HIGH_COURTS),
    ("Tamil Nadu", LandClass.AGRICULTURAL, R.TAMIL_NADU_S29A_UNVERIFIED),
    ("Bihar", LandClass.AGRICULTURAL, R.STATE_NOT_VERIFIED),
    ("Ladakh", LandClass.NON_AGRICULTURAL, R.STATE_NOT_VERIFIED),
])
def test_registered_refusals(router, state, land, code) -> None:  # type: ignore[no-untyped-def]
    out = router.resolve(req(state=state, land_class=land))
    assert isinstance(out, Refused) and codes(out) == (code,)
    assert out.primary.reason and out.primary.rests_on


def test_s4_2_refusal_states_it_is_unsettled_and_picks_no_side(router) -> None:  # type: ignore[no-untyped-def]
    for st_ in ("Delhi", "Himachal Pradesh", "Uttar Pradesh"):
        out = router.resolve(req(state=st_))
        assert isinstance(out, Refused)
        assert "unsettled between High Courts" in out.primary.reason
    assert "Babu Ram" in router.resolve(req(state="Delhi")).primary.rests_on  # type: ignore[union-attr]


def test_maharashtra_and_karnataka_pre_2005_date_keyed(router) -> None:  # type: ignore[no-untyped-def]
    assert codes(router.resolve(req(state="Maharashtra", alleged_occurred_on=PRE))) == (
        R.MAHARASHTRA_1994_COMMENCEMENT_CONFLICT,)
    assert codes(router.resolve(req(alleged_occurred_on=PRE))) == (R.KARNATAKA_S6A_UNVERIFIED,)
    assert codes(router.resolve(req(alleged_occurred_on=date(1950, 1, 1)))) == (R.PRE_HSA_EVENT,)


def test_unverified_refusals_name_settling_document(router) -> None:  # type: ignore[no-untyped-def]
    for kw, frag in ((dict(alleged_occurred_on=PRE), "Karnataka Act 23 of 1994"),
                     (dict(state="Tamil Nadu"), "Tamil Nadu Act 1 of 1990"),
                     (dict(state="Kerala"), "Kerala Act 17 of 2016"),
                     (dict(state="Kerala", personal_law=PersonalLaw.MUSLIM), "Kerala Act 42 of 1963")):
        out = router.resolve(req(**kw))
        assert isinstance(out, Refused) and frag in (out.primary.resolving_document or "")


def test_non_hindu_refused_named(router) -> None:  # type: ignore[no-untyped-def]
    assert codes(router.resolve(req(personal_law=PersonalLaw.MUSLIM))) == (R.PERSONAL_LAW_NOT_SUPPORTED,)


# ---- the tribal / default-to-HSA guard ----
def test_tribal_in_sixth_schedule_area_never_gets_hindu_answer(router) -> None:  # type: ignore[no-untyped-def]
    out = router.resolve(req(state="Meghalaya", tribal_status=TribalStatus.SCHEDULED_TRIBE,
                             sixth_schedule=SixthSchedule.YES))
    assert isinstance(out, Refused)
    assert {R.SCHEDULED_TRIBE_EXCLUDED, R.SIXTH_SCHEDULE_BARRED} <= set(codes(out))


def test_tribal_unknown_is_refusal_not_default(router) -> None:  # type: ignore[no-untyped-def]
    assert codes(router.resolve(req(tribal_status=TribalStatus.UNKNOWN))) == (R.TRIBAL_STATUS_UNKNOWN,)


def test_scheduled_tribe_refused_even_in_launch_state(router) -> None:  # type: ignore[no-untyped-def]
    assert codes(router.resolve(req(tribal_status=TribalStatus.SCHEDULED_TRIBE))) == (R.SCHEDULED_TRIBE_EXCLUDED,)


def test_sixth_schedule_unknown_refuses_in_candidate_states_only(router) -> None:  # type: ignore[no-untyped-def]
    assert R.SIXTH_SCHEDULE_STATUS_UNKNOWN in codes(router.resolve(req(state="Assam", sixth_schedule=SixthSchedule.UNKNOWN)))
    assert isinstance(router.resolve(req(sixth_schedule=SixthSchedule.UNKNOWN)), Resolved)


def test_unknown_inputs_refuse(router) -> None:  # type: ignore[no-untyped-def]
    assert codes(router.resolve(req(state="Atlantis"))) == (R.STATE_UNKNOWN,)
    assert codes(router.resolve(req(land_class=LandClass.UNKNOWN))) == (R.LAND_CLASS_UNKNOWN,)
    assert codes(router.resolve(req(personal_law=PersonalLaw.UNKNOWN))) == (R.PERSONAL_LAW_UNKNOWN,)
    assert isinstance(router.resolve(req(state="  karnataka ")), Resolved)


@settings(max_examples=300, deadline=None)
@given(st.sampled_from(list(ALL_JURISDICTIONS) + ["x"]), st.sampled_from(list(LandClass)),
       st.sampled_from(list(PersonalLaw)), st.sampled_from(list(TribalStatus)), st.sampled_from(list(SixthSchedule)),
       st.one_of(st.none(), st.dates(min_value=date(1900, 1, 1), max_value=date(2100, 1, 1))))
def test_resolved_implies_every_safe_condition(s, land, law, tribal, sixth, d) -> None:  # type: ignore[no-untyped-def]
    out = _SHARED.resolve(RouteRequest(s, land, law, tribal, sixth, d))
    if isinstance(out, Resolved):
        assert (s, law, tribal, sixth) == ("Karnataka", PersonalLaw.HINDU, TribalStatus.NOT_SCHEDULED_TRIBE, SixthSchedule.NO)
        assert land is not LandClass.UNKNOWN and d is not None and d >= date(2005, 9, 9)


# ---- dates ----
def test_s24_both_directions(pack, router) -> None:  # type: ignore[no-untyped-def]
    s24 = pack.get("Central:HSA:24")
    assert s24 is not None
    assert s24.status_on(date(2005, 9, 8)) is Provision.IN_FORCE
    assert s24.status_on(date(2005, 9, 9)) is Provision.OMITTED
    assert s24.status_on(date(2010, 1, 1)) is Provision.OMITTED
    out = router.resolve(req(alleged_occurred_on=date(2005, 9, 9)))
    assert isinstance(out, Resolved) and dict(out.date_keyed)["Central:HSA:24"] is Provision.OMITTED
    assert isinstance(router.resolve(req(alleged_occurred_on=date(2005, 9, 8))), Refused)


def test_null_alleged_date_refuses(router) -> None:  # type: ignore[no-untyped-def]
    assert codes(router.resolve(req(alleged_occurred_on=None))) == (R.ALLEGED_DATE_MISSING,)
    assert codes(router.resolve(req(alleged_occurred_on=None, authority_record_date=POST))) == (R.ALLEGED_DATE_MISSING,)


def test_range_spanning_boundary_refuses_and_never_picks_a_side(router) -> None:  # type: ignore[no-untyped-def]
    out = router.resolve(req(alleged_occurred_on=date(2005, 9, 1), alleged_occurred_until=date(2005, 9, 20)))
    assert codes(out) == (R.DATE_RANGE_SPANS_BOUNDARY,)
    assert codes(router.resolve(req(alleged_occurred_on=date(2005, 9, 1), alleged_occurred_until=date(2005, 9, 9)))) == (
        R.DATE_RANGE_SPANS_BOUNDARY,)
    assert codes(router.resolve(req(alleged_occurred_on=date(1955, 1, 1), alleged_occurred_until=date(1957, 1, 1)))) == (
        R.DATE_RANGE_SPANS_BOUNDARY,)
    assert isinstance(router.resolve(req(alleged_occurred_on=date(2005, 9, 9), alleged_occurred_until=date(2006, 1, 1))), Resolved)
    assert codes(router.resolve(req(alleged_occurred_on=POST, alleged_occurred_until=date(2009, 1, 1)))) == (R.DATE_RANGE_INVALID,)


def test_rule_selection_uses_alleged_date_only(router) -> None:  # type: ignore[no-untyped-def]
    a = router.resolve(req(alleged_occurred_on=PRE, authority_record_date=POST))
    assert codes(a) == (R.KARNATAKA_S6A_UNVERIFIED,)
    b = router.resolve(req(alleged_occurred_on=POST, authority_record_date=PRE))
    assert isinstance(b, Resolved) and b.rule_selection_date == POST


def test_limitation_clock_uses_authority_record_date(router) -> None:  # type: ignore[no-untyped-def]
    out = router.resolve(req(alleged_occurred_on=POST, authority_record_date=date(2024, 3, 1)))
    assert isinstance(out, Resolved)
    assert out.limitation_clock_anchor == date(2024, 3, 1) and out.rule_selection_date == POST
    none = router.resolve(req())
    assert isinstance(none, Resolved) and none.limitation_clock_anchor is None


# ---- Chander Sen ----
@pytest.mark.parametrize("claim", ["ancestral", "coparcenary", "ANCESTRAL property", "self-acquired"])
def test_lay_ancestral_assertion_never_reaches_rule_selection(router, claim) -> None:  # type: ignore[no-untyped-def]
    base = router.resolve(req())
    out = router.resolve(req(asserted_property_character=claim))
    assert isinstance(base, Resolved) and isinstance(out, Resolved)
    assert replace(out, lay_property_assertion_disregarded=False) == base
    assert out.lay_property_assertion_disregarded and out.property_character == "UNDETERMINED"
    assert not base.lay_property_assertion_disregarded


def test_ancestral_assertion_cannot_rescue_a_refused_route(router) -> None:  # type: ignore[no-untyped-def]
    for kw in (dict(state="Kerala"), dict(tribal_status=TribalStatus.UNKNOWN), dict(alleged_occurred_on=None)):
        assert codes(router.resolve(req(**kw))) == codes(router.resolve(req(asserted_property_character="ancestral", **kw)))


# ---- conflicts and missing records ----
def test_intra_route_conflict_refuses(router) -> None:  # type: ignore[no-untyped-def]
    rows = copy.deepcopy(LEDGER)
    dup = copy.deepcopy(rows[5])
    dup["jurisdiction"] = "Karnataka"
    p = build_pack(rows + [dup], NEG, {RecordKind.EXECUTABLE: 33, RecordKind.NEGATIVE_FINDING: 2, RecordKind.UNVERIFIED: 4})
    assert codes(JurisdictionRouter(p).resolve(req())) == (R.RULE_CONFLICT,)


def test_missing_module_record_refuses() -> None:
    rows = [r for r in LEDGER if r["section_and_sub_section"] != "19"]
    p = build_pack(rows, NEG, {RecordKind.EXECUTABLE: 31, RecordKind.NEGATIVE_FINDING: 2, RecordKind.UNVERIFIED: 4})
    assert codes(JurisdictionRouter(p).resolve(req())) == (R.MODULE_RECORD_MISSING,)


# ---- catalogue ----
def test_catalogue_complete_and_wellformed() -> None:
    assert set(CATALOGUE) == set(R)
    for code, spec in CATALOGUE.items():
        assert spec.code is code and spec.reason.strip() and spec.rests_on.strip()
        assert code.value == code.name


def test_no_generic_pending_state_in_source() -> None:
    app = Path(__file__).resolve().parents[1] / "app"
    hits = [p for p in app.rglob("*.py") if "legal_review_pending" in p.read_text(encoding="utf-8")]
    assert hits == []
    assert not any("pending" in c.value.lower() for c in R)


def test_table_row_is_frozen() -> None:
    with pytest.raises(AttributeError):
        ROUTE_TABLE[0].state = "x"  # type: ignore[misc]
    assert isinstance(ROUTE_TABLE[0], Row)


# ---- Tier A golden cases (docs/tier_a_golden_cases.md) ----
def test_golden_manifest_matches_two_negative_findings(pack) -> None:  # type: ignore[no-untyped-def]
    assert NEG == {"Central:HSA:24", "Central:HMGA:8(2) - negative finding: recording an inherited interest"}
    assert {r.record_id for r in pack.of_kind(RecordKind.NEGATIVE_FINDING)} == NEG


def test_golden_1_2_3_7_8_records(pack) -> None:  # type: ignore[no-untyped-def]
    s6 = pack.get("Central:HSA:6 (as printed)")
    assert s6 and s6.kind is RecordKind.EXECUTABLE and s6.effective_from == date(2005, 9, 9)
    s24 = pack.get("Central:HSA:24")
    assert s24 and s24.kind is RecordKind.NEGATIVE_FINDING and s24.status_on(POST) is Provision.OMITTED
    hmga = pack.get("Central:HMGA:8(2) - negative finding: recording an inherited interest")
    assert hmga and hmga.kind is RecordKind.NEGATIVE_FINDING
    assert pack.get("Central:HAMA:12").effective_from == date(1956, 12, 21)  # type: ignore[union-attr]
    shariat = pack.get("Central:MPLSAA:2")
    assert shariat and shariat.kind is RecordKind.EXECUTABLE and shariat.effective_from == date(1937, 10, 7)
    kerala = pack.get("Kerala:MPLSAA:2 (Kerala substitution)")
    assert kerala and kerala.kind is RecordKind.UNVERIFIED and kerala.status_on(date(2100, 1, 1)) is not Provision.IN_FORCE


def test_golden_4_karnataka_s6a_refuses_naming_gazette(router) -> None:  # type: ignore[no-untyped-def]
    out = router.resolve(req(alleged_occurred_on=date(1995, 1, 1)))
    assert isinstance(out, Refused) and codes(out) == (R.KARNATAKA_S6A_UNVERIFIED,)
    assert "Karnataka Gazette" in (out.primary.resolving_document or "")


def test_golden_5_6_8_refuse_naming_documents(router) -> None:  # type: ignore[no-untyped-def]
    tn = router.resolve(req(state="Tamil Nadu"))
    assert isinstance(tn, Refused) and "Tamil Nadu Gazette" in (tn.primary.resolving_document or "")
    ke = router.resolve(req(state="Kerala", land_class=LandClass.NON_AGRICULTURAL))
    assert isinstance(ke, Refused) and "Kerala Gazette" in (ke.primary.resolving_document or "")
    ks = router.resolve(req(state="Kerala", personal_law=PersonalLaw.MUSLIM))
    assert codes(ks) == (R.KERALA_SHARIAT_UNVERIFIED,) and "Kerala Act 42 of 1963" in (ks.primary.resolving_document or "")


def test_parked_unverified_note_never_carries_s6a_rule(router, pack) -> None:  # type: ignore[no-untyped-def]
    out = router.resolve(req())
    assert isinstance(out, Resolved) and out.parked_unverified
    parked_ids = {rid for rid, _ in out.parked_unverified}
    assert parked_ids == {"Karnataka:HSA:6A (Karnataka amendment)"}
    applied = set(out.record_ids) | set(out.negative_finding_ids)
    assert not parked_ids & applied
    for rid in applied:
        rec = pack.get(rid)
        assert rec and rec.kind is not RecordKind.UNVERIFIED and rec.jurisdiction == "Central"
        assert "6A" not in rec.section and "co-parcener in her own right" not in rec.operative_quotation
