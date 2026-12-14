import os
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from main import app


class ReplyEndpointTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        self.client.post("/v1/teardown")
        self.environment = patch.dict(os.environ, {"GEMINI_API_KEY": ""})
        self.environment.start()
        self.now = "2026-04-26T10:00:00Z"
        self._start_conversation()

    def tearDown(self) -> None:
        self.client.post("/v1/teardown")
        self.environment.stop()

    def _start_conversation(self):
        for scope, context_id, payload in (
            ("category", "dentists", {}),
            (
                "merchant",
                "merchant-1",
                {"category_slug": "dentists", "identity": {"name": "Clinic"}},
            ),
            (
                "trigger",
                "trigger-1",
                {
                    "merchant_id": "merchant-1",
                    "kind": "perf_dip",
                    "payload": {},
                },
            ),
        ):
            self.client.post(
                "/v1/context",
                json={
                    "scope": scope,
                    "context_id": context_id,
                    "version": 1,
                    "payload": payload,
                    "delivered_at": self.now,
                },
            )
        self.client.post(
            "/v1/tick",
            json={"now": self.now, "available_triggers": ["trigger-1"]},
        )
        from storage.store import store

        self.conversation_id = next(iter(store.conversations))

    def _reply(self, message, turn_number=1, merchant_id="merchant-1"):
        return self.client.post(
            "/v1/reply",
            json={
                "conversation_id": self.conversation_id,
                "merchant_id": merchant_id,
                "from_role": "merchant",
                "message": message,
                "received_at": self.now,
                "turn_number": turn_number,
            },
        )

    def test_action_intent_advances_and_duplicate_turn_is_idempotent(self) -> None:
        first = self._reply("I want to join Magicpin", turn_number=2)
        duplicate = self._reply("I want to join Magicpin", turn_number=2)

        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json()["action"], "send")
        self.assertIn("get started", first.json()["body"])
        self.assertEqual(first.json(), duplicate.json())

    def test_opt_out_and_auto_reply_end_the_conversation(self) -> None:
        opt_out = self._reply("Stop messaging me", turn_number=2)
        blocked_follow_up = self._reply("Yes", turn_number=3)

        self.assertEqual(opt_out.json()["action"], "end")
        self.assertEqual(set(opt_out.json()), {"action", "rationale"})
        self.assertEqual(blocked_follow_up.json()["action"], "end")

        self.conversation_id = "conversation-auto-reply"
        auto_reply = self._reply(
            "Thank you for contacting us. We will respond shortly.",
            turn_number=2,
            merchant_id="merchant-auto",
        )
        self.assertEqual(auto_reply.json()["action"], "end")

    def test_delay_and_malformed_reply(self) -> None:
        delayed = self._reply("I am busy, message me tomorrow", turn_number=2)
        malformed = self.client.post("/v1/reply", json={"conversation_id": "missing"})

        self.assertEqual(delayed.json()["action"], "wait")
        self.assertEqual(delayed.json()["wait_seconds"], 1800)
        self.assertEqual(malformed.status_code, 400)

    def test_gemini_failure_uses_rule_based_reply(self) -> None:
        self.environment.stop()
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
            with patch(
                "services.ai_service.httpx.post",
                side_effect=httpx.ConnectError("offline"),
            ):
                response = self._reply("Yes, let's do it", turn_number=2)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["action"], "send")
        self.assertIn("draft action plan", response.json()["body"])
