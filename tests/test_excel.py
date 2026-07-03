import os
from datetime import datetime, timezone
import pytest
import openpyxl
from app.config.settings import settings
from app.models.conversation import Conversation
from app.models.message import Message
from app.repositories.message_repository import MessageRepository
from app.services.excel_export_service import ExcelExportService


@pytest.mark.asyncio
async def test_excel_export_and_append_flow(db_session, tmp_path):
    """Excel export generates formatting workbook, preserves existing data, and prevents duplicates on append."""
    # Override settings export path to temporary path for sandbox testing
    temp_export_file = tmp_path / "exports" / "test_conversations.xlsx"
    settings.EXCEL_EXPORT_PATH = str(temp_export_file)

    # 1. Populate database records
    conv = Conversation(customer_phone_number="15555555556", customer_name="Excel Customer")
    db_session.add(conv)
    await db_session.commit()
    await db_session.refresh(conv)

    msg1 = Message(
        conversation_id=conv.id,
        whatsapp_message_id="wamid.excel_msg_1",
        direction="incoming",
        message_type="text",
        content="First Message",
        delivery_status="read",
        timestamp=datetime.now(timezone.utc)
    )
    db_session.add(msg1)
    await db_session.commit()

    message_repo = MessageRepository(db_session)
    export_service = ExcelExportService(message_repo)

    # 2. Run initial export
    output_path = await export_service.export(append=True)
    assert os.path.exists(output_path)

    # Load file and assert columns
    wb = openpyxl.load_workbook(output_path)
    ws = wb.active
    assert ws.max_row == 2  # Header + 1 record
    assert ws.cell(row=2, column=2).value == "Excel Customer"
    assert ws.cell(row=2, column=3).value == "15555555556"
    assert ws.cell(row=2, column=8).value == "First Message"
    assert ws.cell(row=2, column=11).value == "wamid.excel_msg_1"

    # 3. Add second message to db
    msg2 = Message(
        conversation_id=conv.id,
        whatsapp_message_id="wamid.excel_msg_2",
        direction="outgoing",
        message_type="text",
        content="Second Message",
        delivery_status="delivered",
        timestamp=datetime.now(timezone.utc)
    )
    db_session.add(msg2)
    await db_session.commit()

    # 4. Run second export with append=True
    output_path_2 = await export_service.export(append=True)

    wb2 = openpyxl.load_workbook(output_path_2)
    ws2 = wb2.active

    # Assert second message appended and first one preserved (no duplicate of msg1)
    assert ws2.max_row == 3  # Header + 2 records

    # Assert row values
    row2_vals = [ws2.cell(row=2, column=col).value for col in range(1, 12)]
    row3_vals = [ws2.cell(row=3, column=col).value for col in range(1, 12)]

    assert "wamid.excel_msg_1" in row2_vals
    assert "wamid.excel_msg_2" in row3_vals
    assert "First Message" in row2_vals
    assert "Second Message" in row3_vals


@pytest.mark.asyncio
async def test_excel_formula_injection_protection(db_session, tmp_path):
    """Excel export sanitizes strings starting with =, +, -, @ to prevent formula injection."""
    temp_export_file = tmp_path / "exports" / "test_injection.xlsx"
    settings.EXCEL_EXPORT_PATH = str(temp_export_file)

    conv = Conversation(customer_phone_number="15555555557", customer_name="=SUM(A1:A10)")
    db_session.add(conv)
    await db_session.commit()
    await db_session.refresh(conv)

    msg = Message(
        conversation_id=conv.id,
        whatsapp_message_id="wamid.excel_msg_injection",
        direction="incoming",
        message_type="text",
        content="+CMD-DDE-ATTACK",
        delivery_status="read",
        timestamp=datetime.now(timezone.utc)
    )
    db_session.add(msg)
    await db_session.commit()

    message_repo = MessageRepository(db_session)
    export_service = ExcelExportService(message_repo)

    output_path = await export_service.export(append=False)
    assert os.path.exists(output_path)

    wb = openpyxl.load_workbook(output_path)
    ws = wb.active

    # Check that customer name and message content are prefixed with a single quote
    assert ws.cell(row=2, column=2).value == "'=SUM(A1:A10)"
    assert ws.cell(row=2, column=8).value == "'+CMD-DDE-ATTACK"
