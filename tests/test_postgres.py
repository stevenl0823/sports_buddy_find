"""PostgreSQL integration checks against disposable databases on a local server.

Set RALLY_TEST_DATABASE_URL to a loopback or Unix socket URL for a test role
with CREATEDB. No production database URL is needed.
"""

import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from unittest.mock import patch
from urllib.parse import urlsplit
from uuid import uuid4

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict

from src.main import configured_app, create_app
from src.models.schemas import CheckInCreate, UserCreateRequest
from src.store import DuplicateUserError
from tests.asgi_client import ASGITestClient
from tests.test_account_api import (
    ALICE,
    BOB,
    MATCH,
    PROJECT,
    SESSION,
    VISIT,
    verified_claims,
)

TEST_URL = os.getenv("RALLY_TEST_DATABASE_URL")


@unittest.skipUnless(TEST_URL, "Set RALLY_TEST_DATABASE_URL to a local PostgreSQL test server")
class TestPostgres(unittest.TestCase):
    def setUp(self):
        # Only create and drop randomly named databases, never an existing schema.
        options = conninfo_to_dict(TEST_URL)
        host = options.get("host", "")
        if (
            not (host in {"localhost", "127.0.0.1", "::1"} or host.startswith("/"))
            or "," in host
            or "hostaddr" in options
            or "service" in options
        ):
            self.fail("RALLY_TEST_DATABASE_URL must point to a local test server")
        name = f"rally_test_{uuid4().hex}"
        self.url = urlsplit(TEST_URL)._replace(path="/" + name).geturl()
        self.assertEqual(conninfo_to_dict(self.url)["dbname"], name)
        admin = self.enterContext(psycopg.connect(TEST_URL, autocommit=True))
        db = sql.Identifier(name)
        admin.execute(sql.SQL("CREATE DATABASE {}").format(db))
        self.addCleanup(admin.execute, sql.SQL("DROP DATABASE {}").format(db))
        self.enterContext(patch("src.api.auth.id_token.verify_firebase_token", side_effect=verified_claims))

    def start(self):
        app = create_app(project_id=PROJECT, database_url=self.url)
        self.addCleanup(app.state.store.close)
        return ASGITestClient(app)

    def test_precreated_tables_work_without_create_privileges(self):
        self.start().app.state.store.close()
        admin = self.enterContext(psycopg.connect(self.url, autocommit=True))
        name = f"rally_app_{uuid4().hex}"
        role = sql.Identifier(name)
        admin.execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(role))
        self.addCleanup(admin.execute, sql.SQL("DROP ROLE {}").format(role))
        self.addCleanup(admin.execute, sql.SQL("DROP OWNED BY {}").format(role))
        admin.execute(sql.SQL("GRANT USAGE ON SCHEMA rally_rep TO {}").format(role))
        admin.execute(sql.SQL(
            "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA rally_rep TO {}"
        ).format(role))

        # Apply the role to every pool connection without a second set of credentials.
        self.url += ("&" if "?" in self.url else "?") + f"options=-crole%3D{name}"
        with psycopg.connect(self.url) as restricted:
            privileges = restricted.execute(
                "SELECT current_user, has_database_privilege(current_database(), 'CREATE'), "
                "has_schema_privilege('rally_rep', 'CREATE')"
            ).fetchone()
            self.assertEqual(privileges, (name, False, False))

        client = self.start()
        profile = client.get("/me", headers=ALICE)
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(client.get("/me", headers=ALICE).json()["id"], profile.json()["id"])

    def test_live_profiles_matching_and_team_rosters_survive_restart(self):
        # Exercise the same entrypoint and environment as a Render service.
        env = {"RENDER": "true", "RALLY_FIREBASE_PROJECT_ID": PROJECT, "DATABASE_URL": self.url}
        with patch.dict(os.environ, env, clear=True):
            client = ASGITestClient(configured_app())
        self.addCleanup(client.app.state.store.close)
        self.assertEqual(client.get("/me").status_code, 401)
        self.assertEqual(client.get("/sessions", headers=ALICE).json(), [])
        alice = client.get("/me", headers=ALICE).json()["id"]
        bob = client.get("/me", headers=BOB).json()["id"]
        self.assertNotEqual(alice, bob)
        for user_id, headers in [(alice, ALICE), (bob, BOB)]:
            response = client.patch(f"/users/{user_id}/preferences", {"preferences": [MATCH]}, headers)
            self.assertEqual(response.status_code, 200)
        connection = client.post("/connections", {"user_id": alice, "buddy_id": bob}, ALICE)
        self.assertEqual(connection.status_code, 200)
        session = client.post("/sessions", {**SESSION, "host_user_id": alice}, ALICE)
        self.assertEqual(session.status_code, 201)
        path = f"/sessions/{session.json()['id']}"
        joined = client.post(f"{path}/join", {"user_id": bob}, BOB)
        self.assertEqual(joined.status_code, 200)
        client.app.state.store.close()

        restarted = self.start()
        self.assertEqual(restarted.get("/me", headers=ALICE).json()["id"], alice)
        for endpoint in ("/matches/discover", "/matches/search"):
            matches = restarted.post(endpoint, MATCH, ALICE).json()
            self.assertEqual([m["candidate_id"] for m in matches], [bob])
        buddies = restarted.get(f"/users/{bob}/connections", headers=BOB).json()
        self.assertEqual([buddy["id"] for buddy in buddies], [alice])
        sessions = restarted.get("/sessions", headers=ALICE).json()
        self.assertEqual([session["participant_ids"] for session in sessions], [[alice, bob]])

    def test_active_visit_persists_but_opt_out_and_expiry_remove_it(self):
        client = self.start()
        alice = client.get("/me", headers=ALICE).json()["id"]
        body = {**VISIT, "user_id": alice, "consent_location_sharing": True}
        visit = client.post("/checkins", body, ALICE)
        self.assertEqual(visit.status_code, 201)
        client.app.state.store.close()
        restarted = self.start()

        def persisted_visits():
            with psycopg.connect(self.url) as connection:
                return connection.execute("SELECT count(*) FROM rally_rep.active_checkins").fetchone()[0]

        self.assertEqual(persisted_visits(), 1)
        active = restarted.get(f"/users/{alice}/active-checkin", headers=ALICE)
        self.assertEqual(active.json()["id"], visit.json()["id"])
        for enabled in (False, True):
            saved = restarted.patch(
                f"/users/{alice}/preferences", {"location_sharing_enabled": enabled}, ALICE
            )
            self.assertEqual(saved.status_code, 200)
        self.assertEqual(persisted_visits(), 0)
        restarted.app.state.store.close()
        store = self.start().app.state.store
        self.assertIsNone(store.get_active_checkin(alice))
        now = datetime.now(UTC)
        store.create_checkin(CheckInCreate(**body), now=now)
        self.assertIsNotNone(store.get_active_checkin(alice, now=now + timedelta(minutes=89)))
        self.assertIsNone(store.get_active_checkin(alice, now=now + timedelta(minutes=90)))
        self.assertEqual(persisted_visits(), 0)
        store.close()
        self.assertIsNone(self.start().app.state.store.get_active_checkin(alice))

    def test_duplicate_registration_cannot_overwrite_a_saved_profile(self):
        first = self.start().app.state.store
        second = self.start().app.state.store
        player = UserCreateRequest(id="existing", display_name="Original")
        first.create_user(player)
        with self.assertRaises(DuplicateUserError):
            second.create_user(player.model_copy(update={"display_name": "Replacement"}))
        restored = self.start().app.state.store
        self.assertEqual(restored.get_public_user("existing").display_name, "Original")

    def test_database_rejects_another_firebase_project(self):
        self.start().app.state.store.close()
        with self.assertRaises(RuntimeError):
            create_app(project_id="other-project", database_url=self.url)

    def test_overlapping_deploys_see_consent_withdrawal_and_checkout(self):
        old = self.start()
        new = self.start()
        alice = old.get("/me", headers=ALICE).json()["id"]
        path = f"/users/{alice}/preferences"
        occupancy = "/venues/court_01/occupancy"
        body = {**VISIT, "user_id": alice}
        old.patch(path, {"location_sharing_enabled": True}, ALICE)
        checkin = new.post("/checkins", body, ALICE)
        self.assertEqual(checkin.status_code, 201)
        self.assertEqual(old.get(occupancy).json()["active_count"], 1)
        self.assertEqual(old.patch(path, {"location_sharing_enabled": False}, ALICE).status_code, 200)
        self.assertEqual(new.get(occupancy).json()["active_count"], 0)
        self.assertEqual(new.post("/checkins", body, ALICE).status_code, 403)
        new.patch(path, {"location_sharing_enabled": True}, ALICE)
        self.assertIsNone(old.get(f"/users/{alice}/active-checkin", headers=ALICE).json())
        second = old.post("/checkins", body, ALICE)
        checkout = new.delete(f"/checkins/{second.json()['id']}", headers=ALICE)
        self.assertEqual(checkout.status_code, 200)
        self.assertEqual(old.get(occupancy).json()["active_count"], 0)

    def test_two_deploys_cannot_assign_the_same_last_spot(self):
        old = self.start()
        new = self.start()
        alice = old.get("/me", headers=ALICE).json()["id"]
        carol = {"Authorization": "Bearer carol"}
        request = {**SESSION, "host_user_id": alice, "max_players": 2}
        hosted = old.post("/sessions", request, ALICE)
        self.assertEqual(hosted.status_code, 201)
        join_url = f"/sessions/{hosted.json()['id']}/join"
        barrier = Barrier(2)

        def race(client, headers):
            player = client.get("/me", headers=headers).json()["id"]
            barrier.wait(timeout=5)
            response = client.post(join_url, {"user_id": player}, headers)
            return response.status_code, player

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = sorted(pool.map(race, [old, new], [BOB, carol]))
        self.assertEqual([code for code, _ in results], [200, 409])
        winner = results[0][1]
        for replica in [old, new, self.start()]:
            roster = replica.get("/sessions", headers=ALICE).json()[0]["participant_ids"]
            self.assertEqual(roster, [alice, winner])
