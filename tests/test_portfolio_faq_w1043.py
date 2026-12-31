"""PORTFOLIO-FAQ (W1043): benchmarks, reproducibility, licenses — all grounded."""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FAQ = REPO / "docs" / "PORTFOLIO-FAQ.md"

HYPE = ("revolutionary", "game-changing", "cutting-edge", "best-in-class",
        "world-class", "state-of-the-art", "unparalleled", "groundbreaking")


def _text() -> str:
    return FAQ.read_text(encoding="utf-8")


def test_faq_covers_benchmarks_reproducibility_licenses():
    text = _text()
    for heading in ("## Benchmarks", "## Reproducibility", "## Licenses"):
        assert heading in text, heading
    for fact in ("8/8", "0/8", "under 5 ms", "MIT", "Apache-2.0",
                 "tests/test_agent_eval_forensics.py",
                 "PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md"):
        assert fact in text, fact


def test_faq_license_claims_match_license_files():
    assert "MIT License" in (REPO / "LICENSE").read_text()
    assert "Copyright (c) 2026 Jonathon" in (REPO / "LICENSE").read_text()
    oss = (REPO / "site" / "oss-tools" / "LICENSE").read_text()
    assert "MIT License" in oss and "Jonathon Henderson" in oss
    assert (REPO / "docs" / "EVAL-SYSTEMS-OVERVIEW.md").is_file()


def test_faq_neutral_and_leak_free():
    text = _text()
    assert not [w for w in HYPE if w in text.lower()]
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", text)
    assert not re.search(r"\b(?:api[_-]?key|secret|token)\s*[:=]\s*\S+", text.lower())
