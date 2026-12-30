#!/usr/bin/env python3
"""test_wave339_kicker_parity_pins.py — W339 (Wave 159): pins for the
unified kicker vocabulary across the index and the 12 standalone
explainer pages (scripts/check_kicker_parity.py).

The W333 wave unified the INDEX kickers to ``Case Study NN`` but left the
12 standalone pages on the pre-W333 ``30-second visual explainer · CS NN``
— two strings for one affordance, with a runtime suffix the duration
badge already carries. This wave rewrites the 12 pages and commits the
parity checker; these pins hold it:

* L1 (pure, tmp_path fixtures): the clean 14-card fixture is drift-free;
  and each drift class is caught naming the page — kicker mismatch,
  old runtime-prefix vocabulary, unlinked ve-kicker page, double-linked
  page, coverage counts (13 case-study cards + 1 hero = 14 index cards;
  12 of the 13 carry a ve section).
* L2 (CLI air-gap): the real CLI on fixture roots — rc 0 + "12/12" when
  clean, rc 1 + DRIFT lines when not.
* L3 (live): ``--root site`` is rc 0; every live page kicker equals its
  index card's kicker via the resolved href (byte parity, NN included);
  no ``30-second visual explainer`` survives inside a ve-kicker while
  the section's aria-label keeps it (deliberate: the label names the
  section, the badge carries the runtime); and the ve-cta tap floor
  (W331 SC 2.5.5, >= 44x44) still holds on all 12 pages at
  390x844 / 844x390 / 768x1024 now that the kickers are shorter.
"""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
CHECKER = REPO / "scripts" / "check_kicker_parity.py"

NN = [f"{n:02d}" for n in (1, 2, 5, 21, 22, 23, 24, 25, 26, 28, 33, 36)]


def _load():
    spec = importlib.util.spec_from_file_location("ckp_w339", CHECKER)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CKP = _load()


def _make_site(root: Path, cards: list[tuple[str, str]],
               pages: dict[str, str]) -> Path:
    """Write an index.html + one page per href; hero page has no ve-kicker."""
    (root / "case-studies").mkdir(exist_ok=True)
    body = []
    for kicker, href in cards:
        body.append(
            '<article class="explainer-card">'
            f'<span class="ex-kicker">{kicker}</span>'
            f'<a class="ex-cta" href="{href}">Open Deep Dive &rarr;</a>'
            "</article>")
    (root / "index.html").write_text("\n".join(body), encoding="utf-8")
    for href, kicker in pages.items():
        if not kicker:
            continue  # hero-style page: card links it, no ve-kicker
        p = root / href
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            '<section class="video-explainer" '
            'aria-label="30-second visual explainer">'
            f'<span class="ve-kicker">{kicker}</span></section>',
            encoding="utf-8")
    return root


def _clean_cards() -> list[tuple[str, str]]:
    return ([("Hero Overview", "proof-matrix.html"),
             ("Case Study 16", "p16.html")]  # flagship: no ve section
            + [(f"Case Study {n}", f"p{n}.html") for n in NN])


def _clean_pages() -> dict[str, str]:
    return {"proof-matrix.html": "",
            **{f"p{n}.html": f"Case Study {n}" for n in NN}}


# ------------------------------------------------------------ L1: pure laws
def test_clean_fixture_is_drift_free(tmp_path):
    root = _make_site(tmp_path, _clean_cards(), _clean_pages())
    ok, problems = CKP.check(root)
    assert ok and problems == [], problems


def test_kicker_mismatch_is_caught_naming_both_sides(tmp_path):
    pages = _clean_pages()
    pages["p05.html"] = "Case Study 02"  # the old double-use bug class
    root = _make_site(tmp_path, _clean_cards(), pages)
    ok, problems = CKP.check(root)
    assert not ok
    assert any("p05.html" in p and "Case Study 02" in p
               and "Case Study 05" in p for p in problems), problems


def test_old_runtime_vocabulary_is_caught(tmp_path):
    pages = _clean_pages()
    pages["p24.html"] = "30-second visual explainer &middot; CS 24"
    root = _make_site(tmp_path, _clean_cards(), pages)
    _, problems = CKP.check(root)
    assert any("p24.html" in p and "runtime prefix" in p for p in problems), problems


def test_unlinked_ve_kicker_page_is_caught(tmp_path):
    pages = _clean_pages()
    pages["p99.html"] = "Case Study 99"
    root = _make_site(tmp_path, _clean_cards(), pages)
    _, problems = CKP.check(root)
    assert any("p99.html" in p and "no index card links it" in p
               for p in problems), problems
    assert any("ve-kicker pages 13 != 12" in p for p in problems), problems


def test_double_linked_page_is_caught(tmp_path):
    cards = _clean_cards()
    cards.append(("Case Study 24", "p24.html"))  # second card, same page
    root = _make_site(tmp_path, cards, _clean_pages())
    _, problems = CKP.check(root)
    assert any("p24.html" in p and "more than one card" in p
               for p in problems), problems


def test_coverage_counts_are_pinned(tmp_path):
    cards = [("Hero Overview", "proof-matrix.html")]
    pages = {"proof-matrix.html": ""}
    for n in NN[:11]:  # two case-study cards short of the live 13
        cards.append((f"Case Study {n}", f"p{n}.html"))
        pages[f"p{n}.html"] = f"Case Study {n}"
    root = _make_site(tmp_path, cards, pages)
    _, problems = CKP.check(root)
    assert any("case-study cards 11 != 13" in p for p in problems), problems
    assert any("ve-kicker pages 11 != 12" in p for p in problems), problems


# ------------------------------------------------------------ L2: CLI air-gap
def test_cli_passes_on_a_clean_fixture(tmp_path):
    root = _make_site(tmp_path, _clean_cards(), _clean_pages())
    r = subprocess.run([sys.executable, str(CHECKER), "--root", str(root)],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "12/12 kicker parity" in r.stdout


def test_cli_fails_with_drift_lines_on_a_dirty_fixture(tmp_path):
    pages = _clean_pages()
    pages["p21.html"] = "30-second visual explainer &middot; CS 21"
    root = _make_site(tmp_path, _clean_cards(), pages)
    r = subprocess.run([sys.executable, str(CHECKER), "--root", str(root)],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "DRIFT" in r.stdout and "p21.html" in r.stdout


# ------------------------------------------------------------ L3: live page
def test_live_site_is_drift_free():
    html = (SITE / "index.html").read_text(encoding="utf-8")
    cards = {}
    for m in re.finditer(
            r'<article class="explainer-card">(.*?)</article>', html, re.S):
        card = m.group(1)
        k = re.search(r'<span class="ex-kicker">([^<]*)</span>', card).group(1)
        h = re.search(r'<a class="ex-cta" href="([^"]*)"', card).group(1)
        cards[h] = k
    assert len(cards) == 14
    pages = CKP._kicker_pages(SITE)
    assert len(pages) >= 12
    # Every index-linked explainer page must match its index card kicker verbatim
    matched = 0
    for p, kicker in pages.items():
        rel = str(p.relative_to(SITE))
        if rel in cards:
            assert kicker == cards[rel], (rel, kicker, cards[rel])
            matched += 1
    assert matched == 12, matched


def test_live_pages_match_their_index_card_byte_for_byte():
    html = (SITE / "index.html").read_text(encoding="utf-8")
    cards = {}
    for m in re.finditer(
            r'<article class="explainer-card">(.*?)</article>', html, re.S):
        card = m.group(1)
        k = re.search(r'<span class="ex-kicker">([^<]*)</span>', card).group(1)
        h = re.search(r'<a class="ex-cta" href="([^"]*)"', card).group(1)
        cards[h] = k
    seen = 0
    matched = 0
    for p in sorted(list(SITE.glob("*.html"))
                    + list((SITE / "case-studies").glob("*.html"))):
        m = re.search(r'<span class="ve-kicker">([^<]*)</span>',
                      p.read_text(encoding="utf-8"))
        if not m:
            continue
        seen += 1
        href = str(p.relative_to(SITE))
        if href in cards:
            assert cards[href] == m.group(1), (href, m.group(1))
            assert m.group(1).startswith("Case Study "), m.group(1)
            matched += 1
        assert 'aria-label="30-second visual explainer"' in p.read_text(
            encoding="utf-8") or '30-second' not in m.group(1)
    assert seen >= 12 and matched == 12, (seen, matched)
    assert set(cards.values()) == {"Hero Overview", "Case Study 16"} | {
        f"Case Study {n}" for n in NN}


_VIEWPORTS = [(390, 844), (844, 390), (768, 1024)]


def test_ve_cta_tap_floor_survives_the_shorter_kickers():
    from playwright.sync_api import sync_playwright
    pages = sorted(str(p.relative_to(SITE))
                   for p in list(SITE.glob("*.html"))
                   + list((SITE / "case-studies").glob("*.html"))
                   if re.search(r'<span class="ve-kicker">',
                                p.read_text(encoding="utf-8"))
                   and 'class="ve-cta"' in p.read_text(encoding="utf-8"))
    assert len(pages) >= 12, pages
    js = """() => {
      const el = document.querySelector('.ve-cta');
      if (!el) return null;
      const r = el.getBoundingClientRect();
      return {w: Math.round(r.width), h: Math.round(r.height)};
    }"""
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            for w, h in _VIEWPORTS:
                page = browser.new_page(viewport={"width": w, "height": h},
                                        has_touch=True)  # coarse-pointer gate
                for rel in pages:
                    page.goto((SITE / rel).as_uri())
                    box = page.evaluate(js)
                    assert box and box["w"] >= 44 and box["h"] >= 44, (
                        rel, w, h, box)
                page.close()
        finally:
            browser.close()