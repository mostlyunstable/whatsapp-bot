import uuid
from typing import List
from fastapi import APIRouter, Depends, Query, HTTPException, status
from app.api.deps import get_conversation_service, get_whatsapp_client
from app.core.exceptions import WhatsAppBotException
from app.core.logging import logger
from app.schemas.conversation import (
    ConversationResponse,
    ConversationWithMessagesResponse,
    MessageResponse,
    SendMessageRequest
)
from app.services.conversation_service import ConversationService
from app.services.whatsapp_client import WhatsAppClient

router = APIRouter()


@router.get("", response_model=List[ConversationResponse])
async def list_conversations(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    conversation_service: ConversationService = Depends(get_conversation_service)
):
    """Retrieve all conversations sorted by latest update timestamp."""
    conversations = await conversation_service.get_all_conversations(skip=skip, limit=limit)
    return conversations


@router.get("/{conversation_id}", response_model=ConversationWithMessagesResponse)
async def get_conversation(
    conversation_id: uuid.UUID,
    conversation_service: ConversationService = Depends(get_conversation_service)
):
    """Retrieve details of a single conversation, preloading all chronological messages."""
    try:
        conversation = await conversation_service.get_conversation_by_id(conversation_id)
        return conversation
    except WhatsAppBotException as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)


@router.post("/{conversation_id}/messages", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
async def send_message(
    conversation_id: uuid.UUID,
    payload: SendMessageRequest,
    conversation_service: ConversationService = Depends(get_conversation_service),
    whatsapp_client: WhatsAppClient = Depends(get_whatsapp_client)
):
    """Send an outgoing WhatsApp message to the customer of a conversation, persisting it to DB."""
    try:
        # Fetch conversation to get customer's phone number
        conversation = await conversation_service.get_conversation_by_id(conversation_id)
        recipient_phone = conversation.customer_phone_number

        logger.info(
            "Initiating manual message dispatch",
            conversation_id=str(conversation_id),
            phone=recipient_phone,
            type=payload.message_type
        )

        meta_response = None

        # Dispatch outbound request according to payload parameters
        mtype = payload.message_type.lower()

        if mtype == "text":
            if not payload.content:
                raise HTTPException(status_code=400, detail="content body is required for text messages.")
            meta_response = await whatsapp_client.send_text(
                to=recipient_phone,
                body=payload.content
            )
        elif mtype in ["image", "document", "audio", "video", "sticker"]:
            if not payload.media_id and not payload.media_url:
                raise HTTPException(status_code=400, detail="Either media_id or media_url is required.")
            meta_response = await whatsapp_client.send_media(
                to=recipient_phone,
                media_type=mtype,
                media_id=payload.media_id,
                media_link=payload.media_url,
                caption=payload.content,
                filename=payload.location_address  # Re-use location_address for filename
            )
        elif mtype == "location":
            if payload.latitude is None or payload.longitude is None:
                raise HTTPException(
                    status_code=400, detail="latitude and longitude are required for location messages.")
            meta_response = await whatsapp_client.send_location(
                to=recipient_phone,
                latitude=payload.latitude,
                longitude=payload.longitude,
                name=payload.location_name,
                address=payload.location_address
            )
        elif mtype == "template":
            if not payload.template_name:
                raise HTTPException(status_code=400, detail="template_name is required for template messages.")
            meta_response = await whatsapp_client.send_template(
                to=recipient_phone,
                template_name=payload.template_name,
                language_code=payload.language_code or "en_US",
                components=payload.template_components
            )
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported message type: {payload.message_type}")

        # Extract Meta Message ID from the response payload
        whatsapp_message_id = meta_response.get("messages", [{}])[0].get("id", f"mock-{uuid.uuid4()}")

        # Save outgoing message to database
        stored_message = await conversation_service.save_outgoing_message(
            customer_phone_number=recipient_phone,
            whatsapp_message_id=whatsapp_message_id,
            message_type=mtype,
            content=payload.content,
            media_url=payload.media_url or payload.media_id,
            media_mime_type=payload.media_mime_type,
            latitude=payload.latitude,
            longitude=payload.longitude,
            location_name=payload.location_name,
            location_address=payload.location_address,
            metadata_fields=meta_response
        )

        return stored_message

    except WhatsAppBotException as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)
    except Exception as e:
        logger.exception("Unexpected error sending outgoing message", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))
