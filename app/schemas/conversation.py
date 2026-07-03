import uuid
from datetime import datetime
from typing import List, Optional, Any, Dict
from pydantic import BaseModel, ConfigDict, Field


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    whatsapp_message_id: str
    direction: str
    message_type: str
    content: Optional[str] = None
    media_url: Optional[str] = None
    media_mime_type: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    location_name: Optional[str] = None
    location_address: Optional[str] = None
    delivery_status: str
    error_message: Optional[str] = None
    timestamp: datetime
    metadata_fields: Optional[dict] = None


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    whatsapp_conversation_id: Optional[str] = None
    customer_phone_number: str
    customer_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ConversationWithMessagesResponse(ConversationResponse):
    model_config = ConfigDict(from_attributes=True)

    messages: List[MessageResponse] = []


class SendMessageRequest(BaseModel):
    message_type: str = Field(
        ...,
        description="Message type: text, image, document, audio, video, sticker, location, template"
    )
    content: Optional[str] = Field(None, description="The text body of the message, caption for media, etc.")
    media_url: Optional[str] = Field(None, description="Public direct URL to the media file")
    media_id: Optional[str] = Field(None, description="Meta media object ID")
    media_mime_type: Optional[str] = Field(None, description="MIME type of the media")
    latitude: Optional[float] = Field(None, description="Latitude for location pins")
    longitude: Optional[float] = Field(None, description="Longitude for location pins")
    location_name: Optional[str] = Field(None, description="Location title")
    location_address: Optional[str] = Field(None, description="Location address")
    template_name: Optional[str] = Field(None, description="Name of the WhatsApp message template")
    language_code: Optional[str] = Field("en_US", description="Language code for template")
    template_components: Optional[List[Dict[str, Any]]] = Field(
        None, description="Dynamic parameters for template components")
