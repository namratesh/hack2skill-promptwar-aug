# Project Aether — Adaptive Learning Intelligence

An AI tutor that maps the learner's knowledge, detects misconceptions, and pivots its teaching UI in real time. See [SKILLS.md](SKILLS.md) for the full product spec and [AGENTS_PLAN.md](AGENTS_PLAN.md) for the build breakdown.

## Quickstart (judges — start here)

**1. Add your Groq API key** (one-time setup, ~10 seconds):

```bash
cp backend/.env.example backend/.env
# then edit backend/.env and fill in:
#   GROQ_API_KEY=your-key-here
#   GROQ_BASE_URL=https://api.groq.com/openai/v1
```

**2. Run everything:**

```bash
docker compose up --build
```

**3. Open the app:**

- Frontend: http://localhost:5173
- Backend health check: http://localhost:8000/api/health

That's it — one command, two services (`backend` FastAPI on port 8000, `frontend` Vite preview server on port 5173). The browser talks to the backend directly at `localhost:8000`; Docker Compose here is purely for spinning up both services together, not for inter-container networking.

## Notes

- If `backend/.env` is missing or empty, the backend container will still start but any call that hits Groq will fail — the frontend's built-in fallback content (`frontend/src/lib/fallbackContent.ts`) is designed to cover exactly this case, so the demo still works without a key, just without live LLM responses.
- To stop: `docker compose down`.
- To rebuild after pulling new code: `docker compose up --build`.
