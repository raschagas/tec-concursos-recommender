"""Playwright browser harness for TEC Concursos scraping."""

from __future__ import annotations

import json
import logging
import os
import stat
import time
from pathlib import Path

from tenacity import retry, stop_after_attempt, wait_fixed

logger = logging.getLogger(__name__)


class CaptchaError(Exception):
    """Raised when a CAPTCHA is detected in headless mode."""


class BrowserHarness:
    """Context manager wrapping a Playwright Chromium session with cookie persistence."""

    def __init__(
        self,
        headless: bool = True,
        slow_mo: int = 0,
        cookies_path: Path | None = None,
    ) -> None:
        self.headless = headless
        self.slow_mo = slow_mo
        self.cookies_path = cookies_path
        self._pw = None
        self._browser = None
        self._context = None
        self._page = None

    def __enter__(self) -> BrowserHarness:
        from playwright.sync_api import sync_playwright

        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(
            headless=self.headless,
            slow_mo=self.slow_mo,
        )
        self._context = self._browser.new_context(
            user_agent=(
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36"
            ),
            accept_downloads=True,
        )
        self._page = self._context.new_page()

        # Restore cookies if available
        if self.cookies_path and self.cookies_path.exists():
            try:
                cookies = json.loads(self.cookies_path.read_text(encoding="utf-8"))
                self._context.add_cookies(cookies)
                logger.info("Restored %d cookies from %s", len(cookies), self.cookies_path.name)
            except Exception:
                logger.warning("Failed to restore cookies, starting fresh")

        logger.info("Browser launched (headless=%s)", self.headless)
        return self

    def __exit__(self, *_) -> None:
        # Save cookies before closing
        if self.cookies_path and self._context:
            try:
                cookies = self._context.cookies()
                self.cookies_path.parent.mkdir(parents=True, exist_ok=True)
                self.cookies_path.write_text(
                    json.dumps(cookies, indent=2), encoding="utf-8"
                )
                # Restrict cookie file to owner only
                try:
                    os.chmod(self.cookies_path, stat.S_IRUSR | stat.S_IWUSR)
                except OSError:
                    pass
                logger.info("Saved %d cookies to %s", len(cookies), self.cookies_path.name)
            except Exception:
                logger.warning("Failed to save cookies")

        try:
            if self._browser:
                self._browser.close()
            if self._pw:
                self._pw.stop()
        except Exception:
            pass
        logger.info("Browser closed")

    @property
    def page(self):
        if self._page is None:
            raise RuntimeError("BrowserHarness not entered. Use as context manager.")
        return self._page

    @property
    def context(self):
        if self._context is None:
            raise RuntimeError("BrowserHarness not entered.")
        return self._context

    def goto(self, url: str, timeout: int = 30_000) -> None:
        """Navigate to URL with retry."""
        @retry(stop=stop_after_attempt(3), wait=wait_fixed(5))
        def _goto() -> None:
            logger.info("goto %s", url)
            self.page.goto(url, timeout=timeout, wait_until="domcontentloaded")
        _goto()

    def wait_idle(self, timeout: int = 15_000) -> None:
        """Wait for network idle state."""
        try:
            self.page.wait_for_load_state("networkidle", timeout=timeout)
        except Exception:
            logger.debug("networkidle timeout, continuing")

    def screenshot(self, path: Path) -> None:
        """Save a debug screenshot."""
        path.parent.mkdir(parents=True, exist_ok=True)
        self.page.screenshot(path=str(path), full_page=True)
        logger.info("Screenshot saved: %s", path.name)

    def is_captcha_present(self) -> bool:
        """Heuristic check for CAPTCHA indicators."""
        selectors = [
            "iframe[src*='recaptcha']",
            "iframe[src*='hcaptcha']",
            ".g-recaptcha",
            ".h-captcha",
            "#captcha",
            "[class*='captcha']",
        ]
        for sel in selectors:
            try:
                if self.page.locator(sel).count() > 0:
                    return True
            except Exception:
                continue
        try:
            title = self.page.title().lower()
            if "captcha" in title or "robot" in title:
                return True
        except Exception:
            pass
        return False

    def type_slow(self, selector: str, text: str, delay: int = 50) -> None:
        """Type text slowly into a field to avoid bot detection."""
        locator = self.page.locator(selector)
        locator.click()
        locator.type(text, delay=delay)
