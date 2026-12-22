# AnnabanAI Governance Reference (Conceptual)

**Attribution:** Conceptual framework associated with Jacob Wayne Kinnaird.  
**Status:** Reference implementation only; not production-certified, independently audited, legally approved, or evidence of deployment by any organization.

## Implemented primitives

- Fail-closed policy checks for activity identity, human approval, compute ceiling, checkpoint registration, policy version, ticket scope, expiration, and emergency halt.
- SHA-256 checkpoint digest and parent-digest metadata.
- Signed, short-lived authorization tickets using HMAC-SHA-256.
- Configurable waiting interval for activity types classified as regulated.
- Append-only JSONL audit events with a SHA-256 hash chain and verification routine.
- Tests for waiting periods, quota denial, missing approval, scope mismatch, ticket tampering, emergency halt, and audit tampering.

## Run locally

```bash
python -m pytest tests/test_engine.py
```

## Important integration boundaries

This package issues and validates authorization decisions; it does not itself provision cloud compute, stop a running GPU workload, enforce network isolation, or establish that all resource consumption is observed. A scheduler or cloud control plane must call validation immediately before execution and independently enforce quotas and revocation.

The HMAC key must be kept outside source control and protected by a secrets manager in real deployments. The example's random-key convenience method is intended for demos/tests; restarting with a new key invalidates outstanding tickets. Production should use managed asymmetric signing, trusted timestamps, key rotation, multi-writer-safe durable logging, and independently controlled log storage.

The local hash chain is tamper-evident but is not immutable against an administrator who can rewrite the entire file and recompute hashes. Anchor signed checkpoints of the log to an independently administered system.

## Policy semantics

The waiting period applies to regulated activity types using the attested checkpoint, measured from checkpoint attestation. This is a demonstrator policy, not a statement of any bill's legal requirements. Statutory scope, exemptions, timing rules, model definitions, and enforcement procedures require jurisdiction-specific legal interpretation.

An automated RSI classifier should be treated as a risk signal, not as the final authority. Ambiguous classifications should route to authorized human review. Human approval in this reference is a boolean input; production systems must authenticate the approver and retain verifiable approval evidence.

## Provenance

The code is a conceptual engineering response to user-supplied text of Rebecca Bellan's TechCrunch article dated 12 December 2026. It does not independently verify the article's claims, assert any bill is enacted, or imply partnership or adoption by TechCrunch, Encode, Anthropic, OpenAI, or any government.
