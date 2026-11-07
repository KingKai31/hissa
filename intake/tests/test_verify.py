from conftest import MH_LINES, MH_QR, make_pdf, sign
from hissa_intake import VerifyStatus, parse_mh, verify, verify_detailed
from hissa_intake.verify import NullOnlineVerifier


def test_signed_trusted_matching_qr_verified(signer_and_root):
    signer, root = signer_and_root
    rec = parse_mh.parse_pdf(sign(make_pdf(MH_LINES, MH_QR), signer), trust_roots=[root])
    assert rec.signature.present and rec.signature.intact and rec.signature.trusted
    assert verify(rec) == VerifyStatus.VERIFIED


def test_signed_but_no_trust_root_unverified(signer_and_root):
    signer, _ = signer_and_root
    rec = parse_mh.parse_pdf(sign(make_pdf(MH_LINES, MH_QR), signer))
    r = verify_detailed(rec)
    assert r.status == VerifyStatus.UNVERIFIED and "signature_untrusted" in r.reasons


def test_unsigned_unverified():
    rec = parse_mh.parse_pdf(make_pdf(MH_LINES, MH_QR))
    assert verify(rec) == VerifyStatus.UNVERIFIED


def test_qr_vs_printed_mismatch():
    bad = MH_QR.replace('"45"', '"46"')
    rec = parse_mh.parse_pdf(make_pdf(MH_LINES, bad))
    r = verify_detailed(rec)
    assert r.status == VerifyStatus.MISMATCH and "qr_mismatch:survey_no" in r.reasons


def test_tampered_signed_pdf_mismatch(signer_and_root):
    signer, root = signer_and_root
    pdf = sign(make_pdf(MH_LINES, MH_QR), signer)
    assert b"Survey No: 45" in pdf
    tampered = pdf.replace(b"Survey No: 45", b"Survey No: 46")
    rec = parse_mh.parse_pdf(tampered, trust_roots=[root])
    assert rec.survey_no == "46"
    assert verify(rec) == VerifyStatus.MISMATCH


def test_online_adapter_stub_does_not_verify():
    rec = parse_mh.parse_pdf(make_pdf(MH_LINES, MH_QR))
    assert verify(rec, mode="online", online=NullOnlineVerifier()) == VerifyStatus.UNVERIFIED


def test_online_adapter_pluggable():
    class Ok:
        def check(self, r):
            return VerifyStatus.VERIFIED

    rec = parse_mh.parse_text("Survey No: 1")
    assert verify(rec, mode="online", online=Ok()) == VerifyStatus.VERIFIED
