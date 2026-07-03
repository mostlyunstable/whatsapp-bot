from fastapi import APIRouter
from app.api.v1.endpoints import webhooks, conversations, export

api_router = APIRouter()

api_router.include_router(webhooks.router, prefix="/webhooks", tags=["Webhooks"])
api_router.include_router(conversations.router, prefix="/conversations", tags=["Conversations"])
api_router.include_router(export.router, prefix="/export", tags=["Export"])
