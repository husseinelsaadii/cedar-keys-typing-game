# Security policy

## Supported versions

Security fixes go into the latest release only.

| Version | Supported |
| --- | --- |
| 1.x | Yes |

## Reporting a vulnerability

Please don't open a public issue for security problems. Report them privately through GitHub's
[security advisory form](https://github.com/husseinelsaadii/cedar-keys-typing-game/security/advisories/new).
Include the steps to reproduce the problem and what an attacker could do with it.
You'll get a reply within 7 days.

## How Cedar Keys is meant to be run

Cedar Keys is a single-player game that listens on `127.0.0.1` (your own computer) by default.

- It has **no user accounts**. Anyone who can reach the server can play, read the score history and clear it.
- If you pass `--host 0.0.0.0` or run it in Docker, keep it on a trusted network such as your home or a classroom. Don't expose it to the internet without authentication in front of it.

Protections already in place:

- Static files are served only from the game's own folder, and only for known file types.
- Request bodies are limited to 4 KB and must be JSON.
- Race results are checked on the server, and impossible times are rejected.
- A strict Content Security Policy blocks inline scripts, outside requests and framing.
- Saved data is always shown as text, never inserted as HTML.
