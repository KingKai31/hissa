"""Personal-data classification of every stored column.

Responsible for: assigning each (table, column) a DataClass. A test asserts the
registry equals the migrated database exactly, so an unclassified column fails CI.
Must not: describe handling rules (ARCHITECTURE.md does) or hold data.
"""
from app.domain.privacy import DataClass as C

_ID = {"id": C.NONE, "case_id": C.NONE}
_ID_TS = {**_ID, "created_at": C.NONE}

CLASSIFICATION: dict[str, dict[str, C]] = {
    "operators": {"id": C.NONE, "name_enc": C.IDENTIFYING, "phone_enc": C.IDENTIFYING,
                  "active": C.NONE, "created_at": C.NONE},
    "api_keys": {"id": C.NONE, "operator_id": C.PERSONAL, "key_hash": C.NONE, "role": C.NONE,
                 "created_at": C.NONE, "revoked_at": C.NONE},
    "cases": {"id": C.NONE, "state": C.NONE, "version": C.NONE, "operator_id": C.PERSONAL,
              "created_at": C.NONE, "fee_eligible": C.NONE, "dlsa_flag": C.SENSITIVE,
              "cool_off_until": C.NONE, "women_baseline": C.NONE, "women_at_packet": C.NONE,
              "women_at_certification": C.NONE, "lifecycle": C.SENSITIVE},
    "persons": {**_ID, "role": C.NONE, "name_enc": C.IDENTIFYING, "relation": C.SENSITIVE,
                "gender": C.SENSITIVE, "alive": C.PERSONAL, "death_date": C.PERSONAL,
                "is_minor": C.SENSITIVE, "listed": C.PERSONAL, "migrated": C.PERSONAL,
                "residence": C.PERSONAL},
    "relations": {"id": C.NONE, "case_id": C.NONE, "from_person_id": C.PERSONAL,
                  "to_person_id": C.PERSONAL, "kind": C.SENSITIVE},
    "parcels": {**_ID, "state": C.NONE, "district": C.NONE, "taluka": C.NONE, "village": C.NONE,
                "survey_no": C.PERSONAL, "hissa_no": C.PERSONAL, "ulpin": C.PERSONAL},
    "documents": {**_ID_TS, "type": C.NONE, "sha256": C.NONE, "source": C.NONE, "metadata": C.PERSONAL},
    "consents": {**_ID_TS, "person_id": C.PERSONAL, "purpose": C.NONE, "guardian_person_id": C.PERSONAL,
                 "status": C.SENSITIVE, "channel": C.NONE, "revocable": C.NONE, "record": C.PERSONAL,
                 "revoked_at": C.NONE},
    "notices": {**_ID_TS, "person_id": C.PERSONAL, "channel": C.NONE, "via_initiator": C.NONE,
                "sent_at": C.NONE, "acknowledged_at": C.PERSONAL},
    "stall_codes": {**_ID, "code": C.PERSONAL, "raised_at": C.NONE, "resolved_at": C.NONE},
    "packets": {**_ID_TS, "kind": C.NONE, "status": C.NONE, "content_sha256": C.NONE,
                "metadata": C.PERSONAL},
    "events": {"id": C.NONE, "case_id": C.NONE, "seq": C.NONE, "type": C.NONE, "from_state": C.NONE,
               "to_state": C.NONE, "version": C.NONE, "actor": C.PERSONAL, "payload": C.PERSONAL,
               "idempotency_key": C.NONE, "created_at": C.NONE, "prev_hash": C.NONE, "hash": C.NONE},
    "outbox": {"id": C.NONE, "event_id": C.NONE, "topic": C.NONE, "payload": C.PERSONAL,
               "created_at": C.NONE, "delivered_at": C.NONE, "attempts": C.NONE,
               "next_attempt_at": C.NONE, "last_error": C.NONE},
    "juridical_events": {**_ID_TS, "kind": C.NONE, "subject_person_id": C.PERSONAL,
                         "alleged_occurred_on": C.PERSONAL, "document_created_on": C.NONE,
                         "authority_recorded_on": C.NONE, "system_learned_on": C.NONE,
                         "independently_verified_on": C.NONE},
    "propositions": {**_ID_TS, "event_id": C.NONE, "predicate": C.NONE, "asserted_value": C.PERSONAL},
    "evidence_links": {**_ID_TS, "proposition_id": C.NONE, "document_id": C.NONE, "stance": C.NONE,
                       "locator": C.NONE},
    "parcel_versions": {**_ID_TS, "lineage_id": C.NONE, "valid_from": C.NONE, "valid_to": C.NONE},
    "parcel_version_parents": {"child_id": C.NONE, "parent_id": C.NONE, "transition_kind": C.NONE,
                               "effective_on": C.NONE},
    "survey_labels": {"id": C.NONE, "parcel_version_id": C.NONE, "survey_no": C.PERSONAL,
                      "hissa_no": C.PERSONAL, "valid_from": C.NONE, "valid_to": C.NONE},
    "interests": {**_ID_TS, "person_id": C.PERSONAL, "parcel_version_id": C.NONE,
                  "right_kind": C.SENSITIVE, "held_from": C.NONE, "held_to": C.NONE,
                  "basis_proposition_id": C.NONE},
    "audit_log": {"id": C.NONE, "occurred_at": C.NONE, "actor": C.PERSONAL, "action": C.NONE,
                  "object_type": C.NONE, "object_id": C.NONE, "case_id": C.NONE,
                  "correlation_id": C.NONE},
}
