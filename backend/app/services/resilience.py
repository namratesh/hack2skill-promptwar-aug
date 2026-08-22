"""
Resilience/timeout wrapper for tutor_engine calls (AGENTS_PLAN.md Agent 1,
task 7). Every router handler awaits its tutor_engine call through
`call_with_timeout` instead of awaiting it directly.

Timeout is fixed at 4.0s exactly — the frontend's own AbortController fires
at ~4.5s (Agent 3), so this backend timeout must win the race and return a
clean HTTP error instead of the frontend aborting the connection first.
"""
import asyncio
from typing import Awaitable, TypeVar

from fastapi import HTTPException

from app.config import settings
from app.logging_config import get_logger

logger = get_logger(__name__)

T = TypeVar("T")

TUTOR_ENGINE_TIMEOUT_SECONDS = settings.tutor_engine_timeout_seconds


async def call_with_timeout(coro: Awaitable[T]) -> T:
    """Await `coro` with a hard 4.0s timeout. On timeout -> 504. On any
    other exception from the engine -> 502. Never hangs past the timeout.

    Error details are intentionally generic to avoid leaking internal
    implementation information to API consumers.
    """
    try:
        return await asyncio.wait_for(coro, timeout=TUTOR_ENGINE_TIMEOUT_SECONDS)
    except asyncio.TimeoutError:
        logger.warning("tutor_engine call timed out after %.1fs", TUTOR_ENGINE_TIMEOUT_SECONDS)
        raise HTTPException(
            status_code=504,
            detail="The request timed out. Please try again.",
        )
    except HTTPException:
        raise
    except Exception:
        # Log the full exception internally but return a sanitised message
        # to the client — never expose stack traces or internal error text.
        logger.exception("tutor_engine call failed")
        raise HTTPException(
            status_code=502,
            detail="An internal error occurred. Please try again.",
        )

