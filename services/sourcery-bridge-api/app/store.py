from dataclasses import dataclass, field

from app.schemas import LifecycleStatus, StoredTelemetryEvent


@dataclass
class PackageRecord:
    message_id: str
    correlation_id: str
    payload_sha256: str
    current_status: LifecycleStatus
    events: list[StoredTelemetryEvent] = field(default_factory=list)
    seen_provider_event_ids: set[str] = field(default_factory=set)
    provider_message_id: str | None = None


class TelemetryStore:
    """In-memory development store; not durable or multi-worker safe."""

    def __init__(self) -> None:
        self._packages: dict[str, PackageRecord] = {}
        self._provider_event_ids: set[str] = set()

    def register_package(
        self,
        *,
        message_id: str,
        correlation_id: str,
        payload_sha256: str,
        initial_event: StoredTelemetryEvent,
    ) -> PackageRecord:
        if message_id in self._packages:
            raise ValueError("message_id already exists")
        record = PackageRecord(
            message_id=message_id,
            correlation_id=correlation_id,
            payload_sha256=payload_sha256,
            current_status=initial_event.event_type,
            events=[initial_event],
        )
        self._packages[message_id] = record
        return record

    def get(self, message_id: str) -> PackageRecord | None:
        return self._packages.get(message_id)

    def approve(self, message_id: str, event: StoredTelemetryEvent) -> PackageRecord:
        record = self._packages.get(message_id)
        if record is None:
            raise KeyError("package not found")
        if record.current_status != "prepared":
            raise ValueError("only prepared packages can be approved")
        record.events.append(event)
        record.current_status = "approved"
        return record

    def append_provider_event(
        self, event: StoredTelemetryEvent
    ) -> tuple[PackageRecord, bool]:
        record = self._packages.get(event.message_id)
        if record is None:
            raise KeyError("unknown message_id")
        if record.correlation_id != event.correlation_id:
            raise ValueError("correlation_id mismatch")
        if not event.provider_event_id:
            raise ValueError("provider_event_id required")
        if event.provider_event_id in self._provider_event_ids:
            return record, True
        if not record.provider_message_id:
            # No verified dispatch binding exists in this scaffold.
            raise ValueError("provider message is not bound to a dispatch record")
        if event.provider_message_id != record.provider_message_id:
            raise ValueError("provider_message_id mismatch")

        allowed = {
            "transport_accepted": {"approved", "dispatch_attempted"},
            "delivery_confirmed": {"transport_accepted"},
            "reply_observed": {"delivery_confirmed", "transport_accepted"},
            "dispatch_failed": {"approved", "dispatch_attempted"},
        }
        if event.event_type not in allowed or record.current_status not in allowed[event.event_type]:
            raise ValueError("invalid lifecycle transition")

        self._provider_event_ids.add(event.provider_event_id)
        record.seen_provider_event_ids.add(event.provider_event_id)
        record.events.append(event)
        record.current_status = event.event_type
        return record, False
