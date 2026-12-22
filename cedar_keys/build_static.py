"""Build the static, browser-only version of the game (used for GitHub Pages).

    python -m cedar_keys.build_static            # writes ./site
    python -m cedar_keys.build_static out-dir

GitHub Pages cannot run Python, so this exports the passages and game rules
(levels, ranks and limits) to ``static/game-data.json`` and adds
``browser-backend.js``, which answers the game's requests inside the browser
and keeps the score history in localStorage.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Optional, Sequence

from cedar_keys import __version__
from cedar_keys.game import (
    CHARS_PER_WORD,
    LEVELS,
    MAX_MISTAKES,
    MAX_PLAUSIBLE_WPM,
    MAX_SECONDS,
    MIN_SECONDS,
    RANKS,
    count_by_level,
    load_passages,
)

PACKAGE_DIR = Path(__file__).resolve().parent
STATIC_DIR = PACKAGE_DIR / "static"
DEFAULT_PASSAGES = PACKAGE_DIR / "data" / "passages.txt"
MARKER = ".cedar-keys-site"

# GitHub Pages cannot send headers, so the security policy goes in the page.
# (frame-ancestors is not allowed in a <meta> policy, so it is left out here.)
CSP_META = (
    "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'self'; img-src 'self' data:; "
    "style-src 'self'; script-src 'self'; font-src 'self'; connect-src 'self'; "
    "base-uri 'none'; form-action 'none'\">"
)
APP_SCRIPT = '<script src="static/app.js"></script>'


def game_data(passages_path: Path = DEFAULT_PASSAGES) -> dict:
    """Everything the browser needs to play without the Python server."""
    passages = load_passages(passages_path)
    counts = count_by_level(passages)
    return {
        "version": __version__,
        "levels": [level.to_dict(counts[level.key]) for level in LEVELS],
        "ranks": [{"min_wpm": r.min_wpm, "title": r.title, "phrase": r.phrase} for r in RANKS],
        "limits": {
            "chars_per_word": CHARS_PER_WORD,
            "min_seconds": MIN_SECONDS,
            "max_seconds": MAX_SECONDS,
            "max_mistakes": MAX_MISTAKES,
            "max_plausible_wpm": MAX_PLAUSIBLE_WPM,
        },
        "passages": [p.to_dict() for p in passages],
    }


def build(out_dir: Path | str, passages_path: Path = DEFAULT_PASSAGES) -> Path:
    """Write the static site to ``out_dir`` and return its path.

    An existing folder is only replaced if it is empty or was made by this
    builder, so a wrong path can never wipe unrelated files.
    """
    out = Path(out_dir).resolve()
    if out.exists():
        if not out.is_dir() or (any(out.iterdir()) and not (out / MARKER).exists()):
            raise FileExistsError(f"{out} exists and was not created by this builder; choose another folder")
        shutil.rmtree(out)

    shutil.copytree(STATIC_DIR, out / "static", ignore=shutil.ignore_patterns("index.html", ".*", "__pycache__"))

    page = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
    if APP_SCRIPT not in page:
        raise RuntimeError("index.html no longer loads static/app.js; update build_static.py")
    page = page.replace('<meta charset="utf-8">', '<meta charset="utf-8">\n  ' + CSP_META, 1)
    page = page.replace(APP_SCRIPT, '<script src="static/browser-backend.js"></script>\n  ' + APP_SCRIPT, 1)
    (out / "index.html").write_text(page, encoding="utf-8")

    data = json.dumps(game_data(passages_path), ensure_ascii=False, separators=(",", ":"))
    (out / "static" / "game-data.json").write_text(data, encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")  # serve files as they are
    (out / MARKER).write_text(f"Built by cedar_keys.build_static {__version__}\n", encoding="utf-8")
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Build the static (GitHub Pages) version of Cedar Keys.")
    parser.add_argument("out_dir", nargs="?", default="site", help="output folder (default: site)")
    parser.add_argument("--passages", type=Path, default=DEFAULT_PASSAGES, help="passages file to export")
    args = parser.parse_args(argv)
    try:
        out = build(args.out_dir, args.passages)
    except (FileExistsError, OSError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Static site written to {out}")
    print(f"Try it locally: python3 -m http.server --directory {out} 8080")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
