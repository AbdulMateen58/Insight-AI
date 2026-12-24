from typing import Optional

from fastapi import APIRouter, status

from app.models.schemas import (
    DashboardFilterOptionsResponse,
    DashboardRenderDataRequest,
    DashboardRenderDataResponse,
    SharedDashboardView,
)
from app.services.dashboard_service import DashboardService

router = APIRouter()


@router.get(
    "/dashboards/{share_token}",
    response_model=SharedDashboardView,
    status_code=status.HTTP_200_OK,
    summary="Get shared dashboard presentation view",
    description="Public read-only inspection of shared dashboard. Does not require session credentials.",
)
async def get_shared_dashboard(
    share_token: str,
) -> SharedDashboardView:
    return DashboardService.get_shared_dashboard(share_token=share_token)


@router.post(
    "/dashboards/{share_token}/render-data",
    response_model=DashboardRenderDataResponse,
    status_code=status.HTTP_200_OK,
    summary="Batch render shared dashboard data",
    description="Public execution of batch rendering for cross-filtering on shared dashboard.",
)
async def render_shared_dashboard_data(
    share_token: str,
    payload: Optional[DashboardRenderDataRequest] = None,
) -> DashboardRenderDataResponse:
    filters = payload.filters if payload else None
    return DashboardService.render_shared_dashboard_data(
        share_token=share_token,
        filters=filters,
    )


@router.get(
    "/dashboards/{share_token}/filter-options",
    response_model=DashboardFilterOptionsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get candidate filter dimensions for shared dashboard",
    description="Public discovery of candidate date, categorical, and numeric filter options on a shared dashboard.",
)
async def get_shared_filter_options(
    share_token: str,
) -> DashboardFilterOptionsResponse:
    return DashboardService.get_shared_filter_options(share_token=share_token)

