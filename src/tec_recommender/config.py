"""Centralised environment configuration. No other module should touch os.environ."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


class ConfigError(ValueError):
    """Raised when required environment variables are missing or invalid."""


def _require(name: str) -> str:
    val = os.environ.get(name, "").strip()
    if not val:
        raise ConfigError(f"Required environment variable not set: {name}")
    return val


def _optional(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def mask(value: str) -> str:
    """Mask sensitive string for logging: show first 3 chars then asterisks."""
    if not value:
        return "******"
    return value[:3] + "*" * max(6, len(value) - 3)


@dataclass
class Config:
    """All configuration for the TEC recommender system."""

    # TEC Concursos credentials
    tec_email: str = ""
    tec_password: str = ""

    # Database
    database_path: Path = field(default_factory=lambda: Path("data/tec.db"))

    # Scraping
    scrape_interval_hours: int = 6
    headless: bool = True

    # API
    api_port: int = 8100
    api_host: str = "0.0.0.0"

    # Claude CLI
    claude_path: str = "claude"

    @classmethod
    def load(cls) -> Config:
        load_dotenv()
        try:
            interval = int(_optional("SCRAPE_INTERVAL_HOURS", "6"))
        except ValueError:
            raise ConfigError("SCRAPE_INTERVAL_HOURS must be an integer")
        try:
            port = int(_optional("API_PORT", "8100"))
        except ValueError:
            raise ConfigError("API_PORT must be an integer")

        return cls(
            tec_email=_require("TEC_EMAIL"),
            tec_password=_require("TEC_PASSWORD"),
            database_path=Path(_optional("DATABASE_PATH", "data/tec.db")),
            scrape_interval_hours=interval,
            headless=_optional("HEADLESS", "true").lower() != "false",
            api_port=port,
            api_host=_optional("API_HOST", "0.0.0.0"),
            claude_path=_optional("CLAUDE_PATH", "claude"),
        )

    @classmethod
    def load_optional(cls) -> Config:
        """Load config treating all vars as optional (for tests / dry-run)."""
        load_dotenv()
        try:
            interval = int(_optional("SCRAPE_INTERVAL_HOURS", "6"))
        except ValueError:
            interval = 6
        try:
            port = int(_optional("API_PORT", "8100"))
        except ValueError:
            port = 8100

        return cls(
            tec_email=_optional("TEC_EMAIL"),
            tec_password=_optional("TEC_PASSWORD"),
            database_path=Path(_optional("DATABASE_PATH", "data/tec.db")),
            scrape_interval_hours=interval,
            headless=_optional("HEADLESS", "true").lower() != "false",
            api_port=port,
            api_host=_optional("API_HOST", "0.0.0.0"),
            claude_path=_optional("CLAUDE_PATH", "claude"),
        )
