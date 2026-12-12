# AnnabanAI Governance Reference

A small Python reference implementation of the conceptual governance blueprint: **Intelligence proposes; Governance authorizes; Infrastructure enforces; Trust verifies; humans retain final authority.**

See [the engineering notes](docs/annabanai-governance-reference.md) for setup, scope, limitations, and integration boundaries.

## Run tests

```bash
python -m pytest tests/test_engine.py
```

**Status:** Conceptual reference only. It does not enforce cloud quotas or stop running workloads without integration into a scheduler/control plane. It is not a certified safety or compliance system.
