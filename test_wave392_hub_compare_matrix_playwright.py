"""Wave 392 (2026-12-23) — hub #oss-compare-matrix: responsive dark-theme comparison matrix.

The new section on site/oss-tools-hub.html is a static (zero-script) responsive
comparison table over ALL EIGHT OSS eval tools. Every row links four in-tree
targets: package README, TUTORIAL.md, the 12s hook MP4, and the interactive
deep-dive page. The Verified column (version / pytest count / launch verdict)
is derived from oss-tools/LAUNCH-READINESS.md — the pinned law re-parses that
audit and compares it against the rendered page, so the table cannot drift
from the source of truth.

Pinned laws:
  1. (both viewports) Section exists; exactly 8 rows; tool order matches the
     hub's featured-first order; each row carries README + tutorial + mp4 +
     deep-dive links; verdict/version/tests match LAUNCH-READINESS.md.
  2. (disk) Every href resolves inside site/ (air-gap: no ../../ escapes).
  3. (mobile 390x844) ZERO page-level horizontal overflow — the table scrolls
     inside .ocm-wrap (wrap scrollWidth > clientWidth proves the internal
     scroll is live); every matrix link tap target >= 44x44 px.
  4. (both viewports) Zero console errors on load.
  5. Dark theme (html[data-theme="dark"]) and zero-CDN (no http(s) href/src
     anywhere inside the section markup).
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

VIEWPORTS = [
    pytest.param({"width": 390, "height": 844}, id="mobile-390x844"),
    pytest.param({"width": 1280, "height": 720}, id="desktop-1280x720"),
]


def _readiness_rows() -> dict[str, dict[str, str]]:
    """Parse LAUNCH-READINESS.md master table -> {id: {version, tests, verdict}}."""
    out: dict[str, dict[str, str]] = {}
    pat = re.compile(
        r"\| \[`([a-z0-9-]+)`\]\([^)]*\) \| `([^`]+)` \| ([^|]+) \|.*\|[^|]*`(\d+) passed`"
    )
    for line in READINESS.read_text(encoding="utf-8").splitlines():
        m = pat.match(line.strip())
        if m:
            tid, version, verdict, tests = m.groups()
            out[tid] = {
                "version": version,
                "tests": tests,
                "verdict": verdict.strip().strip("`").strip().lstrip("\u2713\u2716 ").strip(),
            }
    return out


READINESS_ROWS = _readiness_rows()


@pytest.fixture(params=VIEWPORTS)
def hub_page(request):
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport=request.param)
        errors: list[str] = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto(HUB.as_uri())
        page.wait_for_timeout(400)
        yield page, errors, request.param
        browser.close()


def test_matrix_rows_and_readiness_parity(hub_page):
    page, _, _ = hub_page
    assert len(READINESS_ROWS) == 8, "LAUNCH-READINESS.md must audit all 8 tools"
    rows = page.evaluate(
        """() => Array.from(document.querySelectorAll('#oss-compare-matrix #ocm-body tr'))
                .map(r => ({
                  tool: r.querySelector('th[scope=row] a.ocm-name').textContent.trim(),
                  ver: r.querySelector('td.ocm-ver').textContent.trim(),
                  hrefs: Array.from(r.querySelectorAll('a')).map(a => a.getAttribute('href')),
                }))"""
    )
    assert [r["tool"] for r in rows] == [
        t + ("featured" if t in ("mcp-firewall-scan", "agent-zombie-trace") else "")
        for t in EXPECTED_ORDER
    ]
    for r in rows:
        tid = r["tool"].replace("featured", "").strip()
        assert tid in READINESS_ROWS, f"{tid} missing from LAUNCH-READINESS.md"
        exp = READINESS_ROWS[tid]
        ver = r["ver"]
        assert f"v{exp['version']}" in ver, f"{tid}: version drift {ver!r} vs {exp['version']}"
        assert f"{exp['tests']} tests" in ver, f"{tid}: test-count drift {ver!r}"
        verdict_cell = ver.split("\u00b7")[-1].strip()
        assert verdict_cell == exp["verdict"], (
            f"{tid}: verdict drift {verdict_cell!r} vs {exp['verdict']!r}"
        )
        # 4 links per row: README, tutorial, mp4 clip, deep-dive
        hrefs = r["hrefs"]
        assert len(hrefs) == 4, f"{tid}: expected 4 links, got {hrefs}"
        assert hrefs[0] == f"oss-tools/{tid}/README.md"
        assert hrefs[1].endswith("TUTORIAL.md") and hrefs[1].startswith(f"oss-tools/{tid}/")
        assert hrefs[2] == f"media/hooks/{tid}-hook-12s.mp4"
        assert hrefs[3].endswith(".html")


def test_matrix_links_resolve_in_tree():
    text = HUB.read_text(encoding="utf-8")
    sec = text.split('<section id="oss-compare-matrix"')[1].split("</section>")[0]
    hrefs = re.findall(r'href="([^"]+)"', sec)
    assert len(hrefs) >= 33, f"expected >= 33 in-tree links (8 rows x 4 + prov), got {len(hrefs)}"
    missing = [h for h in hrefs if not (SITE / h).exists()]
    assert not missing, f"unresolved hrefs: {missing}"
    assert not any(h.startswith("../") for h in hrefs), "air-gap: no ../../ escapes in the matrix"


def test_matrix_responsive_dark_zero_cdn(hub_page):
    page, errors, viewport = hub_page
    assert page.evaluate("() => document.documentElement.dataset.theme") == "dark"
    sec_html = page.evaluate("() => document.getElementById('oss-compare-matrix').outerHTML")
    assert "http://" not in sec_html and "https://" not in sec_html, (
        "zero-CDN: no external URLs inside the matrix section"
    )
    assert not errors, f"console errors: {errors}"
    if viewport["width"] == 390:
        overflow = page.evaluate(
            """() => ({
                 page: document.documentElement.scrollWidth - window.innerWidth,
                 wrapScroll: (() => { const w = document.querySelector('.ocm-wrap');
                                      return w.scrollWidth - w.clientWidth; })(),
               })"""
        )
        assert overflow["page"] <= 1, f"page-level horizontal overflow {overflow['page']}px at 390"
        assert overflow["wrapScroll"] > 0, "matrix table must scroll INSIDE .ocm-wrap at 390"
        small = page.evaluate(
            """() => Array.from(document.querySelectorAll('#oss-compare-matrix a'))
                    .map(a => { const b = a.getBoundingClientRect();
                                return [a.textContent.trim().slice(0, 24), b.width, b.height]; })
                    .filter(x => x[1] < 44 || x[2] < 44)"""
        )
        assert not small, f"tap targets < 44px at 390: {small}"


def test_matrix_screenshot(hub_page, tmp_path):
    page, _, viewport = hub_page
    tag = f"{viewport['width']}x{viewport['height']}"
    out = tmp_path / "wave392-hub-compare-matrix"
    out.mkdir(parents=True, exist_ok=True)
    page.locator("#oss-compare-matrix").screenshot(path=str(out / f"matrix-{tag}.png"))
    page.screenshot(path=str(out / f"hub-{tag}-full.png"))
    assert (out / f"matrix-{tag}.png").stat().st_size > 1000
