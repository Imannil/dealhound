from __future__ import annotations

import sqlite3
import time
from pathlib import Path


class SeenStore:
    """Remembers which listings were already handled so you're alerted once."""

    def __init__(self, path: Path | str):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path))
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS seen (key TEXT PRIMARY KEY, first_seen REAL, url TEXT)"
        )
        self.db.commit()

    def is_seen(self, key: str) -> bool:
        return self.db.execute("SELECT 1 FROM seen WHERE key=?", (key,)).fetchone() is not None

    def mark(self, key: str, url: str = "") -> None:
        self.db.execute(
            "INSERT OR IGNORE INTO seen (key, first_seen, url) VALUES (?, ?, ?)",
            (key, time.time(), url),
        )
        self.db.commit()

    def count(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM seen").fetchone()[0]
