"""
Security middleware for the Aether backend.

Provides three ASGI middleware classes:
- SecurityHeadersMiddleware: adds defense-in-depth HTTP response headers
- RequestIdMiddleware: generates a unique request ID for tracing
- RateLimitMiddleware: simple in-memory sliding-window rate limiter
"""
import time
import uuid
from collections import defaultdict
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.logging_config import get_logger, request_id_ctx

logger = get_logger(__name__)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Adds standard security headers to every response.

    These headers provide defense-in-depth against common web attacks
    (XSS, clickjacking, MIME sniffing, information leakage).
    """

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[override]
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=()"
        )
        response.headers["Cache-Control"] = "no-store"
        return response


class RequestIdMiddleware(BaseHTTPMiddleware):
    """Generates a unique request ID for every incoming request.

    The ID is attached to the response as ``X-Request-ID`` and stored in a
    context variable so the structured logger can include it automatically.
    """

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[override]
        rid = uuid.uuid4().hex[:12]
        token = request_id_ctx.set(rid)
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = rid
            return response
        finally:
            request_id_ctx.reset(token)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Simple in-memory sliding-window rate limiter by client IP.

    Allows up to ``max_requests`` requests per ``window_seconds`` per IP.
    Returns HTTP 429 when the limit is exceeded.

    Note: this is suitable for a single-process demo deployment. A production
    system would use Redis or a dedicated rate-limiting service.
    """

    def __init__(self, app, max_requests: int = 60, window_seconds: int = 60):  # type: ignore[no-untyped-def]
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._requests: dict[str, list[float]] = defaultdict(list)

    def _client_ip(self, request: Request) -> str:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    def _cleanup(self, ip: str, now: float) -> None:
        cutoff = now - self.window_seconds
        self._requests[ip] = [
            t for t in self._requests[ip] if t > cutoff
        ]

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[override]
        # Skip rate limiting for health checks.
        if request.url.path == "/api/health":
            return await call_next(request)

        ip = self._client_ip(request)
        now = time.monotonic()
        self._cleanup(ip, now)

        if len(self._requests[ip]) >= self.max_requests:
            logger.warning("Rate limit exceeded for IP %s", ip)
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please try again later."},
            )

        self._requests[ip].append(now)
        return await call_next(request)
