"""Allow ``python -m cedar_keys``."""

from cedar_keys.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
