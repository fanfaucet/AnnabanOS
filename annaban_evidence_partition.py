# annaban_evidence_partition.py
"""Deterministic provenance engine for ANNABAN-MULTI-LLM-001.

Conceptual reference implementation. Hash chaining detects mutation relative to
stored hashes; tamper evidence against an attacker who can rewrite the whole
record requires an external signature or independently retained anchor.
"""
from enum import Enum
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any, Union
from datetime import datetime, timezone
import hashlib
import json
import re
import uuid

EVIDENCE_REF_PATTERN = re.compile(
    r"^(https?://\S+|doi:10\.\d{4,9}/[-._;()/:A-Za-z0-9]+|[0-9a-fA-F]{40,64}|urn:[a-z0-9][a-z0-9-]{0,31}:\S+|git:[0-9a-fA-F]{7,40})$"
)


def validate_evidence_ref(ref: Optional[str], context_label: str) -> str:
    if not ref or not ref.strip():
        raise ValueError(f"Promotion blocked: {context_label} requires a non-empty 'evidence_ref'.")
    cleaned = ref.strip()
    if not EVIDENCE_REF_PATTERN.fullmatch(cleaned):
        raise ValueError(
            f"Invalid 'evidence_ref' format ({cleaned!r}) for {context_label}. "
            "Must match http(s):// URI, doi:10.*, 40-64 char hex SHA, git:<sha>, or urn:<nid>:<nss>."
        )
    return cleaned


class EvidenceClass(Enum):
    VERIFIED_FACT = "verified_fact"
    REPRODUCIBLE_RESULT = "reproducible_result"
    HYPOTHESIS = "hypothesis"
    UNRESOLVED_QUESTION = "unresolved_question"


class ContributorRole(Enum):
    VIEWER = "viewer"
    CHATGPT_SIM = "chatgpt_sim"
    GROK_SIM = "grok_sim"
    GEMINI_SIM = "gemini_sim"
    CLAUDE_SIM = "claude_sim"
    DEEPSEEK_SIM = "deepseek_sim"
    EXTERNAL_CITATION = "external_citation"


class DisagreementStatus(Enum):
    OPEN = "open"
    INVESTIGATING = "investigating"
    RESOLVED_WITH_EVIDENCE = "resolved_with_evidence"


@dataclass(frozen=True)
class Contribution:
    contribution_id: str
    source: ContributorRole
    content: str
    evidence_class: EvidenceClass
    evidence_ref: Optional[str] = None
    model_reported_confidence: Optional[float] = None
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def __post_init__(self):
        if self.evidence_class in (EvidenceClass.VERIFIED_FACT, EvidenceClass.REPRODUCIBLE_RESULT):
            object.__setattr__(self, "evidence_ref", validate_evidence_ref(self.evidence_ref, self.evidence_class.value))
        elif self.evidence_ref is not None and self.evidence_ref.strip():
            object.__setattr__(self, "evidence_ref", validate_evidence_ref(self.evidence_ref, self.evidence_class.value))
        if self.model_reported_confidence is not None and not (0.0 <= self.model_reported_confidence <= 1.0):
            raise ValueError("model_reported_confidence must be between 0.0 and 1.0")


@dataclass(frozen=True)
class DisagreementEvent:
    event_id: str
    disagreement_id: str
    claim_a_id: str
    claim_b_id: str
    summary: str
    status: DisagreementStatus
    resolution_evidence_ref: Optional[str] = None
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def __post_init__(self):
        if self.status == DisagreementStatus.RESOLVED_WITH_EVIDENCE:
            object.__setattr__(self, "resolution_evidence_ref", validate_evidence_ref(
                self.resolution_evidence_ref,
                f"Disagreement({self.disagreement_id}) -> RESOLVED_WITH_EVIDENCE",
            ))


ChainEntry = Union[Contribution, DisagreementEvent]


class ResearchRecord:
    def __init__(self, project_id: str, viewer_author: str, domain_tags: List[str], version: str = "1.0.0"):
        self.project_id = project_id
        self.viewer_author = viewer_author
        self.domain_tags = sorted(set(domain_tags))
        self.version = version
        self.created_at = datetime.now(timezone.utc).isoformat()  # metadata, excluded from hashes
        self._entries: List[ChainEntry] = []
        self._chain_hashes: List[str] = [self._compute_genesis_hash()]

    def _compute_genesis_hash(self) -> str:
        payload = json.dumps({
            "project_id": self.project_id,
            "viewer_author": self.viewer_author,
            "domain_tags": self.domain_tags,
            "version": self.version,
        }, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    @staticmethod
    def _step_payload(prev_hash: str, entry: ChainEntry) -> str:
        if isinstance(entry, Contribution):
            body = {
                "entry_type": "contribution",
                "contribution_id": entry.contribution_id,
                "source": entry.source.value,
                "evidence_class": entry.evidence_class.value,
                "evidence_ref": entry.evidence_ref,
                "content_sha256": hashlib.sha256(entry.content.encode("utf-8")).hexdigest(),
            }
        elif isinstance(entry, DisagreementEvent):
            body = {
                "entry_type": "disagreement_event",
                "event_id": entry.event_id,
                "disagreement_id": entry.disagreement_id,
                "claim_a_id": entry.claim_a_id,
                "claim_b_id": entry.claim_b_id,
                "summary_sha256": hashlib.sha256(entry.summary.encode("utf-8")).hexdigest(),
                "status": entry.status.value,
                "resolution_evidence_ref": entry.resolution_evidence_ref,
            }
        else:
            raise TypeError(f"Unsupported chain entry type: {type(entry)}")
        return json.dumps({"prev_hash": prev_hash, **body}, sort_keys=True, separators=(",", ":"))

    @property
    def current_project_hash(self) -> str:
        return self._chain_hashes[-1]

    def _append_entry(self, entry: ChainEntry) -> None:
        step = self._step_payload(self._chain_hashes[-1], entry)
        self._entries.append(entry)
        self._chain_hashes.append(hashlib.sha256(step.encode("utf-8")).hexdigest())

    def add_contribution(
        self, source: ContributorRole, content: str, evidence_class: EvidenceClass,
        evidence_ref: Optional[str] = None, model_reported_confidence: Optional[float] = None,
        contribution_id: Optional[str] = None,
    ) -> Contribution:
        contrib = Contribution(
            contribution_id=contribution_id or str(uuid.uuid4()), source=source, content=content,
            evidence_class=evidence_class, evidence_ref=evidence_ref,
            model_reported_confidence=model_reported_confidence,
        )
        self._append_entry(contrib)
        return contrib

    def record_disagreement(
        self, claim_a_id: str, claim_b_id: str, summary: str,
        disagreement_id: Optional[str] = None,
    ) -> DisagreementEvent:
        known_ids = {e.contribution_id for e in self._entries if isinstance(e, Contribution)}
        if claim_a_id not in known_ids or claim_b_id not in known_ids:
            raise KeyError("Both claim_a_id and claim_b_id must reference existing contributions.")
        event = DisagreementEvent(
            event_id=str(uuid.uuid4()), disagreement_id=disagreement_id or str(uuid.uuid4()),
            claim_a_id=claim_a_id, claim_b_id=claim_b_id, summary=summary, status=DisagreementStatus.OPEN,
        )
        self._append_entry(event)
        return event

    def resolve_disagreement(
        self, disagreement_id: str, resolution_evidence_ref: str,
        resolution_note: Optional[str] = None,
    ) -> DisagreementEvent:
        prior_events = [
            e for e in self._entries
            if isinstance(e, DisagreementEvent) and e.disagreement_id == disagreement_id
        ]
        if not prior_events:
            raise KeyError(f"Unknown disagreement_id: {disagreement_id}")
        latest = prior_events[-1]
        if latest.status == DisagreementStatus.RESOLVED_WITH_EVIDENCE:
            raise ValueError(f"Disagreement already resolved: {disagreement_id}")
        resolved = DisagreementEvent(
            event_id=str(uuid.uuid4()), disagreement_id=disagreement_id,
            claim_a_id=latest.claim_a_id, claim_b_id=latest.claim_b_id,
            summary=resolution_note or latest.summary,
            status=DisagreementStatus.RESOLVED_WITH_EVIDENCE,
            resolution_evidence_ref=resolution_evidence_ref,
        )
        self._append_entry(resolved)
        return resolved

    def verify_chain(self) -> bool:
        if len(self._chain_hashes) != len(self._entries) + 1:
            return False
        if self._chain_hashes[0] != self._compute_genesis_hash():
            return False
        for i, entry in enumerate(self._entries, start=1):
            payload = self._step_payload(self._chain_hashes[i - 1], entry)
            if hashlib.sha256(payload.encode("utf-8")).hexdigest() != self._chain_hashes[i]:
                return False
        return True

    def export_audit_record(self, external_anchor_ref: Optional[str] = None) -> Dict[str, Any]:
        partitioned = {cls.value: [] for cls in EvidenceClass}
        disagreement_latest: Dict[str, DisagreementEvent] = {}
        for entry in self._entries:
            if isinstance(entry, Contribution):
                partitioned[entry.evidence_class.value].append({
                    "contribution_id": entry.contribution_id, "source": entry.source.value,
                    "content": entry.content, "evidence_ref": entry.evidence_ref,
                    "model_reported_confidence": entry.model_reported_confidence,
                    "timestamp": entry.timestamp,
                })
            elif isinstance(entry, DisagreementEvent):
                disagreement_latest[entry.disagreement_id] = entry
        return {
            "ctm_identity_block": {
                "project_id": self.project_id, "viewer_author": self.viewer_author,
                "domain_tags": self.domain_tags, "version": self.version,
                "created_at_metadata": self.created_at, "genesis_hash": self._chain_hashes[0],
                "current_project_hash": self.current_project_hash, "chain_verified": self.verify_chain(),
                "external_anchor_ref": external_anchor_ref,
                "simulation_boundary": "CONCEPTUAL_SIMULATION_ONLY — NO_LIVE_MULTI_LLM_CONSENSUS",
            },
            "partitioned_evidence": partitioned,
            "disagreements": [{
                "disagreement_id": d.disagreement_id, "claim_a_id": d.claim_a_id,
                "claim_b_id": d.claim_b_id, "summary": d.summary, "status": d.status.value,
                "resolution_evidence_ref": d.resolution_evidence_ref,
            } for d in disagreement_latest.values()],
        }
