#!/usr/bin/env python3
"""Pins for the sub4 wave 256 judge-drift-check rubric tie-break explorer
card: standalone demo site/judge-drift-rubric-tiebreak-explorer.html + the
oss-tools-hub island. The zero-CDN law, the in-page canon/alpha/kappa ports
must reproduce the judge-drift-check package's own rubric_labels +
krippendorff_alpha + cohen_kappa over EVERY rater subset and tie-break
variant, the CLI fixture truth (BLOCK rc 2 score 204, max-delta 0.921 on
drop-ties) must be embedded, and Playwright must see the same at 1280x720
and 375x812 with no console errors."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from itertools import combinations
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"
DEMO = SITE / "judge-drift-rubric-tiebreak-explorer.html"
HUB = SITE / "oss-tools-hub.html"
BUILDER = ROOT / "scripts" / "build_judge_drift_tiebreak_demo.py"
TOOL_SRC = ROOT.parent / "oss-tools" / "judge-drift-check" / "src"
BEGIN = "<!-- JDT-ISLAND:BEGIN -->"
END = "<!-- JDT-ISLAND:END -->"
MODEL_RE = re.compile(
    r'<script type="application/json" class="jdt-data">(.*?)</script>', re.S)
SEV_ORDER = {"baseline": 0, "ok": 0, "warn": 1, "block": 2}


def _model(html: str) -> dict:
    m = MODEL_RE.search(html)
    assert m, "model script block missing"
    return json.loads(m.group(1).replace("<\\/", "</"))


def _island() -> str:
    src = HUB.read_text(encoding="utf-8")
    return src[src.index(BEGIN):src.index(END) + len(END)]


# ---------------------------------------------------------------- python ports
def _canon(J, variant, active, NI):
    """Port of the in-page canon(): agreement.rubric_labels exactly."""
    lab = {}
    for r, i, isa, c in J:
        if not active[r]:
            continue
        key = r * NI + i
        if key not in lab:
            lab[key] = c
        elif variant == 0 and isa == 1:
            lab[key] = c
        elif variant == 1 and isa == 0:
            lab[key] = c
    if variant == 3:
        return {k: v for k, v in lab.items() if v != 2}
    return lab


def _alpha(lab, NI):
    """Port of the in-page alphaFrom(): krippendorff_alpha (coincidence)."""
    by_item = {}
    for key, v in lab.items():
        by_item.setdefault(key % NI, []).append(v)
    vals = sorted(set(v for vs in by_item.values() for v in vs))
    K = len(vals)
    if K == 0:
        return None
    idx = {v: n for n, v in enumerate(vals)}
    co = [[0] * K for _ in range(K)]
    pairable = 0
    for vs in by_item.values():
        if len(vs) < 2:
            continue
        pairable += 1
        for a in range(len(vs)):
            for b in range(len(vs)):
                if a != b:
                    co[idx[vs[a]]][idx[vs[b]]] += 1
    if pairable == 0:
        return None
    nC = [sum(row) for row in co]
    n = sum(nC)
    obs = sum(co[c][d] for c in range(K) for d in range(K) if c != d) / n
    en = sum(nC[c] * nC[d] for c in range(K) for d in range(K) if c != d)
    exp = en / (n * (n - 1)) if n > 1 else 0.0
    if exp == 0.0:
        return 1.0
    return 1.0 - obs / exp


def _kappa(prs):
    """Port of the in-page kappaFrom(): agreement.cohen_kappa."""
    if not prs:
        return None
    tot = len(prs)
    po = sum(1 for a, b in prs if a == b) / tot
    exp = 0.0
    for c in sorted({x for p in prs for x in p}):
        s1 = sum(1 for p in prs if p[0] == c)
        s2 = sum(1 for p in prs if p[1] == c)
        exp += (s1 / tot) * (s2 / tot)
    if exp == 1.0:
        return 1.0 if po == 1.0 else 0.0
    return (po - exp) / (1.0 - exp)


def _band(a, rel=0.80, tent=2.0 / 3.0):
    if a is None:
        return "insufficient-raters"
    return "reliable" if a >= rel else ("tentative" if a >= tent else "unreliable")


def _severity(variant, delta, warn=0.10, block=0.25):
    if variant == 0:
        return "baseline"
    if delta is None:
        return "n/a"
    if abs(delta) > block:
        return "block"
    if abs(delta) > warn:
        return "warn"
    return "ok"


# ------------------------------------------------------------------- static pins
def test_builder_check_in_sync():
    r = subprocess.run([sys.executable, str(BUILDER), "--check"],
                       capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, r.stderr
    assert "in sync" in r.stdout


def test_demo_zero_cdn():
    html = DEMO.read_text(encoding="utf-8")
    assert "<script src=" not in html
    assert "@import" not in html
    assert "fetch(" not in html and "XMLHttpRequest" not in html
    for u in re.findall(r'https?://[^\s"\')<>]+', html):
        assert u.startswith("https://jonathonhendersonphd.com/"), u


def test_island_zero_cdn():
    isl = _island()
    assert "http" not in isl, "island must carry zero absolute URLs"
    assert isl.count(BEGIN) == 1 and isl.count(END) == 1
    assert '<style id="jdt-card-css">' in isl
    assert 'id="judge-rubric-tiebreak"' in isl
    assert 'href="judge-drift-rubric-tiebreak-explorer.html"' in isl
    assert isl.count('class="jdt-data"') == 1


def test_model_embeds_cli_truth():
    m = _model(DEMO.read_text(encoding="utf-8"))
    assert m["rc"] == 2 and m["decision"] == "block" and m["score"] == 204
    assert m["seed"] == 20261223 and m["version"] == "0.4.0"
    assert m["counts"] == {"raters": 3, "items": 6, "judgments": 43, "ties": 3}
    rows = {r["variant"]: r for r in m["rows"]}
    assert rows["ab-order"]["alpha"] == pytest.approx(0.42056074766355145)
    assert rows["ba-order"]["alpha"] == pytest.approx(0.4301470588235293)
    assert rows["file-order"]["alpha_delta"] == pytest.approx(-0.5794392523364486)
    assert rows["drop-ties"]["alpha_delta"] == pytest.approx(-0.9205607476635514)
    assert all(r["band"] == "unreliable" for r in m["rows"])
    assert "score 204" in m["summary"] and "max-delta 0.921" in m["summary"]
    assert m["pos"] == {"pairs": 11, "flips": 4, "rate": pytest.approx(4 / 11)}


def test_python_port_matches_package_all_subsets():
    """The in-page law (ported here) must equal the tool package's own
    rubric_labels + krippendorff_alpha + cohen_kappa for every rater subset
    and every tie-break variant — no hand-typed numbers anywhere."""
    sys.path.insert(0, str(TOOL_SRC))
    from judge_drift_check.agreement import rubric_labels, cohen_kappa, canonical_labels
    from judge_drift_check.metrics import krippendorff_alpha
    from judge_drift_check.fixtures import load_fixture_parsed

    items, judgments = load_fixture_parsed()
    NI = len(items)
    raters = sorted({j.rater for j in judgments})
    ri = {r: k for k, r in enumerate(raters)}
    ii = {t.id: k for k, t in enumerate(items)}
    ci = {"response_a": 0, "response_b": 1, "tie": 2}
    J = [[ri[j.rater], ii[j.item_id],
          1 if j.presented_first == "response_a" else 0, ci[j.choice]]
         for j in judgments]
    m = _model(DEMO.read_text(encoding="utf-8"))
    assert m["J"] == J and m["raters"] == raters

    def subsets():
        for k in range(len(raters) + 1):
            for comb in combinations(range(len(raters)), k):
                yield [r not in comb for r in range(len(raters))]

    for active in subsets():
        for v, name in enumerate(("ab-order", "ba-order", "file-order", "drop-ties")):
            if v == 3:
                # package drop-ties = FIRST-OCCURRENCE canonical minus ties
                lab = rubric_labels(judgments, "drop-ties")
            else:
                lab = rubric_labels(judgments, name)
            pkg = {ri[r] * NI + ii[t]: ci[c]
                   for (r, t), c in lab.items() if active[ri[r]]}
            mine = _canon(J, v, active, NI)
            assert mine == pkg, (v, active)
            a_mine = _alpha(mine, NI)
            pkg_tup = {k: c for k, c in lab.items() if active[ri[k[0]]]}
            a_pkg = krippendorff_alpha(pkg_tup) if pkg_tup else None
            if a_pkg is not None:
                assert a_mine == pytest.approx(a_pkg, abs=1e-12), (v, active)
    # pairwise agreement: package rows vs embedded model vs in-page ports
    from judge_drift_check.agreement import pairwise_agreement
    cl = canonical_labels(judgments)
    pkg_rows = pairwise_agreement(cl)
    cl_int = {ri[r] * NI + ii[t]: ci[c] for (r, t), c in cl.items()}
    assert len(m["pairs"]) == len(pkg_rows) == 3
    for p_row, m_pair in zip(pkg_rows, m["pairs"]):
        assert (p_row.rater_a, p_row.rater_b) == (m_pair["a"], m_pair["b"])
        assert p_row.shared_items == m_pair["n"]
        ia, ib = ri[p_row.rater_a], ri[p_row.rater_b]
        shared = sorted(i for i in range(NI)
                        if ia * NI + i in cl_int and ib * NI + i in cl_int)
        assert len(shared) == p_row.shared_items
        prs = [(cl_int[ia * NI + i], cl_int[ib * NI + i]) for i in shared]
        assert _kappa(prs) == pytest.approx(p_row.kappa, abs=1e-12)
        assert cohen_kappa([(cl[(p_row.rater_a, items[i].id)],
                             cl[(p_row.rater_b, items[i].id)]) for i in shared]) \
            == pytest.approx(m_pair["ka"], abs=1e-12)
        sub = {ia * NI + i: cl_int[ia * NI + i] for i in shared}
        sub.update({ib * NI + i: cl_int[ib * NI + i] for i in shared})
        assert _alpha(sub, NI) == pytest.approx(p_row.alpha, abs=1e-12)
        assert p_row.alpha == pytest.approx(m_pair["al"], abs=1e-12)


def test_severity_ladder_and_verdict():
    m = _model(DEMO.read_text(encoding="utf-8"))
    base = {r["variant"]: r["alpha"] for r in m["rows"]}
    d = lambda v: (base[v] - base["ab-order"]) if v != "ab-order" else None
    assert _severity(0, None) == "baseline"
    assert _severity(1, d("ba-order")) == "ok"
    assert _severity(2, d("file-order")) == "block"
    assert _severity(3, d("drop-ties")) == "block"
    # verdict = worst row severity
    sevs = [_severity(1, d("ba-order")), _severity(2, d("file-order")),
            _severity(3, d("drop-ties"))]
    worst = max(sevs, key=lambda s: SEV_ORDER[s])
    assert worst == "block"
    # clamp law warn <= block: dragging block under warn snaps block up
    warn, block = 0.10, 0.05
    if warn > block:
        block = warn
    assert block == 0.10 and _severity(1, d("ba-order"), warn, block) == "ok"
    warn2, block2 = 0.40, 0.10
    if warn2 > block2:
        block2 = warn2
    assert block2 == 0.40
    assert _severity(3, d("drop-ties"), warn2, block2) == "block"


def test_rater_drop_band_flip():
    """Dropping judge-beta lifts ab-order to 0.7273 -> band 'tentative'
    (live law, matches the package for the two remaining raters)."""
    sys.path.insert(0, str(TOOL_SRC))
    from judge_drift_check.agreement import rubric_labels
    from judge_drift_check.metrics import krippendorff_alpha
    from judge_drift_check.fixtures import load_fixture_parsed
    items, judgments = load_fixture_parsed()
    raters = sorted({j.rater for j in judgments})
    keep = [j for j in judgments if j.rater != "judge-beta"]
    lab = rubric_labels(keep, "ab-order")
    a = krippendorff_alpha(lab)
    assert a == pytest.approx(0.7272727272727273, abs=1e-12)
    assert _band(a) == "tentative"


def test_hub_wiring():
    src = HUB.read_text(encoding="utf-8")
    assert src.count('tiebreak:"judge-drift-rubric-tiebreak-explorer.html"') == 1
    assert src.count("if (tool.tiebreak) parts.push") == 1
    assert src.count('if (tool.kappa) parts.push') == 1
    i_field = src.index('tiebreak:"judge-drift-rubric-tiebreak-explorer.html"')
    i_judge = src.index('{id:"judge-drift-check"')
    assert 0 < i_field - i_judge < 200
    assert src.count(BEGIN) == 1 and src.count(END) == 1


def test_css_tap_floor_and_theme():
    html = DEMO.read_text(encoding="utf-8")
    css = re.search(r"<style>(.*?)</style>", html, re.S).group(1)
    assert ".jdt-chip{min-height:44px" in css
    assert ".jdt-reset{min-height:44px" in css
    assert ".jdt-slider{display:flex;align-items:center;gap:10px;min-height:44px" in css
    assert ".jdt-cell:focus-visible" in css or "jdt-chip:focus-visible" in css
    assert "var(--jdt-" in css


def test_structure_pins():
    html = DEMO.read_text(encoding="utf-8")
    assert 'data-jdt-root' in html and 'data-jdt="verdict"' in html
    for k in ("heat", "ladder", "kappa", "detail", "stats", "warn", "block",
              "reset", "meta", "warn-out", "block-out"):
        assert f'data-jdt="{k}"' in html, k
    assert html.count("data-jdt-var=") == 4
    assert html.count("data-jdt-rater=") == 3
    assert "window.jdtInit" in html and "DOMContentLoaded" in html
    assert 'name="viewport"' in html
    assert "<!DOCTYPE html>" in html and 'lang="en"' in html


def test_no_secret_lan_or_home_paths():
    for p in (DEMO, HUB, BUILDER):
        t = p.read_text(encoding="utf-8")
        assert "192.168." not in t, p
        assert "/home/" not in t, p
        assert "sk-" not in t and "ghp_" not in t and "AKIA" not in t, p


def _dom_counts(m: dict) -> dict:
    """Expected DOM classes from the embedded model: .jdt-dis marks cells
    whose VALUE differs from the ab-order baseline; .jdt-drop marks ∅ cells
    (absent judgments or removed by drop-ties); .jdt-tie marks tie labels."""
    ab = m["cells"][0]
    n = len(ab)
    out = {}
    for v, name in enumerate(("ab-order", "ba-order", "file-order", "drop-ties")):
        cells = m["cells"][v]
        out[name] = {
            "dis": sum(1 for k in range(n)
                       if cells[k] is not None and cells[k] != ab[k]),
            "drop": sum(1 for k in range(n) if cells[k] is None),
            "tie": sum(1 for k in range(n) if cells[k] == 2),
        }
    return out


def test_disagreement_counts_from_model():
    """Model-level cell diffs vs the in-page DOM classes."""
    m = _model(DEMO.read_text(encoding="utf-8"))
    ab = m["cells"][0]
    out = {}
    for v, name in enumerate(("ab-order", "ba-order", "file-order", "drop-ties")):
        out[name] = sum(1 for a, b in zip(ab, m["cells"][v]) if a != b)
    assert out["ab-order"] == 0
    # drop-ties = first-occurrence canonical minus tie labels: 4 file-vs-ab
    # diffs + 3 tie removals, overlaps net to 7
    assert out["drop-ties"] == 7
    assert out["ba-order"] >= 1 and out["file-order"] >= 1
    dom = _dom_counts(m)
    assert dom["ab-order"]["tie"] == 3
    assert dom["ab-order"]["dis"] == 0
    # DOM .jdt-dis counts only VALUE diffs; the 3 removed ties render as ∅
    assert dom["drop-ties"]["dis"] == out["file-order"]
    assert dom["drop-ties"]["drop"] - dom["ab-order"]["drop"] == 3


# -------------------------------------------------------------------- playwright
@pytest.mark.parametrize("viewport", [(1280, 720), (375, 812)])
def test_playwright_island_and_demo(viewport):
    from playwright.sync_api import sync_playwright

    dom = _dom_counts(_model(DEMO.read_text(encoding="utf-8")))
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(HUB.as_uri())
        island = page.locator("#judge-rubric-tiebreak")
        island.wait_for()
        assert island.locator('[data-jdt="verdict"]').inner_text() == "BLOCK"
        assert island.locator('[data-jdt="ladder"] tr').count() == 5
        assert island.locator('[data-jdt="heat"] td span[data-jdt-cell]').count() == 18
        assert island.locator(".jdt-cell.jdt-tie").count() == 3
        assert island.locator(".jdt-cell.jdt-dis").count() == dom["ab-order"]["dis"]
        assert island.locator(".jdt-cell.jdt-drop").count() == dom["ab-order"]["drop"]
        # tie-break policy switch drives the matrix
        for name in ("ba-order", "file-order", "drop-ties"):
            vi = ("ab-order", "ba-order", "file-order", "drop-ties").index(name)
            island.locator(f'[data-jdt-var="{vi}"]').click()
            assert island.locator(".jdt-cell.jdt-dis").count() == dom[name]["dis"], name
            assert island.locator(".jdt-cell.jdt-drop").count() == dom[name]["drop"], name
            assert island.locator(".jdt-cell.jdt-tie").count() == dom[name]["tie"], name
        # cell readout: judge-beta / q06 is the flip cell (response_b wins under ab-order)
        island.locator('[data-jdt-cell="17"]').click()
        detail = island.locator('[data-jdt="detail"]').inner_text()
        assert "judge-beta" in detail and "q06" in detail and "response_b" in detail
        # rater toggle: dropping judge-beta flips ab-order band to tentative live
        island.locator('[data-jdt-rater="2"]').click()
        rows = island.locator('[data-jdt="ladder"] tr')
        assert rows.nth(1).locator("td").nth(3).inner_text() == "tentative"
        assert island.locator('[data-jdt="heat"] td span[data-jdt-cell]').count() == 12
        # threshold clamp law: warn <= block (sibling snaps)
        island.locator('[data-jdt="block"]').evaluate(
            "(e, v) => { e.value = v; e.dispatchEvent(new Event('input')); }", "0.01")
        assert island.locator('[data-jdt="block-out"]').inner_text() == "0.10"
        island.locator('[data-jdt="warn"]').evaluate(
            "(e, v) => { e.value = v; e.dispatchEvent(new Event('input')); }", "0.40")
        assert island.locator('[data-jdt="block-out"]').inner_text() == "0.40"
        # reset restores CLI defaults
        island.locator('[data-jdt="reset"]').click()
        assert island.locator('[data-jdt="verdict"]').inner_text() == "BLOCK"
        assert island.locator('[data-jdt="warn-out"]').inner_text() == "0.10"
        assert island.locator('[data-jdt="block-out"]').inner_text() == "0.25"
        assert island.locator('[data-jdt="heat"] td span[data-jdt-cell]').count() == 18
        # tap targets + overflow + grid card link
        small = page.evaluate("""(sel) => Array.from(document.querySelectorAll(sel))
            .filter(e => { const r = e.getBoundingClientRect();
                           return r.width > 0 && (r.height < 44 || r.width < 44); })
            .map(e => e.className)""",
                              '.jdt-chip,.jdt-reset,[data-jdt="warn"],[data-jdt="block"]')
        assert small == [], f"tap targets under 44px at {viewport}: {small}"
        overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        assert overflow <= 0, f"hub overflow {overflow}px at {viewport}"
        card = page.locator('#hub-grid a[href="judge-drift-rubric-tiebreak-explorer.html"]')
        assert card.count() == 1 and card.first.is_visible()
        # standalone demo: same law + back link
        page.goto(DEMO.as_uri())
        assert page.locator('[data-jdt="verdict"]').inner_text() == "BLOCK"
        assert page.locator('[data-jdt="ladder"] tr').count() == 5
        back = page.locator('a[href="oss-tools-hub.html"]')
        assert back.count() >= 1 and back.first.is_visible()
        overflow = page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        assert overflow <= 0, f"demo overflow {overflow}px at {viewport}"
        assert errors == [], f"console/page errors: {errors}"
        browser.close()
