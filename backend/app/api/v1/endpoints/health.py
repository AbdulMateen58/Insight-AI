import sys
from datetime import datetime
from fastapi import APIRouter, status
from app.core.config import settings
from app.models.schemas import HealthResponse

router = APIRouter()


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Health check and system diagnostics",
    description="Returns the operational status, application version, Python runtime, and active environment."
)
async def get_health() -> HealthResponse:
    return HealthResponse(
        status="healthy",
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        timestamp=datetime.utcnow(),
        python_version=f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        environment=settings.ENVIRONMENT,
        debug_mode=settings.DEBUG
    )
