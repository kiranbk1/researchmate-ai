from app.api.v1.health import router as health_router
from app.api.v1.papers import router as papers_router

__all__ = ["health_router", "papers_router"]
