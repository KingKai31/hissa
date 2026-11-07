from __future__ import annotations

import io
from pathlib import Path
from typing import Iterable

import numpy as np
import pdfplumber

from .models import SignatureInfo


def extract_text(pdf: str | Path | bytes) -> str:
    src = io.BytesIO(pdf) if isinstance(pdf, bytes) else pdf
    with pdfplumber.open(src) as doc:
        return "\n".join((p.extract_text() or "") for p in doc.pages)


def decode_qr(pdf: str | Path | bytes) -> str | None:
    import cv2

    src = io.BytesIO(pdf) if isinstance(pdf, bytes) else pdf
    dets = (cv2.QRCodeDetectorAruco(), cv2.QRCodeDetector())
    with pdfplumber.open(src) as doc:
        for page in doc.pages:
            img = np.array(page.to_image(resolution=200).original.convert("RGB"))
            for det in dets:
                data, _, _ = det.detectAndDecode(img)
                if data:
                    return data
    return None


def check_signature(pdf: str | Path | bytes, trust_roots: Iterable | None = None) -> SignatureInfo:
    """Offline embedded-signature check (pyHanko). `trusted` needs trust_roots (asn1crypto certs)."""
    from pyhanko.pdf_utils.reader import PdfFileReader
    from pyhanko.sign.validation import validate_pdf_signature
    from pyhanko_certvalidator import ValidationContext

    try:
        f = io.BytesIO(pdf) if isinstance(pdf, bytes) else open(pdf, "rb")
        try:
            sigs = PdfFileReader(f).embedded_signatures
            if not sigs:
                return SignatureInfo()
            vc = ValidationContext(trust_roots=list(trust_roots or []), allow_fetching=False)
            st = validate_pdf_signature(sigs[0], vc)
            return SignatureInfo(
                present=True,
                intact=bool(st.intact),
                valid=bool(st.valid),
                trusted=bool(st.trusted),
                signer=st.signing_cert.subject.human_friendly if st.signing_cert else None,
            )
        finally:
            if not isinstance(pdf, bytes):
                f.close()
    except Exception as e:  # malformed PDF / signature -> present-but-unverifiable
        return SignatureInfo(present=True, error=f"{type(e).__name__}: {e}"[:200])
