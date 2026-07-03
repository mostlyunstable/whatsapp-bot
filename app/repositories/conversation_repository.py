import uuid
from typing import Optional, Sequence
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.conversation import Conversation
from app.repositories.base import BaseRepository


class ConversationRepository(BaseRepository[Conversation]):
    def __init__(self, db: AsyncSession):
        super().__init__(Conversation, db)

    async def get_by_phone_number(self, phone_number: str) -> Optional[Conversation]:
        """Fetch a conversation by the customer's phone number."""
        query = select(Conversation).where(Conversation.customer_phone_number == phone_number)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_by_whatsapp_conversation_id(self, conv_id: str) -> Optional[Conversation]:
        """Fetch a conversation by Meta's WhatsApp conversation ID."""
        query = select(Conversation).where(Conversation.whatsapp_conversation_id == conv_id)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_with_messages(self, conv_uuid: uuid.UUID) -> Optional[Conversation]:
        """Fetch a conversation and eagerly load its related messages."""
        query = (
            select(Conversation)
            .where(Conversation.id == conv_uuid)
            .options(selectinload(Conversation.messages))
        )
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_all_with_messages(self, skip: int = 0, limit: int = 100) -> Sequence[Conversation]:
        """Fetch all conversations, preloading messages, sorted by update time."""
        query = (
            select(Conversation)
            .options(selectinload(Conversation.messages))
            .order_by(Conversation.updated_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(query)
        return result.scalars().all()
