import hashlib
import hmac
import time


class WebhookSignatureError(ValueError):
    """Missing, malformed, stale, or invalid signature."""


def compute_webhook_signature(secret: str, timestamp: str, raw_body: bytes) -> str:
    signing_input = timestamp.encode("utf-8") + b"." + raw_body
    return hmac.new(
        secret.encode("utf-8"), signing_input, hashlib.sha256
    ).hexdigest()


def verify_webhook_signature(
    *,
    secret: str | None,
    timestamp_header: str | None,
    signature_header: str | None,
    raw_body: bytes,
    max_age_seconds: int = 300,
    now_epoch: float | None = None,
) -> None:
    if not secret:
        raise WebhookSignatureError("Webhook verification is not configured.")
    if not timestamp_header or not signature_header:
        raise WebhookSignatureError("Missing webhook timestamp or signature.")

    try:
        timestamp_value = float(timestamp_header)
    except ValueError as exc:
        raise WebhookSignatureError("Invalid timestamp format.") from exc

    if max_age_seconds <= 0:
        raise WebhookSignatureError("Invalid configured timestamp window.")
    current_time = time.time() if now_epoch is None else now_epoch
    if abs(current_time - timestamp_value) > max_age_seconds:
        raise WebhookSignatureError("Webhook timestamp outside allowed window.")

    expected = compute_webhook_signature(secret, timestamp_header, raw_body)
    provided = signature_header.removeprefix("sha256=").strip().lower()
    if not hmac.compare_digest(expected, provided):
        raise WebhookSignatureError("Webhook signature verification failed.")
