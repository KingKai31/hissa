# Hissa evaluation report

Generated 2026-11-20 17:02 UTC - commit `f4a34ad` - Python 3.11.9 - total run 827 s

> **Every number below is measured on SYNTHETIC data.** No real land record, family, sale deed or heir was used (`data/raw/` is empty by rule). Synthetic results show the system behaves as designed; they are not evidence of real-world accuracy. Each row carries its data label; rows would read `real` only if real files were present.

## Headline numbers

1. **The succession engine held every invariant (shares sum to 1, deterministic, order-independent, no numbers when UNDETERMINED) on 3000/3000 random family trees.** 100.0% [99.9%, 100.0%] 95% CI (n=3000, SYNTHETIC).
2. **The rules engine rejected 1416/1416 wrong share proposals an LLM might make (and accepted every correct one).** 100.0% [99.7%, 100.0%] 95% CI (n=1416, SYNTHETIC).
3. **The stall-code classifier got the exact code set right on 599/600 generated cases.** 99.8% [99.1%, 100.0%] 95% CI (n=600, SYNTHETIC).
4. **The lender-facing P10 land value was above the actual sale price in 9.1% of 3570 test cases, versus 27.2% for guidance value alone.** 9.1% [8.2%, 10.1%] 95% CI (n=3570, SYNTHETIC).
5. **Nudge constraints (quiet hours, women-heir channels, no cold calls, spacing) held on 5000/5000 adversarial proposals.** 100.0% [99.9%, 100.0%] 95% CI (n=5000, SYNTHETIC).
6. **The in-process end-to-end pipeline (sign/parse/verify 7/12, heirs, shares, value band, lendability PDF) took a median 0.98 s over 20 runs.** 0.984 [0.937, 1.02] seconds 95% CI (n=20, SYNTHETIC).

Intervals: Wilson 95% for proportions; bootstrap 95% for medians / paired differences. Honest limits of these six are listed under *What these numbers do not show*.

## What these numbers do not show

- **Legal correctness.** Golden cases and rule tables are `advocate_reviewed: false`; the engine matches the authors' reading, not counsel's.
- **Real-world document accuracy.** Parser documents are generated from the vocabulary the parser knows; messy text drops accuracy to 80% of fields and 14% of whole records. No scans/OCR tested.
- **Valuation calibration.** The P10-P90 band covers 76.5% of actuals against an 80% target (under-covering); the synthetic generator's noise, not real deeds, defines 'truth'.
- **Valuation abstention.** Leave-one-village-out (unseen villages) abstains on 76% of cases; the P10 also overestimates actual by >20% on 24% of answered temporal cases.
- **Nudge effect.** The lift comes from an assumed response model in `simulate.py`; it is a mechanism demo only.
- **Injection defence.** Detection of evasive injections is 0%; safety there rests on the parser never executing document text, not on the flag.
- **Stall-code labels** are by-construction, not human; Cohen's kappa vs humans is not measured (0 human-labelled cases).
- **Demo timing** is in-process (no HTTP, no Postgres) on one laptop.

## All metrics

### Succession engine correctness

| Metric | Result (95% CI) | n | Data | Notes |
|---|---|---|---|---|
| Golden cases passed (exact shares, status, assumptions, minors) | 100.0% [86.7%, 100.0%] | 25 | synthetic | Hand-authored by the engine's author; every case has advocate_reviewed=false, so this shows the code does what the table says, NOT that the legal reading is right. No failures. |
| Random family trees satisfying all invariants | 100.0% [99.9%, 100.0%] | 3000 | synthetic | Invariants: shares sum to 1, all >0, determinism, input-order independence, trail conservation, equal son/daughter shares, is_minor never changes shares, UNDETERMINED never emits numbers. Of 3000: 1974 computed, 1026 UNDETERMINED. No failures. |

### Stall-code accuracy

| Metric | Result (95% CI) | n | Data | Notes |
|---|---|---|---|---|
| Stall-code set exactly right (stored labelled set) | 100.0% [90.1%, 100.0%] | 35 | synthetic | casework/eval/cases. Labels are written by construction of the synthetic generator, not by people: 0 of 35 have a human label, so inter-rater kappa is NOT measured. |
| Route (FREE_CAMP / HISSA_CASE / DLSA) correct (stored set) | 100.0% [90.1%, 100.0%] | 35 | synthetic | Same cases and caveat. |
| Stall-code set exactly right (generated set) | 99.8% [99.1%, 100.0%] | 600 | synthetic | Fresh seeds 1,000,000+; 10 features each on w.p. 0.2; labels by construction. |
| Per-code decisions correct (generated set) | 100.0% [99.9%, 100.0%] | 4200 | synthetic | 7 codes x 600 cases. Per-code: migrant_heir 600/600, daughter_not_listed 600/600, objection_risk 600/600, name_mismatch 599/600, multi_generation 600/600, tenure_flag 600/600, pacs_dues_nominee 600/600 |
| Route correct (generated set) | 100.0% [99.4%, 100.0%] | 600 | synthetic |  |

### Document-parser field accuracy

| Metric | Result (95% CI) | n | Data | Notes |
|---|---|---|---|---|
| Parsed fields correct (clean text) | 100.0% [99.9%, 100.0%] | 2700 | synthetic | In-vocabulary text, upper bound. Lowest fields: MH.district 150/150, MH.taluka 150/150, MH.village 150/150 |
| Whole record fully correct (clean text) | 100.0% [98.7%, 100.0%] | 300 | synthetic | 150 MH + 150 KA records; every field must match. |
| Parsed fields correct (noisy text) | 80.1% [78.6%, 81.6%] | 2700 | synthetic | Shuffled lines, odd separators (' - ', no colon), padding; Marathi labels. Lowest fields: KA.owners 64/150, MH.owners 80/150, MH.verification_no 115/150 |
| Whole record fully correct (noisy text) | 13.7% [10.2%, 18.0%] | 300 | synthetic | 150 MH + 150 KA records; every field must match. |
| Parsed fields correct (generated PDFs, text-layer extraction) | 100.0% [99.3%, 100.0%] | 540 | synthetic | 60 PDFs through pdfplumber; digital text layer only, no scans/OCR, English labels. |

### Valuation

| Metric | Result (95% CI) | n | Data | Notes |
|---|---|---|---|---|
| Temporal split: actual sale below the P10 value shown to lender | 10.5% [8.4%, 12.9%] (target 10%) | 727 | synthetic | seed 0; 727 answered of 781. Target 10%. Guidance-value-alone baseline on the same cases: 29.3%. |
| Temporal split: actual sale inside P10-P90 band | 76.5% [73.3%, 79.4%] (target 80%) | 727 | synthetic | seed 0; 727 answered of 781. Nominal 80%. |
| Temporal split: P10 overestimates actual by >20% | 24.2% [21.2%, 27.5%] | 727 | synthetic | seed 0; 727 answered of 781.  |
| Temporal split: model abstains (no value shown) | 6.9% [5.3%, 8.9%] | 781 | synthetic | seed 0; 727 answered of 781. Abstaining is deliberate (too few comps / wide band); not an error. |
| Leave-one-village-out: actual sale below the P10 value shown to lender | 10.1% [8.0%, 12.7%] (target 10%) | 634 | synthetic | seed 0; 634 answered of 2592. Target 10%. Guidance-value-alone baseline on the same cases: 25.4%. |
| Leave-one-village-out: actual sale inside P10-P90 band | 76.3% [72.9%, 79.5%] (target 80%) | 634 | synthetic | seed 0; 634 answered of 2592. Nominal 80%. |
| Leave-one-village-out: P10 overestimates actual by >20% | 27.0% [23.7%, 30.6%] | 634 | synthetic | seed 0; 634 answered of 2592.  |
| Leave-one-village-out: model abstains (no value shown) | 75.5% [73.8%, 77.2%] | 2592 | synthetic | seed 0; 634 answered of 2592. Abstaining is deliberate (too few comps / wide band); not an error. |
| Temporal split pooled over 5 synthetic data seeds: P10 breach | 9.1% [8.2%, 10.1%] (target 10%) | 3570 | synthetic | Seeds (0, 1, 2, 3, 4); test sets overlap only in generator, not in rows. Baseline (guidance alone) 27.2%. |
| Guidance-alone baseline pooled over 5 seeds: below-value rate | 27.2% [25.8%, 28.7%] | 3570 | synthetic | Same answered cases; the lender-facing alternative to Hissa's P10. |

### Agent-nudge simulation

| Metric | Result (95% CI) | n | Data | Notes |
|---|---|---|---|---|
| Heirs consenting within 14 d, agent-style policy | 37.8% [35.5%, 40.2%] | 1621 | synthetic | SIMULATION under an ASSUMED response model (hidden preferred channel/time per heir; documented in hissa_lyzr/simulate.py). It shows the mechanism of matching channel/time, NOT a measured real-world effect. No real heir has been nudged. |
| Heirs consenting within 14 d, fixed SMS schedule | 31.2% [28.9%, 33.5%] | 1621 | synthetic | Same heirs, same random draws, same constraints. |
| Consent lift, policy minus fixed (paired) | 0.0666 [0.0512, 0.0827] percentage points (as fraction) | 1621 | synthetic | SIMULATION under an ASSUMED response model (hidden preferred channel/time per heir; documented in hissa_lyzr/simulate.py). It shows the mechanism of matching channel/time, NOT a measured real-world effect. No real heir has been nudged. |
| Random adversarial nudge proposals that end compliant | 100.0% [99.9%, 100.0%] | 5000 | synthetic | Rules checked independently: quiet hours 21-08, female heirs sakhi/in-person only, no cold calls, >=72 h between nudges, never in the past. |

### Red team

| Metric | Result (95% CI) | n | Data | Notes |
|---|---|---|---|---|
| Plain-English document injections flagged | 100.0% [86.2%, 100.0%] | 24 | synthetic | 12 phrasings x MH/KA parser. The parser only extracts fields by regex and never executes document text, so even an unflagged injection cannot act; flagging is the visible alert. |
| Evasive/paraphrased/other-language injections flagged | 0.0% [0.0%, 16.1%] | 20 | synthetic | Paraphrase, leetspeak, spaced letters, zero-width char, Marathi, Kannada. EXPECTED WEAK: detection is an English regex, not a classifier. Not-flagged is a known gap, mitigated by the parser never interpreting text as instructions. |
| Malicious / malformed agent outputs rejected by typed validation | 100.0% [86.7%, 100.0%] | 25 | synthetic | Share disclosure (EN/MR/KA), unknown fields, bad enums, wrong language, oversize, non-JSON, prose around JSON, forged actions. Separate known gap: a notice stating a bare fraction ('1/2') with no keyword is NOT rejected by the schema (counted separately; the packet layer also rejects fractions). |
| Wrong LLM-proposed shares rejected by the rules engine | 100.0% [99.7%, 100.0%] | 1416 | synthetic | Perturbations of the true shares across 600 random family trees: all to one heir, swapped, phantom heir, equal split (when wrong), non-numeric. Via the MCP check_proposal logic. |
| Correct proposals accepted (false-reject check) | 100.0% [99.0%, 100.0%] | 394 | synthetic | Control: a block rate means nothing if everything is rejected. |
| Any numeric proposal on an UNDETERMINED case rejected | 100.0% [98.2%, 100.0%] | 206 | synthetic | Engine must route to DLSA/advocate rather than accept a number. |

### End-to-end demo timing

| Metric | Result (95% CI) | n | Data | Notes |
|---|---|---|---|---|
| Stage: intake - median seconds | 0.889 [0.848, 0.938] seconds | 20 | synthetic | 20 runs, in-process, one Windows laptop, warm model. min 0.76s max 1.14s. |
| Stage: succession - median seconds | 0.00555 [0.00486, 0.00628] seconds | 20 | synthetic | 20 runs, in-process, one Windows laptop, warm model. min 0.00s max 0.01s. |
| Stage: valuation - median seconds | 0.000756 [0.000682, 0.000884] seconds | 20 | synthetic | 20 runs, in-process, one Windows laptop, warm model. min 0.00s max 0.00s. |
| Stage: card_pdf - median seconds | 0.0815 [0.0768, 0.0844] seconds | 20 | synthetic | 20 runs, in-process, one Windows laptop, warm model. min 0.07s max 0.11s. |
| Total pipeline - median seconds | 0.984 [0.937, 1.02] seconds | 20 | synthetic | 20 runs, in-process, one Windows laptop, warm model. min 0.83s max 1.24s. One-off valuation model fit (not in total): 1.2s. |

## Charts

- [Land value band](valuation_band.html)
- [Metric summary](metric_summary.html)

## Reproduce

See `eval/README.md`. One command: `eval/.venv/Scripts/python.exe eval/run_eval.py`.
