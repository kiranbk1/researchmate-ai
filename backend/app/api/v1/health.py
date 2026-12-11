from fastapi import APIRouter
from app.core.config import settings
from app.schemas.paper import HealthResponse
from app import __version__

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse, summary="System Health Check")
async def health_check():
    """Returns the operational status, environment, and configuration metadata."""
    return HealthResponse(
        status="ok",
        app_name=settings.APP_NAME,
        version=__version__,
        environment=settings.ENVIRONMENT,
        max_upload_size_mb=settings.MAX_UPLOAD_SIZE_MB,
    )
