from schemas.reply import ReplyRequest
from services.ai_service import compose_reply
from services.intent_service import classify_message
from storage.store import store

MAX_CONVERSATION_TURNS = 4


def handle_reply(body: ReplyRequest) -> dict:
    state = store.get_or_create_conversation(
        body.conversation_id,
        body.merchant_id,
        body.customer_id,
    )

    with store.conversation_lock(body.conversation_id):
        cached_result = state["cache"].get(body.turn_number)
        if cached_result is not None:
            return cached_result
        if state.get("ended"):
            return {"action": "end", "rationale": "Conversation already closed."}

        merchant_id = state.get("merchant_id") or body.merchant_id
        customer_id = state.get("customer_id") or body.customer_id
        if store.is_blocked((merchant_id, customer_id)):
            result = _end("Recipient has opted out; no further messages will be sent.")
            _save_reply(state, body, result)
            return result

        context = _get_conversation_context(state, merchant_id, customer_id)
        intent = classify_message(body.message, state.get("history", []))
        result = _respond(body.message, state, context, intent)
        if result["action"] == "send" and result.get("body") in state.get("sent", []):
            result = _end("Avoid repeating an earlier response.")

        _save_reply(state, body, result)
        if intent == "opt_out":
            store.block_recipient((merchant_id, customer_id))
        if result["action"] == "end":
            state["ended"] = True
        return result


def _get_conversation_context(
    state: dict,
    merchant_id: str | None,
    customer_id: str | None,
) -> dict:
    merchant = (store.get_context("merchant", merchant_id) or {}) if merchant_id else {}
    category_slug = merchant.get("category_slug", "")
    return {
        "merchant": merchant,
        "category": store.get_context("category", category_slug) or {},
        "trigger": store.get_context("trigger", state.get("trigger_id")) or {},
        "customer": (
            store.get_context("customer", customer_id) if customer_id else None
        ),
    }


def _respond(message: str, state: dict, context: dict, intent: str) -> dict:
    if intent in {"opt_out", "auto_reply", "decline", "off_topic", "hostile"}:
        reasons = {
            "opt_out": "Recipient declined or opted out; stop outreach.",
            "auto_reply": "Detected a canned or repeated auto-reply; avoiding a loop.",
            "decline": "Respecting recipient decline.",
            "off_topic": "Outside merchant engagement scope; no further outreach.",
            "hostile": "Ending the conversation respectfully.",
        }
        return _end(reasons[intent])

    if intent == "delay":
        return {
            "action": "wait",
            "wait_seconds": 1800,
            "rationale": "Recipient requested time.",
        }

    if len(state.get("history", [])) >= MAX_CONVERSATION_TURNS:
        return _end("Conversation turn limit reached.")

    fallback = _fallback_reply(context, intent)
    return compose_reply(
        message,
        state,
        context,
        fallback,
    )


def _fallback_reply(context: dict, intent: str) -> dict:
    if intent in {"affirmative", "action_intent"}:
        if context.get("customer"):
            body = (
                "Thanks. The business needs to confirm availability before "
                "your appointment can be booked."
            )
        elif intent == "action_intent":
            body = (
                "I can help you get started. Share the business name and city "
                "so the next step can be prepared. Nothing has been submitted yet."
            )
        else:
            body = (
                "Here is a draft action plan: confirm the target audience and "
                "available capacity, prepare one clear message using your current "
                "offer, then review responses before expanding. Nothing has been "
                "published yet."
            )
        cta = "none"
        rationale = "Advance to a concrete next step without claiming an external action."
    else:
        body = (
            "I can help with the business update we discussed. Which detail "
            "matters most: the practical next step or the underlying information?"
        )
        cta = "open_ended"
        rationale = "Clarify the recipient's question using the current conversation."

    return {
        "action": "send",
        "body": body,
        "cta": cta,
        "rationale": rationale,
    }


def _save_reply(state: dict, body: ReplyRequest, result: dict) -> None:
    state["history"].append(
        {
            "message": body.message,
            "from_role": body.from_role,
            "received_at": body.received_at,
            "response": result,
        }
    )
    state["cache"][body.turn_number] = result
    if result["action"] == "send":
        state["sent"].append(result["body"])


def _end(rationale: str) -> dict:
    return {"action": "end", "rationale": rationale}
