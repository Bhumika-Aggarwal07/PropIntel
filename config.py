"""Small configuration module for PropIntel's local SQLite database."""

import os
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "data" / "propintel.db"
DB_PATH = Path(os.getenv("PROPINTEL_DB_PATH", str(DEFAULT_DB_PATH)))
