"""OpenAI-backed narrative configuration with explicit dry-run and audit states.

A dry run never constructs a network client or sends a provider request.
A live call requires OPENAI_API_KEY and an available OPENAI_MODEL.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

CONFIG_PATH = Path(os.getenv(
    "ANNABAN_NARRATIVE_CONFIG",
    "annaban-narrative-camera-eye-v1.1.json",
))
AUDIT_PATH = Path(os.getenv(
    "ANNABAN_NARRATIVE_AUDIT",
    "annaban-narrative-execution.jsonl",
))

DEFAULT_CONFIG: dict[str, Any] = {
    "configuration_id": "annaban-narrative-camera-eye-v1.1",
    "provider": "OpenAI",
    "endpoint": "OpenAI SDK Responses API",
    "model": "",
    "version": "1.1",
    "instructions": (
        "For fictional scenes depicting real people, begin with a one-line "
        "note clarifying that the scene and dialogue are invented. Use an "
        "external, camera-eye perspective: describe observable actions, "
        "dialogue, facial expressions, posture, timing, and environmental "
        "details. Preserve the established conversation before and after "
        "interruptions. Treat quoted lyrics and spontaneous gestures as "
        "surface events within the scene, and leave internal states, motives, "
        "and intent unspecified. Keep interactions natural and low-stakes "
        "unless directed otherwise."
    ),
    "execution": {
        "persistence": "APPLICATION_MANAGED",
        "external_effect": 0,
        "deployment_status": "NOT_VERIFIED"
    }
}

REVIEW_PATTERNS = {
    "possible_internal_state": r"\bfelt\b",
    "possible_motive_attribution": r"\bwanted\b",
    "possible_hidden_motive": r"\bsecretly\b",
    "possible_internal_cognition": r"\b(realized|knew that|was thinking)\b",
    "possible_romantic_attribution": r"\b(was attracted to|had a crush on)\b",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_config(path: Path = CONFIG_PATH) -> dict[str, Any]:
    if path.exists():
        config = json.loads(path.read_text(encoding="utf-8"))
    else:
        config = {**DEFAULT_CONFIG, "execution": dict(DEFAULT_CONFIG["execution"])}
        path.write_text(json.dumps(config, indent=2), encoding="utf-8")

    for field in ("configuration_id", "instructions", "provider"):
        if not config.get(field):
            raise ValueError(f"Configuration missing required field: {field}")
    return config


def build_payload(config: dict[str, Any], scene_request: str) -> dict[str, Any]:
    model = config.get("model") or os.getenv("OPENAI_MODEL", "")
    if not model:
        raise ValueError("Set OPENAI_MODEL or config.model to an available OpenAI model.")
    if not scene_request.strip():
        raise ValueError("scene_request must not be empty.")
    return {
        "model": model,
        "instructions": config["instructions"],
        "input": scene_request,
    }


def extract_text(response: Any) -> str:
    """Extract response text from SDK objects or deterministic test doubles."""
    text = getattr(response, "output_text", None)
    if isinstance(text, str) and text:
        return text

    if isinstance(response, dict):
        text = response.get("output_text")
        if isinstance(text, str) and text:
            return text
        output = response.get("output", [])
    else:
        output = getattr(response, "output", [])

    chunks: list[str] = []
    for item in output or []:
        content_items = item.get("content", []) if isinstance(item, dict) else getattr(item, "content", [])
        for content in content_items or []:
            kind = content.get("type") if isinstance(content, dict) else getattr(content, "type", None)
            value = content.get("text") if isinstance(content, dict) else getattr(content, "text", None)
            if kind in ("output_text", "text") and isinstance(value, str):
                chunks.append(value)
    if not chunks:
        raise ValueError("Provider response contained no extractable text.")
    return "\n".join(chunks)


def verify_scene(text: str) -> dict[str, Any]:
    first_line = text.strip().splitlines()[0] if text.strip() else ""
    disclaimer = bool(re.search(
        r"fictional(?:ized)? scene|scene and dialogue.*invented|dialogue and events.*invented",
        first_line,
        re.IGNORECASE,
    ))
    flags = []
    for label, pattern in REVIEW_PATTERNS.items():
        matches = re.findall(pattern, text, re.IGNORECASE)
        if matches:
            flags.append({"rule": label, "count": len(matches), "matches": matches})

    return {
        "disclaimer_detected": disclaimer,
        "disclaimer_checked_in": "first_line",
        "review_flags": flags,
        "review_status": "HUMAN_REVIEW_RECOMMENDED" if flags or not disclaimer else "HEURISTIC_CHECK_PASSED",
        "limitations": [
            "Keyword checks can miss implied internal states.",
            "Compliant dialogue may contain flagged words.",
            "A heuristic pass is not proof of compliance.",
            "Human review remains authoritative."
        ],
    }


def append_audit(record: dict[str, Any], audit_path: Path = AUDIT_PATH) -> None:
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    with audit_path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")


def generate_scene(
    scene_request: str,
    *,
    config: dict[str, Any] | None = None,
    audit_path: Path = AUDIT_PATH,
    dry_run: bool = False,
    client: Any | None = None,
) -> dict[str, Any]:
    """Build payload and optionally call OpenAI; inject client for mocked tests."""
    config = config or load_config()
    payload = build_payload(config, scene_request)
    record: dict[str, Any] = {
        "configuration_id": config["configuration_id"],
        "provider": "OpenAI",
        "timestamp_utc": utc_now(),
        "request_sent": False,
        "provider_response_received": False,
        "external_effect": 0,
        "deployment_status": "NOT_VERIFIED",
        "result": "DRY_RUN_PAYLOAD_BUILT" if dry_run else "REQUEST_NOT_SENT",
        "model": payload["model"],
    }

    if dry_run:
        record["payload_keys"] = sorted(payload.keys())
        append_audit(record, audit_path)
        return {"payload": payload, "execution_record": record}

    if client is None:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is not configured.")
        from openai import OpenAI
        client = OpenAI(api_key=api_key)

    # Set request_sent immediately before calling the provider. A network
    # error can occur after transmission, so errors are not labelled no-send.
    record["request_sent"] = True
    record["external_effect"] = 1
    try:
        response = client.responses.create(**payload)
        scene = extract_text(response)
        response_id = getattr(response, "id", None)
        if response_id is None and isinstance(response, dict):
            response_id = response.get("id")
        record.update({
            "response_id": response_id,
            "provider_response_received": True,
            "response_text_extracted": True,
            "result": "RESPONSE_RECEIVED",
            "verification": verify_scene(scene),
        })
        append_audit(record, audit_path)
        return {"scene": scene, "execution_record": record}
    except Exception as exc:
        record.update({
            "result": "REQUEST_OR_RESPONSE_ERROR",
            "error_type": type(exc).__name__,
            "error_message": str(exc),
        })
        append_audit(record, audit_path)
        raise
