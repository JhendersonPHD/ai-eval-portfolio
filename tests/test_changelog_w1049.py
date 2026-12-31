"""CHANGELOG (W1049): v1 covers Roofline, Forensics, eval tiers — verified facts only."""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
LOG = REPO / "docs" / "CHANGELOG.md"

HYPE = ("revolutionary", "game-changing", "cutting-edge", "best-in-class",
        "world-class", "state-of-the-art", "unparalleled", "groundbreaking")


def _text() -> str:
    return LOG.read_text(encoding="utf-8")


def test_changelog_sections_and_v1_date():
    text = _text()
    for heading in ("## Unreleased", "## v1 — 2026-12-31",
                    "### Roofline Lab", "### Forensics Lab",
                    "### Eval tiers and gates"):
        assert heading in text, heading


def test_changelog_facts_match_receipts():
    text = _text()
    for fact in ("8/8", "0/8", "1.4–4.2 ms", "18 MIT-licensed",
                 "22 tests", "20–50", "1,000+", "NVFP4", "DFlash-2"):
        assert fact in text, fact
    for rel in ("site/llm-serving-roofline-lab.html",
                "site/agent-eval-forensics-lab.html",
                "docs/RELEASE-NOTES-V1.md", "docs/PORTFOLIO-FAQ.md",
                "docs/CASE-STUDY-INDEX.md"):
        assert rel in text and (REPO / rel).is_file(), rel


def test_changelog_neutral_and_leak_free():
    text = _text()
    assert not [w for w in HYPE if w in text.lower()]
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", text)
    assert not re.search(r"\b(?:api[_-]?key|secret|token)\s*[:=]\s*\S+", text.lower())
    assert "PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md" in text
