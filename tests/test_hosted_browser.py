"""Exercise the actual Pages bundle, Firebase UI boundary and account API together."""

import socket
import threading
import time
import unittest
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import uvicorn
from playwright.sync_api import expect, sync_playwright

from scripts.build_pages import build_pages
from src.main import create_app
from tests.test_account_api import PROJECT, verified_claims

# The Firebase SDK and Google's token verification network are the two external
# boundaries. All browser event handlers and HTTP requests run against real app code.
AUTH_MODULE = """
export function getAuth() {}
export class GoogleAuthProvider { setCustomParameters() {} }
let notify;
function notifyCurrent() {
  const name = sessionStorage.getItem('test-name');
  notify(name && {displayName: name, getIdToken: async () => name});
}
export function onAuthStateChanged(auth, fn) { notify = fn; notifyCurrent(); }
export async function signInWithPopup() {
  sessionStorage.setItem('test-name', 'alice');
  notifyCurrent();
}
export async function signOut() {
  sessionStorage.removeItem('test-name');
  notifyCurrent();
}
"""


class TestHostedBrowser(unittest.TestCase):
    def test_pages_config(self):
        target = Path(self.enterContext(TemporaryDirectory())) / "site"
        build_pages(target, "https://api.example.org/")
        runtime = (target / "runtime.js").read_text()
        self.assertIn('"mode": "live"', runtime)
        self.assertIn('"apiOrigin": "https://api.example.org"', runtime)
        build_pages(target, "")
        self.assertIn('"static"', (target / "runtime.js").read_text())
        for invalid in ("http://api.example.org", "https://api.example.org/path", "https://a@b"):
            with self.assertRaises(ValueError):
                build_pages(target, invalid)

    def test_sign_in_save_reload_sign_out_and_guest_isolation(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        site = root / "site"
        build_pages(site, "https://api.example.org")
        site_server = self.enterContext(ThreadingHTTPServer(
            ("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(site))
        ))
        site_thread = threading.Thread(target=site_server.serve_forever, daemon=True)
        site_thread.start()
        self.addCleanup(site_thread.join, 5)
        self.addCleanup(site_server.shutdown)
        origin = f"http://127.0.0.1:{site_server.server_port}"
        self.enterContext(patch("src.api.auth.id_token.verify_firebase_token", side_effect=verified_claims))
        app = create_app(project_id=PROJECT, database_path=root / "players.db", allowed_origin=origin)
        sock = self.enterContext(socket.socket())
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        runtime = site / "runtime.js"
        runtime.write_text(runtime.read_text().replace("https://api.example.org", url))
        server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 5)
        self.addCleanup(setattr, server, "should_exit", True)
        for _ in range(100):
            if server.started:
                break
            time.sleep(0.02)
        self.assertTrue(server.started)

        def intercept(route):
            target = route.request.url
            if target.endswith("firebase-app.js"):
                route.fulfill(content_type="text/javascript", body="export function initializeApp() {}")
            elif target.endswith("firebase-auth.js"):
                route.fulfill(content_type="text/javascript", body=AUTH_MODULE)
            else:
                route.abort()

        pw = self.enterContext(sync_playwright())
        browser = pw.chromium.launch()
        self.addCleanup(browser.close)
        page = browser.new_page()
        page.set_default_timeout(5000)
        page.route("https://**/*", intercept)
        page.goto(origin + "/")
        page.click("#google-sign-in-btn")
        expect(page.locator("#user-display-name")).to_contain_text("Alice")
        page.click("#skill-btn-4")
        page.click("#btn-find-matches")
        expect(page.locator("#toast-banner.is-success")).to_be_visible()
        page.click("#tab-btn-occupancy")
        page.check("#toggle-location-consent")
        page.get_by_text("Opted In", exact=False).wait_for()
        page.click("#btn-checkin-court_01")
        expect(page.locator("#btn-checkout-court_01")).to_be_visible()
        page.reload()
        expect(page.locator("#skill-btn-4")).to_have_class("skill-tier-btn is-selected")
        page.click("#tab-btn-occupancy")
        expect(page.locator("#btn-checkout-court_01")).to_be_visible()
        page.uncheck("#toggle-location-consent")
        expect(page.locator("#btn-checkin-court_01")).to_be_visible()
        self.assertEqual(app.state.store.get_venue_occupancy("court_01").active_count, 0)
        page.click("#google-sign-out-btn")
        expect(page.locator("#auth-screen")).to_be_visible()
        page.click("#continue-as-guest")
        expect(page.locator("#user-display-name")).to_have_text("Jordan Chen")
        self.assertEqual(len(app.state.store.list_public_users()), 1)
