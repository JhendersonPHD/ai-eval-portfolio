"""``python -m prompt_injection_arena`` entry point."""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
