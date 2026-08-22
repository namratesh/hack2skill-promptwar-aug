"""Agent 2 — LangChain orchestration engine for the Aether adaptive tutor.

Implements `LangGraphTutorEngine`, which structurally satisfies
`app.services.tutor_engine.TutorEngineProtocol` (same method names /
signatures / return types) without importing or modifying that file's
Protocol class itself — see AGENTS_PLAN.md Agent 2 for the ownership split.

Despite the module name (kept for the ownership-path in AGENTS_PLAN.md), this
does NOT use LangGraph's `StateGraph`. Per AGENTS_PLAN.md Agent 2 step 4, the
actual control flow (grade -> if wrong: extract misconception + pick
template; if correct: bump confidence + recommend next node) is a plain
if/else, so it's implemented as plain sequential LangChain chains
(`prompt | llm.with_structured_output(Schema)`), invoked directly from async
methods. This is a deliberate tactical choice to avoid graph-compile risk
under hackathon time pressure.

Integration note (post-merge): this engine originally shipped with a
self-contained placeholder knowledge graph + 5-question bank (built before
Agent 1's real `curriculum.py` existed). That placeholder data has since been
swapped for `app.services.curriculum`'s real 10-node graph, adaptive
onboarding bank, and canned-lesson misconception text, so both the stub and
real engines now speak the same node-id vocabulary and hit the same
SKILLS.md §4/§8 demo beats (34% -> 41% confidence, gradient_descent ->
chain_rule handoff, etc). Only the control flow (which chain fires when)
remains Agent 2's original design.

Remaining assumptions/placeholders (flagged for integration awareness):

1. **In-memory, single-session state.** `LangGraphTutorEngine` keeps node
   statuses, confidence score, and a lesson-content cache as instance
   attributes (`self._node_status`, `self._confidence_score`,
   `self._lesson_cache`). There is no per-user/session key anywhere in the
   frozen Phase 0 contract (no user id, no session id in any request body),
   so this matches the contract's implicit assumption of a single learner
   per backend process — fine for a single-judge hackathon demo, NOT
   multi-tenant safe. A real deployment would thread a session id through
   requests and key this state off it.
3. **`question_id` carries the MCQ payload.** `LessonStartResponse` has no
   dedicated field for the generated question id, so `start_lesson` embeds it
   as `template.config["question_id"]`. The frontend must round-trip that
   value back as `LessonAnswerRequest.question_id` for `grade_lesson_answer`
   to find the cached question (options + correct index) it needs to grade
   against. If this round-trip doesn't happen, `grade_lesson_answer` falls
   back to a degraded "general knowledge" grading pass (still returns a
   valid `GradeResult`, just without the exact-option context).
"""
from __future__ import annotations

import asyncio
import os
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Optional
from uuid import uuid4

from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from app.prompts.freetext import FREETEXT_SYSTEM_PROMPT, FREETEXT_USER_TEMPLATE
from app.prompts.grading import GRADING_SYSTEM_PROMPT, GRADING_USER_TEMPLATE
from app.prompts.knowledge_graph import (
    KNOWLEDGE_GRAPH_SYSTEM_PROMPT,
    KNOWLEDGE_GRAPH_USER_TEMPLATE,
)
from app.prompts.lesson_content import (
    LESSON_CONTENT_SYSTEM_PROMPT,
    LESSON_CONTENT_USER_TEMPLATE,
)
from app.prompts.onboarding_question import (
    ONBOARDING_QUESTION_SYSTEM_PROMPT,
    ONBOARDING_QUESTION_USER_TEMPLATE,
)
from app.prompts.path_plan import PATH_PLAN_SYSTEM_PROMPT, PATH_PLAN_USER_TEMPLATE
from app.prompts.template_pivot import (
    TEMPLATE_PIVOT_SYSTEM_PROMPT,
    TEMPLATE_PIVOT_USER_TEMPLATE,
)
from app.services import curriculum
from app.schemas import (
    ChatFreetextResponse,
    Edge,
    LessonAnswerResponse,
    LessonStartResponse,
    Node,
    NodeStatus,
    NodeStatusUpdate,
    OnboardingAnswerResponse,
    Question,
    TemplateConfig,
)

# --- env -----------------------------------------------------------------
# Loaded independently of Agent 1's config.py (see AGENTS_PLAN.md Agent 2 —
# "load these the same way ... since you're working independently of Agent
# 1's config.py"). backend/.env is two levels up from this file
# (backend/app/services/langgraph_engine.py -> backend/.env).
_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(_ENV_PATH, override=False)

GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
GROQ_BASE_URL = os.environ.get("GROQ_BASE_URL", "https://api.groq.com/openai/v1")

GRADER_MODEL = "openai/gpt-oss-20b"
EXPLAINER_MODEL = "openai/gpt-oss-120b"

# Asymmetric timeouts, tuned against live Groq measurements: grader_llm
# (20b, terse prompt) consistently returns in well under 1s, so it gets a
# tight budget; explainer_llm (120b) typically takes 1.5-1.9s, right at the
# edge of a flat 1.8s cutoff (observed occasional false-timeout fallbacks at
# 1.8s), so it gets more room. Worst case on the wrong-answer path (grade
# call timeout + pivot call timeout back-to-back) is 1.2 + 2.2 = 3.4s,
# leaving ~0.6s headroom under Agent 1's outer 4.0s asyncio.wait_for.
_GRADER_TIMEOUT = 1.2
_EXPLAINER_TIMEOUT = 2.2
# 0, not 1, retries: on a timeout, LangChain's built-in retry would
# re-attempt the full call, roughly DOUBLING worst-case latency (~3.6s+
# observed for a single call against live Groq) — dangerously close to
# blowing past Agent 1's outer 4.0s asyncio.wait_for on its own. We'd rather
# fail fast once and let this module's own try/except fallbacks (see
# _safe_pivot and the per-method except blocks) degrade gracefully within
# budget.
_LLM_MAX_RETRIES = 0


# --- structured-output schemas (local to this module; NOT added to the ----
# --- frozen app/schemas.py, per AGENTS_PLAN.md Agent 2 step 2) ------------

class GradeResult(BaseModel):
    correct: bool
    misconception: Optional[str] = Field(
        default=None,
        description="Short first-person-plural explanation of the specific "
        "conceptual mix-up, or null if correct.",
    )


class LessonContent(BaseModel):
    explanation: str
    mcq_options: list[str] = Field(min_length=4, max_length=4)
    correct_index: int = Field(ge=0, le=3)


class OnboardingQuestionGen(BaseModel):
    """Structured-output shape for a single LLM-generated onboarding
    diagnostic question, topic-scoped to the learner's `learning_goal`. Not
    the same as `schemas.Question` (which has no correct-answer field) —
    `correct_index` is stripped off before the question is handed to the
    frontend; see `LangGraphTutorEngine._generate_onboarding_question`."""

    text: str
    options: list[str] = Field(min_length=4, max_length=4)
    correct_index: int = Field(ge=0, le=3)
    difficulty: Literal["easy", "medium", "hard"]


class TemplatePivot(BaseModel):
    template_id: Literal["text_mcq", "interactive_slider", "code_playground"]
    config: dict


class PathPlan(BaseModel):
    ordered_node_ids: list[str]
    confidence_delta: float = Field(ge=0, le=20)


class GraphNodeSpec(BaseModel):
    id: str = Field(description="Unique snake_case concept id")
    label: str = Field(description="Short human-readable concept name")


class GraphEdgeSpec(BaseModel):
    source: str = Field(description="Prerequisite node id")
    target: str = Field(description="Dependent node id")


class KnowledgeGraphGen(BaseModel):
    nodes: list[GraphNodeSpec] = Field(min_length=6, max_length=12)
    edges: list[GraphEdgeSpec]
    gap_node_ids: list[str] = Field(min_length=2, max_length=3)
    locked_preview_ids: list[str] = Field(min_length=2, max_length=4)


class FreetextResult(BaseModel):
    reply: str
    reveals_gap: bool = False
    node_id: Optional[str] = None
    suggest_template: bool = False
    template_id: Optional[
        Literal["text_mcq", "interactive_slider", "code_playground"]
    ] = None
    template_config: dict = Field(default_factory=dict)


def _clamp(value: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, value))


def _slugify_topic(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return slug[:40] or "topic"


def _normalize_template(template: TemplateConfig) -> TemplateConfig:
    """Fill fields the frontend actually reads so LLM/canned configs render."""
    cfg = dict(template.config or {})
    tid = template.template_id
    if tid == "code_playground":
        code = cfg.get("code") or cfg.get("starter_code") or ""
        cfg["code"] = code
        cfg["starter_code"] = code
        cfg.setdefault("language", "javascript")
        cfg.setdefault("caption", "Edit the code, then press Run.")
    elif tid == "text_mcq":
        options = cfg.get("options") or cfg.get("mcq_options") or []
        if isinstance(options, str):
            options = [options]
        cfg["options"] = list(options)
        cfg.setdefault("text", cfg.get("question") or "Which of these is correct?")
        cfg.setdefault("question_id", "mcq")
    elif tid == "interactive_slider":
        cfg.setdefault("min", 0)
        cfg.setdefault("max", 10)
        cfg.setdefault("step", 1)
        cfg.setdefault("label", "Adjust the value")
        cfg.setdefault("caption", "Drag to see the effect.")
        lo = cfg.get("min", 0)
        hi = cfg.get("max", 10)
        cfg.setdefault("default_value", round((lo + hi) / 2))
        cfg.setdefault("optimal_min", lo)
        cfg.setdefault("optimal_max", hi)
    return TemplateConfig(template_id=tid, config=cfg)


# Preset picker labels from the frontend TopicSelect. These keep the
# SKILLS.md demo graph (gradient_descent / chain_rule). Anything typed in
# "Other" is a custom topic and gets its own graph.
_DEMO_LEARNING_GOALS = {
    "neural network fundamentals",
    "how models actually learn (gradient descent, backprop)",
    "optimizers & regularization",
    "not sure — diagnose me",
}


def _is_demo_learning_goal(learning_goal: Optional[str]) -> bool:
    if not learning_goal or not learning_goal.strip():
        return True
    return learning_goal.strip().lower() in _DEMO_LEARNING_GOALS


@dataclass
class TopicGraph:
    """Prerequisite graph generated (or heuristically built) for a custom topic."""

    learning_goal: str
    node_labels: dict[str, str]
    prereq_edges: list[tuple[str, str]]
    gap_ids: list[str]
    locked_preview_ids: list[str]
    all_edges: list[Edge] = field(init=False)

    def __post_init__(self) -> None:
        self.all_edges = [Edge(source=s, target=t) for s, t in self.prereq_edges]

    @property
    def all_node_ids(self) -> list[str]:
        return list(self.node_labels.keys())

    def build_initial_nodes(self) -> list[Node]:
        nodes = [
            Node(id=nid, label=self.node_labels[nid], status="gap") for nid in self.gap_ids
        ]
        nodes += [
            Node(id=nid, label=self.node_labels[nid], status="locked")
            for nid in self.locked_preview_ids
        ]
        return nodes

    def build_initial_edges(self) -> list[Edge]:
        visible = set(self.gap_ids) | set(self.locked_preview_ids)
        return [e for e in self.all_edges if e.source in visible and e.target in visible]

    def build_full_nodes(self, recommended_node_id: Optional[str]) -> list[Node]:
        nodes: list[Node] = []
        for nid, label in self.node_labels.items():
            status: NodeStatus
            if nid == recommended_node_id:
                status = "recommended"
            elif nid in self.gap_ids:
                status = "gap"
            else:
                status = "locked"
            nodes.append(Node(id=nid, label=label, status=status))
        return nodes


def heuristic_topic_graph(learning_goal: str) -> TopicGraph:
    """Deterministic graph used when LLM graph generation fails — still
    scoped to the typed topic, never the ML demo nodes."""
    topic = learning_goal.strip() or "this topic"
    slug = _slugify_topic(topic)
    specs = [
        (f"{slug}_foundations", f"{topic}: Foundations"),
        (f"{slug}_vocabulary", f"{topic}: Key Vocabulary"),
        (f"{slug}_core", f"{topic}: Core Concepts"),
        (f"{slug}_mechanics", f"{topic}: How It Works"),
        (f"{slug}_practice", f"{topic}: Worked Examples"),
        (f"{slug}_pitfalls", f"{topic}: Common Pitfalls"),
        (f"{slug}_techniques", f"{topic}: Techniques"),
        (f"{slug}_mastery", f"{topic}: Fluency"),
    ]
    labels = {nid: label for nid, label in specs}
    ids = [nid for nid, _ in specs]
    edges = [
        (ids[0], ids[1]),
        (ids[0], ids[2]),
        (ids[1], ids[2]),
        (ids[2], ids[3]),
        (ids[3], ids[4]),
        (ids[3], ids[5]),
        (ids[4], ids[6]),
        (ids[5], ids[6]),
        (ids[6], ids[7]),
    ]
    return TopicGraph(
        learning_goal=topic,
        node_labels=labels,
        prereq_edges=edges,
        gap_ids=[ids[2], ids[3]],
        locked_preview_ids=[ids[0], ids[4], ids[5]],
    )


def coerce_topic_graph(gen: KnowledgeGraphGen, learning_goal: str) -> TopicGraph:
    labels: dict[str, str] = {}
    for node in gen.nodes:
        nid = _slugify_topic(node.id)
        if nid and nid not in labels:
            labels[nid] = node.label.strip() or nid.replace("_", " ").title()
    if len(labels) < 4:
        return heuristic_topic_graph(learning_goal)

    valid = set(labels)
    edges: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for edge in gen.edges:
        src, dst = _slugify_topic(edge.source), _slugify_topic(edge.target)
        if src in valid and dst in valid and src != dst and (src, dst) not in seen:
            edges.append((src, dst))
            seen.add((src, dst))
    if not edges:
        ids = list(labels)
        edges = [(ids[i], ids[i + 1]) for i in range(len(ids) - 1)]

    def _pick(requested: list[str], count: int, exclude: set[str]) -> list[str]:
        picked: list[str] = []
        for raw in requested:
            nid = _slugify_topic(raw)
            if nid in valid and nid not in exclude and nid not in picked:
                picked.append(nid)
            if len(picked) == count:
                return picked
        for nid in labels:
            if nid not in exclude and nid not in picked:
                picked.append(nid)
            if len(picked) == count:
                break
        return picked

    gap_ids = _pick(gen.gap_node_ids, 2, set())
    locked = _pick(gen.locked_preview_ids, 3, set(gap_ids))
    return TopicGraph(
        learning_goal=learning_goal.strip(),
        node_labels=labels,
        prereq_edges=edges,
        gap_ids=gap_ids,
        locked_preview_ids=locked,
    )


class LangGraphTutorEngine:
    """Structurally satisfies `TutorEngineProtocol` from
    `app.services.tutor_engine`. See module docstring for state/placeholder
    caveats.
    """

    def __init__(self) -> None:
        self.grader_llm = ChatOpenAI(
            model=GRADER_MODEL,
            base_url=GROQ_BASE_URL,
            api_key=GROQ_API_KEY,
            temperature=0.1,
            timeout=_GRADER_TIMEOUT,
            max_retries=_LLM_MAX_RETRIES,
        )
        self.explainer_llm = ChatOpenAI(
            model=EXPLAINER_MODEL,
            base_url=GROQ_BASE_URL,
            api_key=GROQ_API_KEY,
            temperature=0.4,
            timeout=_EXPLAINER_TIMEOUT,
            max_retries=_LLM_MAX_RETRIES,
        )
        # Path planning (10-node reasoning + JSON) is a standalone call under
        # its own 4.0s asyncio.wait_for (not stacked with a second call like
        # the wrong-answer grade->pivot path is), so it can afford more
        # headroom. Measured against live Groq: the 10-node PathPlan prompt
        # reliably needed ~1.9-2.5s and was timing out (falling back to the
        # static node order) at the shared 1.8s budget, so it gets its own
        # slightly longer-timeout client.
        self.path_planner_llm = ChatOpenAI(
            model=EXPLAINER_MODEL,
            base_url=GROQ_BASE_URL,
            api_key=GROQ_API_KEY,
            temperature=0.4,
            timeout=3.2,
            max_retries=0,
        )

        grading_prompt = ChatPromptTemplate.from_messages(
            [("system", GRADING_SYSTEM_PROMPT), ("user", GRADING_USER_TEMPLATE)]
        )
        lesson_prompt = ChatPromptTemplate.from_messages(
            [
                ("system", LESSON_CONTENT_SYSTEM_PROMPT),
                ("user", LESSON_CONTENT_USER_TEMPLATE),
            ]
        )
        pivot_prompt = ChatPromptTemplate.from_messages(
            [
                ("system", TEMPLATE_PIVOT_SYSTEM_PROMPT),
                ("user", TEMPLATE_PIVOT_USER_TEMPLATE),
            ]
        )
        path_prompt = ChatPromptTemplate.from_messages(
            [("system", PATH_PLAN_SYSTEM_PROMPT), ("user", PATH_PLAN_USER_TEMPLATE)]
        )
        knowledge_graph_prompt = ChatPromptTemplate.from_messages(
            [
                ("system", KNOWLEDGE_GRAPH_SYSTEM_PROMPT),
                ("user", KNOWLEDGE_GRAPH_USER_TEMPLATE),
            ]
        )
        freetext_prompt = ChatPromptTemplate.from_messages(
            [("system", FREETEXT_SYSTEM_PROMPT), ("user", FREETEXT_USER_TEMPLATE)]
        )
        onboarding_question_prompt = ChatPromptTemplate.from_messages(
            [
                ("system", ONBOARDING_QUESTION_SYSTEM_PROMPT),
                ("user", ONBOARDING_QUESTION_USER_TEMPLATE),
            ]
        )

        # NOTE on `method="function_calling"`: Groq's default structured-output
        # mode (strict `response_format: json_schema`) rejects any schema
        # containing a raw `dict`/`object` field with
        # `invalid JSON schema ... additionalProperties:false must be set on
        # every object` — and `TemplatePivot.config` / `FreetextResult.
        # template_config` are intentionally open dicts (their shape depends
        # on template_id, see TemplateConfig in the frozen schemas.py).
        # Forcing the older function-calling/tool-call structured-output path
        # sidesteps that strict-schema validation entirely. Verified live:
        # without this, both chains silently raised on every call and always
        # fell through to this module's hardcoded fallbacks.
        self.grade_chain = grading_prompt | self.grader_llm.with_structured_output(
            GradeResult
        )
        self.lesson_chain = lesson_prompt | self.explainer_llm.with_structured_output(
            LessonContent
        )
        self.pivot_chain = pivot_prompt | self.explainer_llm.with_structured_output(
            TemplatePivot, method="function_calling"
        )
        self.path_chain = path_prompt | self.path_planner_llm.with_structured_output(
            PathPlan
        )
        self.knowledge_graph_chain = (
            knowledge_graph_prompt
            | self.path_planner_llm.with_structured_output(KnowledgeGraphGen)
        )
        self.freetext_chain = freetext_prompt | self.explainer_llm.with_structured_output(
            FreetextResult, method="function_calling"
        )
        # No open dict fields on OnboardingQuestionGen, so the strict
        # json_schema structured-output path works fine here (same reason
        # lesson_chain doesn't need method="function_calling" either).
        self.onboarding_question_chain = (
            onboarding_question_prompt
            | self.explainer_llm.with_structured_output(OnboardingQuestionGen)
        )

        # in-memory single-session state — see module docstring point 1
        self._node_status: dict[str, str] = {
            nid: "locked" for nid in curriculum.ALL_NODE_IDS
        }
        self._confidence_score: float = 10.0
        self._lesson_cache: dict[tuple[str, str], LessonContent] = {}
        # Cache of LLM-generated onboarding questions, keyed by generated
        # question id (never one of curriculum.QUESTIONS' static ids), so
        # grade_onboarding_answer can look up the correct option + topic
        # context to grade against. See _generate_onboarding_question.
        self._dynamic_questions: dict[str, dict] = {}
        # Custom-topic prerequisite graph. None means "use curriculum.py"
        # (preset demo goals, or graph generation not yet run).
        self._topic_graph: Optional[TopicGraph] = None
        self._graph_task: Optional[asyncio.Task] = None

    # -- helpers ------------------------------------------------------

    def _active_labels(self) -> dict[str, str]:
        if self._topic_graph:
            return self._topic_graph.node_labels
        return curriculum.NODE_LABELS

    def _active_prereq_edges(self) -> list[tuple[str, str]]:
        if self._topic_graph:
            return self._topic_graph.prereq_edges
        return curriculum.PREREQ_EDGES

    def _active_node_ids(self) -> list[str]:
        if self._topic_graph:
            return self._topic_graph.all_node_ids
        return curriculum.ALL_NODE_IDS

    def _prereqs_of(self, node_id: str) -> list[str]:
        return [src for src, dst in self._active_prereq_edges() if dst == node_id]

    def _pick_next_recommended(self, exclude_id: Optional[str] = None) -> Optional[str]:
        mastered = {
            nid for nid, status in self._node_status.items() if status == "mastered"
        }
        prereqs_of: dict[str, set[str]] = defaultdict(set)
        for src, dst in self._active_prereq_edges():
            prereqs_of[dst].add(src)
        for nid in self._active_node_ids():
            if nid == exclude_id or nid in mastered:
                continue
            if prereqs_of.get(nid, set()).issubset(mastered):
                return nid
        for nid in self._active_node_ids():
            if nid != exclude_id and nid not in mastered:
                return nid
        return None

    async def _ensure_topic_graph(self, learning_goal: str) -> Optional[TopicGraph]:
        """Build (or reuse) a topic-scoped graph for custom learning goals.

        Preset demo topics keep the static ML curriculum so SKILLS.md beats
        still fire. Custom "Other" topics never fall back to gradient descent.
        """
        if _is_demo_learning_goal(learning_goal):
            if self._topic_graph is not None:
                self._topic_graph = None
                self._node_status = {nid: "locked" for nid in curriculum.ALL_NODE_IDS}
            return None
        if self._topic_graph and self._topic_graph.learning_goal == learning_goal.strip():
            return self._topic_graph
        try:
            gen: KnowledgeGraphGen = await self.knowledge_graph_chain.ainvoke(
                {"learning_goal": learning_goal}
            )
            graph = coerce_topic_graph(gen, learning_goal)
        except Exception:
            graph = heuristic_topic_graph(learning_goal)
        self._topic_graph = graph
        self._node_status = {nid: "locked" for nid in graph.all_node_ids}
        return graph

    async def _safe_pivot(
        self, node_label: str, misconception: str, question_text: str
    ) -> TemplatePivot:
        try:
            return await self.pivot_chain.ainvoke(
                {
                    "node_label": node_label,
                    "misconception": misconception,
                    "question_text": question_text,
                }
            )
        except Exception:
            return TemplatePivot(
                template_id="interactive_slider",
                config={
                    "min": 0,
                    "max": 10,
                    "step": 1,
                    "label": "Adjust the parameter",
                    "caption": "Drag to see the effect.",
                },
            )

    # -- Onboarding question generation (topic-personalized) ------------

    async def _generate_onboarding_question(
        self,
        learning_goal: str,
        step: int,
        difficulty: Literal["easy", "medium", "hard"],
        history: list,
    ) -> Question:
        """Generates and caches one topic-scoped diagnostic question. On any
        failure (LLM error, malformed output, etc.) falls back to the static
        curriculum's Q1 — matching this file's existing defensive style
        (_safe_pivot, start_lesson's try/except, etc). Note this fallback
        question id ("q1") is NOT added to `self._dynamic_questions`, so a
        subsequent grade_onboarding_answer call for it naturally falls
        through to the untouched static-curriculum grading path below —
        i.e. a generation failure gracefully demotes the rest of the
        onboarding flow back to the deterministic ML question bank instead
        of leaving a half-broken dynamic session around.
        """
        performance_summary = (
            f"{len(history)} prior answers recorded." if history else "No prior answers yet."
        )
        try:
            gen: OnboardingQuestionGen = await self.onboarding_question_chain.ainvoke(
                {
                    "learning_goal": learning_goal,
                    "step": step,
                    "total_steps": curriculum.TOTAL_ONBOARDING_STEPS,
                    "difficulty": difficulty,
                    "performance_summary": performance_summary,
                }
            )
            question_id = f"dyn-{uuid4().hex[:8]}"
            self._dynamic_questions[question_id] = {
                "text": gen.text,
                "options": gen.options,
                "correct_option": gen.options[gen.correct_index],
                "difficulty": gen.difficulty,
                "learning_goal": learning_goal,
                "step": step,
            }
            return Question(
                id=question_id,
                text=gen.text,
                options=gen.options,
                difficulty=gen.difficulty,
            )
        except Exception:
            return curriculum.QUESTIONS["q1"]

    async def _finalize_onboarding_path(
        self,
        *,
        selected_option: str,
        question_id: str,
        history: list,
        confidence_score: float,
        learning_goal: Optional[str],
        graph: Optional[TopicGraph] = None,
    ) -> OnboardingAnswerResponse:
        """Shared step>=5 "path plan" branch (SKILLS.md §4 step 5).

        Custom topics pass a TopicGraph so nodes/path match the typed subject.
        Preset demo topics (graph=None) keep the static ML curriculum and pin
        FIRST_RECOMMENDED_NODE_ID for the scripted demo beats.
        """
        labels = graph.node_labels if graph else curriculum.NODE_LABELS
        prereq_edges = graph.prereq_edges if graph else curriculum.PREREQ_EDGES
        all_ids = list(labels.keys())
        nodes_summary = ", ".join(f"{nid}: {label}" for nid, label in labels.items())
        edges_summary = ", ".join(f"{s}->{d}" for s, d in prereq_edges)
        performance_summary = (
            f"{len(history)} prior answers recorded; most recently selected "
            f"'{selected_option}' for question {question_id}."
        )
        try:
            plan = await self.path_chain.ainvoke(
                {
                    "nodes_summary": nodes_summary,
                    "edges_summary": edges_summary,
                    "performance_summary": performance_summary,
                    "learning_goal": learning_goal
                    or "general ML fundamentals (no specific topic given)",
                }
            )
            ordered = [nid for nid in plan.ordered_node_ids if nid in labels]
            for nid in all_ids:
                if nid not in ordered:
                    ordered.append(nid)
            if graph is None:
                # Demo path: pin FIRST_RECOMMENDED_NODE_ID so the judge lands
                # on a node with hand-authored misconception + slider content.
                pinned = curriculum.FIRST_RECOMMENDED_NODE_ID
                if pinned in ordered:
                    ordered.remove(pinned)
                ordered.insert(0, pinned)
            confidence_delta = plan.confidence_delta
        except Exception:
            if graph is None:
                ordered = [curriculum.FIRST_RECOMMENDED_NODE_ID] + [
                    nid
                    for nid in curriculum.ALL_NODE_IDS
                    if nid != curriculum.FIRST_RECOMMENDED_NODE_ID
                ]
            else:
                ordered = list(graph.gap_ids) + [
                    nid for nid in graph.all_node_ids if nid not in graph.gap_ids
                ]
            confidence_delta = confidence_score - 30.0

        recommended_id = ordered[0] if ordered else None
        if graph is not None:
            nodes = graph.build_full_nodes(recommended_id)
            edges = graph.all_edges
        else:
            nodes = curriculum.build_full_nodes(recommended_id)
            edges = curriculum.ALL_EDGES
        for node in nodes:
            self._node_status[node.id] = node.status

        self._confidence_score = _clamp(30.0 + confidence_delta)

        return OnboardingAnswerResponse(
            next_question=None,
            nodes=nodes,
            edges=edges,
            confidence_score=self._confidence_score,
            recommended_next_node_id=recommended_id,
        )

    async def _grade_dynamic_onboarding_answer(
        self,
        question_id: str,
        selected_option: str,
        step: int,
        history: list,
        learning_goal: str,
    ) -> OnboardingAnswerResponse:
        """Grades an LLM-generated (topic-personalized) onboarding question.
        Mirrors grade_lesson_answer's use of self.grade_chain instead of
        curriculum.is_answer_correct, and generates the next question via
        _generate_onboarding_question instead of
        curriculum.next_onboarding_question. Confidence progression and the
        step==2 / step>=5 branch structure match the static path exactly —
        only the question sourcing (and, for custom topics, the knowledge
        graph) differs.
        """
        cached = self._dynamic_questions[question_id]
        options_str = ", ".join(cached["options"])
        correct_answer = cached["correct_option"]

        try:
            grade: GradeResult = await self.grade_chain.ainvoke(
                {
                    "node_label": f"the learner's chosen topic: {learning_goal}",
                    "question_text": cached["text"],
                    "options": options_str,
                    "correct_answer": correct_answer,
                    "selected_option": selected_option,
                }
            )
            correct = grade.correct
        except Exception:
            correct = selected_option.strip() == correct_answer

        confidence_score = curriculum.CONFIDENCE_BY_STEP.get(
            min(step, curriculum.TOTAL_ONBOARDING_STEPS),
            curriculum.CONFIDENCE_BY_STEP[curriculum.TOTAL_ONBOARDING_STEPS],
        )

        if step < 2:
            # Q1 -> Q2 is a fixed intro transition regardless of
            # correctness, mirroring curriculum.NEXT_QUESTION_TABLE's
            # (1, True)/(1, False) both routing to "q2".
            next_question = await self._generate_onboarding_question(
                learning_goal, step + 1, "easy", history
            )
            return OnboardingAnswerResponse(
                next_question=next_question,
                nodes=[],
                edges=[],
                confidence_score=confidence_score,
                recommended_next_node_id=None,
            )

        graph = None
        if step < curriculum.TOTAL_ONBOARDING_STEPS:
            # "Graph Wake-Up" beat (SKILLS.md §4 step 3): 2 gap (red) +
            # 3 locked (grey) nodes revealed — from the topic graph when
            # the learner typed a custom subject.
            next_difficulty: Literal["easy", "hard"] = "hard" if correct else "easy"
            next_question, graph = await asyncio.gather(
                self._generate_onboarding_question(
                    learning_goal, step + 1, next_difficulty, history
                ),
                self._ready_topic_graph(learning_goal),
            )
            if graph is not None:
                wake_nodes, wake_edges = graph.build_initial_nodes(), graph.build_initial_edges()
            else:
                wake_nodes, wake_edges = (
                    curriculum.build_initial_nodes(),
                    curriculum.build_initial_edges(),
                )
            return OnboardingAnswerResponse(
                next_question=next_question,
                nodes=wake_nodes,
                edges=wake_edges,
                confidence_score=confidence_score,
                recommended_next_node_id=None,
            )

        graph = await self._ready_topic_graph(learning_goal)
        return await self._finalize_onboarding_path(
            selected_option=selected_option,
            question_id=question_id,
            history=history,
            confidence_score=confidence_score,
            learning_goal=learning_goal,
            graph=graph,
        )

    # -- Protocol methods -----------------------------------------------

    async def _ready_topic_graph(self, learning_goal: str) -> Optional[TopicGraph]:
        """Await a graph build kicked off at start_onboarding, if any."""
        task = getattr(self, "_graph_task", None)
        if task is not None:
            try:
                result = await task
                self._graph_task = None
                if result is not None:
                    return result
            except asyncio.CancelledError:
                self._graph_task = None
            except Exception:
                self._graph_task = None
        return await self._ensure_topic_graph(learning_goal)

    async def start_onboarding(self, learning_goal: str) -> Question:
        # Kick graph generation off in the background so the first question
        # stays fast; by the time Q2 needs the graph it is usually ready.
        if self._graph_task and not self._graph_task.done():
            self._graph_task.cancel()
        self._topic_graph = None
        self._dynamic_questions.clear()
        self._graph_task = asyncio.create_task(self._ensure_topic_graph(learning_goal))
        return await self._generate_onboarding_question(learning_goal, 1, "easy", [])

    async def grade_onboarding_answer(
        self,
        question_id: str,
        selected_option: str,
        step: int,
        history: list,
        learning_goal: Optional[str] = None,
    ) -> OnboardingAnswerResponse:
        # Dynamic (topic-personalized) path: only when the learner supplied
        # a topic AND the question being graded is one we generated
        # ourselves (see start_onboarding / _generate_onboarding_question),
        # never one of curriculum's static ids. Falls through to the
        # untouched static-curriculum path below otherwise — e.g.
        # learning_goal falsy, StubTutorEngine parity, demo fallback, or a
        # dynamic-question LLM call that itself degraded to the static "q1".
        if learning_goal and question_id in self._dynamic_questions:
            return await self._grade_dynamic_onboarding_answer(
                question_id, selected_option, step, history, learning_goal
            )

        # `step` is the 1-indexed number of the question just answered
        # (e.g. step=2 means Q2 was just answered) — matches Agent 1's
        # curriculum.next_onboarding_question / StubTutorEngine indexing
        # exactly, so the two engines are drop-in swappable mid-demo.
        # Q1-Q4 next-question routing is deterministic lookup (not an LLM
        # call) per AGENTS_PLAN.md Phase 0 — only the post-Q5 path
        # ordering below calls the 120b model.
        correct = curriculum.is_answer_correct(question_id, selected_option)
        next_question = curriculum.next_onboarding_question(step, correct)
        confidence_score = curriculum.CONFIDENCE_BY_STEP.get(
            min(step, curriculum.TOTAL_ONBOARDING_STEPS),
            curriculum.CONFIDENCE_BY_STEP[curriculum.TOTAL_ONBOARDING_STEPS],
        )

        if step < 2:
            return OnboardingAnswerResponse(
                next_question=next_question,
                nodes=[],
                edges=[],
                confidence_score=confidence_score,
                recommended_next_node_id=None,
            )

        if step < curriculum.TOTAL_ONBOARDING_STEPS:
            # "Graph Wake-Up" beat (SKILLS.md §4 step 3): 2 gap (red) +
            # 3 locked (grey) nodes revealed.
            return OnboardingAnswerResponse(
                next_question=next_question,
                nodes=curriculum.build_initial_nodes(),
                edges=curriculum.build_initial_edges(),
                confidence_score=confidence_score,
                recommended_next_node_id=None,
            )

        # step >= TOTAL_ONBOARDING_STEPS: onboarding complete — 120b plans
        # the path (SKILLS.md §4 step 5).
        return await self._finalize_onboarding_path(
            selected_option=selected_option,
            question_id=question_id,
            history=history,
            confidence_score=confidence_score,
            learning_goal=learning_goal,
            graph=None,
        )

    async def start_lesson(self, node_id: str) -> LessonStartResponse:
        label = self._active_labels().get(node_id, node_id)
        prereq_labels = ", ".join(
            self._active_labels().get(p, p) for p in self._prereqs_of(node_id)
        ) or "(none)"

        try:
            content = await self.lesson_chain.ainvoke(
                {
                    "node_id": node_id,
                    "node_label": label,
                    "prereq_labels": prereq_labels,
                }
            )
        except Exception:
            content = LessonContent(
                explanation=(
                    f"{label} is a core building block here. Let's walk through "
                    "the key idea with a quick check."
                ),
                mcq_options=[
                    f"The correct description of {label}",
                    "An unrelated distractor A",
                    "An unrelated distractor B",
                    "An unrelated distractor C",
                ],
                correct_index=0,
            )

        question_id = f"{node_id}-mcq"
        self._lesson_cache[(node_id, question_id)] = content
        if self._node_status.get(node_id) in (None, "locked", "recommended"):
            self._node_status[node_id] = "in_progress"

        template = TemplateConfig(
            template_id="text_mcq",
            config={
                "question_id": question_id,
                "text": f"Based on the explanation above, which statement about {label} is correct?",
                "options": content.mcq_options,
            },
        )
        return LessonStartResponse(explanation=content.explanation, template=_normalize_template(template))

    async def grade_lesson_answer(
        self, node_id: str, question_id: str, selected_option: str
    ) -> LessonAnswerResponse:
        label = self._active_labels().get(node_id, node_id)
        cached = self._lesson_cache.get((node_id, question_id))

        if cached:
            options_str = ", ".join(cached.mcq_options)
            correct_answer = cached.mcq_options[cached.correct_index]
            context = cached.explanation
        else:
            # Degraded fallback: cache miss (e.g. cold process, mismatched
            # question_id). Grade using general knowledge of the topic only.
            options_str = "(not available)"
            correct_answer = (
                "(unknown — grade using general knowledge of the topic and "
                "the plausibility of the learner's selected option)"
            )
            context = f"General question about {label}"

        try:
            grade: GradeResult = await self.grade_chain.ainvoke(
                {
                    "node_label": label,
                    "question_text": context,
                    "options": options_str,
                    "correct_answer": correct_answer,
                    "selected_option": selected_option,
                }
            )
        except Exception:
            is_correct = bool(cached) and selected_option == correct_answer
            grade = GradeResult(
                correct=is_correct,
                misconception=None
                if is_correct
                else f"Let's revisit {label} — that's not quite it.",
            )

        if grade.correct:
            self._node_status[node_id] = "mastered"
            self._confidence_score = _clamp(self._confidence_score + 7.0)
            # Prefer curriculum's hand-scripted handoff only for demo-graph
            # nodes (gradient_descent -> chain_rule). Custom-topic graphs
            # always use prereq-aware next-node selection.
            scripted_lesson = (
                None if self._topic_graph else curriculum.LESSONS.get(node_id)
            )
            recommended_id = (
                scripted_lesson.next_node_id if scripted_lesson else None
            ) or self._pick_next_recommended(exclude_id=node_id)
            if recommended_id:
                self._node_status[recommended_id] = "recommended"
            return LessonAnswerResponse(
                correct=True,
                misconception=None,
                template=None,
                node_status_update=NodeStatusUpdate(id=node_id, status="mastered"),
                confidence_score=self._confidence_score,
                recommended_next_node_id=recommended_id,
            )

        self._node_status[node_id] = "gap"
        self._confidence_score = _clamp(self._confidence_score - 2.0)
        misconception = grade.misconception or f"Let's revisit {label} — that's not quite it."
        pivot = await self._safe_pivot(label, misconception, context)

        return LessonAnswerResponse(
            correct=False,
            misconception=misconception,
            template=_normalize_template(
                TemplateConfig(template_id=pivot.template_id, config=pivot.config)
            ),
            node_status_update=NodeStatusUpdate(id=node_id, status="gap"),
            confidence_score=self._confidence_score,
            recommended_next_node_id=None,
        )

    async def handle_freetext(
        self, node_id: Optional[str], message: str, history: list
    ) -> ChatFreetextResponse:
        history_summary = "; ".join(str(h) for h in history[-5:]) or "(none)"
        try:
            result: FreetextResult = await self.freetext_chain.ainvoke(
                {
                    "node_id": node_id or "(none)",
                    "message": message,
                    "history_summary": history_summary,
                }
            )
        except Exception:
            result = FreetextResult(
                reply=(
                    "Good question — let's keep that in mind as we continue "
                    "the lesson."
                ),
                reveals_gap=False,
            )

        node_status_update = None
        if result.reveals_gap:
            target_id = result.node_id or node_id
            if target_id and target_id in self._node_status:
                self._node_status[target_id] = "gap"
                node_status_update = NodeStatusUpdate(id=target_id, status="gap")

        template = None
        if result.suggest_template and result.template_id:
            template = _normalize_template(
                TemplateConfig(
                    template_id=result.template_id, config=result.template_config
                )
            )

        return ChatFreetextResponse(
            reply=result.reply,
            template=template,
            node_status_update=node_status_update,
        )
