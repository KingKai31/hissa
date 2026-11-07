from datetime import date
from enum import Enum
from fractions import Fraction
from typing import Annotated, Any, Optional

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, PlainSerializer, model_validator


class State(str, Enum):
    MH = "MH"
    KA = "KA"


class Gender(str, Enum):
    M = "M"
    F = "F"


class PersonalLaw(str, Enum):
    HINDU = "HINDU"  # includes Buddhist, Jain, Sikh (HSA s.2)
    MUSLIM = "MUSLIM"
    CHRISTIAN = "CHRISTIAN"
    PARSI = "PARSI"
    OTHER = "OTHER"


class PropertyType(str, Enum):
    SEPARATE = "separate"
    COPARCENARY = "coparcenary"
    UNKNOWN = "unknown"


class PropertySource(str, Enum):
    """How a FEMALE owner acquired the property (HSA s.15(2))."""
    FATHER = "father"
    MOTHER = "mother"
    HUSBAND = "husband"
    FATHER_IN_LAW = "father_in_law"
    OTHER = "other"  # own acquisition / any other source
    UNKNOWN = "unknown"


class Status(str, Enum):
    COMPUTED = "COMPUTED"
    COMPUTED_WITH_ASSUMPTIONS = "COMPUTED_WITH_ASSUMPTIONS"
    UNDETERMINED = "UNDETERMINED"


def _to_fraction(v: Any) -> Fraction:
    if isinstance(v, Fraction):
        return v
    if isinstance(v, (int, str)):
        return Fraction(v)
    raise ValueError("not a fraction")


Frac = Annotated[Fraction, BeforeValidator(_to_fraction), PlainSerializer(str, return_type=str)]


class Person(BaseModel):
    """A relative. Edges may be given from either side (parent_ids / child_ids); spouse edges are symmetric."""
    model_config = ConfigDict(extra="forbid")
    id: str
    gender: Gender
    alive: bool
    death_date: Optional[date] = None
    is_minor: bool = False
    parent_ids: list[str] = Field(default_factory=list)
    child_ids: list[str] = Field(default_factory=list)
    spouse_ids: list[str] = Field(default_factory=list)
    personal_law: PersonalLaw = PersonalLaw.HINDU
    remarried: bool = False  # only matters for deaths before 9-9-2005 (HSA s.24)

    @model_validator(mode="after")
    def _life(self):
        if self.alive and self.death_date is not None:
            raise ValueError(f"{self.id}: alive person cannot have death_date")
        if not self.alive and self.death_date is None:
            raise ValueError(f"{self.id}: dead person needs death_date")
        if self.is_minor and not self.alive:
            raise ValueError(f"{self.id}: is_minor only for living persons")
        return self


class Deceased(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    gender: Gender
    death_date: date
    personal_law: PersonalLaw
    religion: Optional[str] = None
    parent_ids: list[str] = Field(default_factory=list)
    child_ids: list[str] = Field(default_factory=list)
    spouse_ids: list[str] = Field(default_factory=list)


class PriorPartition(BaseModel):
    model_config = ConfigDict(extra="forbid")
    date: date
    registered_deed_or_decree: bool


class Flags(BaseModel):
    model_config = ConfigDict(extra="forbid")
    will_exists: bool = False
    prior_release: bool = False
    prior_partition: Optional[PriorPartition] = None
    dispute: bool = False
    tenure_restricted: bool = False


class FamilyCase(BaseModel):
    model_config = ConfigDict(extra="forbid")
    state: State
    deceased: Deceased
    property_type: PropertyType
    property_source: PropertySource = PropertySource.UNKNOWN
    persons: list[Person] = Field(default_factory=list)
    flags: Flags = Field(default_factory=Flags)

    @model_validator(mode="after")
    def _graph_ok(self):
        from .graph import build_graph
        build_graph(self)  # raises ValueError on bad edges / cycles / duplicate ids
        return self


class HeirShare(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    person_id: str
    share: Frac
    is_minor: bool
    rule_ids: list[str]
    explanation: str


class TrailHeir(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    person_id: str
    fraction: Frac  # of the decedent's estate
    kind: str  # "inherited" | "partition"
    rule_ids: list[str]


class TrailStep(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    decedent_id: str
    death_date: date
    estate_fraction: Frac  # of the whole property held by this decedent's estate
    heirs: list[TrailHeir]


class Assumption(BaseModel):
    code: str
    text: str


class SuccessionResult(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    status: Status
    shares: list[HeirShare] = Field(default_factory=list)
    rule_ids: list[str] = Field(default_factory=list)
    citations: dict[str, str] = Field(default_factory=dict)
    inputs_used: dict[str, Any] = Field(default_factory=dict)
    assumptions: list[Assumption] = Field(default_factory=list)
    trail: list[TrailStep] = Field(default_factory=list)
    reason_codes: list[str] = Field(default_factory=list)
    route: Optional[str] = None
    explanation: str

    @model_validator(mode="after")
    def _shape(self):
        if self.status == Status.UNDETERMINED:
            if self.shares or self.trail or self.assumptions or not self.reason_codes or self.route != "DLSA/advocate":
                raise ValueError("UNDETERMINED: reasons + route only, no numbers")
        else:
            if not self.shares or self.reason_codes or self.route:
                raise ValueError("COMPUTED*: shares required, no reasons/route")
            if (self.status == Status.COMPUTED_WITH_ASSUMPTIONS) != bool(self.assumptions):
                raise ValueError("assumptions must match status")
        return self
