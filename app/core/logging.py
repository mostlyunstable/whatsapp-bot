import contextvars
import logging
import sys
from typing import Optional
import structlog
from app.config.settings import settings

# Thread/Async-safe ContextVar to store request-specific correlation IDs
correlation_id_ctx: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("correlation_id", default=None)


def add_correlation_id(logger, method_name, event_dict):
    """Structlog processor that enriches log records with active correlation ID if set."""
    corr_id = correlation_id_ctx.get()
    if corr_id:
        event_dict["correlation_id"] = corr_id
    return event_dict


def setup_logging():
    """Configures structured logging for the application using structlog."""

    # Define processors based on environment
    processors = [
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        add_correlation_id,  # Add our custom correlation ID logging processor
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
    ]

    if settings.APP_ENV == "local":
        # Pretty console rendering for local development
        processors.append(structlog.dev.ConsoleRenderer())
    else:
        # JSON rendering for staging/production
        processors.append(structlog.processors.JSONRenderer())

    structlog.configure(
        processors=processors,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    # Configure the standard logging library to direct messages through structlog
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=logging.DEBUG if settings.DEBUG else logging.INFO,
    )

    # Reduce log noise from third-party libraries
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)


# Get logger instance
logger = structlog.get_logger("whatsapp_bot")
