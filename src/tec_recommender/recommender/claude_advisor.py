"""Claude CLI integration for intelligent caderno recommendations."""

from __future__ import annotations

import json
import logging
import os
import re
import subprocess

from tec_recommender.config import Config
from tec_recommender.models import CadernoParams, SubjectProgress

logger = logging.getLogger(__name__)

PROMPT_TEMPLATE = """You are a concurso exam preparation advisor for "Camara dos Deputados - Analista Legislativo - Registro e Redacao".

Given the student's current progress data and weakness analysis, recommend optimal caderno de questoes parameters.

## Progress Data
{progress_json}

## Weakness Scores (0=strong, 1=weak)
{scores_json}

## Available Parameters
- subjects: list of subject objects with id, topics (optional), and qty (questions)
- difficulty_min/max: 1 (muito facil) to 5 (muito dificil)
- organization: "materia-dificuldade" | "materia-data" | "relevancia"
- exclude_answered: boolean
- total_questions: 40-60 recommended

## Instructions
1. Analyze which subjects/topics need the most attention
2. Consider edital weights (higher = more important for the exam)
3. Suggest a difficulty range that challenges but does not overwhelm
4. Return ONLY valid JSON matching this schema (no markdown fences, no extra text):

{{"analysis": "2-3 sentence explanation in Portuguese", "subjects": [{{"id": "subject-slug", "topics": null, "qty": 20}}], "difficulty_min": 3, "difficulty_max": 5, "organization": "materia-dificuldade", "exclude_answered": true, "total_questions": 50}}"""


def get_claude_recommendation(
    config: Config,
    progress: list[SubjectProgress],
    scores: dict[str, float],
) -> tuple[CadernoParams, str]:
    """
    Call Claude CLI to get caderno recommendations.

    Returns (CadernoParams, raw_analysis_text).
    Raises RuntimeError if Claude CLI fails.
    """
    progress_data = [s.model_dump() for s in progress]
    prompt = PROMPT_TEMPLATE.format(
        progress_json=json.dumps(progress_data, indent=2, ensure_ascii=False),
        scores_json=json.dumps(scores, indent=2),
    )

    # Exclude CLAUDECODE env var to avoid nested-call blocking
    env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}

    logger.info("Calling Claude CLI for recommendation...")
    try:
        result = subprocess.run(
            [config.claude_path, "--print", "-p", prompt],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
            env=env,
        )
    except FileNotFoundError:
        raise RuntimeError(
            f"Claude CLI not found at '{config.claude_path}'. "
            "Install it or set CLAUDE_PATH in .env"
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError("Claude CLI timed out after 120 seconds")

    if result.returncode != 0:
        logger.error("Claude CLI stderr: %s", result.stderr[:500])
        raise RuntimeError(f"Claude CLI failed (exit {result.returncode}): {result.stderr[:200]}")

    response_text = result.stdout.strip()
    logger.info("Claude response length: %d chars", len(response_text))

    json_text = _extract_json(response_text)
    try:
        data = json.loads(json_text)
    except json.JSONDecodeError as exc:
        logger.error("Failed to parse Claude response as JSON: %s", exc)
        logger.error("Raw response: %s", response_text[:500])
        raise RuntimeError(f"Claude returned invalid JSON: {exc}")

    analysis = data.get("analysis", "")
    params = CadernoParams(
        subjects=[
            {"id": s["id"], "topics": s.get("topics"), "qty": s.get("qty", 20)}
            for s in data.get("subjects", [])
        ],
        difficulty_min=data.get("difficulty_min", 3),
        difficulty_max=data.get("difficulty_max", 5),
        organization=data.get("organization", "materia-dificuldade"),
        exclude_answered=data.get("exclude_answered", True),
        total_questions=data.get("total_questions", 50),
    )

    return params, analysis


def _extract_json(text: str) -> str:
    """Extract JSON from text that may contain markdown fences."""
    fence_match = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", text, re.DOTALL)
    if fence_match:
        return fence_match.group(1).strip()

    brace_match = re.search(r"\{.*\}", text, re.DOTALL)
    if brace_match:
        return brace_match.group(0)

    return text
