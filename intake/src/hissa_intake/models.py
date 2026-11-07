from __future__ import annotations

from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field


class Jurisdiction(StrEnum):
    MH = "MH"
    KA = "KA"


class DocType(StrEnum):
    SATBARA = "7/12"
    FORM_8A = "8A"
    FERFAR = "ferfar"
    RTC = "rtc"


class VerifyStatus(StrEnum):
    VERIFIED = "VERIFIED"
    UNVERIFIED = "UNVERIFIED"
    MISMATCH = "MISMATCH"


class SignatureInfo(BaseModel):
    present: bool = False
    intact: bool = False
    valid: bool = False
    trusted: bool = False
    signer: str | None = None
    error: str | None = None


class Area(BaseModel):
    raw: str
    value: Decimal | None = None
    unit: str | None = None
    hectares: Decimal | None = None


class LandRecord(BaseModel):
    jurisdiction: Jurisdiction
    doc_type: DocType
    district: str | None = None
    taluka: str | None = None
    hobli: str | None = None
    village: str | None = None
    survey_no: str | None = None
    hissa_no: str | None = None
    khata_no: str | None = None
    area: Area | None = None
    owners: list[str] = Field(default_factory=list)
    other_rights: list[str] = Field(default_factory=list)  # boja / charges / liabilities
    mutation_numbers: list[str] = Field(default_factory=list)
    verification_no: str | None = None  # 16 digits (MH)
    qr_payload: str | None = None
    signature: SignatureInfo = Field(default_factory=SignatureInfo)
    issues: list[str] = Field(default_factory=list)
