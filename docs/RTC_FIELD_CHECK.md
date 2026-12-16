# RTC field check (Karnataka)

Findings only; nothing implemented. The RTC facts are from the owner's inspection of a real RTC and were not re-verified.

Source: a real signed Karnataka RTC for Survey 45, Doddaballapura taluk, Doddabelavangala hobli, Appakarenahalli village. The meaning of extent segments 3 and 4 is unconfirmed.

## Schema checked
`backend/app` has no typed extraction schema: `DocumentIn.meta` is a free dict (`main.py`), and `assemble.land_record` validates `meta["record"]` as `casework` `LandRecord` (`extra="forbid"`; owners, mutations, flags; no khata or extent). The extraction model is `intake/src/hissa_intake/models.py` `LandRecord`, filled by `parse_ka.py`. All items are judged against both.

`parse_ka` reads only `Label: value` lines. A tabular RTC layout is unlikely to yield rows, whatever the model holds (untested on a real file).

| # | Item | Verdict |
|---|---|---|
| 1 | Many possessors, each with khata and extent | Not representable |
| 2 | bin / kom / late in the name | Partial (raw string only) |
| 3 | pauti / manjuru | Partial |
| 4 | Mutation numbers | Partial (parser corrupts) |
| 5 | melina janti | Not representable |
| 6 | Four-segment extent | Partial |
| 7 | Transfer restrictions, loan charges | Partial (raw text only) |
| 8 | Government land as possessor | Not representable |
| 9 | Signature metadata | Partial |

## 1. Possessor rows
One `khata_no`, one `area`, flat `owners: list[str]`. A two-khata input kept only the first khata and extent and both names, unlinked.
Change: `holdings: list[Holding]` with `row_no, page, khata_no, extent, name_raw, mutation_refs`. The survey-level total extent stays separate. `casework.LandRecord` needs the same list, or a defined projection to `owners`. `backend` `Interest` deliberately carries no quantity, so recorded extent stays on the document record.

## 2. Name-encoded relation and death
The string survives in `owners`; nothing parses it. `intake/names.py` drops Latin "late" as an honorific, so matching discards the death evidence; Kannada forms are not in the list.
Change: on `Holding`, `relation_kind (child_of | spouse_of)`, `relative_name`, `recorded_deceased: bool`, keeping `name_raw`. Parse the Kannada tokens before honorific stripping. `recorded_deceased=False` must mean "not recorded", not "alive", and a recorded death carries no date.

## 3. pauti / manjuru
`intake` keeps only `mutation_numbers: list[str]`. `casework.MutationEntry.kind` is a free string that could hold "inheritance", but nothing maps the Kannada terms and there is no sanction status.
Change: `MutationRef {number_raw, kind_raw, kind, sanctioned: bool | None}`. Whether manjuru is a status or a kind of its own needs confirming.

## 4. Mutation number formats
`list[str]` can hold all 8, but `parse_ka` splits on whitespace: `MR 1/97-98` becomes `["MR", "1/97-98"]`, `MR NO 3/98-99` becomes `["MR", "NO", "3/98-99"]`, and `MR8/88-89` survives. A bare `MR H2/2019-2020` line with no colon yields nothing.
Change: regex for `MR\s*(NO\s*)?[HT]?\s*\d+/\d{2,4}-\d{2,4}` over the mutation cell; store the raw string. No model change beyond item 3.

## 5. melina janti
`Area` can be `raw="melina janti", value=None`, but there is no row to hold it and no link to the row above.
Change: `Holding.extent: Area | None` and `joint_with_row: int | None`. Never split or copy the parent extent. Resolve chains and page breaks to the first numbered row.

## 6. Four-segment extent
`parse_extent` reads three segments as acre.gunta.ana and silently ignores the fourth. All four examples give the right acre.gunta value (e.g. 38.17.00.00 = 38.425 acres) only because segments 3 and 4 are zero.
Change: keep all four on `Area` (`acres, guntas, seg3, seg4`). The meaning of segments 3 and 4 is unconfirmed; until it is known, a non-zero value should give `value=None` plus an issue.

## 7. Other rights
`other_rights: list[str]` holds the text only if labelled. `casework` has `tenure_restricted`, `tenure_note`, `pacs_dues`, `pacs_nominee`, but nothing derives them from the text.
Change: `Encumbrance {raw, type (transfer_restriction | loan_charge | other), years, lender_name, lender_kind (bank | pacs), amount: Decimal, khata_no | None}`. Restriction start date is needed to tell whether 25 or 15 years has run; `None` if not printed.

## 8. Government land row
An owner string is indistinguishable from a person, so it could be treated as an owner or heir candidate.
Change: `Holding.holder_type (person | government | institution | unknown)`; exclude non-persons from name matching and heir logic.

## 9. Signature, identifiers
`SignatureInfo.signer` is the certificate subject (may differ from the printed officer name). Missing: signing date, RTC UniqueNumber, Bhoomi land code. `verification_no` is documented as MH 16-digit and `parse_ka` never sets it.
Change: `SignatureInfo.signed_at`; `LandRecord.officer_name, rtc_unique_no, unique_no_masked: bool, bhoomi_land_code`. A masked number stays `None` with the flag set, never a partial value.
