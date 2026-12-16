"""Self-contained HTML charts (inline SVG + CSS, no scripts, no network)."""
from __future__ import annotations

import html
import math

CSS = """
:root{--bg:#fff;--fg:#1d2330;--mut:#667085;--grid:#e4e7ec;--acc:#2a5db0;--ok:#1a7f5a;--bad:#c2410c;--band:#9db8e6}
@media(prefers-color-scheme:dark){:root{--bg:#14171f;--fg:#e8eaf0;--mut:#9aa3b5;--grid:#2b303c;--acc:#7aa7f0;--ok:#4cc38a;--bad:#f08a5d;--band:#3d5a8f}}
body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.45 system-ui,Segoe UI,Roboto,sans-serif}
.wrap{max-width:980px;margin:0 auto;padding:20px}
h1{font-size:20px;margin:0 0 4px}p.sub{margin:0 0 12px;color:var(--mut)}
.badge{display:inline-block;border:1px dashed var(--mut);border-radius:4px;padding:0 6px;font-size:12px;color:var(--mut)}
svg{width:100%;height:auto;display:block}svg text{fill:var(--fg);font-size:12px}svg .m{fill:var(--mut)}
"""


def _page(title: str, sub: str, body: str) -> str:
    return (f"<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>{html.escape(title)}</title><style>{CSS}</style><body><div class=wrap><h1>{html.escape(title)}</h1>"
            f"<p class=sub>{sub}</p>{body}</div></body></html>")


def band_chart(b: dict) -> str:
    s = b["sample"]
    W, H, L, R, T, B = 940, 440, 70, 16, 16, 44
    lo = min(min(x["p10"], x["actual"]) for x in s)
    hi = max(max(x["p90"], x["actual"]) for x in s)
    a, z = math.log10(lo) - 0.05, math.log10(hi) + 0.05
    X = lambda i: L + (i + 0.5) * (W - L - R) / len(s)  # noqa: E731
    Y = lambda v: T + (z - math.log10(v)) * (H - T - B) / (z - a)  # noqa: E731
    o = [f"<svg viewBox='0 0 {W} {H}' role=img aria-label='Valuation P10-P90 band against actual sale value'>"]
    d = math.floor(a)
    while d <= math.ceil(z):
        for m in (1, 2, 5):
            v = m * 10 ** d
            if a <= math.log10(v) <= z:
                y = Y(v)
                lab = f"{v / 1e5:g} L" if v < 1e7 else f"{v / 1e7:g} Cr"
                o.append(f"<line x1={L} x2={W - R} y1={y:.1f} y2={y:.1f} stroke='var(--grid)'/><text class=m x={L - 6} y={y + 4:.1f} text-anchor=end>{lab}</text>")
        d += 1
    for i, x in enumerate(s):
        c = "var(--ok)" if x["p10"] <= x["actual"] <= x["p90"] else "var(--bad)"
        o.append(f"<line x1={X(i):.1f} x2={X(i):.1f} y1={Y(x['p90']):.1f} y2={Y(x['p10']):.1f} stroke='var(--band)' stroke-width=4 stroke-linecap=round />"
                 f"<line x1={X(i) - 3:.1f} x2={X(i) + 3:.1f} y1={Y(x['p50']):.1f} y2={Y(x['p50']):.1f} stroke='var(--acc)' stroke-width=2 />"
                 f"<circle cx={X(i):.1f} cy={Y(x['actual']):.1f} r=2.6 fill='{c}'/>")
    o.append(f"<text class=m x={L} y={H - 22}>Test parcels, sorted by predicted median value (left = cheapest) - {len(s)} of {b['n_answered']} answered cases shown, evenly spaced</text>")
    o.append(f"<text class=m x={L} y={H - 6}>Vertical bar = P10-P90 band; blue tick = P50; dot = actual deed value (green inside band, orange outside). Log scale, rupees (L = lakh, Cr = crore).</text>")
    o.append("</svg>")
    cov = b["inside"] / b["shown"]
    data = "real data" if b["data"] == "real" else "SYNTHETIC data"
    sub = (f"<span class=badge>{html.escape(data)}</span> {html.escape(b['data'])}; temporal split (train oldest 70%, "
           f"test newest 30%). In this sample {b['inside']}/{b['shown']} actuals fall inside the band ({cov:.0%}); the full "
           f"test-set figure with its 95% CI is in report.md.")
    return _page("Land value band: P10-P90 vs actual sale", sub, "".join(o))


def summary_chart(metrics: list[dict]) -> str:
    ms = [m for m in metrics if m["kind"] == "proportion"]
    ms.sort(key=lambda m: (m["component"], m["id"]))
    rowh, L, R, T = 22, 430, 60, 40
    H = T + rowh * len(ms) + 50
    W = 940
    X = lambda v: L + v * (W - L - R)  # noqa: E731
    o = [f"<svg viewBox='0 0 {W} {H}' role=img aria-label='Proportion metrics with 95 percent Wilson intervals'>",
         "<defs><pattern id=syn width=5 height=5 patternUnits=userSpaceOnUse patternTransform=rotate(45)>"
         "<rect width=5 height=5 fill='var(--bg)'/><rect width=2 height=5 fill='var(--acc)'/></pattern></defs>"]
    for t in (0, .25, .5, .75, 1):
        o.append(f"<line x1={X(t):.1f} x2={X(t):.1f} y1={T - 6} y2={H - 44} stroke='var(--grid)'/><text class=m x={X(t):.1f} y={T - 12} text-anchor=middle>{t:.0%}</text>")
    last = None
    for i, m in enumerate(ms):
        y = T + i * rowh + rowh / 2
        if m["component"] != last:
            last = m["component"]
            o.append(f"<text x=4 y={y - 8} font-weight=700 style='font-weight:700'>{html.escape(last.upper())}</text>")
        lo, hi = m["ci95"]
        name = m["name"] if len(m["name"]) < 62 else m["name"][:59] + "..."
        fill = "var(--acc)" if m["data"] == "real" else "url(#syn)"
        o.append(f"<text x={L - 8} y={y + 4} text-anchor=end>{html.escape(name)}</text>"
                 f"<line x1={X(lo):.1f} x2={X(hi):.1f} y1={y:.1f} y2={y:.1f} stroke='var(--acc)' stroke-width=2 />"
                 f"<circle cx={X(m['value']):.1f} cy={y:.1f} r=5 fill='{fill}' stroke='var(--acc)' stroke-width=1.5 />"
                 f"<text class=m x={X(1) + 8:.1f} y={y + 4}>n={m['n']}</text>")
        if m.get("target") is not None:
            tx = X(m["target"])
            o.append(f"<line x1={tx:.1f} x2={tx:.1f} y1={y - 8:.1f} y2={y + 8:.1f} stroke='var(--bad)' stroke-width=2 />")
    o.append(f"<text class=m x={L} y={H - 24}>Dot = observed rate; line = 95% Wilson interval; hatched dot = synthetic data; red tick = target. n = sample size.</text>")
    o.append(f"<text class=m x={L} y={H - 8}>Lower is better for breach / overestimate / abstain / baseline rows; higher for the rest. No synthetic result is a real-world result.</text></svg>")
    return _page("Hissa evaluation: metric summary", "<span class=badge>SYNTHETIC</span> every metric here is measured on synthetic data; "
                 "see report.md for definitions, caveats and the real-vs-synthetic label on each row.", "".join(o))
