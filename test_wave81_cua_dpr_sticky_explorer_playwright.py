#!/usr/bin/env python3
"""Wave 81 (mm2, 2026-12-23) — cua-ruler-bench Retina DPR 1x/1.5x/2x/3x
coordinate-offset + sticky-header explorer card: law pins + air-gap +
Playwright visual QA at 1280x720 and 375x812.

Laws:
  L1  builder is deterministic and green: --check rc 0, 48 DPR cells,
      48 offset cells (wave 94: full 1x/1.5x/2x/3x rung), zero_offset_law
      true, source sha stable.
  L2  W336 ladder laws: delta_vs_baseline == center * (dpr - 1) EXACT for
      every cell; device centers monotone per viewport ladder; containment
      census (el-help is oob on phone+tablet, visible on laptop).
  L3  W340 inverse law: device / dpr == center exactly; every offset
      group all_zero with max_abs_offset 0.0, on all four DPR rungs.
  L4  W335 sticky laws: composed_offset == origin + parent_scroll -
      iframe_scroll; first_clickable_y == header_px; half-open occlusion
      band [0, header_px); el-banner occluded, el-top scrolled off-screen.
  L5  zero-CDN + strict L3 SFW air-gap: no http in html/js/json, no
      external script/link refs, no off-policy tokens, no LAN IPs.
  L6  Playwright: chips toggle aria-pressed and re-render the cell table,
      4 rows per cell, 12 offset groups, 5 sticky rows, tap targets >=44px,
      zero horizontal overflow, zero console/page errors, viewport-width
      PNG screenshots.
"""
from __future__ import annotations

import json
import re
import struct
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
PAGE = SITE / "cua-dpr-sticky-explorer.html"
DATA_JS = SITE / "cua-dpr-sticky-explorer-data.js"
DATA_JSON = SITE / "cua-dpr-sticky-explorer-data.json"
BUILDER = REPO / "scripts" / "build_cua_dpr_sticky_explorer.py"

VIEWPORTS = [(1280, 720), (375, 812)]


def _payload() -> dict:
    return json.loads(DATA_JSON.read_text(encoding="utf-8"))


# ----------------------------------------------------------------- L1
def test_builder_check_green_and_deterministic():
    r = subprocess.run(
        ["/usr/bin/python3", str(BUILDER), "--check"],
        capture_output=True, text=True, cwd=REPO,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert "cells=48" in r.stdout and "offset_cells=48" in r.stdout
    assert "zero_offset=True" in r.stdout
    # determinism: a second check must report the same source digest
    r2 = subprocess.run(
        ["/usr/bin/python3", str(BUILDER), "--check"],
        capture_output=True, text=True, cwd=REPO,
    )
    assert r2.stdout == r.stdout


def test_payload_shape_and_schema():
    p = _payload()
    assert p["schema"] == "l3-portfolio/cua-dpr-sticky-explorer/v1"
    assert p["dprs"] == [1.0, 1.5, 2.0, 3.0]
    assert p["offset_dprs"] == [1.0, 1.5, 2.0, 3.0]
    assert [v["name"] for v in p["viewports"]] == [
        "mobile-390x844", "tablet-834x1194", "laptop-1280x800",
    ]
    assert len(p["elements"]) == 4
    assert len(p["dpr_matrix"]["rows"]) == 48
    assert len(p["offset_matrix"]["rows"]) == 48
    assert p["dpr_matrix"]["regression"]["cells_total"] == 48
    assert p["offset_matrix"]["regression"]["cells"] == 48
    assert re.fullmatch(r"[0-9a-f]{12}", p["source_sha256"])


# ----------------------------------------------------------------- L2
def test_dpr_ladder_linearity_and_monotonicity_exact():
    rows = _payload()["dpr_matrix"]["rows"]
    for r in rows:
        want = [c * (r["dpr"] - 1.0) for c in r["center"]]
        assert r["delta_vs_baseline"] == want, r
        assert r["center_device"] == [c * r["dpr"] for c in r["center"]], r
        assert r["bbox_device"] == [
            (v * r["dpr"] if not float(v * r["dpr"]).is_integer() else int(v * r["dpr"]))
            for v in r["bbox"]
        ], r
    for e in _payload()["dpr_matrix"]["regression"]["elements"]:
        assert e["linearity_exact"] is True, e
        assert e["monotonic_device_centers"] is True, e
        assert e["cells"] == 12, e
    # baseline rung: delta is exactly zero at dpr 1
    for r in rows:
        if r["dpr"] == 1.0:
            assert r["delta_vs_baseline"] == [0.0, 0.0]


def test_containment_census_matches_half_open_law():
    p = _payload()
    vps = {v["name"]: (v["width"], v["height"]) for v in p["viewports"]}
    for r in p["dpr_matrix"]["rows"]:
        w, h = vps[r["viewport"]]
        x, y, bw, bh = r["bbox"]
        want = "visible" if (x >= 0 and y >= 0 and x + bw <= w and y + bh <= h) else "oob"
        assert r["status"] == want, r
    census = {e["element_id"]: (e["visible_cells"], e["oob_cells"]) for e in
              p["dpr_matrix"]["regression"]["elements"]}
    assert census["el-nav"] == (12, 0)
    assert census["el-consent"] == (12, 0)
    assert census["el-submit"] == (8, 4)
    assert census["el-help"] == (4, 8)  # laptop-only element


# ----------------------------------------------------------------- L3
def test_zero_offset_round_trip_law():
    p = _payload()
    rows = p["offset_matrix"]["rows"]
    for r in rows:
        assert r["center_device"] == [c * r["dpr"] for c in r["center"]]
        assert r["round_trip"] == r["center"]
        assert r["offset"] == [0.0, 0.0]
    reg = p["offset_matrix"]["regression"]
    assert reg["zero_offset_law"] is True
    assert len(reg["summary"]) == 12
    # wave 94: the 3x rung must be present in the coordinate-offset census
    assert {s["dpr"] for s in reg["summary"]} == {1.0, 1.5, 2.0, 3.0}
    assert sum(1 for s in reg["summary"] if s["dpr"] == 3.0) == 3
    for r in rows:
        if r["dpr"] == 3.0:
            assert r["offset"] == [0.0, 0.0]
            assert r["center_device"] == [c * 3.0 for c in r["center"]]
    for s in reg["summary"]:
        assert s["all_zero"] is True
        assert s["max_abs_offset"] == 0.0
        assert s["cells"] == 4


# ----------------------------------------------------------------- L4
def test_sticky_composed_offset_and_occlusion_laws():
    st = _payload()["sticky"]
    f = st["frame"]
    assert f["header_px"] == 64
    assert f["iframe_origin"] == [240, 20]
    assert f["iframe_scroll"] == [0, 120]
    assert f["parent_scroll"] == [0, 600]
    # composed = origin + parent_scroll - iframe_scroll
    assert st["composed_offset"] == [
        f["iframe_origin"][0] + f["parent_scroll"][0] - f["iframe_scroll"][0],
        f["iframe_origin"][1] + f["parent_scroll"][1] - f["iframe_scroll"][1],
    ]
    assert st["composed_offset"] == [240, 500]
    assert st["first_clickable_y"] == f["header_px"]

    rows = {r["id"]: r for r in st["rows"]}
    assert len(rows) == 5
    # plain element: client = doc - parent_scroll; band [0,64) occludes
    assert rows["el-banner"]["parent_client"] == [550, 40]
    assert rows["el-banner"]["parent_doc"] == [550, 640]
    assert rows["el-banner"]["occluded"] is True
    assert rows["el-save"]["parent_client"] == [480, 122]
    assert rows["el-save"]["occluded"] is False
    # iframe element: client = origin + doc - iframe_scroll
    assert rows["el-cta"]["in_iframe"] is True
    assert rows["el-cta"]["parent_client"] == [620, 182]
    assert rows["el-cta"]["parent_doc"] == [620, 782]
    assert rows["el-field"]["parent_client"] == [540, 120]
    # scrolled out of the viewport entirely
    assert rows["el-top"]["parent_client"] == [440, -25]
    assert rows["el-top"]["offscreen"] is True
    assert rows["el-top"]["occluded"] is False


def test_occlusion_band_is_half_open():
    """y in [0, header_px) is covered; y == header_px is the first clear row."""
    st = _payload()["sticky"]
    h = st["frame"]["header_px"]
    for y, want in ((0, True), (h - 1, True), (h, False), (h + 1, False), (-1, False)):
        got = 0 <= y < h
        assert got is want, (y, h)


# ----------------------------------------------------------------- L5
FIRST_PARTY_ORIGIN = "https://jonathonhendersonphd.com/"


def test_zero_cdn_and_sfw_air_gap():
    for path in (PAGE, DATA_JS, DATA_JSON):
        text = path.read_text(encoding="utf-8")
        assert "http://" not in text, path.name
        if path is PAGE:
            # Allow only first-party canonical/OG metadata URLs; forbid any third-party https:// origin.
            https_urls = re.findall(r"https://[^\s\"'<>)]+", text)
            third_party = [u for u in https_urls if not u.startswith(FIRST_PARTY_ORIGIN)]
            assert third_party == [], f"third-party origins in {path.name}: {third_party}"
        else:
            assert "https://" not in text, path.name
        assert not re.search(r"\b(nsfw|l2|glassthorn|adult|explicit)\b", text, re.I), path.name
        assert not re.search(
            r"\b(?:19[2-9]|2[01]\d|22[0-3])\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", text), path.name
    html = PAGE.read_text(encoding="utf-8")
    # the only script src is the local payload; no external stylesheet or third-party <link>
    srcs = re.findall(r'<script[^>]+src="([^"]+)"', html)
    assert srcs == ["cua-dpr-sticky-explorer-data.js"]
    for link_tag in re.findall(r"<link\b[^>]+>", html, re.I):
        rel_m = re.search(r'\brel="([^"]+)"', link_tag, re.I)
        href_m = re.search(r'\bhref="([^"]+)"', link_tag, re.I)
        rel = (rel_m.group(1).lower() if rel_m else "")
        href = (href_m.group(1) if href_m else "")
        if rel == "canonical":
            assert href.startswith(FIRST_PARTY_ORIGIN), link_tag
        elif rel == "icon":
            assert href in ("favicon.ico", "favicon.svg"), link_tag
        else:
            pytest.fail(f"unexpected <link> tag in self-contained card: {link_tag}")
    assert not re.search(r"url\(\s*['\"]?http", html)


def test_data_js_matches_json_payload():
    js = DATA_JS.read_text(encoding="utf-8")
    assert js.startswith("/* generated by scripts/build_cua_dpr_sticky_explorer.py")
    body = js.split("window.CUA_DPR_STICKY = ", 1)[1].rsplit(";", 1)[0]
    assert json.loads(body) == _payload()


# ----------------------------------------------------------------- L6
@pytest.mark.parametrize("vw,vh", VIEWPORTS)
def test_playwright_card_renders_and_interacts(vw, vh, tmp_path):
    from playwright.sync_api import sync_playwright

    errors: list[str] = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": vw, "height": vh})
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(PAGE.as_uri())
        pg.wait_for_selector("#dpr-table tr")

        # payload + badges
        assert pg.evaluate("typeof window.CUA_DPR_STICKY") == "object"
        assert pg.locator("#badges .badge").count() == 8
        badge_text = pg.locator("#badges").inner_text()
        assert "48 DPR cells" in badge_text
        assert "linearity exact" in badge_text
        assert "zero-offset law holds" in badge_text
        assert "composed offset 240, 500" in badge_text

        # rows are appended with table.insertRow(), so there is no <tbody>
        def body_rows(sel: str) -> int:
            return pg.locator(sel).count() - 1

        # default cell = laptop @ 2x
        assert pg.locator("#dpr-chips .chip[aria-pressed='true']").inner_text() == "2x"
        assert pg.locator("#vp-chips .chip[aria-pressed='true']").inner_text() == "laptop-1280x800"
        assert body_rows("#dpr-table tr") == 4
        assert pg.locator("#dpr-kpi .c").count() == 5
        assert pg.locator("#dpr-inspect .kv > div").count() == 4

        # DPR chip toggles and re-renders device numbers
        before = pg.locator("#dpr-table tr").nth(1).inner_text()
        pg.locator("#dpr-chips .chip[data-dpr='3']").click()
        assert pg.locator("#dpr-chips .chip[aria-pressed='true']").inner_text() == "3x"
        after = pg.locator("#dpr-table tr").nth(1).inner_text()
        assert after != before
        assert body_rows("#dpr-table tr") == 4

        # viewport chip toggles the containment census (el-help is oob on phone)
        pg.locator("#vp-chips .chip[data-vp='mobile-390x844']").click()
        assert pg.locator("#vp-chips .chip[aria-pressed='true']").inner_text() == "mobile-390x844"
        assert pg.locator("#dpr-table tr[data-oob='1']").count() >= 1
        assert pg.locator("#dpr-chips .chip[aria-pressed='true']").inner_text() == "3x"

        # offset table: 12 groups (wave 94 added the 3x rung), all zero
        assert body_rows("#off-table tr") == 12
        assert pg.locator("#off-table").inner_text().count("yes") == 12
        assert pg.locator("#off-kpi .c").count() == 4

        # sticky table: 5 rows, one occluded, one off-screen
        assert body_rows("#st-table tr") == 5
        statuses = pg.locator("#st-table .st").all_inner_texts()
        assert statuses.count("occluded") == 1
        assert statuses.count("off-screen") == 1
        assert statuses.count("clear") == 3
        # the occluded row is the one whose parent client y lands in [0, 64)
        occluded_y = pg.evaluate("""() => {
            const tr = Array.from(document.querySelectorAll('#st-table tr'))
              .find(r => r.querySelector('.st')?.textContent === 'occluded');
            return Number(tr.children[4].textContent.split(', ')[1]);
        }""")
        assert 0 <= occluded_y < 64
        assert pg.locator("#st-kpi .c").count() == 5
        assert pg.locator("#st-stage .band").count() == 1
        assert pg.locator("#st-stage > div[title]").count() == 5
        assert "[0, 64)" in pg.locator("#st-note").inner_text()

        # tap targets >= 44px
        small = pg.evaluate("""() => Array.from(document.querySelectorAll('.chip'))
            .map(c => c.getBoundingClientRect())
            .filter(r => r.height < 44 || r.width < 44).length""")
        assert small == 0

        # zero horizontal overflow
        overflow = pg.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        assert overflow <= 0

        shot = tmp_path / f"w81-{vw}x{vh}.png"
        pg.screenshot(path=str(shot), full_page=True)
        b.close()

    assert errors == [], errors
    head = shot.read_bytes()[:24]
    assert head[:8] == b"\x89PNG\r\n\x1a\n"
    width = struct.unpack(">I", head[16:20])[0]
    assert width == vw
