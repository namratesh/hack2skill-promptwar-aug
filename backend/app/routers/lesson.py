from fastapi import APIRouter

from app.schemas import (
    LessonAnswerRequest,
    LessonAnswerResponse,
    LessonStartRequest,
    LessonStartResponse,
)
from app.services.resilience import call_with_timeout
from app.services.tutor_engine import get_tutor_engine

router = APIRouter(prefix="/api/lesson", tags=["lesson"])


@router.post("/start", response_model=LessonStartResponse)
async def start_lesson(payload: LessonStartRequest) -> LessonStartResponse:
    engine = get_tutor_engine()
    return await call_with_timeout(engine.start_lesson(payload.node_id))


@router.post("/answer", response_model=LessonAnswerResponse)
async def answer_lesson_question(payload: LessonAnswerRequest) -> LessonAnswerResponse:
    engine = get_tutor_engine()
    return await call_with_timeout(
        engine.grade_lesson_answer(
            node_id=payload.node_id,
            question_id=payload.question_id,
            selected_option=payload.selected_option,
        )
    )
