from fastapi import APIRouter
from app.api.v1.endpoints import health, datasets, visualizations, query, analysis, exports, dashboards, shared

api_router = APIRouter()

api_router.include_router(health.router, tags=["Health"])
api_router.include_router(datasets.router, prefix="/datasets", tags=["Datasets"])
api_router.include_router(visualizations.router, prefix="/datasets", tags=["Visualizations"])
api_router.include_router(analysis.router, prefix="/datasets", tags=["Analysis"])
api_router.include_router(exports.router, prefix="/datasets", tags=["Exports"])
api_router.include_router(dashboards.router, prefix="/dashboards", tags=["Dashboards"])
api_router.include_router(shared.router, prefix="/shared", tags=["Shared Dashboards"])
api_router.include_router(query.router, tags=["NLQ"])

