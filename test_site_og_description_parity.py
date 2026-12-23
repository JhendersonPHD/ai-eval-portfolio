#!/usr/bin/env python3
"""ft5 W383/W384 og:description parity pin (restored: W383's write was lost).

Law: every ``site/*.html`` page's ``og:description`` is non-empty and
pairwise DISTINCT — the W383 incident was 23 pages sharing one boilerplate
``The open-source evaluation shelf ... canonical evidence ladder, shipped``
description, so social cards were indistinguishable. Boilerplate string is
banned outright; uniqueness is re-derived from the live surface each run
(no frozen date/state).
Stdlib-only, read-only, hermetic.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"
BOILERPLATE = "canonical evidence ladder, shipped"
OG_DESC = re.compile(
    r'<meta\s+property="og:description"\s+content="([^"]*)"', re.IGNORECASE)


def _descriptions():
    out = {}
    for path in sorted(SITE.glob("*.html")):
        text = path.read_text()
        for match in OG_DESC.finditer(text):
            out.setdefault(path.name, []).append(match.group(1))
    return out


def test_every_page_with_og_description_is_nonempty():
    for name, values in _descriptions().items():
        for value in values:
            assert value.strip(), "%s has empty og:description" % name


def test_og_descriptions_are_pairwise_distinct():
    seen = {}
    for name, values in _descriptions().items():
        for value in values:
            key = value.strip()
            assert key not in seen, (
                "duplicate og:description on %s and %s: %s"
                % (name, seen[key], key[:80]))
            seen[key] = name


def test_boilerplate_description_is_gone():
    for name, values in _descriptions().items():
        for value in values:
            assert BOILERPLATE not in value, (
                "%s still carries the W383 boilerplate" % name)


def test_og_description_surface_is_nonempty():
    assert _descriptions(), "no og:description found on any site page"