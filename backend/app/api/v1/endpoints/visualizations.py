from fastapi import APIRouter, Depends, status

from app.core.security import validate_session_id
from app.models.schemas import (
    ChartConfigRequest,
    ChartDataResponse,
    ChartRecommendationsResponse,
)
from app.services.visualization_service import VisualizationService

router = APIRouter()


@router.get(
    "/{dataset_id}/charts/recommendations",
    response_model=ChartRecommendationsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get smart chart recommendations",
    description="Analyzes dataset schema, cardinality, and statistical distributions to recommend optimal, explainable visualizations.",
)
async def get_chart_recommendations(
    dataset_id: str,
    session_id: str = Depends(validate_session_id),
) -> ChartRecommendationsResponse:
    return VisualizationService.get_recommendations(
        session_id=session_id,
        dataset_id=dataset_id,
    )


@router.post(
    "/{dataset_id}/charts/data",
    response_model=ChartDataResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate validated chart data",
    description="Validates column selection, data types, and aggregations, returning ready-to-render Plotly series traces.",
)
async def generate_chart_data(
    dataset_id: str,
    config: ChartConfigRequest,
    session_id: str = Depends(validate_session_id),
) -> ChartDataResponse:
    return VisualizationService.generate_chart_data(
        session_id=session_id,
        dataset_id=dataset_id,
        config=config,
    )
