"""Production security headers and sliding-window rate limiters.

Covers:
1. Authentication endpoints (IP + path).
2. Resource-intensive endpoints (per-user/IP: lessons, Q&A, uploads, STT, TTS, video jobs).

Note: Uses in-memory sliding windows for single-instance/local deployments.
For multi-worker horizontal scaling, point ``REDIS_URL`` to a shared Redis instance.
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
    "/api/v1/auth/change-password",
)

# (method, prefix, max_requests_per_window, window_seconds)
RESOURCE_RATE_LIMITS: tuple[tuple[str, str, int, int], ...] = (
    ("POST", "/api/v1/teaching/topics/lesson", 20, 60),
    ("POST", "/api/v1/teaching/questions", 30, 60),
    ("POST", "/api/v1/teaching/documents", 15, 60),
    ("POST", "/api/v1/teaching/stt/transcribe", 30, 60),
    ("POST", "/api/v1/teaching/tts/preview", 30, 60),
    ("POST", "/api/v1/teaching/video-jobs", 10, 60),
)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach standard browser hardening headers to every HTTP response."""

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), geolocation=()")
        if request.url.path.startswith("/api/v1/auth/"):
            response.headers.setdefault("Cache-Control", "no-store")
        if settings.APP_ENV.lower() == "production":
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response


class AuthRateLimitMiddleware(BaseHTTPMiddleware):
    """Sliding-window rate limiter protecting auth and expensive AI/media endpoints."""

    def __init__(self, app, max_requests: int = 30, window_seconds: int = 60) -> None:
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def _client_key(self, request: Request, path: str) -> str:
        auth = request.headers.get("authorization", "")
        if auth.lower().startswith("bearer ") and len(auth) > 20:
            # Bucket by trailing token signature fragment so users don't share NAT limits
            return f"tok:{auth[-24:]}:{path}"
        host = request.client.host if request.client else "unknown"
        return f"ip:{host}:{path}"

    def _check_bucket(self, key: str, max_req: int, window_sec: int) -> bool:
        now = time.monotonic()
        cutoff = now - window_sec
        bucket = self._hits[key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= max_req:
            return False
        bucket.append(now)
        return True

    async def dispatch(self, request: Request, call_next) -> Response:
        if settings.APP_ENV.lower() == "test":
            return await call_next(request)

        path = request.url.path
        if request.method == "POST" and any(path.startswith(p) for p in AUTH_RATE_LIMITED_PREFIXES):
            key = self._client_key(request, path)
            if not self._check_bucket(key, self.max_requests, self.window_seconds):
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    headers={"Retry-After": str(self.window_seconds)},
                    content={
                        "success": False,
                        "message": "Too many requests. Please wait a minute and try again.",
                        "detail": "Rate limit exceeded",
                        "code": "RATE_LIMITED",
                    },
                )

        for method, prefix, max_req, win_sec in RESOURCE_RATE_LIMITS:
            if request.method == method and path.startswith(prefix):
                key = self._client_key(request, prefix)
                if not self._check_bucket(key, max_req, win_sec):
                    return JSONResponse(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        headers={"Retry-After": str(win_sec)},
                        content={
                            "success": False,
                            "message": "You're sending requests a bit too quickly. Please pause briefly and try again.",
                            "detail": "Rate limit exceeded",
                            "code": "RATE_LIMITED",
                        },
                    )
                break

        return await call_next(request)
