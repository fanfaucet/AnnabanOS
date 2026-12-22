# AetherOS Glass Box Review — AnnabanOS

> **Review type:** Static, artifact-based engineering review using the AetherOS Glass Box / FDIR-inspired review model.  
> **Prepared for:** Jacob Wayne Kinnaird  
> **Review date:** 2026-11-28  
> **Repository:** https://github.com/fanfaucet/AnnabanOS  
> **Branch reviewed:** `docs/maritime-readiness-audit-2026-11-28`  
> **Execution mode:** READ_ONLY  
> **External effect:** 0  
> **Deployment authority:** NONE  
> **Live telemetry:** NOT OBSERVED  
> **Review status:** Preliminary findings; not an independent security certification.

## 1. Executive disposition

**Disposition: HOLD for production use; continue bounded development and code review.**

The reviewed branch contains a useful read-only geometry primitive and a separate internal event API scaffold. The inspected API explicitly has no actuation endpoint, forces `actuation_authority: NONE` in its event schema/output, and documents that it does not call external model providers. The geometry module performs coordinate validation and spherical great-circle distance calculations.

Those are positive design signals, but they do not establish a production-ready maritime system. AIS/weather ingestion, vessel-state modeling, ETA, navigable route planning, route whitelist enforcement, and maritime-specific freshness/conflict handling were not located in the reviewed artifacts. No live vessel telemetry was ingested, no physical system was contacted, and no deployment was attempted.

The strongest current AetherOS signals are:
- **GREEN — declared advisory boundary:** no actuation route in the inspected internal API; event authority is constrained to `NONE`.
- **AMBER — integrity model:** hash-linked SQLite event records and chain-check code exist, but the design has no independent external checkpoint in the inspected runtime; a privileged operator can rewrite or truncate the database.
- **AMBER — provenance:** event source labels exist, but they are not proof of source authenticity and the schema does not require a source URL, receipt digest, observed-at timestamp, or independent verifier.
- **AMBER — reproducibility:** tests and a CI workflow are present on the review branch, but a completed passing remote CI run was not observed.
- **RED — operational maritime readiness:** no integrated, data-backed maritime path or evidence of navigational validation was established.

These are static review classifications derived from source artifacts, not signals from live AetherOS telemetry.

## 2. Review boundaries and method

This review applies the following AetherOS principles:
- AI is advisory-only; humans retain final authorization.
- Read-only review must not mutate operational state.
- Capability and authority are separate.
- Requested shutdown and physically verified safe state are separate claims.
- Every material result needs provenance, time, version, and evidence.
- Hashes support byte-integrity checks relative to a reference; they do not prove truth, identity, authorship, or physical state.
- Unavailable, stale, contradictory, or untrusted inputs must produce explicit degraded/unknown states rather than confident recommendations.
- Status progression is evidence-gated: Proposed → Implemented → Tested → Independently reviewed. Endorsement and partnership are separate categories.

Evidence inspected:
- `internal_api/app.py`
- `internal_api/README.md`
- `tests/test_internal_api.py`
- `annaban_boundary/README.md`
- `tests/test_annaban_boundary.py`
- `maritime_advisory/geometry.py`
- `tests/test_maritime_geometry.py`
- `.github/workflows/maritime-geometry-tests.yml`
- `docs/reviews/2026-11-28-maritime-readiness-audit.md`

This was a static code/document review. It did not execute the remote branch, observe live CI, perform penetration testing, inspect production infrastructure, or establish independent external verification.

## 3. AetherOS signal register

| Signal ID | Observation | Severity | Evidence / limitation | Required action |
|---|---|---|---|---|
| AX-01 | Internal event API declares no actuation endpoint and fixes event authority to `NONE`. | GREEN / scoped | `internal_api/app.py`, `tests/test_internal_api.py`. A route test does not prove absence of all command paths elsewhere or outbound network access. | Preserve this boundary; add whole-application route inventory and deployment egress tests before integration. |
| AX-02 | Event hash chain is recomputed by `/internal/v1/audit/chain-check`. | AMBER | `internal_api/app.py`. SQLite storage is mutable; no independent checkpoint or signed root is implemented in the inspected code. | Add externally controlled signed checkpoints and tests for deletion, truncation, rewrite, and restore. |
| AX-03 | Canonicalization is Python JSON with sorted keys and compact separators. | AMBER | `_canonical()` uses `json.dumps(sort_keys=True, separators=(",", ":"), ensure_ascii=False)`. This is not a demonstrated RFC 8785 JCS implementation. | Either implement/test RFC 8785 JCS or explicitly version and constrain the current encoding; add cross-language test vectors. |
| AX-04 | Event digest includes `created_at` and event body, but not the database sequence number as a signed/hash-bound field. | AMBER | `_digest({"created_at": created_at, **body})`; sequence is assigned after insertion. | Include sequence in the canonical hashed envelope or explain and test why the database ordering plus chain is sufficient. |
| AX-05 | Chain validation catches changed payloads and broken predecessor links in inspected tests. | AMBER | Existing test mutates a stored event. Tail deletion/truncation and full database replacement are not shown as tested; without an external checkpoint, a truncated chain can validate as internally consistent. | Add tail-deletion, middle-deletion, sequence rewrite, full-chain rewrite, and checkpoint mismatch tests. |
| AX-06 | Source labels include `synthetic`, `user_supplied`, and `external_receipt`. | AMBER | These are caller-supplied enum values; no receipt verifier or required source metadata is established by the schema. | Require source ID/URL, observed-at and received-at timestamps, raw receipt digest, parser/schema version, and verification status. Treat “external_receipt” as a claim until verified. |
| AX-07 | Event model defaults `simulation=True`, but permits caller-supplied `simulation=False`. | AMBER | The inspected model does not enforce consistency between simulation flag, source status, and acknowledgment status. | Add cross-field validation and tests so synthetic content cannot be represented as externally observed merely by changing a flag. |
| AX-08 | Shared bearer token protects the internal API. | AMBER | README advises loopback/private network, TLS, secret management, and no public exposure. A shared bearer secret provides no per-operator attribution. | Keep loopback for development; before remote deployment add identity-aware access, rotation, rate/body limits, audit of auth failures, and secret-handling tests. |
| AX-09 | API request body/payload size is not visibly bounded in the event schema. | AMBER | `payload: dict` allows nested content; no explicit payload-size or nesting cap is visible in inspected code. | Add request-size limits and payload bounds; test oversized and deeply nested requests. |
| AX-10 | Geometry function validates coordinate bounds and non-finite numeric values. | GREEN / primitive only | `maritime_advisory/geometry.py`; unit test source exists. No remote CI pass was observed. | Confirm the exact branch CI run; add typing/serialization tests if the function becomes API-facing. |
| AX-11 | The geometry calculation is a spherical distance, not navigable maritime routing. | RED for any stronger claim | Module docstring explicitly excludes route, current, weather, restricted-water, and vessel constraints. | Keep output labeled as great-circle distance; do not use it as a safe route or ETA without additional validated components. |
| AX-12 | Maritime telemetry quality and freshness behavior are not implemented in the inspected vertical slice. | RED / missing capability | No AIS/weather adapters, vessel-state model, stale-data policy, or conflict resolver located in reviewed artifacts. | Add provider adapters with timestamps, quality flags, freshness bounds, conflict rules, and explicit unknown/degraded output. |
| AX-13 | Remote CI execution status is not confirmed. | AMBER | Workflow and test files exist, but no completed successful run was observed during this review. | Obtain CI run URL, commit SHA, result, and logs; do not label Tested until verified. |

## 4. Critical integrity issue: hash chain versus tamper evidence

The current chain-check is useful for detecting some internal inconsistencies. It is not an independent proof that no records were removed or rewritten.

If the last event is deleted and no external party retained the expected chain head, the remaining records may still form a valid chain. Similarly, a privileged host operator who can rewrite the SQLite file and recompute every digest can produce a self-consistent replacement chain. The repository README acknowledges the broader limitation, but the reviewed test suite should exercise truncation and checkpoint comparison explicitly.

**AetherOS requirement:** distinguish:
1. chain consistency within the currently stored database;
2. agreement with an independently retained signed checkpoint;
3. verified provenance of the event source;
4. factual truth of the event content.

These are four different claims and should never collapse into a single `valid=true` field.

## 5. Required safety and fault-injection tests

Before the event API is used as a governance or maritime safety boundary, add tests for:

1. **No mutation on denial:** denied actions leave protected state unchanged.
2. **Audit failure:** a failed audit write is surfaced distinctly; no protected mutation is committed if the design promises audit-before-commit.
3. **Tail truncation:** deletion of the final row is detected when compared against an external checkpoint.
4. **Middle deletion and reorder:** earliest invalid sequence is reported.
5. **Full-chain rewrite:** external checkpoint signature/root mismatch is detected.
6. **Timestamp tampering:** changes to creation/source timestamps invalidate the digest.
7. **Cross-language canonicalization:** independent implementations produce the same canonical bytes and digest.
8. **Replay/concurrency:** duplicate event IDs, concurrent appends, stale predecessor hashes, and retries behave deterministically.
9. **Provenance mismatch:** synthetic payload marked as external receipt is rejected or marked review-required.
10. **Resource exhaustion:** oversized/deeply nested payloads are rejected within documented bounds.
11. **Credential failures:** missing, invalid, expired/rotated credentials and repeated failures are logged without leaking secrets.
12. **No egress / no actuation:** deployment configuration has no vessel command credentials or actuator network route; a code-level 404 alone is insufficient.
13. **Stale/conflicting telemetry:** once AIS/weather adapters exist, stale, out-of-order, contradictory, and unavailable data reduce confidence or yield UNKNOWN.
14. **Proof of shut-off:** if any future component controls a process, a shutdown request is not considered success until an independent safe-state signal is observed. This does not apply to the current geometry-only function.

## 6. Status table

| Item | Status justified by inspected evidence |
|---|---|
| Internal event API source exists | Implemented artifact |
| Auth, append/read, duplicate-ID and tamper tests exist | Test code exists; execution status unverified |
| No `/internal/v1/actuate` route in the inspected API | Supported for that API only |
| Hash-linked event records | Implemented artifact; no independent immutability guarantee |
| RFC 8785 canonicalization | Not established |
| Signed external checkpoint | Not located |
| Maritime great-circle distance helper | Implemented on review branch |
| Maritime geometry tests | Test code exists; remote CI result unverified |
| AIS/weather ingestion | Not located |
| ETA and navigable route assessment | Not located |
| Maritime safe-state proof / actuator isolation | Not applicable to current geometry-only slice; not established for a deployed maritime system |
| Production readiness | Not established |
| Independent AetherOS verification | Not performed; this is a static review using AetherOS criteria |

## 7. Gate decision

**Current gate: CONTINUE IN SANDBOX; DO NOT CLAIM PRODUCTION READINESS.**

Permitted next actions:
- inspect and revise code;
- add deterministic tests and CI;
- implement read-only, timestamped input adapters;
- generate synthetic fixtures clearly labeled as synthetic;
- conduct a human-reviewed pilot in a non-operational environment.

Not justified by current evidence:
- autonomous or remote vessel commands;
- operational route safety claims;
- live-feed claims without recorded provider receipts;
- claims that the audit log is immutable;
- claims that the project is independently verified or production-ready.

The next review should use a pinned commit and include the actual CI run, test logs, a threat model, and explicit pass/fail criteria. Until then, the disposition remains HOLD for production use.
