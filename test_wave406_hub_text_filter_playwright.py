"""Wave 406 (2026-12-24) — hub #oss-compare-matrix: instant text filter (#ocm-search).

Laws:
  T1 Structure: #ocm-search (type=search) lives inside #oss-compare-matrix
     immediately after #ocm-filters (its next element sibling), carries an
     aria-label, aria-controls="ocm-body", aria-describedby="ocm-count";
     the page stays zero-CDN (every request file://) with no console errors.
  T2 Name matching: typing a tool-name substring via the KEYBOARD filters to
     exactly that row and updates the live count ("Showing 1 of 8 tools").
  T3 Summary + category matching: the query hits the suite-tool summary
     (desc) and category (cat/cat_label) from window.__OSS_SUITE__ —
     "security"/"Security" -> the two security tools, "ttft" (lower-case
     against an upper-case desc token) -> kv-slo-bench only.
  T4 Combination law: a row shows iff the active pill matches AND the query
     matches — Blocked + "kv-slo" -> 0 rows; Blocked + "firewall" -> the
     blocked tool; All restores 8.
  T5 Escape-to-clear: Escape empties the input and restores all 8 rows +
     the "Showing 8 of 8 tools" count (deterministic across browsers).
  T6 Tap target: the input is >= 44px tall at a 390-wide viewport (W402
     F5 tap-target convention extended to the new control).
"""
from __future__ import annotations

from pathlib import Path

import pytest
sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright

REPO = Path(__file__).resolve().parent
HUB = REPO / "site" / "oss-tools-hub.html"

EXPECTED_ORDER = [
    "mcp-firewall-scan",
    "agent-zombie-trace",
    "rag-injection-fuzz",
    "kv-slo-bench",
    "cua-ruler-bench",
    "judge-drift-check",
    "jepa-occlusion-probe",
    "h3-video-eval",
]


@pytest.fixture()
def hub_page():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        errors: list[str] = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        requests: list[str] = []
        page.on("request", lambda r: requests.append(r.url))
        page.goto(HUB.as_uri())
        page.wait_for_timeout(400)
        yield page, errors, requests
        browser.close()


def _visible_tools(page) -> list[str]:
    return page.evaluate(
        """() => Array.from(document.querySelectorAll('#ocm-body tr'))
                .filter(r => !r.hidden && r.getClientRects().length > 0)
                .map(r => r.querySelector('th[scope=row] a.ocm-name')
                            .getAttribute('href').split('/')[1])"""
    )


def test_search_structure_zero_cdn(hub_page):
    page, errors, requests = hub_page
    struct = page.evaluate(
        """() => {
          const sec = document.getElementById('oss-compare-matrix');
          const bar = document.getElementById('ocm-filters');
          const inp = document.getElementById('ocm-search');
          if (!inp || !bar || !sec) return null;
          return {
            inSection: sec.contains(inp),
            nextSibling: bar.nextElementSibling === inp,
            type: inp.getAttribute('type'),
            label: inp.getAttribute('aria-label'),
            controls: inp.getAttribute('aria-controls'),
            describedBy: inp.getAttribute('aria-describedby'),
          };
        }"""
    )
    assert struct is not None, "#ocm-search must exist"
    assert struct["inSection"], "search input must live inside #oss-compare-matrix"
    assert struct["nextSibling"], "search input must sit immediately beside #ocm-filters"
    assert struct["type"] == "search"
    assert struct["label"] and "category" in struct["label"].lower(), "aria-label must describe the filter"
    assert struct["controls"] == "ocm-body"
    assert struct["describedBy"] == "ocm-count"
    assert all(u.startswith("file://") for u in requests), "zero-CDN law broken"
    assert not errors, f"console errors: {errors}"


def test_name_match_via_keyboard(hub_page):
    page, _, _ = hub_page
    inp = page.locator("#ocm-search")
    inp.focus()
    page.keyboard.type("kv-slo")
    page.wait_for_timeout(80)
    assert _visible_tools(page) == ["kv-slo-bench"]
    assert page.text_content("#ocm-count").strip() == "Showing 1 of 8 tools"


def test_summary_and_category_match(hub_page):
    page, _, _ = hub_page
    # category (cat_label from __OSS_SUITE__): the two security tools
    page.fill("#ocm-search", "security")
    page.wait_for_timeout(80)
    assert _visible_tools(page) == ["mcp-firewall-scan", "rag-injection-fuzz"]
    assert page.text_content("#ocm-count").strip() == "Showing 2 of 8 tools"
    # summary (desc): lower-case query hits an upper-case desc token (TTFT)
    page.fill("#ocm-search", "ttft")
    page.wait_for_timeout(80)
    assert _visible_tools(page) == ["kv-slo-bench"]
    # category slug (cat): "world-model" -> the jepa tool only
    page.fill("#ocm-search", "world-model")
    page.wait_for_timeout(80)
    assert _visible_tools(page) == ["jepa-occlusion-probe"]


def test_pill_and_query_combine(hub_page):
    page, _, _ = hub_page
    page.click('#ocm-filters button[data-ocm-filter="blocked"]')
    page.wait_for_timeout(60)
    page.fill("#ocm-search", "kv-slo")
    page.wait_for_timeout(80)
    assert _visible_tools(page) == [], "Blocked + kv-slo must intersect to zero rows"
    assert page.text_content("#ocm-count").strip() == "Showing 0 of 8 tools"
    page.fill("#ocm-search", "firewall")
    page.wait_for_timeout(80)
    assert _visible_tools(page) == ["mcp-firewall-scan"]
    page.click('#ocm-filters button[data-ocm-filter="all"]')
    page.wait_for_timeout(80)
    page.fill("#ocm-search", "")
    page.wait_for_timeout(80)
    assert _visible_tools(page) == EXPECTED_ORDER
    assert page.text_content("#ocm-count").strip() == "Showing 8 of 8 tools"


def test_escape_clears_and_restores(hub_page):
    page, _, _ = hub_page
    page.fill("#ocm-search", "security")
    page.wait_for_timeout(80)
    assert _visible_tools(page) == ["mcp-firewall-scan", "rag-injection-fuzz"]
    inp = page.locator("#ocm-search")
    inp.focus()
    page.keyboard.press("Escape")
    page.wait_for_timeout(80)
    assert inp.input_value() == "", "Escape must empty the input"
    assert _visible_tools(page) == EXPECTED_ORDER, "Escape must restore every row"
    assert page.text_content("#ocm-count").strip() == "Showing 8 of 8 tools"


def test_tap_target_390(hub_page):
    page, _, _ = hub_page
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_timeout(120)
    box = page.locator("#ocm-search").bounding_box()
    assert box is not None and box["height"] >= 44, f"tap target too small: {box}"
