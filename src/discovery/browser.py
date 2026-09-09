"""Shared browser helper for NEEDS_BROWSER plugins.

All browser-dependent plugins import fetch_rendered() from here.
If Playwright is not installed, BrowserNotAvailableError is raised so the
plugin can return [] cleanly rather than crashing the whole run.
"""


class BrowserNotAvailableError(Exception):
    pass


def fetch_rendered(url: str, wait_for: str = None, timeout: int = 15000) -> str:
    """Return fully rendered HTML for url.

    Launches Chromium in headless mode, navigates to url, waits for network
    idle (and optionally for a CSS selector to appear), then returns the page
    HTML as a string.

    Args:
        url: page to fetch
        wait_for: CSS selector to wait for before returning (optional)
        timeout: milliseconds to wait for navigation / selector (default 15000)

    Raises:
        BrowserNotAvailableError: if playwright is not installed
        Exception: propagated from Playwright on timeout / nav error
    """
    try:
        from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
    except ImportError:
        raise BrowserNotAvailableError(
            "Playwright is not installed. Run: pip install playwright && playwright install chromium"
        )

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            context = browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                )
            )
            page = context.new_page()
            page.goto(url, wait_until="networkidle", timeout=timeout)
            if wait_for:
                try:
                    page.wait_for_selector(wait_for, timeout=timeout)
                except PWTimeout:
                    pass  # soft — return whatever rendered so far
            return page.content()
        finally:
            browser.close()
