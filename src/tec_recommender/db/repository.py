"""SQLite CRUD operations."""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from tec_recommender.db.migrations import run_migrations
from tec_recommender.models import (
    Caderno,
    CadernoParams,
    Recommendation,
    SubjectProgress,
    TopicProgress,
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _uuid() -> str:
    return str(uuid.uuid4())


class Repository:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = str(db_path)
        self._persistent_conn: sqlite3.Connection | None = None
        if self.db_path == ":memory:":
            # Keep a single connection alive for in-memory databases
            self._persistent_conn = sqlite3.connect(":memory:")
            self._persistent_conn.row_factory = sqlite3.Row
            from tec_recommender.db.migrations import SCHEMA_SQL
            self._persistent_conn.executescript(SCHEMA_SQL)
            self._persistent_conn.commit()
        else:
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
            run_migrations(self.db_path)

    @contextmanager
    def _connect(self):
        if self._persistent_conn:
            yield self._persistent_conn
            self._persistent_conn.commit()
        else:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            try:
                yield conn
                conn.commit()
            finally:
                conn.close()

    # --- Subjects ---

    def upsert_subject(self, sid: str, name: str, edital_weight: float = 0) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO subjects (id, name, edital_weight) VALUES (?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET name=excluded.name, edital_weight=excluded.edital_weight",
                (sid, name, edital_weight),
            )

    def get_subjects(self) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM subjects ORDER BY name").fetchall()
            return [dict(r) for r in rows]

    # --- Topics ---

    def upsert_topic(self, tid: str, subject_id: str, name: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO topics (id, subject_id, name) VALUES (?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET name=excluded.name, subject_id=excluded.subject_id",
                (tid, subject_id, name),
            )

    def get_topics(self, subject_id: str) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM topics WHERE subject_id = ? ORDER BY name",
                (subject_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    # --- Progress Snapshots ---

    def save_progress(
        self,
        subject_id: str,
        total: int,
        correct: int,
        incorrect: int,
        pct_correct: float,
        topic_id: str | None = None,
        difficulty_dist: dict | None = None,
    ) -> str:
        pid = _uuid()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO progress_snapshots "
                "(id, subject_id, topic_id, total_questions, correct, incorrect, pct_correct, difficulty_dist) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    pid,
                    subject_id,
                    topic_id,
                    total,
                    correct,
                    incorrect,
                    pct_correct,
                    json.dumps(difficulty_dist) if difficulty_dist else None,
                ),
            )
        return pid

    def get_latest_progress(self) -> list[SubjectProgress]:
        """Get the most recent progress snapshot per subject."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT ps.*, s.name as subject_name, s.edital_weight
                FROM progress_snapshots ps
                JOIN subjects s ON s.id = ps.subject_id
                WHERE ps.topic_id IS NULL
                AND ps.scraped_at = (
                    SELECT MAX(ps2.scraped_at)
                    FROM progress_snapshots ps2
                    WHERE ps2.subject_id = ps.subject_id AND ps2.topic_id IS NULL
                )
                ORDER BY s.name
                """
            ).fetchall()
            return [
                SubjectProgress(
                    id=r["subject_id"],
                    name=r["subject_name"],
                    total_questions=r["total_questions"],
                    correct=r["correct"],
                    incorrect=r["incorrect"],
                    pct_correct=r["pct_correct"],
                    edital_weight=r["edital_weight"],
                )
                for r in rows
            ]

    def get_subject_history(self, subject_id: str, limit: int = 30) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM progress_snapshots "
                "WHERE subject_id = ? AND topic_id IS NULL "
                "ORDER BY scraped_at DESC LIMIT ?",
                (subject_id, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_topic_progress(self, subject_id: str) -> list[TopicProgress]:
        """Get latest progress per topic within a subject."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT ps.*, t.name as topic_name
                FROM progress_snapshots ps
                JOIN topics t ON t.id = ps.topic_id
                WHERE ps.subject_id = ?
                AND ps.topic_id IS NOT NULL
                AND ps.scraped_at = (
                    SELECT MAX(ps2.scraped_at)
                    FROM progress_snapshots ps2
                    WHERE ps2.topic_id = ps.topic_id
                )
                ORDER BY t.name
                """,
                (subject_id,),
            ).fetchall()
            return [
                TopicProgress(
                    id=r["topic_id"],
                    name=r["topic_name"],
                    total_questions=r["total_questions"],
                    correct=r["correct"],
                    incorrect=r["incorrect"],
                    pct_correct=r["pct_correct"],
                )
                for r in rows
            ]

    def get_last_scrape_time(self) -> str | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT MAX(scraped_at) as t FROM progress_snapshots"
            ).fetchone()
            return row["t"] if row else None

    # --- Cadernos ---

    def save_caderno(self, caderno: Caderno) -> str:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO cadernos (id, tec_caderno_id, tec_url, source, parameters, status, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    caderno.id,
                    caderno.tec_caderno_id,
                    caderno.tec_url,
                    caderno.source,
                    caderno.parameters.model_dump_json(),
                    caderno.status,
                    caderno.created_at or _now(),
                ),
            )
        return caderno.id

    def update_caderno(self, caderno_id: str, **kwargs) -> None:
        allowed = {"tec_caderno_id", "tec_url", "status", "completed_at"}
        updates = {k: v for k, v in kwargs.items() if k in allowed}
        if not updates:
            return
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        with self._connect() as conn:
            conn.execute(
                f"UPDATE cadernos SET {set_clause} WHERE id = ?",
                (*updates.values(), caderno_id),
            )

    def get_cadernos(self, limit: int = 50) -> list[Caderno]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM cadernos ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [
                Caderno(
                    id=r["id"],
                    tec_caderno_id=r["tec_caderno_id"],
                    tec_url=r["tec_url"],
                    source=r["source"],
                    parameters=CadernoParams.model_validate_json(r["parameters"]),
                    status=r["status"],
                    created_at=r["created_at"],
                    completed_at=r["completed_at"],
                )
                for r in rows
            ]

    def get_caderno(self, caderno_id: str) -> Caderno | None:
        with self._connect() as conn:
            r = conn.execute(
                "SELECT * FROM cadernos WHERE id = ?", (caderno_id,)
            ).fetchone()
            if not r:
                return None
            return Caderno(
                id=r["id"],
                tec_caderno_id=r["tec_caderno_id"],
                tec_url=r["tec_url"],
                source=r["source"],
                parameters=CadernoParams.model_validate_json(r["parameters"]),
                status=r["status"],
                created_at=r["created_at"],
                completed_at=r["completed_at"],
            )

    # --- Recommendations ---

    def save_recommendation(
        self,
        weakness_scores: dict,
        claude_response: str,
        caderno_params: CadernoParams,
    ) -> str:
        rid = _uuid()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO recommendations (id, weakness_scores, claude_response, caderno_params) "
                "VALUES (?, ?, ?, ?)",
                (
                    rid,
                    json.dumps(weakness_scores),
                    claude_response,
                    caderno_params.model_dump_json(),
                ),
            )
        return rid

    def accept_recommendation(self, rec_id: str, caderno_id: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE recommendations SET accepted = 1, caderno_id = ? WHERE id = ?",
                (caderno_id, rec_id),
            )

    def get_recommendation(self, rec_id: str) -> Recommendation | None:
        with self._connect() as conn:
            r = conn.execute(
                "SELECT * FROM recommendations WHERE id = ?", (rec_id,)
            ).fetchone()
            if not r:
                return None
            return Recommendation(
                id=r["id"],
                created_at=r["created_at"],
                analysis=r["claude_response"],
                caderno_params=CadernoParams.model_validate_json(r["caderno_params"]),
                accepted=bool(r["accepted"]),
                caderno_id=r["caderno_id"],
            )

    # --- Config ---

    def get_config(self, key: str, default: str = "") -> str:
        with self._connect() as conn:
            r = conn.execute("SELECT value FROM config WHERE key = ?", (key,)).fetchone()
            return r["value"] if r else default

    def set_config(self, key: str, value: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO config (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, value),
            )

    def get_all_config(self) -> dict[str, str]:
        with self._connect() as conn:
            rows = conn.execute("SELECT key, value FROM config").fetchall()
            return {r["key"]: r["value"] for r in rows}
