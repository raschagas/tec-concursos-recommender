"""APScheduler job definitions for periodic scraping."""

from __future__ import annotations

import logging

from apscheduler.schedulers.background import BackgroundScheduler

from tec_recommender.config import Config
from tec_recommender.db.repository import Repository
from tec_recommender.scraper.progress import scrape_progress

logger = logging.getLogger(__name__)

_scheduler: BackgroundScheduler | None = None


def start_scheduler(config: Config, repo: Repository) -> BackgroundScheduler:
    """Start the background scheduler for periodic progress scraping."""
    global _scheduler

    if _scheduler and _scheduler.running:
        logger.info("Scheduler already running")
        return _scheduler

    _scheduler = BackgroundScheduler()

    _scheduler.add_job(
        func=_scrape_job,
        trigger="interval",
        hours=config.scrape_interval_hours,
        id="progress_scrape",
        name="Scrape TEC progress",
        kwargs={"config": config, "repo": repo},
        replace_existing=True,
    )

    _scheduler.start()
    logger.info(
        "Scheduler started: scraping every %d hours", config.scrape_interval_hours
    )
    return _scheduler


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped")
    _scheduler = None


def _scrape_job(config: Config, repo: Repository) -> None:
    """Scheduled job wrapper for progress scraping."""
    try:
        logger.info("Scheduled scrape starting...")
        result = scrape_progress(config, repo)
        logger.info("Scheduled scrape complete: %s", result)
    except Exception:
        logger.exception("Scheduled scrape failed")
