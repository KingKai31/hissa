"""Synthetic fixtures only. No real personal data."""
import datetime
import io

import pytest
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

MH_LINES = [
    "Maharashtra Land Record - 7/12 (Satbara) - SYNTHETIC",
    "District: Pune",
    "Taluka: Haveli",
    "Village: Testgaon",
    "Survey No: 45",
    "Hissa No: 2A",
    "Area: 0.45.50 H.R",
    "Owner: Ramchandra Patil",
    "Owner: Sunita Deshmukh",
    "Other Rights: Bank loan Rs 100000 in favour of Test Sahakari Bank",
    "Mutation No: 1234, 1250",
    "Verification No: 1234 5678 9012 3456",
]
MH_QR = '{"survey_no":"45","hissa_no":"2A","village":"Testgaon","verification_no":"1234567890123456"}'

KA_LINES = [
    "Karnataka RTC (Pahani) - SYNTHETIC",
    "District: Belagavi",
    "Taluk: Testtaluk",
    "Hobli: Testhobli",
    "Village: Testhalli",
    "Survey No: 12",
    "Hissa No: 3",
    "Extent: 2-10",
    "Owner Name: Mallappa Hosamani",
    "Liabilities: Mortgage to Test PKPS Bank",
    "Mutation No: MR-77",
]


def make_pdf(lines, qr=None) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pageCompression=0)
    y = 800
    for ln in lines:
        c.drawString(40, y, ln)
        y -= 20
    if qr:
        img = qrcode.make(qr).convert("RGB")
        c.drawImage(ImageReader(img), 40, 300, 200, 200)
    c.save()
    return buf.getvalue()


@pytest.fixture(scope="session")
def signer_and_root(tmp_path_factory):
    d = tmp_path_factory.mktemp("keys")
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Synthetic Test Signer")])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
        .serial_number(x509.random_serial_number()).not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=30))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .add_extension(x509.KeyUsage(True, True, False, False, False, True, True, False, False), critical=True)
        .sign(key, hashes.SHA256())
    )
    kf, cf = d / "k.pem", d / "c.pem"
    kf.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    cf.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    signer = signers.SimpleSigner.load(str(kf), str(cf))
    root = a_x509.Certificate.load(cert.public_bytes(serialization.Encoding.DER))
    return signer, root


def sign(pdf: bytes, signer) -> bytes:
    w = IncrementalPdfFileWriter(io.BytesIO(pdf))
    out = io.BytesIO()
    signers.sign_pdf(w, signers.PdfSignatureMetadata(field_name="Sig1"), signer=signer, output=out)
    return out.getvalue()
