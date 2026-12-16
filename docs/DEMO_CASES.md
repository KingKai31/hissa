# Demo cases: verbatim outputs

Source of truth: `data/demo/cases_output.json`, produced by `scripts/demo_cases.py` (synthetic people, fixed dates,
no wall clock). Asserted by `backend/tests/test_demo_cases.py`. Every quoted string below is copied from that output.

## Case 1: resolves
Karnataka, Hindu, not a Scheduled Tribe, death on 2012-03-12 (on or after 2005-09-09).

- Route: `ka.hsa_intestate.post_2005`, rule selected on 2012-03-12, property character `UNDETERMINED`, 31 records cited.
- Parked as unverified: `Karnataka:HSA:6A (Karnataka amendment)`.
- Evidence card, three phrases:
  1. "A document exists"
  2. "An office recorded an entry"
  3. "The entry does not settle who holds the right"
- Mutation banner title: "About a mutation entry"
- Mutation banner body: "A mutation entry records that an office noted a change. It is kept for revenue purposes and does not decide who holds the right."
- Banner quotes:
  - *Bhimabai Mahadeo Kambekar*: "does not create or extinguish the title over such land"
  - *Karam Singh v. Amarjit Singh, 2025 INSC 1238*: "mutation entries do not confer title"
- Negative search: "searched Register of Mutations (synthetic) on 2025-12-01; no entry found"
- Record check name: "Post-mutation record check"
- Pack note: "This pack carries no figure for any person's portion of the land."
- Gated figure: `available: false`, 14 of 14 preconditions unmet.
- The pack JSON has no figure-like keys and no banned words.

## Case 2: refuses by name
Karnataka, Hindu on every document, Scheduled Tribe claimant, death on 2012-03-12.

- Code: `SCHEDULED_TRIBE_EXCLUDED`
- Reason: "Members of Scheduled Tribes are excluded from the Hindu Succession Act."
- Rests on: "Hindu Succession Act 1956 s.2(2)."
- Resolving document: "A Central Government notification directing that the Act applies."
- Case phase: `refused`; terminal reason `SCHEDULED_TRIBE_EXCLUDED`.
- Any later advance raises `CASE_TERMINAL`.

## Case 3: suspends and resumes
Karnataka, Hindu, not a Scheduled Tribe. Death date corrected across 2005-09-09 and back.

| Step | Governing rule | Open suspends | Can advance |
|---|---|---|---|
| death on 2012-03-12 | `ka.hsa_intestate.post_2005` | none | true |
| corrected to 2005-06-01 (before 2005-09-09) | none | `awaiting_route` | false |
| corrected back to 2012-03-12 | `ka.hsa_intestate.post_2005` | none | true |

- Previous rule at the correction: `ka.hsa_intestate.post_2005`.
- Advance while suspended: `CASE_SUSPENDED`, "blocked by: awaiting_route".
- Route refusal for the early date: `KARNATAKA_S6A_UNVERIFIED`
  - Reason: "For events before 2005-09-09 the Karnataka s.6A amendment may govern, and its commencement date is not established."
  - Rests on: "Hindu Succession Act 1956 s.6A (Karnataka amendment), Karnataka Act 23 of 1994."
  - Resolving document: "Karnataka Gazette notification commencing Karnataka Act 23 of 1994, s.2; the consolidation prints the text and citation but no commencement date."
- History:
  - death_date_corrected: deceased: None -> ka.hsa_intestate.post_2005
  - death_date_corrected: deceased: ka.hsa_intestate.post_2005 -> refused(KARNATAKA_S6A_UNVERIFIED)
  - suspend_opened: awaiting_route
  - death_date_corrected: deceased: None -> ka.hsa_intestate.post_2005
  - suspend_resumed: awaiting_route

Accepted behaviour: a pre-2005 Karnataka death is refused, not routed to an older rule, because no verified pre-2005
Karnataka module exists.

## Case 4: widow with minor children
Alienation intended, minor heirs present, no court permission on file, case in `heir_graph`.

- Open suspends: `alienation_court_permission` only.
- Permitted: advance true, build_pack true, submit true, complete true, alienate false.
- After court permission is on file: alienate true.

Accepted reading: `complete: true` means no open suspend blocks it; the case is not at a phase where it could finish.
