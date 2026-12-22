# Changelog

All notable changes to Cedar Keys are listed here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-12-22

The first public release. This is a full rewrite of the original COMP305 course project.

### Added

- Five clear levels (Beginner, Easy, Medium, Hard, Expert), each with 20 passages about Lebanon, for 100 in total.
- The climb: a progress road from Beirut at sea level to the Cedars at 2,000 m, with a live altitude readout.
- Live words per minute, accuracy and time while you type.
- Lebanese ranks on the results screen, plus a personal best for each level.
- A History window with your last 20 races, overall stats and a two-click "Clear history".
- Keyboard shortcuts: Esc for a new passage, Enter to race again.
- Light and dark themes, a phone-friendly layout and accessibility support.
- The `cedar-keys` command, with `--host`, `--port`, `--data-dir`, `--passages`, `--no-browser` and `--verbose` options.
- A JSON API (`/api/levels`, `/api/passage`, `/api/results`, `/api/scores`, `/healthz`).
- Dockerfile, a GitHub Actions test matrix and 44 automated tests.

### Changed

- Speed now uses the standard rule that one word is 5 characters.
- The server scores each race from the passage it served, so the browser cannot submit made-up text.
- Scores are saved to `~/.cedar-keys/scores.csv` instead of the current folder.

### Fixed

- Pressing Backspace no longer counts as an extra mistake.
- Passage text is never inserted into the page as HTML.
- Pasting into the typing box is blocked.
