import unittest

from fastapi.testclient import TestClient

from main import app


class ContextEndpointTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        self.client.post("/v1/teardown")

    def tearDown(self) -> None:
        self.client.post("/v1/teardown")

    def _context(self, **overrides):
        body = {
            "scope": "merchant",
            "context_id": "merchant-1",
            "version": 1,
            "payload": {"identity": {"name": "Clinic"}},
            "delivered_at": "2026-04-26T10:00:00Z",
        }
        body.update(overrides)
        return self.client.post("/v1/context", json=body)

    def test_context_is_idempotent_and_updates_to_new_version(self) -> None:
        first = self._context()
        duplicate = self._context()
        updated = self._context(version=2, payload={"identity": {"name": "New"}})

        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json(), duplicate.json())
        self.assertEqual(
            set(first.json()),
            {"accepted", "ack_id", "stored_at"},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(
            self.client.get("/v1/healthz").json()["contexts_loaded"]["merchant"],
            1,
        )

    def test_stale_context_version_is_rejected(self) -> None:
        self._context(version=3)
        response = self._context(version=2)

        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            response.json(),
            {
                "accepted": False,
                "reason": "stale_version",
                "current_version": 3,
            },
        )

    def test_invalid_scope_and_malformed_request_are_bad_requests(self) -> None:
        invalid_scope = self._context(scope="unknown")
        malformed = self.client.post("/v1/context", json={"scope": "merchant"})

        self.assertEqual(invalid_scope.status_code, 400)
        self.assertEqual(invalid_scope.json()["reason"], "invalid_scope")
        self.assertEqual(malformed.status_code, 400)
        self.assertEqual(malformed.json()["reason"], "invalid_request")
