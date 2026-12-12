"""End-to-end account tests with local SQLite and a stubbed Google verifier."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from google.auth.exceptions import TransportError

from src.main import PAGES_ORIGIN, configured_app, create_app
from tests.asgi_client import ASGITestClient
from tests.test_api import assert_no_pii_anywhere

PROJECT = "sportsbuddysignin"
ALICE = {"Authorization": "Bearer alice"}
BOB = {"Authorization": "Bearer bob"}
MATCH = {"sport": "basketball", "skill": 3, "venue": "court_01", "window": "18:00-20:00"}
VISIT = {"sport": "basketball", "venue_id": "court_01"}
SESSION = {**VISIT, "title": "Monday hoops", "format": "5v5", "window": "18:00-20:00"}


def verified_claims(token, request, *, audience):
    """Only replace Google's network and signature verification, never app policy."""
    if audience != PROJECT:
        raise AssertionError("Firebase verification must use the configured project")
    return {
        "aud": PROJECT,
        "iss": f"https://securetoken.google.com/{PROJECT}",
        "sub": f"firebase-uid-{token}",
        "email_verified": True,
        "firebase": {"sign_in_provider": "google.com"},
        "name": f"{token.title()} Familyname",
        "email": f"{token}@example.com",
    }


class TestAccountAPI(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "players.db"
        self.verifier = self.enterContext(
            patch("src.api.auth.id_token.verify_firebase_token", side_effect=verified_claims)
        )
        self.client = self.start()
        self.addCleanup(lambda: self.client.app.state.store.close())

    def start(self):
        return ASGITestClient(create_app(project_id=PROJECT, database_path=self.path))

    def profile(self, headers):
        response = self.client.get("/me", headers=headers)
        self.assertEqual(response.status_code, 200, response.text)
        assert_no_pii_anywhere(self, response.json())
        for private in ("firebase-uid-", "@example.com", "Familyname"):
            self.assertNotIn(private, response.text)
        return response.json()

    def test_public_venues_without_demo_activity_and_private_endpoints(self):
        self.assertEqual(self.client.get("/health").status_code, 200)
        venues = self.client.get("/venues").json()
        self.assertTrue(venues)
        self.assertTrue(all(venue["active_count"] == 0 for venue in venues))
        for method, path, body in [
            ("GET", "/me", None),
            ("GET", "/users", None),
            ("GET", "/users/u_me", None),
            ("GET", "/users/u_me/connections", None),
            ("GET", "/users/u_me/active-checkin", None),
            ("POST", "/users", {"display_name": "Example"}),
            ("PATCH", "/users/u_me/preferences", {"location_sharing_enabled": True}),
            ("POST", "/checkins", {**VISIT, "user_id": "u_me"}),
            ("DELETE", "/checkins/visit", None),
            ("POST", "/connections", {"user_id": "u_me", "buddy_id": "other"}),
            ("POST", "/matches/discover", MATCH),
            ("POST", "/matches/search", MATCH),
            ("GET", "/sessions", None),
            ("POST", "/sessions", {**SESSION, "host_user_id": "u_me"}),
            ("POST", "/sessions/run/join", {"user_id": "u_me"}),
            ("POST", "/sessions/run/leave", {"user_id": "u_me"}),
            ("POST", "/chat", {"message": "Hi"}),
        ]:
            with self.subTest(method=method, path=path):
                response = self.client.request(method, path, json_body=body)
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.headers["www-authenticate"], "Bearer")
        self.verifier.assert_not_called()
        self.assertEqual(self.client.get("/sessions", headers=ALICE).json(), [])
        self.assertEqual(self.client.post("/matches/search", json_body=MATCH, headers=ALICE).json(), [])

    def test_sign_in_rejects_invalid_claims_and_unavailable_verification(self):
        self.verifier.side_effect = None
        for change in [
            {"aud": "another-project"},
            {"iss": "https://securetoken.google.com/another-project"},
            {"sub": ""},
            {"email_verified": False},
            {"firebase": {"sign_in_provider": "anonymous"}},
        ]:
            with self.subTest(change=change):
                self.verifier.return_value = verified_claims("alice", None, audience=PROJECT) | change
                self.assertEqual(self.client.get("/me", headers=ALICE).status_code, 401)
        self.verifier.side_effect = ValueError("Invalid token")
        self.assertEqual(self.client.get("/me", headers=ALICE).status_code, 401)
        self.verifier.side_effect = TransportError("Temporarily offline")
        self.assertEqual(self.client.get("/me", headers=ALICE).status_code, 503)

    def test_profiles_and_actions_are_scoped_to_the_signed_in_player(self):
        alice = self.profile(ALICE)["id"]
        bob = self.profile(BOB)["id"]
        self.assertNotEqual(alice, bob)
        for method, path, body in [
            ("GET", "/users", None),
            ("POST", "/users", {"id": alice, "display_name": "Replacement"}),
            ("GET", f"/users/{alice}", None),
            ("GET", f"/users/{alice}/connections", None),
            ("GET", f"/users/{alice}/active-checkin", None),
            ("PATCH", f"/users/{alice}/preferences", {"location_sharing_enabled": True}),
            ("POST", "/checkins", {**VISIT, "user_id": alice, "consent_location_sharing": True}),
            ("POST", "/connections", {"user_id": alice, "buddy_id": bob}),
            ("POST", "/matches/search", {**MATCH, "requester_id": alice}),
            ("POST", "/matches/discover", {**MATCH, "requester_id": alice}),
            ("POST", "/sessions", {**SESSION, "host_user_id": alice}),
            ("POST", "/sessions/run/join", {"user_id": alice}),
            ("POST", "/sessions/run/leave", {"user_id": alice}),
        ]:
            with self.subTest(method=method, path=path):
                response = self.client.request(method, path, json_body=body, headers=BOB)
                self.assertEqual(response.status_code, 403)
        self.assertFalse(self.profile(ALICE)["location_sharing_enabled"])

    def test_checkin_ownership_checkout_and_immediate_consent_withdrawal(self):
        alice = self.profile(ALICE)["id"]
        body = {**VISIT, "user_id": alice}
        self.assertEqual(self.client.post("/checkins", json_body=body, headers=ALICE).status_code, 403)
        path = f"/users/{alice}/preferences"
        self.client.patch(path, json_body={"location_sharing_enabled": True}, headers=ALICE)
        created = self.client.post("/checkins", json_body=body, headers=ALICE)
        self.assertEqual(created.status_code, 201)
        checkout = f"/checkins/{created.json()['id']}"
        self.assertEqual(self.client.delete(checkout, headers=BOB).status_code, 404)
        occupancy = "/venues/court_01/occupancy"
        self.assertEqual(self.client.get(occupancy).json()["active_count"], 1)
        self.assertFalse(self.client.delete(checkout, headers=ALICE).json()["active"])
        self.assertEqual(self.client.get(occupancy).json()["active_count"], 0)
        self.assertEqual(self.client.post("/checkins", json_body=body, headers=ALICE).status_code, 201)
        self.client.patch(path, json_body={"location_sharing_enabled": False}, headers=ALICE)
        self.assertIsNone(self.client.get(f"/users/{alice}/active-checkin", headers=ALICE).json())
        self.assertEqual(self.client.get(occupancy).json()["active_count"], 0)

    def test_players_match_without_sample_data_and_can_host_join_and_leave(self):
        alice = self.profile(ALICE)["id"]
        bob = self.profile(BOB)["id"]
        for player, headers in [(alice, ALICE), (bob, BOB)]:
            saved = self.client.patch(
                f"/users/{player}/preferences", json_body={"preferences": [MATCH]}, headers=headers
            )
            self.assertEqual(saved.status_code, 200, saved.text)
        for endpoint in ("/matches/search", "/matches/discover"):
            matches = self.client.post(endpoint, json_body=MATCH, headers=ALICE).json()
            self.assertEqual([match["candidate_id"] for match in matches], [bob])
            assert_no_pii_anywhere(self, matches)
        message = self.client.post("/chat", json_body={"message": "How busy is the gym?"}, headers=ALICE)
        self.assertEqual(message.status_code, 200)
        self.assertTrue(message.json()["reply"])
        assert_no_pii_anywhere(self, message.json())
        created = self.client.post("/sessions", json_body={**SESSION, "host_user_id": alice}, headers=ALICE)
        self.assertEqual(created.status_code, 201)
        session = f"/sessions/{created.json()['id']}"
        joined = self.client.post(f"{session}/join", json_body={"user_id": bob}, headers=BOB)
        self.assertEqual(joined.json()["participant_ids"], [alice, bob])
        left = self.client.post(f"{session}/leave", json_body={"user_id": bob}, headers=BOB)
        self.assertEqual(left.json()["participant_ids"], [alice])

    def test_restart_restores_profiles_visits_connections_and_sessions(self):
        alice = self.profile(ALICE)["id"]
        bob = self.profile(BOB)["id"]
        self.client.patch(
            f"/users/{alice}/preferences",
            json_body={"preferences": [MATCH], "location_sharing_enabled": True},
            headers=ALICE,
        )
        visit = self.client.post("/checkins", json_body={**VISIT, "user_id": alice}, headers=ALICE)
        self.client.post("/connections", json_body={"user_id": alice, "buddy_id": bob}, headers=ALICE)
        run = self.client.post("/sessions", json_body={**SESSION, "host_user_id": alice}, headers=ALICE)
        self.client.app.state.store.close()
        self.client = self.start()
        player = self.profile(ALICE)
        self.assertEqual(player["id"], alice)
        self.assertEqual(player["preferences"][0]["window"], MATCH["window"])
        self.assertEqual(self.profile(BOB)["preferences"], [])
        active = self.client.get(f"/users/{alice}/active-checkin", headers=ALICE)
        self.assertEqual(active.json()["id"], visit.json()["id"])
        self.assertEqual(self.client.get("/venues/court_01/occupancy").json()["active_count"], 1)
        buddies = self.client.get(f"/users/{bob}/connections", headers=BOB).json()
        self.assertEqual([buddy["id"] for buddy in buddies], [alice])
        self.assertFalse(buddies[0]["location_sharing_enabled"])
        self.assertEqual(buddies[0]["preferences"], [])
        self.assertEqual(self.client.get("/sessions", headers=BOB).json(), [run.json()])

    def test_pages_preflight_is_restricted_to_the_configured_origin(self):
        for origin, status in [(PAGES_ORIGIN, 200), ("https://other.example", 400)]:
            preflight = self.client.request(
                "OPTIONS", "/me",
                headers={
                    "Origin": origin,
                    "Access-Control-Request-Method": "GET",
                    "Access-Control-Request-Headers": "authorization",
                },
            )
            self.assertEqual(preflight.status_code, status)
            expected = PAGES_ORIGIN if origin == PAGES_ORIGIN else None
            self.assertEqual(preflight.headers.get("access-control-allow-origin"), expected)

    def test_database_path_alone_cannot_start_an_unauthenticated_service(self):
        self.profile(ALICE)
        with (
            patch.dict(os.environ, {"RALLY_DATABASE_PATH": str(self.path)}, clear=True),
            self.assertRaisesRegex(RuntimeError, "RALLY_FIREBASE_PROJECT_ID"),
        ):
            configured_app()

    def test_live_database_cannot_be_reopened_as_demo_or_other_project(self):
        self.profile(ALICE)
        for project in (None, "other-project"):
            with self.subTest(project=project), self.assertRaisesRegex(RuntimeError, "database"):
                create_app(project_id=project, database_path=self.path)
        self.assertEqual(self.profile(ALICE)["home_area"], "Memphis")

    def test_demo_database_cannot_be_used_for_live_sign_in(self):
        path = self.path.parent / "demo.db"
        demo = create_app(database_path=path)
        demo.state.store.close()
        with self.assertRaisesRegex(RuntimeError, "database"):
            create_app(project_id=PROJECT, database_path=path)
