import random
import tempfile
import unittest
from pathlib import Path

from cedar_keys import game
from cedar_keys.game import (
    LEVEL_KEYS,
    LEVELS,
    Passage,
    PassageError,
    calculate_accuracy,
    calculate_wpm,
    count_by_level,
    level_for_word_count,
    load_passages,
    normalize_text,
    parse_id_list,
    pick_passage,
    rank_for,
    score_race,
)

BUNDLED_PASSAGES = Path(game.__file__).resolve().parent / "data" / "passages.txt"


def words(n: int) -> str:
    return " ".join(["cedar"] * n)


class NormalizeTextTests(unittest.TestCase):
    def test_collapses_whitespace_and_trims(self):
        self.assertEqual(normalize_text("  Ahla \t w   sahla \n"), "Ahla w sahla")


class LevelTests(unittest.TestCase):
    def test_boundaries(self):
        cases = {
            1: "beginner",
            12: "beginner",
            13: "easy",
            25: "easy",
            26: "medium",
            45: "medium",
            46: "hard",
            75: "hard",
            76: "expert",
            500: "expert",
        }
        for count, expected in cases.items():
            with self.subTest(count=count):
                self.assertEqual(level_for_word_count(count), expected)

    def test_levels_cover_every_length_without_gaps(self):
        for previous, current in zip(LEVELS, LEVELS[1:]):
            self.assertEqual(previous.max_words + 1, current.min_words)
        self.assertIsNone(LEVELS[-1].max_words)

    def test_word_range_text(self):
        self.assertEqual(LEVELS[0].word_range, "1 to 12 words")
        self.assertEqual(LEVELS[-1].word_range, "76+ words")


class LoadPassagesTests(unittest.TestCase):
    def write(self, content: str) -> Path:
        handle = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
        handle.write(content)
        handle.close()
        self.addCleanup(Path(handle.name).unlink)
        return Path(handle.name)

    def test_skips_comments_and_blank_lines(self):
        path = self.write("# heading\n\nFirst  passage.\n   \nSecond passage.\n")
        passages = load_passages(path)
        self.assertEqual([p.text for p in passages], ["First passage.", "Second passage."])
        self.assertEqual([p.id for p in passages], [0, 1])

    def test_missing_file(self):
        with self.assertRaises(PassageError):
            load_passages("/definitely/not/here.txt")

    def test_file_with_no_passages(self):
        with self.assertRaises(PassageError):
            load_passages(self.write("# only a comment\n\n"))


class BundledPassagesTests(unittest.TestCase):
    """Guards the quality of the passages that ship with the game."""

    @classmethod
    def setUpClass(cls):
        cls.passages = load_passages(BUNDLED_PASSAGES)

    def test_every_level_has_twenty_passages(self):
        self.assertEqual(count_by_level(self.passages), {key: 20 for key in LEVEL_KEYS})

    def test_passages_use_plain_keyboard_characters(self):
        for passage in self.passages:
            with self.subTest(id=passage.id):
                self.assertTrue(all(32 <= ord(ch) < 127 for ch in passage.text), passage.text)

    def test_no_duplicates(self):
        texts = [p.text for p in self.passages]
        self.assertEqual(len(texts), len(set(texts)))

    def test_passages_end_with_punctuation(self):
        for passage in self.passages:
            with self.subTest(id=passage.id):
                self.assertIn(passage.text[-1], ".!?")


class ParseIdListTests(unittest.TestCase):
    def test_parses_and_skips_junk(self):
        self.assertEqual(parse_id_list("3, 17,x,,8,-1"), [3, 17, 8, -1])
        self.assertEqual(parse_id_list(None), [])
        self.assertEqual(parse_id_list(""), [])

    def test_limits_length(self):
        self.assertEqual(len(parse_id_list(",".join(["1"] * 1000))), 500)


class PickPassageTests(unittest.TestCase):
    def setUp(self):
        self.passages = [Passage(0, words(5)), Passage(1, words(6)), Passage(2, words(30))]

    def test_respects_level(self):
        rng = random.Random(1)
        for _ in range(50):
            self.assertEqual(pick_passage(self.passages, level="medium", rng=rng).id, 2)

    def test_skips_passages_already_played(self):
        rng = random.Random(2)
        for _ in range(50):
            self.assertEqual(pick_passage(self.passages, level="beginner", exclude=[0], rng=rng).id, 1)

    def test_uses_the_whole_level_when_everything_was_played(self):
        self.assertEqual(pick_passage(self.passages, level="medium", exclude=[2]).id, 2)
        self.assertIn(pick_passage(self.passages, level="beginner", exclude={0, 1}).id, {0, 1})

    def test_a_round_visits_every_passage_once(self):
        passages = load_passages(BUNDLED_PASSAGES)
        rng = random.Random(3)
        for level in LEVEL_KEYS:
            with self.subTest(level=level):
                played = []
                for _ in range(20):
                    played.append(pick_passage(passages, level=level, exclude=played, rng=rng).id)
                expected = sorted(p.id for p in passages if p.level == level)
                self.assertEqual(sorted(played), expected)

    def test_falls_back_to_any_passage_when_level_is_empty(self):
        self.assertIn(pick_passage(self.passages, level="expert").id, {0, 1, 2})

    def test_empty_list(self):
        with self.assertRaises(PassageError):
            pick_passage([])


class ScoringTests(unittest.TestCase):
    def test_wpm_uses_five_characters_per_word(self):
        self.assertEqual(calculate_wpm(300, 60), 60)
        self.assertEqual(calculate_wpm(150, 30), 60)

    def test_wpm_with_no_time_or_text(self):
        self.assertEqual(calculate_wpm(100, 0), 0)
        self.assertEqual(calculate_wpm(0, 10), 0)

    def test_accuracy(self):
        self.assertEqual(calculate_accuracy(100, 0), 100.0)
        self.assertEqual(calculate_accuracy(90, 10), 90.0)
        self.assertEqual(calculate_accuracy(0, 3), 0.0)

    def test_ranks(self):
        self.assertEqual(rank_for(0).title, "Shway Shway")
        self.assertEqual(rank_for(24).title, "Shway Shway")
        self.assertEqual(rank_for(25).title, "Yalla, Warming Up")
        self.assertEqual(rank_for(40).title, "Beirut Traffic Dodger")
        self.assertEqual(rank_for(60).title, "Dabke Master")
        self.assertEqual(rank_for(150).title, "Cedar Legend")

    def test_score_race(self):
        passage = Passage(7, "x" * 300)
        result = score_race(passage, seconds=60.04, mistakes=0)
        self.assertEqual((result.passage_id, result.wpm, result.accuracy, result.seconds), (7, 60, 100.0, 60.0))
        self.assertEqual(result.to_dict()["rank"]["title"], "Dabke Master")

    def test_score_race_rejects_bad_numbers(self):
        passage = Passage(0, "x" * 300)
        for seconds, mistakes in [(0.5, 0), (10_000, 0), (60, -1)]:
            with self.subTest(seconds=seconds, mistakes=mistakes):
                with self.assertRaises(ValueError):
                    score_race(passage, seconds, mistakes)

    def test_score_race_rejects_impossible_speed(self):
        with self.assertRaises(ValueError):
            score_race(Passage(0, "x" * 2000), seconds=2, mistakes=0)


if __name__ == "__main__":
    unittest.main()
