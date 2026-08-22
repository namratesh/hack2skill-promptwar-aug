# Aether Build Plan — 4 Parallel Agents

Splits the build from [SKILLS.md](SKILLS.md) into 4 independent workstreams. Read SKILLS.md first for the full product spec — this file only covers *who builds what and how the pieces plug together*.

---

## Phase 0 — Contract Freeze (blocking, ~15 min, do this before the 4 tracks fork)

Everything below only works in parallel if all 4 agents agree on the API shapes up front. Whoever starts first (recommend: Agent 1) creates these two files and they are treated as **frozen interfaces** — changing them mid-build requires a broadcast to the other 3 agents.

**`backend/app/schemas.py`** (Pydantic) — mirrored by hand into **`frontend/src/types/api.ts`** (TS). Both files must stay in sync.

```python
# Node / Graph
NodeStatus = Literal['locked', 'gap', 'in_progress', 'mastered', 'recommended']

class Node(BaseModel):
    id: str
    label: str
    status: NodeStatus

class Edge(BaseModel):
    source: str
    target: str

# Onboarding
class Question(BaseModel):
    id: str
    text: str
    options: list[str]
    difficulty: Literal['easy', 'medium', 'hard']

# Templates
class TemplateConfig(BaseModel):
    template_id: Literal['text_mcq', 'interactive_slider', 'code_playground']
    config: dict  # shape depends on template_id, see SKILLS.md §6

# Endpoints
POST /api/onboarding/answer
  in:  { question_id: str, selected_option: str, step: int, history: list }
  out: { next_question: Question | null, nodes: list[Node], edges: list[Edge],
         confidence_score: float, recommended_next_node_id: str | null }

POST /api/lesson/start
  in:  { node_id: str }
  out: { explanation: str, template: TemplateConfig }

POST /api/lesson/answer
  in:  { node_id: str, question_id: str, selected_option: str }
  out: { correct: bool, misconception: str | null, template: TemplateConfig | null,
         node_status_update: { id: str, status: NodeStatus } | null,
         confidence_score: float, recommended_next_node_id: str | null }

POST /api/chat/freetext
  in:  { node_id: str | null, message: str, history: list }
  out: { reply: str, template: TemplateConfig | null,
         node_status_update: { id: str, status: NodeStatus } | null }

GET  /api/health -> { status: "ok" }
```

This shape matches the `LearnerStore` schema in SKILLS.md §6 field-for-field, **with two deliberate patches to §6** (§6 predates this file and is now stale on both points):
- `status` gains a `'locked'` value — this is the "3 Grey nodes" state from SKILLS.md §4 step 3, which §6's original 4-value enum had no way to represent. Agent 3 must add `'locked'` (rendered grey) to its Zustand type and to `updateNodeStatus`'s accepted values, not just copy §6 verbatim.
- `Question` (onboarding question: id/text/options/difficulty) is new — §6 never defined it even though `/api/onboarding/answer` returns one. **Ownership: Agent 1** hardcodes the 5-question bank plus the Q3–Q5 adaptive-branching lookup (per SKILLS.md §4 step 4) as static data in `curriculum.py`, same place as the 10-node graph — this is deterministic branching on `step`/prior answers, not an LLM call, so it does not belong to Agent 2.

---

## Agent 1 — Backend API (FastAPI plumbing)

**Owns:** `backend/app/main.py`, `routers/`, `schemas.py`, `config.py`, `services/tutor_engine.py` (interface only), `services/curriculum.py`, resilience/timeout wrapper. Does **not** write any LangChain/LangGraph/prompt code — that's Agent 2.

1. Scaffold FastAPI project: `backend/app/main.py`, `requirements.txt` (`fastapi`, `uvicorn[standard]`, `pydantic-settings`, `python-dotenv`, `httpx`).
2. `config.py`: load `GROQ_API_KEY`, `GROQ_BASE_URL` via `pydantic-settings`, read from `backend/.env` (move the key out of repo root — see note below).
3. Write `schemas.py` per the Phase 0 contract. Treat this as the first deliverable — post/commit it early so Agents 2 and 3 aren't blocked.
4. `services/curriculum.py`: hardcode the initial 10-node prerequisite knowledge graph (id/label/prereq edges) as static Python data — this is what seeds the onboarding response. Also hardcode the **5-question onboarding bank** here (matching the new `Question` schema from Phase 0) plus the Q3–Q5 adaptive-branching table (which question comes next given `step` + prior answer correctness/difficulty) — this is static lookup logic, not an LLM call, so it stays out of Agent 2's scope.
5. `services/tutor_engine.py`: define an **abstract interface** (Protocol or ABC) with the methods the routers call:
   - `grade_onboarding_answer(...)`, `plan_path(...)`, `start_lesson(node_id)`, `grade_lesson_answer(...)`, `handle_freetext(...)`
   Provide a trivial stub implementation (returns canned data) so routers and the frontend can be exercised end-to-end before Agent 2's real engine lands. Swap the stub for Agent 2's real `LangGraphTutorEngine` via one import once it's ready.
6. Routers (`routers/onboarding.py`, `lesson.py`, `chat.py`): thin — validate request, call `tutor_engine`, return response. No business logic here.
7. **Timeout wrapper**: wrap every `tutor_engine` call in `asyncio.wait_for(..., timeout=4.0)`. On `TimeoutError` or any exception, return HTTP 504/502 fast (do not hang) — the frontend's own fallback (Agent 3) depends on the backend failing *quickly*, not on the backend itself serving fallback content. Keep this at 4.0s exactly and leave headroom below Agent 3's frontend abort timeout (~4.5s) — if both fire at the same instant it's a race instead of a clean "backend times out first, frontend catches the error" order.
8. CORS middleware: allow `http://localhost:5173` (Vite dev origin) — confirm actual port with Agent 3.
9. `GET /api/health` for container healthchecks (Agent 4 needs this).
10. Smoke-test every route with `httpie`/`curl` against the stub engine before handing off.

**Note on `.env`:** move `GROQ_API_KEY`/`GROQ_BASE_URL` from the repo-root `.env` into `backend/.env` so the key never ships to the frontend bundle. Add `backend/.env` to `.gitignore` if not already covered, and create `backend/.env.example` with blank values.

---

## Agent 2 — LangGraph / LangChain (AI orchestration)

**Owns:** `backend/app/services/langgraph_engine.py`, `backend/app/prompts/`. Implements the `tutor_engine` interface Agent 1 defines in Phase 0 — do not touch routers, FastAPI app setup, or CORS.

1. Two `ChatOpenAI` (langchain-openai) clients pointed at `GROQ_BASE_URL`: `grader_llm` (`openai/gpt-oss-20b`, low temperature) and `explainer_llm` (`openai/gpt-oss-120b`).
2. Structured-output Pydantic schemas for LLM responses (use `.with_structured_output(...)`):
   - `GradeResult { correct: bool, misconception: str | null }`
   - `LessonContent { explanation: str, mcq_options: list[str], correct_index: int }`
   - `TemplatePivot { template_id: Literal[...], config: dict }`
   - `PathPlan { ordered_node_ids: list[str], confidence_delta: float }`
3. Prompt templates in `prompts/`: grading prompt (fast, terse — feeds `grader_llm`), misconception-extraction prompt, explanation+MCQ generation prompt, template-selection prompt, free-text intent-routing prompt. Keep prompts in separate `.py` or `.jinja` files, not inline strings in graph code, so they're easy to iterate on independently under time pressure.
4. **Tactical pivot — skip `StateGraph`, use sequential LangChain chains.** The actual control flow needed (grade → if wrong: extract misconception + pick template; if correct: bump confidence + recommend next node) is an `if/else`, not a graph with real branching/looping. A compiled `StateGraph` buys nothing visible in the demo and is one more thing that can fail to compile under time pressure — a broken chain is a one-line `if` to fix, a broken graph can eat 30+ minutes. Implement as two calls instead:
   - Call `grader_llm` (20b) once with structured output `GradeResult { correct, misconception }`.
   - If wrong, call `explainer_llm` (120b) once more for `TemplatePivot { template_id, config }`; if correct, skip straight to confidence bump + `recommended_next_node_id` lookup (no LLM call needed for that part).
   - This is functionally identical to SKILLS.md §4 Phase 2's wiring — same inputs/outputs, same two-model split — just without the graph runtime. If you have LangGraph time to spare after the core loop works end-to-end, wrapping this in a real `StateGraph` is a safe *later* upgrade since it sits entirely behind the Protocol from step 5; do not start with it.
5. Implement `LangGraphTutorEngine` satisfying Agent 1's `tutor_engine` Protocol — one method per route, each invoking the chain(s) above (a smaller direct chain for onboarding, which is even simpler: no wrong/right branching, just next-question lookup + optional graph update). If you end up compiling a real `StateGraph` per step 4's stretch option, **compile it without a checkpointer** (`graph.compile()`, not `graph.compile(checkpointer=MemorySaver())`) — FastAPI is stateless per-request here and the Phase 0 contract already passes `history` in every request body, so thread-scoped checkpoint persistence is pure risk (serialization errors, memory growth) for no benefit.
6. `handle_freetext`: separate lightweight chain — classify intent, decide whether to update the knowledge graph and/or emit a `template_id`, per SKILLS.md §4 Phase 4.
7. Write a standalone test script (`backend/scripts/test_engine.py`) that calls each method with sample inputs and prints output — lets you validate prompts/chains without needing the FastAPI server or frontend running.
8. Keep every LLM call using LangChain's own `timeout=` / `max_retries=` params set conservatively (~1.5–2s each, since two sequential calls can happen on the wrong-answer path and both must fit under Agent 1's outer 4.0s `asyncio.wait_for`).
9. Once stable, swap the import in `services/tutor_engine.py` factory from the stub to `LangGraphTutorEngine` — coordinate this handoff with Agent 1.

---

## Agent 3 — Frontend (React/TS)

**Owns:** everything under `frontend/`. Depends only on the Phase 0 contract (`types/api.ts`), not on Agents 1/2 being finished — build against a local mock/fallback first.

1. Scaffold: Vite + React 18 + TS. Add Tailwind, Shadcn/ui, Zustand, React Flow, `react-countup`, a charting lib for the loss curve (e.g. `recharts`).
2. `types/api.ts`: hand-mirror Agent 1's `schemas.py` shapes (Node, Edge, TemplateConfig, request/response types per endpoint).
3. `lib/fallbackContent.ts`: 3 hardcoded explanation+MCQ objects + 1 generic backup slider config, matching SKILLS.md §5.
4. `lib/api.ts`: fetch wrapper per endpoint, each call wrapped in `AbortController` with a ~4.5s timeout — slightly *longer* than the backend's 4.0s `asyncio.wait_for` (Agent 1), so the backend's own timeout error wins the race and returns a clean error response instead of the frontend aborting the connection first. On timeout/network error/non-2xx, return the matching entry from `fallbackContent.ts` instead of throwing — callers should never need their own try/catch for the network path.
5. `store/learnerStore.ts`: implement the exact Zustand interface from SKILLS.md §6, with `persist` middleware to `localStorage`.
6. Components, in build order (each is independently testable against mock data before the backend is live):
   - `KnowledgeGraph.tsx` (React Flow canvas, node coloring by status — include `'locked'` → grey alongside gap/in_progress/mastered/recommended, per the Phase 0 patch above; glowing dotted recommended-path edge)
   - `OnboardingWizard.tsx` (5-question flow; after Q2's response, push nodes/edges into the store — this is the "Graph Wake-Up" beat)
   - `ChatPanel.tsx` (skeleton loader, renders whichever `currentTemplate` is active)
   - `templates/TextMcq.tsx`, `templates/InteractiveSlider.tsx` (with live loss-curve chart), `templates/CodePlayground.tsx`
   - `MisconceptionBanner.tsx` (sticky top banner). Auto-*shrink* after 5s via `setTimeout` — down to a small persistent colored pill, e.g. "⚠️ Misconception detected" — do not fully unmount it; if the judge is mid-read when it shrinks, this is the differentiator moment of the whole demo and it should never fully disappear. Also add a manual dismiss (×) button so the judge can control timing themselves.
   - `CelebrationCard.tsx` (toast + persistent "Concept Mastered → Continue" card)
   - `ConfidenceScore.tsx` (`react-countup` between `previousConfidenceScore` and `confidenceScore`)
   - Free-text input box wired to `/api/chat/freetext`
7. Wire the full sequence end-to-end against the mock/fallback path first (no backend needed), then swap in real `lib/api.ts` calls once Agent 1's routes are live.
8. Manually run through the full judge script (SKILLS.md §4) in the browser before calling this done — this is a demo-scored build, not just a passing build.

---

## Agent 4 — Containerization

**Owns:** `backend/Dockerfile`, `frontend/Dockerfile`, root `docker-compose.yml`, `.dockerignore` files, `.env.example` files, run scripts, README quickstart. Can start immediately — Dockerfiles don't need finished app code, just the expected entrypoints/ports from Agents 1 & 3.

1. `backend/Dockerfile`: `python:3.12-slim` base, install `requirements.txt`, run `uvicorn app.main:app --host 0.0.0.0 --port 8000`.
2. `frontend/Dockerfile`: multi-stage — `node:20-alpine` build stage (`npm ci && npm run build`), serve via `nginx:alpine` (or `vite preview` for simplicity during the hackathon — nginx is more "production" but costs setup time; recommend `vite preview --host` given the 3-hour clock).
3. Root `docker-compose.yml`: two services (`backend`, `frontend`), `backend` reads env from `backend/.env`, `frontend` gets `VITE_API_BASE_URL=http://backend:8000` (or `http://localhost:8000` if frontend calls from the browser, not container-to-container — confirm with Agent 3 whether API calls originate browser-side, which they will, so use `localhost:8000` and just use compose for convenience/process management, not for network routing between them). **Critical: since the browser (not the frontend container) is the one calling `localhost:8000`, the `backend` service MUST publish its port to the host** — `ports: ["8000:8000"]` under `backend`, with a comment (`# CRITICAL: must map to host — browser calls localhost:8000 directly, not container-to-container`) so this doesn't get silently dropped in a rushed compose file. Without it the frontend gets `ECONNREFUSED` even though both containers are "up."
4. Healthcheck in compose for `backend` hitting `GET /api/health` (from Agent 1).
5. `.env.example` at repo root and inside `backend/` — never commit real keys; confirm `.gitignore` covers both `.env` locations.
6. `README.md` quickstart: `docker compose up --build`, one command, judge-runnable.
7. Stretch (only if time remains): a `SIMULATE_OFFLINE` env toggle on the backend that makes it artificially hang/503, to rehearse the frontend fallback path (SKILLS.md §5) without physically pulling Wi-Fi.

---

## Sync Points

- **T+15min:** Phase 0 contract (`schemas.py` + `types/api.ts`) frozen and shared. Nothing below this line should block on it after this point.
- **Mid-build:** Agent 1 hands off the `tutor_engine` interface to Agent 2; Agent 2 develops against it without needing Agent 1's routers to change.
- **Late build:** Agent 1 swaps stub engine → Agent 2's real engine; Agent 3 swaps fallback-only → real `lib/api.ts` calls; Agent 4's compose file ties both running services together for a final full-stack smoke test.
- **Final 15 min:** everyone in the same room — run the judge script (SKILLS.md §8) against `docker compose up`, not against individual dev servers.
