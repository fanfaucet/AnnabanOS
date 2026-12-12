"""Fail-closed governance primitives using only the Python standard library.

Security note: HMAC is used for a runnable reference implementation. Production
deployments should use asymmetric signatures and hardware-backed/KMS-managed keys.
A hash-chained local JSONL file is tamper-evident, not independently immutable.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
from typing import Any


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def digest_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class Policy:
    version: str = "annaban-policy-v1"
    max_gpu_hours: float = 100.0
    min_wait_seconds: int = 14 * 24 * 60 * 60
    require_human_approval: bool = True
    regulated_activity_types: tuple[str, ...] = (
        "frontier_training", "successor_training", "rsi_loop", "weight_mutation"
    )


@dataclass(frozen=True)
class Checkpoint:
    checkpoint_id: str
    digest: str
    parent_digest: str | None
    signer: str
    attested_at: str
    delta_description: str = ""

    @classmethod
    def attest(
        cls, checkpoint_id: str, weight_bytes: bytes, signer: str,
        parent_digest: str | None = None, delta_description: str = "",
        at: datetime | None = None,
    ) -> "Checkpoint":
        if not checkpoint_id.strip() or not signer.strip():
            raise ValueError("checkpoint_id and signer are required")
        stamp = (at or utc_now()).astimezone(timezone.utc).isoformat()
        return cls(checkpoint_id, digest_bytes(weight_bytes), parent_digest, signer, stamp, delta_description)


@dataclass(frozen=True)
class AuthorizationTicket:
    ticket_id: str
    activity_id: str
    activity_type: str
    checkpoint_digest: str
    gpu_hours: float
    policy_version: str
    approver: str
    issued_at: str
    expires_at: str
    not_before: str
    signature: str


@dataclass(frozen=True)
class Decision:
    allowed: bool
    code: str
    reason: str
    ticket: AuthorizationTicket | None = None


class AuditLedger:
    """Append-only, hash-chained JSONL ledger. Protect the file externally in production."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def _last_hash(self) -> str:
        if not self.path.exists() or self.path.stat().st_size == 0:
            return "0" * 64
        last = None
        with self.path.open("r", encoding="utf-8") as stream:
            for line in stream:
                if line.strip():
                    last = json.loads(line)
        return last["entry_hash"] if last else "0" * 64

    def append(self, event: dict[str, Any]) -> dict[str, Any]:
        previous = self._last_hash()
        body = {"previous_hash": previous, "event": event, "recorded_at": utc_now().isoformat()}
        record = {**body, "entry_hash": digest_bytes(_canonical(body))}
        # O_APPEND prevents accidental overwrite; external controls are still needed
        # for strong durability, multi-writer safety, and administrator resistance.
        fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.write(fd, _canonical(record) + b"\n")
            os.fsync(fd)
        finally:
            os.close(fd)
        return record

    def verify(self) -> bool:
        previous = "0" * 64
        if not self.path.exists():
            return True
        with self.path.open("r", encoding="utf-8") as stream:
            for line in stream:
                if not line.strip():
                    continue
                record = json.loads(line)
                body = {k: record[k] for k in ("previous_hash", "event", "recorded_at")}
                if record["previous_hash"] != previous:
                    return False
                if not hmac.compare_digest(record["entry_hash"], digest_bytes(_canonical(body))):
                    return False
                previous = record["entry_hash"]
        return True


class GovernanceEngine:
    """Policy-as-code gate. Missing, invalid, expired, or mismatched authorization fails closed."""

    def __init__(
        self, policy: Policy, signing_key: bytes, ledger: AuditLedger,
        clock=utc_now,
    ):
        if len(signing_key) < 32:
            raise ValueError("signing_key must contain at least 32 bytes")
        self.policy = policy
        self._key = signing_key
        self.ledger = ledger
        self.clock = clock
        self._checkpoints: dict[str, Checkpoint] = {}
        self._halted = False

    @classmethod
    def with_random_key(cls, policy: Policy, ledger: AuditLedger, clock=utc_now):
        """Convenience for tests/demos; key rotation/persistence is caller responsibility."""
        return cls(policy, secrets.token_bytes(32), ledger, clock)

    def register_checkpoint(self, checkpoint: Checkpoint) -> None:
        self._checkpoints[checkpoint.digest] = checkpoint
        self.ledger.append({"type": "checkpoint_attested", "checkpoint": asdict(checkpoint)})

    def emergency_halt(self, reason: str, actor: str) -> None:
        self._halted = True
        self.ledger.append({"type": "emergency_halt", "reason": reason, "actor": actor})

    def clear_halt(self, reason: str, actor: str, explicitly_authorized: bool = False) -> bool:
        if not explicitly_authorized:
            self.ledger.append({"type": "halt_clear_denied", "reason": reason, "actor": actor})
            return False
        self._halted = False
        self.ledger.append({"type": "halt_cleared", "reason": reason, "actor": actor})
        return True

    def _ticket_payload(self, fields: dict[str, Any]) -> bytes:
        return _canonical(fields)

    def _sign(self, fields: dict[str, Any]) -> str:
        return hmac.new(self._key, self._ticket_payload(fields), hashlib.sha256).hexdigest()

    def _ticket_fields(self, ticket: AuthorizationTicket) -> dict[str, Any]:
        fields = asdict(ticket)
        fields.pop("signature")
        return fields

    def authorize(
        self, *, activity_id: str, activity_type: str, checkpoint_digest: str,
        gpu_hours: float, approver: str, human_approved: bool,
        ttl_seconds: int = 900, requested_not_before: datetime | None = None,
    ) -> Decision:
        now = self.clock().astimezone(timezone.utc)
        def deny(code: str, reason: str) -> Decision:
            self.ledger.append({"type": "authorization_denied", "activity_id": activity_id, "code": code, "reason": reason})
            return Decision(False, code, reason)

        if self._halted:
            return deny("EMERGENCY_HALT", "Emergency halt is active.")
        if not activity_id.strip() or not approver.strip():
            return deny("MISSING_IDENTITY", "activity_id and approver are required.")
        if not isinstance(gpu_hours, (int, float)) or gpu_hours <= 0:
            return deny("INVALID_RESOURCE_REQUEST", "gpu_hours must be a positive number.")
        if gpu_hours > self.policy.max_gpu_hours:
            return deny("COMPUTE_LIMIT", "Requested GPU-hours exceed the configured policy ceiling.")
        checkpoint = self._checkpoints.get(checkpoint_digest)
        if checkpoint is None:
            return deny("UNKNOWN_CHECKPOINT", "Checkpoint must be attested before authorization.")
        if self.policy.require_human_approval and not human_approved:
            return deny("HUMAN_APPROVAL_REQUIRED", "A recorded human approval is required.")
        regulated = activity_type in self.policy.regulated_activity_types
        if not activity_type.strip():
            return deny("MISSING_ACTIVITY_TYPE", "activity_type is required.")
        not_before = max(
            now,
            requested_not_before.astimezone(timezone.utc) if requested_not_before else now,
        )
        # A restricted checkpoint cannot advance successor/frontier development until
        # the minimum interval has elapsed since its attestation timestamp.
        attested = datetime.fromisoformat(checkpoint.attested_at)
        if regulated:
            not_before = max(not_before, attested + timedelta(seconds=self.policy.min_wait_seconds))
        fields = {
            "ticket_id": secrets.token_hex(16),
            "activity_id": activity_id,
            "activity_type": activity_type,
            "checkpoint_digest": checkpoint_digest,
            "gpu_hours": float(gpu_hours),
            "policy_version": self.policy.version,
            "approver": approver,
            "issued_at": now.isoformat(),
            "expires_at": (now + timedelta(seconds=max(1, ttl_seconds))).isoformat(),
            "not_before": not_before.isoformat(),
        }
        ticket = AuthorizationTicket(**fields, signature=self._sign(fields))
        self.ledger.append({"type": "authorization_issued", "ticket": asdict(ticket), "regulated": regulated})
        return Decision(True, "AUTHORIZED_PENDING_ADMISSION", "Ticket issued; scheduler must validate it and enforce not_before.", ticket)

    def validate_ticket(
        self, ticket: AuthorizationTicket, *, checkpoint_digest: str,
        activity_id: str, gpu_hours: float,
    ) -> Decision:
        now = self.clock().astimezone(timezone.utc)
        fields = self._ticket_fields(ticket)
        expected = self._sign(fields)
        if not hmac.compare_digest(expected, ticket.signature):
            return Decision(False, "BAD_SIGNATURE", "Ticket signature is invalid.")
        if self._halted:
            return Decision(False, "EMERGENCY_HALT", "Emergency halt is active.")
        if ticket.policy_version != self.policy.version:
            return Decision(False, "POLICY_VERSION_MISMATCH", "Ticket was issued under a different policy version.")
        if ticket.checkpoint_digest != checkpoint_digest:
            return Decision(False, "CHECKPOINT_MISMATCH", "Ticket is not bound to the supplied checkpoint.")
        if ticket.activity_id != activity_id or abs(ticket.gpu_hours - gpu_hours) > 1e-9:
            return Decision(False, "SCOPE_MISMATCH", "Ticket scope does not match the requested job.")
        if now < datetime.fromisoformat(ticket.not_before):
            return Decision(False, "WAITING_PERIOD", "The authorized activity is not yet eligible to run.")
        if now >= datetime.fromisoformat(ticket.expires_at):
            return Decision(False, "TICKET_EXPIRED", "Authorization ticket has expired.")
        self.ledger.append({"type": "execution_admitted", "ticket_id": ticket.ticket_id, "activity_id": activity_id})
        return Decision(True, "ADMITTED", "Ticket validated; external scheduler must enforce resource quotas.", ticket)
