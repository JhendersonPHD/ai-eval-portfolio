"""Entry point: python3 -m inference_roi."""
import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
