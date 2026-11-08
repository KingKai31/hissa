"""Synthetic signed Maharashtra 7/12 for the demo and tests. Self-signed throwaway key; no real data."""
from __future__ import annotations

import datetime
import io
import tempfile
from pathlib import Path

import qrcode
from asn1crypto import x509 as a_x509
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
from pyhanko.sign import signers
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

VERIFICATION_NO = "2026000011800002"  # synthetic 16-digit document verification number


def make_signed_712(district: str, taluka: str, village: str, survey_no: str, hissa_no: str,
                    area_hr: str, owners: list[str]) -> tuple[bytes, object]:
    """Returns (signed PDF bytes, trust root for hissa_intake). area_hr like '1.80.00' (H.R.Are)."""
    lines = ["Maharashtra Land Record - 7/12 (Satbara) - SYNTHETIC",
             f"District: {district}", f"Taluka: {taluka}", f"Village: {village}",
             f"Survey No: {survey_no}", f"Hissa No: {hissa_no}", f"Area: {area_hr} H.R"]
    lines += [f"Owner: {o}" for o in owners]
    lines += ["Mutation No: 1042", f"Verification No: {VERIFICATION_NO[:4]} {VERIFICATION_NO[4:8]} "
              f"{VERIFICATION_NO[8:12]} {VERIFICATION_NO[12:]}"]
    qr = ('{"survey_no":"%s","hissa_no":"%s","village":"%s","verification_no":"%s"}'
          % (survey_no, hissa_no, village, VERIFICATION_NO))
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pageCompression=0)
    y = 800
    for ln in lines:
        c.drawString(40, y, ln)
        y -= 20
    c.drawImage(ImageReader(qrcode.make(qr).convert("RGB")), 40, 300, 200, 200)
    c.save()

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Synthetic Demo Signer")])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - datetime.timedelta(days=1))
            .not_valid_after(now + datetime.timedelta(days=30))
            .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
            .add_extension(x509.KeyUsage(True, True, False, False, False, True, True, False, False), critical=True)
            .sign(key, hashes.SHA256()))
    with tempfile.TemporaryDirectory() as d:
        kf, cf = Path(d) / "k.pem", Path(d) / "c.pem"
        kf.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                         serialization.NoEncryption()))
        cf.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        signer = signers.SimpleSigner.load(str(kf), str(cf))
    w = IncrementalPdfFileWriter(io.BytesIO(buf.getvalue()))
    out = io.BytesIO()
    signers.sign_pdf(w, signers.PdfSignatureMetadata(field_name="Sig1"), signer=signer, output=out)
    root = a_x509.Certificate.load(cert.public_bytes(serialization.Encoding.DER))
    return out.getvalue(), root
