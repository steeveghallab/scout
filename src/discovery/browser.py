"""Shared browser helper for NEEDS_BROWSER plugins."""

_CONSENT_SELECTORS = [
    # Didomi (apec_fr)
    "#didomi-notice-agree-button",
    # Axeptio (wttj) — "OK for me" / "Accept all" button (appears async after page load)
    "#axeptio_btn_acceptAll",
    ".axeptio_btn_acceptAll",
    "[data-qa='cookie-btn-acceptAll']",
    # CybotCookiebot (manfred)
    "#CybotCookiebotDialogBodyLevelButtonLevelOptinAllowAll",
    "#CybotCookiebotDialogBodyButtonAccept",
    # OneTrust (common)
    "#onetrust-accept-btn-handler",
    ".onetrust-accept-btn-handler",
    # Generic patterns (last resort)
    "button[id*='accept-all']",
    "button[class*='accept-all']",
    "button[class*='acceptAll']",
]

_CONSENT_WAIT_MS = 5000  # max wait for any consent button to appear


class BrowserNotAvailableError(Exception):
    pass


def fetch_rendered(url: str, wait_for: str = None, timeout: int = 15000,
                   dismiss_consent: bool = True,
                   wait_until: str = "networkidle") -> str:
    """Return fully rendered HTML for url.

    Args:
        url: page to fetch
        wait_for: CSS selector to wait for before returning (optional)
        timeout: milliseconds to wait for navigation / selector (default 15000)
        dismiss_consent: try to click common GDPR consent buttons (default True)
        wait_until: Playwright navigation event to wait for — "networkidle" (default),
            "domcontentloaded", "load", or "commit". Use "domcontentloaded" for SPAs
            that keep background connections open and never reach networkidle.

    Raises:
        BrowserNotAvailableError: if playwright is not installed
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
                ),
                viewport={"width": 1280, "height": 800},
            )
            page = context.new_page()
            page.goto(url, wait_until=wait_until, timeout=timeout)

            if dismiss_consent:
                # One wait for any known consent button (they load async after the page) — at most
                # _CONSENT_WAIT_MS in total, not per selector, so a site without a banner costs 5 s.
                try:
                    page.wait_for_selector(", ".join(_CONSENT_SELECTORS), timeout=_CONSENT_WAIT_MS)
                    # JavaScript click on the first selector present, to bypass viewport constraints
                    page.evaluate(
                        "sels => { for (const s of sels) { const el = document.querySelector(s);"
                        " if (el) { el.click(); return; } } }",
                        _CONSENT_SELECTORS,
                    )
                    try:
                        page.wait_for_load_state("networkidle", timeout=8000)
                    except PWTimeout:
                        pass
                except PWTimeout:
                    pass

            if wait_for:
                try:
                    page.wait_for_selector(wait_for, timeout=timeout)
                except PWTimeout:
                    pass

            return page.content()
        finally:
            browser.close()
