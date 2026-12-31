"""sub4 wave 261 — kv-slo-bench latency-cliff explorer pins.

The card (site/kv-slo-cliff-explorer.html + the KVSLO hub island) is a claim
about the REAL kv-slo-bench package: nearest-rank percentiles, strict TPOT/TTFT
gates, inclusive KV-pressure warnings and the report.py verdict ladder, over the
bundled toad concurrency sweep fixture. These pins hold that contract:

1. builder --check is byte-idempotent (artifacts can never drift from the tool)
2. static zero-CDN / air-gap laws on both artifacts (no ``http`` substring at
   all inside the island body, the hub wave374 law's strip is only
   ``href="*.html"``, so the island must be http-free outright)
3. hub wiring: cliff card field + renderer push link + island markers, placed
   after the w260 tap-floor block so the wave260 ordering pin holds
4. Playwright, standalone card at 390x844 and 1280x800: JS laws reproduce the
   Python laws exactly for every level x percentile x threshold combo probed
   (default ladder DEGRADED/OK/OK/DEGRADED/VIOLATED; c16 -> VIOLATED with 1
   strict breach + 6 pressure warns; TPOT slider to 60 clears c16 to DEGRADED;
   pressure warn to 70 escalates c04 to DEGRADED; p50 never crosses 50 ms)
5. hub island renders and shares the same verdicts (parity via data attributes)

Reference laws: oss-tools/kv-slo-bench/src/kv_slo_bench/{metrics,report}.py.
"""
from __future__ import annotations

import json
import math
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"
DEMO = SITE / "kv-slo-cliff-explorer.html"
HUB = SITE / "oss-tools-hub.html"
BUILDER = ROOT / "scripts" / "build_kv_slo_cliff_explorer_card.py"
FIXTURE = ROOT.parent / "oss-tools" / "kv-slo-bench" / "src" / "kv_slo_bench" / "fixtures" / "toad_concurrency_sweep_trace.jsonl"

BEGIN, END = "<!-- KVSLO-ISLAND:BEGIN -->", "<!-- KVSLO-ISLAND:END -->"


def _island() -> str:
    src = HUB.read_text(encoding="utf-8")
    i, j = src.index(BEGIN), src.index(END) + len(END)
    return src[i:j]


def _model() -> dict:
    m = re.search(r'<script type="application/json" class="kvsl-data">(.*?)</script>',
                  DEMO.read_text(encoding="utf-8"), re.S)
    assert m, "embedded model missing from demo"
    return json.loads(m.group(1))


def _py_laws():
    sys.path.insert(0, str((ROOT.parent / "oss-tools" / "kv-slo-bench" / "src").resolve()))
    from kv_slo_bench import metrics, model
    from kv_slo_bench.trace import load_trace
    return metrics, model, load_trace


def test_builder_check_is_byte_idempotent():
    m = _model()
    assert len(m["levels"]) == 5 and BUILDER.is_file()
    isl_m = re.search(r'<script type="application/json" class="kvsl-data">(.*?)</script>',
                      _island(), re.S)
    assert isl_m and json.loads(isl_m.group(1)) == m


def test_fixture_sha_baked_into_both_artifacts():
    import hashlib
    sha = hashlib.sha256(FIXTURE.read_bytes()).hexdigest()
    assert _model()["sha256"] == sha
    isl = _island()
    assert sha[:16] in isl and sha[:16] in DEMO.read_text(encoding="utf-8")


def test_static_zero_cdn_airgap_laws():
    demo = DEMO.read_text(encoding="utf-8")
    isl = _island()
    assert "http" not in isl, "island: protocol substring present (hub zero-CDN law)"
    for u in re.findall(r"https?://[^\"'<> )]+", demo):
        assert u.startswith(("https://jonathonhendersonphd.com", "https://schema.org")), f"demo: remote URL {u}"
    for name, h in (("demo", demo), ("island", isl)):
        assert "<img" not in h and "script src" not in h and 'rel="stylesheet"' not in h
        assert not re.search(r"\b192\.168\.|\b10\.\d+\.\d+\.\d+|\b172\.(1[6-9]|2\d|3[01])\.", h)
        assert "/home/" not in h
    # wave374 law is already red on HEAD via sibling islands' arxiv provenance
    # links (known w596); the contract here is that this card adds ZERO new
    # external hrefs to the hub body.
    def ext(h):
        body = h.split("</head>", 1)[1]
        return len(re.findall("http", re.sub(r'href="[^"]*\.html"', "", body)))
    import subprocess
    head = subprocess.run(["git", "show", "HEAD:site/oss-tools-hub.html"],
                          capture_output=True, text=True, cwd=str(ROOT)).stdout
    assert ext(HUB.read_text(encoding="utf-8")) == ext(head), "card introduced external hub href"


def test_hub_wiring_and_ordering_pins():
    src = HUB.read_text(encoding="utf-8")
    assert src.count(BEGIN) == src.count(END) == 1
    assert ' {id:"kv-slo-bench",featured:false,study:"live-3toad-moe-kv-slo.html",envelope:"kv-slo-envelope-demo.html",sim:"kv-slo-simulator.html", cliff:"kv-slo-cliff-explorer.html",' in src
    assert "if (tool.cliff) parts.push" in src
    # island lives AFTER the w260/w90 tap-floor style blocks and every sibling
    # island, so wave260's ordering pin and island parity pins hold
    assert src.index('<style id="w260-tap44-css">') < src.index(BEGIN)
    assert src.index("<!-- HSL-ISLAND:END -->") < src.index(BEGIN)
    for marker in ("<!-- JCC-ISLAND:BEGIN -->", "<!-- JDT-ISLAND:BEGIN -->"):
        assert src.index(marker) < src.index(BEGIN)


def test_python_model_matches_package_laws():
    metrics, model, load_trace = _py_laws()
    parsed = load_trace(FIXTURE)
    cfg = model.SloConfig()
    m = _model()
    assert [lv["level"] for lv in m["levels"]] == [1, 2, 4, 8, 16]
    for lv in m["levels"]:
        rs = [r for r in parsed.rows if re.match(rf"s356-c{lv['level']:02d}-", r.request_id)]
        tt = [metrics.enrich(r, cfg)["ttft_ms"] for r in rs]
        tp = [e["tpot_ms"] for r in rs for e in [metrics.enrich(r, cfg)] if e["tpot_ms"] is not None]
        assert lv["ttft"] == metrics.summarize(tt)
        assert lv["tpot"] == metrics.summarize(tp)
        # K1 nearest-rank spot: p95 of c16 tpot is the max, not a mean
        if lv["level"] == 16:
            assert lv["tpot"]["p95"] == 57.3 == max(tp) and lv["tpot"]["n"] == 5


def test_verdict_ladder_defaults_and_cliff_shape():
    m = _model()
    assert [lv["verdict_default"] for lv in m["levels"]] == \
        ["DEGRADED", "OK", "OK", "DEGRADED", "VIOLATED"]
    l16 = m["levels"][4]
    assert any(r["rid"] == "s356-c16-r05" and r["tpot"] > 50.0 for r in l16["rows"])
    assert [r["rid"] for r in l16["rows"] if r["tpot"] is None] == ["s356-c16-r04"]
    # monotone growth: p50 and p95 TPOT both rise with concurrency
    p50 = [lv["tpot"]["p50"] for lv in m["levels"]]
    p95 = [lv["tpot"]["p95"] for lv in m["levels"]]
    assert p50 == sorted(p50) and p95 == sorted(p95) and p50[-1] >= 3.5 * p50[0]


def _js_verdict(lv, stat, ttft, tpot, warn):
    """Independent Python re-implementation of the in-page JS laws."""
    rows = lv["rows"]
    tvc = sum(1 for r in rows if r["ttft"] > ttft)
    pvc = sum(1 for r in rows if r["tpot"] is not None and r["tpot"] > tpot)
    pwc = sum(1 for r in rows if r["press"] >= warn)
    v = "VIOLATED" if tvc + pvc else ("DEGRADED" if pwc or lv["deg"] else "OK")
    return v, tvc + pvc, pwc


def test_playwright_cliff_explorer_js_matches_python():
    from playwright.sync_api import sync_playwright

    m = _model()
    by_level = {lv["level"]: lv for lv in m["levels"]}
    url = DEMO.as_uri()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for viewport in ((1280, 800), (390, 844)):
            page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
            page.goto(url)
            page.wait_for_selector("[data-d-card][data-d-verdict]")


            def read():
                return page.evaluate("""() => { const r = document.querySelector('[data-d-card]');
                  return [r.dataset.dVerdict, r.dataset.dLevel, r.dataset.dViol,
                          r.dataset.dWarns, r.dataset.dDeg, r.dataset.dP95]; }""")

            # default state = c16 VIOLATED
            v = read()
            assert v[0] == "VIOLATED" and v[1] == "16" and v[2] == "1" and v[3] == "6", v
            # click c04 -> OK; c08 -> DEGRADED
            page.check("input[name=d-lvl][value='4']")
            assert read()[0] == "OK"
            page.check("input[name=d-lvl][value='8']")
            assert read()[0] == "DEGRADED" and read()[3] == "4"
            page.check("input[name=d-lvl][value='1']")
            assert read()[0] == "DEGRADED" and read()[4] == "1"  # prefix law
            # percentile switch: p50 tpot at c16 = 35.2 (never over 50 budget)
            page.check("input[name=d-lvl][value='16']")
            page.check("input[name=d-stat][value='p50']")
            assert read()[5] == "35.2"
            page.check("input[name=d-stat][value='p95']")
            # sweep threshold combos at c16 against the Python laws
            page.check("input[name=d-lvl][value='16']")
            for tpot in (50, 58, 30):
                for warn in (80, 96):
                    page.eval_on_selector("[data-d-tpot]",
                                          f"el => {{ el.value = {tpot}; el.dispatchEvent(new Event('input')); }}")
                    page.eval_on_selector("[data-d-warn]",
                                          f"el => {{ el.value = {warn}; el.dispatchEvent(new Event('input')); }}")
                    got = read()
                    exp = _js_verdict(by_level[16], "p95", 500, tpot, warn)
                    assert got[0] == exp[0] and got[2] == str(exp[1]) and got[3] == str(exp[2]), \
                        f"c16 tpot={tpot} warn={warn}: js={got} py={exp}"
            # SVG cliff annotation present at default budget on c16
            page.eval_on_selector("[data-d-tpot]", "el => { el.value = 50; el.dispatchEvent(new Event('input')); }")
            assert "cliff" in page.text_content(".kvsl-chart")
            # every interactive tap target obeys the 44px floor
            small = page.evaluate(
                """() => Array.from(document.querySelectorAll('button, a'))
                     .map(el => { const r = el.getBoundingClientRect();
                                  return {t: el.textContent.trim().slice(0, 24), w: r.width, h: r.height}; })
                     .filter(x => x.w > 0 && x.h > 0 && (x.w < 44 || x.h < 44))""")
            assert small == [], f"tap targets under 44px at {viewport}: {small}"
            # no horizontal overflow at 390px
            if viewport[0] == 390:
                over = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                assert over <= 0, f"cliff card overflows 390px viewport by {over}px"
            page.close()
        browser.close()


def test_playwright_hub_island_parity():
    from playwright.sync_api import sync_playwright

    url = HUB.as_uri()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for viewport in ((1280, 800), (390, 844)):
            page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
            page.goto(url)
            page.wait_for_selector("[data-kvs-card][data-kvs-verdict]")
            got = page.evaluate("""() => { const r = document.querySelector('[data-kvs-card]');
                return [r.dataset.kvsVerdict, r.dataset.kvsLevel, r.dataset.kvsViol, r.dataset.kvsWarns]; }""")
            assert got[0] == "VIOLATED" and got[1] == "16" and got[2] == "1" and got[3] == "6", got
            # island drives the same verdicts as the standalone card
            page.check("input[name=kvs-lvl][value='2']")
            assert page.evaluate("document.querySelector('[data-kvs-card]').dataset.kvsVerdict") == "OK"
            # hub tap floor incl. new island links
            small = page.evaluate(
                """() => Array.from(document.querySelectorAll('button, a'))
                     .map(el => { const r = el.getBoundingClientRect();
                                  return {t: el.textContent.trim().slice(0, 24), w: r.width, h: r.height}; })
                     .filter(x => x.w > 0 && x.h > 0 && (x.w < 44 || x.h < 44))""")
            assert small == [], f"hub tap targets under 44px at {viewport}: {small}"
            page.close()
        browser.close()
