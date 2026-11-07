# Session 9 — Valuation band + backtest
Status: DONE. Last done: package, synthetic generator, backtest, 13 tests passing. Next step: none (owner supplies real deeds in data/raw/{guidance,comps}.csv, then rerun `python -m backtest.run` from valuation/).

## Synthetic metrics (seed 0, 2600 comps; actual = deed consideration)
| | Temporal split (test n=781) | Leave-one-village-out (n=2592) |
|---|---|---|
| Abstain rate | 6.9% | 75.5% (taluka-pool bands too wide) |
| P10 breach (target 10%) | 10.5% | 10.1% |
| P10–P90 coverage (target 80%) | 76.5% | 76.3% |
| Overestimate (P50 >20% above actual) | 24.2% | 27.0% |
| Median band width (P90−P10)/P50 | 0.68 | 0.84 |
| Guidance alone: P10 breach / overestimate | 29.4% / 13.8% | 31.9% / 15.9% |
Grades (temporal): A 53, B 365, C 309.

## Notes
- Calibration is jackknife-style grouped conformal (calibration comps predicted from other villages), not a held-out split; trend/size params fit on all training comps.
- Band is calibrated on deed consideration, so under-declaration is baked in; guidance floor applies to P50 only; P10 is never raised to guidance.
- Overestimate rate (P50) is high mostly from idiosyncratic noise + under-declaration in the synthetic data; the lender uses P10.
- MAPIE not used. Synthetic params are assumptions, not calibrated to real deeds. No uv installed here; used pip + pyproject.
- Thresholds (grade A ratio ≤1.8, B ≤2.0, abstain >2.5) are my choices; adjust in `GRADE_RULES`.
