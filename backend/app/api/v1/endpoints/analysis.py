from fastapi import APIRouter, Depends, status

from app.core.security import validate_session_id
from app.models.schemas import (
    CorrelationMatrixResponse,
    CorrelationRequest,
    ForecastRequest,
    ForecastResponse,
    GroupSummaryRequest,
    GroupSummaryResponse,
    TrendAnalysisRequest,
    TrendAnalysisResponse,
)
from app.services.analysis_service import AnalysisService

router = APIRouter()


@router.post(
    "/{dataset_id}/analysis/correlation",
    response_model=CorrelationMatrixResponse,
    status_code=status.HTTP_200_OK,
    summary="Compute correlation matrix",
    description="Calculates Pearson or Spearman correlation coefficients and exact two-tailed p-values for numeric columns.",
)
async def compute_correlation(
    dataset_id: str,
    req: CorrelationRequest,
    session_id: str = Depends(validate_session_id),
) -> CorrelationMatrixResponse:
    return AnalysisService.compute_correlation(
        session_id=session_id,
        dataset_id=dataset_id,
        req=req,
    )


@router.post(
    "/{dataset_id}/analysis/group-summary",
    response_model=GroupSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Compute grouped summaries and hypothesis tests",
    description="Aggregates metric distributions across categories and computes Student's t-test or One-Way ANOVA F-test.",
)
async def compute_group_summary(
    dataset_id: str,
    req: GroupSummaryRequest,
    session_id: str = Depends(validate_session_id),
) -> GroupSummaryResponse:
    return AnalysisService.compute_group_summary(
        session_id=session_id,
        dataset_id=dataset_id,
        req=req,
    )


@router.post(
    "/{dataset_id}/analysis/trends",
    response_model=TrendAnalysisResponse,
    status_code=status.HTTP_200_OK,
    summary="Compute chronological trend analysis",
    description="Computes OLS trajectory, R-squared goodness of fit, slope significance, and rolling moving averages.",
)
async def compute_trends(
    dataset_id: str,
    req: TrendAnalysisRequest,
    session_id: str = Depends(validate_session_id),
) -> TrendAnalysisResponse:
    return AnalysisService.compute_trends(
        session_id=session_id,
        dataset_id=dataset_id,
        req=req,
    )


@router.post(
    "/{dataset_id}/analysis/forecast",
    response_model=ForecastResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate time-series forecast",
    description="Performs strict out-of-time holdout model evaluation (MAE/RMSE/MAPE) and projects forward with 80% & 95% confidence intervals.",
)
async def compute_forecast(
    dataset_id: str,
    req: ForecastRequest,
    session_id: str = Depends(validate_session_id),
) -> ForecastResponse:
    return AnalysisService.compute_forecast(
        session_id=session_id,
        dataset_id=dataset_id,
        req=req,
    )
