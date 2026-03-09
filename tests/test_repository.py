"""Tests for SQLite repository using in-memory database."""

from tec_recommender.db.repository import Repository
from tec_recommender.models import Caderno, CadernoParams


def _make_repo() -> Repository:
    return Repository(":memory:")


def test_upsert_and_get_subjects():
    repo = _make_repo()
    repo.upsert_subject("dir-const", "Direito Constitucional", 0.15)
    repo.upsert_subject("port", "Portugues", 0.20)
    subjects = repo.get_subjects()
    assert len(subjects) == 2
    assert subjects[0]["name"] == "Direito Constitucional"


def test_upsert_subject_updates():
    repo = _make_repo()
    repo.upsert_subject("dir-const", "Direito Constitucional", 0.10)
    repo.upsert_subject("dir-const", "Direito Constitucional", 0.25)
    subjects = repo.get_subjects()
    assert len(subjects) == 1
    assert subjects[0]["edital_weight"] == 0.25


def test_save_and_get_progress():
    repo = _make_repo()
    repo.upsert_subject("math", "Matematica")
    repo.save_progress("math", 100, 70, 30, 70.0)
    progress = repo.get_latest_progress()
    assert len(progress) == 1
    assert progress[0].id == "math"
    assert progress[0].pct_correct == 70.0


def test_progress_history():
    repo = _make_repo()
    repo.upsert_subject("math", "Matematica")
    repo.save_progress("math", 50, 30, 20, 60.0)
    repo.save_progress("math", 100, 70, 30, 70.0)
    history = repo.get_subject_history("math")
    assert len(history) == 2


def test_save_and_get_caderno():
    repo = _make_repo()
    params = CadernoParams(total_questions=50)
    caderno = Caderno(
        id="test-id",
        source="manual",
        parameters=params,
        created_at="2026-01-01T00:00:00Z",
    )
    repo.save_caderno(caderno)
    result = repo.get_caderno("test-id")
    assert result is not None
    assert result.source == "manual"
    assert result.parameters.total_questions == 50


def test_update_caderno():
    repo = _make_repo()
    params = CadernoParams(total_questions=50)
    caderno = Caderno(id="c1", source="manual", parameters=params, created_at="2026-01-01T00:00:00Z")
    repo.save_caderno(caderno)
    repo.update_caderno("c1", status="created", tec_url="https://example.com")
    result = repo.get_caderno("c1")
    assert result.status == "created"
    assert result.tec_url == "https://example.com"


def test_config():
    repo = _make_repo()
    repo.set_config("concurso", "Camara dos Deputados")
    assert repo.get_config("concurso") == "Camara dos Deputados"
    assert repo.get_config("missing", "default") == "default"


def test_recommendation():
    repo = _make_repo()
    params = CadernoParams(total_questions=40)
    rec_id = repo.save_recommendation(
        {"math": 0.8}, "Test analysis", params
    )
    rec = repo.get_recommendation(rec_id)
    assert rec is not None
    assert rec.caderno_params.total_questions == 40

    repo.accept_recommendation(rec_id, "caderno-123")
    rec = repo.get_recommendation(rec_id)
    assert rec.accepted is True
    assert rec.caderno_id == "caderno-123"


def test_last_scrape_time_empty():
    repo = _make_repo()
    assert repo.get_last_scrape_time() is None
