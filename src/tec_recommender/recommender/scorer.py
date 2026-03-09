"""Deterministic weakness scoring algorithm — no LLM dependency."""

from __future__ import annotations

from tec_recommender.models import CadernoParams, CadernoSubjectParam, SubjectProgress


def compute_weakness_scores(subjects: list[SubjectProgress]) -> dict[str, float]:
    """
    Compute weakness score (0.0 = strong, 1.0 = critically weak) per subject.

    Formula:
        score = 0.40 * error_rate
              + 0.25 * edital_weight
              + 0.20 * practice_gap
              + 0.15 * difficulty_gap (placeholder — needs difficulty data)
    """
    if not subjects:
        return {}

    totals = sorted(s.total_questions for s in subjects)
    median_total = totals[len(totals) // 2] if totals else 1

    scores = {}
    for s in subjects:
        error_rate = 1 - (s.pct_correct / 100) if s.pct_correct > 0 else 1.0

        practice_gap = 1 - (s.total_questions / max(median_total, 1))
        practice_gap = max(0.0, min(1.0, practice_gap))

        difficulty_gap = 0.5  # placeholder until per-difficulty data is available

        score = (
            0.40 * error_rate
            + 0.25 * s.edital_weight
            + 0.20 * practice_gap
            + 0.15 * difficulty_gap
        )
        scores[s.id] = round(min(1.0, max(0.0, score)), 4)

    return scores


def generate_caderno_params(
    subjects: list[SubjectProgress],
    scores: dict[str, float],
    total_questions: int = 50,
    max_subjects: int = 5,
) -> CadernoParams:
    """
    Generate caderno parameters from weakness scores.

    Selects top N weakest subjects, distributes questions proportionally.
    Minimum 10 questions per subject.
    """
    if not scores:
        return CadernoParams(total_questions=total_questions)

    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    selected = ranked[:max_subjects]

    selected = [(sid, sc) for sid, sc in selected if sc >= 0.15]
    if not selected:
        selected = ranked[:3]

    total_score = sum(sc for _, sc in selected)
    if total_score == 0:
        total_score = 1

    subject_params = []
    remaining = total_questions
    for i, (sid, sc) in enumerate(selected):
        if i == len(selected) - 1:
            qty = remaining
        else:
            qty = max(10, round(total_questions * sc / total_score))
            remaining -= qty

        subject_params.append(CadernoSubjectParam(id=sid, qty=max(10, qty)))

    # Determine difficulty range based on average performance
    subject_map = {s.id: s for s in subjects}
    avg_pct = 0
    count = 0
    for sid, _ in selected:
        if sid in subject_map:
            avg_pct += subject_map[sid].pct_correct
            count += 1
    avg_pct = avg_pct / count if count > 0 else 50

    if avg_pct >= 80:
        diff_min, diff_max = 4, 5
    elif avg_pct >= 60:
        diff_min, diff_max = 3, 5
    elif avg_pct >= 40:
        diff_min, diff_max = 2, 4
    else:
        diff_min, diff_max = 1, 3

    return CadernoParams(
        subjects=subject_params,
        difficulty_min=diff_min,
        difficulty_max=diff_max,
        organization="materia-dificuldade",
        exclude_answered=True,
        total_questions=sum(sp.qty for sp in subject_params),
    )
