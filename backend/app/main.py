from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1 import api_router
from app.core.config import settings
from app.core.logging import configure_logging
from app.db.connection import close_db, init_db
from app.middleware.cors import setup_cors
from app.middleware.errors import setup_error_handlers
from app.middleware.logging import RequestLoggingMiddleware
from app.middleware.security import AuthRateLimitMiddleware, SecurityHeadersMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    configure_logging()
    await init_db()
    yield
    # Shutdown
    await close_db()


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version="1.0.0",
        description="EduMentorAI - AI-powered personalized education platform",
        lifespan=lifespan,
        docs_url="/docs" if settings.DEBUG else None,
        redoc_url="/redoc" if settings.DEBUG else None,
    )

    # Setup middleware
    setup_cors(app)
    setup_error_handlers(app)
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(AuthRateLimitMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)

    # Include routers
    app.include_router(api_router)

    @app.get("/")
    async def root():
        return {
            "name": settings.APP_NAME,
            "version": "1.0.0",
            "status": "running",
            "docs": "/docs" if settings.DEBUG else None,
        }

    return app


app = create_app()
