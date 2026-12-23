"""sub4 wave 260 — hub tap-target 44px floor pins.

Wave374's zero-violation tap-target law regressed at 65bc8b2 (judge-drift-check
JDT island): provenance links inside .ztb-sub / .jcc-prov / .jdt-prov /
.h3sl-prov and the .joc-sess session buttons rendered 15-31 CSS px tall at
1280x800. Fix is the hub-level `w260-tap44-css` block in site/oss-tools-hub.html,
deliberately placed OUTSIDE every island marker (RIF/JCC/JDT/HSL) so the island
byte-parity pins keep holding. Technique follows WCAG 2.5.5 target size and the
W3C working example of min-height/min-width on the links themselves:
https://www.w3.org/WAI/WCAG21/Understanding/target-size.html
https://www.w3.org/WAI/WCAG22/working-examples/css-pointer-spacing/
"""
from __future__ import annotations

from pathlib import Path

SITE = Path(__file__).resolve().parent / "site"
HUB = SITE / "oss-tools-hub.html"


def _hub_source() -> str:
    return HUB.read_text(encoding="utf-8")


def test_hub_defines_w260_tap44_style_block():
    src = _hub_source()
    assert '<style id="w260-tap44-css">' in src
    assert ".ztb-sub a,.jcc-prov a,.jdt-prov a,.h3sl-prov a" in src
    assert ".joc-sess button{min-height:44px;min-width:44px}" in src


def test_w260_block_sits_outside_island_markers():
    """The override must live after HSL-ISLAND:END so island parity pins hold."""
    src = _hub_source()
    assert src.index("<!-- HSL-ISLAND:END -->") < src.index('<style id="w260-tap44-css">')
    for marker in ("<!-- JCC-ISLAND:BEGIN -->", "<!-- JDT-ISLAND:BEGIN -->",
                   "<!-- HSL-ISLAND:BEGIN -->", "<!-- RIF-MT-ISLAND:BEGIN -->"):
        assert src.count(marker) == 1
        assert src.index(marker) < src.index('<style id="w260-tap44-css">')


def test_hub_island_and_card_structure_intact():
    src = _hub_source()
    assert src.count("<!-- JDT-ISLAND:END -->") == 1
    assert src.count("<!-- HSL-ISLAND:END -->") == 1
    for tool in ("mcp-firewall-scan", "agent-zombie-trace", "rag-injection-fuzz",
                 "kv-slo-bench", "cua-ruler-bench", "judge-drift-check",
                 "jepa-occlusion-probe", "h3-video-eval"):
        assert f'id:"{tool}"' in src, f"missing card for {tool}"


def test_playwright_hub_tap_floor_all_viewports():
    from playwright.sync_api import sync_playwright

    url = HUB.as_uri()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for viewport in ((1280, 800), (390, 844), (375, 812)):
            page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
            page.goto(url)
            page.wait_for_selector("#hub-grid .hub-btn")
            small = page.evaluate(
                """() => Array.from(document.querySelectorAll('button, a'))
                     .map(el => { const r = el.getBoundingClientRect();
                                  return {t: el.textContent.trim().slice(0, 24),
                                          w: r.width, h: r.height}; })
                     .filter(x => x.w > 0 && x.h > 0 && (x.w < 44 || x.h < 44))"""
            )
            assert small == [], f"tap targets under 44px at {viewport}: {small}"
            page.close()
        browser.close()
