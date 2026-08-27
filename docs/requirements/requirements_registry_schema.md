# Requirements Registry Schema

The current registry is UTF-8 without BOM and includes requirements from PRD, SRD, UI/UX Baseline, Build Plan acceptance identifiers, and Terminology Migration invariants.

Columns:
- requirement_id: unique normative identifier.
- source_document: authoritative current-baseline source/version.
- requirement_text: current normative text.
- verification_method: expected verification approach.
- acceptance_gate: milestone/gate where evidence is required.
- implementing_module: intended implementation ownership; refined during M6.5 code work.
- test_identifier: deterministic placeholder now; replaced with concrete test IDs before M7.
- supersedes: exact history key of a materially replaced prior-baseline definition, when applicable.
- status: lifecycle of the current-baseline row. Current authoritative definitions are ACTIVE.

Retired definitions are preserved in `requirements_history.csv` with status `RETIRED` and a `superseded_by` pointer. This keeps the authoritative registry unique by requirement ID while making replaced definitions discoverable for traceability.
