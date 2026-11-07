import io
import re

from pypdf import PdfReader


def pdf_text(pdf: bytes) -> str:
    """Extracted text. Shaped glyph runs extract as NUL/PUA junk next to an invisible logical-Unicode layer; drop the junk."""
    t = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf)).pages)
    t = re.sub(r"\s*\x00\s*", " ", t)
    t = re.sub("[-]", "", t)
    return re.sub(r"[ \t]+", " ", t)
