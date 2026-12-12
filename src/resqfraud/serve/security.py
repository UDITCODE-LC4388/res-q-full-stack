"""Production security middleware, rate limiting, authentication, and input guards."""

from __future__ import annotations

import hmac
import os
import time
from collections import defaultdict, deque
from threading import Lock
from typing import Callable

from fastapi import HTTPException, Request, Response, status
from starlette.middleware.base import BaseHTTPMiddleware

ALLOWED_DATASETS = frozenset({"ulb", "ieee_cis"})
ALLOWED_CONSOLE_CONTROLS = frozenset({
    "PLAY",
    "PAUSE",
    "STEP",
    "RESET",
    "BUDGET_DELTA",
    "ARM_NEXT",
    "ARM_SET",
    "DATASET_SET",
    "TAP_CARD",
})

DEFAULT_ALLOWED_ORIGINS = [
    "http://127.0.0.1:5173",
    "http://localhost:5173",
    "http://127.0.0.1:5174",
    "http://localhost:5174",
    "https://uditcode-lc4388.github.io",
    "https://res-q-full-stack.vercel.app",
    "https://res-q-full-stack-u9yy.vercel.app",
    "https://res-q-full-stack.onrender.com",
    "https://res-q-full-stack-uhb2.onrender.com",
]


def get_allowed_origins() -> list[str]:
    raw = os.getenv("RESQ_ALLOWED_ORIGINS", "").strip()
    if not raw:
        return list(DEFAULT_ALLOWED_ORIGINS)
    return [o.strip() for o in raw.split(",") if o.strip()]


def get_allowed_hosts() -> list[str]:
    raw = os.getenv("RESQ_ALLOWED_HOSTS", "").strip()
    if not raw:
        return ["127.0.0.1", "localhost", "testserver", "*.vercel.app", "*.onrender.com", "*.up.railway.app"]
    return [h.strip() for h in raw.split(",") if h.strip()]


def get_configured_api_key() -> str | None:
    key = os.getenv("RESQ_API_KEY", "").strip()
    return key or None


def verify_api_key(request: Request) -> None:
    """Enforce constant-time API key check when RESQ_API_KEY is configured."""
    expected = get_configured_api_key()
    if expected is None:
        return
    provided = request.headers.get("X-API-Key", "").strip()
    if not provided:
        auth = request.headers.get("Authorization", "").strip()
        if auth.lower().startswith("bearer "):
            provided = auth[7:].strip()
    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )


def verify_websocket_key(headers: dict[str, str], query_params: dict[str, str]) -> bool:
    """Verify WebSocket API key if RESQ_API_KEY is configured."""
    expected = get_configured_api_key()
    if expected is None:
        return True
    provided = headers.get("x-api-key", "").strip() or query_params.get("token", "").strip()
    return bool(provided and hmac.compare_digest(provided, expected))


class SlidingWindowRateLimiter:
    """Thread-safe per-client IP sliding-window rate limiter."""

    def __init__(self, max_requests: int = 240, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def allow(self, key: str) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                retry_after = max(1, int(self.window_seconds - (now - q[0])))
                return False, retry_after
            q.append(now)
            return True, 0


class SecurityHeadersAndLimitsMiddleware(BaseHTTPMiddleware):
    """Adds strict HTTP security headers, body size caps, and rate limiting."""

    def __init__(
        self,
        app: Callable,
        max_body_bytes: int = 1_048_576,
        rate_limit_per_min: int | None = None,
        heavy_limit_per_min: int | None = None,
    ) -> None:
        super().__init__(app)
        self.max_body_bytes = max_body_bytes
        general_limit = rate_limit_per_min or int(os.getenv("RESQ_RATE_LIMIT_PER_MIN", "300"))
        heavy_limit = heavy_limit_per_min or int(os.getenv("RESQ_HEAVY_RATE_LIMIT_PER_MIN", "60"))
        self.general_limiter = SlidingWindowRateLimiter(max_requests=general_limit, window_seconds=60)
        self.heavy_limiter = SlidingWindowRateLimiter(max_requests=heavy_limit, window_seconds=60)

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # 1. Payload size guard
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                if int(content_length) > self.max_body_bytes:
                    return Response(
                        content='{"detail":"Request payload too large"}',
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        media_type="application/json",
                    )
            except ValueError:
                return Response(
                    content='{"detail":"Invalid Content-Length header"}',
                    status_code=status.HTTP_400_BAD_REQUEST,
                    media_type="application/json",
                )

        # 2. Per-IP sliding-window rate limiting
        client_ip = request.client.host if request.client else "unknown"
        path = request.url.path
        limiter = self.heavy_limiter if path.startswith("/v1/quantum/simulate") else self.general_limiter
        allowed, retry_after = limiter.allow(f"{client_ip}:{path.startswith('/v1/quantum/simulate')}")
        if not allowed:
            return Response(
                content='{"detail":"Rate limit exceeded. Try again shortly."}',
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                media_type="application/json",
                headers={"Retry-After": str(retry_after)},
            )

        response = await call_next(request)

        # 3. Security headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        )
        if request.url.scheme == "https" or os.getenv("RESQ_PRODUCTION", "").lower() in ("1", "true", "yes"):
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response
