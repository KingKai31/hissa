"""Intake record + family declaration -> hissa_rules FamilyCase, or typed issues. Never guesses."""
from datetime import date
from enum import Enum
from typing import Optional

from hissa_rules.models import Deceased, FamilyCase, Flags, Gender, Person
from pydantic import BaseModel, ConfigDict

from .models import DECEASED_ID, CaseInput, Member
from .names import match

M, F = Gender.M, Gender.F
CHILD = {"son": M, "daughter": F, "grandson": M, "granddaughter": F}
SIBLING = {"brother": M, "sister": F}
PARENT = {"father": M, "mother": F}
KNOWN = {*CHILD, *SIBLING, *PARENT, "spouse"}
DUP_SCORE = 0.85


class IssueCode(str, Enum):
    UNKNOWN_RELATION = "UNKNOWN_RELATION"
    DUPLICATE_ID = "DUPLICATE_ID"
    DANGLING_REF = "DANGLING_REF"
    GENDER_RELATION_MISMATCH = "GENDER_RELATION_MISMATCH"
    MISSING_PARENT_REF = "MISSING_PARENT_REF"
    MULTIPLE_PARENTS = "MULTIPLE_PARENTS"
    SAME_GENDER_SPOUSE = "SAME_GENDER_SPOUSE"
    MISSING_SPOUSE = "MISSING_SPOUSE"
    MISSING_CHILDREN = "MISSING_CHILDREN"
    DUPLICATE_PERSON = "DUPLICATE_PERSON"
    CYCLE = "CYCLE"
    IMPOSSIBLE_DATE = "IMPOSSIBLE_DATE"
    INVALID_GRAPH = "INVALID_GRAPH"


class Issue(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: IssueCode
    message: str
    ids: list[str] = []


class GraphResult(BaseModel):
    model_config = ConfigDict(extra="forbid", arbitrary_types_allowed=True)
    case: Optional[FamilyCase] = None  # None whenever any issue exists
    issues: list[Issue] = []

    @property
    def ok(self) -> bool:
        return self.case is not None


def _parent_of(m: Member) -> str:
    return m.parent or DECEASED_ID


def build_graph(ci: CaseInput, as_of: Optional[date] = None) -> GraphResult:
    as_of = as_of or date.today()
    fam, rec, dec = ci.family, ci.record, ci.family.deceased
    issues: list[Issue] = []

    def add(code, msg, *ids):
        issues.append(Issue(code=code, message=msg, ids=list(ids)))

    # ids
    by_id: dict[str, Member] = {}
    for m in fam.members:
        if m.id == DECEASED_ID or m.id in by_id:
            add(IssueCode.DUPLICATE_ID, f"id '{m.id}' used more than once (or reserved)", m.id)
        by_id.setdefault(m.id, m)
    known_ids = {*by_id, DECEASED_ID}

    # relations, genders, references
    fathers = [m for m in fam.members if m.relation == "father"]
    mothers = [m for m in fam.members if m.relation == "mother"]
    if len(fathers) > 1 or len(mothers) > 1:
        add(IssueCode.MULTIPLE_PARENTS, "more than one father or mother declared", *[m.id for m in fathers + mothers])
    for m in fam.members:
        if m.relation not in KNOWN:
            add(IssueCode.UNKNOWN_RELATION, f"{m.id}: relation '{m.relation}' is not supported", m.id)
            continue
        want = {**CHILD, **SIBLING, **PARENT}.get(m.relation)
        if want is not None and m.gender != want:
            add(IssueCode.GENDER_RELATION_MISMATCH, f"{m.id}: '{m.relation}' but gender {m.gender.value}", m.id)
        if m.relation == "spouse":
            ref = m.spouse_of or DECEASED_ID
            if ref not in known_ids or ref == m.id:
                add(IssueCode.DANGLING_REF, f"{m.id}: spouse_of '{ref}' not declared", m.id)
            else:
                other = dec.gender if ref == DECEASED_ID else by_id[ref].gender
                if other == m.gender:
                    add(IssueCode.SAME_GENDER_SPOUSE, f"{m.id}: spouse of same-gender person {ref}", m.id, ref)
        elif m.relation in CHILD:
            if m.relation in ("grandson", "granddaughter") and (m.parent in (None, DECEASED_ID)):
                add(IssueCode.MISSING_PARENT_REF, f"{m.id}: '{m.relation}' needs the declared parent id", m.id)
            elif _parent_of(m) not in known_ids or _parent_of(m) == m.id:
                add(IssueCode.DANGLING_REF, f"{m.id}: parent '{m.parent}' not declared", m.id)
        elif m.relation in SIBLING and not (fathers or mothers):
            add(IssueCode.MISSING_PARENT_REF, f"{m.id}: sibling declared but no father/mother declared to link to", m.id)

    # cycles over declared parent pointers
    for m in fam.members:
        seen, cur = {m.id}, m
        while cur.relation in CHILD and _parent_of(cur) in by_id:
            cur = by_id[_parent_of(cur)]
            if cur.id in seen:
                add(IssueCode.CYCLE, f"parent chain loops back to {cur.id}", m.id, cur.id)
                break
            seen.add(cur.id)

    # dates
    if dec.death_date > as_of:
        add(IssueCode.IMPOSSIBLE_DATE, "owner's death date is in the future", DECEASED_ID)
    if dec.birth_year and dec.birth_year > dec.death_date.year:
        add(IssueCode.IMPOSSIBLE_DATE, "owner born after death", DECEASED_ID)
    for m in fam.members:
        if m.alive and m.death_date:
            add(IssueCode.IMPOSSIBLE_DATE, f"{m.id}: alive but has a death date", m.id)
        if not m.alive and not m.death_date:
            add(IssueCode.IMPOSSIBLE_DATE, f"{m.id}: dead but no death date", m.id)
        if m.death_date and m.death_date > as_of:
            add(IssueCode.IMPOSSIBLE_DATE, f"{m.id}: death date in the future", m.id)
        if m.is_minor and not m.alive:
            add(IssueCode.IMPOSSIBLE_DATE, f"{m.id}: minor but dead", m.id)
        if m.birth_year and m.death_date and m.birth_year > m.death_date.year:
            add(IssueCode.IMPOSSIBLE_DATE, f"{m.id}: death before birth", m.id)
        if m.relation in CHILD and m.birth_year and _parent_of(m) in known_ids and _parent_of(m) != m.id:
            p = dec if _parent_of(m) == DECEASED_ID else by_id[_parent_of(m)]
            pb = p.birth_year
            if pb and m.birth_year < pb + 12:
                add(IssueCode.IMPOSSIBLE_DATE, f"{m.id}: born less than 12 years after parent", m.id, _parent_of(m))
            pd = p.death_date
            if pd and m.birth_year > pd.year + 1 and p.gender == M:
                add(IssueCode.IMPOSSIBLE_DATE, f"{m.id}: born over a year after father's death", m.id, _parent_of(m))
            if pd and m.birth_year > pd.year and p.gender == F:
                add(IssueCode.IMPOSSIBLE_DATE, f"{m.id}: born after mother's death", m.id, _parent_of(m))

    # missing spouse / children (only against what the family itself declared)
    spouses = [m for m in fam.members if m.relation == "spouse" and (m.spouse_of or DECEASED_ID) == DECEASED_ID]
    kids = [m for m in fam.members if m.relation in ("son", "daughter") and _parent_of(m) == DECEASED_ID]
    if dec.married and not spouses:
        add(IssueCode.MISSING_SPOUSE, "owner declared married but no spouse listed", DECEASED_ID)
    if dec.declared_children is not None and dec.declared_children != len(kids):
        add(IssueCode.MISSING_CHILDREN,
            f"owner declared {dec.declared_children} children but {len(kids)} listed", *[k.id for k in kids])

    # duplicates: same relation + same parent/spouse anchor + same gender, fuzzy-equal names
    ms = fam.members
    for i, a in enumerate(ms):
        for b in ms[i + 1:]:
            anchor = lambda x: x.parent if x.relation in CHILD else x.spouse_of  # noqa: E731
            if (a.relation, a.gender, anchor(a) or DECEASED_ID) != (b.relation, b.gender, anchor(b) or DECEASED_ID):
                continue
            nm = match(a.name, b.name)
            if nm.same or nm.score >= DUP_SCORE:
                add(IssueCode.DUPLICATE_PERSON, f"'{a.name}' and '{b.name}' look like the same person", a.id, b.id)

    if issues:
        return GraphResult(issues=issues)

    # assemble hissa_rules objects
    persons: dict[str, Person] = {
        m.id: Person(id=m.id, gender=m.gender, alive=m.alive, death_date=m.death_date, is_minor=m.is_minor)
        for m in fam.members
    }
    owner = Deceased(id=DECEASED_ID, gender=dec.gender, death_date=dec.death_date,
                     personal_law=dec.personal_law, religion=dec.religion)

    def node(i):
        return owner if i == DECEASED_ID else persons[i]

    for m in fam.members:
        if m.relation == "spouse":
            ref = m.spouse_of or DECEASED_ID
            node(m.id).spouse_ids.append(ref)
            node(ref).spouse_ids.append(m.id)
        elif m.relation in CHILD:
            node(m.id).parent_ids.append(_parent_of(m))
            node(_parent_of(m)).child_ids.append(m.id)
        elif m.relation in PARENT:
            owner.parent_ids.append(m.id)
            persons[m.id].child_ids.append(DECEASED_ID)
        else:  # sibling: child of each declared parent
            for p in fathers + mothers:
                persons[m.id].parent_ids.append(p.id)
                persons[p.id].child_ids.append(m.id)
    fl = Flags(will_exists=rec.will_exists, prior_release=rec.prior_release, prior_partition=rec.prior_partition,
               dispute=rec.dispute, tenure_restricted=rec.tenure_restricted)
    try:
        case = FamilyCase(state=rec.state, deceased=owner, property_type=rec.property_type,
                          property_source=rec.property_source, persons=list(persons.values()), flags=fl)
    except ValueError as e:  # backstop: engine-level graph validation
        code = IssueCode.CYCLE if "cycle" in str(e) else IssueCode.INVALID_GRAPH
        return GraphResult(issues=[Issue(code=code, message=str(e).splitlines()[-1] if str(e) else "invalid")])
    return GraphResult(case=case)
