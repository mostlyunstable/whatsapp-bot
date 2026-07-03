from fastapi import APIRouter, Query, Depends, Request, Response, status
from app.config.settings import settings
from app.core.logging import logger
from app.services.conversation_service import ConversationService
from app.api.deps import get_conversation_service
from pydantic import ValidationError
from app.schemas.whatsapp import WebhookPayload
from app.webhooks.signature_validator import verify_webhook_signature

router = APIRouter()


@router.get("/whatsapp")
async def verify_webhook(
    mode: str = Query(None, alias="hub.mode"),
    challenge: str = Query(None, alias="hub.challenge"),
    verify_token: str = Query(None, alias="hub.verify_token")
):
    """GET verification endpoint used by Meta to establish webhook tunnel."""
    logger.info("Received WhatsApp webhook verification request", mode=mode)

    if not settings.WHATSAPP_VERIFY_TOKEN:
        logger.error("WHATSAPP_VERIFY_TOKEN is not configured on server.")
        return Response(content="Verify token not configured", status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)

    if mode == "subscribe" and verify_token == settings.WHATSAPP_VERIFY_TOKEN:
        logger.info("Webhook verification successful")
        # Meta expects the challenge value returned as raw text
        return Response(content=challenge, media_type="text/plain", status_code=status.HTTP_200_OK)

    logger.warning("Webhook verification failed: token mismatch or incorrect mode", mode=mode, token=verify_token)
    return Response(content="Verification failed", status_code=status.HTTP_403_FORBIDDEN)


@router.post("/whatsapp")
async def receive_webhook(
    request: Request,
    payload: dict,
    conversation_service: ConversationService = Depends(get_conversation_service),
    signature_check: None = Depends(verify_webhook_signature)
):
    """POST callback endpoint where Meta pushes new messages and status updates."""
    logger.info("Received WhatsApp webhook event")

    # We catch any exception in the parsing/business layer to guarantee we return 200 OK.
    # If we return non-200 codes (like 500 or 422), Meta will pause or disable the webhook.
    try:
        try:
            validated_payload = WebhookPayload.model_validate(payload)
        except ValidationError as val_err:
            logger.error(
                "Webhook payload schema validation failed",
                error=str(val_err),
                payload=payload
            )
            return {"status": "error", "message": "Invalid webhook schema format"}

        await conversation_service.process_webhook_payload(validated_payload)
        return {"status": "success"}
    except Exception as e:
        logger.exception("Error processing webhook payload, suppressing and returning 200", error=str(e))
        return {"status": "error", "message": "Failed to process webhook payload but event acknowledged"}
