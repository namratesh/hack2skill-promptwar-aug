"""
App configuration. Loads GROQ_API_KEY / GROQ_BASE_URL (and the two model
name overrides already present in backend/.env) via pydantic-settings.

Agent 2 (LangGraph engine) should import `settings` from here rather than
reading os.environ directly, so there is a single source of truth for the
Groq connection details.
"""
from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve backend/.env by file location (not cwd) so this works whether
# uvicorn is launched from the repo root, from backend/, or from a
# Docker WORKDIR that maps backend/ -> /app (Agent 4's container).
_BACKEND_DIR = Path(__file__).resolve().parent.parent
_ENV_FILE = _BACKEND_DIR / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    groq_api_key: str = ""
    groq_base_url: str = "https://api.groq.com/openai/v1"

    # Optional model overrides — present in backend/.env, consumed by
    # Agent 2's engine. Kept here so there's one settings object for both.
    gpt_model: str = "openai/gpt-oss-120b"
    gpt_small_model: str = "openai/gpt-oss-20b"

    @field_validator(
        "groq_api_key",
        "groq_base_url",
        "gpt_model",
        "gpt_small_model",
        mode="before",
    )
    @classmethod
    def strip_wrapping_quotes(cls, value: object) -> object:
        # Docker Compose `env_file` keeps surrounding quotes as part of the
        # value. That turns GROQ_BASE_URL into .../v1" and the Groq request
        # into POST .../openai/v1%22/chat/completions → 404.
        if isinstance(value, str):
            return value.strip().strip("\"'")
        return value

    # Backend-side timeout for every tutor_engine call (seconds). Keep this
    # BELOW the frontend's AbortController timeout (~4.5s per AGENTS_PLAN.md)
    # so the backend's own timeout error wins the race.
    tutor_engine_timeout_seconds: float = 4.0

    # Comma-separated in env (CORS_ALLOW_ORIGINS). Starlette returns 400
    # "Disallowed CORS origin" on OPTIONS if the browser Origin is missing.
    cors_allow_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://hack2skill-promptwar-aug-g76a.vercel.app",
        "https://hack2skill-promptwar-aug.vercel.app",
    ]
    # Preview / hashed Vercel URLs (Origin: https://<project>-<hash>.vercel.app).
    cors_allow_origin_regex: str = r"https://([a-z0-9-]+\.)*vercel\.app"

    @field_validator("cors_allow_origins", mode="before")
    @classmethod
    def split_cors_origins(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith("["):
                import json

                return json.loads(stripped)
            return [part.strip() for part in stripped.split(",") if part.strip()]
        return value

    # Which tutor_engine implementation get_tutor_engine() returns.
    # "langgraph" = real Groq-backed engine (default). "stub" = deterministic
    # canned engine that guarantees hitting the exact SKILLS.md §4/§8 demo
    # numbers with zero network dependency — flip via TUTOR_ENGINE=stub in
    # backend/.env as a judge-day fallback if Wi-Fi/API access is unreliable.
    tutor_engine: str = "langgraph"

    # In-memory rate limiter: max requests per IP per minute.
    rate_limit_rpm: int = 60


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
