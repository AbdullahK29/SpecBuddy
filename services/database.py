"""Small SQLite helper. One connection per call keeps it safe for FastAPI's thread pool."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from services.app_settings import DB_PATH, SCHEMA_FILE


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    def __init__(self, path: Path | str = DB_PATH):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._memory = sqlite3.connect(":memory:", check_same_thread=False) if self.path == ":memory:" else None
        with self.connect() as con:
            con.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))

    @contextmanager
    def connect(self):
        con = self._memory or sqlite3.connect(self.path)
        try:
            yield con
            con.commit()
        finally:
            if self._memory is None:
                con.close()
