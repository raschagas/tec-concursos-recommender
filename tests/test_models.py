"""Tests for Pydantic model validation."""

from tec_recommender.models import (
    Caderno,
    CadernoParams,
    CadernoSubjectParam,
    HealthResponse,
    ProgressSummary,
    SubjectProgress,
)


def test_caderno_params_defaults():
    p = CadernoParams()
    assert p.total_questions == 50
    assert p.difficulty_min == 1
    assert p.difficulty_max == 5
    assert p.exclude_answered is True


def test_caderno_params_with_subjects():
    p = CadernoParams(
        subjects=[
            CadernoSubjectParam(id="math", qty=30),
            CadernoSubjectParam(id="port", topics=["gramatica"], qty=20),
        ],
        difficulty_min=3,
        difficulty_max=5,
    )
    assert len(p.subjects) == 2
    assert p.subjects[1].topics == ["gramatica"]


def test_caderno_params_json_roundtrip():
    p = CadernoParams(total_questions=42, difficulty_min=2)
    json_str = p.model_dump_json()
    p2 = CadernoParams.model_validate_json(json_str)
    assert p2.total_questions == 42
    assert p2.difficulty_min == 2


def test_subject_progress():
    s = SubjectProgress(
        id="math",
        name="Matematica",
        total_questions=100,
        correct=70,
        incorrect=30,
        pct_correct=70.0,
    )
    assert s.weakness_score == 0.0


def test_progress_summary():
    ps = ProgressSummary(
        total_questions=500,
        overall_pct_correct=65.5,
        subjects=[
            SubjectProgress(id="a", name="A", total_questions=200, correct=150, incorrect=50, pct_correct=75.0),
        ],
    )
    assert len(ps.subjects) == 1


def test_health_response():
    h = HealthResponse()
    assert h.status == "ok"
    assert h.last_scrape_at is None


def test_caderno():
    c = Caderno(id="test", parameters=CadernoParams(), created_at="2026-01-01")
    assert c.status == "pending"
    assert c.source == "recommended"
