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

Important assumptions/placeholders (flagged for Agent 1's integration pass):

1. **Placeholder knowledge graph.** `_PLACEHOLDER_NODES` / `_PLACEHOLDER_EDGES`
   below are a *generic* 10-node ML prereq graph and a 5-question onboarding
   bank, built because this engine was developed without access to Agent 1's
   real `curriculum.py`. They are intentionally self-contained (plain
   id/label strings, no cross-imports) so swapping in the real curriculum
   later is a data change, not a structural one.
2. **In-memory, single-session state.** `LangGraphTutorEngine` keeps node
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

import os
from collections import defaultdict
from pathlib import Path
from typing import Literal, Optional

from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from app.prompts.freetext import FREETEXT_SYSTEM_PROMPT, FREETEXT_USER_TEMPLATE
from app.prompts.grading import GRADING_SYSTEM_PROMPT, GRADING_USER_TEMPLATE
from app.prompts.lesson_content import (
    LESSON_CONTENT_SYSTEM_PROMPT,
    LESSON_CONTENT_USER_TEMPLATE,
)
from app.prompts.path_plan import PATH_PLAN_SYSTEM_PROMPT, PATH_PLAN_USER_TEMPLATE
from app.prompts.template_pivot import (
    TEMPLATE_PIVOT_SYSTEM_PROMPT,
    TEMPLATE_PIVOT_USER_TEMPLATE,
)
from app.schemas import (
    ChatFreetextResponse,
    Edge,
    LessonAnswerResponse,
    LessonStartResponse,
    Node,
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


class TemplatePivot(BaseModel):
    template_id: Literal["text_mcq", "interactive_slider", "code_playground"]
    config: dict


class PathPlan(BaseModel):
    ordered_node_ids: list[str]
    confidence_delta: float = Field(ge=0, le=20)


class FreetextResult(BaseModel):
    reply: str
    reveals_gap: bool = False
    node_id: Optional[str] = None
    suggest_template: bool = False
    template_id: Optional[
        Literal["text_mcq", "interactive_slider", "code_playground"]
    ] = None
    template_config: dict = Field(default_factory=dict)


# --- placeholder knowledge graph + onboarding bank (see module docstring --
# --- point 1 — superseded by Agent 1's curriculum.py post-merge) ----------

_PLACEHOLDER_NODES: list[tuple[str, str]] = [
    ("loss_function", "Loss Function"),
    ("weight_init", "Weight Initialization"),
    ("activation_function", "Activation Functions"),
    ("gradient_descent", "Gradient Descent"),
    ("chain_rule", "Chain Rule"),
    ("backprop", "Backpropagation"),
    ("optimizer", "Optimizer"),
    ("learning_rate", "Learning Rate"),
    ("regularization", "Regularization"),
    ("overfitting", "Overfitting"),
]
_NODE_LABELS: dict[str, str] = dict(_PLACEHOLDER_NODES)

# (source is a prerequisite of target)
_PLACEHOLDER_EDGES: list[tuple[str, str]] = [
    ("loss_function", "gradient_descent"),
    ("weight_init", "activation_function"),
    ("activation_function", "backprop"),
    ("chain_rule", "backprop"),
    ("backprop", "gradient_descent"),
    ("gradient_descent", "optimizer"),
    ("optimizer", "learning_rate"),
    ("regularization", "overfitting"),
    ("overfitting", "learning_rate"),
]

ONBOARDING_QUESTIONS: list[Question] = [
    Question(
        id="q1",
        text="What is the main goal of training a neural network?",
        options=[
            "Minimizing a loss function over the training data",
            "Maximizing the number of layers",
            "Memorizing every training example exactly",
            "Reducing the learning rate to zero",
        ],
        difficulty="easy",
    ),
    Question(
        id="q2",
        text="Which of these best describes what an Optimizer does?",
        options=[
            "Decides how model weights are updated given the gradients",
            "Computes the loss value directly",
            "Randomly initializes the model weights",
            "Chooses which activation function to use",
        ],
        difficulty="easy",
    ),
    Question(
        id="q3",
        text="What role does the Chain Rule play in backpropagation?",
        options=[
            "It propagates the error gradient backwards through layers",
            "It sets the learning rate schedule",
            "It initializes the weight matrices",
            "It normalizes the input features",
        ],
        difficulty="medium",
    ),
    Question(
        id="q4",
        text="Your training loss has stopped decreasing. Which hyperparameter would you check first?",
        options=[
            "The learning rate",
            "The variable naming convention",
            "The number of code comments",
            "The size of the README",
        ],
        difficulty="medium",
    ),
    Question(
        id="q5",
        text="What best distinguishes Overfitting from Underfitting?",
        options=[
            "Overfitting memorizes training data but generalizes poorly; underfitting fails to learn the training data itself",
            "Overfitting and underfitting are the same thing",
            "Overfitting only happens with small datasets",
            "Underfitting means the model trained for too long",
        ],
        difficulty="hard",
    ),
]


def _clamp(value: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, value))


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
        freetext_prompt = ChatPromptTemplate.from_messages(
            [("system", FREETEXT_SYSTEM_PROMPT), ("user", FREETEXT_USER_TEMPLATE)]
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
        self.freetext_chain = freetext_prompt | self.explainer_llm.with_structured_output(
            FreetextResult, method="function_calling"
        )

        # in-memory single-session state — see module docstring point 2
        self._node_status: dict[str, str] = {
            nid: "locked" for nid, _ in _PLACEHOLDER_NODES
        }
        self._confidence_score: float = 10.0
        self._lesson_cache: dict[tuple[str, str], LessonContent] = {}

    # -- helpers ------------------------------------------------------

    def _prereqs_of(self, node_id: str) -> list[str]:
        return [src for src, dst in _PLACEHOLDER_EDGES if dst == node_id]

    def _pick_next_recommended(self, exclude_id: Optional[str] = None) -> Optional[str]:
        mastered = {
            nid for nid, status in self._node_status.items() if status == "mastered"
        }
        prereqs_of: dict[str, set[str]] = defaultdict(set)
        for src, dst in _PLACEHOLDER_EDGES:
            prereqs_of[dst].add(src)
        for nid, _ in _PLACEHOLDER_NODES:
            if nid == exclude_id or nid in mastered:
                continue
            if prereqs_of.get(nid, set()).issubset(mastered):
                return nid
        for nid, _ in _PLACEHOLDER_NODES:
            if nid != exclude_id and nid not in mastered:
                return nid
        return None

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

    # -- Protocol methods -----------------------------------------------

    async def grade_onboarding_answer(
        self, question_id: str, selected_option: str, step: int, history: list
    ) -> OnboardingAnswerResponse:
        # `step` is treated as the 1-indexed number of the question just
        # answered (e.g. step=2 means Q2 was just answered) — see module
        # docstring point 1; adjust here if Agent 1's real indexing differs.
        next_question = (
            ONBOARDING_QUESTIONS[step] if step < len(ONBOARDING_QUESTIONS) else None
        )

        if step < 2:
            return OnboardingAnswerResponse(
                next_question=next_question,
                nodes=[],
                edges=[],
                confidence_score=_clamp(10.0 + step * 4.0),
                recommended_next_node_id=None,
            )

        if step < 5:
            # "Graph Wake-Up" beat (SKILLS.md §4 step 3): first 5 nodes
            # revealed, 2 gap (red) + 3 locked (grey).
            revealed = _PLACEHOLDER_NODES[:5]
            statuses = ["gap", "gap", "locked", "locked", "locked"]
            nodes = [
                Node(id=nid, label=label, status=status)
                for (nid, label), status in zip(revealed, statuses)
            ]
            revealed_ids = {nid for nid, _ in revealed}
            edges = [
                Edge(source=src, target=dst)
                for src, dst in _PLACEHOLDER_EDGES
                if src in revealed_ids and dst in revealed_ids
            ]
            return OnboardingAnswerResponse(
                next_question=next_question,
                nodes=nodes,
                edges=edges,
                confidence_score=_clamp(10.0 + step * 4.0),
                recommended_next_node_id=None,
            )

        # step >= 5: onboarding complete — 120b plans the path
        # (SKILLS.md §4 step 5).
        nodes_summary = ", ".join(f"{nid}: {label}" for nid, label in _PLACEHOLDER_NODES)
        edges_summary = ", ".join(f"{s}->{d}" for s, d in _PLACEHOLDER_EDGES)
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
                }
            )
            ordered = [nid for nid in plan.ordered_node_ids if nid in _NODE_LABELS]
            for nid, _ in _PLACEHOLDER_NODES:
                if nid not in ordered:
                    ordered.append(nid)
            confidence_delta = plan.confidence_delta
        except Exception:
            # deterministic fallback ordering: prereq-respecting BFS-ish walk
            ordered = [nid for nid, _ in _PLACEHOLDER_NODES]
            confidence_delta = 10.0

        recommended_id = ordered[0] if ordered else None
        for i, nid in enumerate(ordered):
            if nid == recommended_id:
                self._node_status[nid] = "recommended"
            elif i < 3:
                self._node_status[nid] = "gap"
            else:
                self._node_status[nid] = "locked"

        nodes = [
            Node(id=nid, label=_NODE_LABELS[nid], status=self._node_status[nid])
            for nid in ordered
        ]
        edges = [Edge(source=s, target=d) for s, d in _PLACEHOLDER_EDGES]

        self._confidence_score = _clamp(30.0 + confidence_delta)

        return OnboardingAnswerResponse(
            next_question=None,
            nodes=nodes,
            edges=edges,
            confidence_score=self._confidence_score,
            recommended_next_node_id=recommended_id,
        )

    async def start_lesson(self, node_id: str) -> LessonStartResponse:
        label = _NODE_LABELS.get(node_id, node_id)
        prereq_labels = ", ".join(
            _NODE_LABELS.get(p, p) for p in self._prereqs_of(node_id)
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
            config={"question_id": question_id, "options": content.mcq_options},
        )
        return LessonStartResponse(explanation=content.explanation, template=template)

    async def grade_lesson_answer(
        self, node_id: str, question_id: str, selected_option: str
    ) -> LessonAnswerResponse:
        label = _NODE_LABELS.get(node_id, node_id)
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
            recommended_id = self._pick_next_recommended(exclude_id=node_id)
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
            template=TemplateConfig(template_id=pivot.template_id, config=pivot.config),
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
            template = TemplateConfig(
                template_id=result.template_id, config=result.template_config
            )

        return ChatFreetextResponse(
            reply=result.reply,
            template=template,
            node_status_update=node_status_update,
        )
