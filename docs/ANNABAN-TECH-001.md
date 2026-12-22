# ANNABAN-TECH-001 — Technical Capability Brief

**Product:** AnnabanAI / AnnabanOS  
**Document status:** Draft for technical evaluation  
**Implementation status:** A deterministic synthetic-data reconciliation scaffold has been added in `annabanos/evidence_reconciliation.py`. Tests have been authored but must run in CI or a local checkout before they can be reported as passing.  
**Scope:** Advisory-only; no external system connection or operational mutation.

## 1. Product objective

AnnabanAI is proposed as a human-governed information coordination system that helps authorized users compare records from approved sources, identify contradictions and data-quality problems, and produce traceable review packages. Source presence does not establish truth. A model's confidence score does not independently establish truth either.

## 2. Current implementation versus intended capabilities

### Implemented in this branch (source inspection only; execution not yet verified)

- Immutable `Observation` data structure.
- ISO-8601 timezone-aware timestamp parsing.
- Required-field and JSON-serializability checks.
- Stale, future-dated, and invalid chronology quality flags.
- Conflict detection by subject and fact key, retaining conflicting observations.
- Corroboration label only when values agree across distinct *declared* independence groups.
- Stable SHA-256 digest for normalized, deterministically ordered output.
- Advisory-only review package with no external mutation authorization.
- Synthetic unit tests in `tests/test_evidence_reconciliation.py`.

### Not established

- Independent truth verification or source authenticity.
- Proof that declared independence groups are genuinely independent.
- Production authentication, authorization, encryption, or secure storage.
- Integration with a government, NASA, SpaceX, classified, or live operational data source.
- Operational effectiveness, customer adoption, or procurement approval.
- Passing test results until the tests are actually executed.

## 3. Data flow

Approved/synthetic observations  
→ Required-field and timestamp checks  
→ Provenance and quality flags  
→ Group by subject and fact key  
→ Preserve conflicts and label declared cross-group agreement  
→ Deterministic review package  
→ Human inspection and decision

The module is a pure transformation over supplied observations. It does not make network calls, write a ledger, execute commands, or mutate an external system.

## 4. Evidence-state definitions

| State | Meaning in this prototype |
|---|---|
| `OBSERVED` | Required metadata is structurally valid; the record is not thereby proven true. |
| `CORROBORATED` | Matching values occur across at least two declared independence groups; independence itself is not proven by this module. |
| `DISPUTED` | Eligible observations for the same subject/fact key contain conflicting values; all such observations are retained. |
| `UNVERIFIED` | Required provenance or time metadata is missing/invalid, or the value cannot be represented as JSON. |
| `REJECTED` | Reserved for a future explicit human review decision; this prototype does not automatically assign it. |

Staleness is a separate quality flag. A stale record is not automatically false.

## 5. Acceptance criteria and tests

Run:

```bash
python -m unittest discover -s tests -p 'test_evidence_reconciliation.py'
```

The synthetic tests cover conflict retention, cross-group agreement, same-group non-corroboration, stale data, missing provenance, timezone-less timestamps, deterministic output, and advisory-only boundaries.

Before treating the prototype as validated, execute the tests and record the exact command, environment, commit SHA, exit status, and test count. An independent reviewer should reproduce the result from the same commit.

## 6. Security and authority boundary

- Use synthetic or expressly authorized data only.
- Keep jurisdiction and visibility metadata attached to observations.
- Do not introduce a command endpoint or automatic external action.
- Do not silently resolve conflicting sources.
- Treat evidence labels as workflow statuses, not universal truth scores.
- Any future production integration requires security review, access control, retention policy, and human approval design.

## 7. Evaluation metrics

Measure baseline and prototype using a fixed, versioned synthetic dataset:

- Review time, including human adjudication time.
- Conflict detection precision and recall against labeled fixtures.
- Rate of stale or invalid records correctly flagged.
- Provenance completeness.
- Reproducibility across independent reruns.
- False positive and missed-conflict rates.
- Reviewer ability to trace each output to its source.
- Full cost of implementation, support, security review, and evaluation.

Do not claim a percentage improvement until the benchmark is run and the results are independently checked.

## 8. Attribution and status

Project attribution: AnnabanAI / AnnabanOS work associated with Jacob Wayne Kinnaird, with AI-assisted drafting and implementation contributions kept distinct from legal ownership determinations. This record is a technical draft, not a legal ownership opinion.

**Disposition:** `SYNTHETIC_RECONCILIATION_SCAFFOLD_ADDED` · `TEST_EXECUTION_PENDING` · `INDEPENDENT_REVIEW_PENDING` · `EXTERNAL_EFFECT_0`
