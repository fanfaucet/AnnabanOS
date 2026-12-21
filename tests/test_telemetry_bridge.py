import importlib
import uuid

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("ANNABAN_TELEMETRY_TOKEN", "test-telemetry-token")
    monkeypatch.setenv("ANNABAN_TELEMETRY_DB", str(tmp_path / "telemetry.sqlite3"))
    import api.telemetry_endpoints as telemetry
    importlib.reload(telemetry)
    from fastapi import FastAPI
    app = FastAPI()
    app.include_router(telemetry.router)
    with TestClient(app) as test_client:
        yield test_client


def headers():
    return {"Authorization": "Bearer test-telemetry-token"}


def event(event_id=None, **overrides):
    body = {
        "event_id": str(event_id or uuid.uuid4()),
        "source_system": "mobility-test-fixture",
        "event_type": "offer_observation",
        "observed_at": "2026-12-21T18:00:00Z",
        "payload": {"relocation_funding": "unknown"},
        "evidence_status": "UNVERIFIED",
        "simulation": True,
        "jurisdiction": "US",
        "visibility": "INTERNAL",
        "rationale": "Synthetic test event",
        "confidence": 0.25,
        "affected_constraints": ["available_cash_usd=0"],
        "projected_tradeoffs": ["direct-paid relocation reduces upfront cash need"],
        "actuation_authority": "NONE",
    }
    body.update(overrides)
    return body


def test_ingress_and_egress_round_trip(client):
    submitted = event()
    ingest = client.post("/telemetry/v1/ingest", headers=headers(), json=submitted)
    assert ingest.status_code == 201, ingest.text
    result = ingest.json()
    assert result["status"] == "ACCEPTED_UNVERIFIED"
    assert result["actuation_authority"] == "NONE"
    assert len(result["event_digest"]) == 64

    listing = client.get("/telemetry/v1/events", headers=headers())
    assert listing.status_code == 200
    assert listing.json()["events"][0]["event"]["event_id"] == submitted["event_id"]
    assert listing.json()["next_after_sequence"] == 1

    detail = client.get(f"/telemetry/v1/events/{submitted['event_id']}", headers=headers())
    assert detail.status_code == 200
    assert detail.json()["event_digest"] == result["event_digest"]


def test_authentication_required(client):
    assert client.get("/telemetry/v1/events").status_code == 401
    assert client.post("/telemetry/v1/ingest", json=event()).status_code == 401


def test_duplicate_event_id_conflicts(client):
    submitted = event()
    assert client.post("/telemetry/v1/ingest", headers=headers(), json=submitted).status_code == 201
    duplicate = client.post("/telemetry/v1/ingest", headers=headers(), json=submitted)
    assert duplicate.status_code == 409


def test_unknown_fields_rejected(client):
    response = client.post(
        "/telemetry/v1/ingest",
        headers=headers(),
        json=event(unapproved_action=True),
    )
    assert response.status_code == 422


def test_non_none_actuation_authority_rejected(client):
    response = client.post(
        "/telemetry/v1/ingest",
        headers=headers(),
        json=event(actuation_authority="EXECUTE"),
    )
    assert response.status_code == 422


def test_naive_timestamp_rejected(client):
    response = client.post(
        "/telemetry/v1/ingest",
        headers=headers(),
        json=event(observed_at="2026-12-21T18:00:00"),
    )
    assert response.status_code == 422


def test_consumer_cursor_and_limit(client):
    for _ in range(3):
        assert client.post("/telemetry/v1/ingest", headers=headers(), json=event()).status_code == 201
    page = client.get("/telemetry/v1/events?after_sequence=0&limit=2", headers=headers()).json()
    assert len(page["events"]) == 2
    assert page["next_after_sequence"] == 2
    assert page["has_more"] is True
    next_page = client.get("/telemetry/v1/events?after_sequence=2&limit=2", headers=headers()).json()
    assert len(next_page["events"]) == 1
    assert next_page["has_more"] is False
