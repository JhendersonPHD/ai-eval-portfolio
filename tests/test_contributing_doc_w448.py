"""Wave 448: docs/CONTRIBUTING.md contributor notes.

Concise (<=160 lines), single h1, h1->h2 outline, MIT + Apache-2.0
licenses named, stdlib/deterministic/zero-leak rules, pytest command,
sitemap rule, no consulting copy, linked paths exist.
"""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DOC = REPO / "docs" / "CONTRIBUTING.md"
TEXT = DOC.read_text(encoding="utf-8")
LINES = TEXT.splitlines()

BANNED = ["consulting", "sow", "glassthorn", "l2", "fleet", "probate", "cwu",
          "todo", "tbd", "lorem"]


def test_concise_single_h1_clean_outline():
    assert len(LINES) <= 160, f"doc is {len(LINES)} lines"
    assert len(re.findall(r"^# ", TEXT, re.M)) == 1
    assert TEXT.startswith("# Contributing")
    levels = [len(m.group(1)) for m in re.finditer(r"^(#+) ", TEXT, re.M)]
    assert levels and levels[0] == 1
    assert all(level <= 2 for level in levels), levels
    assert all(b <= a + 1 for a, b in zip(levels, levels[1:])), levels


def test_licenses_and_rules_present():
    for fact in ("MIT", "Apache-2.0", "stdlib", "Deterministic",
                 "Zero-leak", "allow_nan=False", "python3 -m pytest -q",
                 "sitemap.xml", "ISO-8601", "file://"):
        assert fact in TEXT, fact


def test_clean_copy_and_linked_paths_exist():
    lowered = TEXT.lower()
    for term in BANNED:
        assert not re.search(rf"\b{term}\b", lowered), term
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", TEXT)
    for target in re.findall(r"\]\(([^)]+)\)", TEXT):
        if target.startswith("http") or target.startswith("#"):
            continue
        assert (DOC.parent / target).resolve().exists(), target
    assert "TODO" not in TEXT and "FIXME" not in TEXT
