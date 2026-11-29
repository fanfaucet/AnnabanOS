import hashlib

import httpx
import pytest

from app import main as app_main
from app.transport import NoOpTransport, TransportDisabledError
from app.webhooks import compute_webhook_signature, verify_webhook_signature, WebhookSignatureError


@pytest.mark.asyncio
async def test_noop_transport_never_sends():
    transport = NoOpTransport()
    receipt = await transport.prepare_only(
        message_id="msg_test",
        correlation_id="corr_test",
        payload_sha256=hashlib.sha256(b"x").hexdigest(),
    )
    assert receipt.status == "prepared_not_sent"
    assert receipt.external_delivery is False
    with pytest.raises(TransportDisabledError):
        await transport.send(message_id="msg_test")


@pytest.mark.asyncio
async def test_package_stages_without_sending(monkeypatch):
    app_main.store = app_main.TelemetryStore()
    transport = httpx.ASGITransport(app=app_main.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/delivery-package", json={
            "recipient_label": "Molly O'Shea",
            "subject": "Proposal",
            "message": "Draft only.",
        })
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "prepared_not_sent"
    assert body["external_delivery"] is False
    assert len(body["payload_sha256"]) == 64


def test_signature_verifier_accepts_valid_signature():
    secret = "test-only-secret"
    timestamp = "1700000000"
    body = b'{"provider_event_id":"evt_1"}'
    signature = compute_webhook_signature(secret, timestamp, body)
    verify_webhook_signature(
        secret=secret,
        timestamp_header=timestamp,
        signature_header=f"sha256={signature}",
        raw_body=body,
        max_age_seconds=300,
        now_epoch=1700000000,
    )


def test_signature_verifier_rejects_tampering():
    secret = "test-only-secret"
    timestamp = "1700000000"
    body = b'{"event":"ok"}'
    signature = compute_webhook_signature(secret, timestamp, body)
    with pytest.raises(WebhookSignatureError):
        verify_webhook_signature(
            secret=secret,
            timestamp_header=timestamp,
            signature_header=signature,
            raw_body=b'{"event":"tampered"}',
            max_age_seconds=300,
            now_epoch=1700000000,
        )


def test_signature_verifier_rejects_stale_timestamp():
    with pytest.raises(WebhookSignatureError):
        verify_webhook_signature(
            secret="test-only-secret",
            timestamp_header="1000",
            signature_header="deadbeef",
            raw_body=b"{}",
            max_age_seconds=300,
            now_epoch=5000,
        )


def test_signature_verifier_disabled_without_secret():
    with pytest.raises(WebhookSignatureError):
        verify_webhook_signature(
            secret=None,
            timestamp_header="1700000000",
            signature_header="abc",
            raw_body=b"{}",
            now_epoch=1700000000,
        )
