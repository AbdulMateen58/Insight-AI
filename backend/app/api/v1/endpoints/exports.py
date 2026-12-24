from typing import Optional
from fastapi import APIRouter, Depends, Query, Response, status

from app.core.security import validate_session_id
from app.models.schemas import (
    ExportReportRequest,
    ExportTableRequest,
    ReportMetadataResponse,
)
from app.services.export_service import ExportService

router = APIRouter()


@router.get(
    "/{dataset_id}/export/csv",
    status_code=status.HTTP_200_OK,
    summary="Export dataset to clean CSV",
    description="Streams or returns clean CSV tabular data with optional column filtering and row bounding.",
    response_class=Response,
)
async def export_dataset_csv(
    dataset_id: str,
    columns: Optional[str] = Query(None, description="Comma-separated list of columns to include"),
    limit: Optional[int] = Query(None, ge=1, le=100000, description="Optional row limit up to 100,000"),
    session_id: str = Depends(validate_session_id),
):
    col_list = [c.strip() for c in columns.split(",") if c.strip()] if columns else None
    csv_text, filename = ExportService.export_csv(
        session_id=session_id,
        dataset_id=dataset_id,
        columns=col_list,
        limit=limit,
    )
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-cache",
        },
    )


@router.get(
    "/{dataset_id}/export/excel",
    status_code=status.HTTP_200_OK,
    summary="Export dataset to styled Excel workbook",
    description="Generates an openpyxl multi-sheet Excel file including executive summary, column quality audit, and data rows.",
    response_class=Response,
)
async def export_dataset_excel(
    dataset_id: str,
    columns: Optional[str] = Query(None, description="Comma-separated list of columns to include"),
    limit: Optional[int] = Query(None, ge=1, le=50000, description="Optional row limit up to 50,000"),
    include_summary: bool = Query(True, description="Whether to include the Summary & Profile sheet"),
    session_id: str = Depends(validate_session_id),
):
    col_list = [c.strip() for c in columns.split(",") if c.strip()] if columns else None
    excel_bytes, filename = ExportService.export_excel(
        session_id=session_id,
        dataset_id=dataset_id,
        columns=col_list,
        limit=limit,
        include_summary=include_summary,
    )
    return Response(
        content=excel_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-cache",
        },
    )


@router.post(
    "/{dataset_id}/export/pdf",
    status_code=status.HTTP_200_OK,
    summary="Generate executive PDF analysis report",
    description="Compiles an executive summary report in PDF format with KPI cards, quality warnings, correlation matrices, and analytical limitations.",
    response_class=Response,
)
async def generate_dataset_pdf_report(
    dataset_id: str,
    req: ExportReportRequest,
    session_id: str = Depends(validate_session_id),
):
    pdf_bytes, filename = ExportService.generate_pdf_report(
        session_id=session_id,
        dataset_id=dataset_id,
        req=req,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-cache",
        },
    )


@router.get(
    "/{dataset_id}/export/pdf",
    status_code=status.HTTP_200_OK,
    summary="Download default executive PDF report",
    description="Convenience GET endpoint generating standard PDF report with default options.",
    response_class=Response,
)
async def get_default_pdf_report(
    dataset_id: str,
    title: Optional[str] = Query(None, description="Optional custom title for the report"),
    session_id: str = Depends(validate_session_id),
):
    req = ExportReportRequest(title=title) if title else ExportReportRequest()
    pdf_bytes, filename = ExportService.generate_pdf_report(
        session_id=session_id,
        dataset_id=dataset_id,
        req=req,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-cache",
        },
    )


@router.post(
    "/exports/table",
    status_code=status.HTTP_200_OK,
    summary="Export arbitrary tabular data",
    description="Exports custom analysis or query result rows to either CSV or Excel workbook.",
    response_class=Response,
)
async def export_arbitrary_table(
    req: ExportTableRequest,
    session_id: str = Depends(validate_session_id),
):
    content, filename, media_type = ExportService.export_table(req)
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-cache",
        },
    )


@router.get(
    "/{dataset_id}/export/metadata",
    response_model=ReportMetadataResponse,
    status_code=status.HTTP_200_OK,
    summary="Get report preview metadata",
    description="Returns high-level statistics and metadata for configuring and previewing reports.",
)
async def get_report_metadata(
    dataset_id: str,
    session_id: str = Depends(validate_session_id),
) -> ReportMetadataResponse:
    return ExportService.get_report_metadata(
        session_id=session_id,
        dataset_id=dataset_id,
    )
