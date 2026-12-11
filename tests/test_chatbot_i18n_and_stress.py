"""Automated tests for Trilingual Support (EN/ZH/ES), In-App Chatbot, and Multi-User Concurrency/Stress."""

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
from typing import Any

import uvicorn

from src.api.routes import get_store
from src.main import create_app
from src.store import InMemoryStore
from tests.asgi_client import ASGITestClient

try:
    from playwright.sync_api import sync_playwright

    HAS_PLAYWRIGHT = True
except Exception:  # pragma: no cover
    HAS_PLAYWRIGHT = False


def http_call(
    base_url: str,
    method: str,
    path: str,
    payload: dict[str, Any] | None = None,
) -> tuple[int, Any]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if data is not None else {}
    req = urllib.request.Request(f"{base_url}{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=8.0) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8")
        return exc.code, json.loads(raw) if raw else None


class TestInAppChatbotAndTrilingualAPI(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = InMemoryStore(seed=True)
        app = create_app()
        app.dependency_overrides[get_store] = lambda: self.repo
        self.client = ASGITestClient(app)

    def test_chatbot_live_traffic_pickleball_and_gym_reflects_live_checkins(self) -> None:
        # Query live pickleball traffic
        res_pb = self.client.post(
            "/chat",
            json_body={
                "message": "What is the live traffic at the public pickle ball courts right now?",
                "language": "en",
            },
        )
        self.assertEqual(res_pb.status_code, 200)
        body_pb = res_pb.json()
        self.assertEqual(body_pb["intent"], "live_traffic")
        self.assertEqual(body_pb["language"], "en")
        self.assertIn("University of Memphis Sports Complex Pickleball Courts", body_pb["reply"])
        self.assertIn("Memphis Neighborhood Pickleball Courts", body_pb["reply"])
        # Verify zero GPS leakage in referenced_venues
        raw_dump = json.dumps(body_pb)
        self.assertNotIn('"lat"', raw_dump)
        self.assertNotIn('"lng"', raw_dump)

        # Now check in a new athlete at gym_01 and verify chatbot reports updated live headcount!
        occ_before = self.client.get("/venues/gym_01/occupancy").json()["active_count"]
        self.client.post(
            "/checkins",
            json_body={
                "venue_id": "gym_01",
                "user_id": "chat_tester_1",
                "sport": "workout",
                "consent_location_sharing": True,
            },
        )
        res_gym = self.client.post(
            "/chat",
            json_body={"message": "How busy is IronWorks gym right now?", "language": "en"},
        ).json()
        self.assertEqual(res_gym["intent"], "live_traffic")
        self.assertIn(f"{occ_before + 1}/24", res_gym["reply"])

    def test_chatbot_navigation_partner_guide_team_runs_and_privacy_faq(self) -> None:
        # Partner matching guidance
        r_partner = self.client.post(
            "/chat",
            json_body={"message": "How do I find a partner to play basketball with?", "language": "en"},
        ).json()
        self.assertEqual(r_partner["intent"], "partner_guide")
        self.assertIn("0–100", r_partner["reply"])
        self.assertEqual(r_partner["suggested_actions"][0]["target_tab"], "matcher")

        # Team sessions guidance
        r_team = self.client.post(
            "/chat",
            json_body={"message": "What open team runs or foursomes can I join?", "language": "en"},
        ).json()
        self.assertEqual(r_team["intent"], "team_sessions")
        self.assertEqual(r_team["suggested_actions"][0]["target_tab"], "sessions")

        # Privacy & 90-minute check-in guidance
        r_priv = self.client.post(
            "/chat",
            json_body={"message": "How does location privacy and 90-min check-in expiration work?", "language": "en"},
        ).json()
        self.assertEqual(r_priv["intent"], "privacy_info")
        self.assertIn("90 minutes", r_priv["reply"])

    def test_chatbot_trilingual_responses_english_chinese_and_spanish(self) -> None:
        # Chinese auto-detection & response
        r_zh = self.client.post(
            "/chat",
            json_body={"message": "现在匹克球场或者健身房人多吗？"},
        ).json()
        self.assertEqual(r_zh["language"], "zh")
        self.assertEqual(r_zh["intent"], "live_traffic")
        self.assertIn("实时场馆人流", r_zh["reply"])

        # Chinese partner guide
        r_zh_partner = self.client.post(
            "/chat",
            json_body={"message": "怎么找一起运动的搭子？", "language": "zh"},
        ).json()
        self.assertEqual(r_zh_partner["language"], "zh")
        self.assertEqual(r_zh_partner["intent"], "partner_guide")
        self.assertIn("0–100", r_zh_partner["reply"])

        # Spanish auto-detection & response
        r_es = self.client.post(
            "/chat",
            json_body={"message": "¿Cómo está el tráfico en las canchas de pickleball?"},
        ).json()
        self.assertEqual(r_es["language"], "es")
        self.assertEqual(r_es["intent"], "live_traffic")
        self.assertIn("tráfico en vivo", r_es["reply"])

        # Spanish partner guide
        r_es_partner = self.client.post(
            "/chat",
            json_body={"message": "¿Cómo encuentro un compañero de entrenamiento?", "language": "es"},
        ).json()
        self.assertEqual(r_es_partner["language"], "es")
        self.assertEqual(r_es_partner["intent"], "partner_guide")
        self.assertIn("0–100", r_es_partner["reply"])


class TestBrowserTrilingualAndChatbotStress(unittest.TestCase):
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

        cls.server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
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

    def setUp(self) -> None:
        self.repo.reset_to_seed()

    def test_browser_trilingual_ui_switching_and_chatbot_navigation(self) -> None:
        if not HAS_PLAYWRIGHT:
            self.skipTest("Playwright not installed")
        with sync_playwright() as pw:
            try:
                browser = pw.chromium.launch()
            except Exception as exc:  # pragma: no cover
                self.skipTest(f"Chromium binary unavailable: {exc}")
            page = browser.new_page()
            try:
                page.goto(self.base_url, wait_until="networkidle")
                self.assertEqual(page.get_attribute("html", "lang"), "en")

                # Switch to Chinese (中文)
                page.click("#lang-btn-zh")
                self.assertEqual(page.get_attribute("html", "lang"), "zh")
                self.assertEqual((page.text_content("#tab-btn-matcher") or "").strip(), "寻找搭档")
                self.assertEqual((page.text_content("#sport-pill-basketball") or "").strip(), "篮球")

                # Switch to Spanish (ES)
                page.click("#lang-btn-es")
                self.assertEqual(page.get_attribute("html", "lang"), "es")
                self.assertEqual((page.text_content("#tab-btn-matcher") or "").strip(), "Buscar Compañero")
                self.assertEqual((page.text_content("#tab-btn-occupancy") or "").strip(), "Ocupación en Vivo")

                # Switch back to English (EN) and test live Chatbot widget + deep-link navigation!
                page.click("#lang-btn-en")
                self.assertEqual(page.get_attribute("html", "lang"), "en")

                page.click("#chatbot-toggle-btn")
                self.assertTrue(page.is_visible("#chatbot-panel"))
                page.fill("#chatbot-input", "How is live traffic at Harborview pickleball?")
                page.click("#chatbot-send-btn")
                page.wait_for_function(
                    "document.getElementById('chatbot-messages').textContent.includes('University of Memphis Sports Complex Pickleball Courts')"
                )

                # Click the assistant's suggested navigation chip -> switches to Live Occupancy tab!
                page.click(".js-chat-nav[data-target-tab='occupancy']")
                self.assertTrue(page.is_visible("#panel-occupancy"))
            finally:
                page.close()
                browser.close()

    def test_multi_user_concurrency_and_burst_stress(self) -> None:
        """Simulate 32 concurrent workers executing 320 mixed read/write/chat requests simultaneously."""
        latencies_ms: list[float] = []
        failed_requests = 0
        lock = threading.Lock()

        # Create a 6-spot open session to test high-contention concurrent roster joins under mixed load
        st_create, ses = http_call(
            self.base_url,
            "POST",
            "/sessions",
            {
                "title": "Stress Test 3v3 Court Run",
                "sport": "basketball",
                "format": "3v3",
                "venue_id": "court_01",
                "window": "18:00-20:00",
                "max_players": 6,
                "host_user_id": "u_marcus",
            },
        )
        self.assertEqual(st_create, 201)
        stress_session_id = ses["id"]

        def _worker_task(op_idx: int) -> None:
            nonlocal failed_requests
            t0 = time.perf_counter()
            ok = False
            try:
                mod = op_idx % 5
                if mod == 0:
                    code, _ = http_call(self.base_url, "GET", "/venues/pb_01/occupancy")
                    ok = code == 200
                elif mod == 1:
                    code, _ = http_call(
                        self.base_url,
                        "POST",
                        "/matches/search",
                        {
                            "sport": "basketball",
                            "skill": 3,
                            "format": "5v5",
                            "window": "18:00-20:00",
                            "venue": "court_01",
                        },
                    )
                    ok = code == 200
                elif mod == 2:
                    code, body = http_call(
                        self.base_url,
                        "POST",
                        "/checkins",
                        {
                            "venue_id": "gym_01",
                            "user_id": f"stress_user_{op_idx}",
                            "sport": "workout",
                            "consent_location_sharing": True,
                        },
                    )
                    if code == 201 and body and "id" in body:
                        c2, _ = http_call(self.base_url, "DELETE", f"/checkins/{body['id']}")
                        ok = c2 == 200
                elif mod == 3:
                    langs = [("en", "Pickleball traffic?"), ("zh", "现在健身房人多吗？"), ("es", "¿Cómo encuentro compañero?")]
                    lg, msg = langs[op_idx % 3]
                    code, _ = http_call(
                        self.base_url,
                        "POST",
                        "/chat",
                        {"message": msg, "language": lg},
                    )
                    ok = code == 200
                else:
                    code, _ = http_call(
                        self.base_url,
                        "POST",
                        f"/sessions/{stress_session_id}/join",
                        {"user_id": f"stress_joiner_{op_idx}"},
                    )
                    # Either 200 (joined while spot open) or 409 (clean capacity guardrail) is valid; never 5xx!
                    ok = code in (200, 409)
            except Exception:
                ok = False

            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            with lock:
                latencies_ms.append(elapsed_ms)
                if not ok:
                    failed_requests += 1

        with ThreadPoolExecutor(max_workers=32) as pool:
            list(pool.map(_worker_task, range(320)))

        # Verify zero failures and strict thread-safe session capacity invariant
        self.assertEqual(failed_requests, 0, f"Expected 0 failed requests under stress, got {failed_requests}")
        final_session = self.repo.sessions[stress_session_id]
        self.assertEqual(len(final_session.participant_ids), 6)
        self.assertLess(statistics.median(latencies_ms), 150.0)


if __name__ == "__main__":
    unittest.main()
