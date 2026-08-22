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
    OnboardingAnswerResponse,
)


class TutorEngineProtocol(Protocol):
    async def grade_onboarding_answer(
        self, question_id: str, selected_option: str, step: int, history: list
    ) -> OnboardingAnswerResponse: ...

    async def start_lesson(self, node_id: str) -> LessonStartResponse: ...

    async def grade_lesson_answer(
        self, node_id: str, question_id: str, selected_option: str
    ) -> LessonAnswerResponse: ...

    async def handle_freetext(
        self, node_id: Optional[str], message: str, history: list
    ) -> ChatFreetextResponse: ...


class StubTutorEngine:
    """Canned-data implementation so routers/frontend can be exercised
    end-to-end before the real LangGraph engine lands."""

    async def grade_onboarding_answer(
        self, question_id: str, selected_option: str, step: int, history: list
    ) -> OnboardingAnswerResponse:
        raise NotImplementedError("Agent 1: wire to curriculum.py question bank")

    async def start_lesson(self, node_id: str) -> LessonStartResponse:
        raise NotImplementedError("Agent 1: return canned explanation + template")

    async def grade_lesson_answer(
        self, node_id: str, question_id: str, selected_option: str
    ) -> LessonAnswerResponse:
        raise NotImplementedError("Agent 1: return canned grading result")

    async def handle_freetext(
        self, node_id: Optional[str], message: str, history: list
    ) -> ChatFreetextResponse:
        raise NotImplementedError("Agent 1: return canned freetext reply")


def get_tutor_engine() -> TutorEngineProtocol:
    """Factory — swap StubTutorEngine for LangGraphTutorEngine here once
    Agent 2's engine is ready and merged. Keep this a one-line change."""
    return StubTutorEngine()
