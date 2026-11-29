from datetime import datetime, timezone
from typing import Literal, Protocol

from pydantic import BaseModel, Field


class TransportReceipt(BaseModel):
    message_id: str
    correlation_id: str
    status: Literal["prepared_not_sent", "blocked_unconfigured", "dispatch_failed"]
    provenance: Literal["local_annaban", "local_transport_client"]
    external_delivery: Literal[False] = False
    latency_ms: float = 0.0
    error_code: str | None = None
    observed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class TransportDisabledError(RuntimeError):
    """Raised when a caller attempts to transmit using the disabled adapter."""


class TransportAdapter(Protocol):
    @property
    def is_configured(self) -> bool: ...

    async def prepare_only(
        self, *, message_id: str, correlation_id: str, payload_sha256: str
    ) -> TransportReceipt: ...

    async def send(self, **kwargs: object) -> TransportReceipt: ...


class NoOpTransport:
    """Safe default. It has no network code and cannot send messages."""

    @property
    def is_configured(self) -> bool:
        return False

    async def prepare_only(
        self, *, message_id: str, correlation_id: str, payload_sha256: str
    ) -> TransportReceipt:
        return TransportReceipt(
            message_id=message_id,
            correlation_id=correlation_id,
            status="prepared_not_sent",
            provenance="local_annaban",
        )

    async def send(self, **kwargs: object) -> TransportReceipt:
        raise TransportDisabledError(
            "No outbound adapter is implemented; message remains prepared_not_sent."
        )
