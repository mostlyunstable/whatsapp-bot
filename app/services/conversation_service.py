import uuid
from sqlalchemy.exc import IntegrityError
from datetime import datetime, timezone
from typing import Optional, Sequence
from app.core.exceptions import ConversationNotFoundError
from app.core.logging import logger
from app.models.conversation import Conversation
from app.models.message import Message
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.message_repository import MessageRepository
from app.schemas.whatsapp import WebhookPayload, WebhookMessage, WebhookStatus


class ConversationService:
    """Orchestrator for managing Conversations and Messages database entities."""

    def __init__(
        self,
        conversation_repo: ConversationRepository,
        message_repo: MessageRepository
    ):
        self.conversation_repo = conversation_repo
        self.message_repo = message_repo

    async def get_all_conversations(self, skip: int = 0, limit: int = 100) -> Sequence[Conversation]:
        """Retrieve all conversations with pagination."""
        return await self.conversation_repo.get_all_with_messages(skip=skip, limit=limit)

    async def get_conversation_by_id(self, conv_id: uuid.UUID) -> Conversation:
        """Retrieve a specific conversation by internal UUID."""
        conv = await self.conversation_repo.get_with_messages(conv_id)
        if not conv:
            raise ConversationNotFoundError(f"Conversation with ID {conv_id} not found.")
        return conv

    async def get_conversation_by_phone(self, phone: str) -> Conversation:
        """Retrieve or create a conversation by customer phone number."""
        conv = await self.conversation_repo.get_by_phone_number(phone)
        if not conv:
            conv = Conversation(customer_phone_number=phone)
            try:
                conv = await self.conversation_repo.create(conv)
                logger.info("Created new database conversation", phone=phone, internal_id=str(conv.id))
            except IntegrityError:
                await self.conversation_repo.db.rollback()
                conv = await self.conversation_repo.get_by_phone_number(phone)
                if not conv:
                    raise
        return conv

    async def save_outgoing_message(
        self,
        customer_phone_number: str,
        whatsapp_message_id: str,
        message_type: str,
        content: Optional[str] = None,
        media_url: Optional[str] = None,
        media_mime_type: Optional[str] = None,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
        location_name: Optional[str] = None,
        location_address: Optional[str] = None,
        metadata_fields: Optional[dict] = None
    ) -> Message:
        """Create and store an outgoing message record in the database."""
        # Find or create conversation
        conversation = await self.get_conversation_by_phone(customer_phone_number)

        message = Message(
            conversation_id=conversation.id,
            whatsapp_message_id=whatsapp_message_id,
            direction="outgoing",
            message_type=message_type,
            content=content,
            media_url=media_url,
            media_mime_type=media_mime_type,
            latitude=latitude,
            longitude=longitude,
            location_name=location_name,
            location_address=location_address,
            delivery_status="sent",
            timestamp=datetime.now(timezone.utc),
            metadata_fields=metadata_fields
        )

        stored_message = await self.message_repo.create(message)
        await self.message_repo.db.commit()
        logger.info(
            "Saved outgoing message to database",
            message_id=whatsapp_message_id,
            db_id=str(stored_message.id)
        )
        return stored_message

    async def process_webhook_payload(self, payload: WebhookPayload) -> None:
        """Main entry point to parse and process Meta's batched webhook payload.

        Processes and commits each message and status update individually to ensure
        transactional isolation. If one item fails, its transaction is rolled back
        without affecting other valid records in the batch.
        """
        logger.info("Processing webhook payload changes")

        for entry in payload.entry:
            for change in entry.changes:
                value = change.value

                # 1. Process contacts list (to capture customer profile names)
                contact_names = {}
                if value.contacts:
                    for contact in value.contacts:
                        name = contact.profile.name if contact.profile else None
                        contact_names[contact.wa_id] = name

                # 2. Process incoming messages (isolated transaction per message)
                if value.messages:
                    for raw_msg in value.messages:
                        try:
                            await self._process_incoming_message(raw_msg, contact_names)
                            await self.conversation_repo.db.commit()
                            logger.info("Successfully processed and committed message item", message_id=raw_msg.id)
                        except Exception as e:
                            logger.exception(
                                "Failed to process message item, rolling back",
                                message_id=raw_msg.id,
                                error=str(e)
                            )
                            await self.conversation_repo.db.rollback()

                # 3. Process delivery status updates (isolated transaction per status)
                if value.statuses:
                    for raw_status in value.statuses:
                        try:
                            await self._process_status_update(raw_status)
                            await self.conversation_repo.db.commit()
                            logger.info("Successfully processed and committed status item", status_id=raw_status.id)
                        except Exception as e:
                            logger.exception(
                                "Failed to process status item, rolling back",
                                status_id=raw_status.id,
                                error=str(e)
                            )
                            await self.conversation_repo.db.rollback()

    async def _process_incoming_message(
        self,
        raw_msg: WebhookMessage,
        contact_names: dict
    ) -> None:
        """Parse one incoming WhatsApp message and persist it to PostgreSQL."""
        phone_number = raw_msg.from_
        profile_name = contact_names.get(phone_number)

        # Retrieve or create conversation
        conversation = await self.get_conversation_by_phone(phone_number)

        # Update name if received
        if profile_name and conversation.customer_name != profile_name:
            conversation.customer_name = profile_name
            await self.conversation_repo.update(conversation, {"customer_name": profile_name})
            logger.info("Updated customer profile name", phone=phone_number, name=profile_name)

        # Parse message content according to message type
        content = None
        media_url = None
        media_mime_type = None
        latitude = None
        longitude = None
        location_name = None
        location_address = None

        msg_type = raw_msg.type

        if msg_type == "text" and raw_msg.text:
            content = raw_msg.text.body
        elif msg_type == "image" and raw_msg.image:
            # We store the WhatsApp Media ID as the media_url, plus caption as content
            content = raw_msg.image.caption
            media_url = raw_msg.image.id
            media_mime_type = raw_msg.image.mime_type
        elif msg_type == "document" and raw_msg.document:
            content = raw_msg.document.filename or raw_msg.document.caption
            media_url = raw_msg.document.id
            media_mime_type = raw_msg.document.mime_type
        elif msg_type == "audio" and raw_msg.audio:
            content = "Audio Message"
            media_url = raw_msg.audio.id
            media_mime_type = raw_msg.audio.mime_type
        elif msg_type == "video" and raw_msg.video:
            content = raw_msg.video.caption or "Video Message"
            media_url = raw_msg.video.id
            media_mime_type = raw_msg.video.mime_type
        elif msg_type == "sticker" and raw_msg.sticker:
            content = "Sticker Message"
            media_url = raw_msg.sticker.id
            media_mime_type = raw_msg.sticker.mime_type
        elif msg_type == "location" and raw_msg.location:
            loc = raw_msg.location
            latitude = loc.latitude
            longitude = loc.longitude
            location_name = loc.name
            location_address = loc.address
            content = f"Location Pin: {location_name or ''} {location_address or ''}".strip()
        elif msg_type == "contacts" and raw_msg.contacts:
            contact_summaries = []
            for c in raw_msg.contacts:
                phones = ", ".join([p.phone for p in c.phones if p.phone])
                contact_summaries.append(f"{c.name.formatted_name} ({phones})")
            content = f"Contacts: {'; '.join(contact_summaries)}"
        elif msg_type == "interactive" and raw_msg.interactive:
            inter = raw_msg.interactive
            if inter.type == "button_reply" and inter.button_reply:
                content = inter.button_reply.title
            elif inter.type == "list_reply" and inter.list_reply:
                content = f"{inter.list_reply.title}: {inter.list_reply.description or ''}".strip()
            else:
                content = "Interactive Choice"
        elif msg_type == "button" and raw_msg.button:
            # Button quick reply
            content = raw_msg.button.get("text", "Quick Reply Button")
        else:
            content = f"Unsupported message type: {msg_type}"

        # Check if message already exists (de-duplication)
        existing_msg = await self.message_repo.get_by_whatsapp_message_id(raw_msg.id)
        if existing_msg:
            logger.info("Message already processed. Skipping.", message_id=raw_msg.id)
            return

        # Parse WhatsApp standard epoch timestamp
        ts_epoch = int(raw_msg.timestamp)
        timestamp_dt = datetime.fromtimestamp(ts_epoch, tz=timezone.utc)

        # Create message record
        message = Message(
            conversation_id=conversation.id,
            whatsapp_message_id=raw_msg.id,
            direction="incoming",
            message_type=msg_type,
            content=content,
            media_url=media_url,
            media_mime_type=media_mime_type,
            latitude=latitude,
            longitude=longitude,
            location_name=location_name,
            location_address=location_address,
            delivery_status="read",  # incoming messages are inherently read by the business bot
            timestamp=timestamp_dt,
            metadata_fields=raw_msg.model_dump()
        )

        await self.message_repo.create(message)
        logger.info(
            "Processed incoming message",
            phone=phone_number,
            type=msg_type,
            message_id=raw_msg.id
        )

    async def _process_status_update(self, raw_status: WebhookStatus) -> None:
        """Process message status callbacks (sent, delivered, read, failed) from Meta."""
        # Find the message by Meta message ID
        message = await self.message_repo.get_by_whatsapp_message_id(raw_status.id)
        if not message:
            logger.warning(
                "Status update received for unrecognized message ID",
                message_id=raw_status.id,
                status=raw_status.status
            )
            return

        # Fetch preloaded parent conversation relationship
        conversation = message.conversation

        # 1. Update the conversation billing window ID if available
        if raw_status.conversation and conversation:
            conv_meta_id = raw_status.conversation.id
            if conversation.whatsapp_conversation_id != conv_meta_id:
                await self.conversation_repo.update(conversation, {"whatsapp_conversation_id": conv_meta_id})
                logger.info(
                    "Updated WhatsApp Billing Conversation ID",
                    internal_id=str(conversation.id),
                    whatsapp_conversation_id=conv_meta_id
                )

        status_priority = {
            "sent": 1,
            "delivered": 2,
            "read": 3,
            "failed": 4
        }

        update_fields = {}
        current_status = message.delivery_status
        new_status = raw_status.status

        # Only update status if it is a progressive state (higher priority)
        if status_priority.get(new_status, 0) > status_priority.get(current_status, 0):
            update_fields["delivery_status"] = new_status

        # 2. Update error message if delivery failed
        if raw_status.status == "failed" and raw_status.errors:
            error_titles = [e.title for e in raw_status.errors]
            error_msg = "; ".join(error_titles)
            update_fields["error_message"] = error_msg
            logger.error("WhatsApp message delivery failed", message_id=raw_status.id, errors=error_msg)

        if update_fields:
            await self.message_repo.update(message, update_fields)
            logger.info(
                "Updated message delivery status",
                message_id=raw_status.id,
                status=new_status
            )
        else:
            logger.info(
                "Skipped redundant status update (out of order or duplicate)",
                message_id=raw_status.id,
                current=current_status,
                ignored=new_status
            )
