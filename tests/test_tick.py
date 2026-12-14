import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from main import app


class TickEndpointTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        self.client.post("/v1/teardown")
        self.environment = patch.dict(os.environ, {"GEMINI_API_KEY": ""})
        self.environment.start()
        self.now = "2026-04-26T10:00:00Z"
        self._push("category", "dentists", {"slug": "dentists"})
        self._push(
            "merchant",
            "merchant-1",
            {
                "category_slug": "dentists",
                "identity": {"name": "Clinic"},
            },
        )

    def tearDown(self) -> None:
        self.client.post("/v1/teardown")
        self.environment.stop()

    def _push(self, scope, context_id, payload):
        return self.client.post(
            "/v1/context",
            json={
                "scope": scope,
                "context_id": context_id,
                "version": 1,
                "payload": payload,
                "delivered_at": self.now,
            },
        )

    def _tick(self, trigger_ids):
        return self.client.post(
            "/v1/tick",
            json={"now": self.now, "available_triggers": trigger_ids},
        )

    def test_tick_selects_triggers_and_prevents_duplicates(self) -> None:
        self._push(
            "trigger",
            "trigger-1",
            {
                "merchant_id": "merchant-1",
                "kind": "perf_dip",
                "payload": {
                    "metric": "calls",
                    "delta_pct": -0.5,
                    "window": "7d",
                },
                "urgency": 3,
            },
        )

        first = self._tick(["trigger-1"])
        duplicate = self._tick(["trigger-1"])

        self.assertEqual(first.status_code, 200)
        self.assertEqual(len(first.json()["actions"]), 1)
        self.assertEqual(first.json()["actions"][0]["template_name"], "vera_context_update_v1")
        self.assertEqual(duplicate.json(), {"actions": []})

    def test_customer_trigger_requires_consent_and_matching_merchant(self) -> None:
        self._push(
            "customer",
            "customer-1",
            {
                "merchant_id": "merchant-1",
                "identity": {"name": "Priya"},
                "consent": {
                    "opted_in_at": "2025-11-04",
                    "scope": ["recall_reminders"],
                },
            },
        )
        self._push(
            "trigger",
            "recall-1",
            {
                "scope": "customer",
                "merchant_id": "merchant-1",
                "customer_id": "customer-1",
                "kind": "recall_due",
                "payload": {"service_due": "cleaning"},
                "urgency": 3,
            },
        )

        action = self._tick(["recall-1"]).json()["actions"][0]
        self.assertEqual(action["customer_id"], "customer-1")
        self.assertEqual(action["send_as"], "merchant_on_behalf")
        self.assertIn("Priya", action["body"])

        self.client.post("/v1/teardown")
        self._push("category", "dentists", {"slug": "dentists"})
        self._push(
            "merchant",
            "merchant-1",
            {"category_slug": "dentists", "identity": {"name": "Clinic"}},
        )
        self._push(
            "customer",
            "customer-1",
            {
                "merchant_id": "merchant-1",
                "consent": {
                    "opted_in_at": "2025-11-04",
                    "scope": ["recall_reminders"],
                    "opted_out_at": "2026-04-25",
                },
            },
        )
        self._push(
            "trigger",
            "recall-1",
            {
                "scope": "customer",
                "merchant_id": "merchant-1",
                "customer_id": "customer-1",
                "kind": "recall_due",
                "payload": {},
            },
        )
        self.assertEqual(self._tick(["recall-1"]).json(), {"actions": []})

    def test_expired_trigger_is_skipped(self) -> None:
        self._push(
            "trigger",
            "expired",
            {
                "merchant_id": "merchant-1",
                "kind": "renewal_due",
                "payload": {},
                "expires_at": "2026-04-26T09:59:59Z",
            },
        )

        self.assertEqual(self._tick(["expired"]).json(), {"actions": []})
