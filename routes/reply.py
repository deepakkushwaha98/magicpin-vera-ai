from fastapi import APIRouter

from schemas.reply import ReplyRequest, ReplyResponse
from services.conversation_service import handle_reply

router = APIRouter()


@router.post(
    "/v1/reply",
    response_model=ReplyResponse,
    response_model_exclude_none=True,
)
def reply(body: ReplyRequest) -> ReplyResponse:
    return handle_reply(body)
