"""Step 1 Verification Suite: Dedicated automated tests for formal requirements REQ-01 through REQ-20."""

from __future__ import annotations

import json
import unittest
from datetime import datetime, timedelta, timezone

from pydantic import ValidationError

from src.api.routes import get_store
from src.main import create_app
from src.models.schemas import (
    PRIMARY_SPORTS,
    SPORT_CATALOG,
    MatchCandidate,
    MatchRequest,
    UserProfile,
    Venue,
    VenueCheckIn,
    normalize_sport,
)
from src.services.matcher import evaluate_candidate, search_matches
from src.services.occupancy import compute_venue_occupancy
from src.store import InMemoryStore
from tests.asgi_client import ASGITestClient


class TestStep1FormalRequirements(unittest.TestCase):
    """One-to-one verification of formal application requirements REQ-01..REQ-20."""

    def setUp(self) -> None:
        self.repo = InMemoryStore(seed=True)
        app = create_app()
        app.dependency_overrides[get_store] = lambda: self.repo
        self.client = ASGITestClient(app)
        self.ref_now = datetime(2026, 12, 5, 18, 0, 0, tzinfo=timezone.utc)

    def test_REQ_01_four_primary_sports_supported(self) -> None:
        self.assertEqual(set(PRIMARY_SPORTS), {"basketball", "golf", "pickleball", "workout"})
        cat = self.client.get("/catalog/sports").json()
        self.assertEqual(set(cat["primary_sports"]), {"basketball", "golf", "pickleball", "workout"})
        for sport in PRIMARY_SPORTS:
            venues = self.client.get(f"/venues?sport={sport}").json()
            self.assertGreaterEqual(len(venues), 1, f"Expected seeded venues for {sport}")
            sessions = self.client.get(f"/sessions?sport={sport}").json()
            self.assertGreaterEqual(len(sessions), 1, f"Expected seeded sessions for {sport}")

    def test_REQ_02_sport_variant_normalization(self) -> None:
        for raw in ("Pickle Ball", "pickle-ball", "pickle_ball", " PICKLEBALL "):
            self.assertEqual(normalize_sport(raw), "pickleball")
        self.assertEqual(normalize_sport("Basketball"), "basketball")
        self.assertEqual(normalize_sport("Golf"), "golf")
        self.assertEqual(normalize_sport("Workout"), "workout")
        with self.assertRaises(ValueError):
            normalize_sport("   ")

    def test_REQ_03_user_onboarding_and_preference_updates(self) -> None:
        created = self.client.post(
            "/users",
            json_body={
                "id": "u_new_athlete",
                "display_name": " Casey Jordan ",
                "home_area": "Waterfront",
                "preferences": [
                    {
                        "sport": "pickle ball",
                        "skill": 4,
                        "format": "doubles",
                        "training_plan": "third_shot_drop",
                        "window": "08:30-10:30",
                        "venue": "pb_01",
                    }
                ],
            },
        )
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["preferences"][0]["sport"], "pickleball")

        updated = self.client.patch(
            "/users/u_new_athlete/preferences",
            json_body={
                "preferences": [
                    {
                        "sport": "golf",
                        "skill_level": 3,
                        "format": "18-hole",
                        "training_plan": "casual_round",
                        "window": "09:00-13:00",
                        "preferred_venue_id": "golf_01",
                    }
                ]
            },
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["preferences"][0]["sport"], "golf")

    def test_REQ_04_same_day_workout_muscle_plan_matching(self) -> None:
        plans = SPORT_CATALOG["workout"]["training_plans"]
        for expected in ("chest_triceps", "back_biceps", "leg_day", "full_body", "hiit_core"):
            self.assertIn(expected, plans)

        req = MatchRequest(
            sport="workout",
            skill=3,
            format="hypertrophy_split",
            training_plan="chest_triceps",
            window="18:00-19:30",
            venue="gym_01",
        )
        same_split = MatchCandidate(
            candidate_id="c_chest",
            sport="workout",
            skill=3,
            format="hypertrophy_split",
            training_plan="chest_triceps",
            window="18:00-19:30",
            venue="gym_01",
        )
        diff_split = MatchCandidate(
            candidate_id="c_legs",
            sport="workout",
            skill=3,
            format="hypertrophy_split",
            training_plan="leg_day",
            window="18:00-19:30",
            venue="gym_01",
        )
        ranked = search_matches(req, [diff_split, same_split])
        self.assertEqual(ranked[0].candidate_id, "c_chest")
        self.assertGreater(ranked[0].score, ranked[1].score)

    def test_REQ_05_ninety_minute_sliding_ttl_expiration(self) -> None:
        venue = Venue(id="v_ttl", name="TTL Court", capacity=10)
        c_active = VenueCheckIn(
            id="c1",
            venue_id="v_ttl",
            user_id="u1",
            checked_in_at=self.ref_now - timedelta(minutes=89, seconds=59),
        )
        c_expired = VenueCheckIn(
            id="c2",
            venue_id="v_ttl",
            user_id="u2",
            checked_in_at=self.ref_now - timedelta(minutes=90),
        )
        occ = compute_venue_occupancy(venue, [c_active, c_expired], now=self.ref_now)
        self.assertEqual(occ.active_count, 1)

    def test_REQ_06_occupancy_status_classification_bands(self) -> None:
        venue = Venue(id="v_bands", name="Band Gym", capacity=100)
        mk = lambda n: [
            VenueCheckIn(id=f"c{i}", venue_id="v_bands", user_id=f"u{i}", checked_in_at=self.ref_now - timedelta(minutes=5))
            for i in range(n)
        ]
        self.assertEqual(compute_venue_occupancy(venue, mk(39), now=self.ref_now).status, "QUIET")
        self.assertEqual(compute_venue_occupancy(venue, mk(40), now=self.ref_now).status, "MODERATE")
        self.assertEqual(compute_venue_occupancy(venue, mk(75), now=self.ref_now).status, "MODERATE")
        self.assertEqual(compute_venue_occupancy(venue, mk(76), now=self.ref_now).status, "PEAK")

    def test_REQ_07_checkin_and_manual_checkout_endpoints(self) -> None:
        self.client.patch("/users/u_me/preferences", json_body={"location_sharing_enabled": True})
        before = self.client.get("/venues/pb_01/occupancy").json()["active_count"]
        chk = self.client.post(
            "/checkins",
            json_body={"venue_id": "pb_01", "user_id": "u_me", "sport": "pickleball"},
        ).json()
        self.assertEqual(self.client.get("/venues/pb_01/occupancy").json()["active_count"], before + 1)
        out = self.client.delete(f"/checkins/{chk['id']}")
        self.assertEqual(out.status_code, 200)
        self.assertEqual(self.client.get("/venues/pb_01/occupancy").json()["active_count"], before)

    def test_REQ_08_duplicate_active_checkin_prevention(self) -> None:
        self.client.patch("/users/u_me/preferences", json_body={"location_sharing_enabled": True})
        base_c1 = self.client.get("/venues/court_01/occupancy").json()["active_count"]
        base_c2 = self.client.get("/venues/court_02/occupancy").json()["active_count"]

        self.client.post("/checkins", json_body={"venue_id": "court_01", "user_id": "u_me", "sport": "basketball"})
        self.assertEqual(self.client.get("/venues/court_01/occupancy").json()["active_count"], base_c1 + 1)

        # Checking into court_02 automatically closes court_01 active check-in
        self.client.post("/checkins", json_body={"venue_id": "court_02", "user_id": "u_me", "sport": "basketball"})
        self.assertEqual(self.client.get("/venues/court_01/occupancy").json()["active_count"], base_c1)
        self.assertEqual(self.client.get("/venues/court_02/occupancy").json()["active_count"], base_c2 + 1)

    def test_REQ_09_venue_capacity_validation_and_zero_division_guard(self) -> None:
        with self.assertRaises(ValidationError):
            Venue(id="bad", name="Bad", capacity=0)
        raw_zero = Venue.model_construct(id="z", name="Zero", capacity=0, supported_sports=[])
        occ = compute_venue_occupancy(raw_zero, [], now=self.ref_now)
        self.assertEqual(occ.utilization_pct, 0)

    def test_REQ_10_matcher_hard_eligibility_filters(self) -> None:
        req = MatchRequest(requester_id="u1", sport="golf", skill=3, window="08:00-10:00")
        c_self = MatchCandidate(candidate_id="u1", sport="golf", skill=3, window="08:00-10:00")
        c_sport = MatchCandidate(candidate_id="u2", sport="basketball", skill=3, window="08:00-10:00")
        c_time = MatchCandidate(candidate_id="u3", sport="golf", skill=3, window="10:00-12:00")
        self.assertEqual(search_matches(req, [c_self, c_sport, c_time]), [])

    def test_REQ_11_deterministic_weighted_soft_scoring(self) -> None:
        req = MatchRequest(sport="pickleball", skill=3, format="doubles", window="09:00-11:00", venue="pb_01")
        cand = MatchCandidate(candidate_id="u_p", sport="pickleball", skill=3, format="doubles", window="09:00-11:00", venue="pb_01")
        runs = [evaluate_candidate(req, cand).score for _ in range(5)]
        self.assertEqual(runs, [100, 100, 100, 100, 100])

    def test_REQ_12_reference_examples_exact_compliance(self) -> None:
        # Example 1
        r1 = MatchRequest(sport="basketball", skill=3, format="5v5", window="18:00-20:00", venue="court_01")
        c1 = MatchCandidate(candidate_id="c1", sport="basketball", skill=4, format="5v5", window="18:30-20:30", venue="court_01")
        ev1 = evaluate_candidate(r1, c1)
        self.assertEqual((ev1.score, ev1.overlap_minutes), (88, 90))
        # Example 2
        r2 = MatchRequest(sport="basketball", skill=2, window="18:00-19:00")
        c2 = MatchCandidate(candidate_id="c2", sport="tennis", skill=2, window="18:00-19:00")
        ev2 = evaluate_candidate(r2, c2)
        self.assertEqual((ev2.score, ev2.match_reasons), (0, ["Sport mismatch"]))
        # Example 3
        v3 = Venue(id="v3", name="V3", capacity=20)
        chks = [
            VenueCheckIn(id=f"a{i}", venue_id="v3", user_id=f"ua{i}", checked_in_at=self.ref_now - timedelta(minutes=20))
            for i in range(10)
        ] + [
            VenueCheckIn(id=f"e{i}", venue_id="v3", user_id=f"ue{i}", checked_in_at=self.ref_now - timedelta(minutes=100))
            for i in range(6)
        ]
        occ3 = compute_venue_occupancy(v3, chks, now=self.ref_now)
        self.assertEqual((occ3.active_count, occ3.utilization_pct, occ3.status), (10, 50, "MODERATE"))

    def test_REQ_13_matches_search_strict_output_contract(self) -> None:
        res = self.client.post(
            "/matches/search",
            json_body={"sport": "basketball", "skill": 3, "window": "18:00-20:00", "venue": "court_01"},
        )
        self.assertEqual(res.status_code, 200)
        items = res.json()
        self.assertGreater(len(items), 0)
        for item in items:
            self.assertEqual(set(item.keys()), {"candidate_id", "score", "overlap_minutes", "match_reasons"})

    def test_REQ_14_team_sessions_creation_and_filtering(self) -> None:
        created = self.client.post(
            "/sessions",
            json_body={
                "title": "Saturday Morning Golf Foursome",
                "sport": "golf",
                "format": "18-hole",
                "venue_id": "golf_01",
                "window": "08:00-12:00",
                "max_players": 4,
                "host_user_id": "u_me",
                "notes": "Walking group",
            },
        )
        self.assertEqual(created.status_code, 201)
        golf_sessions = self.client.get("/sessions?sport=golf").json()
        self.assertIn(created.json()["id"], [s["id"] for s in golf_sessions])

    def test_REQ_15_team_session_capacity_and_leave_flow(self) -> None:
        # ses_pb_01 starts at 3/4 players
        joined = self.client.post("/sessions/ses_pb_01/join", json_body={"user_id": "u_me"})
        self.assertEqual(joined.status_code, 200)
        conflict = self.client.post("/sessions/ses_pb_01/join", json_body={"user_id": "u_kyle"})
        self.assertEqual(conflict.status_code, 409)
        left = self.client.post("/sessions/ses_pb_01/leave", json_body={"user_id": "u_me"})
        self.assertEqual(left.status_code, 200)
        self.assertNotIn("u_me", left.json()["participant_ids"])

    def test_REQ_16_bidirectional_buddy_network_connections(self) -> None:
        self_conn = self.client.post("/connections", json_body={"user_id": "u_me", "buddy_id": "u_me"})
        self.assertEqual(self_conn.status_code, 400)

        ok_conn = self.client.post("/connections", json_body={"user_id": "u_me", "buddy_id": "u_liam"})
        self.assertEqual(ok_conn.status_code, 200)
        me_net = [u["id"] for u in self.client.get("/users/u_me/connections").json()]
        liam_net = [u["id"] for u in self.client.get("/users/u_liam/connections").json()]
        self.assertIn("u_liam", me_net)
        self.assertIn("u_me", liam_net)

    def test_REQ_17_opt_in_location_consent_default_and_enforcement(self) -> None:
        u = UserProfile(id="u_fresh", display_name="Fresh User")
        self.assertFalse(u.location_sharing_enabled)
        blocked = self.client.post(
            "/checkins",
            json_body={"venue_id": "gym_01", "user_id": "u_me", "sport": "workout"},
        )
        self.assertEqual(blocked.status_code, 403)

    def test_REQ_18_zero_gps_and_pii_leakage_across_api(self) -> None:
        blobs = [
            self.client.get("/venues").json(),
            self.client.get("/venues/court_01/occupancy").json(),
            self.client.get("/users").json(),
            self.client.get("/users/u_me").json(),
            self.client.get("/sessions").json(),
            self.client.post(
                "/matches/discover",
                json_body={"requester_id": "u_me", "sport": "basketball", "skill": 3, "window": "18:00-20:00"},
            ).json(),
        ]
        dumped = json.dumps(blobs)
        for forbidden in ('"lat"', '"lng"', '"email"', '"phone"', "private@example.com", "+1-555-"):
            self.assertNotIn(forbidden, dumped)

    def test_REQ_19_skill_tier_and_time_window_validation_bounds(self) -> None:
        r_skill = self.client.post(
            "/matches/search",
            json_body={"sport": "golf", "skill": 0, "window": "08:00-10:00"},
        )
        self.assertEqual(r_skill.status_code, 422)
        r_win = self.client.post(
            "/matches/search",
            json_body={"sport": "golf", "skill": 3, "window": "12:00-10:00"},
        )
        self.assertEqual(r_win.status_code, 422)

    def test_REQ_20_web_ui_and_static_assets_served(self) -> None:
        idx = self.client.get("/")
        css = self.client.get("/static/styles.css")
        js = self.client.get("/static/app.js")
        self.assertEqual(idx.status_code, 200)
        self.assertEqual(css.status_code, 200)
        self.assertEqual(js.status_code, 200)
        self.assertIn("panel-matcher", idx.text)
        self.assertIn("panel-occupancy", idx.text)
        self.assertIn("panel-sessions", idx.text)


if __name__ == "__main__":
    unittest.main()
