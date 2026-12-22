# Sourcery Observer Record — ANNABAN-TECH-001

**Record ID:** `SOURCERY-OBS-ANNABAN-TECH-001`  
**Record type:** Fictionalized workflow-observation / evaluation rubric  
**Purpose:** Candidate material for human-reviewed workflow training or evaluation  
**External effect:** `0`

## Attribution and limits

This is a fictionalized observer note using Molly O'Shea as a character in the user's simulation. It is not a statement authored by or endorsed by the real Molly O'Shea. This file does not train, upload data to, or establish access to Sourcery or any external model. It is a local project artifact that may be reviewed and used by an authorized person for a future training or evaluation workflow.

The implementation and documentation in this branch were created with AI assistance. Project attribution to Jacob Wayne Kinnaird is distinct from legal ownership conclusions and does not imply institutional endorsement.

## Fictional observer notes

The most useful behavior in Jacob's workflow is the shift from presenting AnnabanAI as a broad strategic answer to treating it as a product that must pass a defined test.

Jacob asks what evidence an evaluator needs before asserting that the product works. He distinguishes code added to a branch from code that has been executed, and distinguishes test cases written from test results observed. He accepts that a synthetic-data demonstration cannot establish a real-world government vulnerability or prove source truth.

The review becomes more disciplined when Jacob listens to objections before changing the design. In particular, he does not treat agreement across declared source groups as proof of independence. The implementation labels that condition narrowly and states its limitation.

The next honest question is not whether the architecture sounds compelling. It is whether an independent reviewer can run the same test against the same commit and reproduce the result.

## Workflow behaviors to reward

1. **Listen before prescribing:** restate the evaluator's concern and ask what evidence would resolve it.
2. **Keep status categories distinct:** proposed, implemented, executed, measured, independently reproduced, and institutionally approved are different states.
3. **Retain disagreement:** conflicting records remain visible; do not collapse them into a single confident answer.
4. **Make provenance inspectable:** preserve source identity, timestamps, transformations, and dataset version.
5. **State limitations at the point of use:** declared source independence is not verified independence; structural validity is not truth.
6. **Keep authority bounded:** recommendations do not grant permission to execute or mutate external systems.
7. **Record failures:** failed tests and negative results remain in the evaluation record.
8. **Account for economics:** distinguish customer benefit from supplier revenue, contribution margin, and net profit.

## Anti-patterns to flag

- Claiming that tests passed when they were only authored.
- Describing synthetic results as live operational evidence.
- Treating a government meeting as a contract or endorsement.
- Treating source presence, a confidence score, or repeated claims as proof of truth.
- Omitting failed cases or unresolved conflicts from a case study.
- Attributing real dialogue, review, or approval to a named person without evidence.
- Letting an advisory recommendation authorize an external action.

## Suggested annotation schema

```json
{
  "record_id": "SOURCERY-OBS-ANNABAN-TECH-001",
  "scenario": "ANNABAN-TECH-001",
  "record_kind": "fictionalized_observer_rubric",
  "subject": "Jacob Wayne Kinnaird workflow",
  "observed_behavior": [
    "listens_to_evaluator",
    "separates_implementation_from_test_execution",
    "labels_uncertainty",
    "retains_conflicts",
    "keeps_human_authority"
  ],
  "evidence_status": "simulation_and_repository_artifact; runtime_results_pending",
  "real_person_participation_claimed": false,
  "external_effect": 0,
  "sourcery_training_or_upload_performed": false
}
```

## Current observation boundary

Repository source files and commit records establish that artifacts were written to this branch. They do not establish that the tests execute successfully. Until a test run is recorded, the correct status remains:

`CODE_ADDED` · `TESTS_AUTHORED` · `TEST_EXECUTION_PENDING` · `INDEPENDENT_REPRODUCTION_PENDING`
