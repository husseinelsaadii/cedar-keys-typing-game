"""A small, dependency-free HTTP server for the game.

Routes
------
``GET  /``                     the game page
``GET  /static/<file>``        CSS, JavaScript, fonts and icons
``GET  /api/levels``           the difficulty levels and their passage counts
``GET  /api/passage``          a random passage (``?level=`` and ``?exclude=3,17,8`` optional)
``POST /api/results``          score and save a finished race
``GET  /api/scores``           recent results and summary stats (``?limit=`` optional)
``DELETE /api/scores``         clear the score history
``GET  /healthz``              liveness check
"""

from __future__ import annotations

import json
import logging
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Optional
from urllib.parse import parse_qs, urlsplit

from cedar_keys import __version__
from cedar_keys.game import LEVEL_KEYS, LEVELS, Passage, count_by_level, parse_id_list, pick_passage, score_race
from cedar_keys.storage import ScoreStore

log = logging.getLogger("cedar_keys")

STATIC_DIR = Path(__file__).resolve().parent / "static"
MAX_BODY_BYTES = 4096
STATIC_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".woff2": "font/woff2",
    ".png": "image/png",
    ".ico": "image/x-icon",
}
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; style-src 'self'; "
        "script-src 'self'; font-src 'self'; connect-src 'self'; "
        "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    ),
}


class GameServer(ThreadingHTTPServer):
    """HTTP server that carries the passages and score store for its handlers."""

    daemon_threads = True

    def __init__(self, address: tuple[str, int], passages: list[Passage], store: ScoreStore):
        self.passages = passages
        self.passages_by_id = {p.id: p for p in passages}
        self.level_counts = count_by_level(passages)
        self.store = store
        super().__init__(address, GameHandler)


class GameHandler(BaseHTTPRequestHandler):
    """Routes browser requests to the game."""

    server: GameServer
    server_version = f"CedarKeys/{__version__}"
    sys_version = ""

    # ------------------------------------------------------------------ routing

    def do_GET(self) -> None:  # noqa: N802 (name required by BaseHTTPRequestHandler)
        url = urlsplit(self.path)
        query = parse_qs(url.query)
        path = url.path

        if path in ("/", "/index.html"):
            self._send_static("index.html")
        elif path.startswith("/static/"):
            self._send_static(path[len("/static/") :])
        elif path == "/favicon.ico":
            self._send_static("favicon.svg")
        elif path == "/api/levels":
            counts = self.server.level_counts
            self._send_json({"levels": [level.to_dict(counts[level.key]) for level in LEVELS]})
        elif path == "/api/passage":
            self._get_passage(query)
        elif path == "/api/scores":
            self._get_scores(query)
        elif path == "/healthz":
            self._send_json({"status": "ok", "version": __version__})
        else:
            self._send_error(HTTPStatus.NOT_FOUND, "Not found")

    def do_POST(self) -> None:  # noqa: N802
        if urlsplit(self.path).path == "/api/results":
            self._post_result()
        else:
            self._send_error(HTTPStatus.NOT_FOUND, "Not found")

    def do_DELETE(self) -> None:  # noqa: N802
        if urlsplit(self.path).path == "/api/scores":
            self.server.store.clear()
            self._send_json({"cleared": True})
        else:
            self._send_error(HTTPStatus.NOT_FOUND, "Not found")

    # ------------------------------------------------------------------ API

    def _get_passage(self, query: dict[str, list[str]]) -> None:
        level = _first(query, "level")
        if level is not None and level not in LEVEL_KEYS:
            self._send_error(HTTPStatus.BAD_REQUEST, f"Unknown level. Use one of: {', '.join(LEVEL_KEYS)}")
            return
        exclude = parse_id_list(_first(query, "exclude"))
        passage = pick_passage(self.server.passages, level=level, exclude=exclude)
        self._send_json(passage.to_dict())

    def _get_scores(self, query: dict[str, list[str]]) -> None:
        limit = _int_or_none(_first(query, "limit"))
        limit = 10 if limit is None else min(max(limit, 1), 100)
        store = self.server.store
        self._send_json({"recent": store.recent(limit), "stats": store.stats()})

    def _post_result(self) -> None:
        data = self._read_json()
        if data is None:
            return

        try:
            passage_id = int(data["passage_id"])
            seconds = float(data["seconds"])
            mistakes = int(data["mistakes"])
        except (KeyError, TypeError, ValueError):
            self._send_error(
                HTTPStatus.BAD_REQUEST,
                "Send passage_id (integer), seconds (number) and mistakes (integer)",
            )
            return

        passage = self.server.passages_by_id.get(passage_id)
        if passage is None:
            self._send_error(HTTPStatus.BAD_REQUEST, "Unknown passage_id")
            return

        try:
            result = score_race(passage, seconds, mistakes)
        except ValueError as exc:
            self._send_error(HTTPStatus.UNPROCESSABLE_ENTITY, str(exc))
            return

        store = self.server.store
        previous_best = store.best_wpm(result.level)
        store.add(result)
        payload = result.to_dict()
        payload["personal_best"] = result.wpm > previous_best
        payload["previous_best"] = previous_best
        self._send_json(payload, HTTPStatus.CREATED)

    # ------------------------------------------------------------------ helpers

    def _read_json(self) -> Optional[dict[str, Any]]:
        # Requiring a JSON content type stops other websites from posting
        # fake scores with a plain HTML form (browsers preflight JSON requests).
        content_type = self.headers.get("Content-Type", "").split(";")[0].strip().lower()
        if content_type != "application/json":
            self._send_error(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "Content-Type must be application/json")
            return None
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if length <= 0:
            self._send_error(HTTPStatus.BAD_REQUEST, "Request body is required")
            return None
        if length > MAX_BODY_BYTES:
            self._send_error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "Request body is too large")
            return None
        try:
            data = json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._send_error(HTTPStatus.BAD_REQUEST, "Request body must be valid JSON")
            return None
        if not isinstance(data, dict):
            self._send_error(HTTPStatus.BAD_REQUEST, "Request body must be a JSON object")
            return None
        return data

    def _send_static(self, name: str) -> None:
        target = (STATIC_DIR / name).resolve()
        if STATIC_DIR not in target.parents or target.suffix not in STATIC_TYPES or not target.is_file():
            self._send_error(HTTPStatus.NOT_FOUND, "Not found")
            return
        content_type = STATIC_TYPES.get(target.suffix) or mimetypes.guess_type(target.name)[0]
        cache = "no-cache" if target.suffix in (".html", ".js", ".css") else "public, max-age=86400"
        self._send_bytes(target.read_bytes(), content_type or "application/octet-stream", cache=cache)

    def _send_json(self, payload: Any, status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload).encode("utf-8")
        self._send_bytes(body, "application/json; charset=utf-8", status=status, cache="no-store")

    def _send_error(self, status: HTTPStatus, message: str) -> None:
        self._send_json({"error": message}, status)

    def _send_bytes(
        self,
        body: bytes,
        content_type: str,
        status: HTTPStatus = HTTPStatus.OK,
        cache: str = "no-store",
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        for header, value in SECURITY_HEADERS.items():
            self.send_header(header, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        log.debug("%s - %s", self.address_string(), format % args)


def _first(query: dict[str, list[str]], key: str) -> Optional[str]:
    values = query.get(key)
    return values[0] if values else None


def _int_or_none(value: Optional[str]) -> Optional[int]:
    try:
        return int(value) if value is not None else None
    except ValueError:
        return None
