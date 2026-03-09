"""FastAPI application with all endpoints."""

from __future__ import annotations

import logging
import os
import time
import uuid
from collections import OrderedDict
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from threading import Lock, Thread

from fastapi import Depends, FastAPI, HTTPException, Security
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import APIKeyHeader

from tec_recommender.config import Config
from tec_recommender.db.repository import Repository
from tec_recommender.models import (
    Caderno,
    CadernoParams,
    ConfigItem,
    ConfigResponse,
    CreateCadernoRequest,
    HealthResponse,
    ProgressSummary,
    Recommendation,
    ScrapeResponse,
)
from tec_recommender.recommender.claude_advisor import get_claude_recommendation
from tec_recommender.recommender.scorer import (
    compute_weakness_scores,
    generate_caderno_params,
)
from tec_recommender.scheduler.jobs import start_scheduler, stop_scheduler
from tec_recommender.scraper.caderno import create_caderno
from tec_recommender.scraper.progress import scrape_progress

logger = logging.getLogger(__name__)

config = Config.load()
repo = Repository(config.database_path)

# --- API Key auth ---

_API_KEY = os.environ.get("API_KEY", "").strip()
_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def verify_api_key(key: str | None = Security(_api_key_header)):
    """Validate API key if one is configured. No-op when API_KEY is unset (dev mode)."""
    if _API_KEY and key != _API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


# --- Scrape job tracking (bounded LRU) ---

_MAX_SCRAPE_JOBS = 100
_scrape_jobs: OrderedDict[str, str] = OrderedDict()
_scrape_lock = Lock()
_scrape_running = False


def _track_job(job_id: str, status: str) -> None:
    with _scrape_lock:
        _scrape_jobs[job_id] = status
        while len(_scrape_jobs) > _MAX_SCRAPE_JOBS:
            _scrape_jobs.popitem(last=False)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Start scheduler on startup, stop on shutdown."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    start_scheduler(config, repo)
    yield
    stop_scheduler()


app = FastAPI(
    title="TEC Concursos Recommender",
    version="0.1.0",
    lifespan=lifespan,
    dependencies=[Depends(verify_api_key)],
)

_cors_origins = [
    o.strip()
    for o in os.environ.get("CORS_ORIGINS", "http://localhost:3000").split(",")
    if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["X-API-Key", "Content-Type"],
)


# --- Health ---


@app.get("/api/v1/health", response_model=HealthResponse)
def health():
    last = repo.get_last_scrape_time()
    return HealthResponse(status="ok", last_scrape_at=last)


# --- Scraping ---


@app.post("/api/v1/scrape", response_model=ScrapeResponse)
def trigger_scrape():
    """Trigger an immediate progress scrape in a background thread."""
    global _scrape_running
    with _scrape_lock:
        if _scrape_running:
            raise HTTPException(409, "A scrape is already running")
        _scrape_running = True

    job_id = str(uuid.uuid4())
    _track_job(job_id, "running")

    def _run():
        global _scrape_running
        try:
            scrape_progress(config, repo)
            _track_job(job_id, "completed")
        except Exception as exc:
            logger.exception("Scrape job %s failed", job_id)
            _track_job(job_id, f"error: {exc}")
        finally:
            with _scrape_lock:
                _scrape_running = False

    Thread(target=_run, daemon=True).start()
    return ScrapeResponse(job_id=job_id, status="started")


@app.get("/api/v1/scrape/{job_id}")
def scrape_status(job_id: str):
    status = _scrape_jobs.get(job_id)
    if status is None:
        raise HTTPException(404, "Job not found")
    return {"job_id": job_id, "status": status}


# --- Progress ---


@app.get("/api/v1/progress", response_model=ProgressSummary)
def get_progress():
    subjects = repo.get_latest_progress()
    scores = compute_weakness_scores(subjects)
    for s in subjects:
        s.weakness_score = scores.get(s.id, 0)

    total_q = sum(s.total_questions for s in subjects)
    total_c = sum(s.correct for s in subjects)
    overall_pct = (total_c / total_q * 100) if total_q > 0 else 0

    return ProgressSummary(
        scraped_at=repo.get_last_scrape_time(),
        total_questions=total_q,
        overall_pct_correct=round(overall_pct, 1),
        subjects=subjects,
    )


@app.get("/api/v1/progress/summary")
def get_progress_summary():
    """Dashboard summary: total questions, overall %, weakest 5 subjects."""
    subjects = repo.get_latest_progress()
    scores = compute_weakness_scores(subjects)
    for s in subjects:
        s.weakness_score = scores.get(s.id, 0)

    subjects.sort(key=lambda s: s.weakness_score, reverse=True)

    total_q = sum(s.total_questions for s in subjects)
    total_c = sum(s.correct for s in subjects)
    overall_pct = (total_c / total_q * 100) if total_q > 0 else 0

    return {
        "scraped_at": repo.get_last_scrape_time(),
        "total_questions": total_q,
        "overall_pct_correct": round(overall_pct, 1),
        "total_subjects": len(subjects),
        "weakest_subjects": subjects[:5],
    }


@app.get("/api/v1/progress/{subject_id}")
def get_subject_history(subject_id: str, limit: int = 30):
    history = repo.get_subject_history(subject_id, limit)
    if not history:
        raise HTTPException(404, "Subject not found or no data")
    return {"subject_id": subject_id, "history": history}


@app.get("/api/v1/progress/{subject_id}/topics")
def get_subject_topics(subject_id: str):
    topics = repo.get_topic_progress(subject_id)
    return {"subject_id": subject_id, "topics": topics}


# --- Recommendations ---


@app.get("/api/v1/recommend")
def get_recommendation(use_llm: bool = True):
    """Generate a caderno recommendation based on current progress."""
    subjects = repo.get_latest_progress()
    if not subjects:
        raise HTTPException(400, "No progress data. Run a scrape first.")

    scores = compute_weakness_scores(subjects)

    if use_llm:
        try:
            params, analysis = get_claude_recommendation(config, subjects, scores)
        except RuntimeError as exc:
            logger.warning("Claude CLI failed, falling back to scorer: %s", exc)
            params = generate_caderno_params(subjects, scores)
            analysis = f"(LLM unavailable: {exc}) Deterministic recommendation based on weakness scores."
    else:
        params = generate_caderno_params(subjects, scores)
        analysis = "Deterministic recommendation based on weakness scores."

    rec_id = repo.save_recommendation(scores, analysis, params)

    return Recommendation(
        id=rec_id,
        created_at=datetime.now(timezone.utc).isoformat(),
        analysis=analysis,
        caderno_params=params,
    )


@app.post("/api/v1/recommend/{rec_id}/accept")
def accept_recommendation(rec_id: str):
    """Accept a recommendation and create the caderno on TEC."""
    rec = repo.get_recommendation(rec_id)
    if not rec:
        raise HTTPException(404, "Recommendation not found")

    caderno_id = str(uuid.uuid4())
    caderno = Caderno(
        id=caderno_id,
        source="recommended",
        parameters=rec.caderno_params,
        created_at=datetime.now(timezone.utc).isoformat(),
    )

    result = create_caderno(config, rec.caderno_params)

    if "error" in result:
        caderno.status = "error"
        repo.save_caderno(caderno)
        raise HTTPException(500, f"Failed to create caderno: {result['error']}")

    caderno.tec_url = result.get("tec_url")
    caderno.tec_caderno_id = result.get("tec_caderno_id")
    caderno.status = "created"
    repo.save_caderno(caderno)
    repo.accept_recommendation(rec_id, caderno_id)

    return caderno


# --- Cadernos ---


@app.get("/api/v1/cadernos")
def list_cadernos(limit: int = 50):
    return {"cadernos": repo.get_cadernos(limit)}


@app.post("/api/v1/cadernos")
def create_caderno_manual(req: CreateCadernoRequest):
    """Create a caderno with explicit parameters (bypass recommender)."""
    caderno_id = str(uuid.uuid4())
    caderno = Caderno(
        id=caderno_id,
        source="manual",
        parameters=req.params,
        created_at=datetime.now(timezone.utc).isoformat(),
    )

    result = create_caderno(config, req.params)

    if "error" in result:
        caderno.status = "error"
        repo.save_caderno(caderno)
        raise HTTPException(500, f"Failed to create caderno: {result['error']}")

    caderno.tec_url = result.get("tec_url")
    caderno.tec_caderno_id = result.get("tec_caderno_id")
    caderno.status = "created"
    repo.save_caderno(caderno)
    return caderno


@app.get("/api/v1/cadernos/{caderno_id}")
def get_caderno_detail(caderno_id: str):
    caderno = repo.get_caderno(caderno_id)
    if not caderno:
        raise HTTPException(404, "Caderno not found")
    return caderno


# --- Config ---


@app.get("/api/v1/config", response_model=ConfigResponse)
def get_config():
    items = repo.get_all_config()
    return ConfigResponse(items=[ConfigItem(key=k, value=v) for k, v in items.items()])


@app.put("/api/v1/config")
def update_config(items: list[ConfigItem]):
    for item in items:
        repo.set_config(item.key, item.value)
    return {"status": "updated", "count": len(items)}
