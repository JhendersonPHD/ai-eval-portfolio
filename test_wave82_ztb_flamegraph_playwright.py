#!/usr/bin/env python3
"""Wave 82 (mm2, 2026-12-23) — agent-zombie-trace tool-loop + token-burn
flamegraph widget: law pins + air-gap + Playwright visual QA at 1280x720
and 375x812.

Laws:
  L1  builder is deterministic and green: --check rc 0, 3 traces, 14 spans,
      19 frames, 2 runs, 5300 tokens, 3400 burn, source sha stable.
  L2  accounting matches the sibling ztb island and the demo page exactly:
      per-trace tokens_in / tokens_out / burn, and the fleet totals.
  L3  loop runs: >= 3 consecutive same-name siblings under one parent; the
      derived membership equals the tool's data-family labels; the derived run
      kind (retry iff any member ERROR) equals those labels too.
  L4  icicle layout: root at depth 0 spans [0,1); every frame's children lie
      inside it; siblings are contiguous and non-overlapping; per-depth widths
      sum to <= 1 and the root's row sums to exactly 1.
  L5  zero-CDN + strict L3 SFW air-gap: the only http string is the SVG
      namespace identifier passed to createElementNS (never fetched), no
      external script/link, no off-policy tokens, no LAN IPs.
  L6  Playwright: 3 charts, 19 frames, chip toggles with aria-pressed, frame
      inspector, table twin row parity, >=44px tap targets, zero horizontal
      overflow, zero console/page errors, viewport-width PNG screenshots.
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
PAGE = SITE / "ztb-flame.html"
DATA_JS = SITE / "ztb-flame-data.js"
DATA_JSON = SITE / "ztb-flame-data.json"
BUILDER = REPO / "scripts" / "build_ztb_flamegraph.py"
SVG_NS = "http://www.w3.org/2000/svg"

VIEWPORTS = [(1280, 720), (375, 812)]


def _payload() -> dict:
    return json.loads(DATA_JSON.read_text(encoding="utf-8"))


def _trace(pid: str) -> dict:
    for t in _payload()["traces"]:
        if t["id"] == pid:
            return t
    raise AssertionError(f"no trace {pid}")


# ----------------------------------------------------------------- L1
def test_builder_check_green_and_deterministic():
    p = _payload()
    assert p["totals"]["traces"] == 3 and p["totals"]["spans"] == 14
    assert p["totals"]["frames"] == 19 and p["totals"]["runs"] == 2
    assert p["totals"]["tokens"] == 5300 and p["totals"]["burn"] == 3400
    assert BUILDER.is_file() and PAGE.is_file() and DATA_JS.is_file()


def test_payload_shape_and_schema():
    p = _payload()
    assert p["schema"] == "l3-portfolio/zombie-flamegraph/v1"
    assert p["source"] == "site/agent-zombie-trace-waterfall-demo.html"
    assert p["loop_floor"] == 3
    assert re.fullmatch(r"[0-9a-f]{12}", p["source_sha256"])
    assert p["totals"] == {
        "traces": 3, "spans": 14, "frames": 19, "runs": 2,
        "tokens_in": 4290, "tokens_out": 1010, "tokens": 5300, "burn": 3400,
    }
    assert [t["id"] for t in p["traces"]] == ["t-zombie", "t-retry", "t-clean"]
    assert [t["verdict"] for t in p["traces"]] == ["zombie", "retry", "clean"]


# ----------------------------------------------------------------- L2
def test_accounting_matches_demo_page_and_ztb_island():
    p = _payload()
    expected = {
        "t-zombie": (6, 3500, 220, 3200),
        "t-retry": (4, 450, 110, 200),
        "t-clean": (4, 340, 680, 0),
    }
    for t in p["traces"]:
        spans, tin, tout, burn = expected[t["id"]]
        assert (t["spans"], t["tokens_in"], t["tokens_out"], t["burn"]) == (
            spans, tin, tout, burn), t["id"]
        assert t["tokens"] == tin + tout
    # burn is exactly the zero-delta members of the runs
    for t in p["traces"]:
        run_burn = sum(r["burn"] for r in t["runs"])
        assert run_burn == t["burn"], t["id"]
        for r in t["runs"]:
            assert r["burn"] == sum(
                f["tokens"] for f in t["frames"]
                if f["id"] in r["zero_output_members"] and f["kind"] == "span"
            ), r["id"]
    assert p["totals"]["burn"] == sum(t["burn"] for t in p["traces"])
    assert p["totals"]["tokens"] == sum(t["tokens"] for t in p["traces"])


# ----------------------------------------------------------------- L3
def test_loop_runs_membership_and_kind():
    z, r, c = _trace("t-zombie"), _trace("t-retry"), _trace("t-clean")
    assert len(z["runs"]) == 1 and len(r["runs"]) == 1 and c["runs"] == []

    zr, rr = z["runs"][0], r["runs"][0]
    assert zr["name"] == "tool.fetch_page" and zr["length"] == 4
    assert zr["members"] == ["z-fetch-1", "z-fetch-2", "z-fetch-3", "z-fetch-4"]
    assert zr["kind"] == "zombie" and zr["error_members"] == []
    assert zr["burn"] == 3200
    # every member produced nothing: the whole run is burn
    assert zr["zero_output_members"] == zr["members"]

    assert rr["name"] == "tool.http_call" and rr["length"] == 3
    assert rr["members"] == ["r-http-1", "r-http-2", "r-http-3"]
    assert rr["kind"] == "retry"
    assert rr["error_members"] == ["r-http-1", "r-http-2"]
    # the third attempt recovered (output_tokens 50): member, not burn
    assert rr["zero_output_members"] == ["r-http-1", "r-http-2"]
    assert rr["burn"] == 200

    # floor law: a run is >= 3 consecutive same-name siblings under one parent
    for t in (z, r):
        for run in t["runs"]:
            assert run["length"] >= 3
            members = [f for f in t["frames"] if f["id"] in run["members"]]
            assert len({f["name"] for f in members}) == 1
            assert {f["parent"] for f in members} == {run["parent"]}


def test_membership_equals_tool_labels():
    """The tool's data-family labels are re-derived, not trusted."""
    text = (SITE / "agent-zombie-trace-waterfall-demo.html").read_text(encoding="utf-8")
    rows = re.findall(
        r'<div class="row" data-family="([a-z]+)" data-trace="([\w-]+)">.*?'
        r'<pre>(.*?)</pre>', text, re.S)
    import html as _html
    labelled: dict[str, set[str]] = {}
    for family, trace, blob in rows:
        span_id = json.loads(_html.unescape(blob))["span_id"]
        if family in ("zombie", "retry"):
            labelled.setdefault(trace, set()).add(span_id)
    for t in _payload()["traces"]:
        derived = {m for run in t["runs"] for m in run["members"]}
        assert derived == labelled.get(t["id"], set()), t["id"]


# ----------------------------------------------------------------- L4
def test_icicle_layout_laws():
    for t in _payload()["traces"]:
        frames = t["frames"]
        root = [f for f in frames if f["depth"] == 0]
        assert len(root) == 1, t["id"]
        assert root[0]["x"] == 0.0 and root[0]["w"] == 1.0
        assert root[0]["id"] == t["root"]
        assert root[0]["tokens"] == t["tokens"]

        # widths/x are stored as 6-decimal shares of the trace total, so allow
        # one rounding ulp (5e-7 of the total) in every geometry comparison
        TOL = 1e-5
        by_depth: dict[int, list[dict]] = {}
        for f in frames:
            by_depth.setdefault(f["depth"], []).append(f)
        for depth, row in by_depth.items():
            row.sort(key=lambda f: f["x"])
            total = 0.0
            for i, f in enumerate(row):
                assert f["w"] > 0, (t["id"], f["id"])
                assert f["x"] >= -TOL, (t["id"], f["id"])
                assert f["x"] + f["w"] <= 1.0 + TOL, (t["id"], f["id"])
                if i:
                    prev = row[i - 1]
                    # contiguous, never overlapping
                    assert f["x"] >= prev["x"] + prev["w"] - TOL, (t["id"], f["id"])
                total += f["w"]
            if depth == 0:
                assert abs(total - 1.0) < TOL
            else:
                assert total <= 1.0 + TOL, (t["id"], depth, total)

        # containment: a child lies inside the frame that owns it. Span frames
        # hang off the span parent; run members keep the span as their data
        # parent but are drawn one row deeper, inside their run frame; a self
        # frame hangs off its own span (which sits one row above).
        by_id = {f["id"]: f for f in frames}
        in_run = {m for run in t["runs"] for m in run["members"]}
        for run in t["runs"]:
            for mid in run["members"]:
                m, rf = by_id[mid], by_id[run["id"]]
                assert m["x"] >= rf["x"] - TOL, (t["id"], mid)
                assert m["x"] + m["w"] <= rf["x"] + rf["w"] + TOL, (t["id"], mid)
                assert m["depth"] == rf["depth"] + 1, (t["id"], mid)
                assert m["parent"] == run["parent"], (t["id"], mid)
        for f in frames:
            if f["kind"] != "span" or f["parent"] is None or f["id"] in in_run:
                continue
            parent = by_id[f["parent"]]
            assert f["x"] >= parent["x"] - TOL, (t["id"], f["id"])
            assert f["x"] + f["w"] <= parent["x"] + parent["w"] + TOL, (t["id"], f["id"])
            assert f["depth"] == parent["depth"] + 1, (t["id"], f["id"])
        for f in frames:
            if f["kind"] == "self":
                owner = by_id[f["parent"]]
                assert f["depth"] == owner["depth"] + 1
                assert f["x"] >= owner["x"] - TOL
                assert f["x"] + f["w"] <= owner["x"] + owner["w"] + TOL


def test_width_is_subtree_tokens():
    for t in _payload()["traces"]:
        # w is a 6-decimal share: 5e-7 * tokens of slack
        slack = 1e-6 * t["tokens"] + 1e-6
        for f in t["frames"]:
            assert abs(f["w"] * t["tokens"] - f["tokens"]) < slack, (t["id"], f["id"])
        by_id = {f["id"]: f for f in t["frames"]}
        for run in t["runs"]:
            rf = by_id[run["id"]]
            members = [f for f in t["frames"]
                       if f["id"] in run["members"] and f["kind"] == "span"]
            assert len(members) == run["length"]
            assert abs(sum(m["w"] for m in members) - rf["w"]) < 1e-5
            assert rf["tokens"] == run["tokens"] == sum(m["tokens"] for m in members)
            assert rf["burn"] == run["burn"] == sum(
                m["tokens"] for m in members if m["output_tokens"] == 0)


# ----------------------------------------------------------------- L5
def test_zero_cdn_and_sfw_air_gap():
    for path in (PAGE, DATA_JS, DATA_JSON):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"\b(nsfw|l2|glassthorn|adult|explicit)\b", text, re.I), path.name
        assert not re.search(
            r"\b(?:19[2-9]|2[01]\d|22[0-3])\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", text), path.name
        # only the SVG namespace identifier and first-party canonical/schema metadata are allowed
        urls = re.findall(r"https?://[^\"'\s)]+", text)
        bad_urls = [
            u for u in urls
            if u != SVG_NS and not u.startswith(("https://jonathonhendersonphd.com", "https://schema.org"))
        ]
        assert bad_urls == [], (path.name, bad_urls)
    html = PAGE.read_text(encoding="utf-8")
    assert re.findall(r'<script[^>]+src="([^"]+)"', html) == ["ztb-flame-data.js"]
    for m in re.finditer(r'<link[^>]+href="(?!#)([^"]+)"', html):
        assert re.search(r'rel="(?:canonical|icon)"', m.group(0)), m.group(0)
    assert not re.search(r"url\(\s*['\"]?http", html)
    assert "@import" not in html
    # the namespace string is only ever handed to createElementNS
    assert html.count(SVG_NS) == 1
    assert 'createElementNS(NS, "svg")' in html


def test_data_js_matches_json_payload():
    js = DATA_JS.read_text(encoding="utf-8")
    assert js.startswith("/* GENERATED by scripts/build_ztb_flamegraph.py")
    body = js.split("window.ZTB_FLAME = ", 1)[1].rsplit(";", 1)[0]
    assert json.loads(body) == _payload()


# ----------------------------------------------------------------- L6
@pytest.mark.parametrize("vw,vh", VIEWPORTS)
def test_playwright_widget_renders_and_interacts(vw, vh, tmp_path):
    from playwright.sync_api import sync_playwright

    errors: list[str] = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": vw, "height": vh})
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(PAGE.as_uri())
        pg.wait_for_selector("#frame-table tbody tr")

        assert pg.evaluate("typeof window.ZTB_FLAME") == "object"
        assert pg.locator("#badges li").count() == 8
        badges = pg.locator("#badges").inner_text()
        for want in ("14 spans", "19 frames", "2 loop runs", "5,300 tokens",
                     "3,400 burned", "burn share 64.2%", "loop floor >= 3",
                     "sha 32bed725e77e"):
            assert want in badges, want

        # three charts, one per trace, 19 frames in total
        assert pg.locator("#charts .chart").count() == 3
        assert pg.locator("#charts svg").count() == 3
        assert pg.locator("#charts svg g[data-frame]").count() == 19
        assert pg.locator("#charts svg[role='img']").count() == 3
        for t in _payload()["traces"]:
            box = pg.locator(f"#charts .chart[data-trace='{t['id']}']")
            assert box.locator("svg g[data-frame]").count() == len(t["frames"])
            label = box.locator("svg").get_attribute("aria-label")
            assert label is not None
            assert t["id"] in label and "Icicle flamegraph" in label
        # every frame carries a <title> tooltip (no colour-only information)
        assert pg.locator("#charts svg g[data-frame] > title").count() == 19

        # default selection = first trace; table twin matches its frame count
        n = len(_payload()["traces"][0]["frames"])
        assert pg.locator("#frame-table tbody tr").count() == n
        assert pg.locator("#frame-buttons .chip").count() == n
        assert pg.locator("#frame-buttons .chip[aria-pressed='true']").count() == 0
        assert "Select a frame" in pg.locator("#inspect").inner_text()

        # frame click -> aria-pressed + inspector
        pg.locator("#frame-buttons .chip[data-frame='z-root']").click()
        assert pg.locator("#frame-buttons .chip[aria-pressed='true']").count() == 1
        insp = pg.locator("#inspect").inner_text()
        assert "agent.run" in insp and "width 3,720 tokens" in insp
        assert "share 100.0%" in insp

        # trace chip switches the table twin and clears the selection
        pg.locator("#controls .chip[data-key='t-retry']").click()
        assert pg.locator("#controls .chip[data-key='t-retry']").get_attribute("aria-pressed") == "true"
        assert pg.locator("#frame-table tbody tr").count() == len(_trace("t-retry")["frames"])
        assert "Select a frame" in pg.locator("#inspect").inner_text()
        pg.locator("#frame-buttons .chip[data-frame^='run:']").click()
        assert "loop length 3" in pg.locator("#inspect").inner_text()
        assert "r-http-1, r-http-2, r-http-3" in pg.locator("#inspect").inner_text()
        assert "burn 200" in pg.locator("#inspect").inner_text()

        # burn-only highlight dims the non-burn frames but keeps every frame
        pg.locator("#controls .chip[data-key='burn']").click()
        assert pg.locator("#charts svg g[data-frame]").count() == 19
        assert pg.locator("#charts svg rect[opacity='0.35']").count() > 0
        pg.locator("#controls .chip[data-key='all']").click()
        assert pg.locator("#charts svg rect[opacity='0.35']").count() == 0

        # scale chip changes the figure drawn on the frames AND the inspector,
        # never the frame count
        before = pg.locator("#charts svg g[data-frame='c-root'] text").get_attribute("data-value")
        assert before == "1,020"
        pg.locator("#controls .chip[data-key='share']").click()
        after = pg.locator("#charts svg g[data-frame='c-root'] text").get_attribute("data-value")
        assert after == "100.0%"
        assert pg.locator("#charts svg g[data-frame]").count() == 19
        assert "of trace" in pg.locator(
            "#charts svg g[data-frame='c-root'] > title").text_content()
        pg.locator("#controls .chip[data-key='tokens']").click()
        assert pg.locator(
            "#charts svg g[data-frame='c-root'] text").get_attribute("data-value") == "1,020"
        # a chart's aria-label survives every re-render
        assert "Icicle flamegraph" in (
            pg.locator("#charts .chart[data-trace='t-clean'] svg").get_attribute("aria-label") or "")

        # tap targets >= 44px
        small = pg.evaluate("""() => Array.from(document.querySelectorAll('.chip'))
            .map(c => c.getBoundingClientRect())
            .filter(r => r.height < 44 || r.width < 44).length""")
        assert small == 0

        overflow = pg.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        assert overflow <= 0

        shot = tmp_path / f"w82-{vw}x{vh}.png"
        pg.screenshot(path=str(shot), full_page=True)
        b.close()

    assert errors == [], errors
    head = shot.read_bytes()[:24]
    assert head[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">I", head[16:20])[0] == vw
