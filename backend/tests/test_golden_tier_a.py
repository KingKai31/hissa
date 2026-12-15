"""The eight Tier A golden cases (docs/tier_a_golden_cases.md): exact outcomes, exact refusal reasons.

Drives the real router over the real ledger in data/legal. No database needed.
"""
from datetime import date
from pathlib import Path

import pytest

from app.domain.refusals import CATALOGUE
from app.domain.refusals import RefusalCode as R
from app.domain.router import JurisdictionRouter
from app.domain.routing import LandClass, PersonalLaw, Refused, Resolved, RouteRequest, SixthSchedule, TribalStatus
from app.domain.rulepack import Provision, RecordKind, RulePack
from app.infrastructure.rulepack_loader import load_pack

LEGAL = Path(__file__).resolve().parents[2] / "data" / "legal"
POST, MID = date(2010, 1, 1), date(2000, 1, 1)
S6, S24, HMGA_8_2 = "Central:HSA:6 (as printed)", "Central:HSA:24", \
    "Central:HMGA:8(2) - negative finding: recording an inherited interest"
KA_S6A, TN_S29A = "Karnataka:HSA:6A (Karnataka amendment)", "Tamil Nadu:HSA:29-A (Tamil Nadu amendment)"
KL_S15, KL_SHARIAT = "Kerala:HSA:15 (Kerala amendment)", "Kerala:MPLSAA:2 (Kerala substitution)"


@pytest.fixture(scope="module")
def pack() -> RulePack:
    return load_pack(LEGAL)


@pytest.fixture(scope="module")
def router(pack: RulePack) -> JurisdictionRouter:
    return JurisdictionRouter(pack)


def req(**kw: object) -> RouteRequest:
    base: dict[str, object] = dict(
        state="Karnataka", land_class=LandClass.AGRICULTURAL, personal_law=PersonalLaw.HINDU,
        tribal_status=TribalStatus.NOT_SCHEDULED_TRIBE, sixth_schedule=SixthSchedule.NO, alleged_occurred_on=POST)
    base.update(kw)
    return RouteRequest(**base)  # type: ignore[arg-type]


def _refused(out: object) -> Refused:
    assert isinstance(out, Refused), out
    return out


def test_ledger_counts_match_the_report(pack: RulePack) -> None:
    kinds = {k: len(pack.of_kind(k)) for k in RecordKind}
    assert kinds == {RecordKind.EXECUTABLE: 32, RecordKind.NEGATIVE_FINDING: 2, RecordKind.UNVERIFIED: 4}


def test_1_hsa_s6_is_dated_from_the_printed_2005_footnote(router: JurisdictionRouter, pack: RulePack) -> None:
    out = router.resolve(req())
    assert isinstance(out, Resolved) and S6 in out.record_ids
    rec = pack.get(S6)
    assert rec is not None and rec.kind is RecordKind.EXECUTABLE
    assert rec.effective_from == date(2005, 9, 9)
    assert "9-9-2005" in rec.commencement and "printed footnote" in rec.commencement
    assert rec.status_on(date(2005, 9, 8)) is Provision.NOT_YET_IN_FORCE
    assert rec.status_on(date(2005, 9, 9)) is Provision.IN_FORCE


def test_2_hsa_s24_returns_the_verified_omission_not_a_rule(router: JurisdictionRouter, pack: RulePack) -> None:
    out = router.resolve(req())
    assert isinstance(out, Resolved)
    rec = pack.get(S24)
    assert rec is not None and rec.kind is RecordKind.NEGATIVE_FINDING and rec.omitted
    assert S24 not in out.record_ids
    assert (S24, Provision.OMITTED) in out.date_keyed


def test_3_hmga_s8_2_is_a_negative_finding_not_a_listed_permission_act(router: JurisdictionRouter,
                                                                       pack: RulePack) -> None:
    out = router.resolve(req())
    assert isinstance(out, Resolved)
    rec = pack.get(HMGA_8_2)
    assert rec is not None and rec.kind is RecordKind.NEGATIVE_FINDING
    assert out.negative_finding_ids == (HMGA_8_2,)
    assert HMGA_8_2 not in out.record_ids


@pytest.mark.parametrize("rid,kw", [
    (KA_S6A, dict(alleged_occurred_on=MID)),
    (TN_S29A, dict(state="Tamil Nadu")),
    (KL_S15, dict(state="Kerala")),
])
def test_unverified_state_amendments_are_never_in_force(pack: RulePack, rid: str, kw: dict[str, object]) -> None:
    rec = pack.get(rid)
    assert rec is not None and rec.kind is RecordKind.UNVERIFIED and rec.effective_from is None
    assert rec.status_on(POST) is Provision.NOT_YET_IN_FORCE and rec.unverified_settling_document


def test_4_karnataka_s6a_refuses_and_names_the_gazette(router: JurisdictionRouter, pack: RulePack) -> None:
    out = _refused(router.resolve(req(alleged_occurred_on=MID)))
    assert [r.code for r in out.refusals] == [R.KARNATAKA_S6A_UNVERIFIED]
    r = out.primary
    assert r.reason == CATALOGUE[R.KARNATAKA_S6A_UNVERIFIED].reason
    assert r.resolving_document == pack.get(KA_S6A).unverified_settling_document  # type: ignore[union-attr]
    assert "Karnataka Gazette" in r.resolving_document and "Karnataka Act 23 of 1994" in r.resolving_document


def test_5_tamil_nadu_s29a_refuses_and_names_the_gazette_for_the_1989_1990_conflict(
        router: JurisdictionRouter, pack: RulePack) -> None:
    out = _refused(router.resolve(req(state="Tamil Nadu")))
    assert [r.code for r in out.refusals] == [R.TAMIL_NADU_S29A_UNVERIFIED]
    r = out.primary
    assert r.reason == CATALOGUE[R.TAMIL_NADU_S29A_UNVERIFIED].reason and "1989 vs 1990" in r.reason
    assert r.resolving_document == pack.get(TN_S29A).unverified_settling_document  # type: ignore[union-attr]
    assert "Tamil Nadu Gazette" in r.resolving_document and "Act 1 of 1990" in r.resolving_document


def test_6_kerala_s15_refuses_and_names_the_kerala_gazette(router: JurisdictionRouter, pack: RulePack) -> None:
    out = _refused(router.resolve(req(state="Kerala")))
    r = out.primary
    assert r.code is R.KERALA_JHF_ABOLISHED  # the code the catalogue assigns; see the note in the PR
    assert r.resolving_document == pack.get(KL_S15).unverified_settling_document  # type: ignore[union-attr]
    assert "Kerala Gazette" in r.resolving_document and "Kerala Act 17 of 2016" in r.resolving_document


def test_7_hama_s12_act_date_is_21_december_1956(pack: RulePack) -> None:
    rec = pack.get("Central:HAMA:12")
    assert rec is not None and rec.kind is RecordKind.EXECUTABLE
    assert rec.effective_from == date(1956, 12, 21) and "title page" in rec.commencement
    assert rec.status_on(date(1956, 12, 20)) is Provision.NOT_YET_IN_FORCE
    assert rec.status_on(date(1956, 12, 21)) is Provision.IN_FORCE


def test_8_shariat_s2_uses_the_central_record_and_declines_the_kerala_substitution(
        router: JurisdictionRouter, pack: RulePack) -> None:
    central = pack.get("Central:MPLSAA:2")
    assert central is not None and central.kind is RecordKind.EXECUTABLE
    assert central.effective_from == date(1937, 10, 7) and "7th October, 1937" in central.commencement
    kerala = pack.get(KL_SHARIAT)
    assert kerala is not None and kerala.kind is RecordKind.UNVERIFIED
    assert kerala.status_on(POST) is Provision.NOT_YET_IN_FORCE
    out = _refused(router.resolve(req(state="Kerala", personal_law=PersonalLaw.MUSLIM)))
    assert [r.code for r in out.refusals] == [R.KERALA_SHARIAT_UNVERIFIED]
    assert out.primary.resolving_document == kerala.unverified_settling_document
    assert "Kerala Act 42 of 1963" in out.primary.resolving_document
