"""Command-line entry point: ``cedar-keys`` or ``python -m cedar_keys``."""

from __future__ import annotations

import argparse
import logging
import os
import sys
import threading
import webbrowser
from pathlib import Path
from typing import Optional, Sequence

from cedar_keys import __version__
from cedar_keys.game import PassageError, load_passages
from cedar_keys.server import GameServer
from cedar_keys.storage import ScoreStore

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000
PORT_ATTEMPTS = 10
DEFAULT_PASSAGES = Path(__file__).resolve().parent / "data" / "passages.txt"


def default_data_dir() -> Path:
    """Where scores are kept: ``$CEDAR_KEYS_DATA`` or ``~/.cedar-keys``."""
    env = os.environ.get("CEDAR_KEYS_DATA")
    return Path(env).expanduser() if env else Path.home() / ".cedar-keys"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cedar-keys",
        description="Cedar Keys: a Lebanese-themed typing speed game in your browser.",
    )
    parser.add_argument(
        "--host",
        default=os.environ.get("CEDAR_KEYS_HOST", DEFAULT_HOST),
        help=f"address to listen on (default: {DEFAULT_HOST}; use 0.0.0.0 inside Docker)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("CEDAR_KEYS_PORT", DEFAULT_PORT)),
        help=f"port to listen on; the next {PORT_ATTEMPTS - 1} are tried if it is busy (default: {DEFAULT_PORT})",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help="folder for scores.csv (default: $CEDAR_KEYS_DATA or ~/.cedar-keys)",
    )
    parser.add_argument(
        "--passages",
        type=Path,
        default=DEFAULT_PASSAGES,
        help="custom passages file, one passage per line",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="do not open a browser window automatically",
    )
    parser.add_argument("--verbose", action="store_true", help="log every request")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def create_server(host: str, port: int, passages_path: Path, data_dir: Path) -> GameServer:
    """Load passages and bind the server, trying a few ports if needed."""
    passages = load_passages(passages_path)
    store = ScoreStore(data_dir / "scores.csv")

    last_error: Optional[OSError] = None
    for candidate in range(port, port + PORT_ATTEMPTS):
        try:
            return GameServer((host, candidate), passages, store)
        except OSError as exc:
            last_error = exc
            if port == 0:
                break
    raise OSError(f"Could not listen on {host} ports {port}-{port + PORT_ATTEMPTS - 1}: {last_error}")


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(message)s",
    )

    data_dir = args.data_dir or default_data_dir()
    try:
        server = create_server(args.host, args.port, args.passages, data_dir)
    except PassageError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    host, port = server.server_address[:2]
    shown_host = "127.0.0.1" if host in ("0.0.0.0", "") else host
    url = f"http://{shown_host}:{port}"
    print(f"Cedar Keys {__version__} is running at {url}")
    print(f"Scores are saved to {server.store.path}")
    print("Press Ctrl+C to stop.", flush=True)

    if not args.no_browser:
        threading.Timer(0.4, webbrowser.open, args=(url,)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nMa3 el salameh! Server stopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
