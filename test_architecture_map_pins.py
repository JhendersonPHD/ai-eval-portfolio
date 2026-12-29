"""Wave 189 pins — architecture-map component cards + case-study cross-links.

Static pins over the shipped HTML: 8 tool nodes, every TOOL_STUDIES
cross-link resolves to a real file on disk, and the detail panel wires
the cross-links for both tool and hook selections.
"""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent
HTML = REPO / "site" / "architecture-map.html"

TOOLS = [
    "agent-zombie-trace", "cua-ruler-bench", "h3-video-eval",
    "jepa-occlusion-probe", "judge-drift-check", "kv-slo-bench",
    "mcp-firewall-scan", "rag-injection-fuzz",
]


def _studies():
    text = HTML.read_text(encoding="utf-8")
    block = re.search(r"var TOOL_STUDIES = \{(.*?)\n  \};", text, re.S).group(1)
    return {tool: (label, href) for tool, label, href in re.findall(r"'([^']+)': \{ label: '([^']+)', href: '([^']+)' \}", block)}


def test_eight_tool_nodes_with_categories():
    text = HTML.read_text(encoding="utf-8")
    for tool in TOOLS:
        assert f'data-tool="{tool}"' in text, tool
    assert len(re.findall(r'class="am-tool" data-tool=', text)) == 8
    for tool in TOOLS:
        assert f"'{tool}':" in text  # TOOL_CAT entry


def test_every_tool_has_a_resolving_case_study_link():
    studies = _studies()
    assert set(studies) == set(TOOLS)
    for tool, (label, href) in studies.items():
        assert label.startswith("Case study:"), tool
        assert (REPO / "site" / href).is_file(), f"{tool} -> {href} missing"


def test_detail_panel_renders_cross_links_for_tools_and_hooks():
    text = HTML.read_text(encoding="utf-8")
    assert "Case-study cross-links" in text
    assert "TOOL_STUDIES[id]" in text and "TOOL_STUDIES[owner]" in text
    assert 'id="am-detail-links"' in text
    # Filters still present (layer + category) — regression guard.
    assert 'data-layer-filter="hooks"' in text and 'data-cat-filter="Judge"' in text
