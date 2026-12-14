from datetime import datetime, timedelta
from threading import RLock
from time import monotonic


class InMemoryStore:
    def __init__(self) -> None:
        self.lock = RLock()
        self.contexts: dict[tuple[str, str], dict] = {}
        self.conversations: dict[str, dict] = {}
        self.conversation_locks: dict[str, RLock] = {}
        self.suppressed: set[tuple[tuple[str, str | None], str]] = set()
        self.blocked: set[tuple[str | None, str | None]] = set()
        self.last_sent: dict[tuple[str, str | None], datetime] = {}
        self.started_at = monotonic()

    def save_context(
        self,
        scope: str,
        context_id: str,
        version: int,
        payload: dict,
        acknowledgement: dict,
    ) -> tuple[dict, int]:
        key = (scope, context_id)
        with self.lock:
            existing = self.contexts.get(key)
            if existing and version < existing["version"]:
                return {
                    "accepted": False,
                    "reason": "stale_version",
                    "current_version": existing["version"],
                }, 409
            if existing and version == existing["version"]:
                return existing["ack"], 200

            self.contexts[key] = {
                "version": version,
                "payload": payload,
                "ack": acknowledgement,
            }
            return acknowledgement, 200

    def get_context(self, scope: str, context_id: str | None) -> dict | None:
        if not context_id:
            return None
        with self.lock:
            context = self.contexts.get((scope, context_id))
            return context["payload"] if context else None

    def context_keys(self) -> list[tuple[str, str]]:
        with self.lock:
            return list(self.contexts)

    def claim_trigger(
        self,
        recipient: tuple[str, str | None],
        suppression_key: str,
        now: datetime,
    ) -> bool:
        with self.lock:
            previous_send = self.last_sent.get(recipient)
            if recipient in self.blocked:
                return False
            if (recipient, suppression_key) in self.suppressed:
                return False
            if previous_send and now - previous_send < timedelta(minutes=10):
                return False

            self.suppressed.add((recipient, suppression_key))
            self.last_sent[recipient] = now
            return True

    def create_conversation(self, conversation_id: str, state: dict) -> None:
        with self.lock:
            self.conversations[conversation_id] = state
            self.conversation_locks.setdefault(conversation_id, RLock())

    def get_or_create_conversation(
        self,
        conversation_id: str,
        merchant_id: str | None,
        customer_id: str | None,
    ) -> dict:
        with self.lock:
            return self.conversations.setdefault(
                conversation_id,
                {
                    "merchant_id": merchant_id,
                    "customer_id": customer_id,
                    "history": [],
                    "sent": [],
                    "cache": {},
                    "ended": False,
                },
            )

    def conversation_lock(self, conversation_id: str) -> RLock:
        with self.lock:
            return self.conversation_locks.setdefault(conversation_id, RLock())

    def is_blocked(self, recipient: tuple[str | None, str | None]) -> bool:
        with self.lock:
            return recipient in self.blocked

    def block_recipient(self, recipient: tuple[str | None, str | None]) -> None:
        with self.lock:
            self.blocked.add(recipient)

    def uptime_seconds(self) -> int:
        return int(monotonic() - self.started_at)

    def clear(self) -> None:
        with self.lock:
            self.contexts.clear()
            self.conversations.clear()
            self.conversation_locks.clear()
            self.suppressed.clear()
            self.blocked.clear()
            self.last_sent.clear()


store = InMemoryStore()
