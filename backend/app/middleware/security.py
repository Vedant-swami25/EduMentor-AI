"""Production security headers and lightweight sliding-window auth rate limiter.

Note: The in-memory rate limiter protects single-instance deployments cleanly
with zero paid dependencies. For multi-worker horizontal scaling in production,
back this limiter with Redis / Upstash.
"""
from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings

AUTH_RATE_LIMITED_PREFIXES = (
    "/api/v1/auth/login",
    "/api/v1/auth/register",
    "/api/v1/auth/forgot-password",
    "/api/v1/auth/reset-password",
)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach standard browser hardening headers to every HTTP response."""

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        if request.url.path.startswith("/api/v1/auth/"):
            response.headers.setdefault("Cache-Control", "no-store")
        if settings.APP_ENV.lower() == "production":
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response


class AuthRateLimitMiddleware(BaseHTTPMiddleware):
    """Sliding-window rate limiter protecting authentication endpoints from abuse."""

    def __init__(self, app, max_requests: int = 30, window_seconds: int = 60) -> None:
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next) -> Response:
        # Bypass in automated test environment to avoid tripping multi-signup fixtures
        if settings.APP_ENV.lower() == "test":
            return await call_next(request)

        path = request.url.path
        if request.method == "POST" and any(path.startswith(p) for p in AUTH_RATE_LIMITED_PREFIXES):
            client_ip = request.client.host if request.client else "unknown"
            key = f"{client_ip}:{path}"
            now = time.monotonic()
            cutoff = now - self.window_seconds
            bucket = self._hits[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    headers={"Retry-After": str(self.window_seconds)},
                    content={
                        "success": False,
                        "message": "Too many authentication requests. Please wait a minute and retry.",
                        "detail": "Rate limit exceeded",
                        "code": "RATE_LIMITED",
                    },
                )
            bucket.append(now)

        return await call_next(request)
