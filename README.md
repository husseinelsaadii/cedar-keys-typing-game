<div align="center">

# 🌲 Cedar Keys

**A Lebanese-themed typing speed game. Climb from Beirut to the Cedars, one word at a time.**

[![Tests](https://github.com/husseinelsaadii/cedar-keys-typing-game/actions/workflows/ci.yml/badge.svg)](https://github.com/husseinelsaadii/cedar-keys-typing-game/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.9%2B-1b6a45)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-d52b1e)](LICENSE)
[![Dependencies](https://img.shields.io/badge/dependencies-none-1b6a45)](pyproject.toml)
[![Play online](https://img.shields.io/badge/play-online-d52b1e)](https://husseinelsaadii.github.io/cedar-keys-typing-game/)

### [▶ Play it now in your browser](https://husseinelsaadii.github.io/cedar-keys-typing-game/)

<img src="docs/screenshot-race.jpg" alt="Cedar Keys during a race: a mountain road climbs from Beirut to the Cedars as the player types a passage about Gibran Khalil Gibran" width="820">

</div>

Cedar Keys is a free, open-source typing test you run on your own computer. It shows a passage about Lebanon (its food, villages, history and sayings), counts you down with *3, 2, 1, Yalla!*, and measures how fast and how accurately you type. As you type, a marker climbs a mountain road from the sea at Beirut up to the cedar forest at 2,000 m.

You can **[play it online](https://husseinelsaadii.github.io/cedar-keys-typing-game/)** with nothing to install, or download it and run it on your computer with Python. Either way there's no account to create, and your scores stay with you.

## Contents

- [Features](#features)
- [Quick start](#quick-start)
- [Online or on your computer?](#online-or-on-your-computer)
- [How to play](#how-to-play)
- [Levels](#levels)
- [Ranks](#ranks)
- [How scores are calculated](#how-scores-are-calculated)
- [Options](#options)
- [Your data](#your-data)
- [Add your own passages](#add-your-own-passages)
- [Run with Docker](#run-with-docker)
- [Development](#development)
- [Project structure](#project-structure)
- [HTTP API](#http-api)
- [Contributing](#contributing)
- [License and credits](#license-and-credits)

## Features

- **100 original passages** about Lebanon, spread evenly over **5 levels**, from one short sentence to long paragraphs with numbers and punctuation.
- **No repeats until you've seen them all**: each level plays its 20 passages in a shuffled round, and the page shows where you are ("Passage 4 of 20").
- **Live feedback** on every letter: green when right, red when wrong. You fix each mistake before you can move on, so you build accuracy as well as speed.
- **The climb**: a progress road from Beirut (sea level) to the Cedars (2,000 m) with a live altitude readout.
- **Live stats** while you type: words per minute, accuracy and time.
- **Results with a Lebanese rank**, from *Shway Shway* to *Cedar Legend*, plus your personal best for each level.
- **History**: your last 20 races and your overall best, average speed and average accuracy.
- **Fair play**: pasting is turned off, and the server scores every race itself and rejects impossible times.
- **Keyboard first**: <kbd>Esc</kbd> for a new passage, <kbd>Enter</kbd> to race again.
- **Light and dark themes** that follow your system setting, and a layout that works on phones.
- **Accessible**: visible keyboard focus, screen-reader labels and announcements, and reduced motion when your system asks for it.
- **Play anywhere**: online through GitHub Pages, or on your own computer with Python's standard library only. Fonts are bundled, so the download works fully offline.

## Quick start

### Play online

Open **https://husseinelsaadii.github.io/cedar-keys-typing-game/** and start typing. Nothing to install.

### Play on your computer

You need **Python 3.9 or newer**. Check with `python3 --version`. Windows users can type `python` instead of `python3`.

#### Option 1: download and play (no install)

```bash
git clone https://github.com/husseinelsaadii/cedar-keys-typing-game.git
cd cedar-keys-typing-game
python3 play.py
```

Or click **Code → Download ZIP** on GitHub, unzip it, open a terminal in the folder and run `python3 play.py`.

#### Option 2: install the `cedar-keys` command

```bash
pip install git+https://github.com/husseinelsaadii/cedar-keys-typing-game.git
cedar-keys
```

Either way, your browser opens at **http://127.0.0.1:8000** and the first countdown begins. If the page does not open by itself, copy that address into your browser. Press <kbd>Ctrl</kbd>+<kbd>C</kbd> in the terminal to stop the game.

## Online or on your computer?

Both versions are the same game, with the same levels, passages, scoring and ranks. Only where your scores are kept is different.

| | [Online](https://husseinelsaadii.github.io/cedar-keys-typing-game/) | On your computer (`python3 play.py`) |
| --- | --- | --- |
| Install | Nothing | Python 3.9+ |
| Internet | Needed to open the page | Not needed |
| Scores saved in | This browser only (cleared if you clear your browsing data) | `~/.cedar-keys/scores.csv`, a file you can open in Excel |
| Scoring done by | Your browser | The Python server, which also rejects impossible times |
| Custom passages (`--passages`) | No | Yes |

The online version is built automatically from the same code on every push to `main`: `python -m cedar_keys.build_static` exports the passages and game rules to the browser, and a GitHub Actions workflow publishes the result to GitHub Pages.

## How to play

1. **Pick a level** at the top of the page. The line under the buttons says what each level contains.
2. **Read ahead** during the countdown. The race starts on *Yalla!* and the typing box becomes active.
3. **Type the highlighted word, then press space.** Correct letters turn green. A wrong letter turns red and the box turns red. Press <kbd>Backspace</kbd> to fix it, because a word only counts once it is exactly right.
4. **Finish the last word** and the race ends on its own. There is no submit button.
5. **See your result**: speed, accuracy, time, mistakes and your rank. Press <kbd>Enter</kbd> or **Race again** for a new passage.

| Key | What it does |
| --- | --- |
| <kbd>Esc</kbd> | Start over with a new passage at any time |
| <kbd>Enter</kbd> | Race again from the results screen |
| <kbd>Backspace</kbd> | Fix a mistake |

Opening **History** during a race calls that race off, since it can't be timed fairly behind the window. A new race starts when you close it.

## Levels

Every level has 20 passages. A passage's level is set by its length, so the levels never overlap.

**Passages come in shuffled rounds.** Within a level you get all 20 passages in random order, each exactly once, before any of them comes back. Then a new round starts in a fresh order, and never with the passage you just finished. The line under the level buttons shows your place, for example *Passage 4 of 20 in this round*. Each level keeps its own round, and the game remembers it after you close the page.

| Level | Length | What to expect | Example |
| --- | --- | --- | --- |
| **Beginner** | 1 to 12 words | One short, simple sentence | *Beirut is a busy city by the sea.* |
| **Easy** | 13 to 25 words | One or two everyday sentences | *A hot manoushe with zaatar and olive oil is the best way to start the day.* |
| **Medium** | 26 to 45 words | A short paragraph | Jeita Grotto, the Sea Castle of Sidon, the souks of Tripoli |
| **Hard** | 46 to 75 words | A full paragraph | Olive harvest season, a Lebanese wedding, the drive up to the Cedars |
| **Expert** | 76+ words | Long paragraphs with numbers, quotes and punctuation | A tabbouleh recipe with exact amounts, the history of Baalbek, a phrasebook |

The game also remembers the level you last played.

## Ranks

Your rank depends on your speed in that race.

| Speed | Rank | |
| --- | --- | --- |
| 80+ WPM | **Cedar Legend** | Standing tall above the clouds. Ya salam! |
| 60 to 79 WPM | **Dabke Master** | Fast, sharp and perfectly in step. |
| 40 to 59 WPM | **Beirut Traffic Dodger** | You weave through words like a service taxi. |
| 25 to 39 WPM | **Yalla, Warming Up** | The engine is running. Keep going. |
| Under 25 WPM | **Shway Shway** | Slowly but surely, like a Sunday in the village. |

<p align="center"><img src="docs/screenshot-result.jpg" alt="The results screen: the Dabke Master rank at 72 words per minute with 99% accuracy" width="720"></p>

## How scores are calculated

- **Words per minute (WPM)** uses the standard typing-test rule that one word is 5 characters, spaces included:
  `WPM = (characters in the passage ÷ 5) ÷ minutes taken`.
  Every mistake has to be fixed, so the finished text is always correct and this is your net speed.
- **Accuracy** is the share of your keystrokes that were correct:
  `accuracy = characters ÷ (characters + mistakes) × 100`.
  Each wrong key you press counts as one mistake, including extra letters typed after an error.
- **Time** runs from *Yalla!* to the last correct character.

The browser shows live numbers while you type. In the downloaded version, the final score comes from the Python server, which checks that the time and mistake count make sense before saving. The online version applies the same checks in the browser. Races faster than 300 WPM or shorter than one second are rejected.

## Options

```text
cedar-keys [--host HOST] [--port PORT] [--data-dir DIR] [--passages FILE] [--no-browser] [--verbose]
```

`python3 play.py` takes the same options.

| Option | Default | Description |
| --- | --- | --- |
| `--host` | `127.0.0.1` | Address to listen on. Use `0.0.0.0` to reach the game from other devices on your network. |
| `--port` | `8000` | Port to use. If it's busy, the next 9 ports are tried. |
| `--data-dir` | `~/.cedar-keys` | Folder where `scores.csv` is saved. |
| `--passages` | bundled file | Use your own passages file instead of the bundled one. |
| `--no-browser` | off | Don't open a browser window. |
| `--verbose` | off | Log every request in the terminal. |

The environment variables `CEDAR_KEYS_HOST`, `CEDAR_KEYS_PORT` and `CEDAR_KEYS_DATA` set the same values.

## Your data

- **Online**, scores are saved in your browser's local storage and never leave your device.
- **On your computer**, scores are saved to `~/.cedar-keys/scores.csv`. The terminal prints the exact path when the game starts. It is a plain CSV file you can open in Excel, Numbers or Google Sheets.
- Columns: `date, level, passage_id, wpm, accuracy, mistakes, seconds`.
- **Clear history** in the History window deletes them in both versions. It asks you to click twice so it can't happen by accident.
- Nothing is ever sent anywhere. The game makes no outside requests, and the page's security policy blocks them.

## Add your own passages

Passages live in [`cedar_keys/data/passages.txt`](cedar_keys/data/passages.txt), one passage per line. Blank lines and lines that start with `#` are ignored.

- Use plain keyboard characters: straight quotes `'` and `"`, no accented letters and no emoji.
- The level is worked out from the word count, so you don't need to label anything.
- Add new passages at the **end** of the file. Passage numbers come from their position, so this keeps older scores pointing at the right text.

To play with a completely different set, such as a class word list or another language, point the game at your own file:

```bash
cedar-keys --passages my-passages.txt
```

## Run with Docker

```bash
docker build -t cedar-keys .
docker run --rm -p 8000:8000 -v cedar-keys-data:/data cedar-keys
```

Then open http://127.0.0.1:8000. Scores are kept in the `cedar-keys-data` volume.

> **Note:** Cedar Keys is built for one player or a classroom on a trusted network. Everyone who opens the same server shares one score history, and there are no user accounts. Don't expose it to the public internet without putting authentication in front of it.

## Development

```bash
git clone https://github.com/husseinelsaadii/cedar-keys-typing-game.git
cd cedar-keys-typing-game
python3 -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .

python -m unittest discover -s tests -v   # run the tests
pip install ruff && ruff check . && ruff format --check .   # lint and format check
```

To build and try the online version locally:

```bash
python -m cedar_keys.build_static site
python -m http.server --directory site 8080   # then open http://127.0.0.1:8080
```

The test suite has 52 tests. They cover the scoring rules, level boundaries, shuffled rounds, passage quality (20 per level, plain characters, no duplicates), the score file, a real HTTP server and the static site build. GitHub Actions runs them on Linux, macOS and Windows with Python 3.9 to 3.14 on every push.

## Project structure

```text
cedar-keys-typing-game/
├── cedar_keys/
│   ├── __init__.py        version number
│   ├── __main__.py        allows "python -m cedar_keys"
│   ├── build_static.py    builds the GitHub Pages version
│   ├── cli.py             command-line options and startup
│   ├── game.py            levels, passages, scoring and ranks (pure Python, easy to test)
│   ├── server.py          small HTTP server and JSON API
│   ├── storage.py         score history in a CSV file
│   ├── data/
│   │   └── passages.txt   the 100 passages
│   └── static/
│       ├── index.html     the game page
│       ├── style.css      design: flag colours, cedar green, light and dark themes
│       ├── app.js         typing logic, live stats, the climb, history
│       ├── browser-backend.js  the online version's in-browser replacement for the server
│       ├── favicon.svg
│       └── fonts/         Reem Kufi and IBM Plex Mono (SIL Open Font License)
├── tests/                 unit and end-to-end tests
├── docs/                  screenshots
├── play.py                run without installing
├── pyproject.toml         packaging and tool settings
├── Dockerfile
└── .github/               test and GitHub Pages workflows, issue and pull request templates
```

## HTTP API

The downloaded version's page talks to the Python server through a small JSON API, which you can also use from scripts. The online version answers the same requests inside the browser.

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/levels` | The 5 levels with their word ranges and passage counts |
| `GET` | `/api/passage?level=easy&exclude=3,17,8` | A random passage of that level, skipping the ids in `exclude` (the ones already played this round). Both parameters are optional. |
| `POST` | `/api/results` | Score and save a race. Body: `{"passage_id": 12, "seconds": 18.4, "mistakes": 2}` |
| `GET` | `/api/scores?limit=10` | Recent results, newest first, plus summary stats |
| `DELETE` | `/api/scores` | Clear the history |
| `GET` | `/healthz` | Health check: `{"status": "ok", "version": "1.2.0"}` |

## Contributing

Contributions are welcome, especially **new passages about Lebanon** and translations. Read [CONTRIBUTING.md](CONTRIBUTING.md) to get started, and report security issues as described in [SECURITY.md](SECURITY.md).

## License and credits

- Code: [MIT License](LICENSE). You may use, copy, change and share it, including commercially, as long as you keep the copyright notice.
- Fonts: [Reem Kufi](https://github.com/aliftype/reem-kufi) and [IBM Plex Mono](https://github.com/IBM/plex), both under the SIL Open Font License 1.1. Their license files are bundled in `cedar_keys/static/fonts/` and listed in [NOTICE](NOTICE).
- All passages were written for this project.

<p align="center">Made with ❤️ in Lebanon 🇱🇧</p>
