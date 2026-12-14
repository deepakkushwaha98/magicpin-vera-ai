from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from uuid import uuid4

from schemas.tick import TickRequest
from services.ai_service import compose_message
from storage.store import store
from utils.helpers import as_utc, parse_datetime

MAX_ACTIONS_PER_TICK = 20
AI_BATCH_LIMIT = 8
TEMPLATE_NAME = "vera_context_update_v1"

CONSENT_SCOPES = {
    "recall_due": {"recall_reminders"},
    "wedding_package_followup": {"bridal_package_followup"},
    "customer_lapsed_hard": {"winback_offers"},
    "trial_followup": {"kids_program_updates", "program_updates"},
    "chronic_refill_due": {"refill_reminders"},
}


def run_tick(body: TickRequest) -> dict:
    current_time = as_utc(body.now)
    trigger_ids = sorted(set(body.available_triggers))
    triggers = [
        (trigger_id, store.get_context("trigger", trigger_id))
        for trigger_id in trigger_ids
    ]
    triggers.sort(
        key=lambda item: (
            -_urgency(item[1]),
            item[0],
        )
    )

    jobs = []
    for trigger_id, trigger in triggers:
        if not trigger or len(jobs) >= MAX_ACTIONS_PER_TICK:
            continue

        job = _prepare_job(trigger_id, trigger, current_time)
        if job is not None:
            jobs.append(job)

    if len(jobs) > AI_BATCH_LIMIT:
        actions = [_build_action(job, use_ai=False) for job in jobs]
    else:
        with ThreadPoolExecutor(max_workers=AI_BATCH_LIMIT) as executor:
            actions = list(executor.map(_build_action, jobs))
    return {"actions": actions}


def _prepare_job(
    trigger_id: str,
    trigger: dict,
    current_time: datetime,
) -> dict | None:
    merchant_id = trigger.get("merchant_id")
    customer_id = trigger.get("customer_id")
    if not merchant_id:
        return None

    merchant = store.get_context("merchant", merchant_id)
    if not merchant:
        return None

    category_slug = merchant.get("category_slug")
    category = store.get_context("category", category_slug) if category_slug else None
    if category is None:
        return None

    customer = store.get_context("customer", customer_id) if customer_id else None
    if trigger.get("scope") == "customer" and not customer_id:
        return None
    if customer_id and (
        not customer or customer.get("merchant_id") != merchant_id
    ):
        return None
    if customer_id and not _has_customer_consent(customer, trigger):
        return None
    if _has_expired(trigger, current_time):
        return None

    suppression_key = trigger.get("suppression_key") or trigger_id
    recipient = (merchant_id, customer_id)
    if not store.claim_trigger(recipient, suppression_key, current_time):
        return None

    return {
        "trigger_id": trigger_id,
        "trigger": trigger,
        "merchant_id": merchant_id,
        "customer_id": customer_id,
        "merchant": merchant,
        "category": category,
        "customer": customer,
        "suppression_key": suppression_key,
    }


def _has_customer_consent(customer: dict, trigger: dict) -> bool:
    consent = customer.get("consent") or {}
    if not consent.get("opted_in_at") or consent.get("opted_out_at"):
        return False

    scopes = consent.get("scope")
    if not isinstance(scopes, list):
        return False
    allowed_scopes = {scope for scope in scopes if isinstance(scope, str)}
    trigger_kind = trigger.get("kind", "")
    required_scopes = CONSENT_SCOPES.get(trigger_kind, {trigger_kind})
    return bool(allowed_scopes.intersection(required_scopes))


def _has_expired(trigger: dict, current_time: datetime) -> bool:
    expires_at = trigger.get("expires_at")
    if not expires_at:
        return False

    expiry = parse_datetime(expires_at)
    return expiry is None or as_utc(expiry) <= current_time


def _build_action(job: dict, use_ai: bool = True) -> dict:
    message = compose_message(
        job["category"],
        job["merchant"],
        job["trigger"],
        job["customer"],
        use_ai=use_ai,
    )
    conversation_id = f"conv_{uuid4().hex}"
    store.create_conversation(
        conversation_id,
        {
            "merchant_id": job["merchant_id"],
            "customer_id": job["customer_id"],
            "trigger_id": job["trigger_id"],
            "history": [],
            "sent": [message["body"]],
            "cache": {},
            "ended": False,
        },
    )
    return {
        **message,
        "conversation_id": conversation_id,
        "merchant_id": job["merchant_id"],
        "customer_id": job["customer_id"],
        "trigger_id": job["trigger_id"],
        "template_name": TEMPLATE_NAME,
        "template_params": [message["body"]],
    }


def _urgency(trigger: dict | None) -> int | float:
    urgency = (trigger or {}).get("urgency", 0)
    if isinstance(urgency, (int, float)) and not isinstance(urgency, bool):
        return urgency
    return 0
