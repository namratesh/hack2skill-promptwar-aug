"""
Phase 0 frozen interface (see AGENTS_PLAN.md). Agent 1 owns this file's
Protocol definition, stub implementation, and factory function. Agent 2
implements `LangGraphTutorEngine` against this same Protocol in a separate
module (`langgraph_engine.py`) without editing this file, so the two tracks
never touch the same file concurrently. The one-line swap in
`get_tutor_engine()` from `StubTutorEngine` to `LangGraphTutorEngine` is an
integration step done after both branches merge.
"""
from typing import Optional, Protocol

from app.schemas import (
    ChatFreetextResponse,
    LessonAnswerResponse,
    LessonStartResponse,
    NodeStatusUpdate,
    OnboardingAnswerResponse,
    Question,
    TemplateConfig,
)
from app.services import curriculum


class TutorEngineProtocol(Protocol):
    async def start_onboarding(self, learning_goal: str) -> Question: ...

    async def grade_onboarding_answer(
        self,
        question_id: str,
        selected_option: str,
        step: int,
        history: list,
        learning_goal: Optional[str] = None,
    ) -> OnboardingAnswerResponse: ...

    async def start_lesson(self, node_id: str) -> LessonStartResponse: ...

    async def grade_lesson_answer(
        self, node_id: str, question_id: str, selected_option: str
    ) -> LessonAnswerResponse: ...

    async def handle_freetext(
        self, node_id: Optional[str], message: str, history: list
    ) -> ChatFreetextResponse: ...


# Canned confidence baseline per node, used by grade_lesson_answer. A correct
# answer bumps +7 from this baseline (matches SKILLS.md §4 step 10's
# "34% -> 41%" beat for the gradient_descent -> chain_rule handoff).
_CONFIDENCE_BASELINE_BY_NODE: dict[str, float] = {
    "gradient_descent": 34.0,
    "chain_rule": 41.0,
}
_DEFAULT_CONFIDENCE_BASELINE = 30.0
_CONFIDENCE_BUMP = 7.0


class StubTutorEngine:
    """Canned-data implementation so routers/frontend can be exercised
    end-to-end before the real LangGraph engine lands."""

    async def start_onboarding(self, learning_goal: str) -> Question:
        # Stub engine is the deterministic, offline, no-network demo
        # fallback — it always returns the static curriculum's first
        # question regardless of `learning_goal`. Topic personalization only
        # lives in LangGraphTutorEngine (see that class's start_onboarding).
        return curriculum.QUESTIONS["q1"]

    async def grade_onboarding_answer(
        self,
        question_id: str,
        selected_option: str,
        step: int,
        history: list,
        learning_goal: Optional[str] = None,
    ) -> OnboardingAnswerResponse:
        # `learning_goal` is accepted for interface parity with
        # LangGraphTutorEngine but intentionally ignored here — the stub
        # always grades against the static curriculum question bank.
        correct = curriculum.is_answer_correct(question_id, selected_option)
        next_question = curriculum.next_onboarding_question(step, correct)
        confidence_score = curriculum.CONFIDENCE_BY_STEP.get(
            min(step, curriculum.TOTAL_ONBOARDING_STEPS),
            curriculum.CONFIDENCE_BY_STEP[curriculum.TOTAL_ONBOARDING_STEPS],
        )

        if step < 2:
            # Before Q2 is answered, the graph hasn't "woken up" yet.
            nodes, edges = [], []
        elif step < curriculum.TOTAL_ONBOARDING_STEPS:
            # Right after Q2 (and through Q3/Q4): 2 gap + 3 locked nodes.
            nodes = curriculum.build_initial_nodes()
            edges = curriculum.build_initial_edges()
        else:
            # Q5 done: full 10-node graph, path generated, first node
            # recommended (turns blue).
            nodes = curriculum.build_full_nodes(curriculum.FIRST_RECOMMENDED_NODE_ID)
            edges = curriculum.ALL_EDGES

        recommended_next_node_id = (
            curriculum.FIRST_RECOMMENDED_NODE_ID
            if step >= curriculum.TOTAL_ONBOARDING_STEPS
            else None
        )

        return OnboardingAnswerResponse(
            next_question=next_question,
            nodes=nodes,
            edges=edges,
            confidence_score=confidence_score,
            recommended_next_node_id=recommended_next_node_id,
        )

    async def start_lesson(self, node_id: str) -> LessonStartResponse:
        lesson = curriculum.get_lesson(node_id)
        return LessonStartResponse(
            explanation=lesson.explanation,
            template=lesson.mcq_template(),
        )

    async def grade_lesson_answer(
        self, node_id: str, question_id: str, selected_option: str
    ) -> LessonAnswerResponse:
        lesson = curriculum.get_lesson(node_id)
        correct = selected_option.strip() == lesson.correct_option
        baseline = _CONFIDENCE_BASELINE_BY_NODE.get(node_id, _DEFAULT_CONFIDENCE_BASELINE)

        if correct:
            next_node_id = curriculum.recommended_after(node_id)
            return LessonAnswerResponse(
                correct=True,
                misconception=None,
                template=None,
                node_status_update=NodeStatusUpdate(id=node_id, status="mastered"),
                confidence_score=baseline + _CONFIDENCE_BUMP,
                recommended_next_node_id=next_node_id,
            )

        return LessonAnswerResponse(
            correct=False,
            misconception=lesson.misconception,
            template=lesson.pivot_template,
            node_status_update=NodeStatusUpdate(id=node_id, status="gap"),
            confidence_score=baseline,
            recommended_next_node_id=None,
        )

    async def handle_freetext(
        self, node_id: Optional[str], message: str, history: list
    ) -> ChatFreetextResponse:
        lowered = message.lower()

        if "learning rate" in lowered:
            return ChatFreetextResponse(
                reply=(
                    "If your learning rate is too high, each gradient descent step "
                    "overshoots the minimum of the loss surface — instead of "
                    "smoothly converging, the loss can oscillate wildly or diverge "
                    "entirely. Try dropping it by 10x and watch the loss curve "
                    "stabilize in the playground below."
                ),
                template=TemplateConfig(
                    template_id="code_playground",
                    config={
                        "node_id": "learning_rate",
                        "language": "python",
                        "starter_code": "learning_rate = 0.1  # try lowering this\nfor step in range(steps):\n    weights -= learning_rate * gradient(weights)",
                        "code": "learning_rate = 0.1  # try lowering this\nfor step in range(steps):\n    weights -= learning_rate * gradient(weights)",
                        "caption": "Tweak the learning rate, then press Run.",
                    },
                ),
                node_status_update=NodeStatusUpdate(id="learning_rate", status="gap"),
            )

        if "overfit" in lowered or "regulariz" in lowered:
            return ChatFreetextResponse(
                reply=(
                    "Overfitting happens when a model memorizes training data instead "
                    "of learning generalizable patterns. Regularization techniques "
                    "like L2 weight decay or dropout discourage the model from relying "
                    "too heavily on any single feature or weight."
                ),
                template=None,
                node_status_update=NodeStatusUpdate(
                    id="overfitting_regularization", status="gap"
                ),
            )

        return ChatFreetextResponse(
            reply=(
                "Good question. Based on your current progress, I'd suggest "
                "revisiting the highlighted nodes on your knowledge graph — ask me "
                "about any of them (e.g. 'gradient descent', 'learning rate', "
                "'overfitting') and I'll dig in with an example."
            ),
            template=None,
            node_status_update=None,
        )


_engine_instance: Optional[TutorEngineProtocol] = None


def get_tutor_engine() -> TutorEngineProtocol:
    """Singleton factory. Returns the real Groq-backed LangGraphTutorEngine
    by default; set TUTOR_ENGINE=stub in backend/.env to force the
    deterministic StubTutorEngine (zero network dependency, guaranteed to
    hit the exact SKILLS.md demo numbers — useful as a judge-day fallback).

    Must be a singleton, not constructed per-request: LangGraphTutorEngine
    keeps node/confidence state as instance attributes (see its module
    docstring), so a fresh instance per call would reset that state on
    every request.
    """
    global _engine_instance
    if _engine_instance is not None:
        return _engine_instance

    from app.config import settings

    if settings.tutor_engine == "stub":
        _engine_instance = StubTutorEngine()
    else:
        from app.services.langgraph_engine import LangGraphTutorEngine

        _engine_instance = LangGraphTutorEngine()
    return _engine_instance
