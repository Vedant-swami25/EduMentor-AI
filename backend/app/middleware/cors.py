from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings


def setup_cors(app: FastAPI) -> None:
    """Configure CORS middleware (strips localhost origins outside development)."""
    origins = [settings.FRONTEND_URL]
    if settings.is_development:
        origins.extend(["http://localhost:3000", "http://127.0.0.1:3000"])
    # Deduplicate while preserving order
    unique_origins = list(dict.fromkeys(o for o in origins if o))

    app.add_middleware(
        CORSMiddleware,
        allow_origins=unique_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Range", "X-Correlation-ID"],
        expose_headers=["Content-Range", "Accept-Ranges", "Content-Length", "X-Correlation-ID"],
    )
