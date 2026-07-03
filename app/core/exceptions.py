from typing import Optional


class WhatsAppBotException(Exception):
    """Base exception for all application errors."""

    def __init__(self, message: str, status_code: int = 500):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class WhatsAppDisabledError(WhatsAppBotException):
    """Raised when an action is attempted but WhatsApp credentials are missing."""

    def __init__(self, message: str = "WhatsApp integration is currently disabled due to missing configuration."):
        super().__init__(message, status_code=400)


class WhatsAppAPIError(WhatsAppBotException):
    """Raised when Meta's WhatsApp API returns an error response."""

    def __init__(self, message: str, status_code: int = 502, error_data: Optional[dict] = None):
        super().__init__(message, status_code)
        self.error_data = error_data or {}


class SignatureVerificationError(WhatsAppBotException):
    """Raised when Webhook signature verification fails."""

    def __init__(self, message: str = "Invalid webhook signature."):
        super().__init__(message, status_code=401)


class ConversationNotFoundError(WhatsAppBotException):
    """Raised when a conversation is not found in the database."""

    def __init__(self, message: str = "Conversation not found."):
        super().__init__(message, status_code=404)


class ExcelExportError(WhatsAppBotException):
    """Raised when the Excel export service encounters an error."""

    def __init__(self, message: str, status_code: int = 500):
        super().__init__(message, status_code)
