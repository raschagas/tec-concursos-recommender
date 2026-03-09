"""SQLite schema creation and migration."""

from __future__ import annotations

import sqlite3

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS subjects (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    edital_weight REAL DEFAULT 0,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS topics (
    id          TEXT PRIMARY KEY,
    subject_id  TEXT NOT NULL REFERENCES subjects(id),
    name        TEXT NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS progress_snapshots (
    id              TEXT PRIMARY KEY,
    subject_id      TEXT NOT NULL REFERENCES subjects(id),
    topic_id        TEXT REFERENCES topics(id),
    total_questions INTEGER NOT NULL,
    correct         INTEGER NOT NULL,
    incorrect       INTEGER NOT NULL,
    pct_correct     REAL NOT NULL,
    difficulty_dist TEXT,
    scraped_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_progress_subject_time
    ON progress_snapshots(subject_id, scraped_at);

CREATE INDEX IF NOT EXISTS idx_progress_topic_time
    ON progress_snapshots(topic_id, scraped_at);

CREATE TABLE IF NOT EXISTS cadernos (
    id              TEXT PRIMARY KEY,
    tec_caderno_id  TEXT,
    tec_url         TEXT,
    source          TEXT NOT NULL DEFAULT 'recommended',
    parameters      TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'pending',
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    completed_at    TEXT
);

CREATE TABLE IF NOT EXISTS recommendations (
    id              TEXT PRIMARY KEY,
    weakness_scores TEXT NOT NULL,
    claude_response TEXT NOT NULL DEFAULT '',
    caderno_params  TEXT NOT NULL,
    accepted        INTEGER DEFAULT 0,
    caderno_id      TEXT REFERENCES cadernos(id),
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS config (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def run_migrations(db_path: str) -> None:
    """Create all tables if they don't exist. Enable WAL mode for concurrent access."""
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA_SQL)
        conn.commit()
    finally:
        conn.close()
