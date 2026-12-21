"""Bidirectional, advisory-only telemetry bridge for ANNABAN-MOBILITY-001.

Ingress accepts observations; egress exposes persisted observations to consumers.
The bridge never treats incoming claims as verified and never triggers actions.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator

router = APIRouter(prefix="/telemetry/v1", tags=["telemetry"])
DEFAULT_DB = "annaban_telemetry.sqlite3"


class EvidenceStatus(str, Enum):
    UNVERIFIED = "UNVERIFIED"
    VERIFIED = "VERIFIED"


class TelemetryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: UUID = Field(default_factory=uuid4)
    source_system: str = Field(min_length=1, max_length=128)
    event_type: str = Field(min_length=1, max_length=128)
    observed_at: datetime
    payload: dict[str, Any] = Field(default_factory=dict)
    evidence_status: EvidenceStatus = EvidenceStatus.UNVERIFIED
    evidence_reference: str | None = Field(default=None, max_length=2048)
    simulation: bool = True
    jurisdiction: str = Field(default="UNSPECIFIED", min_length=1, max_length=128)
    visibility: str = Field(default="INTERNAL", min_length=1, max_length=64)
    rationale: str = Field(default="", max_length=4000)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    affected_constraints: list[str] = Field(default_factory=list, max_length=100)
    projected_tradeoffs: list[str] = Field(default_factory=list, max_length=100)
    actuation_authority: str = "NONE"

    @field_validator("observed_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("observed_at must include a timezone offset")
        return value.astimezone(timezone.utc)

    @field_validator("actuation_authority")
    @classmethod
    def no_actuation(cls, value: str) -> str:
        if value != "NONE":
            raise ValueError("telemetry bridge is advisory-only; actuation_authority must be NONE")
        return value


def _db_path() -> str:
    return os.getenv("ANNABAN_TELEMETRY_DB", DEFAULT_DB)


def _connect() -> sqlite3.Connection:
    path = _db_path()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """CREATE TABLE IF NOT EXISTS telemetry_events (
            sequence INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id TEXT NOT NULL UNIQUE,
            received_at TEXT NOT NULL,
            event_json TEXT NOT NULL,
            event_digest TEXT NOT NULL
        )"""
    )
    conn.commit()
    return conn


@contextmanager
def _db():
    conn = _connect()
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def require_token(authorization: str | None = Header(default=None)) -> None:
    expected = os.getenv("ANNABAN_TELEMETRY_TOKEN")
    if not expected:
        raise HTTPException(status_code=503, detail="Telemetry API token is not configured")
    if authorization != f"Bearer {expected}":
        raise HTTPException(status_code=401, detail="Bearer token required")


def _serialize(event: TelemetryIn) -> str:
    return json.dumps(event.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))


@router.get("/health")
def telemetry_health(_: None = Depends(require_token)) -> dict[str, str]:
    return {
        "status": "ok",
        "module": "ANNABAN-MOBILITY-001",
        "directionality": "INGRESS_AND_EGRESS",
        "execution_authority": "NONE",
    }


@router.post("/ingest", status_code=201)
def ingest_telemetry(event: TelemetryIn, _: None = Depends(require_token)) -> dict[str, Any]:
    """Producer/source side: accept and persist an observation without promoting trust."""
    serialized = _serialize(event)
    digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    received_at = datetime.now(timezone.utc).isoformat()
    try:
        with _db() as conn:
            cursor = conn.execute(
                "INSERT INTO telemetry_events(event_id, received_at, event_json, event_digest) VALUES (?, ?, ?, ?)",
                (str(event.event_id), received_at, serialized, digest),
            )
            sequence = cursor.lastrowid
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="event_id already exists") from exc
    return {
        "sequence": sequence,
        "event_id": str(event.event_id),
        "received_at": received_at,
        "event_digest": digest,
        "evidence_status": event.evidence_status.value,
        "status": "ACCEPTED_UNVERIFIED" if event.evidence_status == EvidenceStatus.UNVERIFIED else "ACCEPTED_CLAIM_REQUIRES_INDEPENDENT_CHECK",
        "actuation_authority": "NONE",
    }


@router.get("/events")
def read_telemetry(
    after_sequence: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    _: None = Depends(require_token),
) -> dict[str, Any]:
    """Consumer/destination side: poll events in sequence order using a cursor."""
    with _connect() as conn:
        rows = conn.execute(
            "SELECT sequence, event_id, received_at, event_json, event_digest "
            "FROM telemetry_events WHERE sequence > ? ORDER BY sequence ASC LIMIT ?",
            (after_sequence, limit),
        ).fetchall()
        latest = conn.execute("SELECT COALESCE(MAX(sequence), 0) AS n FROM telemetry_events").fetchone()["n"]
    events = []
    for row in rows:
        events.append({
            "sequence": row["sequence"],
            "event_id": row["event_id"],
            "received_at": row["received_at"],
            "event": json.loads(row["event_json"]),
            "event_digest": row["event_digest"],
        })
    return {
        "events": events,
        "next_after_sequence": events[-1]["sequence"] if events else after_sequence,
        "latest_sequence": latest,
        "has_more": bool(events and events[-1]["sequence"] < latest),
        "execution_authority": "NONE",
    }


@router.get("/events/{event_id}")
def read_telemetry_event(event_id: UUID, _: None = Depends(require_token)) -> dict[str, Any]:
    """Consumer-side point lookup for replay, reconciliation, and audit."""
    with _connect() as conn:
        row = conn.execute(
            "SELECT sequence, event_id, received_at, event_json, event_digest "
            "FROM telemetry_events WHERE event_id = ?",
            (str(event_id),),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="telemetry event not found")
    return {
        "sequence": row["sequence"],
        "event_id": row["event_id"],
        "received_at": row["received_at"],
        "event": json.loads(row["event_json"]),
        "event_digest": row["event_digest"],
        "execution_authority": "NONE",
    }
