#!/usr/bin/env python3
"""Run Cedar Keys straight from a downloaded copy, without installing it.

    python3 play.py

Any command-line options are passed through, for example:

    python3 play.py --port 9000 --no-browser
"""

from cedar_keys.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
