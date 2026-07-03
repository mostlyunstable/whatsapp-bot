import uuid
from datetime import datetime
from typing import Optional, Sequence
from sqlalchemy import select
from sqlalchemy.orm import joinedload
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.message import Message
from app.models.conversation import Conversation
from app.repositories.base import BaseRepository


class MessageRepository(BaseRepository[Message]):
    def __init__(self, db: AsyncSession):
        super().__init__(Message, db)

    async def get_by_whatsapp_message_id(self, wa_msg_id: str) -> Optional[Message]:
        """Fetch a message by Meta's unique WhatsApp Message ID, eagerly loading its conversation."""
        query = (
            select(Message)
            .options(joinedload(Message.conversation))
            .where(Message.whatsapp_message_id == wa_msg_id)
        )
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_by_conversation_id(self, conv_id: uuid.UUID) -> Sequence[Message]:
        """Fetch all messages inside a specific conversation, ordered chronologically."""
        query = (
            select(Message)
            .where(Message.conversation_id == conv_id)
            .order_by(Message.timestamp.asc())
        )
        result = await self.db.execute(query)
        return result.scalars().all()

    async def get_messages_for_export(
        self,
        customer_phone_number: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Sequence[Message]:
        """Fetch messages joined with their conversations, filtered by phone number and date range."""
        query = (
            select(Message)
            .join(Message.conversation)
            .options(joinedload(Message.conversation))
            .order_by(Message.timestamp.asc())
        )

        if customer_phone_number:
            query = query.where(Conversation.customer_phone_number == customer_phone_number)

        if start_date:
            query = query.where(Message.timestamp >= start_date)

        if end_date:
            query = query.where(Message.timestamp <= end_date)

        result = await self.db.execute(query)
        return result.scalars().all()
