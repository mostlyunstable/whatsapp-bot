from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, Query, HTTPException, status
from fastapi.responses import FileResponse
from app.api.deps import get_excel_export_service
from app.core.exceptions import WhatsAppBotException
from app.core.logging import logger
from app.services.excel_export_service import ExcelExportService

router = APIRouter()


@router.post("", status_code=status.HTTP_200_OK)
async def export_conversations(
    customer_phone_number: Optional[str] = Query(None, description="Filter by customer phone number"),
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    append: bool = Query(True, description="Append to existing excel or overwrite"),
    excel_service: ExcelExportService = Depends(get_excel_export_service)
):
    """Triggers an Excel export of the conversation logs, returning the file for download."""
    logger.info("Excel export route triggered")

    start_dt = None
    end_dt = None

    # Validate date queries
    try:
        if start_date:
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        if end_date:
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid date format. Please use YYYY-MM-DD format."
        )

    try:
        file_path = await excel_service.export(
            customer_phone_number=customer_phone_number,
            start_date=start_dt,
            end_date=end_dt,
            append=append
        )

        # Return the generated file as a download
        return FileResponse(
            path=file_path,
            filename="whatsapp_conversations.xlsx",
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
    except WhatsAppBotException as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)
    except Exception as e:
        logger.exception("Unexpected error exporting conversations", error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error executing export.")
