from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
from typing import Any


@dataclass
class TelemetryRecord:
    record_id: str
    provenance: str
    source_id: str | None = None
    value: float | int | None = None
    unit: str | None = None
    expected_unit: str | None = None
    event_ts: float | None = None
    processed_ts: float | None = None
    parent_ids: list[str] = field(default_factory=list)
    claims_external_verification: bool = False


@dataclass
class EvaluationResult:
    record_id: str
    disposition: str
    findings: list[str] = field(default_factory=list)


def evaluate_record(record: TelemetryRecord, known_dispositions: dict[str, str]) -> EvaluationResult:
    findings: list[str] = []
    disposition = "ACCEPTED"

    def finding(message: str, status: str = "FLAG · REVIEW REQUIRED") -> None:
        nonlocal disposition
        findings.append(message)
        severity = {
            "REJECT · CIRCULAR LINEAGE": 500,
            "REJECT · INVALID PARENT LINEAGE": 400,
            "REJECT · LINEAGE BROKEN": 300,
            "REJECT · UNSUPPORTED CLAIM": 250,
            "FLAG · REVIEW REQUIRED": 100,
            "ACCEPTED": 0,
        }
        if severity.get(status, 100) > severity.get(disposition, 0):
            disposition = status

    if not record.record_id.strip():
        finding("record_id must not be blank", "REJECT · UNSUPPORTED CLAIM")
    if record.provenance not in {"measured", "calculated", "simulated", "imported"}:
        finding(f"unsupported provenance: {record.provenance!r}", "REJECT · UNSUPPORTED CLAIM")
    if record.unit and record.expected_unit and record.unit != record.expected_unit:
        finding(f"unit mismatch: received {record.unit!r}, expected {record.expected_unit!r}")
    if record.event_ts is not None and record.processed_ts is not None:
        if record.processed_ts < record.event_ts:
            finding("processed_ts precedes event_ts")
    if record.claims_external_verification:
        finding("external verification is claimed but not evidenced by this record",
                "REJECT · UNSUPPORTED CLAIM")

    for parent_id in record.parent_ids:
        if parent_id == record.record_id:
            finding("record references itself as a parent", "REJECT · CIRCULAR LINEAGE")
        elif parent_id not in known_dispositions:
            finding(f"parent record not available earlier in batch: {parent_id}",
                    "REJECT · LINEAGE BROKEN")
        else:
            parent_disposition = known_dispositions[parent_id]
            if parent_disposition.startswith("REJECT"):
                finding(f"parent {parent_id} has rejected disposition: {parent_disposition}",
                        "REJECT · INVALID PARENT LINEAGE")
            elif parent_disposition.startswith("FLAG"):
                finding(f"parent {parent_id} requires review", "FLAG · REVIEW REQUIRED")

    return EvaluationResult(record.record_id, disposition, findings)


def evaluate_batch(records: list[TelemetryRecord]) -> tuple[list[TelemetryRecord], dict[str, str], dict[str, EvaluationResult]]:
    seen: set[str] = set()
    dispositions: dict[str, str] = {}
    results: dict[str, EvaluationResult] = {}
    for record in records:
        if record.record_id in seen:
            raise ValueError(f"duplicate record_id: {record.record_id}")
        seen.add(record.record_id)
        result = evaluate_record(record, dispositions)
        results[record.record_id] = result
        dispositions[record.record_id] = result.disposition
    return records, dispositions, results


class AuditChain:
    """Append-only JSONL hash chain with deterministic canonical payloads."""

    def __init__(self, path: str):
        self.path = Path(path)
        self.entries: list[dict[str, Any]] = []
        self.head_hash = ""
        if self.path.exists():
            self._load()

    @staticmethod
    def _hash_entry(payload: dict[str, Any], previous_hash: str) -> str:
        canonical = json.dumps(
            {"previous_hash": previous_hash, "payload": payload},
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def _load(self) -> None:
        previous = ""
        with self.path.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, 1):
                if not line.strip():
                    continue
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"invalid audit JSON on line {line_number}: {exc}") from exc
                if not isinstance(entry, dict) or not isinstance(entry.get("payload"), dict):
                    raise ValueError(f"invalid audit entry on line {line_number}")
                expected = self._hash_entry(entry["payload"], previous)
                if entry.get("previous_hash") != previous or entry.get("hash") != expected:
                    raise ValueError(f"audit chain verification failed on line {line_number}")
                self.entries.append(entry)
                previous = expected
        self.head_hash = previous

    def append(self, payload: dict[str, Any]) -> str:
        previous = self.head_hash
        entry = {
            "previous_hash": previous,
            "payload": payload,
            "hash": self._hash_entry(payload, previous),
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, sort_keys=True, ensure_ascii=False) + "\n")
        self.entries.append(entry)
        self.head_hash = entry["hash"]
        return self.head_hash

    def verify(self) -> tuple[bool, str]:
        previous = ""
        for index, entry in enumerate(self.entries, 1):
            expected = self._hash_entry(entry["payload"], previous)
            if entry.get("previous_hash") != previous or entry.get("hash") != expected:
                return False, f"hash mismatch at entry {index}"
            previous = expected
        if previous != self.head_hash:
            return False, "stored head does not match verified chain"
        return True, f"{len(self.entries)} entries verified"

    def verify_checkpoint(self, expected_head_hash: str) -> tuple[bool, str]:
        if not self.head_hash:
            return False, "audit chain is empty; no head hash exists"
        if self.head_hash.lower() != expected_head_hash.strip().lower():
            return False, f"checkpoint mismatch (actual head={self.head_hash})"
        return True, "checkpoint matches current head"
