"""The hosted service must never fall back to local profiles or sample records."""

import os
import unittest
from unittest.mock import patch

from src.main import configured_app
from tests.asgi_client import ASGITestClient


class TestFreeHosting(unittest.TestCase):
    def test_unconfigured_service_only_serves_guest_assets(self):
        with patch.dict(os.environ, {"RENDER": "true", "RALLY_MODE": "live"}, clear=True):
            client = ASGITestClient(configured_app())
        self.assertEqual(client.get("/health").json()["status"], "waiting_for_database")
        self.assertEqual(client.get("/").status_code, 200)
        self.assertIn('"static"', client.get("/static/runtime.js").text)
        self.assertEqual(client.get("/me").status_code, 503)
        self.assertEqual(client.get("/users").status_code, 404)
        self.assertEqual(client.post("/checkins", {}).status_code, 404)
        self.assertFalse(hasattr(client.app.state, "store"))

    def test_render_rejects_local_account_files(self):
        with (
            patch.dict(os.environ, {"RENDER": "true", "RALLY_DATABASE_PATH": "invalid.db"}, clear=True),
            self.assertRaisesRegex(RuntimeError, "ephemeral"),
        ):
            configured_app()

    def test_postgres_cannot_start_without_authenticated_profiles(self):
        with (
            patch.dict(os.environ, {"DATABASE_URL": "postgresql://localhost/example"}, clear=True),
            self.assertRaisesRegex(RuntimeError, "RALLY_FIREBASE_PROJECT_ID"),
        ):
            configured_app()

    def test_remote_postgres_requires_encryption(self):
        env = {
            "RENDER": "true", "RALLY_FIREBASE_PROJECT_ID": "example",
            "DATABASE_URL": "postgresql://user:private@db.example.com/app?sslmode=disable",
        }
        with patch.dict(os.environ, env, clear=True), self.assertRaisesRegex(ValueError, "TLS") as failure:
            configured_app()
        self.assertNotIn("private", str(failure.exception))
