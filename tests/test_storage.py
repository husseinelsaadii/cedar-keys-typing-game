import tempfile
import threading
import unittest
from datetime import datetime
from pathlib import Path

from cedar_keys.game import RaceResult
from cedar_keys.storage import ScoreStore


def result(wpm: int, level: str = "easy", accuracy: float = 95.0) -> RaceResult:
    return RaceResult(passage_id=1, level=level, wpm=wpm, accuracy=accuracy, mistakes=2, seconds=12.5)


class ScoreStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "nested" / "scores.csv"
        self.store = ScoreStore(self.path)

    def test_empty_history(self):
        self.assertEqual(self.store.all(), [])
        self.assertEqual(self.store.best_wpm(), 0)
        self.assertEqual(self.store.stats()["races"], 0)

    def test_add_creates_folder_and_header(self):
        row = self.store.add(result(50), when=datetime(2026, 11, 22, 9, 30))
        self.assertEqual(row["date"], "2026-11-22 09:30")
        lines = self.path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[0], "date,level,passage_id,wpm,accuracy,mistakes,seconds")
        self.assertEqual(len(lines), 2)

    def test_recent_is_newest_first_and_limited(self):
        for wpm in (10, 20, 30):
            self.store.add(result(wpm))
        self.assertEqual([r["wpm"] for r in self.store.recent(2)], [30, 20])

    def test_best_and_stats(self):
        self.store.add(result(40, level="easy", accuracy=90.0))
        self.store.add(result(70, level="hard", accuracy=100.0))
        self.assertEqual(self.store.best_wpm(), 70)
        self.assertEqual(self.store.best_wpm("easy"), 40)
        self.assertEqual(self.store.best_wpm("expert"), 0)
        self.assertEqual(
            self.store.stats(),
            {"races": 2, "best_wpm": 70, "average_wpm": 55, "average_accuracy": 95.0},
        )

    def test_damaged_rows_are_skipped(self):
        self.store.add(result(40))
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write("not,a,valid,row\n")
            handle.write("2026-01-01 10:00,easy,1,fast,90,1,10\n")
        self.store.add(result(60))
        self.assertEqual([r["wpm"] for r in self.store.all()], [40, 60])

    def test_clear(self):
        self.store.add(result(40))
        self.store.clear()
        self.assertEqual(self.store.all(), [])
        self.store.clear()  # clearing twice is fine

    def test_concurrent_writes(self):
        threads = [threading.Thread(target=self.store.add, args=(result(i),)) for i in range(40)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(len(self.store.all()), 40)


if __name__ == "__main__":
    unittest.main()
