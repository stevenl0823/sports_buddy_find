"""Step 3 Verification Suite: Live HTTP Integration Journeys & Performance SLA Tests."""

from __future__ import annotations

import json
import socket
import statistics
import threading
import time
import unittest
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any

import uvicorn
from playwright.sync_api import sync_playwright

from src.api.routes import get_store
from src.main import create_app
from src.models.schemas import MatchCandidate, MatchRequest, Venue, VenueCheckIn
from src.services.matcher import search_matches
from src.services.occupancy import compute_venue_occupancy
from src.store import InMemoryStore
from tests.browser import enter_guest, open_guest


def http_json(
    base_url: str,
    method: str,
    path: str,
    payload: dict[str, Any] | None = None,
) -> tuple[int, Any]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if data is not None else {}
    req = urllib.request.Request(f"{base_url}{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5.0) as resp:
            body = resp.read().decode("utf-8")
            return resp.status, json.loads(body) if body else None
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8")
        return exc.code, json.loads(body) if body else None


class TestStep3IntegrationAndPerformance(unittest.TestCase):
    server: uvicorn.Server
    thread: threading.Thread
    base_url: str
    repo: InMemoryStore

    @classmethod
    def setUpClass(cls) -> None:
        cls.repo = InMemoryStore(seed=True)
        app = create_app()
        app.dependency_overrides[get_store] = lambda: cls.repo

        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()

        config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
        cls.server = uvicorn.Server(config)
        cls.thread = threading.Thread(target=cls.server.run, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{port}"

        for _ in range(50):
            if cls.server.started:
                break
            time.sleep(0.05)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.should_exit = True
        cls.thread.join(timeout=3.0)
        cls.repo.close()

    def setUp(self) -> None:
        self.repo.reset_to_seed()

    # --- END-TO-END INTEGRATION TESTS ---

    def test_INT_01_complete_athlete_onboarding_matching_network_and_squad_journey(self) -> None:
        # 1. Onboard new athlete (consent defaults to False)
        status, user = http_json(
            self.base_url,
            "POST",
            "/users",
            {
                "id": "u_int_taylor",
                "display_name": "Taylor Brooks",
                "home_area": "Midtown",
                "email": "taylor.secret@example.com",
                "lat": 37.7855,
                "lng": -122.4070,
            },
        )
        self.assertEqual(status, 201)
        self.assertFalse(user["location_sharing_enabled"])
        self.assertNotIn("email", user)
        self.assertNotIn("lat", user)

        # 2. Check-in blocked prior to consent
        chk_status, _ = http_json(
            self.base_url,
            "POST",
            "/checkins",
            {"venue_id": "gym_01", "user_id": "u_int_taylor", "sport": "workout"},
        )
        self.assertEqual(chk_status, 403)

        # 3. Save preferences & enable opt-in location sharing
        pref_status, updated_user = http_json(
            self.base_url,
            "PATCH",
            "/users/u_int_taylor/preferences",
            {
                "location_sharing_enabled": True,
                "preferences": [
                    {
                        "sport": "workout",
                        "skill": 3,
                        "format": "hypertrophy_split",
                        "training_plan": "leg_day",
                        "window": "17:30-19:00",
                        "venue": "gym_01",
                    }
                ],
            },
        )
        self.assertEqual(pref_status, 200)
        self.assertTrue(updated_user["location_sharing_enabled"])

        # 4. Check in to gym_01 and verify live occupancy rises
        _, occ_before = http_json(self.base_url, "GET", "/venues/gym_01/occupancy")
        chk_status, chk_body = http_json(
            self.base_url,
            "POST",
            "/checkins",
            {"venue_id": "gym_01", "user_id": "u_int_taylor", "sport": "workout"},
        )
        self.assertEqual(chk_status, 201)
        _, occ_during = http_json(self.base_url, "GET", "/venues/gym_01/occupancy")
        self.assertEqual(occ_during["active_count"], occ_before["active_count"] + 1)

        # 5. Discover Leg Day workout partner & connect
        disc_status, cards = http_json(
            self.base_url,
            "POST",
            "/matches/discover",
            {
                "requester_id": "u_int_taylor",
                "sport": "workout",
                "skill": 3,
                "format": "hypertrophy_split",
                "training_plan": "leg_day",
                "window": "17:30-19:00",
                "venue": "gym_01",
            },
        )
        self.assertEqual(disc_status, 200)
        top_buddy = cards[0]
        self.assertEqual(top_buddy["candidate_id"], "u_elena")
        self.assertFalse(top_buddy["in_network"])

        conn_status, _ = http_json(
            self.base_url,
            "POST",
            "/connections",
            {"user_id": "u_int_taylor", "buddy_id": top_buddy["candidate_id"]},
        )
        self.assertEqual(conn_status, 200)

        # Re-discover -> in_network is now True
        _, cards_after = http_json(
            self.base_url,
            "POST",
            "/matches/discover",
            {
                "requester_id": "u_int_taylor",
                "sport": "workout",
                "skill": 3,
                "format": "hypertrophy_split",
                "training_plan": "leg_day",
                "window": "17:30-19:00",
                "venue": "gym_01",
            },
        )
        self.assertTrue(cards_after[0]["in_network"])

        # 6. Join open Leg Day spotter session & manual checkout
        join_status, ses = http_json(
            self.base_url,
            "POST",
            "/sessions/ses_gym_01/join",
            {"user_id": "u_int_taylor"},
        )
        self.assertEqual(join_status, 200)
        self.assertIn("u_int_taylor", ses["participant_ids"])

        del_status, _ = http_json(self.base_url, "DELETE", f"/checkins/{chk_body['id']}")
        self.assertEqual(del_status, 200)
        _, occ_after = http_json(self.base_url, "GET", "/venues/gym_01/occupancy")
        self.assertEqual(occ_after["active_count"], occ_before["active_count"])

    def test_INT_02_multi_player_status_band_transition_and_squad_fill(self) -> None:
        # court_02 starts with 4/16 active (25% -> QUIET)
        _, occ0 = http_json(self.base_url, "GET", "/venues/court_02/occupancy")
        self.assertEqual(occ0["status"], "QUIET")

        checkin_ids: list[str] = []
        for idx in range(5):
            st, body = http_json(
                self.base_url,
                "POST",
                "/checkins",
                {
                    "venue_id": "court_02",
                    "user_id": f"hooper_{idx}",
                    "sport": "basketball",
                    "consent_location_sharing": True,
                },
            )
            self.assertEqual(st, 201)
            checkin_ids.append(body["id"])

        # 9/16 = 56% -> MODERATE
        _, occ_mod = http_json(self.base_url, "GET", "/venues/court_02/occupancy")
        self.assertEqual(occ_mod["active_count"], 9)
        self.assertEqual(occ_mod["status"], "MODERATE")

        # Host a 2v2 run (4 max players), fill it, verify 5th gets 409
        st, ses = http_json(
            self.base_url,
            "POST",
            "/sessions",
            {
                "title": "Half-Court 2v2 King of the Rock",
                "sport": "basketball",
                "format": "2v2",
                "venue_id": "court_02",
                "window": "18:00-19:30",
                "max_players": 4,
                "host_user_id": "hooper_0",
            },
        )
        self.assertEqual(st, 201)
        sid = ses["id"]
        for idx in (1, 2, 3):
            jst, _ = http_json(self.base_url, "POST", f"/sessions/{sid}/join", {"user_id": f"hooper_{idx}"})
            self.assertEqual(jst, 200)

        overflow_st, _ = http_json(self.base_url, "POST", f"/sessions/{sid}/join", {"user_id": "hooper_4"})
        self.assertEqual(overflow_st, 409)

        # Checkout all 5 -> returns to QUIET
        for cid in checkin_ids:
            http_json(self.base_url, "DELETE", f"/checkins/{cid}")
        _, occ_final = http_json(self.base_url, "GET", "/venues/court_02/occupancy")
        self.assertEqual(occ_final["status"], "QUIET")

    def test_INT_03_browser_e2e_host_session_and_join_workflow(self) -> None:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            try:
                open_guest(page, self.base_url)
                page.click("#tab-btn-sessions")
                page.click("#session-card-ses_bball_01 .js-join-session")
                page.wait_for_selector("#session-card-ses_bball_01 .js-leave-session")
                self.assertIn("u_me", self.repo.sessions["ses_bball_01"].participant_ids)
                page.click("#btn-toggle-host-form")
                page.fill("#host-title", "Integration Test Evening Run")
                page.click("#btn-submit-host-session")
                page.wait_for_function(
                    "document.getElementById('team-sessions-list').textContent.includes('Integration Test Evening Run')"
                )
                self.assertIn("Integration Test Evening Run", page.text_content("#team-sessions-list") or "")
            finally:
                page.close()
                browser.close()

    def test_INT_04_browser_checkout_survives_reload(self) -> None:
        def count() -> int:
            status, data = http_json(self.base_url, "GET", "/venues/court_01/occupancy")
            self.assertEqual(status, 200)
            return data["active_count"]

        baseline = count()
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            try:
                open_guest(page, self.base_url)
                page.click("#tab-btn-occupancy")
                page.check("#toggle-location-consent")
                page.get_by_text("Opted In", exact=False).wait_for()
                page.click("#btn-checkin-court_01")
                page.wait_for_selector("#btn-checkout-court_01")
                self.assertEqual(count(), baseline + 1)

                page.reload()
                enter_guest(page)
                page.click("#tab-btn-occupancy")
                page.click("#btn-checkout-court_01")
                page.wait_for_selector("#btn-checkin-court_01")
                self.assertEqual(count(), baseline)
            finally:
                page.close()
                browser.close()

    # --- PERFORMANCE & LOAD SLA BENCHMARK TESTS ---

    def test_PERF_01_live_http_occupancy_concurrent_latency_sla(self) -> None:
        latencies_ms: list[float] = []
        lock = threading.Lock()

        def _hit(_: int) -> int:
            t0 = time.perf_counter()
            code, _ = http_json(self.base_url, "GET", "/venues/court_01/occupancy")
            dt = (time.perf_counter() - t0) * 1000.0
            with lock:
                latencies_ms.append(dt)
            return code

        with ThreadPoolExecutor(max_workers=8) as pool:
            codes = list(pool.map(_hit, range(160)))

        self.assertTrue(all(c == 200 for c in codes))
        sorted_lat = sorted(latencies_ms)
        p95 = sorted_lat[int(0.95 * len(sorted_lat)) - 1]
        self.assertLess(p95, 80.0, f"Expected p95 < 80ms under concurrent load, got {p95:.2f}ms")

    def test_PERF_02_live_http_partner_search_concurrent_latency_sla(self) -> None:
        latencies_ms: list[float] = []
        lock = threading.Lock()
        payload = {
            "requester_id": "u_me",
            "sport": "basketball",
            "skill": 3,
            "format": "5v5",
            "window": "18:00-20:00",
            "venue": "court_01",
        }

        def _hit(_: int) -> int:
            t0 = time.perf_counter()
            code, _ = http_json(self.base_url, "POST", "/matches/search", payload)
            dt = (time.perf_counter() - t0) * 1000.0
            with lock:
                latencies_ms.append(dt)
            return code

        with ThreadPoolExecutor(max_workers=8) as pool:
            codes = list(pool.map(_hit, range(120)))

        self.assertTrue(all(c == 200 for c in codes))
        sorted_lat = sorted(latencies_ms)
        p95 = sorted_lat[int(0.95 * len(sorted_lat)) - 1]
        self.assertLess(p95, 100.0, f"Expected p95 < 100ms under concurrent load, got {p95:.2f}ms")

    def test_PERF_03_matcher_1000_candidate_throughput_sla(self) -> None:
        req = MatchRequest(
            sport="workout",
            skill=3,
            format="hypertrophy_split",
            training_plan="leg_day",
            window="17:00-19:30",
            venue="gym_01",
        )
        candidates = [
            MatchCandidate(
                candidate_id=f"perf_cand_{i:04d}",
                sport="workout" if i % 5 != 0 else "pickleball",
                skill=(i % 5) + 1,
                format="hypertrophy_split" if i % 2 == 0 else "strength_pair",
                training_plan="leg_day" if i % 3 == 0 else "chest_triceps",
                window="17:30-19:00",
                venue="gym_01" if i % 2 == 0 else "gym_02",
            )
            for i in range(1000)
        ]
        samples: list[float] = []
        for _ in range(5):
            t0 = time.perf_counter()
            res = search_matches(req, candidates, venues_by_id=self.repo.venues)
            samples.append((time.perf_counter() - t0) * 1000.0)
            self.assertEqual(len(res), 800)

        median_ms = statistics.median(samples)
        self.assertLess(median_ms, 80.0, f"Expected 1,000-candidate ranking < 80ms, got {median_ms:.2f}ms")

    def test_PERF_04_occupancy_2000_checkins_decay_throughput_sla(self) -> None:
        now = datetime(2026, 12, 5, 18, 0, 0, tzinfo=UTC)
        venue = Venue(id="v_arena", name="Mega Fitness Center", capacity=500)
        records = [
            VenueCheckIn(
                id=f"chk_{i}",
                venue_id="v_arena",
                user_id=f"u_{i}",
                sport="workout",
                checked_in_at=now - timedelta(minutes=(i % 180)),
            )
            for i in range(2000)
        ]
        t0 = time.perf_counter()
        occ = compute_venue_occupancy(venue, records, now=now)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        # 2000 = 11 * 180 + 20 -> 11 * 90 + 20 = 1010 active records (< 90 min)
        self.assertEqual(occ.active_count, 1010)
        self.assertLess(elapsed_ms, 50.0)


if __name__ == "__main__":
    unittest.main()
