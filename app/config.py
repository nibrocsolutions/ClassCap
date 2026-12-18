"""Paths and database URL. The Pi container sets DATA_DIR=/data."""

from __future__ import annotations

import os
from pathlib import Path


def data_dir() -> Path:
    path = Path(os.environ.get("DATA_DIR", "data")).expanduser().resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def database_url() -> str:
    override = os.environ.get("DATABASE_URL")
    if override:
        return override
    return f"sqlite:///{data_dir() / 'classcap.sqlite3'}"
