"""Tests for the weakness scoring algorithm."""

from tec_recommender.models import SubjectProgress
from tec_recommender.recommender.scorer import (
    compute_weakness_scores,
    generate_caderno_params,
)


def _make_subject(sid: str, total: int, correct: int, weight: float = 0.0) -> SubjectProgress:
    pct = (correct / total * 100) if total > 0 else 0
    return SubjectProgress(
        id=sid,
        name=sid.replace("-", " ").title(),
        total_questions=total,
        correct=correct,
        incorrect=total - correct,
        pct_correct=round(pct, 1),
        edital_weight=weight,
    )


def test_empty_subjects():
    assert compute_weakness_scores([]) == {}


def test_single_subject():
    subjects = [_make_subject("math", 100, 70)]
    scores = compute_weakness_scores(subjects)
    assert "math" in scores
    assert 0 <= scores["math"] <= 1


def test_weak_subject_scores_higher():
    subjects = [
        _make_subject("strong", 100, 90),
        _make_subject("weak", 100, 30),
    ]
    scores = compute_weakness_scores(subjects)
    assert scores["weak"] > scores["strong"]


def test_edital_weight_increases_score():
    subjects = [
        _make_subject("low-weight", 100, 70, weight=0.05),
        _make_subject("high-weight", 100, 70, weight=0.30),
    ]
    scores = compute_weakness_scores(subjects)
    assert scores["high-weight"] > scores["low-weight"]


def test_practice_gap_increases_score():
    subjects = [
        _make_subject("practiced", 200, 140),
        _make_subject("neglected", 20, 14),
    ]
    scores = compute_weakness_scores(subjects)
    assert scores["neglected"] > scores["practiced"]


def test_perfect_score_still_positive():
    subjects = [_make_subject("perfect", 100, 100)]
    scores = compute_weakness_scores(subjects)
    assert scores["perfect"] > 0


def test_generate_params_basic():
    subjects = [
        _make_subject("s1", 100, 40, weight=0.20),
        _make_subject("s2", 100, 80, weight=0.10),
        _make_subject("s3", 100, 60, weight=0.15),
    ]
    scores = compute_weakness_scores(subjects)
    params = generate_caderno_params(subjects, scores, total_questions=50)
    assert params.total_questions >= 30
    assert len(params.subjects) > 0
    assert all(sp.qty >= 10 for sp in params.subjects)


def test_generate_params_empty():
    params = generate_caderno_params([], {}, total_questions=50)
    assert params.total_questions == 50
    assert len(params.subjects) == 0


def test_difficulty_range_weak_student():
    subjects = [_make_subject("s1", 100, 30)]
    scores = compute_weakness_scores(subjects)
    params = generate_caderno_params(subjects, scores)
    assert params.difficulty_min <= 2
    assert params.difficulty_max <= 4


def test_difficulty_range_strong_student():
    subjects = [_make_subject("s1", 100, 85)]
    scores = compute_weakness_scores(subjects)
    params = generate_caderno_params(subjects, scores)
    assert params.difficulty_min >= 3
