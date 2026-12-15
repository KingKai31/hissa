"""Route table: one row per disjoint (state, land class, personal law, date segment) cell.

Responsible for: declaring which rule module or named refusal each cell resolves to, and proving
at start-up that the cells partition the space (no gap, no overlap).
Must not: use priority, ordering or a default row. A cell with no row or two rows is a refusal.
"""
from dataclasses import dataclass
from datetime import date

from app.domain.jurisdictions import ALL_JURISDICTIONS
from app.domain.refusals import RefusalCode as R
from app.domain.routing import LandClass, PersonalLaw

HSA_COMMENCEMENT = date(1956, 6, 17)
HSA_S6_S24_DATE = date(2005, 9, 9)
SEGMENT_DATES: frozenset[date] = frozenset({HSA_COMMENCEMENT, HSA_S6_S24_DATE})
_LOW, _MID, _HIGH = date(1900, 1, 1), date(1980, 1, 1), date(2100, 1, 1)
MODULE_KA_POST_2005 = "ka.hsa_intestate.post_2005"
_ALL_LAND = frozenset(lc for lc in LandClass if lc is not LandClass.UNKNOWN)
_ALL_LAW = frozenset(p for p in PersonalLaw if p is not PersonalLaw.UNKNOWN)
_NON_HINDU = _ALL_LAW - {PersonalLaw.HINDU}
_HINDU = frozenset({PersonalLaw.HINDU})
_AGRI = frozenset({LandClass.AGRICULTURAL})
_NON_AGRI = frozenset({LandClass.NON_AGRICULTURAL})
_AGRI_S4_2_STATES = ("Delhi", "Himachal Pradesh")


@dataclass(frozen=True)
class Row:
    """A table cell. outcome is a module id (str) or a RefusalCode."""

    state: str
    lands: frozenset[LandClass]
    laws: frozenset[PersonalLaw]
    start: date | None
    end: date | None
    outcome: str | R

    def matches(self, state: str, land: LandClass, law: PersonalLaw, on: date) -> bool:
        """True if this row covers the cell."""
        return (self.state == state and land in self.lands and law in self.laws
                and (self.start is None or on >= self.start) and (self.end is None or on < self.end))


def _rows_for(state: str) -> list[Row]:
    pre, mid, post = (None, HSA_COMMENCEMENT), (HSA_COMMENCEMENT, HSA_S6_S24_DATE), (HSA_S6_S24_DATE, None)
    if state == "Nagaland":
        return [Row(state, _ALL_LAND, _ALL_LAW, None, None, R.ART_371A_NAGALAND)]
    if state == "Mizoram":
        return [Row(state, _ALL_LAND, _ALL_LAW, None, None, R.ART_371G_MIZORAM)]
    if state == "Goa":
        return [Row(state, _ALL_LAND, _ALL_LAW, None, None, R.GOA_CIVIL_CODE_ROUTE)]
    nonhindu = R.KERALA_SHARIAT_UNVERIFIED if state == "Kerala" else R.PERSONAL_LAW_NOT_SUPPORTED
    rows = [Row(state, _ALL_LAND, _NON_HINDU, None, None, nonhindu)]
    if state == "Kerala":
        rows.append(Row(state, _ALL_LAND, _HINDU, None, None, R.KERALA_JHF_ABOLISHED))
    elif state == "Tamil Nadu":
        rows.append(Row(state, _ALL_LAND, _HINDU, None, None, R.TAMIL_NADU_S29A_UNVERIFIED))
    elif state == "Karnataka":
        rows += [Row(state, _ALL_LAND, _HINDU, *pre, R.PRE_HSA_EVENT),
                 Row(state, _ALL_LAND, _HINDU, *mid, R.KARNATAKA_S6A_UNVERIFIED),
                 Row(state, _ALL_LAND, _HINDU, *post, MODULE_KA_POST_2005)]
    elif state == "Uttar Pradesh":
        rows += [Row(state, _AGRI, _HINDU, None, None, R.UP_REVENUE_CODE_S108),
                 Row(state, _NON_AGRI, _HINDU, None, None, R.STATE_NOT_VERIFIED)]
    elif state in _AGRI_S4_2_STATES:
        rows += [Row(state, _AGRI, _HINDU, None, None, R.HSA_S4_2_UNSETTLED_BETWEEN_HIGH_COURTS),
                 Row(state, _NON_AGRI, _HINDU, None, None, R.STATE_NOT_VERIFIED)]
    elif state == "Maharashtra":
        rows += [Row(state, _ALL_LAND, _HINDU, None, HSA_S6_S24_DATE, R.MAHARASHTRA_1994_COMMENCEMENT_CONFLICT),
                 Row(state, _ALL_LAND, _HINDU, HSA_S6_S24_DATE, None, R.STATE_NOT_VERIFIED)]
    else:
        rows.append(Row(state, _ALL_LAND, _HINDU, None, None, R.STATE_NOT_VERIFIED))
    return rows


ROUTE_TABLE: tuple[Row, ...] = tuple(r for s in ALL_JURISDICTIONS for r in _rows_for(s))


def rows_matching(state: str, land: LandClass, law: PersonalLaw, on: date) -> tuple[Row, ...]:
    """Every row covering the cell; the router requires exactly one."""
    return tuple(r for r in ROUTE_TABLE if r.matches(state, land, law, on))


def partition_defects(table: tuple[Row, ...] = ROUTE_TABLE) -> list[str]:
    """Return every cell with zero or several rows. Empty means the table is a true partition."""
    defects: list[str] = []
    probes = sorted({_LOW, _MID, _HIGH} | SEGMENT_DATES)
    for state in ALL_JURISDICTIONS:
        for land in _ALL_LAND:
            for law in _ALL_LAW:
                for on in probes:
                    n = sum(1 for r in table if r.matches(state, land, law, on))
                    if n != 1:
                        defects.append(f"{state}/{land}/{law}/{on}: {n} rows")
    return defects
