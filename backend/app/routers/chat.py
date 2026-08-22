from fastapi import APIRouter

from app.schemas import ChatFreetextRequest, ChatFreetextResponse
from app.services.resilience import call_with_timeout
from app.services.tutor_engine import get_tutor_engine

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("/freetext", response_model=ChatFreetextResponse)
async def freetext_message(payload: ChatFreetextRequest) -> ChatFreetextResponse:
    engine = get_tutor_engine()
    return await call_with_timeout(
        engine.handle_freetext(
            node_id=payload.node_id,
            message=payload.message,
            history=payload.history,
        )
    )
