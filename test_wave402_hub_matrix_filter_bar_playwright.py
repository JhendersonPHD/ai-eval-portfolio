"""Wave 402 (2026-12-24) — hub #oss-compare-matrix: keyboard-navigable zero-CDN filter bar.

Laws:
  F1 Structure: #ocm-filters (role=group) and #ocm-count (role=status,
     aria-live=polite) live inside #oss-compare-matrix before the table
     wrapper, with exactly the four toggle buttons All / Launch Ready /
     Blocked / With Video (WAI-ARIA 1.3 toggle-button pattern,
     w3c.github.io/aria/), exclusive aria-pressed, and load-derived
     counts baked into the labels ("All (8)" …) so they cannot drift
     from the table.
  F2 Readiness parity: every row's data-ocm-status matches its
     LAUNCH-READINESS.md verdict (7 ready / 1 blocked = mcp-firewall-scan)
     and data-ocm-video="1" iff the row's clip cell links a .mp4.
  F3 Behaviour: Launch Ready hides exactly mcp-firewall-scan; Blocked shows
     exactly it; With Video shows all 8; All restores 8 — the live count
     reads "Showing N of 8 tools" after every filter.
  F4 Keyboard: focusing a pill and pressing Enter applies the filter
     (native button semantics — no pointer required).
  F5 Zero-CDN + tap targets: every network request on the page is file://
     and all four pills are >= 44x44px at a 390-wide viewport.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
HUB = SITE / "oss-tools-hub.html"
READINESS = SITE / "oss-tools" / "LAUNCH-READINESS.md"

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

FILTER_VALUES = ["all", "ready", "blocked", "video"]

_ROW_JS = """() => Array.from(document.querySelectorAll('#ocm-body tr')).map(r => {
      const nameA = r.querySelector('th[scope=row] a.ocm-name');
      const tds = r.querySelectorAll('td');
      const clipA = tds[2] && tds[2].querySelector('a');
      return {
        tool: nameA ? nameA.getAttribute('href').split('/')[1] : null,
        status: r.getAttribute('data-ocm-status'),
        video: r.getAttribute('data-ocm-video'),
        clip: clipA ? clipA.getAttribute('href') : null,
      };
    })"""


def _readiness_verdicts() -> dict[str, str]:
    """Parse LAUNCH-READINESS.md master table -> {tool_id: "ready"|"blocked"} (matrix subset)."""
    out: dict[str, str] = {}
    pat = re.compile(r"\| \[`([a-z0-9-]+)`\]\([^)]*\) \| `([^`]+)` \| ([^|]+) \|")
    for line in READINESS.read_text(encoding="utf-8").splitlines():
        m = pat.match(line.strip())
        if not m:
            continue
        tid, _version, verdict = m.groups()
        v = verdict.strip().strip("`").strip()
        if "LAUNCH READY" in v:
            out[tid] = "ready"
        elif "BLOCKED" in v:
            out[tid] = "blocked"
    return {k: v for k, v in out.items() if k in EXPECTED_ORDER}


READINESS_VERDICTS = _readiness_verdicts()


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


def _pressed(page) -> list[str]:
    return page.evaluate(
        """() => Array.from(document.querySelectorAll('#ocm-filters button'))
                .map(b => b.getAttribute('aria-pressed'))"""
    )


def test_filter_bar_structure_and_aria(hub_page):
    page, errors, _ = hub_page
    struct = page.evaluate(
        """() => {
          const sec = document.getElementById('oss-compare-matrix');
          const bar = document.getElementById('ocm-filters');
          const count = document.getElementById('ocm-count');
          const wrap = sec.querySelector('.ocm-wrap');
          return {
            inSection: sec.contains(bar) && sec.contains(count),
            wrapAfterBar: !!(bar && wrap &&
              (bar.compareDocumentPosition(wrap) & Node.DOCUMENT_POSITION_FOLLOWING)),
            groupLabel: bar.getAttribute('aria-label'),
            countLive: count.getAttribute('aria-live'),
            countRole: count.getAttribute('role'),
            buttons: Array.from(bar.querySelectorAll('button')).map(b => ({
              value: b.getAttribute('data-ocm-filter'),
              pressed: b.getAttribute('aria-pressed'),
              label: b.textContent.trim(),
            })),
          };
        }"""
    )
    assert struct["inSection"], "filter bar + count must live inside #oss-compare-matrix"
    assert struct["wrapAfterBar"], "filter bar must sit above the table wrapper"
    assert struct["groupLabel"] and "filter" in struct["groupLabel"].lower()
    assert struct["countLive"] == "polite"
    assert struct["countRole"] == "status"
    assert [b["value"] for b in struct["buttons"]] == FILTER_VALUES
    assert struct["buttons"][0]["pressed"] == "true"
    assert all(b["pressed"] == "false" for b in struct["buttons"][1:])
    # Load-derived counts: labels carry the DOM-derived numbers, never stale text.
    labels = {b["value"]: b["label"] for b in struct["buttons"]}
    assert labels["all"] == "All (8)"
    assert labels["ready"] == "Launch Ready (7)"
    assert labels["blocked"] == "Blocked (1)"
    assert labels["video"] == "With Video (8)"
    assert not errors, f"console errors: {errors}"


def test_row_data_parity_with_readiness_md(hub_page):
    page, _, _ = hub_page
    assert len(READINESS_VERDICTS) == 8, "LAUNCH-READINESS.md must audit all 8 matrix tools"
    rows = page.evaluate(_ROW_JS)
    assert [r["tool"] for r in rows] == EXPECTED_ORDER
    for r in rows:
        assert r["status"] == READINESS_VERDICTS[r["tool"]], f"status drift: {r}"
        assert (r["video"] == "1") == ((r["clip"] or "").endswith(".mp4")), f"video drift: {r}"
    assert sum(1 for r in rows if r["status"] == "ready") == 7
    assert sum(1 for r in rows if r["status"] == "blocked") == 1


def test_filter_behaviour_and_live_count(hub_page):
    page, _, _ = hub_page

    def click(f: str) -> None:
        page.click(f'#ocm-filters button[data-ocm-filter="{f}"]')
        page.wait_for_timeout(60)

    click("ready")
    assert _visible_tools(page) == [t for t in EXPECTED_ORDER if t != "mcp-firewall-scan"]
    assert page.text_content("#ocm-count").strip() == "Showing 7 of 8 tools"
    assert _pressed(page) == ["false", "true", "false", "false"]

    click("blocked")
    assert _visible_tools(page) == ["mcp-firewall-scan"]
    assert page.text_content("#ocm-count").strip() == "Showing 1 of 8 tools"
    assert _pressed(page) == ["false", "false", "true", "false"]

    click("video")
    assert _visible_tools(page) == EXPECTED_ORDER
    assert page.text_content("#ocm-count").strip() == "Showing 8 of 8 tools"

    click("all")
    assert _visible_tools(page) == EXPECTED_ORDER
    assert page.text_content("#ocm-count").strip() == "Showing 8 of 8 tools"
    assert _pressed(page) == ["true", "false", "false", "false"]


def test_filter_keyboard_enter(hub_page):
    page, _, _ = hub_page
    btn = page.locator('#ocm-filters button[data-ocm-filter="blocked"]')
    btn.focus()
    page.keyboard.press("Enter")
    page.wait_for_timeout(60)
    assert _visible_tools(page) == ["mcp-firewall-scan"]
    assert page.text_content("#ocm-count").strip() == "Showing 1 of 8 tools"
    assert _pressed(page) == ["false", "false", "true", "false"]


def test_filter_zero_cdn_and_tap_targets():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        requests: list[str] = []
        page.on("request", lambda r: requests.append(r.url))
        page.goto(HUB.as_uri())
        page.wait_for_timeout(400)
        remote = [u for u in requests if not u.startswith("file://")]
        assert not remote, f"zero-CDN broken: non-file requests {remote}"
        sizes = page.evaluate(
            """() => Array.from(document.querySelectorAll('#ocm-filters button')).map(b => {
                  const r = b.getBoundingClientRect();
                  return { w: r.width, h: r.height };
                })"""
        )
        assert len(sizes) == 4
        assert all(s["w"] >= 44 and s["h"] >= 44 for s in sizes), f"tap targets < 44px: {sizes}"
        browser.close()
