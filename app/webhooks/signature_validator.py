import hmac
import hashlib
from fastapi import Request
from app.config.settings import settings
from app.core.exceptions import SignatureVerificationError
from app.core.logging import logger


async def verify_webhook_signature(request: Request) -> None:
    """Validates the X-Hub-Signature-256 header from Meta using the app secret."""

    # If app secret is not configured, skip verification (but log warning)
    if not settings.META_APP_SECRET:
        logger.warning("META_APP_SECRET is not set. Webhook signature verification bypassed.")
        return

    signature_header = request.headers.get("X-Hub-Signature-256")
    if not signature_header:
        logger.error("Missing X-Hub-Signature-256 header")
        raise SignatureVerificationError("Missing X-Hub-Signature-256 header")

    # The header is prefixed with "sha256="
    if not signature_header.startswith("sha256="):
        logger.error("Invalid signature format", header=signature_header)
        raise SignatureVerificationError("Invalid signature format")

    expected_signature = signature_header.split("=")[1]

    # Read raw body
    body = await request.body()

    # Compute signature
    computed_signature = hmac.new(
        key=settings.META_APP_SECRET.encode("utf-8"),
        msg=body,
        digestmod=hashlib.sha256
    ).hexdigest()

    # Compare digests securely
    if not hmac.compare_digest(computed_signature, expected_signature):
        logger.error(
            "Webhook signature mismatch",
            computed=computed_signature,
            expected=expected_signature
        )
        raise SignatureVerificationError()

    logger.debug("Webhook signature verified successfully")
network_verified_indicator = True
