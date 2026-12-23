"""Shared browser helper for NEEDS_BROWSER plugins."""

_CONSENT_SELECTORS = [
    # Didomi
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


class BrowserNotAvailableError(Exception):
    pass


def fetch_rendered(url: str, waits: dict, wait_for: str = None, timeout: float = None,
                   dismiss_consent: bool = True,
                   wait_until: str = "networkidle") -> str:
    """Return fully rendered HTML for url.

    Args:
        url: page to fetch
        waits: the `waits` of config/settings.yaml
        wait_for: CSS selector to wait for before returning (optional)
        timeout: milliseconds to wait for navigation / selector (default: waits.browser_render_seconds)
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

    if timeout is None:
        timeout = waits["browser_render_seconds"] * 1000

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
                # One wait for any known consent button (they load async after the page), in
                # total, not per selector.
                try:
                    page.wait_for_selector(", ".join(_CONSENT_SELECTORS),
                                           timeout=waits["browser_consent_seconds"] * 1000)
                    # JavaScript click on the first selector present, to bypass viewport constraints
                    page.evaluate(
                        "sels => { for (const s of sels) { const el = document.querySelector(s);"
                        " if (el) { el.click(); return; } } }",
                        _CONSENT_SELECTORS,
                    )
                    try:
                        page.wait_for_load_state("networkidle", timeout=waits["browser_settle_seconds"] * 1000)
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
