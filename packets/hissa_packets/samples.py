"""Synthetic sample packets with conjunct-heavy Marathi/Kannada names. Run: python -m hissa_packets.samples"""
from pathlib import Path

from .revenue import KAPacketInput, MHPacketInput, build_ka_packet, build_mh_packet

SHA = "0123456789abcdef" * 4


def build_samples() -> dict[str, bytes]:
    mh = MHPacketInput(
        case_id="SAMPLE-MH-001", parcel_id="GAT-101",
        deceased={"name": "श्रीकृष्ण क्षत्रिय", "date_of_death": "2015-03-01", "village": "वाघोली",
                  "taluka": "हवेली", "district": "पुणे", "death_certificate_ref": "DC-SAMPLE"},
        heirs=[{"name": "श्रीमती क्षमा क्षत्रिय", "relation": "widow / पत्नी", "statement_recorded_on": "2024-05-01"},
               {"name": "कृष्णा क्षत्रिय", "relation": "son / मुलगा"},
               {"name": "द्रौपदी क्षत्रिय", "relation": "daughter / मुलगी"}],
        documents=[{"title": "Death certificate / मृत्यू प्रमाणपत्र", "sha256": SHA}],
        same_person=[{"name_a": "श्रीकृष्ण", "name_b": "कृष्ण", "doc_a": "7/12 extract", "doc_b": "Ration card"}])
    ka = KAPacketInput(
        case_id="SAMPLE-KA-001", parcel_id="SY-45", village="ಹೊಸಹಳ್ಳಿ", taluka="ಶಿರಾ", district="ತುಮಕೂರು",
        deceased_name="ಶ್ರೀನಿವಾಸ",
        tree=[{"id": "a", "name": "ಶ್ರೀನಿವಾಸ", "relation": "deceased", "alive": False},
              {"id": "b", "name": "ಲಕ್ಷ್ಮೀ", "relation": "widow / ಪತ್ನಿ", "parent_id": "a"},
              {"id": "c", "name": "ಕ್ಷೇತ್ರಪಾಲ", "relation": "son / ಮಗ", "parent_id": "a"}],
        affidavits=[{"title": "Heirship affidavit / ವಂಶವೃಕ್ಷ", "deponent": "ಲಕ್ಷ್ಮೀ"}],
        death_certificates=[{"name": "ಶ್ರೀನಿವಾಸ", "date_of_death": "2020-01-02", "cert_ref": "KA-DC-SAMPLE"}])
    return {"mh": build_mh_packet(mh).pdf, "ka": build_ka_packet(ka).pdf}


if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1] / "samples"
    out.mkdir(exist_ok=True)
    for k, v in build_samples().items():
        (out / f"{k}_sample.pdf").write_bytes(v)
