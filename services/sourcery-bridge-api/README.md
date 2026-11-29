# Sourcery Bridge API — Annaban-governed staging and telemetry

**Status: implementation scaffold; not deployed; outbound transport disabled.**

This service stages communication packages, records local telemetry, and provides a generic signed-webhook verification seam. It does not contact Sourcery, send email, prove a person read a message, or claim an external review.

## Safety boundaries

- The default transport is `NoOpTransport`; no outbound email adapter is implemented.
- `TRANSPORT_ENABLED` alone cannot enable sending. A real adapter, provider-specific contract, credentials, and an explicit authorization design are still required.
- The generic webhook signature format in this scaffold is **not a claim that Postmark, Resend, or SendGrid use this exact format**. Implement and test the selected provider's official signature verification contract before accepting production events.
- The default store is in-memory and is unsuitable for production durability, multi-worker deployment, or forensic retention.
- `POST /telemetry/event` is an internal endpoint and requires `ANNABAN_INTERNAL_API_KEY`.
- Human approval is a separate endpoint and is not equivalent to permission to transmit.
- No message bodies are written to telemetry records. The staging response returns the submitted message to the authorized caller, and only a hash is retained in the store.

## Run locally

Python 3.12+ is recommended.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[test]'
cp .env.example .env
uvicorn app.main:app --reload
pytest -q
```

On Windows, activate the virtual environment with `.venv\\Scripts\\activate`.

OpenAPI docs: `/docs`.

## Lifecycle

`prepared → approved` is implemented. Dispatch and provider integration are deliberately not implemented in this scaffold. External events cannot create packages or advance a package unless a matching package exists. A production implementation must also bind provider message IDs to a verified dispatch record and persist event deduplication transactionally.

## Required before production

1. Choose a provider and implement its official API and webhook verification contracts.
2. Replace the in-memory store with a transactional database and durable append-only audit records.
3. Add authentication, authorization, rate limits, secret rotation, and deployment hardening.
4. Implement provider-message binding, transactional deduplication, event ordering, and strict transition validation.
5. Test against provider-supplied webhook fixtures and a live test event.
6. Verify sender-domain SPF, DKIM, and DMARC alignment.
7. Verify the intended recipient address and obtain human approval for the exact message before dispatch.
8. Run tests, dependency and security scans, and a deployment review.

## Evidence labels

- `local_annaban`: generated locally by this service.
- `local_operator`: human approval action recorded by the service.
- `external_webhook_signed`: webhook passed this service's configured generic HMAC verifier; it does not independently prove provider authenticity unless the provider contract matches this verifier.
