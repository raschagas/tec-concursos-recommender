"""Pydantic models for API request/response and internal data."""

from __future__ import annotations

from pydantic import BaseModel, Field


# --- Progress models ---


class TopicProgress(BaseModel):
    id: str
    name: str
    total_questions: int = 0
    correct: int = 0
    incorrect: int = 0
    pct_correct: float = 0.0


class SubjectProgress(BaseModel):
    id: str
    name: str
    total_questions: int = 0
    correct: int = 0
    incorrect: int = 0
    pct_correct: float = 0.0
    edital_weight: float = 0.0
    weakness_score: float = 0.0
    topics: list[TopicProgress] = Field(default_factory=list)


class ProgressSummary(BaseModel):
    scraped_at: str | None = None
    total_questions: int = 0
    overall_pct_correct: float = 0.0
    subjects: list[SubjectProgress] = Field(default_factory=list)


# --- Recommendation models ---


class CadernoSubjectParam(BaseModel):
    id: str
    topics: list[str] | None = None
    qty: int = 20


class CadernoParams(BaseModel):
    subjects: list[CadernoSubjectParam] = Field(default_factory=list)
    difficulty_min: int = 1
    difficulty_max: int = 5
    organization: str = "materia-dificuldade"
    exclude_answered: bool = True
    total_questions: int = 50


class Recommendation(BaseModel):
    id: str
    created_at: str
    analysis: str = ""
    caderno_params: CadernoParams = Field(default_factory=CadernoParams)
    accepted: bool = False
    caderno_id: str | None = None


# --- Caderno models ---


class Caderno(BaseModel):
    id: str
    tec_caderno_id: str | None = None
    tec_url: str | None = None
    source: str = "recommended"  # "recommended" | "manual"
    parameters: CadernoParams = Field(default_factory=CadernoParams)
    status: str = "pending"  # "pending" | "created" | "error" | "completed"
    created_at: str = ""
    completed_at: str | None = None


# --- API request/response ---


class HealthResponse(BaseModel):
    status: str = "ok"
    last_scrape_at: str | None = None


class ScrapeResponse(BaseModel):
    job_id: str
    status: str = "started"


class ConfigItem(BaseModel):
    key: str
    value: str


class ConfigResponse(BaseModel):
    items: list[ConfigItem] = Field(default_factory=list)


class CreateCadernoRequest(BaseModel):
    params: CadernoParams
