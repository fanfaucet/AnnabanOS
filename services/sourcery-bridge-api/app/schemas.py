from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


LifecycleStatus = Literal[
    "prepared",
    "approved",
    "dispatch_attempted",
    "transport_accepted",
    "delivery_confirmed",
    "reply_observed",
    "blocked_unconfigured",
    "dispatch_failed",
]
LocalStatus = Literal["prepared", "approved"]
ProviderStatus = Literal[
    "transport_accepted", "delivery_confirmed", "reply_observed", "dispatch_failed"
]


class HealthResponse(BaseModel):
    status: Literal["ok"]
    transport_enabled: Literal[False]
    sourcery_integration: Literal["configured", "not_configured"]
    outbound_adapter: Literal["noop_only"]


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    transcript: str = Field(min_length=1, max_length=100_000)
    is_simulation: bool = True


class ReviewFinding(BaseModel):
    code: str
    severity: Literal["low", "medium", "high"]
    evidence: str
    recommended_correction: str


class ReviewResponse(BaseModel):
    review_type: Literal["local_rule_based"] = "local_rule_based"
    external_sourcery_review: Literal[False] = False
    findings: list[ReviewFinding]


class DeliveryPackageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recipient_label: str = Field(min_length=1, max_length=200)
    subject: str = Field(min_length=1, max_length=300)
    message: str = Field(min_length=1, max_length=20_000)
    correlation_id: str | None = Field(default=None, min_length=1, max_length=128)


class DeliveryPackageResponse(BaseModel):
    message_id: str
    correlation_id: str
    recipient_label: str
    subject: str
    message_preview: str
    payload_sha256: str
    schema_version: str = "1.0"
    status: Literal["prepared_not_sent"] = "prepared_not_sent"
    external_delivery: Literal[False] = False
    created_at: datetime


class ApprovalResponse(BaseModel):
    message_id: str
    correlation_id: str
    status: Literal["approved"]
    approver_id: str
    approved_at: datetime
    approved_payload_sha256: str


class TelemetryEventInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message_id: str = Field(min_length=1, max_length=128)
    correlation_id: str = Field(min_length=1, max_length=128)
    event_type: LifecycleStatus
    provenance: Literal["local_annaban", "local_operator"]
    provider_event_id: str | None = Field(default=None, max_length=256)
    provider_message_id: str | None = Field(default=None, max_length=256)
    latency_ms: float | None = Field(default=None, ge=0.0)
    retry_count: int = Field(default=0, ge=0)
    error_code: str | None = Field(default=None, max_length=128)
    observed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class StoredTelemetryEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message_id: str
    correlation_id: str
    event_type: LifecycleStatus
    provenance: Literal[
        "local_annaban", "local_operator", "external_webhook_signed"
    ]
    provider_event_id: str | None = None
    provider_message_id: str | None = None
    latency_ms: float | None = None
    retry_count: int = 0
    error_code: str | None = None
    observed_at: datetime


class TelemetryRecordResponse(BaseModel):
    message_id: str
    correlation_id: str
    current_status: LifecycleStatus
    payload_sha256: str | None = None
    duplicate_suppressed: bool = False
    events: list[StoredTelemetryEvent]


class TransportWebhookPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider_event_id: str = Field(min_length=1, max_length=256)
    message_id: str = Field(min_length=1, max_length=128)
    correlation_id: str = Field(min_length=1, max_length=128)
    event_type: ProviderStatus
    provider_message_id: str = Field(min_length=1, max_length=256)
    latency_ms: float | None = Field(default=None, ge=0.0)
    error_code: str | None = Field(default=None, max_length=128)
    observed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
