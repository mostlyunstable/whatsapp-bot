from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.session import get_db_session
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.message_repository import MessageRepository
from app.services.conversation_service import ConversationService
from app.services.whatsapp_client import WhatsAppClient
from app.services.excel_export_service import ExcelExportService


async def get_conversation_repository(
    db: AsyncSession = Depends(get_db_session)
) -> ConversationRepository:
    """Provide ConversationRepository instance bound to request's db session."""
    return ConversationRepository(db)


async def get_message_repository(
    db: AsyncSession = Depends(get_db_session)
) -> MessageRepository:
    """Provide MessageRepository instance bound to request's db session."""
    return MessageRepository(db)


async def get_conversation_service(
    conversation_repo: ConversationRepository = Depends(get_conversation_repository),
    message_repo: MessageRepository = Depends(get_message_repository)
) -> ConversationService:
    """Provide ConversationService orchestrator."""
    return ConversationService(conversation_repo, message_repo)


async def get_whatsapp_client() -> WhatsAppClient:
    """Provide WhatsAppClient singleton/instance."""
    return WhatsAppClient()


async def get_excel_export_service(
    message_repo: MessageRepository = Depends(get_message_repository)
) -> ExcelExportService:
    """Provide ExcelExportService instance."""
    return ExcelExportService(message_repo)
