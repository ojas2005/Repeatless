import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from cryptography.fernet import Fernet

from fastapi.testclient import TestClient
from repeatless.api import create_app
from repeatless.database import make_engine


class ApiFixture(unittest.TestCase):
    def setUp(self):
        # Never call real services from tests; encrypt test tokens with a throwaway key.
        env = mock.patch.dict(os.environ, {"OPENAI_API_KEY": "", "REPEATLESS_SECRET_KEY": Fernet.generate_key().decode()})
        env.start()
        self.addCleanup(env.stop)
        self.temp = tempfile.TemporaryDirectory()
        self.engine = make_engine("sqlite:///" + str(Path(self.temp.name) / "test.db"))
        self.client = TestClient(create_app(self.engine))
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.engine.dispose()
        self.temp.cleanup()

    def invoice(self):
        return next(p for p in self.client.get("/api/workspace").json()["patterns"] if p["name"] == "Keep invoices moving")


class ApiTests(ApiFixture):
    def test_refinement_backtests_and_rejects_stale_version(self):
        p = self.invoice()
        url = f"/api/patterns/{p['id']}/recipe"
        body = {"version": 1, "excluded_senders": ["manager@vendor.example"]}
        response = self.client.patch(url, json=body)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["backtest"]["wrong_fires"], 0)
        self.assertEqual(self.client.patch(url, json=body).status_code, 409)

    def test_disconnect_deletes_data_and_restore_is_idempotent(self):
        self.assertEqual(self.client.delete("/api/connections/gmail").status_code, 200)
        data = self.client.get("/api/workspace").json()
        self.assertEqual(next(c for c in data["connections"] if c["id"] == "gmail")["event_count"], 0)
        self.assertTrue(all(p["recipe"]["trigger"]["app"] != "gmail" for p in data["patterns"]))
        self.client.post("/api/connections/gmail/demo")
        self.client.post("/api/connections/gmail/demo")
        self.assertEqual(self.client.get("/api/workspace").json()["event_count"], 192)

    def test_pause_persists_across_app_restart(self):
        self.client.patch("/api/workspace", json={"paused": True})
        with TestClient(create_app(self.engine)) as reopened:
            self.assertTrue(reopened.get("/api/workspace").json()["paused"])

    def test_invalid_recipe_edit_does_not_change_version(self):
        p = self.invoice()
        response = self.client.patch(f"/api/patterns/{p['id']}/recipe", json={"version": 1, "excluded_senders": ["invalid"]})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.invoice()["version"], 1)
