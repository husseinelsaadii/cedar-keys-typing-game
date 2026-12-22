# Contributing to Cedar Keys

Thank you for helping! Ahla w sahla. This guide covers the most common contributions.

## Adding passages

New passages are the easiest and most valuable way to help.

1. Open [`cedar_keys/data/passages.txt`](cedar_keys/data/passages.txt).
2. Add your passage on a new line **at the end of the file**. Passage numbers come from their position, so putting it anywhere else would point saved scores at the wrong passage.
3. Follow these rules:
   - Write it yourself. Don't copy text from books, websites or song lyrics.
   - Keep it about Lebanon: places, food, traditions, history, nature or everyday life.
   - Check that facts, dates and numbers are correct.
   - Use plain keyboard characters only: straight quotes `'` and `"`, no accented letters (write `cafe`, not `café`) and no emoji.
   - End the passage with `.`, `!` or `?`.
   - Avoid politics and religion, so everyone can enjoy the game.
4. Run the tests (see below). They check the characters, duplicates and the number of passages per level.

The level is set automatically from the word count:

| Level | Words |
| --- | --- |
| Beginner | 1 to 12 |
| Easy | 13 to 25 |
| Medium | 26 to 45 |
| Hard | 46 to 75 |
| Expert | 76+ |

The tests expect exactly 20 passages per level. If you add passages, update `test_every_level_has_twenty_passages` in `tests/test_game.py` to the new counts.

## Changing code

```bash
git clone https://github.com/husseinelsaadii/cedar-keys-typing-game.git
cd cedar-keys-typing-game
python3 -m venv .venv && source .venv/bin/activate
pip install -e . ruff

python play.py --port 8001       # try your change in the browser
python -m unittest discover -s tests -v
ruff check . && ruff format --check .
```

Guidelines:

- **No runtime dependencies.** Cedar Keys runs on Python's standard library alone. Please keep it that way.
- **Python 3.9+.** Avoid syntax that newer versions require, such as `match` statements.
- **No inline scripts or styles** in `index.html`. The page's security policy blocks them. Put code in `app.js` and styles in `style.css`.
- **Never insert user or passage text as HTML.** Use `textContent`.
- **Add a test** for any change to scoring, levels, storage or the API.
- **Keep both versions in step.** `cedar_keys/static/browser-backend.js` answers the same requests as `server.py` for the online version. If you change an API response or a scoring rule, change both. Levels, ranks and limits are exported from `game.py` automatically, so those only need changing in Python.
- **Try the online version** with `python -m cedar_keys.build_static site` and `python -m http.server --directory site 8080`.

## Pull requests

1. Create a branch: `git checkout -b add-batroun-passages`.
2. Make your change and run the tests.
3. Add a line under an `Unreleased` heading in [CHANGELOG.md](CHANGELOG.md).
4. Open a pull request that describes what you changed and why.

## Reporting bugs and ideas

Open an [issue](https://github.com/husseinelsaadii/cedar-keys-typing-game/issues/new/choose) and pick the bug report or feature request template. For bugs, include your operating system, your Python version (`python3 --version`), your browser, and the steps that cause the problem.
