"""Revenue packets: MH e-Hakk varas file, KA Pauti Khate input file, PACS/bank checklist, village batch cover.
Heirs appear by NAME and RELATION only. There is no share field anywhere (extra=forbid + fraction scan)."""
from __future__ import annotations

from datetime import date
from typing import Optional

import hashlib

from reportlab.lib.units import mm as mm_
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .pdfkit import (CASE_ID, HEX64, NO_GUARANTEE, P, Spacer, build_pdf, canonical_sha256, qr_payload,
                     reject_fractions, sig_lines, table)

KA_FOOTER = "Input for VAO inquiry, not verified by Hissa"
BASE_FOOTER = [NO_GUARANTEE, "Prepared by Hissa from owner/heir-supplied information. Not legal advice."]


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def _no_fractions(self):
        def walk(v):
            if isinstance(v, str):
                reject_fractions(v)
            elif isinstance(v, BaseModel):
                for x in v.__dict__.values():
                    walk(x)
            elif isinstance(v, (list, tuple)):
                for x in v:
                    walk(x)
        for v in self.__dict__.values():
            walk(v)
        return self


class Heir(_M):
    name: str
    relation: str  # to the deceased, e.g. "son", "widow"
    statement_recorded_on: Optional[date] = None


class Deceased(_M):
    name: str
    date_of_death: date
    village: str
    taluka: str
    district: str
    death_certificate_ref: Optional[str] = None


class Doc(_M):
    title: str
    sha256: str

    @field_validator("sha256")
    @classmethod
    def _h(cls, v):
        if not HEX64.match(v):
            raise ValueError("sha256 must be 64 lowercase hex chars")
        return v


class SamePerson(_M):
    name_a: str
    name_b: str
    doc_a: str  # document where name_a appears
    doc_b: str


class MHPacketInput(_M):
    case_id: str
    parcel_id: str  # gat/survey no.
    deceased: Deceased
    heirs: list[Heir] = Field(min_length=1)
    documents: list[Doc] = Field(default_factory=list)
    same_person: list[SamePerson] = Field(default_factory=list)

    @field_validator("case_id")
    @classmethod
    def _c(cls, v):
        if not CASE_ID.match(v):
            raise ValueError("bad case_id")
        return v


class TreeNode(_M):
    id: str
    name: str
    relation: str
    parent_id: Optional[str] = None
    alive: bool = True


class Affidavit(_M):
    title: str
    deponent: str
    sworn_on: Optional[date] = None


class DeathCert(_M):
    name: str
    date_of_death: date
    cert_ref: str


class KAPacketInput(_M):
    case_id: str
    parcel_id: str  # survey no.
    village: str
    taluka: str
    district: str
    deceased_name: str
    date_of_death: Optional[date] = None
    tree: list[TreeNode] = Field(min_length=1)
    affidavits: list[Affidavit] = Field(default_factory=list)
    death_certificates: list[DeathCert] = Field(default_factory=list)

    @field_validator("case_id")
    @classmethod
    def _c(cls, v):
        if not CASE_ID.match(v):
            raise ValueError("bad case_id")
        return v


class BatchItem(_M):
    case_id: str
    packet_sha256: str
    parcel_id: str


class BatchInput(_M):
    state: str
    village: str
    taluka: str
    district: str
    camp_date: date
    items: list[BatchItem] = Field(min_length=1)


class Packet(BaseModel):
    pdf: bytes
    manifest: dict


PACS_ITEMS = [
    ("PACS NOC (no-dues / no-objection) from the society", "Society secretary"),
    ("Nominee / share transfer to the new holder", "Society secretary + new holder"),
    ("OTS or waiver-correction signatures (where a loan is under OTS/waiver)", "All heirs + society"),
    ("New holder's Farmer ID (number only; never Aadhaar or OTP)", "New holder"),
]


def _pacs(story: list, signers: list[tuple[str, str]], heading: str = "h2") -> None:
    """Checklist once (Item | Who signs | Signature | Date), then one signature row per signer."""
    story += [P("PACS / bank checklist", heading),
              table([["Item", "Who signs", "Signature", "Date"]] + [[a, b, "", ""] for a, b in PACS_ITEMS],
                    [75 * mm_, 40 * mm_, 35 * mm_, 15 * mm_]),
              Spacer(1, 6), P("Signatures", "h2"),
              table([["Name", "Role", "Signature", "Date"]] + [[n, r, "", ""] for n, r in signers] +
                    [["Society secretary", "PACS", "", ""]], [55 * mm_, 40 * mm_, 55 * mm_, 15 * mm_])]


def _finish(kind: str, state: str, inp: _M, story, footer, extra: dict) -> Packet:
    sha = canonical_sha256({"kind": kind, "input": inp.model_dump(mode="json")})
    cid = inp.case_id
    pdf = build_pdf(story, title=f"Hissa {kind} {cid}", case_id=cid, sha=sha, footer=footer)
    man = {"packet_type": kind, "state": state, "case_id": cid, "content_sha256": sha,
           "pdf_sha256": hashlib.sha256(pdf).hexdigest(), "qr_payload": qr_payload(cid, sha),
           "disclaimer": NO_GUARANTEE, **extra}
    return Packet(pdf=pdf, manifest=man)


def build_mh_packet(inp: MHPacketInput) -> Packet:
    d = inp.deceased
    st: list = [P("e-Hakk varas (heirship) mutation file — Maharashtra", "h1"),
                P("वारस नोंद / Varas file", "h2"),
                table([["Case", inp.case_id], ["Gat / survey no.", inp.parcel_id],
                       ["Village / taluka / district", f"{d.village} / {d.taluka} / {d.district}"],
                       ["Packet contents", "Heir list, deceased details, document checklist, affidavit draft, "
                        "declaration, PACS/bank checklist"]], [50 * mm_, 115 * mm_], header=False),
                P(NO_GUARANTEE, "h2"),
                P("Deceased", "h2"),
                table([["Name", d.name], ["Date of death", d.date_of_death.isoformat()],
                       ["Death certificate ref", d.death_certificate_ref or "to be attached"]],
                      [50 * mm_, 115 * mm_], header=False),
                P("Heir list (names and relations only)", "h2"),
                table([["No.", "Name", "Relation to deceased"]] +
                      [[str(i), h.name, h.relation] for i, h in enumerate(inp.heirs, 1)],
                      [15 * mm_, 85 * mm_, 65 * mm_]),
                P("Document checklist", "h2"),
                table([["Document", "SHA-256"]] + [[x.title, x.sha256] for x in inp.documents]
                      if inp.documents else [["Document", "SHA-256"], ["(none attached yet)", ""]],
                      [55 * mm_, 110 * mm_], mono_cols=(1,))]
    st += [P("Affidavit draft — one and the same person", "h2")]
    if inp.same_person:
        for sp in inp.same_person:
            st.append(P(f"I solemnly affirm that {sp.name_a} (as written in {sp.doc_a}) and "
                        f"{sp.name_b} (as written in {sp.doc_b}) are one and the same person. "
                        "Draft for the deponent to review, sign and swear before a notary/competent authority."))
    else:
        st.append(P("No name variations reported. Delete this section if not needed."))
    st += [sig_lines(["Deponent signature", "Notary / authority"]),
           P("Declaration", "h2"),
           P("We declare that the statement of each heir listed above was recorded separately, "
             "and that each heir was informed of the nature of this application.")]
    st.append(table([["Heir", "Statement recorded on"]] +
                    [[h.name, h.statement_recorded_on.isoformat() if h.statement_recorded_on else "pending"]
                     for h in inp.heirs], [100 * mm_, 65 * mm_]))
    st.append(sig_lines(["Applicant signature", "Date"]))
    _pacs(st, [(h.name, h.relation) for h in inp.heirs])
    return _finish("mh_varas", "MH", inp, st, BASE_FOOTER,
                   {"sections": ["cover", "heirs", "deceased", "documents", "same_person_affidavit",
                                 "declaration", "pacs_checklist"],
                    "documents": [{"title": x.title, "sha256": x.sha256} for x in inp.documents]})


def _is_deceased(n: TreeNode) -> bool:
    return n.relation.strip().lower() == "deceased"


def _tree_rows(nodes: list[TreeNode]) -> list[list[str]]:
    nodes = [n for n in nodes if not _is_deceased(n)]  # the deceased is a header line, never a row
    kids: dict[Optional[str], list[TreeNode]] = {}
    ids = {n.id for n in nodes}
    for n in nodes:
        kids.setdefault(n.parent_id if n.parent_id in ids else None, []).append(n)
    rows: list[list[str]] = []

    def walk(pid, depth, seen):
        for n in kids.get(pid, []):
            if n.id in seen:
                continue
            rows.append([("— " * depth) + n.name, n.relation, "alive" if n.alive else "deceased"])
            walk(n.id, depth + 1, seen | {n.id})
    walk(None, 0, frozenset())
    return rows


def _dod(inp: KAPacketInput):
    if inp.date_of_death:
        return inp.date_of_death.isoformat()
    for c in inp.death_certificates:
        if c.name == inp.deceased_name:
            return c.date_of_death.isoformat()
    return None


def build_ka_packet(inp: KAPacketInput) -> Packet:
    st: list = [P("Pauti Khate input file — Karnataka", "h1"), P("ಪೌತಿ ಖಾತೆ / Pauti Khate", "h2"),
                table([["Case", inp.case_id], ["Survey no.", inp.parcel_id],
                       ["Deceased", inp.deceased_name + (f" (died {_dod(inp)})" if _dod(inp) else "")],
                       ["Village / taluka / district", f"{inp.village} / {inp.taluka} / {inp.district}"]],
                      [50 * mm_, 115 * mm_], header=False),
                P(NO_GUARANTEE, "h2"), P(KA_FOOTER, "p"),
                P("Family tree (names and relations only)", "h2"),
                table([["Name", "Relation to deceased", "Status"]] + _tree_rows(inp.tree),
                      [80 * mm_, 55 * mm_, 30 * mm_]),
                P("Affidavits", "h2"),
                table([["Title", "Deponent", "Sworn on"]] +
                      [[a.title, a.deponent, a.sworn_on.isoformat() if a.sworn_on else "pending"]
                       for a in inp.affidavits] or [["Title", "Deponent", "Sworn on"], ["(none yet)", "", ""]],
                      [75 * mm_, 55 * mm_, 35 * mm_]),
                P("Death certificates", "h2"),
                table([["Name", "Date of death", "Certificate ref"]] +
                      [[c.name, c.date_of_death.isoformat(), c.cert_ref] for c in inp.death_certificates]
                      or [["Name", "Date of death", "Certificate ref"], ["(none yet)", "", ""]],
                      [75 * mm_, 40 * mm_, 50 * mm_])]
    _pacs(st, [(n.name, n.relation) for n in inp.tree if not _is_deceased(n) and n.alive])
    return _finish("ka_pauti_khate", "KA", inp, st, [KA_FOOTER] + BASE_FOOTER,
                   {"sections": ["cover", "family_tree", "affidavits", "death_certificates", "pacs_checklist"],
                    "counts": {"affidavits": len(inp.affidavits), "death_certificates": len(inp.death_certificates)}})


def build_pacs_checklist(case_id: str, state: str) -> Packet:
    """Stand-alone PACS/bank checklist page."""
    class _I(_M):
        case_id: str
        state: str
    inp = _I(case_id=case_id, state=state)
    st: list = [P(f"Case {case_id} — {state}")]
    _pacs(st, [], "h1")
    return _finish("pacs_checklist", state, inp, st, BASE_FOOTER, {"sections": ["pacs_checklist"]})


def build_batch_cover(inp: BatchInput) -> Packet:
    sha = canonical_sha256({"kind": "batch_cover", "input": inp.model_dump(mode="json")})
    cid = f"BATCH-{sha[:8]}"
    st = [P("Camp-day handover — per-village batch cover sheet", "h1"),
          table([["State", inp.state], ["Village / taluka / district", f"{inp.village} / {inp.taluka} / {inp.district}"],
                 ["Camp date", inp.camp_date.isoformat()], ["Packets", str(len(inp.items))]],
                [50 * mm_, 115 * mm_], header=False),
          P(NO_GUARANTEE, "h2"),
          table([["No.", "Case", "Parcel", "Packet SHA-256"]] +
                [[str(i), x.case_id, x.parcel_id, x.packet_sha256] for i, x in enumerate(inp.items, 1)],
                [10 * mm_, 28 * mm_, 22 * mm_, 120 * mm_], mono_cols=(3,)),
          P("Handover", "h2"), sig_lines(["Handed over by (Hissa)", "Received by (office)"])]
    pdf = build_pdf(st, title=f"Hissa batch {cid}", case_id=cid, sha=sha, footer=BASE_FOOTER)
    man = {"packet_type": "batch_cover", "state": inp.state, "case_id": cid, "content_sha256": sha,
           "pdf_sha256": hashlib.sha256(pdf).hexdigest(), "qr_payload": qr_payload(cid, sha),
           "disclaimer": NO_GUARANTEE, "case_ids": [x.case_id for x in inp.items]}
    return Packet(pdf=pdf, manifest=man)
