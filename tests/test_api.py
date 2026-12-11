"""End-to-end API integration and privacy-audit tests."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from src.api.routes import get_store
from src.main import create_app
from src.models.schemas import TeamSessionCreate
from src.store import InMemoryStore
from tests.asgi_client import ASGITestClient

FORBIDDEN_KEYS = {"lat", "lng", "latitude", "longitude", "email", "phone", "checkin_history"}


def assert_no_pii_anywhere(test_case: unittest.TestCase, payload: Any) -> None:
    """Recursively verify zero GPS coordinates or PII fields/values in any API response."""
    serialized = json.dumps(payload)
    test_case.assertNotIn("private@example.com", serialized)
    test_case.assertNotIn("+1-555-", serialized)

    def _walk(node: Any) -> None:
        if isinstance(node, dict):
            for key, val in node.items():
                test_case.assertNotIn(
                    key.lower(),
                    FORBIDDEN_KEYS,
                    f"Privacy violation: forbidden key {key!r} exposed in API response",
                )
                _walk(val)
        elif isinstance(node, list):
            for item in node:
                _walk(item)

    _walk(payload)


class TestRESTAPIAndPrivacyAudit(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = InMemoryStore(seed=True)
        app = create_app()
        app.dependency_overrides[get_store] = lambda: self.repo
        self.client = ASGITestClient(app)

    def test_get_venue_occupancy_and_404(self) -> None:
        resp = self.client.get("/venues/court_01/occupancy")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["venue_id"], "court_01")
        self.assertEqual(body["capacity"], 20)
        # Seeded court_01 has 11 active (<90 min) and 3 expired (>90 min)
        self.assertEqual(body["active_count"], 11)
        self.assertEqual(body["utilization_pct"], 55)
        self.assertEqual(body["status"], "MODERATE")
        assert_no_pii_anywhere(self, body)

        missing = self.client.get("/venues/does_not_exist/occupancy")
        self.assertEqual(missing.status_code, 404)

    def test_checkin_consent_guardrail_and_manual_checkout_lifecycle(self) -> None:
        # u_me starts with location_sharing_enabled == False by default
        blocked = self.client.post(
            "/checkins",
            json_body={"venue_id": "court_02", "user_id": "u_me", "sport": "basketball"},
        )
        self.assertEqual(blocked.status_code, 403)

        unknown_user_blocked = self.client.post(
            "/checkins",
            json_body={
                "venue_id": "court_02",
                "user_id": "u_visitor_unopted",
                "sport": "basketball",
            },
        )
        self.assertEqual(unknown_user_blocked.status_code, 403)

        # Enable location_sharing_enabled via preference update
        opt_in = self.client.patch(
            "/users/u_me/preferences",
            json_body={"location_sharing_enabled": True},
        )
        self.assertEqual(opt_in.status_code, 200)
        self.assertTrue(opt_in.json()["location_sharing_enabled"])

        before_occ = self.client.get("/venues/court_02/occupancy").json()["active_count"]

        # Check in succeeds once opted in
        created = self.client.post(
            "/checkins",
            json_body={"venue_id": "court_02", "user_id": "u_me", "sport": "basketball"},
        )
        self.assertEqual(created.status_code, 201)
        checkin_data = created.json()
        self.assertTrue(checkin_data["active"])
        assert_no_pii_anywhere(self, checkin_data)

        during_occ = self.client.get("/venues/court_02/occupancy").json()["active_count"]
        self.assertEqual(during_occ, before_occ + 1)

        # Manual checkout via DELETE /checkins/{id}
        deleted = self.client.delete(f"/checkins/{checkin_data['id']}")
        self.assertEqual(deleted.status_code, 200)
        self.assertFalse(deleted.json()["active"])

        after_occ = self.client.get("/venues/court_02/occupancy").json()["active_count"]
        self.assertEqual(after_occ, before_occ)

        # Incompatible sport check-in on basketball-only court returns 422
        wrong_sport = self.client.post(
            "/checkins",
            json_body={"venue_id": "court_02", "user_id": "u_me", "sport": "golf"},
        )
        self.assertEqual(wrong_sport.status_code, 422)

    def test_post_matches_search_strict_schema_and_validation(self) -> None:
        resp = self.client.post(
            "/matches/search",
            json_body={
                "requester_id": "u_me",
                "sport": "basketball",
                "skill": 3,
                "format": "5v5",
                "window": "18:00-20:00",
                "venue": "court_01",
            },
        )
        self.assertEqual(resp.status_code, 200)
        matches = resp.json()
        self.assertGreaterEqual(len(matches), 2)

        for item in matches:
            self.assertEqual(
                set(item.keys()),
                {"candidate_id", "score", "overlap_minutes", "match_reasons"},
            )
            self.assertIsInstance(item["candidate_id"], str)
            self.assertIsInstance(item["score"], int)
            self.assertIsInstance(item["overlap_minutes"], int)
            self.assertIsInstance(item["match_reasons"], list)
            self.assertNotEqual(item["candidate_id"], "u_me")

        # Verify scores are sorted non-increasingly
        scores = [m["score"] for m in matches]
        self.assertEqual(scores, sorted(scores, reverse=True))
        assert_no_pii_anywhere(self, matches)

        # Invalid inverted window returns 422
        bad_window = self.client.post(
            "/matches/search",
            json_body={"sport": "golf", "skill": 3, "window": "16:00-14:00"},
        )
        self.assertEqual(bad_window.status_code, 422)

    def test_team_sessions_and_buddy_network_endpoints(self) -> None:
        # Join an open pickleball doubles session (3/4 spots filled initially -> 4/4)
        join_resp = self.client.post(
            "/sessions/ses_pb_01/join",
            json_body={"user_id": "u_me"},
        )
        self.assertEqual(join_resp.status_code, 200)
        self.assertEqual(len(join_resp.json()["participant_ids"]), 4)

        # Fifth player attempting to join full 4-player session gets 409 Conflict
        full_resp = self.client.post(
            "/sessions/ses_pb_01/join",
            json_body={"user_id": "u_kyle"},
        )
        self.assertEqual(full_resp.status_code, 409)

        # Connect with a new buddy
        conn_resp = self.client.post(
            "/connections",
            json_body={"user_id": "u_me", "buddy_id": "u_priya"},
        )
        self.assertEqual(conn_resp.status_code, 200)
        conns = self.client.get("/users/u_me/connections").json()
        self.assertIn("u_priya", [c["id"] for c in conns])
        assert_no_pii_anywhere(self, conns)

    def test_full_surface_zero_pii_and_web_index_delivery(self) -> None:
        for path in ("/venues", "/users", "/users/u_me", "/sessions"):
            res = self.client.get(path)
            self.assertEqual(res.status_code, 200)
            assert_no_pii_anywhere(self, res.json())

        discover_res = self.client.post(
            "/matches/discover",
            json_body={
                "requester_id": "u_me",
                "sport": "workout",
                "skill": 3,
                "training_plan": "leg_day",
                "window": "17:30-19:00",
                "venue": "gym_01",
            },
        )
        self.assertEqual(discover_res.status_code, 200)
        assert_no_pii_anywhere(self, discover_res.json())

        index_res = self.client.get("/")
        self.assertEqual(index_res.status_code, 200)
        self.assertIn("Rally &amp; Rep", index_res.text)
        self.assertIn('id="google-sign-in-btn"', index_res.text)
        self.assertIn('id="continue-as-guest"', index_res.text)
        self.assertNotIn('type="password"', index_res.text)
        auth_script = self.client.get("/static/auth.js")
        self.assertEqual(auth_script.status_code, 200)
        self.assertIn("signInWithPopup", auth_script.text)
        self.assertIn("firebasejs/13.4.0", auth_script.text)
        auth_config = self.client.get("/static/auth-config.js")
        self.assertEqual(auth_config.status_code, 200)
        app_script = self.client.get("/static/app.js")
        self.assertEqual(app_script.status_code, 200)
        self.assertIn("Meet at the facility's public check-in desk.", app_script.text)


class TestSQLitePersistence(unittest.TestCase):
    def test_team_sessions_and_buddy_connections_survive_restart(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "sports_buddy.db"
            first_store = InMemoryStore(database_path=database_path)
            session = first_store.create_session(
                TeamSessionCreate(
                    title="Persisted Memphis Basketball Run",
                    sport="basketball",
                    format="5v5",
                    venue_id="court_01",
                    window="18:00-20:00",
                    skill_min=2,
                    skill_max=4,
                    max_players=10,
                    host_user_id="u_me",
                )
            )
            first_store.connect_buddies("u_me", "u_priya")
            first_store.close()

            restarted_store = InMemoryStore(database_path=database_path)
            try:
                restored = {item.id: item for item in restarted_store.list_sessions()}
                self.assertEqual(restored[session.id].title, session.title)
                self.assertIn(
                    "u_priya",
                    [buddy.id for buddy in restarted_store.list_user_connections("u_me")],
                )
            finally:
                restarted_store.close()


if __name__ == "__main__":
    unittest.main()
