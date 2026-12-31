"""Wave-258 pins for the h3-video-eval seam-flicker & lip-sync phase card.

The card (scripts/build_h3_seam_lipsync_card.py) ships as a standalone demo
site/h3-seam-lipsync-explorer.html plus the HSL-ISLAND in site/oss-tools-hub.
html. These tests re-derive every displayed number from the REAL package
core (h3_video_eval.core) and a Python port of the in-page JS, then drive
both surfaces in Chromium at desktop + mobile viewports. If the builder,
the JS mirror, or the package drift apart, this file fails.
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
DEMO = ROOT / "site" / "h3-seam-lipsync-explorer.html"
HUB = ROOT / "site" / "oss-tools-hub.html"
PKG_SRC = ROOT.parent / "oss-tools" / "h3-video-eval" / "src"
BEGIN = "<!-- HSL-ISLAND:BEGIN -->"
END = "<!-- HSL-ISLAND:END -->"
DATA_RE = r'<script type="application/json" class="h3sl-data">(.*?)</script>'


def _model(html: str) -> dict:
    raw = re.search(DATA_RE, html, re.S).group(1)
    return json.loads(raw.replace("<\\/", "</"))


def _island() -> str:
    hub = HUB.read_text(encoding="utf-8")
    a, b = hub.index(BEGIN), hub.index(END) + len(END)
    return hub[a:b]


def shift_s(vals, d):
    n = len(vals)
    return [vals[i + d] if 0 <= i + d < n else 0 for i in range(n)]


def spikes(series, sigma):
    n = len(series)
    if n < 3:
        return []
    mu = sum(series[1:]) / (n - 1)
    var = sum((x - mu) ** 2 for x in series[1:]) / (n - 1)
    sd = math.sqrt(var)
    if sd <= 0:
        return []
    return [i for i in range(1, n) if series[i] > mu + sigma * sd]


def score_at(e, m, k):
    n = min(len(e), len(m))
    lo, hi = max(0, -k), min(n, n - k)
    if hi - lo < 2:
        return 0.0
    ea, ma = e[lo:hi], m[lo + k:hi + k]
    me, mm = sum(ea) / len(ea), sum(ma) / len(ma)
    num = sum((a - me) * (b - mm) for a, b in zip(ea, ma))
    den = math.sqrt(sum((a - me) ** 2 for a in ea) * sum((b - mm) ** 2 for b in ma))
    return num / den if den > 0 else 0.0


def best_lag(e, m, ml):
    """Python port of the in-page bestLag(): bs seeded -inf (core uses max over
    the full score list, so all-negative windows still pick least-negative k)."""
    bk, bs, sc = 0, float("-inf"), []
    for k in range(-ml, ml + 1):
        s = score_at(e, m, k)
        sc.append((k, s))
        if s > bs or (s == bs and abs(k) < abs(bk)):
            bk, bs = k, s
    return {"lag": bk, "score": bs, "scores": sc}


def grade(abs_lag):
    if abs_lag <= 1:
        return "in phase" if abs_lag == 0 else "within tolerance"
    if abs_lag <= 3:
        return "noticeable drift"
    return "severe"


sys.path.insert(0, str(PKG_SRC))
from h3_video_eval import core  # noqa: E402


# ----------------------------------------------------------------- data model
def test_bundle_in_sync():
    """The shipped demo and hub island embed the same data model (scheme-free provenance on island)."""
    def _norm(m: dict) -> dict:
        m = json.loads(json.dumps(m))
        for p in m.get("provenance", []):
            if "url" in p:
                p["url"] = re.sub(r"^https?://", "", p["url"])
        return m
    assert _norm(_model(DEMO.read_text(encoding="utf-8"))) == _norm(_model(_island()))
    assert (ROOT / "scripts" / "build_h3_seam_lipsync_card.py").is_file()


def subprocess_run_check() -> int:
    import subprocess
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "build_h3_seam_lipsync_card.py"),
         "--check"], capture_output=True).returncode


def test_canon_matches_real_core():
    m = _model(DEMO.read_text(encoding="utf-8"))
    c = next(x for x in m["clips"] if x["id"] == "canonical-demo")
    r = core.best_lag(c["energy"], c["motion"], 4)
    assert r.lag_frames == 2 and round(r.score, 4) == 0.6100
    d = m["drift"]["canonical-demo"]
    assert [row["d"] for row in d] == [-4, -3, -2, -1, 0, 1, 2, 3, 4]
    assert [row["lag"] for row in d] == [-1, 4, 4, 3, 2, 1, 0, 0, -1]


def test_drift_tie_and_zero_law():
    m = _model(DEMO.read_text(encoding="utf-8"))
    d = {row["d"]: row for row in m["drift"]["canonical-demo"]}
    # perfect alignment reached at d=+2; d=+3 ties k=0 against k=3 and the
    # smaller-|k| tie-break law keeps lag 0 with the same 0.6261 score.
    assert d[2]["lag"] == d[3]["lag"] == 0
    assert round(d[2]["score"], 4) == round(d[3]["score"], 4) == 0.6261
    c = next(x for x in m["clips"] if x["id"] == "canonical-demo")
    z = core.best_lag(c["energy"], shift_s(c["motion"], 3), 0)
    assert z.lag_frames == 0


def test_python_port_matches_model():
    m = _model(DEMO.read_text(encoding="utf-8"))
    for c in m["clips"]:
        for d in range(-4, 5):
            for ml in (0, 1, 4, 12):
                r = best_lag(c["energy"], shift_s(c["motion"], d), ml)
                rr = core.best_lag(c["energy"], shift_s(c["motion"], d), ml)
                assert (r["lag"], round(r["score"], 9)) == (rr.lag_frames, round(rr.score, 9))
        for s in (0.5, 1.0, 3.0, 6.0):
            assert spikes(shift_s(c["mouth"], 0), s) == core._outlier_spikes(c["mouth"], s)



def test_demo_zero_cdn():
    html = DEMO.read_text(encoding="utf-8")
    assert "<script src=" not in html and "@import" not in html
    assert "fetch(" not in html and "XMLHttpRequest" not in html
    for u in re.findall(r'https?://[^\s"\')<>]+', html):
        host = re.sub(r"^https?://", "", u).split("/")[0]
        assert host in ("jonathonhendersonphd.com", "www.jonathonhendersonphd.com",
                        "arxiv.org", "www.mathworks.com", "aiunderstanding.org"), u
    assert "/home/" not in html and "192.168." not in html


def test_island_contract():
    isl = _island()
    assert isl.count(BEGIN) == 1 and isl.count(END) == 1
    assert '<style id="h3sl-card-css">' in isl
    assert 'id="h3-seam-lipsync"' in isl
    assert 'href="h3-seam-lipsync-explorer.html"' in isl
    assert isl.count('class="h3sl-data"') == 1
    assert "<script src" not in isl and "/home/" not in isl


def test_hub_wiring_idempotent():
    hub = HUB.read_text(encoding="utf-8")
    assert hub.count('seamlips:"h3-seam-lipsync-explorer.html"') == 1
    assert hub.count("h3-seam-lipsync-explorer.html") >= 2  # card field + island


# -------------------------------------------------------------------- browser
@pytest.mark.parametrize("viewport", [(1280, 720), (375, 812)])
def test_playwright_island_and_demo(viewport):
    from playwright.sync_api import sync_playwright

    m = _model(DEMO.read_text(encoding="utf-8"))
    c0 = m["clips"][0]
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
        errors, external = [], []
        page.on("console", lambda e: errors.append(e.text) if e.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: external.append(r.url)
                if not r.url.startswith(("file:", "data:", "blob:")) else None)

        # --- hub island
        page.goto(HUB.as_uri())
        isl = page.locator("#h3-seam-lipsync")
        isl.wait_for()
        assert isl.locator('[data-i-verdict]').inner_text() == "noticeable drift"
        assert isl.locator('[data-i-lag]').inner_text() == "+2 f"
        assert isl.locator('[data-i-ms]').inner_text() == "250 ms"
        assert isl.locator('[data-i-score]').inner_text() == "0.6100"
        assert isl.locator('[data-i-spikes]').inner_text() == "0 seam spikes"
        assert isl.locator('[data-i-frame]').count() == c0["n_frames"]
        assert isl.locator('[data-i-cand]').count() == 25  # default max_lag 12
        # shift slider: d=+2 -> in phase 0.6261
        isl.locator("#i-h3sl-shift").evaluate(
            "(e) => { e.value = '2'; e.dispatchEvent(new Event('input')); }")
        assert isl.locator('[data-i-lag]').inner_text() == "+0 f"
        assert isl.locator('[data-i-score]').inner_text() == "0.6261"
        assert isl.locator('[data-i-verdict]').inner_text() == "in phase"
        assert isl.locator('[data-i-shift]').get_attribute("data-i-shift") == "2"
        assert isl.locator('[data-i-here]').count() == 1  # drift-table highlight
        # max_lag clamp law
        isl.locator("#i-h3sl-maxlag").evaluate(
            "(e) => { e.value = '0'; e.dispatchEvent(new Event('input')); }")
        assert isl.locator('[data-i-cand]').count() == 1
        assert isl.locator('[data-i-lag]').inner_text() == "+0 f"
        isl.locator("#i-h3sl-maxlag").evaluate(
            "(e) => { e.value = '12'; e.dispatchEvent(new Event('input')); }")
        isl.locator("#i-h3sl-shift").evaluate(
            "(e) => { e.value = '0'; e.dispatchEvent(new Event('input')); }")
        # sigma drives the seam cells
        isl.locator("#i-h3sl-sigma").evaluate(
            "(e) => { e.value = '1'; e.dispatchEvent(new Event('input')); }")
        assert isl.locator('[data-i-spikes]').inner_text() == "4 seam spikes"
        assert isl.locator('.h3sl-cell.h3sl-seam').count() == 4
        isl.locator("#i-h3sl-sigma").evaluate(
            "(e) => { e.value = '3'; e.dispatchEvent(new Event('input')); }")
        # clip radio -> seam-jump verdicts from the model
        isl.locator('[data-i-clip="seam-jump"]').click()
        assert isl.locator('[data-i-verdict]').inner_text() == "in phase"
        assert isl.locator('[data-i-score]').inner_text() == "0.0000"
        isl.locator('[data-i-clip="canonical-demo"]').click()
        # candidate-bar click (data action, not nav)
        isl.locator('[data-i-cand="-2"]').click()
        assert isl.locator('[data-i-here]').count() == 1

        # --- standalone demo (prefix d)
        page.goto(DEMO.as_uri())
        card = page.locator("#d-h3sl-card")
        card.wait_for()
        assert card.locator('[data-d-lag]').inner_text() == "+2 f"
        assert card.locator('[data-d-verdict]').inner_text() == "noticeable drift"
        assert card.locator('[data-d-frame]').count() == c0["n_frames"]
        card.locator("#d-h3sl-shift").evaluate(
            "(e) => { e.value = '-4'; e.dispatchEvent(new Event('input')); }")
        r = best_lag(c0["energy"], shift_s(c0["motion"], -4), 12)
        assert card.locator('[data-d-lag]').inner_text() == f"{r['lag']:+d} f"
        assert card.locator('[data-d-score]').inner_text() == f"{r['score']:.4f}"
        assert card.locator('[data-d-verdict]').inner_text() == grade(abs(r["lag"]))

        # layout + hygiene
        page.goto(HUB.as_uri())
        page.wait_for_timeout(300)
        overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        assert overflow <= 0, f"hub overflow {overflow}px at {viewport}"
        small = page.evaluate("""() => Array.from(document.querySelectorAll(
            '#h3-seam-lipsync .h3sl-reset,#h3-seam-lipsync input[type=range],'
            + '#h3-seam-lipsync .h3sl-cliplabel'))
            .filter(e => { const r = e.getBoundingClientRect();
                           return r.width > 0 && (r.height < 44 || r.width < 44); })
            .map(e => e.className)""")
        assert small == [], f"tap targets under 44px at {viewport}: {small}"
        gridcard = page.locator('#hub-grid a[href="h3-seam-lipsync-explorer.html"]')
        assert gridcard.count() == 1 and gridcard.first.is_visible()
        assert errors == [], f"console errors: {errors}"
        assert external == [], f"external requests: {external}"
        browser.close()
