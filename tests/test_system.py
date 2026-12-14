import unittest

from fastapi.testclient import TestClient

from main import app


class SystemEndpointTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        self.client.post("/v1/teardown")

    def tearDown(self) -> None:
        self.client.post("/v1/teardown")

    def test_health_metadata_root_and_teardown(self) -> None:
        health = self.client.get("/v1/healthz")
        metadata = self.client.get("/v1/metadata")
        root = self.client.get("/")

        self.assertEqual(health.status_code, 200)
        self.assertEqual(
            set(health.json()["contexts_loaded"]),
            {"category", "merchant", "customer", "trigger"},
        )
        self.assertEqual(metadata.status_code, 200)
        self.assertTrue(metadata.json()["team_members"])
        self.assertEqual(root.json(), {"message": "Vera AI Bot is running"})

        self.client.post(
            "/v1/context",
            json={
                "scope": "category",
                "context_id": "dentists",
                "version": 1,
                "payload": {},
                "delivered_at": "2026-04-26T10:00:00Z",
            },
        )
        self.assertEqual(
            self.client.post("/v1/teardown").json(),
            {"status": "ok"},
        )
        self.assertEqual(
            sum(self.client.get("/v1/healthz").json()["contexts_loaded"].values()),
            0,
        )
