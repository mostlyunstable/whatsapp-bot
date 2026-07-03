from pydantic import BaseModel, Field
from typing import List, Optional, Any, Dict

# --- Incoming Webhook Pydantic Models ---


class Profile(BaseModel):
    name: Optional[str] = None


class Contact(BaseModel):
    profile: Optional[Profile] = None
    wa_id: str


class Metadata(BaseModel):
    display_phone_number: str
    phone_number_id: str

# Media sub-models


class MediaItem(BaseModel):
    id: str
    mime_type: Optional[str] = None
    sha256: Optional[str] = None
    caption: Optional[str] = None
    filename: Optional[str] = None

# Location sub-model


class LocationItem(BaseModel):
    latitude: float
    longitude: float
    name: Optional[str] = None
    address: Optional[str] = None

# Contact sub-model inside messages


class MessageContactName(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    formatted_name: str


class MessageContactPhone(BaseModel):
    phone: Optional[str] = None
    type: Optional[str] = None


class MessageContactItem(BaseModel):
    name: MessageContactName
    phones: List[MessageContactPhone] = []

# Interactive sub-model


class InteractiveReplyItem(BaseModel):
    id: str
    title: str
    description: Optional[str] = None


class InteractiveReply(BaseModel):
    type: str
    button_reply: Optional[InteractiveReplyItem] = None
    list_reply: Optional[InteractiveReplyItem] = None

# Text sub-model


class TextItem(BaseModel):
    body: str

# Message status update models


class ConversationOrigin(BaseModel):
    type: str


class WebhookConversation(BaseModel):
    id: str
    origin: Optional[ConversationOrigin] = None


class WebhookStatusError(BaseModel):
    code: int
    title: str
    message: Optional[str] = None


class WebhookStatus(BaseModel):
    id: str
    status: str  # sent, delivered, read, failed
    timestamp: str
    recipient_id: str
    conversation: Optional[WebhookConversation] = None
    errors: Optional[List[WebhookStatusError]] = None

# Main message model


class WebhookMessage(BaseModel):
    from_: str = Field(alias="from")
    id: str
    timestamp: str
    type: str  # text, image, document, audio, video, contacts, location, sticker, interactive, button
    text: Optional[TextItem] = None
    image: Optional[MediaItem] = None
    document: Optional[MediaItem] = None
    audio: Optional[MediaItem] = None
    video: Optional[MediaItem] = None
    sticker: Optional[MediaItem] = None
    location: Optional[LocationItem] = None
    contacts: Optional[List[MessageContactItem]] = None
    interactive: Optional[InteractiveReply] = None
    button: Optional[Dict[str, Any]] = None  # button quick replies

# Webhook changes and entries


class ChangeValue(BaseModel):
    messaging_product: str
    metadata: Metadata
    contacts: Optional[List[Contact]] = None
    messages: Optional[List[WebhookMessage]] = None
    statuses: Optional[List[WebhookStatus]] = None


class WebhookChange(BaseModel):
    value: ChangeValue
    field: str


class WebhookEntry(BaseModel):
    id: str
    changes: List[WebhookChange]


class WebhookPayload(BaseModel):
    object: str
    entry: List[WebhookEntry]


# --- Outgoing API Pydantic Models ---

class TextMessageRequest(BaseModel):
    recipient_phone: str
    body: str


class TemplateParameterValue(BaseModel):
    type: str  # "text", "currency", "date_time", "image", "document", "video"
    text: Optional[str] = None
    # Add support for other parameter types if needed


class TemplateComponent(BaseModel):
    type: str  # "header", "body", "button"
    parameters: List[TemplateParameterValue] = []


class TemplateMessageRequest(BaseModel):
    recipient_phone: str
    template_name: str
    language_code: str = "en_US"
    components: List[TemplateComponent] = []


class OutgoingMessageResponse(BaseModel):
    messaging_product: str
    contacts: List[Dict[str, str]]
    messages: List[Dict[str, str]]
