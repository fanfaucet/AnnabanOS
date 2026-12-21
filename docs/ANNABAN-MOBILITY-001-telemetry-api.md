# ANNABAN-MOBILITY-001 Telemetry Bridge

Status: Proposed implementation committed to feature branch; runtime verification pending.
Mode: Advisory-only. These endpoints do not execute bookings, applications, offer acceptance, payments, or relocation actions.

## Data flow

Source systems / offer observations
  -> POST /telemetry/v1/ingest
  -> SQLite event ledger (sequence + SHA-256 digest)
  -> GET /telemetry/v1/events?after_sequence=<cursor>
  -> Mobility evaluator / dashboards / audit consumers

The ingress side records observations from upstream sources. The egress side exposes a stable sequence cursor and event-detail endpoint so consumers can poll, replay, and reconcile telemetry. Both sides use the same bearer-token boundary in this initial implementation.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | /telemetry/v1/health | Authenticated health/configuration check |
| POST | /telemetry/v1/ingest | Validate and append one source observation |
| GET | /telemetry/v1/events | Poll ordered events with after_sequence and limit |
| GET | /telemetry/v1/events/{event_id} | Retrieve one event for reconciliation |

## Configuration

- ANNABAN_TELEMETRY_TOKEN: required bearer token. If absent, the API returns 503 rather than exposing an unauthenticated endpoint.
- ANNABAN_TELEMETRY_DB: SQLite file path; defaults to annaban_telemetry.sqlite3.
- Do not commit real tokens. Use TLS and a secret manager when deployed beyond local development.

## Contract invariants

- Unknown fields are rejected.
- observed_at must include a timezone.
- Duplicate event IDs return HTTP 409.
- Missing or invalid bearer tokens do not access telemetry.
- actuation_authority must remain NONE.
- Ingesting data does not authorize an application, acceptance, booking, payment, or other consequential change.
- Each record has a SHA-256 digest for consistency checking; this is not a signed provenance proof or a tamper-evident chain.
- evidence_status=VERIFIED is a source claim, not a verification performed by this bridge. Downstream evaluators must independently validate evidence references before treating a claim as verified.
- Unknown values must remain unknown, not be converted to zero or free.

## Acceptance tests

tests/test_telemetry_bridge.py covers ingress-to-egress round trip, authentication, duplicate IDs, rejection of unknown fields, advisory-only enforcement, timezone validation, and cursor pagination. Tests are authored but have not been executed in this environment.