from fastapi import APIRouter

from app.schemas import OnboardingAnswerRequest, OnboardingAnswerResponse
from app.services.resilience import call_with_timeout
from app.services.tutor_engine import get_tutor_engine

router = APIRouter(prefix="/api/onboarding", tags=["onboarding"])


@router.post("/answer", response_model=OnboardingAnswerResponse)
async def answer_onboarding_question(
    payload: OnboardingAnswerRequest,
) -> OnboardingAnswerResponse:
    engine = get_tutor_engine()
    return await call_with_timeout(
        engine.grade_onboarding_answer(
            question_id=payload.question_id,
            selected_option=payload.selected_option,
            step=payload.step,
            history=payload.history,
        )
    )
