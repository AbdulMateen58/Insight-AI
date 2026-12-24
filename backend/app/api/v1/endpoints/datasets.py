from typing import Optional

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from app.core.security import validate_session_id
from app.models.schemas import (
    ApplyCleaningRequest,
    CleaningHistoryResponse,
    CleanToggleRequest,
    CleanToggleResponse,
    DatasetListResponse,
    DatasetMetadata,
    DatasetPreviewResponse,
    DatasetProfileResponse,
    DatasetUpdateRequest,
    QualityAssessmentResponse,
    SheetSelectRequest,
    SuccessResponse,
)
from app.services.cleaning_service import CleaningService
from app.services.file_service import FileService
from app.services.profiling_service import ProfilingService

router = APIRouter()


@router.post(
    "/upload",
    response_model=DatasetMetadata,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and ingest dataset",
    description="Streams and validates a CSV, TSV, or Excel file (up to 50MB), converts it to Apache Parquet, and extracts column metadata.",
)
async def upload_dataset(
    file: UploadFile = File(...),
    session_id: str = Depends(validate_session_id),
) -> DatasetMetadata:
    return await FileService.save_and_ingest(session_id=session_id, file=file)


@router.get(
    "",
    response_model=DatasetListResponse,
    status_code=status.HTTP_200_OK,
    summary="List session datasets",
    description="Returns all uploaded datasets belonging to the active transient session.",
)
async def list_datasets(
    session_id: str = Depends(validate_session_id),
) -> DatasetListResponse:
    datasets = FileService.list_datasets(session_id=session_id)
    return DatasetListResponse(datasets=datasets, total=len(datasets))


@router.get(
    "/{dataset_id}",
    response_model=DatasetMetadata,
    status_code=status.HTTP_200_OK,
    summary="Get dataset metadata",
    description="Returns detailed metadata, schema, and column definitions for a specific dataset.",
)
async def get_dataset(
    dataset_id: str,
    session_id: str = Depends(validate_session_id),
) -> DatasetMetadata:
    return FileService.get_dataset(session_id=session_id, dataset_id=dataset_id)


@router.get(
    "/{dataset_id}/preview",
    response_model=DatasetPreviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Preview dataset rows",
    description="Returns paginated table rows queried directly from Parquet storage using in-process DuckDB.",
)
async def preview_dataset(
    dataset_id: str,
    page: int = Query(default=1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(default=50, ge=1, le=500, description="Rows per page (1-500)"),
    use_cleaned: Optional[bool] = Query(default=None, description="Explicitly query cleaned or raw dataset"),
    session_id: str = Depends(validate_session_id),
) -> DatasetPreviewResponse:
    return FileService.get_preview(
        session_id=session_id,
        dataset_id=dataset_id,
        page=page,
        page_size=page_size,
        use_cleaned=use_cleaned,
    )


@router.get(
    "/{dataset_id}/profile",
    response_model=DatasetProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Get dataset profile and EDA statistics",
    description="Calculates comprehensive descriptive statistics, missingness, duplicate analysis, distribution histograms, and data quality warnings.",
)
async def get_dataset_profile(
    dataset_id: str,
    force_refresh: bool = Query(default=False, description="Force recomputation of profiling stats"),
    session_id: str = Depends(validate_session_id),
) -> DatasetProfileResponse:
    return ProfilingService.get_profile(
        session_id=session_id,
        dataset_id=dataset_id,
        force_refresh=force_refresh,
    )


@router.post(
    "/{dataset_id}/select-sheet",
    response_model=DatasetMetadata,
    status_code=status.HTTP_200_OK,
    summary="Select active Excel worksheet",
    description="Switches the active worksheet for an Excel workbook, updating the table view and Parquet representation.",
)
async def select_sheet(
    dataset_id: str,
    payload: SheetSelectRequest,
    session_id: str = Depends(validate_session_id),
) -> DatasetMetadata:
    return FileService.select_sheet(
        session_id=session_id,
        dataset_id=dataset_id,
        sheet_name=payload.sheet_name,
    )


@router.patch(
    "/{dataset_id}",
    response_model=DatasetMetadata,
    status_code=status.HTTP_200_OK,
    summary="Rename dataset",
    description="Updates the user-facing display name of a dataset.",
)
async def update_dataset(
    dataset_id: str,
    payload: DatasetUpdateRequest,
    session_id: str = Depends(validate_session_id),
) -> DatasetMetadata:
    return FileService.update_dataset(
        session_id=session_id,
        dataset_id=dataset_id,
        name=payload.name,
    )


@router.delete(
    "/{dataset_id}",
    response_model=SuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Delete dataset",
    description="Permanently deletes the dataset, its metadata, and Parquet storage from the session.",
)
async def delete_dataset(
    dataset_id: str,
    session_id: str = Depends(validate_session_id),
) -> SuccessResponse:
    FileService.delete_dataset(session_id=session_id, dataset_id=dataset_id)
    return SuccessResponse(
        success=True,
        message=f"Dataset '{dataset_id}' deleted successfully.",
    )


# --- Safe Data Cleaning Endpoints ---

@router.get(
    "/{dataset_id}/clean/assess",
    response_model=QualityAssessmentResponse,
    status_code=status.HTTP_200_OK,
    summary="Assess dataset data quality",
    description="Evaluates dataset quality issues (missing values, whitespace, duplicates, inconsistent casing, type mismatches, outliers) and returns a 0-100 quality score with full breakdown.",
)
async def assess_dataset_quality(
    dataset_id: str,
    use_cleaned: bool = Query(default=False, description="Evaluate cleaned version instead of raw"),
    session_id: str = Depends(validate_session_id),
) -> QualityAssessmentResponse:
    return CleaningService.assess_quality(
        session_id=session_id,
        dataset_id=dataset_id,
        use_cleaned=use_cleaned,
    )


@router.post(
    "/{dataset_id}/clean/auto",
    response_model=CleaningHistoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Execute automatic safe cleaning",
    description="Applies safe non-destructive cleaning transformations (whitespace trimming, blank normalization, deduplication, casing standardization, type coercion, outlier capping) and persists to data_cleaned.parquet.",
)
async def auto_clean_dataset(
    dataset_id: str,
    payload: Optional[ApplyCleaningRequest] = None,
    session_id: str = Depends(validate_session_id),
) -> CleaningHistoryResponse:
    req = payload if payload is not None else ApplyCleaningRequest()
    return CleaningService.apply_auto_cleaning(
        session_id=session_id,
        dataset_id=dataset_id,
        req=req,
    )


@router.get(
    "/{dataset_id}/clean/history",
    response_model=CleaningHistoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get cleaning operations audit history",
    description="Returns the history of all transformations applied, before/after metrics, and current active version.",
)
async def get_cleaning_history(
    dataset_id: str,
    session_id: str = Depends(validate_session_id),
) -> CleaningHistoryResponse:
    return CleaningService.get_cleaning_history(
        session_id=session_id,
        dataset_id=dataset_id,
    )


@router.post(
    "/{dataset_id}/clean/toggle",
    response_model=CleanToggleResponse,
    status_code=status.HTTP_200_OK,
    summary="Toggle active dataset version",
    description="Switches the active dataset version between 'raw' and 'cleaned' for the session.",
)
async def toggle_clean_version(
    dataset_id: str,
    payload: CleanToggleRequest,
    session_id: str = Depends(validate_session_id),
) -> CleanToggleResponse:
    return CleaningService.toggle_version(
        session_id=session_id,
        dataset_id=dataset_id,
        version=payload.version,
    )


@router.post(
    "/{dataset_id}/clean/revert",
    response_model=CleanToggleResponse,
    status_code=status.HTTP_200_OK,
    summary="Revert cleaned dataset",
    description="Purges the cleaned parquet file and history, restoring the active dataset to the original raw data.",
)
async def revert_clean_version(
    dataset_id: str,
    session_id: str = Depends(validate_session_id),
) -> CleanToggleResponse:
    return CleaningService.revert_cleaning(
        session_id=session_id,
        dataset_id=dataset_id,
    )
