import asyncio
import httpx
from typing import Dict, Any, Optional, List
from app.config.settings import settings
from app.core.exceptions import WhatsAppDisabledError, WhatsAppAPIError
from app.core.logging import logger


class WhatsAppClient:
    """Client for executing calls against the official Meta WhatsApp Business Cloud API."""

    _client: Optional[httpx.AsyncClient] = None

    def __init__(self):
        self.api_version = "v20.0"
        self.base_url = f"https://graph.facebook.com/{self.api_version}"

    @classmethod
    def get_client(cls) -> httpx.AsyncClient:
        """Fetch or initialize the shared persistent HTTPX AsyncClient."""
        if cls._client is None or cls._client.is_closed:
            cls._client = httpx.AsyncClient(timeout=10.0)
        return cls._client

    @classmethod
    async def close_client(cls) -> None:
        """Close the shared HTTPX AsyncClient session on shutdown."""
        if cls._client and not cls._client.is_closed:
            logger.info("Closing WhatsAppClient shared HTTP session")
            await cls._client.aclose()
            cls._client = None

    def _get_headers(self) -> Dict[str, str]:
        """Generate headers for Meta API requests."""
        if not settings.is_whatsapp_enabled:
            raise WhatsAppDisabledError()
        return {
            "Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}",
            "Content-Type": "application/json"
        }

    async def _send_request(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Perform POST call against WhatsApp message endpoint with connection pooling and retries."""
        if not settings.is_whatsapp_enabled:
            logger.warning("WhatsApp integration is disabled. Request not sent.", payload=payload)
            raise WhatsAppDisabledError()

        url = f"{self.base_url}/{settings.WHATSAPP_PHONE_NUMBER_ID}/messages"
        headers = self._get_headers()

        logger.info("Sending outgoing WhatsApp message request", recipient=payload.get("to"), type=payload.get("type"))

        max_retries = 3
        backoff_factor = 2.0  # seconds

        for attempt in range(1, max_retries + 1):
            try:
                client = self.get_client()
                response = await client.post(url, json=payload, headers=headers)

                # Retry on rate limiting (429) or transient server errors (5xx)
                if response.status_code == 429 or response.status_code >= 500:
                    if attempt == max_retries:
                        response.raise_for_status()

                    sleep_time = backoff_factor ** attempt
                    logger.warning(
                        "Transient failure from Meta API. Retrying...",
                        attempt=attempt,
                        status_code=response.status_code,
                        sleep_seconds=sleep_time
                    )
                    await asyncio.sleep(sleep_time)
                    continue

                # Immediately fail on client-side errors (except 429)
                if response.status_code >= 400:
                    error_data = {}
                    try:
                        error_data = response.json()
                    except ValueError:
                        pass

                    error_msg = error_data.get("error", {}).get("message", "Unknown Meta API error")
                    logger.error(
                        "WhatsApp API client error",
                        status_code=response.status_code,
                        error=error_msg,
                        response=error_data
                    )
                    raise WhatsAppAPIError(
                        message=f"Meta API Error: {error_msg}",
                        status_code=response.status_code,
                        error_data=error_data
                    )

                response_data = response.json()
                logger.info(
                    "WhatsApp message sent successfully",
                    message_id=response_data.get("messages", [{}])[0].get("id"),
                    recipient=payload.get("to")
                )
                return response_data

            except httpx.RequestError as exc:
                if attempt == max_retries:
                    logger.error("HTTP request error contacting Meta API on final attempt", error=str(exc))
                    raise WhatsAppAPIError(
                        message=f"Network error calling WhatsApp API: {str(exc)}",
                        status_code=503
                    )

                sleep_time = backoff_factor ** attempt
                logger.warning(
                    "Network error contacting Meta API. Retrying...",
                    attempt=attempt,
                    error=str(exc),
                    sleep_seconds=sleep_time
                )
                await asyncio.sleep(sleep_time)

        raise WhatsAppAPIError(message="Failed to contact WhatsApp API after multiple retries", status_code=504)

    async def send_text(self, to: str, body: str, preview_url: bool = False) -> Dict[str, Any]:
        """Send a standard text message."""
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "text",
            "text": {
                "preview_url": preview_url,
                "body": body
            }
        }
        return await self._send_request(payload)

    async def send_media(
        self,
        to: str,
        media_type: str,
        media_id: Optional[str] = None,
        media_link: Optional[str] = None,
        caption: Optional[str] = None,
        filename: Optional[str] = None
    ) -> Dict[str, Any]:
        """Send media (image, video, document, audio, sticker) using either a media ID or absolute link."""
        media_object: Dict[str, Any] = {}
        if media_id:
            media_object["id"] = media_id
        elif media_link:
            media_object["link"] = media_link
        else:
            raise ValueError("Either media_id or media_link must be provided.")

        if caption and media_type in ["image", "video", "document"]:
            media_object["caption"] = caption
        if filename and media_type == "document":
            media_object["filename"] = filename

        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": media_type,
            media_type: media_object
        }
        return await self._send_request(payload)

    async def send_location(
        self,
        to: str,
        latitude: float,
        longitude: float,
        name: Optional[str] = None,
        address: Optional[str] = None
    ) -> Dict[str, Any]:
        """Send a location pins message."""
        location_object: Dict[str, Any] = {
            "latitude": latitude,
            "longitude": longitude
        }
        if name:
            location_object["name"] = name
        if address:
            location_object["address"] = address

        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "location",
            "location": location_object
        }
        return await self._send_request(payload)

    async def send_interactive_buttons(
        self,
        to: str,
        body_text: str,
        buttons: List[Dict[str, str]],
        header_text: Optional[str] = None,
        footer_text: Optional[str] = None
    ) -> Dict[str, Any]:
        """Send interactive quick reply buttons (max 3)."""
        formatted_buttons = []
        for btn in buttons:
            formatted_buttons.append({
                "type": "reply",
                "reply": {
                    "id": btn["id"],
                    "title": btn["title"]
                }
            })

        interactive = {
            "type": "button",
            "body": {"text": body_text},
            "action": {"buttons": formatted_buttons}
        }
        if header_text:
            interactive["header"] = {"type": "text", "text": header_text}
        if footer_text:
            interactive["footer"] = {"type": "text", "text": footer_text}

        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "interactive",
            "interactive": interactive
        }
        return await self._send_request(payload)

    async def send_interactive_list(
        self,
        to: str,
        body_text: str,
        button_label: str,
        sections: List[Dict[str, Any]],
        header_text: Optional[str] = None,
        footer_text: Optional[str] = None
    ) -> Dict[str, Any]:
        """Send an interactive list message."""
        interactive = {
            "type": "list",
            "body": {"text": body_text},
            "action": {
                "button": button_label,
                "sections": sections
            }
        }
        if header_text:
            interactive["header"] = {"type": "text", "text": header_text}
        if footer_text:
            interactive["footer"] = {"type": "text", "text": footer_text}

        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "interactive",
            "interactive": interactive
        }
        return await self._send_request(payload)

    async def send_template(
        self,
        to: str,
        template_name: str,
        language_code: str = "en_US",
        components: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """Send a pre-approved message template."""
        template: Dict[str, Any] = {
            "name": template_name,
            "language": {"code": language_code}
        }
        if components:
            template["components"] = components

        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "template",
            "template": template
        }
        return await self._send_request(payload)
