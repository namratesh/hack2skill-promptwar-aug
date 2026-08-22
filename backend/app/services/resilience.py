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

T = TypeVar("T")

TUTOR_ENGINE_TIMEOUT_SECONDS = settings.tutor_engine_timeout_seconds


async def call_with_timeout(coro: Awaitable[T]) -> T:
    """Await `coro` with a hard 4.0s timeout. On timeout -> 504. On any
    other exception from the engine -> 502. Never hangs past the timeout."""
    try:
        return await asyncio.wait_for(coro, timeout=TUTOR_ENGINE_TIMEOUT_SECONDS)
    except asyncio.TimeoutError:
        raise HTTPException(
            status_code=504,
            detail="tutor_engine timed out",
        )
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001 - deliberately broad, see docstring
        raise HTTPException(
            status_code=502,
            detail=f"tutor_engine error: {exc}",
        )
