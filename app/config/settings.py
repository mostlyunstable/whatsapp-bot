from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    APP_NAME: str = "WhatsApp Business Bot"
    APP_ENV: str = "local"
    DEBUG: bool = True

    # WhatsApp API configurations (can be optional, enabling graceful fallback)
    WHATSAPP_ACCESS_TOKEN: Optional[str] = None
    WHATSAPP_PHONE_NUMBER_ID: Optional[str] = None
    WHATSAPP_VERIFY_TOKEN: Optional[str] = None
    META_APP_SECRET: Optional[str] = None

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@db:5432/whatsapp_bot"

    # Excel export configurations
    EXCEL_EXPORT_PATH: str = "exports/conversations.xlsx"

    # Monitoring & Error Tracking
    SENTRY_DSN: Optional[str] = None

    @property
    def is_whatsapp_enabled(self) -> bool:
        """Checks if all WhatsApp configurations are provided to enable outbound communication."""
        return all([
            self.WHATSAPP_ACCESS_TOKEN,
            self.WHATSAPP_PHONE_NUMBER_ID,
            self.WHATSAPP_VERIFY_TOKEN,
            self.META_APP_SECRET
        ])

    @property
    def export_dir(self) -> Path:
        """Returns the base export directory path."""
        path = Path(self.EXCEL_EXPORT_PATH).parent
        return path


# Initialize settings singleton
settings = Settings()
