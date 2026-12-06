from __future__ import annotations
import os
from pathlib import Path

PROJECT_NAME = "安切"
DB_PATH = Path(os.environ.get("SAFECUT_DB", str(Path(__file__).resolve().parents[2] / "data" / "safecut.db")))
