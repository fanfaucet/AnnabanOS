"""Deterministic, synthetic-data evidence reconciliation for advisory review.

This module is intentionally read-only: it classifies records and reports
quality flags. It does not establish truth or issue operational commands.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from enum import Enum
import hashlib
import json
from typing import Any, Iterable


class EvidenceState(str, Enum):
    OBSERVED = "OBSERVED"
    CORROBORATED = "CORROBORATED"
    DISPUTED = "DISPUTED"
    UNVERIFIED = "UNVERIFIED"
    REJECTED = "REJECTED"


@dataclass(frozen=True)
class Observation:
    observation_id: str
    source_id: str
    independence_group: str
    subject: str
    fact_key: str
    value: Any
    observed_at: str
    ingested_at: str
    jurisdiction_id: str
    visibility: str
    schema_version: str = "1.0"


def _parse_time(value: str) -> datetime:
    """Parse an ISO-8601 timestamp; naive timestamps are invalid."""
    if not isinstance(value, str):
        raise ValueError("timestamp must be a string")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("timestamp must include a timezone")
    return parsed.astimezone(timezone.utc)


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def _valid_json_value(value: Any) -> bool:
    try:
        json.dumps(value, sort_keys=True, allow_nan=False)
        return True
    except (TypeError, ValueError):
        return False


def reconcile_observations(
    observations: Iterable[Observation],
    *,
    evaluation_time: str,
    stale_after_seconds: int = 86_400,
) -> dict[str, Any]:
    """Build a deterministic review package from supplied observations.

    Corroboration means distinct declared independence groups agree; it does
    not prove the underlying claim true. All conflicting observations remain
    in the output. Callers must supply a fixed evaluation_time for reproducible
    runs. No network, storage, or external mutation occurs.
    """
    if stale_after_seconds < 0:
        raise ValueError("stale_after_seconds must be non-negative")
    evaluated_at = _parse_time(evaluation_time)

    source_records = list(observations)
    id_counts = Counter(
        item.observation_id
        for item in source_records
        if isinstance(item.observation_id, str) and item.observation_id.strip()
    )
    records: list[dict[str, Any]] = []

    for obs in source_records:
        record = asdict(obs)
        flags: list[str] = []
        valid = True

        required_text = (
            "observation_id", "source_id", "independence_group", "subject",
            "fact_key", "jurisdiction_id", "visibility", "schema_version",
        )
        for field_name in required_text:
            if not isinstance(record[field_name], str) or not record[field_name].strip():
                flags.append(f"missing_or_invalid_{field_name}")
                valid = False

        if isinstance(obs.observation_id, str) and id_counts[obs.observation_id] > 1:
            flags.append("duplicate_observation_id")
            valid = False

        observed_time = None
        ingested_time = None
        for field_name, target in (("observed_at", "observed"), ("ingested_at", "ingested")):
            try:
                parsed = _parse_time(record[field_name])
                if target == "observed":
                    observed_time = parsed
                else:
                    ingested_time = parsed
            except (TypeError, ValueError):
                flags.append(f"invalid_{field_name}")
                valid = False

        if not _valid_json_value(obs.value):
            flags.append("value_not_json_serializable")
            record["value"] = {"unserializable_value_type": type(obs.value).__name__}
            valid = False

        if observed_time and observed_time > evaluated_at:
            flags.append("observation_from_future")
            valid = False
        if ingested_time and ingested_time > evaluated_at:
            flags.append("ingestion_from_future")
            valid = False
        if observed_time and ingested_time and ingested_time < observed_time:
            flags.append("ingestion_precedes_observation")
            valid = False
        if observed_time and (evaluated_at - observed_time).total_seconds() > stale_after_seconds:
            flags.append("stale_observation")

        record["quality_flags"] = sorted(set(flags))
        record["evidence_state"] = EvidenceState.OBSERVED.value if valid else EvidenceState.UNVERIFIED.value
        record["_eligible_for_comparison"] = valid
        records.append(record)

    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        if record["_eligible_for_comparison"]:
            groups[(record["subject"], record["fact_key"])].append(record)

    conflicts: list[dict[str, Any]] = []
    for (subject, fact_key), group in sorted(groups.items()):
        values = {_canonical(item["value"]) for item in group}
        if len(values) > 1:
            ids = sorted(item["observation_id"] for item in group)
            conflicts.append({
                "subject": subject,
                "fact_key": fact_key,
                "observation_ids": ids,
                "reason": "conflicting_values_retained",
            })
            for item in group:
                item["evidence_state"] = EvidenceState.DISPUTED.value
                item["quality_flags"] = sorted(set(item["quality_flags"] + ["conflicting_values"]))
        elif len({item["independence_group"] for item in group}) >= 2 and len(group) >= 2:
            for item in group:
                item["evidence_state"] = EvidenceState.CORROBORATED.value

    for record in records:
        record.pop("_eligible_for_comparison", None)

    records.sort(key=lambda item: (str(item["observation_id"]), str(item["source_id"]), _canonical(item)))
    conflicts.sort(key=lambda item: (item["subject"], item["fact_key"]))

    digest_input = [_canonical(record) for record in records]
    input_digest = hashlib.sha256("\n".join(digest_input).encode("utf-8")).hexdigest()

    return {
        "schema_version": "annaban-review-package/1.0",
        "evaluation_time": evaluated_at.isoformat().replace("+00:00", "Z"),
        "input_digest_sha256": input_digest,
        "observations": records,
        "conflicts": conflicts,
        "limitations": [
            "Source presence does not establish truth.",
            "Corroboration reflects distinct declared independence groups only; independence is not independently proven here.",
            "Staleness is a quality flag and does not by itself prove a record false.",
            "This package is advisory and requires human review.",
        ],
        "advisory_only": True,
        "external_mutation_authorized": False,
    }
