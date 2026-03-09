"""Scrape user progress/statistics from TEC Concursos."""

from __future__ import annotations

import logging
import re
import time
from pathlib import Path

from tec_recommender.config import Config
from tec_recommender.db.repository import Repository
from tec_recommender.scraper.auth import get_authenticated_harness
from tec_recommender.scraper.browser import BrowserHarness
from tec_recommender.scraper.selectors import (
    SEL_STATS_ROW,
    SEL_STATS_TABLE,
    SEL_SUBJECT_CORRECT,
    SEL_SUBJECT_INCORRECT,
    SEL_SUBJECT_NAME,
    SEL_SUBJECT_PCT,
    SEL_SUBJECT_TOTAL,
    STATS_URL,
)

logger = logging.getLogger(__name__)

NAV_DELAY = 2.0


def _slugify(text: str) -> str:
    """Convert text to a URL-friendly slug."""
    text = text.lower().strip()
    text = re.sub(r"[àáâãä]", "a", text)
    text = re.sub(r"[èéêë]", "e", text)
    text = re.sub(r"[ìíîï]", "i", text)
    text = re.sub(r"[òóôõö]", "o", text)
    text = re.sub(r"[ùúûü]", "u", text)
    text = re.sub(r"[ç]", "c", text)
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-")


def _parse_int(text: str) -> int:
    """Extract integer from text like '1.234' or '1234'."""
    cleaned = re.sub(r"[^\d]", "", text)
    return int(cleaned) if cleaned else 0


def _parse_pct(text: str) -> float:
    """Extract percentage from text like '75,3%' or '75.3%'."""
    text = text.replace(",", ".").replace("%", "").strip()
    try:
        return float(text)
    except ValueError:
        return 0.0


def scrape_progress(config: Config, repo: Repository) -> dict:
    """
    Scrape progress data from TEC statistics page and store in DB.

    Returns a summary dict with counts of subjects/topics scraped.
    """
    harness = get_authenticated_harness(config)
    try:
        return _scrape_with_harness(harness, repo)
    finally:
        harness.__exit__(None, None, None)


def _scrape_with_harness(harness: BrowserHarness, repo: Repository) -> dict:
    """Navigate to stats page, extract data, save to DB."""
    harness.goto(STATS_URL)
    harness.wait_idle()
    time.sleep(NAV_DELAY)

    harness.screenshot(Path("data/debug/stats-page.png"))

    # Try to find the statistics table
    table = harness.page.locator(SEL_STATS_TABLE).first
    try:
        table.wait_for(state="visible", timeout=15_000)
    except Exception:
        logger.warning("Stats table not found with selector '%s'", SEL_STATS_TABLE)
        tables = harness.page.locator("table").all()
        if not tables:
            logger.error("No tables found on statistics page")
            return {"subjects": 0, "error": "No stats table found"}
        logger.info("Found %d tables, using first one", len(tables))

    # Extract rows
    rows = harness.page.locator(SEL_STATS_ROW).all()
    if not rows:
        rows = harness.page.locator("table tbody tr").all()

    subjects_saved = 0
    for row in rows:
        try:
            name_el = row.locator(SEL_SUBJECT_NAME).first
            name = name_el.text_content().strip() if name_el.count() > 0 else ""
            if not name:
                continue

            sid = _slugify(name)
            total = _extract_cell(row, SEL_SUBJECT_TOTAL, "td:nth-child(2)")
            correct = _extract_cell(row, SEL_SUBJECT_CORRECT, "td:nth-child(3)")
            incorrect = _extract_cell(row, SEL_SUBJECT_INCORRECT, "td:nth-child(4)")
            pct = _extract_pct_cell(row, SEL_SUBJECT_PCT, "td:nth-child(5)")

            repo.upsert_subject(sid, name)
            repo.save_progress(
                subject_id=sid,
                total=total,
                correct=correct,
                incorrect=incorrect,
                pct_correct=pct,
            )
            subjects_saved += 1
            logger.info("Saved progress: %s (%d/%d = %.1f%%)", name, correct, total, pct)
        except Exception as exc:
            logger.warning("Failed to parse row: %s", exc)
            continue

    logger.info("Scraped %d subjects", subjects_saved)
    return {"subjects": subjects_saved}


def _extract_cell(row, primary_sel: str, fallback_sel: str) -> int:
    for sel in (primary_sel, fallback_sel):
        try:
            el = row.locator(sel).first
            if el.count() > 0:
                text = el.text_content().strip()
                if text:
                    return _parse_int(text)
        except Exception:
            continue
    return 0


def _extract_pct_cell(row, primary_sel: str, fallback_sel: str) -> float:
    for sel in (primary_sel, fallback_sel):
        try:
            el = row.locator(sel).first
            if el.count() > 0:
                text = el.text_content().strip()
                if text:
                    return _parse_pct(text)
        except Exception:
            continue
    return 0.0
