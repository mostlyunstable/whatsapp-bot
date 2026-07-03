from __future__ import annotations
import uuid
from datetime import datetime
from typing import Optional, TYPE_CHECKING
if TYPE_CHECKING:
    from app.models.conversation import Conversation
from sqlalchemy import String, DateTime, Text, Float, JSON, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False
    )
    whatsapp_message_id: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False
    )
    direction: Mapped[str] = mapped_column(
        String(20),  # "incoming" or "outgoing"
        nullable=False
    )
    message_type: Mapped[str] = mapped_column(
        String(50),  # text, image, document, audio, video, contacts, location, sticker, interactive, template
        nullable=False
    )
    content: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True
    )
    media_url: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True
    )
    media_mime_type: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True
    )
    latitude: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True
    )
    longitude: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True
    )
    location_name: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True
    )
    location_address: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True
    )
    delivery_status: Mapped[str] = mapped_column(
        String(20),  # "sent", "delivered", "read", "failed"
        default="sent",
        nullable=False
    )
    error_message: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )
    metadata_fields: Mapped[Optional[dict]] = mapped_column(
        JSON,
        name="metadata",  # store in a column named "metadata"
        nullable=True
    )

    # Relationships
    conversation: Mapped["Conversation"] = relationship(
        "Conversation",
        back_populates="messages"
    )
