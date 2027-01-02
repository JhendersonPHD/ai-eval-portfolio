"""Entrypoint for `python3 -m tools.grant_tracker`."""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
