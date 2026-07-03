from datetime import datetime
import pytest
from sqlalchemy import select
from fastapi.testclient import TestClient
from app.config.settings import settings
from app.models.conversation import Conversation
from app.models.message import Message


@pytest.mark.asyncio
async def test_get_webhook_verification_success(client: TestClient):
    """GET verification returns challenge if token matches."""
    original_token = settings.WHATSAPP_VERIFY_TOKEN
    settings.WHATSAPP_VERIFY_TOKEN = "my_secret_token"

    response = client.get(
        "/api/v1/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.challenge": "1158201444",
            "hub.verify_token": "my_secret_token"
        }
    )

    assert response.status_code == 200
    assert response.text == "1158201444"

    # Restore token
    settings.WHATSAPP_VERIFY_TOKEN = original_token


@pytest.mark.asyncio
async def test_get_webhook_verification_failure(client: TestClient):
    """GET verification returns 403 on verify token mismatch."""
    original_token = settings.WHATSAPP_VERIFY_TOKEN
    settings.WHATSAPP_VERIFY_TOKEN = "my_secret_token"

    response = client.get(
        "/api/v1/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.challenge": "1158201444",
            "hub.verify_token": "wrong_token"
        }
    )

    assert response.status_code == 403
    assert response.text == "Verification failed"

    settings.WHATSAPP_VERIFY_TOKEN = original_token


@pytest.mark.asyncio
async def test_post_webhook_message_parsing_and_deduplication(client: TestClient, db_session):
    """POST endpoint correctly parses incoming message payload and prevents duplication."""
    payload = {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "123456",
                "changes": [
                    {
                        "value": {
                            "messaging_product": "whatsapp",
                            "metadata": {
                                "display_phone_number": "15555555555",
                                "phone_number_id": "987654"
                            },
                            "contacts": [
                                {
                                    "profile": {"name": "Alice Smith"},
                                    "wa_id": "15555555555"
                                }
                            ],
                            "messages": [
                                {
                                    "from": "15555555555",
                                    "id": "wamid.test_msg_id_123",
                                    "timestamp": "1672531199",
                                    "type": "text",
                                    "text": {"body": "Hello bot!"}
                                }
                            ]
                        },
                        "field": "messages"
                    }
                ]
            }
        ]
    }

    # Temporarily bypass signature check by setting app secret to None
    original_secret = settings.META_APP_SECRET
    settings.META_APP_SECRET = None

    response = client.post("/api/v1/webhooks/whatsapp", json=payload)
    assert response.status_code == 200
    assert response.json() == {"status": "success"}

    # Verify conversation created
    result_conv = await db_session.execute(select(Conversation).where(Conversation.customer_phone_number == "15555555555"))
    conv = result_conv.scalar_one_or_none()
    assert conv is not None
    assert conv.customer_name == "Alice Smith"

    # Verify message stored
    result_msg = await db_session.execute(select(Message).where(Message.conversation_id == conv.id))
    messages = result_msg.scalars().all()
    assert len(messages) == 1
    assert messages[0].whatsapp_message_id == "wamid.test_msg_id_123"
    assert messages[0].content == "Hello bot!"
    assert messages[0].direction == "incoming"

    # Re-send the same payload and verify de-duplication
    response_dup = client.post("/api/v1/webhooks/whatsapp", json=payload)
    assert response_dup.status_code == 200

    result_msg_dup = await db_session.execute(select(Message).where(Message.conversation_id == conv.id))
    messages_dup = result_msg_dup.scalars().all()
    assert len(messages_dup) == 1  # Still 1 record, no duplicates!

    settings.META_APP_SECRET = original_secret


@pytest.mark.asyncio
async def test_post_webhook_status_update(client: TestClient, db_session):
    """POST status updates reflect correctly on outgoing messages."""
    original_secret = settings.META_APP_SECRET
    settings.META_APP_SECRET = None

    # Pre-populate a conversation and an outgoing message in the DB
    conv = Conversation(customer_phone_number="15555555555", customer_name="Alice Smith")
    db_session.add(conv)
    await db_session.commit()
    await db_session.refresh(conv)

    msg = Message(
        conversation_id=conv.id,
        whatsapp_message_id="wamid.outgoing_msg_id_456",
        direction="outgoing",
        message_type="text",
        content="Outgoing text",
        delivery_status="sent",
        timestamp=datetime.now()
    )
    db_session.add(msg)
    await db_session.commit()

    # Callback status payload (delivered)
    status_payload = {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "123456",
                "changes": [
                    {
                        "value": {
                            "messaging_product": "whatsapp",
                            "metadata": {
                                "display_phone_number": "15555555555",
                                "phone_number_id": "987654"
                            },
                            "statuses": [
                                {
                                    "id": "wamid.outgoing_msg_id_456",
                                    "status": "delivered",
                                    "timestamp": "1672531205",
                                    "recipient_id": "15555555555",
                                    "conversation": {
                                        "id": "meta_conv_billing_id_789"
                                    }
                                }
                            ]
                        },
                        "field": "messages"
                    }
                ]
            }
        ]
    }

    response = client.post("/api/v1/webhooks/whatsapp", json=status_payload)
    assert response.status_code == 200

    # Verify status changed and billing conversation ID updated
    await db_session.refresh(msg)
    await db_session.refresh(conv)
    assert msg.delivery_status == "delivered"
    assert conv.whatsapp_conversation_id == "meta_conv_billing_id_789"

    settings.META_APP_SECRET = original_secret


@pytest.mark.asyncio
async def test_post_webhook_signature_verification(client: TestClient):
    """POST webhook validates X-Hub-Signature-256 header correctly."""
    import hmac
    import hashlib
    import json

    original_secret = settings.META_APP_SECRET
    settings.META_APP_SECRET = "test_app_secret"

    payload = {
        "object": "whatsapp_business_account",
        "entry": []
    }
    body = json.dumps(payload)

    # 1. Test missing signature header
    response = client.post(
        "/api/v1/webhooks/whatsapp",
        content=body,
        headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 401
    assert response.json() == {"detail": "Missing X-Hub-Signature-256 header"}

    # 2. Test invalid signature format
    response = client.post(
        "/api/v1/webhooks/whatsapp",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-Hub-Signature-256": "badformat"
        }
    )
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid signature format"}

    # 3. Test wrong signature
    response = client.post(
        "/api/v1/webhooks/whatsapp",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-Hub-Signature-256": "sha256=invalidhashvalue"
        }
    )
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid webhook signature."}

    # 4. Test valid signature
    computed_signature = hmac.new(
        key=b"test_app_secret",
        msg=body.encode("utf-8"),
        digestmod=hashlib.sha256
    ).hexdigest()

    response = client.post(
        "/api/v1/webhooks/whatsapp",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-Hub-Signature-256": f"sha256={computed_signature}"
        }
    )
    assert response.status_code == 200
    assert response.json() == {"status": "success"}

    settings.META_APP_SECRET = original_secret


@pytest.mark.asyncio
async def test_post_webhook_malformed_payload(client: TestClient):
    """POST webhook handles malformed JSON payloads gracefully without 422 crash."""
    original_secret = settings.META_APP_SECRET
    settings.META_APP_SECRET = None

    payload = {"invalid_field": "invalid_value"}
    response = client.post("/api/v1/webhooks/whatsapp", json=payload)
    
    assert response.status_code == 200
    assert response.json()["status"] == "error"
    assert "Invalid webhook schema format" in response.json()["message"]

    settings.META_APP_SECRET = original_secret


@pytest.mark.asyncio
async def test_post_webhook_status_regression_prevention(client: TestClient, db_session):
    """POST status updates cannot regress a message's delivery status (e.g. read back to delivered)."""
    original_secret = settings.META_APP_SECRET
    settings.META_APP_SECRET = None

    # Pre-populate a conversation and an outgoing message marked as "read"
    conv = Conversation(customer_phone_number="15555555558", customer_name="Alice Smith")
    db_session.add(conv)
    await db_session.commit()

    msg = Message(
        conversation_id=conv.id,
        whatsapp_message_id="wamid.outgoing_msg_id_regression_test",
        direction="outgoing",
        message_type="text",
        content="Outgoing text",
        delivery_status="read",  # highest progressive status
        timestamp=datetime.now()
    )
    db_session.add(msg)
    await db_session.commit()

    # Callback status payload (delivered - lower priority than read)
    status_payload = {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "123456",
                "changes": [
                    {
                        "value": {
                            "messaging_product": "whatsapp",
                            "metadata": {
                                "display_phone_number": "15555555558",
                                "phone_number_id": "987654"
                            },
                            "statuses": [
                                {
                                    "id": "wamid.outgoing_msg_id_regression_test",
                                    "status": "delivered",
                                    "timestamp": "1672531205",
                                    "recipient_id": "15555555558"
                                }
                            ]
                        },
                        "field": "messages"
                    }
                ]
            }
        ]
    }

    response = client.post("/api/v1/webhooks/whatsapp", json=status_payload)
    assert response.status_code == 200

    # Verify status remained "read" (no regression)
    await db_session.refresh(msg)
    assert msg.delivery_status == "read"

    settings.META_APP_SECRET = original_secret


@pytest.mark.asyncio
async def test_correlation_id_propagation(client: TestClient):
    """Endpoints propagate correlation IDs in responses and accept client correlation headers."""
    # 1. Check generated correlation ID
    response = client.get("/health")
    assert response.status_code == 200
    assert "X-Correlation-ID" in response.headers

    # 2. Check client-supplied correlation ID propagation
    custom_uuid = "11111111-2222-3333-4444-555555555555"
    response2 = client.get("/health", headers={"X-Correlation-ID": custom_uuid})
    assert response2.status_code == 200
    assert response2.headers.get("X-Correlation-ID") == custom_uuid


@pytest.mark.asyncio
async def test_post_webhook_batch_partial_failures(client: TestClient, db_session, mocker):
    """POST webhook processes batches atomically per item, saving valid entries and rolling back failed ones."""
    original_secret = settings.META_APP_SECRET
    settings.META_APP_SECRET = None

    batch_payload = {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "123456",
                "changes": [
                    {
                        "value": {
                            "messaging_product": "whatsapp",
                            "metadata": {
                                "display_phone_number": "15555555555",
                                "phone_number_id": "987654"
                            },
                            "contacts": [
                                {
                                    "profile": {"name": "Alice Smith"},
                                    "wa_id": "15555555555"
                                }
                            ],
                            "messages": [
                                {
                                    "from": "15555555555",
                                    "id": "wamid.batch_msg_valid_1",
                                    "timestamp": "1672531199",
                                    "type": "text",
                                    "text": {"body": "I am valid 1!"}
                                },
                                {
                                    "from": "15555555555",
                                    "id": "wamid.batch_msg_fail_2",
                                    "timestamp": "1672531200",
                                    "type": "text",
                                    "text": {"body": "I will fail in DB!"}
                                }
                            ]
                        },
                        "field": "messages"
                    }
                ]
            }
        ]
    }

    # Mock message_repo.create to raise exception on the failing message ID
    from app.repositories.message_repository import MessageRepository
    original_create = MessageRepository.create
    
    async def mock_create(self, obj_in):
        if obj_in.whatsapp_message_id == "wamid.batch_msg_fail_2":
            raise Exception("Mock DB error on save!")
        return await original_create(self, obj_in)
        
    mocker.patch.object(MessageRepository, "create", mock_create)

    response = client.post("/api/v1/webhooks/whatsapp", json=batch_payload)
    assert response.status_code == 200

    # Verify that the valid message WAS successfully saved and committed in the database
    result_valid = await db_session.execute(select(Message).where(Message.whatsapp_message_id == "wamid.batch_msg_valid_1"))
    msg_valid = result_valid.scalar_one_or_none()
    assert msg_valid is not None
    assert msg_valid.content == "I am valid 1!"

    # Verify that the invalid message was NOT saved (rolled back)
    result_invalid = await db_session.execute(select(Message).where(Message.whatsapp_message_id == "wamid.batch_msg_fail_2"))
    msg_invalid = result_invalid.scalar_one_or_none()
    assert msg_invalid is None

    settings.META_APP_SECRET = original_secret
