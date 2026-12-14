from fastapi import APIRouter

from schemas.tick import TickRequest, TickResponse
from services.trigger_service import run_tick

router = APIRouter()


@router.post("/v1/tick", response_model=TickResponse)
def tick(body: TickRequest) -> TickResponse:
    return run_tick(body)
