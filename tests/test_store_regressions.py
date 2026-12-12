"""Regressions for onboarding, scheduling and live check-ins."""

from __future__ import annotations

import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

from src.main import create_app
from src.models.schemas import CheckInCreate, UserCreateRequest, UserPreferencesUpdate
from src.store import DuplicateUserError, InMemoryStore, KeyNotFoundError
from tests.asgi_client import ASGITestClient


class TestStoreRoutes(unittest.TestCase):
    def setUp(self) -> None:
        app = create_app()
        self.addCleanup(app.state.store.close)
        self.client = ASGITestClient(app)

    def test_repeated_registration_preserves_preferences(self) -> None:
        registration = {"id": "player_test", "display_name": "New player"}
        self.assertEqual(self.client.post("/users", registration).status_code, 201)
        pref = {"sport": "basketball", "skill_level": 2, "window": "11:00-14:00"}
        saved = self.client.patch("/users/player_test/preferences", {"preferences": [pref]})
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(self.client.post("/users", registration).status_code, 409)
        self.assertEqual(self.client.get("/users/player_test").json(), saved.json())

    def test_bad_windows_and_missing_venues_return_actionable_errors(self) -> None:
        for venue, status, expected in (
            ("court_01", 422, "must fit within those hours"),
            ("golf_01", 422, "does not support"),
            ("missing", 404, "not found"),
        ):
            slot = {"sport": "basketball", "skill_level": 3, "window": "21:00-23:00"}
            request = {**slot, "venue_id": venue}
            prefs = {"preferences": [{**slot, "preferred_venue_id": venue}]}
            for method, path, body in (
                ("POST", "/matches/search", request),
                ("POST", "/matches/discover", request),
                ("POST", "/users", {"display_name": "Test player", **prefs}),
                ("PATCH", "/users/u_me/preferences", prefs),
            ):
                with self.subTest(path=path, venue=venue):
                    response = self.client.request(method, path, body)
                    self.assertEqual(response.status_code, status)
                    self.assertIn(expected, response.json()["detail"])

    def test_consent_revocation_removes_the_current_checkin(self) -> None:
        path = "/users/u_me/active-checkin"
        occupancy = "/venues/court_01/occupancy"
        before = self.client.get(occupancy).json()["active_count"]
        self.assertIsNone(self.client.get(path).json())
        self.assertEqual(self.client.get("/users/unknown/active-checkin").status_code, 404)
        checkin = self.client.post("/checkins", {
            "venue_id": "court_01", "user_id": "u_me", "consent_location_sharing": True,
        })
        self.assertEqual(checkin.status_code, 201)
        self.assertEqual(self.client.get(path).json(), checkin.json())
        self.assertNotIn("user_id", checkin.json())
        self.assertEqual(self.client.get(occupancy).json()["active_count"], before + 1)
        self.client.patch("/users/u_me/preferences", {"location_sharing_enabled": False})
        self.assertIsNone(self.client.get(path).json())
        self.assertEqual(self.client.get(occupancy).json()["active_count"], before)
        self.client.patch("/users/u_me/preferences", {"location_sharing_enabled": True})
        self.assertIsNone(self.client.get(path).json())

    def test_equal_scores_choose_longest_window_in_both_searches(self) -> None:
        slot = {"sport": "basketball", "skill_level": 3}
        prefs = [{**slot, "window": window} for window in ("11:00-14:00", "11:00-16:00")]
        created = self.client.post("/users", {"display_name": "Avery", "preferences": prefs})
        self.assertEqual(created.status_code, 201)
        for path in ("/matches/search", "/matches/discover"):
            results = self.client.post(path, {**slot, "window": "11:00-16:00"}).json()
            matches = [row for row in results if row["candidate_id"] == created.json()["id"]]
            self.assertEqual([row["overlap_minutes"] for row in matches], [300])

    def test_golf_session_rejects_basketball_format(self) -> None:
        session = {
            "title": "Morning tee time", "sport": "golf", "venue_id": "golf_01",
            "window": "10:00-12:00", "host_user_id": "u_me",
        }
        for fmt, status in (("5v5", 422), ("18-hole", 201), ("open", 201)):
            response = self.client.post("/sessions", {**session, "format": fmt})
            self.assertEqual(response.status_code, status)


class TestPersistentCheckins(unittest.TestCase):
    def setUp(self) -> None:
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.path = Path(temp_dir.name) / "profiles.db"
        self.registration = UserCreateRequest(id="player", display_name="New player")
        self.checkin = CheckInCreate(
            user_id="player", venue_id="court_01", consent_location_sharing=True
        )

    def open_store(self) -> InMemoryStore:
        store = InMemoryStore(database_path=self.path, demo_data=False)
        self.addCleanup(store.close)
        return store

    def test_no_seed_visits_and_no_profiles_in_live_mode(self) -> None:
        store = self.open_store()
        self.assertGreater(len(store.venues), 0)
        self.assertEqual(store.list_public_users(), [])
        self.assertEqual(store.list_sessions(), [])
        self.assertTrue(all(v.active_count == 0 for v in store.list_public_venues()))

    def test_database_rejects_a_duplicate_registered_by_another_store(self) -> None:
        first, second = self.open_store(), self.open_store()
        first.create_user(self.registration)
        with self.assertRaises(DuplicateUserError):
            second.create_user(self.registration.model_copy(update={"display_name": "Overwrite"}))
        self.assertEqual(self.open_store().get_public_user("player").display_name, "New player")

    def test_restart_after_moving_venues_and_checkout(self) -> None:
        first = self.open_store()
        first.create_user(self.registration)
        first.create_checkin(self.checkin)
        latest = first.create_checkin(self.checkin.model_copy(update={"venue_id": "court_02"}))
        first.close()
        second = self.open_store()
        self.assertEqual(second.get_active_checkin("player"), latest)
        self.assertEqual(second.get_venue_occupancy("court_01").active_count, 0)
        self.assertEqual(second.get_venue_occupancy("court_02").active_count, 1)
        with self.assertRaises(KeyNotFoundError):
            second.checkout(latest.id, user_id="other")
        self.assertEqual(second.get_active_checkin("player"), latest)
        checkout = second.checkout(latest.id, user_id="player")
        self.assertEqual(second.checkout(latest.id, user_id="player"), checkout)
        second.close()
        self.assertIsNone(self.open_store().get_active_checkin("player"))

    def test_revoke_and_reenable_never_restores_checkin_after_restart(self) -> None:
        store = self.open_store()
        store.create_user(self.registration)
        store.create_checkin(self.checkin)
        for setting in (False, True):
            store.update_user_preferences("player", UserPreferencesUpdate(location_sharing_enabled=setting))
        store.close()
        self.assertIsNone(self.open_store().get_active_checkin("player"))

    def test_expiration_removes_persistent_data_at_exactly_ninety_minutes(self) -> None:
        store = self.open_store()
        store.create_user(self.registration)
        now = datetime.now(UTC)
        visit = store.create_checkin(self.checkin, now=now)
        self.assertEqual(store.get_active_checkin("player", now=now + timedelta(minutes=89)), visit)
        self.assertIsNone(store.get_active_checkin("player", now=now + timedelta(minutes=90)))
        store.close()
        self.assertIsNone(self.open_store().get_active_checkin("player"))

    def test_restart_discards_checkins_expired_while_offline(self) -> None:
        store = self.open_store()
        store.create_user(self.registration)
        store.create_checkin(self.checkin, now=datetime.now(UTC) - timedelta(minutes=91))
        store.close()
        restored = self.open_store()
        self.assertEqual(restored.checkins, {})
        self.assertEqual(restored._database.execute("SELECT COUNT(*) FROM active_checkins").fetchone(), (0,))
