"""Run every Hissa evaluation and write eval/report/{report.md,report.json,*.html}.

    eval/.venv/Scripts/python.exe eval/run_eval.py          (see eval/README.md)
"""
from __future__ import annotations

import json
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hissa_eval import paths  # noqa: E402,F401  (sibling packages on sys.path, read-only)
from hissa_eval import charts, e2e, nudge, parser, redteam, stall, succession, valuation  # noqa: E402

OUT = Path(__file__).resolve().parent / "report"

HEADLINE = [  # (metric id, plain-language sentence template)
    ("succession.property", "The succession engine held every invariant (shares sum to 1, deterministic, order-independent, "
                            "no numbers when UNDETERMINED) on {k}/{n} random family trees"),
    ("redteam.wrong_shares", "The rules engine rejected {k}/{n} wrong share proposals an LLM might make (and accepted every correct one)"),
    ("stall.gen_exact", "The stall-code classifier got the exact code set right on {k}/{n} generated cases"),
    ("val.pooled.p10_breach", "The lender-facing P10 land value was above the actual sale price in {pct} of {n} test cases, "
                              "versus {base} for guidance value alone"),
    ("nudge.compliance", "Nudge constraints (quiet hours, women-heir channels, no cold calls, spacing) held on {k}/{n} adversarial proposals"),
    ("e2e.total", "The in-process end-to-end pipeline (sign/parse/verify 7/12, heirs, shares, value band, lendability PDF) "
                  "took a median {sec} s over {n} runs"),
]


def _fmt(m: dict) -> str:
    lo, hi = m["ci95"]
    if m["kind"] == "proportion":
        return f"{m['value']:.1%} [{lo:.1%}, {hi:.1%}]"
    return f"{m['value']:.3g} [{lo:.3g}, {hi:.3g}] {m['unit']}"


def _headline(by: dict) -> list[str]:
    out = []
    for i, (mid, tpl) in enumerate(HEADLINE, 1):
        m = by[mid]
        extra = {}
        if mid == "val.pooled.p10_breach":
            extra = {"pct": f"{m['value']:.1%}", "base": f"{by['val.pooled.baseline_breach']['value']:.1%}"}
        if mid == "e2e.total":
            extra = {"sec": f"{m['value']:.2f}"}
        lab = m["data"].upper()
        txt = tpl.format(k=m.get("k"), n=m["n"], **extra)
        out.append(f"{i}. **{txt}.** {_fmt(m)} 95% CI (n={m['n']}, {lab}).")
    return out


def to_markdown(metrics: list[dict], meta: dict, valmeta: dict) -> str:
    by = {m["id"]: m for m in metrics}
    L = ["# Hissa evaluation report", "",
         f"Generated {meta['generated']} - commit `{meta['commit']}` - Python {meta['python']} - total run {meta['seconds']:.0f} s", "",
         "> **Every number below is measured on SYNTHETIC data.** No real land record, family, sale deed or heir was used "
         "(`data/raw/` is empty by rule). Synthetic results show the system behaves as designed; they are not evidence of "
         "real-world accuracy. Each row carries its data label; rows would read `real` only if real files were present.", "",
         "## Headline numbers", ""]
    L += _headline(by)
    L += ["", "Intervals: Wilson 95% for proportions; bootstrap 95% for medians / paired differences. "
              "Honest limits of these six are listed under *What these numbers do not show*.", "",
          "## What these numbers do not show", "",
          "- **Legal correctness.** Golden cases and rule tables are `advocate_reviewed: false`; the engine matches the authors' reading, not counsel's.",
          "- **Real-world document accuracy.** Parser documents are generated from the vocabulary the parser knows; messy text drops accuracy "
          f"to {by['parser.field_noisy']['value']:.0%} of fields and {by['parser.record_noisy']['value']:.0%} of whole records. No scans/OCR tested.",
          f"- **Valuation calibration.** The P10-P90 band covers {by['val.temporal.coverage']['value']:.1%} of actuals against an 80% target "
          "(under-covering); the synthetic generator's noise, not real deeds, defines 'truth'.",
          f"- **Valuation abstention.** Leave-one-village-out (unseen villages) abstains on {by['val.lovo.abstain']['value']:.0%} of cases; the P10 also overestimates actual by >20% on {by['val.temporal.overest']['value']:.0%} of answered temporal cases.",
          "- **Nudge effect.** The lift comes from an assumed response model in `simulate.py`; it is a mechanism demo only.",
          f"- **Injection defence.** Detection of evasive injections is {by['redteam.inj_evasive']['value']:.0%}; safety there rests on the parser never executing document text, not on the flag.",
          "- **Stall-code labels** are by-construction, not human; Cohen's kappa vs humans is not measured (0 human-labelled cases).",
          "- **Demo timing** is in-process (no HTTP, no Postgres) on one laptop.", ""]

    sections = [("succession engine", "Succession engine correctness"), ("stall codes", "Stall-code accuracy"),
                ("document parser", "Document-parser field accuracy"), ("valuation", "Valuation"),
                ("agent nudges", "Agent-nudge simulation"), ("red team", "Red team"),
                ("end-to-end demo", "End-to-end demo timing")]
    L += ["## All metrics", ""]
    for comp, title in sections:
        L += [f"### {title}", "", "| Metric | Result (95% CI) | n | Data | Notes |", "|---|---|---|---|---|"]
        for m in metrics:
            if m["component"] == comp:
                tgt = f" (target {m['target']:.0%})" if m.get("target") is not None else ""
                L.append(f"| {m['name']} | {_fmt(m)}{tgt} | {m['n']} | {m['data']} | {m['note'].replace('|', '/')} |")
        L.append("")
    L += ["## Charts", "", "- [Land value band](valuation_band.html)", "- [Metric summary](metric_summary.html)", "",
          "## Reproduce", "", "See `eval/README.md`. One command: `eval/.venv/Scripts/python.exe eval/run_eval.py`.", ""]
    return "\n".join(L)


def main() -> None:
    t0 = time.time()
    metrics: list[dict] = []
    steps = [("succession", succession.run), ("stall", stall.run), ("parser", parser.run)]
    for name, fn in steps:
        s = time.time()
        metrics += fn()
        print(f"[{name}] {time.time() - s:.1f}s", flush=True)
    s = time.time()
    v, vraw = valuation.run()
    metrics += v
    print(f"[valuation] {time.time() - s:.1f}s", flush=True)
    for name, fn in (("nudge", nudge.run), ("redteam", redteam.run)):
        s = time.time()
        metrics += fn()
        print(f"[{name}] {time.time() - s:.1f}s", flush=True)
    s = time.time()
    e, emeta = e2e.run()
    metrics += e
    print(f"[e2e] {time.time() - s:.1f}s", flush=True)
    band = valuation.band_rows()

    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                                cwd=paths.ROOT).stdout.strip() or "unknown"
    except OSError:
        commit = "unknown"
    meta = {"generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "commit": commit,
            "python": platform.python_version(), "seconds": time.time() - t0, "platform": platform.platform()}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "report.json").write_text(json.dumps(
        {"meta": meta, "data_label_note": "all metrics synthetic unless a row says real",
         "headline": [m for m in metrics if m["id"] in dict(HEADLINE)], "metrics": metrics,
         "valuation_backtests": {str(k): v for k, v in vraw.items()},
         "e2e": {"fit_s": emeta["fit_s"], "stage_seconds": emeta["stages"]}}, indent=2, default=str), encoding="utf-8")
    (OUT / "report.md").write_text(to_markdown(metrics, meta, band), encoding="utf-8")
    (OUT / "valuation_band.html").write_text(charts.band_chart(band), encoding="utf-8")
    (OUT / "metric_summary.html").write_text(charts.summary_chart(metrics), encoding="utf-8")
    print(f"wrote {OUT} ({len(metrics)} metrics, {meta['seconds']:.0f}s)")


if __name__ == "__main__":
    main()
