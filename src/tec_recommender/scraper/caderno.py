"""Create cadernos de questoes on TEC Concursos via form automation."""

from __future__ import annotations

import logging
import time
from pathlib import Path

from tec_recommender.config import Config
from tec_recommender.models import CadernoParams
from tec_recommender.scraper.auth import get_authenticated_harness
from tec_recommender.scraper.browser import BrowserHarness
from tec_recommender.scraper.selectors import (
    CADERNO_CREATE_URL,
    SEL_DIFFICULTY_CHECKBOX,
    SEL_EXCLUDE_ANSWERED,
    SEL_GENERATE_BTN,
    SEL_ORGANIZATION_SELECT,
    SEL_SUBJECT_CHECKBOX,
)

logger = logging.getLogger(__name__)

NAV_DELAY = 2.0


def create_caderno(config: Config, params: CadernoParams) -> dict:
    """
    Create a caderno on TEC using Playwright form automation.

    Returns dict with 'tec_url' and 'tec_caderno_id' if successful,
    or 'error' key if failed.
    """
    harness = get_authenticated_harness(config)
    try:
        return _create_with_harness(harness, params)
    finally:
        harness.__exit__(None, None, None)


def _create_with_harness(harness: BrowserHarness, params: CadernoParams) -> dict:
    """Navigate to caderno creation and fill the form."""
    harness.goto(CADERNO_CREATE_URL)
    harness.wait_idle()
    time.sleep(NAV_DELAY)

    harness.screenshot(Path("data/debug/caderno-create-page.png"))

    try:
        for subj in params.subjects:
            _select_subject(harness, subj.id, subj.qty)
            time.sleep(0.5)

        _set_difficulty(harness, params.difficulty_min, params.difficulty_max)
        _set_organization(harness, params.organization)

        if params.exclude_answered:
            _toggle_exclude_answered(harness)

        harness.screenshot(Path("data/debug/caderno-form-filled.png"))

        generate_btn = harness.page.locator(SEL_GENERATE_BTN).first
        generate_btn.wait_for(state="visible", timeout=10_000)
        generate_btn.click()

        harness.wait_idle(timeout=30_000)
        time.sleep(NAV_DELAY)

        harness.screenshot(Path("data/debug/caderno-created.png"))

        current_url = harness.page.url
        logger.info("Caderno created, URL: %s", current_url)

        tec_id = None
        if "/cadernos/" in current_url:
            parts = current_url.split("/cadernos/")
            if len(parts) > 1:
                tec_id = parts[1].split("/")[0].split("?")[0]

        return {
            "tec_url": current_url,
            "tec_caderno_id": tec_id,
        }

    except Exception as exc:
        logger.exception("Failed to create caderno")
        harness.screenshot(Path("data/debug/caderno-error.png"))
        return {"error": str(exc)}


def _select_subject(harness: BrowserHarness, subject_id: str, qty: int) -> None:
    checkboxes = harness.page.locator(SEL_SUBJECT_CHECKBOX).all()
    for cb in checkboxes:
        try:
            parent = cb.locator("..")
            text = parent.text_content().lower()
            if subject_id.replace("-", " ") in text or subject_id in text:
                if not cb.is_checked():
                    cb.check()
                logger.info("Selected subject: %s", subject_id)
                return
        except Exception:
            continue
    logger.warning("Subject checkbox not found: %s", subject_id)


def _set_difficulty(harness: BrowserHarness, min_d: int, max_d: int) -> None:
    checkboxes = harness.page.locator(SEL_DIFFICULTY_CHECKBOX).all()
    for i, cb in enumerate(checkboxes):
        level = i + 1
        try:
            if min_d <= level <= max_d:
                if not cb.is_checked():
                    cb.check()
            else:
                if cb.is_checked():
                    cb.uncheck()
        except Exception:
            continue


def _set_organization(harness: BrowserHarness, method: str) -> None:
    try:
        select = harness.page.locator(SEL_ORGANIZATION_SELECT).first
        select.select_option(label=method)
    except Exception:
        try:
            select = harness.page.locator(SEL_ORGANIZATION_SELECT).first
            select.select_option(value=method)
        except Exception:
            logger.warning("Could not set organization method: %s", method)


def _toggle_exclude_answered(harness: BrowserHarness) -> None:
    try:
        cb = harness.page.locator(SEL_EXCLUDE_ANSWERED).first
        if not cb.is_checked():
            cb.check()
    except Exception:
        logger.warning("Could not toggle exclude-answered checkbox")
