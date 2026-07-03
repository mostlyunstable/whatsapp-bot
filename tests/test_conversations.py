import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.models.conversation import Conversation
from app.models.message import Message


@pytest.mark.asyncio
async def test_list_conversations(client: TestClient, db_session):
    """GET conversations lists all database conversations correctly."""
    # Pre-populate some conversations
    conv1 = Conversation(customer_phone_number="15555555551", customer_name="User One")
    conv2 = Conversation(customer_phone_number="15555555552", customer_name="User Two")
    db_session.add(conv1)
    db_session.add(conv2)
    await db_session.commit()

    response = client.get("/api/v1/conversations")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    assert data[0]["customer_phone_number"] in ["15555555551", "15555555552"]


@pytest.mark.asyncio
async def test_get_conversation_by_id(client: TestClient, db_session):
    """GET conversation by UUID returns detail schema with chronological messages."""
    conv = Conversation(customer_phone_number="15555555553", customer_name="User Three")
    db_session.add(conv)
    await db_session.commit()
    await db_session.refresh(conv)

    response = client.get(f"/api/v1/conversations/{conv.id}")
    assert response.status_code == 200
    data = response.json()
    assert data["customer_phone_number"] == "15555555553"
    assert data["messages"] == []


@pytest.mark.asyncio
async def test_send_outgoing_message_success(client: TestClient, db_session):
    """POST messages successfully sends text through Meta client and saves record."""
    conv = Conversation(customer_phone_number="15555555554", customer_name="User Four")
    db_session.add(conv)
    await db_session.commit()
    await db_session.refresh(conv)

    mock_send_response = {
        "messaging_product": "whatsapp",
        "contacts": [{"input": "15555555554", "wa_id": "15555555554"}],
        "messages": [{"id": "wamid.mock_sent_msg_999"}]
    }

    # Patch the WhatsAppClient send_text call
    with patch("app.services.whatsapp_client.WhatsAppClient.send_text", new_callable=AsyncMock) as mock_send:
        mock_send.return_value = mock_send_response

        response = client.post(
            f"/api/v1/conversations/{conv.id}/messages",
            json={
                "message_type": "text",
                "content": "Hello customer!"
            }
        )

        assert response.status_code == 201
        data = response.json()
        assert data["whatsapp_message_id"] == "wamid.mock_sent_msg_999"
        assert data["content"] == "Hello customer!"
        assert data["direction"] == "outgoing"

        # Verify db persistence
        result = await db_session.execute(
            select(Message).where(Message.whatsapp_message_id == "wamid.mock_sent_msg_999")
        )
        stored_msg = result.scalar_one_or_none()
        assert stored_msg is not None
        assert stored_msg.conversation_id == conv.id
        mock_send.assert_called_once_with(to="15555555554", body="Hello customer!")
