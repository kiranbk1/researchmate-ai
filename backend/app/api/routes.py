from fastapi import APIRouter
from app.api.v1.health import router as health_router
from app.api.v1.papers import router as papers_router

api_router = APIRouter(prefix="/api")

# Mount v1 routes
api_router.include_router(health_router, prefix="/v1")
api_router.include_router(papers_router, prefix="/v1")

# Also mount aliases without v1 for clean frontend convenience
api_router.include_router(health_router)
api_router.include_router(papers_router)
