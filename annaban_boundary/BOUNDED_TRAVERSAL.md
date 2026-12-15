# Bounded Traversal and Explicit Policy Gates

**Status:** Proposed implementation scaffold; not independently verified or deployed.

## Preserved invariants

- **One-way data diode:** `InboundRecord` is a data-only, read-only envelope. This Python module does not implement a physical or network-enforced diode. Production deployments must enforce one-way transport and prohibit reverse command paths at the infrastructure boundary.
- **Immutable accepted state:** `AcceptedState` returns a new revision for a transition. It never mutates the existing snapshot. A transition requires an expected revision and explicit human-authorization input.
- **Human control:** Passing a policy gate is not human authorization. The helper does not execute external actions.
- **Fail closed:** Missing operation permission, a disallowed start node, revision conflict, or absent human authorization blocks the affected operation.
- **Evidence integrity:** Test results from this scaffold are not proof of sandbox success, deployment, or independent verification.

## Controls

`TraversalLimits` bounds depth, visited nodes, and examined edges. `PolicyGate` requires an explicit policy version, operation allow-list, and node allow-list. `bounded_traverse` returns an auditable result containing visited nodes, denied nodes, edge count, truncation status, policy version, and reason.

If traversal reaches a configured bound or finds disallowed nodes, it returns `review_required`, not an unconditional success.

## Known limits

- Graph nodes are represented as strings; production systems should use canonical identifiers.
- `AcceptedState` is shallowly immutable. Nested mutable values must be normalized or deeply frozen before acceptance.
- Human authorization is represented as a boolean parameter for this scaffold. Production authorization must validate a trusted, attributable approval record; caller-supplied booleans are not a security credential.
- The inbound envelope documents the data-only contract but cannot prove that surrounding infrastructure has no reverse channel.
- The module is advisory-only and performs no network I/O, external mutations, or command execution.

## Verification

Run:

```bash
python -m pytest tests/test_boundary_controls.py
```

Record the exact commit, environment, command, raw output, and independent reviewer before labeling results independently verified.
