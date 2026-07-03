import asyncio
import os
import tempfile
from datetime import datetime
from typing import Optional, Sequence, Any
from pathlib import Path
import anyio
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill
from app.config.settings import settings
from app.core.exceptions import ExcelExportError
from app.core.logging import logger
from app.repositories.message_repository import MessageRepository
from app.models.message import Message


class ExcelExportService:
    """Service to export conversations from PostgreSQL into Excel sheets using openpyxl."""

    def __init__(self, message_repo: MessageRepository):
        self.message_repo = message_repo
        self._lock = asyncio.Lock()
        self.headers = [
            "Timestamp",
            "Customer Name",
            "Phone Number",
            "Conversation ID",
            "Platform",
            "Direction",
            "Message Type",
            "Message",
            "Media URL",
            "Status",
            "Message ID"  # Added message ID for de-duplication during append operations
        ]

    def _apply_styles(self, ws: openpyxl.worksheet.worksheet.Worksheet) -> None:
        """Apply styling to headers and auto-fit column widths."""
        header_font = Font(name="Arial", size=11, bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
        header_align = Alignment(horizontal="center", vertical="center", wrap_text=True)

        # Style headers
        for col_idx, header in enumerate(self.headers, 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_align

        ws.row_dimensions[1].height = 25

        # Auto-adjust column widths
        for col in ws.columns:
            max_len = 0
            col_letter = openpyxl.utils.get_column_letter(col[0].column)
            for cell in col:
                val_str = str(cell.value or "")
                if len(val_str) > max_len:
                    max_len = len(val_str)
            # Add padding and limit to max 50 characters width
            ws.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 50)

    def _sanitize_for_excel(self, val: Any) -> Any:
        """Sanitize values to prevent Excel Formula Injection (CSV Injection).

        If a string starts with =, +, -, @, or tab, it is prefixed with a single quote.
        """
        if isinstance(val, str) and val:
            if val[0] in ('=', '+', '-', '@') or val.startswith('\t'):
                return f"'{val}"
        return val

    def _write_to_excel(self, messages: Sequence[Message], export_path: Path, append: bool) -> None:
        """Synchronous helper executing blocking openpyxl operations, run inside a thread pool."""
        wb: openpyxl.Workbook
        ws: openpyxl.worksheet.worksheet.Worksheet
        existing_message_ids = set()

        # Check if workbook exists to append, otherwise create a new one
        if append and export_path.exists():
            try:
                wb = openpyxl.load_workbook(str(export_path))
                ws = wb.active
                logger.info("Loaded existing Excel file for appending")

                # Read existing message IDs (Column 11 / K) to avoid duplicating records
                for row in range(2, ws.max_row + 1):
                    cell_val = ws.cell(row=row, column=11).value
                    if cell_val:
                        existing_message_ids.add(str(cell_val))
            except Exception as e:
                logger.warning("Could not load existing Excel file, creating new.", error=str(e))
                wb = openpyxl.Workbook()
                ws = wb.active
                ws.append(self.headers)
        else:
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.append(self.headers)

        rows_added = 0

        # Add message records
        for msg in messages:
            # De-duplicate
            if str(msg.whatsapp_message_id) in existing_message_ids:
                continue

            ts_str = msg.timestamp.strftime("%Y-%m-%d %H:%M:%S")
            cust_name = msg.conversation.customer_name or "N/A"
            cust_phone = msg.conversation.customer_phone_number
            conv_id = msg.conversation.whatsapp_conversation_id or str(msg.conversation.id)
            platform = "whatsapp"
            direction = msg.direction
            mtype = msg.message_type
            body = msg.content or ""
            murl = msg.media_url or ""
            status = msg.delivery_status

            row_data = [
                ts_str,
                cust_name,
                cust_phone,
                conv_id,
                platform,
                direction,
                mtype,
                body,
                murl,
                status,
                str(msg.whatsapp_message_id)
            ]
            # Sanitize each item to prevent CSV/Formula injection
            sanitized_row = [self._sanitize_for_excel(item) for item in row_data]

            ws.append(sanitized_row)
            existing_message_ids.add(str(msg.whatsapp_message_id))
            rows_added += 1

        # Format and save atomically using a temp file in the same directory to prevent file corruption
        self._apply_styles(ws)

        temp_dir = export_path.parent
        temp_dir.mkdir(parents=True, exist_ok=True)

        # Create a temp file and write to it
        with tempfile.NamedTemporaryFile(dir=temp_dir, prefix="export_", suffix=".xlsx", delete=False) as tmp:
            temp_file_path = Path(tmp.name)

        try:
            wb.save(str(temp_file_path))
            # Atomically replace the final destination path
            os.replace(str(temp_file_path), str(export_path))
        except Exception:
            # Cleanup temp file on failure
            if temp_file_path.exists():
                os.remove(str(temp_file_path))
            raise

        logger.info(
            "Excel file written successfully",
            file=str(export_path),
            rows_added=rows_added,
            total_rows=ws.max_row - 1
        )

    async def export(
        self,
        customer_phone_number: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        append: bool = True
    ) -> str:
        """Export database messages to Excel, with option to append or overwrite.

        Returns the absolute filepath to the exported Excel sheet.
        """
        logger.info(
            "Starting conversations Excel export",
            phone=customer_phone_number,
            start=str(start_date) if start_date else None,
            end=str(end_date) if end_date else None,
            append=append
        )

        try:
            # 1. Fetch messages from database asynchronously
            messages = await self.message_repo.get_messages_for_export(
                customer_phone_number=customer_phone_number,
                start_date=start_date,
                end_date=end_date
            )

            # Ensure export directory exists
            export_path = Path(settings.EXCEL_EXPORT_PATH)
            export_path.parent.mkdir(parents=True, exist_ok=True)

            # 2. Execute blocking Excel file writes inside thread pool under an async lock
            async with self._lock:
                await anyio.to_thread.run_sync(
                    self._write_to_excel,
                    messages,
                    export_path,
                    append
                )

            return str(export_path.resolve())

        except Exception as e:
            logger.error("Excel export service failed", error=str(e))
            raise ExcelExportError(f"Failed to export conversations: {str(e)}")
