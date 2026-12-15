# Architecture

## Layers and dependency direction

The new backend code lives in four packages under `backend/app/`:

| Package | Holds | May import |
|---|---|---|
| `app.domain` | pure types: event kinds, five-date record, evidence stance, parcel lineage types, interest, data classes, clock protocol | the standard library only |
| `app.application` | use-case orchestration and the ports (interfaces) later streams fill | `app.domain` |
| `app.infrastructure` | settings, JSON logging with redaction, audit-log writer, data classification, safe paths | `app.domain` |
| `app.interface` | HTTP boundary: correlation id middleware, stable error shape | `app.application`, `app.domain` |

Direction: interface -> application -> domain, and infrastructure -> domain. Domain depends on nothing, not even
SQLAlchemy or Pydantic. Interface never imports infrastructure; adapters are wired together at the composition
root (`app/main.py`), which is the only place allowed to see both sides.

Enforced in CI by import-linter (`backend/pyproject.toml`, four `forbidden` contracts) and `mypy --strict` on
`app/domain`.

Legacy modules (`app/models.py`, `casework.py`, `services.py`, `main.py` and the other flat files) predate the layers.
They are excluded from ruff in `pyproject.toml` and are moved into the layers stream by stream (plan and target layer per module: issue #23); each
move deletes its exclusion entry. They are not hidden: `app.domain` is forbidden from importing any of them.

## Invariants and why they exist

Source: `docs/HISSA_MASTER_RECORD_AND_PLAN.md`, Part I Section B.

1. Juridical events are the root objects (death, birth, marriage, adoption, partition, grant, transfer, will,
   court order, mutation, resurvey). Documents are evidence attached to a proposition about an event, never roots.
   An event can exist with no document, one document can support one proposition and contradict another.
   Why: the old document-and-fact ontology could not represent contradiction, and made the mid-case parcel split
   and unmutated earlier deaths unrepresentable. Tables: `juridical_events`, `propositions`, `evidence_links`.
2. Five separate dates per event: alleged occurrence, supporting-document creation, authority recording, system
   learning, independent verification. Each is its own nullable column and is never collapsed. Rule selection
   uses the alleged occurrence date only; limitation clocks run from the authority-record date.
   Why: which statute governs a death depends on when the person died, not when the paper was issued. One `date`
   field makes the date-keyed legal defects unimplementable.
3. A parcel is a node in a DAG of versions with parent links; split, merge, resurvey and renumber are transitions.
   A survey number is a label a version carried during an interval (`survey_labels`), never an identity, primary
   key or unique key. Why: resurvey renumbering silently breaks every system keyed on survey number. The database
   refuses cycles (trigger `parcel_edge_acyclic`).
4. An interest is a right in a specific parcel version. No `share` field and no `estate` object exists anywhere in
   the schema. Why: a share field invites a figure to be populated, and an estate implies a single pooled thing to
   divide. CI fails if either name appears (`backend/ci/check_schema_names.py`, plus a live-database test).
5. Evidence profile with nine dimensions, partially ordered (Stream B). Why: a chain of five tiers invents a
   winner between incomparable evidence.
6. Belnap four-valued state; CONTESTED is never collapsed (Stream B). Why: in a succession matter the
   disagreement between sources is the finding.
7. Propagation algebra: strength per proof path, contested flags as union over the causal cone, staleness
   propagates to dependents (Stream B). Why: a global minimum lets one weak unrelated statement degrade every
   conclusion.
8. Scoped suspends with machine-checkable resume predicates; four or five terminal exits (Stream D). Why: most of
   what the twelve-state machine treated as the end was waiting.
9. Jurisdiction router resolves (state, land class, personal law, tribal status, event date) to exactly one rule
   module; refuses on zero, on multiple, on intra-route conflict; no default to the HSA (Stream C). Why: a default
   silently gives a tribal claimant a Hindu-law answer. Only the `RouteRequest` shape and the `JurisdictionRouter`
   port exist here.
10. Six confirmation types by epistemic competence; legal characterisation cannot be confirmed by a lay interested
    party (Stream E). Why: families mislabel ancestral property and one-party reconciliation is not reconciliation.
11. Two output layers: the default pack has no share figure; a gated share needs a full precondition set
    (Stream F). Why: the default behaviour of the product must be the safe behaviour.
12. The six engineering corrections: per-path strength; null or boundary-spanning alleged date refuses; causal cone
    provably acyclic; appeal clock from the order date; notice-service check exists; intra-route conflict refuses
    (Streams B, C, D).

Streams B to F fill invariants 5 to 12. Stream A delivers the schema, ports and gates they build on.

## Personal data

Every column of every table carries a class in `app/infrastructure/data_classification.py`; a test fails if a
column is unclassified or the registry names a column that does not exist.

| Class | Meaning | Handling |
|---|---|---|
| none | no personal data | no restriction |
| personal | relates to an identifiable person or case | per-operator row security; not logged in free text |
| identifying | directly identifies a claimant (names, phone) | encrypted at rest (Fernet, `EncryptedString`); never logged |
| sensitive | gender, minority, family relation, consent status, right kind | as personal, plus never in URLs or analytics |

Row security: new case tables use the same `hissa_app` role and per-case policies as migration 0002.

## Audit log

`audit_log` is its own table, separate from all mutable domain data, with no foreign keys. Row-level triggers
refuse UPDATE and DELETE, a statement trigger refuses TRUNCATE, and `hissa_app` is granted SELECT and INSERT only.
Writes go through `SqlAuditLog.append` using the injected `Clock`. A table owner or superuser can still drop the
triggers; defence against that is operational (restricted database credentials), not in code.
The older `events` table (case state transitions with a hash chain and outbox) is unchanged and is a different thing.

## Deletion

Nothing in this stream deletes user data. When an endpoint only sets a flag it must say so and never present it
to a user as deletion.

## Configuration

`app/infrastructure/settings.py` reads the environment once, at application startup (`lifespan` in `main.py`).
Required, no defaults: `HISSA_ENV` (local, test, staging, production), `HISSA_DEBUG`, `DATABASE_URL`, `FIELD_KEY`.
`HISSA_DEBUG=true` is rejected unless `HISSA_ENV=local`. Only `HISSA_LOG_LEVEL` has a default (INFO), as it is not
security-relevant. Legacy modules still read `os.environ` directly (`config.py`, `crypto.py`, `security.py`,
integration modules); they are moved onto the settings object as each is migrated.

## Errors and logging

Unexpected exceptions return `{"error": {"code": "internal_error", "correlation_id": "..."}}`; the detail goes to
the JSON log against the same id. Existing handlers (`Refusal`, `HTTPException`) are unchanged. Every response
carries `X-Correlation-ID`. The log formatter redacts by key name (deny-list) and by value shape.
