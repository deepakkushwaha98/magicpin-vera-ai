from uuid import uuid4

from schemas.context import ContextRequest
from storage.store import store
from utils.helpers import utc_now
from utils.validators import CONTEXT_SCOPES, is_valid_scope


def store_context(body: ContextRequest) -> tuple[dict, int]:
    if not is_valid_scope(body.scope):
        return {
            "accepted": False,
            "reason": "invalid_scope",
            "details": "Unknown context scope",
        }, 400

    return store.save_context(
        scope=body.scope,
        context_id=body.context_id,
        version=body.version,
        payload=body.payload,
        acknowledgement={
            "accepted": True,
            "ack_id": f"ack_{uuid4().hex}",
            "stored_at": utc_now(),
        },
    )


def context_counts() -> dict[str, int]:
    counts = {scope: 0 for scope in CONTEXT_SCOPES}
    for scope, _ in store.context_keys():
        counts[scope] += 1
    return counts
