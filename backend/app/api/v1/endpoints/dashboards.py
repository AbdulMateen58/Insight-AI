from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.security import validate_session_id
from app.models.schemas import (
    ChartboardApplyRequest,
    ChartboardInstructionRequest,
    ChartboardInstructionResponse,
    DashboardConfig,
    DashboardFilterOptionsResponse,
    DashboardGenerateRequest,
    DashboardListResponse,
    DashboardRenderDataRequest,
    DashboardRenderDataResponse,
    DashboardShareResponse,
    DashboardUndoResponse,
    DashboardUpdateRequest,
    SuccessResponse,
)
from app.services.chartboard_service import ChartboardService
from app.services.dashboard_service import DashboardService

router = APIRouter()


@router.post(
    "/auto-generate",
    response_model=DashboardConfig,
    status_code=status.HTTP_201_CREATED,
    summary="Auto-generate analytical dashboard",
    description="Inspects dataset schema, types, distributions, and cardinalities to synthesize an executive-grade dashboard with 3-4 top KPIs and 4-6 complementary charts.",
)
async def auto_generate_dashboard(
    dataset_id: str = Query(..., description="ID of dataset to build dashboard for"),
    payload: Optional[DashboardGenerateRequest] = None,
    session_id: str = Depends(validate_session_id),
) -> DashboardConfig:
    title = payload.title if payload else None
    use_cleaned = payload.use_cleaned if payload else None
    return DashboardService.generate_dashboard(
        session_id=session_id,
        dataset_id=dataset_id,
        title=title,
        use_cleaned=use_cleaned,
    )


@router.post(
    "/datasets/{dataset_id}/auto-generate",
    response_model=DashboardConfig,
    status_code=status.HTTP_201_CREATED,
    summary="Auto-generate dashboard for specific dataset",
    description="Convenience path for dataset-scoped automatic dashboard generation.",
)
async def auto_generate_dataset_dashboard(
    dataset_id: str,
    payload: Optional[DashboardGenerateRequest] = None,
    session_id: str = Depends(validate_session_id),
) -> DashboardConfig:
    title = payload.title if payload else None
    use_cleaned = payload.use_cleaned if payload else None
    return DashboardService.generate_dashboard(
        session_id=session_id,
        dataset_id=dataset_id,
        title=title,
        use_cleaned=use_cleaned,
    )


@router.get(
    "",
    response_model=DashboardListResponse,
    status_code=status.HTTP_200_OK,
    summary="List session dashboards",
    description="Returns all saved dashboard configurations belonging to the active transient session.",
)
async def list_dashboards(
    session_id: str = Depends(validate_session_id),
) -> DashboardListResponse:
    dashboards = DashboardService.list_dashboards(session_id=session_id)
    return DashboardListResponse(dashboards=dashboards, total=len(dashboards))


@router.get(
    "/{dashboard_id}",
    response_model=DashboardConfig,
    status_code=status.HTTP_200_OK,
    summary="Get dashboard configuration",
    description="Retrieves a complete validated dashboard configuration document by ID.",
)
async def get_dashboard(
    dashboard_id: str,
    session_id: str = Depends(validate_session_id),
) -> DashboardConfig:
    return DashboardService.get_dashboard(session_id=session_id, dashboard_id=dashboard_id)


@router.put(
    "/{dashboard_id}",
    response_model=DashboardConfig,
    status_code=status.HTTP_200_OK,
    summary="Update dashboard configuration",
    description="Updates dashboard title, description, KPI definitions, charts, or global filters.",
)
@router.patch(
    "/{dashboard_id}",
    response_model=DashboardConfig,
    status_code=status.HTTP_200_OK,
    summary="Update dashboard configuration (partial)",
    description="Updates dashboard title, description, KPI definitions, charts, or global filters.",
)
async def update_dashboard(
    dashboard_id: str,
    payload: DashboardUpdateRequest,
    session_id: str = Depends(validate_session_id),
) -> DashboardConfig:
    config = DashboardService.get_dashboard(session_id=session_id, dashboard_id=dashboard_id)
    if payload.title is not None and payload.title.strip():
        config.title = payload.title.strip()
        config.slug = DashboardService.generate_slug(session_id, config.title, exclude_dashboard_id=config.id)
    if payload.description is not None:
        config.description = payload.description
    if payload.kpis is not None:
        config.kpis = payload.kpis
    if payload.charts is not None:
        config.charts = payload.charts
    if payload.global_filters is not None:
        config.global_filters = payload.global_filters

    return DashboardService.save_dashboard(session_id=session_id, config=config)


@router.delete(
    "/{dashboard_id}",
    response_model=SuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Delete dashboard",
    description="Permanently deletes the dashboard configuration from session storage.",
)
async def delete_dashboard(
    dashboard_id: str,
    session_id: str = Depends(validate_session_id),
) -> SuccessResponse:
    success = DashboardService.delete_dashboard(session_id=session_id, dashboard_id=dashboard_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dashboard '{dashboard_id}' not found.",
        )
    return SuccessResponse(
        success=True,
        message=f"Dashboard '{dashboard_id}' deleted successfully.",
    )


@router.post(
    "/{dashboard_id}/share",
    response_model=DashboardShareResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate or retrieve public dashboard share link",
    description="Creates an opt-in cryptographic share token granting read-only presentation access.",
)
async def share_dashboard(
    dashboard_id: str,
    session_id: str = Depends(validate_session_id),
) -> DashboardShareResponse:
    return DashboardService.create_or_get_share_token(session_id=session_id, dashboard_id=dashboard_id)


@router.delete(
    "/{dashboard_id}/share",
    response_model=SuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Revoke public dashboard share link",
    description="Immediately disables public read-only access for the shared token.",
)
async def revoke_dashboard_share(
    dashboard_id: str,
    session_id: str = Depends(validate_session_id),
) -> SuccessResponse:
    DashboardService.revoke_share_token(session_id=session_id, dashboard_id=dashboard_id)
    return SuccessResponse(
        success=True,
        message=f"Public sharing for dashboard '{dashboard_id}' has been revoked.",
    )


@router.post(
    "/{dashboard_id}/render-data",
    response_model=DashboardRenderDataResponse,
    status_code=status.HTTP_200_OK,
    summary="Batch render dashboard data",
    description="High-throughput batch query returning rendered series data for all cards and KPIs using a single atomic filter clause.",
)
async def render_dashboard_data(
    dashboard_id: str,
    payload: Optional[DashboardRenderDataRequest] = None,
    session_id: str = Depends(validate_session_id),
) -> DashboardRenderDataResponse:
    filters = payload.filters if payload else None
    return DashboardService.render_dashboard_data(
        session_id=session_id,
        dashboard_id=dashboard_id,
        filters=filters,
    )


@router.get(
    "/{dashboard_id}/filter-options",
    response_model=DashboardFilterOptionsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get candidate filter dimensions and bounds",
    description="Inspects dataset schema to discover valid date, category, and numeric filter options for the dashboard.",
)
async def get_filter_options(
    dashboard_id: str,
    session_id: str = Depends(validate_session_id),
) -> DashboardFilterOptionsResponse:
    return ChartboardService.get_filter_options(session_id=session_id, dashboard_id=dashboard_id)


@router.post(
    "/{dashboard_id}/chartboard/interpret",
    response_model=ChartboardInstructionResponse,
    status_code=status.HTTP_200_OK,
    summary="Interpret natural language chartboard instruction",
    description="Interprets user instruction into a validated, structured mutation operation with compatibility check and explanation.",
)
async def interpret_chartboard_instruction(
    dashboard_id: str,
    payload: ChartboardInstructionRequest,
    session_id: str = Depends(validate_session_id),
) -> ChartboardInstructionResponse:
    return ChartboardService.interpret_instruction(
        session_id=session_id,
        dashboard_id=dashboard_id,
        req=payload,
    )


@router.post(
    "/{dashboard_id}/chartboard/apply",
    response_model=DashboardConfig,
    status_code=status.HTTP_200_OK,
    summary="Apply validated chartboard operation",
    description="Applies operation mutations to target chart, saves snapshot for undo support, and returns updated dashboard.",
)
async def apply_chartboard_operation(
    dashboard_id: str,
    payload: ChartboardApplyRequest,
    session_id: str = Depends(validate_session_id),
) -> DashboardConfig:
    return ChartboardService.apply_operation(
        session_id=session_id,
        dashboard_id=dashboard_id,
        operation=payload.operation,
    )


@router.post(
    "/{dashboard_id}/undo",
    response_model=DashboardUndoResponse,
    status_code=status.HTTP_200_OK,
    summary="Undo latest chartboard modification",
    description="Restores previous configuration snapshot from session history stack.",
)
async def undo_dashboard_edit(
    dashboard_id: str,
    session_id: str = Depends(validate_session_id),
) -> DashboardUndoResponse:
    return ChartboardService.undo_latest(session_id=session_id, dashboard_id=dashboard_id)

