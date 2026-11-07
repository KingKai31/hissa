"""Complex-script shaping (HarfBuzz via uharfbuzz) for reportlab.
Shaped glyph runs are drawn from a PUA-remapped copy of the Noto font (glyph id -> U+E000+gid), positioned with
HarfBuzz advances/offsets. An invisible logical-Unicode layer (render mode 3) keeps the text searchable."""
from __future__ import annotations

import io
import re
from functools import lru_cache
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont as RLFont
from reportlab.platypus import Flowable

FONT_DIR = Path(__file__).parent / "fonts"
PUA = 0xE000
FONTS = {"deva": ("NotoSansDevanagari-Regular.ttf", "NotoDevanagari", "NotoDevanagariGlyphs"),
         "knda": ("NotoSansKannada-Regular.ttf", "NotoKannada", "NotoKannadaGlyphs")}
INDIC = re.compile(r"([\u0900-\u097f\u1cd0-\u1cff\ua8e0-\ua8ff]+(?:[\u200c\u200d][\u0900-\u097f]+)*|[\u0c80-\u0cff]+(?:[\u200c\u200d][\u0c80-\u0cff]+)*)")
_registered = False


def script_of(run: str) -> str:
    return "knda" if "\u0c80" <= run[0] <= "\u0cff" else "deva"


def has_indic(text: str) -> bool:
    return bool(INDIC.search(text))


@lru_cache(maxsize=None)
def _hbfont(script: str) -> hb.Font:
    return hb.Font(hb.Face((FONT_DIR / FONTS[script][0]).read_bytes()))


def shape(text: str, script: str):
    """-> list of (glyph_name, gid, x_advance, x_offset, y_offset) in font units."""
    f = _hbfont(script)
    b = hb.Buffer()
    b.add_str(text)
    b.guess_segment_properties()
    hb.shape(f, b)
    return [(f.glyph_to_string(i.codepoint), i.codepoint, p.x_advance, p.x_offset, p.y_offset)
            for i, p in zip(b.glyph_infos, b.glyph_positions)]


def register() -> None:
    global _registered
    if _registered:
        return
    for script, (fn, logical, glyphs) in FONTS.items():
        pdfmetrics.registerFont(RLFont(logical, str(FONT_DIR / fn)))
        pdfmetrics.registerFontFamily(logical, normal=logical, bold=logical, italic=logical, boldItalic=logical)
        t = TTFont(str(FONT_DIR / fn))
        order = t.getGlyphOrder()
        assert len(order) < 0x1900
        sub = next(s for s in t["cmap"].tables if s.format == 4 and s.platformID == 3)
        sub.cmap = {PUA + i: n for i, n in enumerate(order)}
        t["cmap"].tables = [sub]
        for rec in t["name"].names:  # unique PostScript name: viewers de-duplicate embedded fonts by name
            if rec.nameID == 6:
                rec.string = glyphs
        buf = io.BytesIO()
        t.save(buf)
        buf.seek(0)
        pdfmetrics.registerFont(RLFont(glyphs, buf))
    _registered = True


class Shaped(Flowable):
    """Word-wrapped mixed Latin + Indic text."""

    def __init__(self, text: str, style: ParagraphStyle):
        super().__init__()
        register()
        self.style, self.size = style, style.fontSize
        self.spaceBefore, self.spaceAfter = style.spaceBefore, style.spaceAfter
        self.words = [self._word(w) for w in text.split(" ") if w]
        self.space = pdfmetrics.stringWidth(" ", style.fontName, self.size)
        self.lines: list[list] = []

    def _word(self, w: str):
        segs, total = [], 0.0
        for part in INDIC.split(w):
            if not part:
                continue
            if INDIC.fullmatch(part):
                sc = script_of(part)
                upem = _hbfont(sc).face.upem
                g = shape(part, sc)
                width = sum(x[2] for x in g) * self.size / upem
                segs.append(("i", part, sc, g, upem, width))
            else:
                width = pdfmetrics.stringWidth(part, self.style.fontName, self.size)
                segs.append(("l", part, None, None, None, width))
            total += width
        return segs, total

    def wrap(self, aw, ah):
        self.lines, cur, curw = [], [], 0.0
        for w in self.words:
            add = w[1] + (self.space if cur else 0)
            if cur and curw + add > aw:
                self.lines.append(cur)
                cur, curw, add = [], 0.0, w[1]
            cur.append(w)
            curw += add
        self.lines.append(cur)
        self.width, self.height = aw, len(self.lines) * self.style.leading
        return self.width, self.height

    def draw(self):
        c, st = self.canv, self.style
        y = self.height - st.fontSize * 1.0
        for line in self.lines:
            x = 0.0
            for wi, (segs, _) in enumerate(line):
                if wi:
                    t = c.beginText(x, y)  # invisible word gap so extraction keeps spaces
                    t.setTextRenderMode(3)
                    t.setFont(st.fontName, self.size)
                    t.textOut(" ")
                    t.setTextRenderMode(0)
                    c.drawText(t)
                    x += self.space
                for kind, text, sc, g, upem, width in segs:
                    if kind == "l":
                        c.setFont(st.fontName, self.size)
                        c.drawString(x, y, text)
                    else:
                        k = self.size / upem
                        c.setFont(FONTS[sc][2], self.size)
                        gx = x
                        for _, gid, adv, xo, yo in g:
                            c.drawString(gx + xo * k, y + yo * k, chr(PUA + gid))
                            gx += adv * k
                        t = c.beginText(x, y)  # invisible logical text for search/copy
                        t.setTextRenderMode(3)
                        t.setFont(FONTS[sc][1], self.size)
                        t.textOut(text)
                        t.setTextRenderMode(0)
                        c.drawText(t)
                    x += width
            y -= st.leading
