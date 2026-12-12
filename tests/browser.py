"""Shared browser setup for the guest demo tests."""

from playwright.sync_api import Page, expect


def enter_guest(page: Page) -> None:
    """Use the visible guest action and wait until initial data has rendered."""
    expect(page.locator("#auth-screen")).to_be_visible()
    page.locator("#continue-as-guest").click()
    expect(page.locator("#app-shell")).to_be_visible()
    expect(page.locator("#input-venue option").first).to_be_attached()
    expect(page.locator("#match-results-list > *").first).to_be_visible()


def open_guest(page: Page, url: str) -> None:
    page.goto(url)
    enter_guest(page)
