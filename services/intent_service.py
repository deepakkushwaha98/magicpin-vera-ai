import re

AUTO_REPLY_PHRASES = (
    "thank you for contacting",
    "thanks for contacting",
    "respond shortly",
    "auto reply",
    "automated reply",
    "away from",
    "business hours",
    "currently unavailable",
    "our team will get back",
)

OPT_OUT_PATTERNS = (
    r"\bstop\b",
    r"\bunsubscribe\b",
    r"\bspam\b",
    r"\bnot interested\b",
    r"\bdo not contact\b",
    r"\bdon't message\b",
    r"\bdont message\b",
    r"\bremove me\b",
)

OFF_TOPIC_PHRASES = (
    "file my gst",
    "weather",
    "politics",
    "write my homework",
)

DELAY_PHRASES = ("later", "busy", "give me time", "tomorrow", "not now")
DECLINE_PHRASES = ("no thanks", "no", "nahi")
AFFIRMATION_PATTERN = re.compile(
    r"\b(yes|sure|okay|ok|proceed|send|go ahead|kar do|haan|let's do it)\b"
)
ACTION_INTENT_PHRASES = (
    "join magicpin",
    "join magic pin",
    "sign me up",
    "i want to join",
    "update my google",
    "update my profile",
    "fix my profile",
    "run a campaign",
    "create an offer",
    "book an appointment",
    "book my appointment",
)


def classify_message(message: str, history: list[dict]) -> str:
    normalized = normalize_message(message)
    if any(re.search(pattern, normalized) for pattern in OPT_OUT_PATTERNS):
        return "opt_out"
    if _is_auto_reply(normalized, history):
        return "auto_reply"
    if normalized in DECLINE_PHRASES:
        return "decline"
    if _contains_any(normalized, OFF_TOPIC_PHRASES):
        return "off_topic"
    if _is_hostile(normalized):
        return "hostile"
    if _contains_any(normalized, DELAY_PHRASES):
        return "delay"
    if _contains_any(normalized, ACTION_INTENT_PHRASES):
        return "action_intent"
    if AFFIRMATION_PATTERN.search(normalized):
        return "affirmative"
    return "question"


def normalize_message(message: str) -> str:
    return " ".join(message.lower().split())


def _is_auto_reply(message: str, history: list[dict]) -> bool:
    if _contains_any(message, AUTO_REPLY_PHRASES):
        return True

    repeated_messages = sum(
        normalize_message(turn.get("message", "")) == message
        for turn in history
    )
    return bool(message) and repeated_messages >= 1


def _contains_any(message: str, phrases: tuple[str, ...]) -> bool:
    return any(phrase in message for phrase in phrases)


def _is_hostile(message: str) -> bool:
    return bool(
        re.search(r"\b(fuck off|idiot|stupid|shut up|abuse)\b", message)
    )
