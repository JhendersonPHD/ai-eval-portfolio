#!/usr/bin/env python3
"""test_wave333_card_metric_chips.py — W333 metric-highlight chips + unified
kicker / runtime / Deep-Dive affordances on the 14 flagship explainer cards
(Wave 153, 2026-12-22).

The load-bearing claim is that **no chip invented a number**. Every chip
string is asserted to be an exact substring of its own card's `<p>`, so a
chip can never out-claim the prose it summarises. This is the invariant a
future editor breaks first (copying a headline number onto the wrong card),
so it is re-derived from the live DOM, not from a fixture.

Measured before this wave (Playwright, 1280x720 and 375x812):

* 14/14 cards carried ex-kicker / ex-spec / ex-cta / duration-badge, but
  **0/14 carried any metric markup** — no `<strong>`, no `<b>`, no chip class.
  The metric chips did not exist; this wave adds them.
* kicker vocabulary was three different strings for one affordance:
  `Hero Overview · 30s`, `Flagship Deep Dive · CS 16`, `Case Study NN · 30s`
  (index) and `30-second visual explainer · CS NN` (12 standalone pages).
  The `· 30s` suffix duplicated the duration-badge, and the one long kicker
  wrapped to two lines at 375px (160x32) while the other 13 stayed 132x16,
  so the cards did not align. Both are fixed and the alignment is pinned.

Laws pinned:

* provenance — every chip is an exact substring of its own card's `<p>`.
* kicker vocabulary — one shape per affordance, no duplicated runtime, and
  no kicker wraps at 375px.
* runtime badge — `duration-badge` stays `0:30` on 14/14 and every card's
  `ex-spec` still claims only what ffprobe and an atom walk verify
  (1280x720, H.264, moov-before-mdat).
* Deep Dive — the CTA text and a resolvable target on every card.
* SC 1.4.3 — chip ink clears 4.5:1 against its *composited* background in
  both themes (the chip's own fill is translucent, so the ratio must be
  computed after alpha compositing down to the first opaque ancestor).
* SC 2.5.5 — the chips are non-interactive and must stay outside the
  W331 coarse-pointer floor, which scans `a,button,input,select,summary,
  [role=button],[tabindex]` inside `.explainer-card`.
* no layout regression — no horizontal overflow at 1280 or 375, and the
  W326 `.video-shell` count is unchanged.
* air-gap — no adult/GlassThorn vocabulary in the new surface.
"""

from __future__ import annotations

import re
import struct
from pathlib import Path

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
INDEX = SITE / "index.html"
LANDING_CSS = SITE / "landing.css"
CSS_MARKER = "W333 (Wave 153)"

MIN_CONTRAST = 4.5  # SC 1.4.3 Contrast (Minimum, AA) for the 10px chip text.
CARDS = 14
SHELLS = 15  # W326: index carries 15 .video-shell.

BANNED = ("glassthorn", "uncensored", "nsfw", "porn", "adult", "hentai",
          "onlyfans", "patreon", "lingerie", "nude")


def _cards_html() -> list[str]:
    html = INDEX.read_text(encoding="utf-8")
    cards = re.findall(r'<article class="explainer-card">(.*?)</article>',
                       html, re.S)
    assert len(cards) == CARDS, len(cards)
    return cards


def _atoms(path: Path) -> list[str]:
    out: list[str] = []
    total = path.stat().st_size
    with path.open("rb") as fh:
        pos = 0
        while pos < total:
            fh.seek(pos)
            hdr = fh.read(8)
            if len(hdr) < 8:
                break
            size, typ = struct.unpack(">I4s", hdr)
            if size == 1:
                size = struct.unpack(">Q", fh.read(8))[0]
            if size == 0:
                size = total - pos
            out.append(typ.decode("latin1"))
            pos += size
    return out


# ------------------------------------------------------------ law 1: provenance
def test_every_chip_is_a_substring_of_its_own_card_prose():
    """The wave's core claim: a chip never states a number the card does not."""
    chips = 0
    for i, card in enumerate(_cards_html(), 1):
        para = re.search(r"<p>(.*?)</p>", card, re.S)
        assert para, f"card {i}: no <p>"
        found = re.findall(r'<span class="ex-chip">([^<]*)</span>', card)
        assert found, f"card {i}: no chips"
        for chip in found:
            assert chip in para.group(1), (
                f"card {i}: chip {chip!r} is not in its own prose "
                f"{para.group(1)[:80]!r}")
            chips += 1
    assert chips >= CARDS, chips


def test_chip_rows_are_labelled_groups():
    """A bare row of spans is not announced; each row names itself."""
    for i, card in enumerate(_cards_html(), 1):
        row = re.search(r'<div class="ex-chips"([^>]*)>', card)
        assert row, f"card {i}: no .ex-chips row"
        assert 'role="group"' in row.group(1), f"card {i}: row is not a group"
        assert 'aria-label="Measured results"' in row.group(1), i


# ------------------------------------------------------ law 2: kicker vocabulary
def test_kicker_vocabulary_is_one_shape_and_drops_the_runtime():
    """Runtime lives in duration-badge; the kicker must not repeat it."""
    for i, card in enumerate(_cards_html(), 1):
        kicker = re.search(r'<span class="ex-kicker">([^<]*)</span>', card)
        assert kicker, f"card {i}: no kicker"
        text = kicker.group(1)
        assert "30s" not in text and "30-second" not in text, (
            f"card {i}: kicker {text!r} duplicates the runtime badge")
        assert re.fullmatch(r"Hero Overview|Case Study \d{2}", text), (
            f"card {i}: kicker {text!r} is outside the unified vocabulary")


def test_card_16_kicker_agrees_with_its_own_page():
    """`CS 16` came from the card's own <title>/og/citation, not invented."""
    page = SITE / "coordinate-ruler-perceptual-gate.html"
    title = re.search(r"<title>([^<]*)</title>", page.read_text(encoding="utf-8"))
    assert title and title.group(1).startswith("CS 16 —"), title
    card = next(c for c in _cards_html()
                if "coordinate-ruler-perceptual-gate.html" in c)
    assert 'ex-kicker">Case Study 16<' in card


def test_no_kicker_wraps_at_375px():
    """Pre-fix: card 2's kicker was 160x32 at 375px; the other 13 were 132x16."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        pg = browser.new_context(viewport={"width": 375, "height": 812}).new_page()
        pg.goto(INDEX.as_uri())
        pg.wait_for_load_state("load")
        pg.wait_for_timeout(900)
        rows = pg.evaluate(
            """() => [...document.querySelectorAll('.explainer-card')].map(c => {
                 const k = c.querySelector('.ex-kicker');
                 const x = k.getBoundingClientRect();
                 return {t: k.textContent.trim(),
                         w: Math.round(x.width), h: Math.round(x.height)};
               })"""
        )
        browser.close()
    assert len(rows) == CARDS
    heights = {r["h"] for r in rows}
    assert heights == {16}, f"kickers do not share one line box: {rows}"


# --------------------------------------------------------- law 3: runtime badge
def test_runtime_badge_and_spec_are_still_uniform():
    for i, card in enumerate(_cards_html(), 1):
        dur = re.search(r'<span class="duration-badge">([^<]*)</span>', card)
        assert dur and dur.group(1) == "0:30", f"card {i}: runtime {dur}"
        spec = re.search(r'<span class="ex-spec">([^<]*)</span>', card)
        assert spec, f"card {i}: no spec"
        assert spec.group(1) == "1280&times;720 &middot; H.264 +faststart", i


def test_spec_claims_only_what_the_files_deliver():
    """ex-spec is a claim about the bytes; ffprobe + an atom walk check it."""
    import subprocess

    videos = sorted((SITE / "media" / "videos").glob("*-30s.mp4"))
    assert len(videos) >= CARDS, len(videos)
    for v in videos:
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=codec_name,width,height",
             "-show_entries", "format=duration", "-of", "json", str(v)],
            capture_output=True, text=True, check=True).stdout
        import json as _json
        data = _json.loads(probe)
        st = data["streams"][0]
        assert st["codec_name"] == "h264", v.name
        assert (st["width"], st["height"]) == (1280, 720), v.name
        assert abs(float(data["format"]["duration"]) - 30.0) < 0.05, v.name
        atoms = _atoms(v)
        assert atoms.index("moov") < atoms.index("mdat"), (
            f"{v.name} claims +faststart but moov follows mdat: {atoms}")


# ------------------------------------------------------------ law 4: Deep Dive
def test_every_card_has_a_resolving_deep_dive_cta():
    """index links to a page; the 12 explainer pages link to #deep-dive."""
    for i, card in enumerate(_cards_html(), 1):
        cta = re.search(r'<a class="ex-cta" href="([^"]*)">([^<]*)</a>', card)
        assert cta, f"card {i}: no CTA"
        assert cta.group(2) == "Open Deep Dive &rarr;", i
        target = SITE / cta.group(1)
        assert target.is_file(), f"card {i}: CTA 404s -> {cta.group(1)}"

    explainers = [p for p in sorted(SITE.glob("*.html")) if p.name != "index.html"]
    explainers += sorted((SITE / "case-studies").glob("*.html"))
    checked = 0
    for page in explainers:
        text = page.read_text(encoding="utf-8")
        m = re.search(r'<a class="ve-cta" href="#([^"]*)">Open Deep Dive', text)
        if not m:
            continue
        checked += 1
        assert f'id="{m.group(1)}"' in text, (
            f"{page.name}: ve-cta points at #{m.group(1)}, which the page lacks")
    assert checked >= 12, checked


# ------------------------------------------------- law 5: SC 1.4.3 + SC 2.5.5
_CONTRAST_JS = r"""
() => {
  const out = []; const seen = new Set();
  document.querySelectorAll('.explainer-card .ex-chip').forEach(el => {
    const stack = []; let n = el;
    while (n && n !== document.documentElement) {
      const c = getComputedStyle(n).backgroundColor;
      if (c && c !== 'rgba(0, 0, 0, 0)') {
        const a = parseFloat((c.match(/[\d.]+/g) || [0,0,0,1])[3] ?? 1);
        stack.push(c);
        if (a >= 0.999) break;
      }
      n = n.parentElement;
    }
    const cs = getComputedStyle(el);
    const key = cs.color + '|' + stack.join('>');
    if (seen.has(key)) return; seen.add(key);
    out.push({color: cs.color, stack: stack, fs: cs.fontSize,
              txt: el.textContent.trim().slice(0, 24)});
  });
  return out;
}
"""


def _ratio(fg: tuple[int, int, int], bg: tuple[int, int, int]) -> float:
    def chan(v: float) -> float:
        v /= 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    def lum(c: tuple[int, int, int]) -> float:
        return 0.2126 * chan(c[0]) + 0.7152 * chan(c[1]) + 0.0722 * chan(c[2])

    a, b = lum(fg), lum(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


def _parse(color: str) -> tuple[float, float, float, float]:
    n = [float(x) for x in re.findall(r"[\d.]+", color)]
    return (n[0], n[1], n[2], n[3] if len(n) > 3 else 1.0)


def test_chip_ink_clears_4_5_to_1_on_the_composited_background():
    """The chip fill is translucent; the ratio only means anything composited."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for theme in ("dark", "light"):
            pg = browser.new_context(viewport={"width": 1280, "height": 900}).new_page()
            pg.goto(INDEX.as_uri())
            pg.wait_for_load_state("load")
            pg.evaluate(f"() => document.documentElement.setAttribute('data-theme','{theme}')")
            pg.wait_for_timeout(500)
            rows = pg.evaluate(_CONTRAST_JS)
            assert rows, f"{theme}: no chips rendered"
            for row in rows:
                base = (255.0, 255.0, 255.0)
                for layer in reversed(row["stack"]):
                    r, g, b, a = _parse(layer)
                    base = (r * a + base[0] * (1 - a),
                            g * a + base[1] * (1 - a),
                            b * a + base[2] * (1 - a))
                fg = _parse(row["color"])[:3]
                got = _ratio(fg, tuple(round(v) for v in base))  # type: ignore[arg-type]
                assert got >= MIN_CONTRAST, (
                    f"{theme}: chip {row['txt']!r} is {got:.2f}:1 "
                    f"(fg {row['color']} on {tuple(round(v) for v in base)})")
            pg.context.close()
        browser.close()


def test_chips_stay_outside_the_w331_tap_floor():
    """Non-interactive, so SC 2.5.5 does not apply — and W331 must not see them."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={"width": 390, "height": 844},
                                  is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        pg.goto(INDEX.as_uri())
        pg.wait_for_load_state("load")
        pg.wait_for_timeout(600)
        assert pg.evaluate("() => matchMedia('(pointer:coarse)').matches")
        r = pg.evaluate(
            """() => {
              const inside = [...document.querySelectorAll('.explainer-card .ex-chip')]
                .filter(el => el.matches('a,button,input,select,summary,[role="button"],[tabindex]')).length;
              const ctas = [...document.querySelectorAll('.explainer-card .ex-cta')]
                .map(el => { const x = el.getBoundingClientRect();
                             return [+x.width.toFixed(1), +x.height.toFixed(1)]; });
              return {inside, ctas};
            }"""
        )
        browser.close()
    assert r["inside"] == 0, f"{r['inside']} chips are interactive controls"
    assert r["ctas"] and all(w >= 44 and h >= 44 for w, h in r["ctas"]), r["ctas"]


# ------------------------------------------------------------ law 6: CSS + layout
def test_css_block_is_token_only():
    css = LANDING_CSS.read_text(encoding="utf-8")
    start = css.index(CSS_MARKER)
    next_sec = css.find("/* ── Interactive Visual Systems Lab", start)
    block = css[start:next_sec] if next_sec != -1 else css[start:]
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", block), "literal hex in the new block"
    assert not re.search(r"rgba?\(", block), "literal rgb() in the new block"
    for token in ("var(--l-r-sm)", "var(--l-cy-soft)", "var(--l-line-2)",
                  "var(--l-fg)", "var(--l-fg-2)", "var(--l-mono)"):
        assert token in block, token
    assert "flex-wrap:wrap" in block, "the ex-top wrap fix is missing"


def test_no_horizontal_overflow_at_desktop_or_phone():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for w, h, label in ((1280, 720, "desktop"), (375, 812, "phone")):
            pg = browser.new_context(viewport={"width": w, "height": h}).new_page()
            pg.goto(INDEX.as_uri())
            pg.wait_for_load_state("load")
            pg.wait_for_timeout(900)
            r = pg.evaluate(
                """() => ({
                     overflow: document.documentElement.scrollWidth > window.innerWidth,
                     shells: document.querySelectorAll('.video-shell').length,
                     cards: document.querySelectorAll('.explainer-card').length })"""
            )
            assert not r["overflow"], f"{label}: horizontal overflow"
            assert r["shells"] == SHELLS, f"{label}: .video-shell {r['shells']}"
            assert r["cards"] == CARDS, f"{label}: {r['cards']} cards"
            pg.context.close()
        browser.close()


# ------------------------------------------------------------ law 7: air-gap
def test_new_surface_air_gapped():
    css = LANDING_CSS.read_text(encoding="utf-8")
    surfaces = {
        "landing.css block": css[css.index(CSS_MARKER):],
        "index chips": "\n".join(
            re.findall(r'<div class="ex-chips".*?</div>', INDEX.read_text(encoding="utf-8"), re.S)),
    }
    for name, text in surfaces.items():
        low = text.lower()
        for word in BANNED:
            assert word not in low, f"{name}: banned term {word!r}"
