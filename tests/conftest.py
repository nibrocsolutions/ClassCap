"""Keep the imported app from writing a database into the working tree."""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("DATA_DIR", str(Path(__file__).resolve().parent / ".tmp"))
