# Session 16 — Evaluation report
Status: DONE. Last done: full run (827 s) → `eval/report/{report.md,report.json,valuation_band.html,metric_summary.html}`. Next step: owner review/merge.

## Done
- One command: `eval/.venv/Scripts/python.exe -X utf8 eval/run_eval.py` (setup in `eval/README.md`). Modules in `eval/hissa_eval/`; sibling packages imported read-only.
- 37 metrics, each with n, 95% CI (Wilson / bootstrap) and synthetic/real label. All synthetic (`data/raw` empty).
- Headline: invariants 3000/3000; wrong-share proposals rejected 1416/1416; stall exact 599/600; P10 breach 9.1% (n=3570) vs 27.2% guidance alone; nudge constraints 5000/5000; e2e median 0.98 s (n=20).

## Honest weak spots (in the report)
- Parser: 80% of fields / 14% of whole records on noisy text (clean text 100%, upper bound). Needs real scans.
- Valuation: P10–P90 coverage 76.5% vs 80% target; leave-one-village-out abstains 76%.
- Injection flag: evasive/non-English 0/20 (English regex only; parser never executes text).
- Notice schema does not reject a bare fraction ("1/2") with no keyword (packet layer does).
- Stall codes by-construction labels, no human labels (kappa not measured); golden cases not counsel-reviewed; nudge lift is an assumed-model simulation.

## Owner actions
- Provide real data (`data/raw/guidance.csv`, `comps.csv`; human-labelled stall cases) to turn rows from synthetic to real.
- Re-time the HTTP+Postgres demo (`scripts/demo_seed.py`) on the stage machine; not measured here.
- `eval/.venv` is git-ignored; recreate per README.
