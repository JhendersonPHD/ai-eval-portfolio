"""prompt-injection-arena — deterministic offline red-team harness.

A categorized multi-turn attack taxonomy, five rule-based defenders, and
attack-success-rate (ASR) comparison metrics, rendered as dark-mode SVG
infographics. Zero credentials, zero network, zero LLM at eval time: the
"model" is a transparent policy simulation, so every number is hand-checkable.

Schema: arena-v1 (see fixtures.py for the fixture contract).
"""

__version__ = "1.0.0"
SCHEMA = "arena-v1"

from .fixtures import CATEGORIES, FIXTURES, ROLES  # noqa: E402,F401
from .defenses import DEFENSES  # noqa: E402,F401
from .analyzer import run_arena  # noqa: E402,F401
