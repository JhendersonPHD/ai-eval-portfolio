"""Release notes v1 (W1040): both flagship labs, verified claims, no hype/leaks."""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
NOTES = REPO / "docs" / "RELEASE-NOTES-V1.md"

HYPE = ("revolutionary", "game-changing", "cutting-edge", "best-in-class",
        "world-class", "state-of-the-art", "unparalleled", "groundbreaking")


def _text() -> str:
    return NOTES.read_text(encoding="utf-8")


def test_release_notes_exist_and_name_both_labs_with_real_paths():
    assert NOTES.is_file()
    text = _text()
    for path in ("site/llm-serving-roofline-lab.html",
                 "site/agent-eval-forensics-lab.html"):
        assert path in text, path
        assert (REPO / path).is_file(), path


def test_release_notes_carry_verified_forensics_claims():
    text = _text()
    assert "8/8" in text and "0/8" in text
    assert "under 5 ms" in text


def test_release_notes_are_neutral_and_leak_free():
    text = _text()
    lowered = text.lower()
    assert not [w for w in HYPE if w in lowered]
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", text)
    assert not re.search(r"\b(?:api[_-]?key|secret|token)\s*[:=]\s*\S+", lowered)
    assert "PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md" in text
    assert (REPO / "PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md").is_file()
