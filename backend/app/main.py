"""FastAPI application entrypoint for ProductPulse AI."""

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database import close_db_client, init_db_client, init_indexes
from app.routers import analytics, assistant, decisions, feedback, health, memory

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize MongoDB client and indexes on startup; clean up on shutdown."""
    try:
        client = init_db_client()
        if client is not None:
            init_indexes()
    except Exception:
        logger.exception("Failed to initialize MongoDB client/indexes on startup")
    yield
    close_db_client()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Outcome-Aware Persistent Memory for Product Decision Intelligence",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "error": str(exc)},
        )

    app.include_router(health.router)
    app.include_router(feedback.router)
    app.include_router(analytics.router)
    app.include_router(decisions.router)
    app.include_router(memory.router)
    app.include_router(assistant.router)
    return app


app = create_app()
