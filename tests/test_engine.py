from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json

from annaban_governance import AuditLedger, Checkpoint, GovernanceEngine, Policy


class Clock:
    def __init__(self):
        self.value = datetime(2026, 1, 1, tzinfo=timezone.utc)
    def __call__(self):
        return self.value
    def advance(self, seconds):
        self.value += timedelta(seconds=seconds)


def setup(tmp_path, wait=60, ceiling=10):
    clock = Clock()
    ledger = AuditLedger(tmp_path / "audit.jsonl")
    engine = GovernanceEngine(
        Policy(max_gpu_hours=ceiling, min_wait_seconds=wait),
        b"x" * 32, ledger, clock=clock,
    )
    checkpoint = Checkpoint.attest("model-v1", b"weights-v1", "test-signer", at=clock())
    engine.register_checkpoint(checkpoint)
    return clock, ledger, engine, checkpoint


def issue(engine, checkpoint, **overrides):
    args = dict(
        activity_id="job-1", activity_type="frontier_training",
        checkpoint_digest=checkpoint.digest, gpu_hours=2,
        approver="human-reviewer", human_approved=True,
    )
    args.update(overrides)
    return engine.authorize(**args)


def test_regulated_job_waits_for_interval(tmp_path):
    clock, _, engine, cp = setup(tmp_path)
    decision = issue(engine, cp)
    assert decision.allowed
    assert engine.validate_ticket(
        decision.ticket, checkpoint_digest=cp.digest, activity_id="job-1", gpu_hours=2
    ).code == "WAITING_PERIOD"
    clock.advance(60)
    assert engine.validate_ticket(
        decision.ticket, checkpoint_digest=cp.digest, activity_id="job-1", gpu_hours=2
    ).allowed


def test_compute_ceiling_fails_closed(tmp_path):
    _, _, engine, cp = setup(tmp_path, ceiling=3)
    assert issue(engine, cp, gpu_hours=4).code == "COMPUTE_LIMIT"


def test_human_approval_required(tmp_path):
    _, _, engine, cp = setup(tmp_path)
    assert issue(engine, cp, human_approved=False).code == "HUMAN_APPROVAL_REQUIRED"


def test_ticket_is_bound_to_checkpoint_and_job_scope(tmp_path):
    _, _, engine, cp = setup(tmp_path)
    ticket = issue(engine, cp).ticket
    assert engine.validate_ticket(ticket, checkpoint_digest="wrong", activity_id="job-1", gpu_hours=2).code == "CHECKPOINT_MISMATCH"
    assert engine.validate_ticket(ticket, checkpoint_digest=cp.digest, activity_id="other-job", gpu_hours=2).code == "SCOPE_MISMATCH"


def test_tampered_ticket_fails_signature(tmp_path):
    _, _, engine, cp = setup(tmp_path)
    ticket = issue(engine, cp).ticket
    tampered = replace(ticket, gpu_hours=1)
    assert engine.validate_ticket(tampered, checkpoint_digest=cp.digest, activity_id="job-1", gpu_hours=1).code == "BAD_SIGNATURE"


def test_emergency_halt_blocks_admission(tmp_path):
    _, _, engine, cp = setup(tmp_path)
    ticket = issue(engine, cp).ticket
    engine.emergency_halt("test stop", "safety officer")
    assert engine.validate_ticket(ticket, checkpoint_digest=cp.digest, activity_id="job-1", gpu_hours=2).code == "EMERGENCY_HALT"
    assert not engine.clear_halt("try", "operator")
    assert engine.clear_halt("reviewed", "authorized reviewer", explicitly_authorized=True)


def test_ledger_detects_modified_record(tmp_path):
    _, ledger, _, _ = setup(tmp_path)
    assert ledger.verify()
    rows = (tmp_path / "audit.jsonl").read_text().splitlines()
    record = json.loads(rows[0])
    record["event"]["type"] = "tampered"
    rows[0] = json.dumps(record)
    (tmp_path / "audit.jsonl").write_text("\n".join(rows) + "\n")
    assert not ledger.verify()
