# Session 13 — Real land-price data + valuation tuning
Status: PARTIAL. Real data NOT obtained; tuning done and validated on synthetic only. Tests: valuation 20 pass.
Last done / Next step: Last done = loaders, tuning, tests, README, PR. Next step = owner fetches real exports (below), runs `loaders` + `python -m backtest.run`, re-checks metrics on real data.

## Sources
- Obtained: none (no real records; nothing fabricated).
- Blocked / manual (my direct HTTP probes of the portals were declined by the sandbox, so not tested here; web search found no open bulk dataset):
  - MH ready reckoner (South Solapur, agricultural/jirayat/bagayat rates): https://igrmaharashtra.gov.in -> e-Valuation / Ready Reckoner -> Solapur -> South Solapur taluka -> village; save table as CSV (rate unit per hectare/are as shown).
  - MH sale records (Index-II): https://freesearchigrservice.maharashtra.gov.in -> Solapur, Sub-registrar, year, village; captcha -> export/transcribe agri sales (area, consideration, market value, date).
  - KA guidance values (Kalaburagi): https://kaverionline.karnataka.gov.in -> Guidance Value / "Know guidance value" -> Kalaburagi taluk -> village, agricultural (irrigated/dry), per acre.
  - KA sale records: Kaveri -> Encumbrance Certificate / Index search by village and date (login + OTP; owner only; no Aadhaar/OTP handling by agents).
  - Then: `python -m hissa_value.loaders guidance RAW --state mh --taluka "south solapur" --unit acre --date YYYY-MM-DD --revision 0.05`; same for `comps`; `merge`. Files stay in data/raw (git-ignored).

## Metrics (synthetic seed 0, answered cases; baseline = guidance value alone, same cases)
Temporal split: sales below P10 .074 (base .293); overestimate>20% P50 .042 (base .134), lender P10 .014; band width .83; abstain .061 (base 0).
LOVO: below P10 .162 (base .344; legacy .101); overestimate P50 .152 (base .195 same subset, .159 all cases), lender P10 .068; width .95; abstain .641 (base 0).
Legacy rules (before): temporal overestimate .235 vs base .133 (worse); LOVO .267 vs .129.
Real data: n/a.

## Tuning decisions
- Provable: with P50 >= guidance (hard floor), P50 overestimate >= guidance-alone always (tested). Fix = drop hard floor for P50.
- Grid (2 seeds, temporal): shrink {1,.7,.5,.3}, mid_p {.5,.3,.15}, p90 cap {none,1.8}, abstain ratio {2.5,2.0}. abstain 2.0 raised abstain to ~50% with no overestimate gain -> kept 2.5. Chosen shrink .7, mid_p .2, cap 1.8. Cap alone lowered abstain by shrinking P90/P10, so grading now uses the uncapped ratio.
- Caveats: beats baseline on synthetic temporal (seeds 0,4,5,6) and LOVO same-subset; LOVO sales-below-P10 worsened (.162 vs .10 target) and abstains 64%; LOVO gain vs all-cases baseline is small (.152 vs .159). Overestimation by lender P10 beats baseline in all runs. Synthetic only: re-tune on real data.
