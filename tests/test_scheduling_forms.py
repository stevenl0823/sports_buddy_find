"""Browser regressions for the scheduling forms in the GitHub Pages guest app."""

import unittest
from pathlib import Path

from playwright.sync_api import Route, expect, sync_playwright

from tests.browser import open_guest

WEB_DIR = Path(__file__).resolve().parents[1] / "src" / "web"
PAGES_URL = "https://rally-tests.github.io/sports_buddy_find/"


def serve_pages_bundle(route: Route) -> None:
    """Serve the deployed file layout from disk, with no external requests."""
    url = route.request.url
    if url == PAGES_URL:
        html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
        route.fulfill(content_type="text/html; charset=utf-8", body=html.replace('"/static/', '"./'))
    elif url.startswith(PAGES_URL) and url.endswith((".css", ".js")):
        route.fulfill(path=WEB_DIR / url.rsplit("/", 1)[-1])
    else:
        route.abort()


class TestSchedulingForms(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        cls.browser = playwright.chromium.launch()
        cls.addClassCleanup(cls.browser.close)

    def setUp(self) -> None:
        self.page = self.browser.new_page()
        self.addCleanup(self.page.close)
        self.page.route("**/*", serve_pages_bundle)
        open_guest(self.page, PAGES_URL)

    def test_flexible_venue_survives_sport_changes(self) -> None:
        page = self.page
        page.click("#sport-pill-workout")
        page.select_option("#input-venue", "")
        page.select_option("#input-day-of-week", "sunday")
        page.fill("#input-start-time", "07:00")
        page.fill("#input-end-time", "08:00")
        page.click("#btn-find-matches")
        expect(page.locator("#toast-banner.is-success")).to_be_visible()
        page.click("#sport-pill-golf")
        page.click("#sport-pill-workout")
        expect(page.locator("#input-venue")).to_have_value("")
        expect(page.locator("#input-hours-hint")).to_be_empty()
        expect(page.locator("#input-day-of-week")).to_have_value("sunday")
        expect(page.locator("#input-start-time")).to_have_value("07:00")
        expect(page.locator("#toast-banner.is-error")).to_have_count(0)

    def test_midnight_availability_round_trips_and_respects_closing(self) -> None:
        page = self.page
        page.click("#sport-pill-workout")
        page.select_option("#input-venue", "gym_03")
        page.select_option("#input-day-of-week", "monday")
        page.fill("#input-start-time", "23:00")
        page.fill("#input-end-time", "00:00")
        page.click("#btn-find-matches")
        expect(page.locator("#toast-banner.is-success")).to_be_visible()
        page.click("#sport-pill-basketball")
        page.click("#sport-pill-workout")
        expect(page.locator("#input-venue")).to_have_value("gym_03")
        expect(page.locator("#input-start-time")).to_have_value("23:00")
        expect(page.locator("#input-end-time")).to_have_value("00:00")
        page.select_option("#input-day-of-week", "friday")
        page.click("#btn-find-matches")
        expect(page.locator("#toast-banner.is-error")).to_contain_text("04:00-22:00")

    def test_host_sport_controls_and_next_form_stay_in_sync(self) -> None:
        page = self.page
        page.click("#tab-btn-sessions")
        page.click("#btn-toggle-host-form")
        for sport, style, spots in [
            ("basketball", "5v5", "10"),
            ("pickleball", "doubles", "4"),
            ("workout", "strength_pair", "2"),
            ("golf", "18-hole", "4"),
        ]:
            page.select_option("#host-sport", sport)
            expect(page.locator("#host-format")).to_have_value(style)
            expect(page.locator("#host-max-players")).to_have_value(spots)
        expect(page.locator('#host-format option[value="5v5"]')).to_have_count(0)
        page.select_option("#host-format", "9-hole")
        page.select_option("#host-day-of-week", "sunday")
        page.fill("#host-title", "Sunday golf at Overton")
        page.click("#btn-submit-host-session")
        expect(page.locator("#team-sessions-list")).to_contain_text("Sunday golf at Overton")
        expect(page.locator("#input-sport")).to_have_value("golf")
        page.click("#btn-toggle-host-form")
        expect(page.locator("#host-title")).to_have_value("")
        expect(page.locator("#host-sport")).to_have_value("golf")
        expect(page.locator("#host-venue")).to_have_value("golf_01")
        expect(page.locator("#host-format")).to_have_value("18-hole")
        expect(page.locator("#host-max-players")).to_have_value("4")
        expect(page.locator("#host-day-of-week")).to_have_value("monday")
        expect(page.locator("#host-hours-hint")).to_contain_text("06:00-20:00")

    def test_host_midnight_session_and_reject_inverted_window(self) -> None:
        page = self.page
        page.click("#tab-btn-sessions")
        page.click("#btn-toggle-host-form")
        page.select_option("#host-sport", "workout")
        page.select_option("#host-venue", "gym_03")
        page.fill("#host-title", "Late evening workout")
        page.fill("#host-start", "23:00")
        page.fill("#host-end", "22:00")
        page.click("#btn-submit-host-session")
        expect(page.locator("#toast-banner.is-error")).to_be_visible()
        expect(page.locator("#host-session-form")).to_be_visible()
        page.fill("#host-end", "00:00")
        page.click("#btn-submit-host-session")
        session = page.locator(".session-card").filter(has_text="Late evening workout")
        expect(session).to_contain_text("23:00-24:00")
