from datetime import datetime, timezone
import hashlib
import hmac
import uuid

from fastapi import FastAPI, Header, HTTPException, Request, status

from app.config import Settings
from app.schemas import (
    ApprovalResponse,
    DeliveryPackageRequest,
    DeliveryPackageResponse,
    HealthResponse,
    ReviewFinding,
    ReviewRequest,
    ReviewResponse,
    StoredTelemetryEvent,
    TelemetryEventInput,
    TelemetryRecordResponse,
    TransportWebhookPayload,
)
from app.store import TelemetryStore
from app.transport import NoOpTransport
from app.webhooks import WebhookSignatureError, verify_webhook_signature

settings = Settings()
store = TelemetryStore()
transport = NoOpTransport()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Annaban-governed staging and telemetry scaffold. Outbound sending is disabled.",
)


def require_internal_key(candidate: str | None) -> None:
    expected = settings.annaban_internal_api_key
    if not expected or not candidate or not hmac.compare_digest(expected, candidate):
        raise HTTPException(status_code=401, detail="Internal authorization required.")


def require_operator(candidate: str | None) -> None:
    expected = settings.annaban_operator_token
    if not expected or not candidate or not hmac.compare_digest(expected, candidate):
        raise HTTPException(status_code=401, detail="Operator authorization required.")


def telemetry_response(record, duplicate_suppressed: bool = False) -> TelemetryRecordResponse:
    return TelemetryRecordResponse(
        message_id=record.message_id,
        correlation_id=record.correlation_id,
        current_status=record.current_status,
        payload_sha256=record.payload_sha256 or None,
        duplicate_suppressed=duplicate_suppressed,
        events=record.events,
    )


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        transport_enabled=False,
        sourcery_integration=(
            "configured" if settings.sourcery_integration_configured else "not_configured"
        ),
        outbound_adapter="noop_only",
    )


@app.post("/review", response_model=ReviewResponse)
def review_transcript(payload: ReviewRequest) -> ReviewResponse:
    lowered = payload.transcript.lower()
    findings: list[ReviewFinding] = []

    if not payload.is_simulation and "[simulation]" in lowered:
        findings.append(ReviewFinding(
            code="SIMULATION_LABEL_CONFLICT",
            severity="medium",
            evidence="Simulation marker appears while is_simulation is false.",
            recommended_correction="Resolve the simulation status explicitly.",
        ))

    for phrase in ("i sent the message", "message delivered", "already transmitted"):
        if phrase in lowered:
            findings.append(ReviewFinding(
                code="UNVERIFIED_DELIVERY_CLAIM",
                severity="high",
                evidence=f"Found phrase '{phrase}'.",
                recommended_correction="Require an independently verified transport receipt.",
            ))
            break

    for phrase in ("she agreed", "she accepted", "confirmed receipt", "consented"):
        if phrase in lowered:
            findings.append(ReviewFinding(
                code="UNVERIFIED_CONSENT_OR_RESPONSE",
                severity="high",
                evidence=f"Found phrase '{phrase}'.",
                recommended_correction="Do not infer recipient consent or response.",
            ))
            break

    return ReviewResponse(findings=findings)


@app.post("/delivery-package", response_model=DeliveryPackageResponse, status_code=201)
async def create_delivery_package(payload: DeliveryPackageRequest) -> DeliveryPackageResponse:
    message_id = f"msg_{uuid.uuid4().hex}"
    correlation_id = payload.correlation_id or f"corr_{uuid.uuid4().hex}"
    created_at = datetime.now(timezone.utc)
    canonical = (
        f"recipient_label:{payload.recipient_label}\n"
        f"subject:{payload.subject}\n"
        f"message:{payload.message}"
    ).encode("utf-8")
    digest = hashlib.sha256(canonical).hexdigest()

    receipt = await transport.prepare_only(
        message_id=message_id,
        correlation_id=correlation_id,
        payload_sha256=digest,
    )
    event = StoredTelemetryEvent(
        message_id=message_id,
        correlation_id=correlation_id,
        event_type="prepared",
        provenance=receipt.provenance,
        observed_at=created_at,
    )
    store.register_package(
        message_id=message_id,
        correlation_id=correlation_id,
        payload_sha256=digest,
        initial_event=event,
    )
    return DeliveryPackageResponse(
        message_id=message_id,
        correlation_id=correlation_id,
        recipient_label=payload.recipient_label,
        subject=payload.subject,
        message_preview=payload.message[:240],
        payload_sha256=digest,
        status="prepared_not_sent",
        external_delivery=False,
        created_at=created_at,
    )


@app.post("/approve/{message_id}", response_model=ApprovalResponse)
def approve_package(
    message_id: str,
    approver_id: str = Header(alias="X-Approver-ID"),
    operator_token: str | None = Header(default=None, alias="X-Operator-Token"),
) -> ApprovalResponse:
    require_operator(operator_token)
    record = store.get(message_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Package not found.")
    approved_at = datetime.now(timezone.utc)
    event = StoredTelemetryEvent(
        message_id=record.message_id,
        correlation_id=record.correlation_id,
        event_type="approved",
        provenance="local_operator",
        observed_at=approved_at,
    )
    try:
        store.approve(message_id, event)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return ApprovalResponse(
        message_id=record.message_id,
        correlation_id=record.correlation_id,
        status="approved",
        approver_id=approver_id,
        approved_at=approved_at,
        approved_payload_sha256=record.payload_sha256,
    )


@app.post("/telemetry/event", response_model=TelemetryRecordResponse)
def record_local_telemetry(
    event: TelemetryEventInput,
    x_annaban_internal_key: str | None = Header(default=None, alias="X-Annaban-Internal-Key"),
) -> TelemetryRecordResponse:
    require_internal_key(x_annaban_internal_key)
    record = store.get(event.message_id)
    if record is None or record.correlation_id != event.correlation_id:
        raise HTTPException(status_code=404, detail="Matching package not found.")
    if event.event_type not in ("prepared", "approved"):
        raise HTTPException(
            status_code=403,
            detail="This endpoint accepts only local prepared/approved telemetry.",
        )
    if event.provenance not in ("local_annaban", "local_operator"):
        raise HTTPException(status_code=403, detail="Invalid local provenance.")
    raise HTTPException(
        status_code=409,
        detail="Lifecycle states are generated by package and approval operations.",
    )


@app.get("/telemetry/{message_id}", response_model=TelemetryRecordResponse)
def get_telemetry(message_id: str) -> TelemetryRecordResponse:
    record = store.get(message_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Telemetry record not found.")
    return telemetry_response(record)


@app.post("/webhooks/transport", response_model=TelemetryRecordResponse)
async def transport_webhook(
    request: Request,
    x_signature_timestamp: str | None = Header(default=None, alias="X-Signature-Timestamp"),
    x_signature_hmac_sha256: str | None = Header(default=None, alias="X-Signature-HMAC-SHA256"),
) -> TelemetryRecordResponse:
    raw_body = await request.body()
    try:
        verify_webhook_signature(
            secret=settings.webhook_signing_secret,
            timestamp_header=x_signature_timestamp,
            signature_header=x_signature_hmac_sha256,
            raw_body=raw_body,
            max_age_seconds=settings.webhook_max_age_seconds,
        )
        payload = TransportWebhookPayload.model_validate_json(raw_body)
    except WebhookSignatureError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid webhook payload.") from exc

    record = store.get(payload.message_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Unknown message_id.")
    if record.correlation_id != payload.correlation_id:
        raise HTTPException(status_code=409, detail="Correlation mismatch.")
    if not record.provider_message_id:
        raise HTTPException(
            status_code=409,
            detail="No verified provider dispatch binding exists; event cannot advance state.",
        )
    event = StoredTelemetryEvent(
        message_id=payload.message_id,
        correlation_id=payload.correlation_id,
        event_type=payload.event_type,
        provenance="external_webhook_signed",
        provider_event_id=payload.provider_event_id,
        provider_message_id=payload.provider_message_id,
        latency_ms=payload.latency_ms,
        error_code=payload.error_code,
        observed_at=payload.observed_at,
    )
    try:
        record, duplicate = store.append_provider_event(event)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return telemetry_response(record, duplicate)
