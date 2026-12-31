"""Wave 1450: detail panel + filters live in the builder, not hand-edited HTML.

Wave 1447's regen dropped the hand-edited detail panel (TOOL_STUDIES,
showToolDetail/showHookDetail, filter chips) because the builder never
had them. This test locks the port: builder source carries the panel,
the shipped HTML is exactly builder output, and the filter/detail
wiring is present in both.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
HTML = (REPO / "site" / "architecture-map.html").read_text(encoding="utf-8")
BUILDER = (REPO / "scripts" / "build_architecture_map.py").read_text(encoding="utf-8")

MARKERS = [
    'id="am-detail"', "TOOL_STUDIES", "TOOL_CAT", "showToolDetail",
    "showHookDetail", "applyFilters", 'data-layer-filter="hooks"',
    'data-cat-filter="Judge"', "Case-study cross-links",
    "TOOL_STUDIES[id]", "TOOL_STUDIES[owner]",
]


def test_builder_carries_detail_panel_and_filters():
    for marker in MARKERS:
        assert marker in BUILDER, marker


def test_shipped_html_carries_detail_panel_and_filters():
    for marker in MARKERS:
        assert marker in HTML, marker


def test_shipped_html_is_exactly_builder_output():
    result = subprocess.run(
        [sys.executable, "scripts/build_architecture_map.py", "--check"],
        cwd=REPO, capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
