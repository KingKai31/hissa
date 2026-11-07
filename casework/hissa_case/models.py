from datetime import date
from datetime import date as Date
from typing import Optional

from hissa_rules.models import Gender, PersonalLaw, PriorPartition, PropertySource, PropertyType, State
from pydantic import BaseModel, ConfigDict, Field

DECEASED_ID = "D"


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MutationEntry(_M):
    date: Optional[Date] = None
    kind: str  # inheritance | sale | gift | partition | objection | caveat | litigation | pacs_charge ...
    from_name: Optional[str] = None
    to_name: Optional[str] = None
    note: Optional[str] = None


class LandRecord(_M):
    state: State
    owners: list[str] = Field(default_factory=list)  # names as on the 7/12 or RoR
    mutations: list[MutationEntry] = Field(default_factory=list)
    listed_heirs: list[str] = Field(default_factory=list)  # heir names on the applicant's/record heir list
    property_type: PropertyType = PropertyType.UNKNOWN
    property_source: PropertySource = PropertySource.UNKNOWN
    tenure_restricted: bool = False
    tenure_note: Optional[str] = None
    pacs_dues: bool = False
    pacs_nominee: Optional[str] = None
    objection_filed: bool = False
    dispute: bool = False
    will_exists: bool = False
    prior_release: bool = False
    prior_partition: Optional[PriorPartition] = None


class Member(_M):
    """A family member as declared. `relation` is free text so unknown relations become typed issues, not crashes."""
    id: str
    name: str
    relation: str  # spouse | son | daughter | grandson | granddaughter | father | mother | brother | sister
    gender: Gender
    alive: bool = True
    death_date: Optional[date] = None
    is_minor: bool = False
    parent: Optional[str] = None  # children: declared parent (default = the deceased owner)
    spouse_of: Optional[str] = None  # spouses: whose spouse (default = the deceased owner)
    migrated: bool = False
    residence: Optional[str] = None
    birth_year: Optional[int] = None


class DeceasedDecl(_M):
    name: str
    gender: Gender
    death_date: date
    personal_law: PersonalLaw = PersonalLaw.HINDU
    religion: Optional[str] = None
    married: Optional[bool] = None  # family says the owner was married
    declared_children: Optional[int] = None  # family says the owner had this many children
    birth_year: Optional[int] = None


class FamilyDeclaration(_M):
    deceased: DeceasedDecl
    members: list[Member] = Field(default_factory=list)


class CaseInput(_M):
    id: str
    record: LandRecord
    family: FamilyDeclaration
