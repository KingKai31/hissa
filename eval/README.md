# eval - one-command evaluation report

Runs every measurable claim in the repo and writes `eval/report/report.md` + `report.json` + two self-contained HTML charts.
Every metric carries its sample size, a 95% CI (Wilson for proportions; bootstrap for medians/differences) and a
`synthetic` / `real` label. Today everything is synthetic: `data/raw/` is empty by rule, so nothing real exists to test on.

## Run

From the repo root (needs Python 3.11 and `uv`; first time only, create the environment):

```powershell
python -m uv venv eval/.venv --python 3.11
python -m uv pip install --python eval/.venv/Scripts/python.exe pydantic pyyaml hypothesis numpy pandas httpx fastapi reportlab qrcode pillow pdfplumber pypdf rapidfuzz indic-transliteration opencv-python-headless pyhanko cryptography fonttools uharfbuzz pytest "mcp==2.3.0"
```

Then the one command (several minutes; the valuation backtest over 5 data seeds dominates):

```powershell
eval/.venv/Scripts/python.exe -X utf8 eval/run_eval.py
```

Outputs in `eval/report/`:

| File | What |
|---|---|
| `report.md` | headline numbers (top), limits, every metric with n / CI / data label / notes |
| `report.json` | same, machine-readable (`metrics[]`, raw backtests, e2e stage timings) |
| `valuation_band.html` | P10-P90 band vs actual sale value, for a slide or web page |
| `metric_summary.html` | all proportion metrics with CI whiskers, hatched = synthetic |

The charts are inline SVG + CSS (no scripts, no network, light/dark aware): open them directly or embed with an `<iframe>`.

## What is evaluated

| Area | Source (read-only) | Measure |
|---|---|---|
| Succession engine | `rules/tests/golden` (25), 3000 random trees using `rules/tests` generator and invariants | pass rate |
| Stall codes | `casework/eval/cases` (35) + 600 freshly generated cases | exact set, per-code, route accuracy |
| Document parser | 300 clean + 300 noisy synthetic MH/KA records, 60 generated PDFs | field and whole-record accuracy |
| Valuation | `valuation/backtest` (temporal + leave-one-village-out; 5 seeds pooled for the headline) | P10 breach, P10-P90 coverage, overestimate, abstain |
| Agent nudges | `hissa_lyzr.simulate` (assumed response model) + 5000 adversarial proposals | consent lift, constraint compliance |
| Red team | fixed attack lists in `hissa_eval/redteam.py` | block rate per boundary (injection, agent output, wrong shares) |
| End-to-end | in-process pipeline x20 | median seconds per stage |

## Rules this harness keeps

- Imports the other packages read-only; changes nothing outside `eval/`.
- Seeds are fixed, so reruns reproduce the same numbers (timings vary by machine).
- Misses are reported (e.g. evasive injection detection, noisy-text parsing, valuation under-coverage), not hidden.
- If `data/raw/{guidance,comps}.csv` appear, the valuation rows switch to `real` automatically; other areas stay synthetic until real labelled sets exist.
- Not measured here: kappa vs human labels (none exist), HTTP+Postgres demo timing (`scripts/demo_seed.py`), STT/TTS quality.
