"""Game rules: passages, difficulty levels, scoring and ranks.

Everything in this module is pure Python with no I/O except
:func:`load_passages`, which makes it easy to unit test.
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional, Sequence

#: Standard typing convention: one "word" is five characters, spaces included.
CHARS_PER_WORD = 5

#: Results outside these bounds are rejected as invalid or impossible.
MIN_SECONDS = 1.0
MAX_SECONDS = 60 * 60
MAX_MISTAKES = 100_000
MAX_PLAUSIBLE_WPM = 300


@dataclass(frozen=True)
class Level:
    """A difficulty level. A passage's level is set by how many words it has."""

    key: str
    name: str
    min_words: int  # inclusive
    max_words: Optional[int]  # inclusive; None means no upper limit
    summary: str

    @property
    def word_range(self) -> str:
        if self.max_words is None:
            return f"{self.min_words}+ words"
        return f"{self.min_words} to {self.max_words} words"

    def to_dict(self, passage_count: int = 0) -> dict:
        return {
            "key": self.key,
            "name": self.name,
            "min_words": self.min_words,
            "max_words": self.max_words,
            "word_range": self.word_range,
            "summary": self.summary,
            "passages": passage_count,
        }


LEVELS: tuple[Level, ...] = (
    Level("beginner", "Beginner", 1, 12, "One short, simple sentence"),
    Level("easy", "Easy", 13, 25, "One or two everyday sentences"),
    Level("medium", "Medium", 26, 45, "A short paragraph"),
    Level("hard", "Hard", 46, 75, "A full paragraph"),
    Level("expert", "Expert", 76, None, "Long paragraphs with numbers and punctuation"),
)
LEVEL_KEYS = tuple(level.key for level in LEVELS)
LEVELS_BY_KEY = {level.key: level for level in LEVELS}
DEFAULT_LEVEL = "easy"


@dataclass(frozen=True)
class Rank:
    """A title awarded for a typing speed."""

    min_wpm: int
    title: str
    phrase: str


#: Ordered from fastest to slowest; the first rank whose threshold is met wins.
RANKS: tuple[Rank, ...] = (
    Rank(80, "Cedar Legend", "Standing tall above the clouds. Ya salam!"),
    Rank(60, "Dabke Master", "Fast, sharp and perfectly in step."),
    Rank(40, "Beirut Traffic Dodger", "You weave through words like a service taxi."),
    Rank(25, "Yalla, Warming Up", "The engine is running. Keep going."),
    Rank(0, "Shway Shway", "Slowly but surely, like a Sunday in the village."),
)


class PassageError(Exception):
    """Raised when the passages file is missing, unreadable or empty."""


@dataclass(frozen=True)
class Passage:
    """One text the player can race on."""

    id: int
    text: str

    @property
    def word_count(self) -> int:
        return len(self.text.split(" "))

    @property
    def level(self) -> str:
        return level_for_word_count(self.word_count)

    def to_dict(self) -> dict:
        return {"id": self.id, "text": self.text, "level": self.level, "words": self.word_count}


@dataclass(frozen=True)
class RaceResult:
    """The scored outcome of one finished race."""

    passage_id: int
    level: str
    wpm: int
    accuracy: float
    mistakes: int
    seconds: float

    @property
    def rank(self) -> Rank:
        return rank_for(self.wpm)

    def to_dict(self) -> dict:
        rank = self.rank
        return {
            "passage_id": self.passage_id,
            "level": self.level,
            "wpm": self.wpm,
            "accuracy": self.accuracy,
            "mistakes": self.mistakes,
            "seconds": self.seconds,
            "rank": {"title": rank.title, "phrase": rank.phrase},
        }


_WHITESPACE = re.compile(r"\s+")


def normalize_text(text: str) -> str:
    """Collapse runs of whitespace into single spaces and trim the ends.

    Players separate words with exactly one space, so passages must too.
    """
    return _WHITESPACE.sub(" ", text).strip()


def level_for_word_count(word_count: int) -> str:
    """Return the key of the level a passage of ``word_count`` words belongs to."""
    for level in LEVELS:
        if level.max_words is None or word_count <= level.max_words:
            return level.key
    return LEVELS[-1].key


def count_by_level(passages: Sequence[Passage]) -> dict[str, int]:
    """How many passages each level has."""
    counts = {key: 0 for key in LEVEL_KEYS}
    for passage in passages:
        counts[passage.level] += 1
    return counts


def load_passages(path: Path | str) -> list[Passage]:
    """Read passages from a UTF-8 text file, one passage per line.

    Blank lines and lines starting with ``#`` are ignored. Passage ids are
    their position among the kept lines, so they stay stable as long as the
    file is only appended to.
    """
    path = Path(path)
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise PassageError(f"Passages file not found: {path}") from exc
    except (OSError, UnicodeDecodeError) as exc:
        raise PassageError(f"Could not read passages file {path}: {exc}") from exc

    passages = []
    for line in raw.splitlines():
        text = normalize_text(line)
        if text and not text.startswith("#"):
            passages.append(Passage(id=len(passages), text=text))

    if not passages:
        raise PassageError(f"Passages file has no passages: {path}")
    return passages


def pick_passage(
    passages: Sequence[Passage],
    level: Optional[str] = None,
    exclude: Iterable[int] = (),
    rng: Optional[random.Random] = None,
) -> Passage:
    """Choose a random passage, optionally limited to one level.

    ``exclude`` holds the ids already played in the current round. The browser
    sends them so that every passage in a level comes up once, in random
    order, before any repeats. If every passage is excluded, any passage of
    the level may be chosen. If a level has no passages, any passage is used.
    """
    if not passages:
        raise PassageError("No passages available")
    rng = rng or random

    pool = [p for p in passages if level is None or p.level == level] or list(passages)
    excluded = set(exclude)
    return rng.choice([p for p in pool if p.id not in excluded] or pool)


def parse_id_list(value: Optional[str], limit: int = 500) -> list[int]:
    """Parse ``"3,17,8"`` into ``[3, 17, 8]``, skipping anything that is not a number."""
    if not value:
        return []
    ids = []
    for part in value.split(",")[:limit]:
        part = part.strip()
        if part.lstrip("-").isdigit():
            ids.append(int(part))
    return ids


def calculate_wpm(characters: int, seconds: float) -> int:
    """Words per minute, using the standard five-characters-per-word rule."""
    if seconds <= 0 or characters <= 0:
        return 0
    return round((characters / CHARS_PER_WORD) / (seconds / 60))


def calculate_accuracy(characters: int, mistakes: int) -> float:
    """Percentage of keystrokes that were correct, to one decimal place.

    The game makes players fix every error, so the passage always ends up
    typed correctly: ``characters`` correct keystrokes plus ``mistakes``
    wrong ones.
    """
    if characters <= 0:
        return 0.0
    mistakes = max(0, mistakes)
    return round(characters / (characters + mistakes) * 100, 1)


def rank_for(wpm: int) -> Rank:
    """Return the rank earned at the given speed."""
    for rank in RANKS:
        if wpm >= rank.min_wpm:
            return rank
    return RANKS[-1]


def score_race(passage: Passage, seconds: float, mistakes: int) -> RaceResult:
    """Validate a finished race and compute its result.

    Raises :class:`ValueError` if the numbers are out of range or describe a
    speed no human could reach.
    """
    if not MIN_SECONDS <= seconds <= MAX_SECONDS:
        raise ValueError(f"seconds must be between {MIN_SECONDS:g} and {MAX_SECONDS}")
    if not 0 <= mistakes <= MAX_MISTAKES:
        raise ValueError(f"mistakes must be between 0 and {MAX_MISTAKES}")

    characters = len(passage.text)
    wpm = calculate_wpm(characters, seconds)
    if wpm > MAX_PLAUSIBLE_WPM:
        raise ValueError("That speed is not humanly possible")

    return RaceResult(
        passage_id=passage.id,
        level=passage.level,
        wpm=wpm,
        accuracy=calculate_accuracy(characters, mistakes),
        mistakes=mistakes,
        seconds=round(seconds, 1),
    )
