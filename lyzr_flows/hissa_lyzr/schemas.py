"""Typed JSON outputs of the Lyzr agents. Agent output is validated here; invalid output is rejected."""
from datetime import datetime
from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class _S(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Channel(str, Enum):
    SMS = "sms"
    WHATSAPP = "whatsapp"
    IVR_CALL = "ivr_call"
    SAKHI = "sakhi"
    IN_PERSON = "in_person"


class FactMember(_S):
    id: str
    name: str
    relation: str
    gender: Literal["M", "F"]
    alive: Optional[bool] = None
    migrated: Optional[bool] = None
    residence: Optional[str] = None


class IntakeFacts(_S):
    deceased_name: Optional[str] = None
    deceased_gender: Optional[Literal["M", "F"]] = None
    death_date: Optional[str] = None  # ISO date as stated; null if not stated
    members: list[FactMember] = Field(default_factory=list)
    land_notes: list[str] = Field(default_factory=list)
    language: Literal["en", "mr", "kn"] = "en"


class Notice(_S):
    heir_id: str
    language: Literal["mr", "kn"]
    text: str = Field(min_length=1, max_length=600)

    @field_validator("text")
    @classmethod
    def no_shares(cls, v: str) -> str:
        low = v.lower()
        if "%" in v or "share" in low or "हिस्सा" in v or "वाटा" in v or "ಪಾಲು" in v:
            raise ValueError("notice must not state shares")
        return v


class NudgeProposal(_S):
    heir_id: str
    when: datetime
    channel: Channel


class ReachOutput(_S):
    notices: list[Notice] = Field(default_factory=list)
    next_step: Literal["send_notices", "nudge", "escalate_dlsa", "await_heirs", "prepare_packet"]
    nudges: list[NudgeProposal] = Field(default_factory=list)


class PlanAction(_S):
    action: Literal["request_document", "contact_heir", "send_to_dlsa", "prepare_packet", "wait", "operator_review"]
    reason: str
    stall_code: Optional[str] = None


class PlannerOutput(_S):
    case_id: str
    actions: list[PlanAction]
