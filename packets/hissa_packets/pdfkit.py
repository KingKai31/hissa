"""Shared PDF plumbing: fonts, script-aware markup, QR, footer, canonical hashing."""
from __future__ import annotations

import hashlib
import io
import json
import re
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

FONT_DIR = Path(__file__).parent / "fonts"
DEVA, KANN = "NotoDevanagari", "NotoKannada"
_registered = False

NO_GUARANTEE = "No guarantee of mutation; revenue officers decide."
HEX64 = re.compile(r"^[0-9a-f]{64}$")
CASE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{2,39}$")
# any fraction / percentage / vulgar fraction char
FRACTION_RE = re.compile(r"\d+\s*/\s*\d+|%|[¼-¾⅐-⅞]")
_LAND_RECORD = re.compile(r"(?<![\d/])7\s*/\s*12(?![\d/])")  # Maharashtra 7/12 extract: a record name, not a share


def has_fraction(text: str) -> bool:
    return bool(FRACTION_RE.search(_LAND_RECORD.sub("", text)))


_INDIC = re.compile(r"([ऀ-ॿ᳐-᳿꣠-ꣿ]+|[ಀ-೿]+)(?:[‌‍]?)")


def register_fonts() -> None:
    global _registered
    if _registered:
        return
    pdfmetrics.registerFont(TTFont(DEVA, str(FONT_DIR / "NotoSansDevanagari-Regular.ttf")))
    pdfmetrics.registerFont(TTFont(KANN, str(FONT_DIR / "NotoSansKannada-Regular.ttf")))
    for f in (DEVA, KANN):
        pdfmetrics.registerFontFamily(f, normal=f, bold=f, italic=f, boldItalic=f)
    _registered = True


def m(text: str) -> str:
    """Escape for Paragraph and wrap Devanagari / Kannada runs in their fonts."""
    out, pos = [], 0
    for mt in _INDIC.finditer(text):
        out.append(escape(text[pos:mt.start()]))
        run = mt.group(1)
        font = KANN if "ಀ" <= run[0] <= "೿" else DEVA
        out.append(f'<font name="{font}">{escape(run)}</font>')
        pos = mt.end()
    out.append(escape(text[pos:]))
    return "".join(out)


def canonical_sha256(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def qr_payload(case_id: str, sha: str) -> str:
    return f"hissa:v1:{case_id}:{sha}"  # case id + content hash only; no PII


S = {
    "h1": ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=16, leading=20, spaceAfter=6),
    "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=12, leading=15, spaceBefore=8, spaceAfter=4),
    "p": ParagraphStyle("p", fontName="Helvetica", fontSize=9.5, leading=13, spaceAfter=3),
    "small": ParagraphStyle("small", fontName="Helvetica", fontSize=8, leading=10, textColor=colors.HexColor("#444444")),
    "mono": ParagraphStyle("mono", fontName="Courier", fontSize=6.3, leading=8),
}


def P(text: str, style: str = "p") -> Paragraph:
    return Paragraph(m(text), S[style])


def table(rows: list[list[str]], widths: list[float] | None = None, header: bool = True,
          mono_cols: tuple[int, ...] = ()) -> Table:
    def sty(i, j):
        if i == 0 and header:
            return "small"
        return "mono" if j in mono_cols else "p"
    data = [[Paragraph(m(str(c)), S[sty(i, j)]) for j, c in enumerate(r)] for i, r in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    st = [("GRID", (0, 0), (-1, -1), 0.4, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP")]
    if header:
        st.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eeeeee")))
    t.setStyle(TableStyle(st))
    return t


def sig_lines(labels: list[str]) -> Table:
    return table([[l, "", ""] for l in labels], [70 * mm, 55 * mm, 40 * mm], header=False)


def build_pdf(story: list, *, title: str, case_id: str | None, sha: str | None,
              footer: list[str], qr: bool = True) -> bytes:
    register_fonts()
    buf = io.BytesIO()
    payload = qr_payload(case_id, sha) if qr and case_id and sha else None

    def deco(c, doc):
        c.saveState()
        c.setFont("Helvetica", 7)
        y = 14 * mm
        for line in footer:
            c.drawString(15 * mm, y, line)
            y -= 3.2 * mm
        c.drawRightString(A4[0] - 15 * mm, 10 * mm, f"Page {doc.page}")
        if payload:
            d = Drawing(18 * mm, 18 * mm)
            w = QrCodeWidget(payload)
            x0, y0, x1, y1 = w.getBounds()
            d.add(w)
            d.transform = (18 * mm / (x1 - x0), 0, 0, 18 * mm / (y1 - y0), 0, 0)
            renderPDF.draw(d, c, A4[0] - 35 * mm, A4[1] - 30 * mm)
            c.setFont("Courier", 5)
            c.drawRightString(A4[0] - 15 * mm, A4[1] - 33 * mm, f"{case_id} {sha[:16]}")
        c.restoreState()

    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=22 * mm,
                            bottomMargin=28 * mm, title=title, author="Hissa", invariant=True)
    doc.build(story, onFirstPage=deco, onLaterPages=deco)
    return buf.getvalue()


def reject_fractions(*vals: str) -> None:
    for v in vals:
        if v and has_fraction(v):
            raise ValueError("share fractions/percentages are not allowed in revenue packets")


__all__ = ["P", "S", "Spacer", "table", "sig_lines", "build_pdf", "canonical_sha256", "qr_payload", "m",
           "NO_GUARANTEE", "HEX64", "CASE_ID", "FRACTION_RE", "has_fraction", "reject_fractions", "register_fonts", "DEVA", "KANN"]


register_fonts()
