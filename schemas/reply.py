from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class ReplyRequest(BaseModel):
    conversation_id: str
    merchant_id: str | None = None
    customer_id: str | None = None
    from_role: Literal["merchant", "customer"]
    message: str
    received_at: datetime
    turn_number: int


class ReplyResponse(BaseModel):
    action: Literal["send", "wait", "end"]
    rationale: str
    body: str | None = None
    cta: str | None = None
    wait_seconds: int | None = None
