"""Health check endpoint."""

from fastapi import APIRouter, Depends
from app.config import Settings, get_settings
from app.models.requests import HealthCheckResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthCheckResponse)
async def health_check(settings: Settings = Depends(get_settings)):
    """
    Health check endpoint.

    Returns service status and configuration information.
    """
    return HealthCheckResponse(
        status="healthy",
        version=settings.VERSION,
        mode="mock" if settings.USE_MOCK_API else "real",
        services={
            "api": "running",
            "data_service": "mock" if settings.USE_MOCK_API else "graphql",
            "state_store": "memory" if not settings.USE_REDIS else "redis"
        }
    )
