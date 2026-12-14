from fastapi import APIRouter
from fastapi.responses import JSONResponse

from schemas.context import ContextRequest, ContextResponse
from services.context_service import store_context

router = APIRouter()


@router.post(
    "/v1/context",
    response_model=ContextResponse,
    response_model_exclude_none=True,
)
def receive_context(body: ContextRequest):
    result, status_code = store_context(body)
    if status_code != 200:
        return JSONResponse(status_code=status_code, content=result)
    return result
