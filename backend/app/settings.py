"""Runtime settings from environment variables (see .env.example). Frozen: read once at start."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def _list(name: str, default: str) -> tuple[str, ...]:
    return tuple(x.strip() for x in os.environ.get(name, default).split(",") if x.strip())


@dataclass(frozen=True)
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(os.environ.get("XSS_DATA_DIR", REPO / "backend" / "data")))
    database_url: str = field(default_factory=lambda: os.environ.get("DATABASE_URL", ""))
    study_dir: Path = field(default_factory=lambda: Path(os.environ.get("XSS_STUDY_DIR", REPO / "study" / "results")))
    raw_dir: Path = field(default_factory=lambda: Path(os.environ.get("XSS_RAW_DIR", REPO / "data" / "raw")))
    cors_origins: tuple[str, ...] = field(default_factory=lambda: _list("XSS_CORS_ORIGINS", "http://localhost:3000"))
    workers: int = field(default_factory=lambda: int(os.environ.get("XSS_WORKERS", "2")))
    max_queued: int = field(default_factory=lambda: int(os.environ.get("XSS_MAX_QUEUED", "4")))
    rate_limit_per_min: int = field(default_factory=lambda: int(os.environ.get("XSS_RATE_LIMIT", "30")))
    # Upload limits (master prompt §5)
    max_upload_bytes: int = 5 * 1024 * 1024
    max_rows: int = 50_000
    max_features: int = 100
    min_rows: int = 30
    # Custom-run caps (cost guard)
    max_repeats: int = 5
    max_lime_samples: int = 500
    max_local: int = 30
    max_scenarios: int = 8
    # Abuse limits
    max_streams: int = 50  # concurrent SSE connections
    max_stream_s: int = 3600  # one SSE connection's lifetime
    retention_days: int = field(default_factory=lambda: int(os.environ.get("XSS_RETENTION_DAYS", "7")))
    # The job history lists every run (and so its id) to any caller. Fine locally; turn off when public.
    expose_history: bool = field(default_factory=lambda: os.environ.get("XSS_EXPOSE_HISTORY", "1") == "1")

    @property
    def db_url(self) -> str:
        return self.database_url or f"sqlite:///{(self.data_dir / 'studio.sqlite3').as_posix()}"

    @property
    def uploads(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def runs(self) -> Path:
        return self.data_dir / "runs"
