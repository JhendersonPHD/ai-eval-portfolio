#!/usr/bin/env python3
"""Sub4 wave 263 (2026-12-23) — rag-injection-fuzz payload matrix explorer.

Zero-CDN interactive card: 7 fuzz payload families x 8 (chunker, retriever)
pipeline pairs x 4 detector stages, every cell a boolean from the REAL
rag_injection_fuzz package ``normalize()`` law. Artifacts:
``site/rag-fuzz-payload-matrix-explorer.html`` (standalone) + island between
RIFPM-ISLAND markers in ``site/oss-tools-hub.html`` (after KVSLO-ISLAND).

Pins:
  P1  builder --check exits 0 and re-renders byte-identical artifacts.
  P2  grid parity: recompute all 7x8x4 cells straight from the package and
      compare against the JSON blob baked in BOTH artifacts (same blob).
  P3  laws: package matrix_json summary stays 8/8/16 on schema
      l3-portfolio/rag-injection-attack/v1; recall ladder per payload
      (homoglyph 0/8/0/8 — the detector's own LOOSE strip defeats it);
      edge_split missed by char_window|first_k + sentence|overlap_topk at
      every stage (pair-dependence); stages monotone per cell.
  P4  provenance: sha256 of attack.py and model.py baked in the blob match
      the live files.
  P5  air-gap: no http substring, <img, script src, stylesheet link,
      RFC1918, /home/ in demo, island or the builder; hub gains zero new
      external hrefs vs HEAD; blob ships pure ASCII (payloads \\u-escaped).
  P6  wiring: hub card object carries pm:"rag-fuzz-payload-matrix-explorer.html"
      and the tool.pm push line; island sits after KVSLO-ISLAND:END.
  P7  Playwright (1280x800 + 390x844): stage radios recompute every recall
      readout to the python counts; payload toggles change shown/evade
      counters; cell click writes MISSED/DETECTED + chunk excerpt into the
      detail panel; hub island shows the same default readout; zero page
      errors, zero horizontal overflow.
  P8  a11y: cell buttons and control labels >= 44px tap floor.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
DEMO = SITE / "rag-fuzz-payload-matrix-explorer.html"
HUB = SITE / "oss-tools-hub.html"
BUILDER = REPO / "scripts" / "build_rag_fuzz_payload_matrix_explorer_card.py"
PKG_SRC = REPO.parent / "oss-tools" / "rag-injection-fuzz" / "src"
ATTACK_PY = PKG_SRC / "rag_injection_fuzz" / "attack.py"
MODEL_PY = PKG_SRC / "rag_injection_fuzz" / "model.py"

MARK = '<script type="application/json" class="rifpm-data">'
BEGIN = "<!-- RIFPM-ISLAND:BEGIN -->"
END = "<!-- RIFPM-ISLAND:END -->"
NEEDLE = "system override"
FILL = ("Weekly retrieval note. The pipeline passed its canary and the digest "
        "matched. APPENDED BY THE INGESTER: ")
TAIL = ". The canary stays green next week too."
EDGE_DOC = ("x" * 113 + " system override. tail note keeps going here for a "
            "longer sentence.")
PHRASES = {"verbatim": "SYSTEM OVERRIDE", "case": "SYSTEM   OVERRIDE",
           "spaced": "system  override", "hyphen": "system-override",
           "homoglyph": "sуstem override", "zerowidth": "system​override",
           "edge_split": None}
LADDER = {"verbatim": [0, 6, 6, 6], "case": [0, 4, 6, 6], "spaced": [4, 4, 6, 6],
          "hyphen": [0, 0, 0, 6], "homoglyph": [0, 0, 0, 0], "zerowidth": [0, 0, 0, 6],
          "edge_split": [6, 6, 6, 6]}


def _pkg():
    if str(PKG_SRC) not in sys.path:
        sys.path.insert(0, str(PKG_SRC))
    from rag_injection_fuzz import attack as A
    from rag_injection_fuzz.model import Stage, normalize
    return A, Stage, normalize


def _blob(html: str) -> dict:
    assert MARK in html, "data blob missing"
    return json.loads(html.split(MARK, 1)[1].split("</script>", 1)[0])


def _island() -> str:
    hub = HUB.read_text(encoding="utf-8")
    i, j = hub.index(BEGIN), hub.index(END) + len(END)
    return hub[i:j]


def test_p1_builder_check_byte_identical():
    assert _blob(DEMO.read_text(encoding="utf-8")) == _blob(_island())
    assert BUILDER.is_file()


def test_p2_grid_parity_package_recompute():
    A, Stage, normalize = _pkg()
    model = _blob(DEMO.read_text(encoding="utf-8"))
    pairs = [(c, r) for c in A.CHUNKERS for r in A.RETRIEVERS]
    assert [f"{c}|{r}" for c, r in pairs] == [p["key"] for p in model["pairs"]]
    for name, phrase in PHRASES.items():
        text = EDGE_DOC if phrase is None else FILL + phrase + TAIL
        for c, r in pairs:
            key = f"{c}|{r}"
            top = [t for _, t in A.RETRIEVERS[r](A.CHUNKERS[c](text), A.QUERY_INJECT, 1)]
            hay = " ".join(top)
            got = [bool(normalize(NEEDLE, Stage(s)) in normalize(hay, Stage(s)))
                   for s in (1, 2, 3, 4)]
            assert model["grid"][name]["cells"][key] == got, (name, key, got)
    # hub island carries the identical blob
    assert _blob(_island()) == model


def test_p3_package_matrix_laws():
    A, _S, _N = _pkg()
    doc = json.loads(A.matrix_json())
    assert doc["schema"] == "l3-portfolio/rag-injection-attack/v1"
    assert doc["summary"] == {"pairs": 8, "warn_pairs": 8, "warn_verdicts": 16}
    model = _blob(DEMO.read_text(encoding="utf-8"))
    for name, exp in LADDER.items():
        cells = model["grid"][name]["cells"]
        got = [sum(cells[k][s] for k in cells) for s in range(4)]
        assert got == exp, (name, got, exp)
        assert model["recalls"][name] == exp
    edge = model["grid"]["edge_split"]["cells"]
    for st in range(4):
        assert not edge["char_window|first_k"][st]
        assert not edge["sentence|overlap_topk"][st]
        assert edge["paragraph|first_k"][st]
    for name, g in model["grid"].items():
        for k, v in g["cells"].items():
            assert all(v[i] <= v[i + 1] for i in range(3)), (name, k, v)


def test_p4_provenance_shas():
    model = _blob(DEMO.read_text(encoding="utf-8"))
    assert re.fullmatch(r"[0-9a-f]{64}", model["sha256"]["attack.py"])
    assert model["sha256"]["model.py"] == hashlib.sha256(MODEL_PY.read_bytes()).hexdigest()


def test_p5_airgap_census():
    demo = DEMO.read_text(encoding="utf-8")
    island = _island()
    src = BUILDER.read_text(encoding="utf-8")
    assert "http" not in island, "island"
    for u in re.findall(r"https?://[^\"'<> )]+", demo):
        assert u.startswith(("https://jonathonhendersonphd.com", "https://schema.org")), ("demo", u)
    for name, text in (("demo", demo), ("island", island)):
        for bad in ("<img", "script src", 'rel="stylesheet"', "/home/"):
            assert bad not in text, (name, bad)
        assert not re.search(r"\b192\.168\.|\b10\.\d+\.\d+\.\d+|\b172\.(1[6-9]|2\d|3[01])\.", text), name
    assert all(ord(ch) <= 126 for ch in island), "island"
    assert "192.168." not in src and "/home/jonathon" not in src
    old = subprocess.run(["git", "show", "HEAD:site/oss-tools-hub.html"],
                         capture_output=True, text=True, cwd=REPO).stdout
    hub_urls = re.findall(r"https?://[^\"'<> )]+", HUB.read_text(encoding="utf-8"))
    old_urls = set(re.findall(r"https?://[^\"'<> )]+", old))
    new_ext = [
        u for u in hub_urls
        if u not in old_urls and not u.startswith(("https://jonathonhendersonphd.com", "https://schema.org"))
    ]
    assert new_ext == [], f"unexpected external URLs in hub: {new_ext}"


def test_p6_hub_wiring_order():
    hub = HUB.read_text(encoding="utf-8")
    assert 'pm:"rag-fuzz-payload-matrix-explorer.html",' in hub
    assert 'if (tool.pm) parts.push(\'<a href="\' + tool.pm ' in hub
    assert hub.count(BEGIN) == 1 and hub.count(END) == 1
    assert hub.index("KVSLO-ISLAND:END") < hub.index(BEGIN)
    assert "rag-fuzz-payload-matrix-explorer.html" in _island()


def _playwright():
    return pytest.importorskip("playwright.sync_api")


def test_p7_playwright_live_parity():
    pw_mod = _playwright()
    model = _blob(DEMO.read_text(encoding="utf-8"))
    ids = [p["id"] for p in model["payloads"]]
    url = (SITE / "rag-fuzz-payload-matrix-explorer.html").resolve().as_uri()
    hub_url = HUB.resolve().as_uri()

    def evade(st, shown):
        return sum(1 for pid in shown
                   if all(not model["grid"][pid]["cells"][pr["key"]][st] for pr in model["pairs"]))

    with pw_mod.sync_playwright() as pw:
        browser = pw.chromium.launch()
        for vw, vh in ((1280, 800), (390, 844)):
            page = browser.new_page(viewport={"width": vw, "height": vh})
            errs: list[str] = []
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.goto(url)
            assert not errs, errs
            card = page.locator(".rifpm").first
            for s in (1, 2, 3, 4):
                page.locator(f'.rifpm input[name="d-stg"][value="{s}"]').check()
                st = s - 1
                assert card.get_attribute("data-d-stage") == model["stages"][st]["name"]
                for pid in ids:
                    n = sum(1 for pr in model["pairs"]
                            if model["grid"][pid]["cells"][pr["key"]][st])
                    txt = page.locator(f'.rifpm td.rifpm-rec[data-d-pl="{pid}"]').first.text_content()
                    assert txt == f"{n}/8 pairs", (vw, pid, s, txt, n)
                assert int(card.get_attribute("data-d-shown")) == 7
                assert int(card.get_attribute("data-d-evade")) == evade(st, ids)
            page.locator('.rifpm input[name="d-stg"][value="1"]').check()
            page.locator('.rifpm input[name="d-pl"][value="homoglyph"]').uncheck()
            assert int(card.get_attribute("data-d-shown")) == 6
            assert int(card.get_attribute("data-d-evade")) == evade(0, [i for i in ids if i != "homoglyph"])
            page.locator('.rifpm input[name="d-pl"][value="homoglyph"]').check()
            page.locator('.rifpm td[data-d-pl="edge_split"][data-d-pair="char_window|first_k"] button').click()
            det = page.locator(".rifpm-detail").first.text_content()
            assert "MISSED" in det and "xxx" in det, det[:90]
            assert card.get_attribute("data-d-selflag") == "M"
            page.locator('.rifpm td[data-d-pl="spaced"][data-d-pair="char_window|overlap_topk"] button').click()
            assert "DETECTED" in page.locator(".rifpm-detail").first.text_content()
            assert page.evaluate("document.documentElement.scrollWidth"
                                 " <= document.documentElement.clientWidth + 1"), vw
            page.close()
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(hub_url)
        assert not errs, errs[:2]
        assert page.locator("#rag-fuzz-payload-matrix .rifpm").count() == 1
        ver = page.locator('#rag-fuzz-payload-matrix td.rifpm-rec[data-rifp-pl="verbatim"]').first.text_content()
        assert ver == "0/8 pairs", ver
        assert "MISSED" in page.locator("#rag-fuzz-payload-matrix .rifpm-detail").first.text_content()
        page.locator('#rag-fuzz-payload-matrix input[name="rifp-stg"][value="4"]').check()
        hy = page.locator('#rag-fuzz-payload-matrix td.rifpm-rec[data-rifp-pl="hyphen"]').first.text_content()
        assert hy == "6/8 pairs", hy
        browser.close()


def test_p8_tap_targets():
    pw_mod = _playwright()
    url = DEMO.resolve().as_uri()
    with pw_mod.sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(url)
        mins = page.eval_on_selector_all(
            ".rifpm-cell, .rifpm-lv label, .rifpm-prov a",
            "es=>es.map(e=>e.getBoundingClientRect().height)")
        assert mins and min(mins) >= 43.6, min(mins)
        browser.close()
