"""Score history, stored as a plain CSV file you can open in any spreadsheet."""

from __future__ import annotations

import csv
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional

from cedar_keys.game import RaceResult

FIELDS = ("date", "level", "passage_id", "wpm", "accuracy", "mistakes", "seconds")


class ScoreStore:
    """Append-only score history backed by a CSV file.

    Safe to share between the server's request threads.
    """

    def __init__(self, path: Path | str):
        self.path = Path(path)
        self._lock = threading.Lock()

    def add(self, result: RaceResult, when: Optional[datetime] = None) -> dict:
        """Save one result and return it as the row that was written."""
        when = when or datetime.now()
        row = {
            "date": when.strftime("%Y-%m-%d %H:%M"),
            "level": result.level,
            "passage_id": result.passage_id,
            "wpm": result.wpm,
            "accuracy": result.accuracy,
            "mistakes": result.mistakes,
            "seconds": result.seconds,
        }
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            write_header = not self.path.exists() or self.path.stat().st_size == 0
            with self.path.open("a", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=FIELDS)
                if write_header:
                    writer.writeheader()
                writer.writerow(row)
        return _parse_row({k: str(v) for k, v in row.items()})

    def all(self) -> list[dict]:
        """Every valid saved result, oldest first. Damaged rows are skipped."""
        with self._lock:
            if not self.path.exists():
                return []
            with self.path.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
        parsed = (_parse_row(row) for row in rows)
        return [row for row in parsed if row is not None]

    def recent(self, limit: int = 10) -> list[dict]:
        """The latest ``limit`` results, newest first."""
        return list(reversed(self.all()))[: max(0, limit)]

    def best_wpm(self, level: Optional[str] = None) -> int:
        """Highest WPM ever recorded, optionally for one level (0 if none)."""
        speeds = [r["wpm"] for r in self.all() if level is None or r["level"] == level]
        return max(speeds, default=0)

    def stats(self) -> dict:
        """Summary numbers for the history panel."""
        rows = self.all()
        if not rows:
            return {"races": 0, "best_wpm": 0, "average_wpm": 0, "average_accuracy": 0.0}
        return {
            "races": len(rows),
            "best_wpm": max(r["wpm"] for r in rows),
            "average_wpm": round(sum(r["wpm"] for r in rows) / len(rows)),
            "average_accuracy": round(sum(r["accuracy"] for r in rows) / len(rows), 1),
        }

    def clear(self) -> None:
        """Delete the whole history."""
        with self._lock:
            if self.path.exists():
                self.path.unlink()


def _parse_row(row: dict) -> Optional[dict]:
    """Convert a CSV row to typed values, or ``None`` if it is damaged."""
    try:
        return {
            "date": str(row["date"]),
            "level": str(row["level"]),
            "passage_id": int(row["passage_id"]),
            "wpm": int(row["wpm"]),
            "accuracy": float(row["accuracy"]),
            "mistakes": int(row["mistakes"]),
            "seconds": float(row["seconds"]),
        }
    except (KeyError, TypeError, ValueError):
        return None
