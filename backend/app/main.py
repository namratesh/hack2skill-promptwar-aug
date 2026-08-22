from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.logging_config import get_logger, setup_logging
from app.middleware import (
    RateLimitMiddleware,
    RequestIdMiddleware,
    SecurityHeadersMiddleware,
)
from app.routers import chat, lesson, onboarding
from app.schemas import HealthResponse

# Initialise structured JSON logging before anything else runs.
setup_logging()
logger = get_logger(__name__)

app = FastAPI(
    title="Project Aether API",
    # Disable interactive API docs in production to reduce attack surface.
    docs_url="/api/docs" if settings.tutor_engine == "stub" else None,
    redoc_url=None,
)

# --- Middleware stack (applied in reverse registration order) ---------
# 1. Security response headers on every response.
app.add_middleware(SecurityHeadersMiddleware)

# 2. Unique request ID for tracing / log correlation.
app.add_middleware(RequestIdMiddleware)

# 3. In-memory per-IP rate limiter.
app.add_middleware(
    RateLimitMiddleware,
    max_requests=settings.rate_limit_rpm,
    window_seconds=60,
)

# 4. CORS — placed last so it processes first (ASGI ordering).
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allow_origins,
    allow_origin_regex=settings.cors_allow_origin_regex or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(onboarding.router)
app.include_router(lesson.router)
app.include_router(chat.router)

logger.info("Aether API started (engine=%s)", settings.tutor_engine)


@app.get("/api/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """Liveness probe for container healthchecks (Docker / Kubernetes)."""
    return HealthResponse(status="ok")
