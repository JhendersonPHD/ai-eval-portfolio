#!/usr/bin/env python3
"""test_wave338_chip_builder_pins.py — W338 (Wave 158): pins for the
committed W333 chip builder (scripts/build_card_metric_chips.py).

The builder splits the job into an editorial SELECTION (CHIP_SPECS: which
metric phrases each card highlights) and MECHANICAL laws re-derived from
the page on every run: provenance (chip ⊆ its own card's <p>), byte-exact
row serialization, and 14/14 kicker coverage. These pins hold both halves:

* L1 (pure): spec shape; render_row determinism; build idempotence; and
  each drift class (prose drift, markup drift, missing/unknown kicker,
  duplicate kicker) is caught with a per-kicker problem line.
* L2 (tmp_path air-gap): the REAL CLI drives fixture pages — --check rc 0
  on a clean fixture, rc 1 with the kicker named on drift, and default
  mode repairs a mangled row so a second --check passes.
* L3 (live): --check on site/index.html is rc 0 (the committed page IS
  the builder's output — no drift since W333), and every live row equals
  render_row(CHIP_SPECS[kicker]) byte-for-byte.

No network, no browser: the builder is pure text, so the pins are too.
"""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from pathlib import Path
REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
INDEX = SITE / "index.html"
BUILDER = REPO / "scripts" / "build_card_metric_chips.py"

CARDS = 14
N_CHIPS = 29  # measured from the live page: 29 ex-chip spans on 14 cards


def _load():
    spec = importlib.util.spec_from_file_location("cbc_w338", BUILDER)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CBC = _load()


def _fixture_html(prose_overrides: dict[str, str] | None = None,
                  row_mutator=None) -> str:
    """A minimal 14-card page built from the builder's own spec.

    Prose comes from the live index (the real card copy); rows come from
    render_row(CHIP_SPECS). Prose for a card can be overridden, and rows
    can be mutated, to drive the drift classes.
    """
    live = INDEX.read_text(encoding="utf-8")
    live_cards = re.findall(
        r'<article class="explainer-card">(.*?)</article>', live, re.S)
    prose = {}
    for c in live_cards:
        k = re.search(r'<span class="ex-kicker">([^<]*)</span>', c).group(1)
        prose[k] = re.search(r"<p>(.*?)</p>", c, re.S).group(1)

    cards = []
    for kicker, chips in CBC.CHIP_SPECS.items():
        para = (prose_overrides or {}).get(kicker, prose[kicker])
        row = CBC.render_row(chips)
        if row_mutator:
            row = row_mutator(kicker, row)
        cards.append(
            '<article class="explainer-card">'
            f'<span class="ex-kicker">{kicker}</span>'
            "<h4>Fixture card</h4>"
            f"<p>{para}</p>"
            f"{row}"
            '<a class="ex-cta" href="x.html">Open Deep Dive &rarr;</a>'
            "</article>")
    return "\n".join(cards)


# ------------------------------------------------------------ L1: pure laws
def test_specs_cover_fourteen_unique_kickers():
    assert len(CBC.CHIP_SPECS) == CARDS
    assert len(set(CBC.CHIP_SPECS)) == len(CBC.CHIP_SPECS)
    for kicker, chips in CBC.CHIP_SPECS.items():
        assert kicker and chips, kicker
        assert all(isinstance(c, str) and c.strip() for c in chips), kicker
    assert sum(len(v) for v in CBC.CHIP_SPECS.values()) == N_CHIPS


def test_render_row_shape_and_determinism():
    chips = CBC.CHIP_SPECS["Case Study 22"]
    row = CBC.render_row(chips)
    assert row.startswith('<div class="ex-chips" role="group" '
                          'aria-label="Measured results">')
    assert row.endswith("</div>")
    assert len(re.findall(r'<span class="ex-chip">[^<]*</span>', row)) == len(chips)
    assert "\n" not in row
    assert CBC.render_row(chips) == row  # deterministic


def test_build_is_idempotent_on_a_clean_page():
    html = _fixture_html()
    once, problems = CBC.apply(html)
    assert problems == [], problems
    assert once == html
    twice, problems2 = CBC.apply(once)
    assert (twice, problems2) == (once, problems)


def test_prose_drift_is_caught_per_kicker():
    # A card edit that removes the chip's number from its prose.
    html = _fixture_html(
        prose_overrides={"Case Study 22":
                         "19.8 GiB of pinned tables moved to NVMe only."})
    out, problems = CBC.apply(html)
    assert any("Case Study 22" in p and "substring" in p for p in problems), problems
    # Everything else stays clean.
    assert all("Case Study 22" in p for p in problems), problems


def test_markup_drift_is_caught_and_repaired():
    def mangle(kicker: str, row: str) -> str:
        if kicker == "Case Study 24":
            return row.replace('<span class="ex-chip">',
                               '<span class="ex-chip x">')
        return row

    html = _fixture_html(row_mutator=mangle)
    out, problems = CBC.apply(html)
    assert any("Case Study 24" in p and "drifted" in p for p in problems), problems
    assert CBC.render_row(CBC.CHIP_SPECS["Case Study 24"]) in out  # repaired
    assert not any("Case Study 22" in p for p in problems), problems


def test_missing_unknown_and_duplicate_kickers_are_caught():
    html = _fixture_html().replace("Case Study 26", "Case Study 99")
    _, problems = CBC.apply(html)
    assert any("unknown kicker" in p and "Case Study 99" in p for p in problems), problems
    assert any("card missing" in p and "Case Study 26" in p for p in problems), problems

    dup = _fixture_html()
    dup += ('\n<article class="explainer-card">'
            '<span class="ex-kicker">Case Study 33</span><p>x</p>'
            + CBC.render_row(CBC.CHIP_SPECS["Case Study 33"]) + "</article>")
    _, problems = CBC.apply(dup)
    assert any("appears 2 times" in p and "Case Study 33" in p for p in problems), problems


def test_card_count_drift_is_caught():
    html = _fixture_html()
    html = html[:html.index("<article", html.index("<article") + 1)]
    # keep one full card only -> count drift
    one = re.findall(r'<article class="explainer-card">.*?</article>', html, re.S)
    truncated = one[0]
    _, problems = CBC.apply(truncated)
    assert any("card count" in p for p in problems), problems


# ------------------------------------------------------------ L2: CLI air-gap
def _cli(tmp: Path, page: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(BUILDER), "--index", str(page), *extra],
        capture_output=True, text=True, timeout=60)


def test_cli_check_passes_on_a_clean_fixture(tmp_path):
    page = tmp_path / "index.html"
    page.write_text(_fixture_html(), encoding="utf-8")
    r = _cli(tmp_path, page, "--check")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "OK" in r.stdout and str(CARDS) in r.stdout
    assert page.read_text(encoding="utf-8") == _fixture_html()  # never writes


def test_cli_check_fails_with_kicker_named_on_drift(tmp_path):
    page = tmp_path / "index.html"
    page.write_text(_fixture_html(
        prose_overrides={"Hero Overview":
                         "A tour with no numbers at all."}), encoding="utf-8")
    r = _cli(tmp_path, page, "--check")
    assert r.returncode == 1, r.stdout + r.stderr
    assert "DRIFT" in r.stdout and "Hero Overview" in r.stdout


def test_cli_default_mode_repairs_and_reruns_clean(tmp_path):
    page = tmp_path / "index.html"
    page.write_text(_fixture_html(
        row_mutator=lambda k, row: row.replace('<span class="ex-chip">',
                                               '<span class="ex-chip stale">')
        if k == "Case Study 05" else row), encoding="utf-8")
    r = _cli(tmp_path, page)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "REWROTE" in r.stdout
    fixed = page.read_text(encoding="utf-8")
    assert CBC.render_row(CBC.CHIP_SPECS["Case Study 05"]) in fixed
    r2 = _cli(tmp_path, page, "--check")
    assert r2.returncode == 0, r2.stdout + r2.stderr


# ------------------------------------------------------------ L3: live page
def test_live_index_passes_check_rc0():
    r = subprocess.run([sys.executable, str(BUILDER), "--check"],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    assert f"OK: {CARDS} cards, {N_CHIPS} chips" in r.stdout


def test_live_rows_are_byte_identical_to_the_spec():
    html = INDEX.read_text(encoding="utf-8")
    live, problems = CBC.apply(html)
    assert problems == [], problems
    assert live == html, "the committed page is not the builder's output"
    for card in re.findall(
            r'<article class="explainer-card">(.*?)</article>', html, re.S):
        kicker = re.search(r'<span class="ex-kicker">([^<]*)</span>',
                           card).group(1)
        para = re.search(r"<p>(.*?)</p>", card, re.S).group(1)
        row = re.search(r'<div class="ex-chips"[^>]*>.*?</div>', card, re.S)
        assert row and row.group(0) == CBC.render_row(CBC.CHIP_SPECS[kicker])
        for chip in re.findall(r'<span class="ex-chip">([^<]*)</span>',
                               row.group(0)):
            assert chip in para, (kicker, chip)