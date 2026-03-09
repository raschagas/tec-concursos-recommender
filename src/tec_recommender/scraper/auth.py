"""TEC Concursos authentication — login and session management."""

from __future__ import annotations

import logging
import time
from pathlib import Path

from tec_recommender.config import Config
from tec_recommender.scraper.browser import BrowserHarness, CaptchaError
from tec_recommender.scraper.selectors import (
    DASHBOARD_URL,
    LOGIN_URL,
    SEL_EMAIL_INPUT,
    SEL_LOGGED_IN_INDICATOR,
    SEL_LOGIN_SUBMIT,
    SEL_PASSWORD_INPUT,
)

logger = logging.getLogger(__name__)

COOKIES_PATH = Path("data/tec_cookies.json")


def _is_logged_in(harness: BrowserHarness) -> bool:
    """Check if the current page shows logged-in indicators."""
    try:
        return harness.page.locator(SEL_LOGGED_IN_INDICATOR).count() > 0
    except Exception:
        return False


def get_authenticated_harness(config: Config) -> BrowserHarness:
    """
    Create a BrowserHarness and authenticate with TEC.

    Tries cookie reuse first; falls back to full login.
    Returns the harness (caller must close via __exit__).
    """
    harness = BrowserHarness(
        headless=config.headless,
        cookies_path=COOKIES_PATH,
    )
    harness.__enter__()

    try:
        # Try cookie-based session
        harness.goto(DASHBOARD_URL)
        harness.wait_idle()

        if _is_logged_in(harness):
            logger.info("Session restored via cookies")
            return harness

        # Cookies stale — do full login
        logger.info("Cookies expired, performing fresh login")
        _do_login(harness, config)
        return harness
    except Exception:
        harness.__exit__(None, None, None)
        raise


def _do_login(harness: BrowserHarness, config: Config) -> None:
    """Perform the full email/password login flow."""
    harness.goto(LOGIN_URL)
    harness.wait_idle()

    # Fill email
    harness.type_slow(SEL_EMAIL_INPUT, config.tec_email)
    harness.page.press(SEL_EMAIL_INPUT, "Tab")

    # Fill password
    harness.type_slow(SEL_PASSWORD_INPUT, config.tec_password)
    harness.page.press(SEL_PASSWORD_INPUT, "Tab")

    # Check for CAPTCHA before submit
    time.sleep(1)
    if harness.is_captcha_present():
        logger.error("CAPTCHA detected during login — cannot proceed in headless mode")
        harness.screenshot(Path("data/debug/captcha-detected.png"))
        raise CaptchaError(
            "CAPTCHA detected on TEC login page. "
            "Try running with HEADLESS=false to solve manually, "
            "or wait and retry later."
        )

    # Submit
    submit = harness.page.locator(SEL_LOGIN_SUBMIT).first
    try:
        submit.wait_for(state="visible", timeout=10_000)
        submit.click()
    except Exception:
        harness.page.locator(SEL_PASSWORD_INPUT).press("Enter")

    harness.wait_idle(timeout=30_000)

    # Debug screenshot
    harness.screenshot(Path("data/debug/post-login.png"))

    # Verify login succeeded
    if not _is_logged_in(harness):
        logger.error("Login failed — no logged-in indicators found")
        raise RuntimeError(
            "TEC login failed. Check credentials or selectors. "
            "Debug screenshot saved to data/debug/post-login.png"
        )

    logger.info("Login successful")
