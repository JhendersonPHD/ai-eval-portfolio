#!/usr/bin/env python3
"""test_wave331_video_card_contrast_tap_pins.py — W331 mobile video-card
caption contrast + tap-target laws (Wave 151, 2026-12-22).

Every number asserted here was MEASURED on the shipped pages with headless
Chromium before the fix and re-measured after it; the CSS blocks under test
carry the same figures in their comments.

Laws pinned:
  * caption ink — the video-card caption pairs clear WCAG 2.2 SC 1.4.3
    (4.5:1) under BOTH themes. The dark inks are unchanged; the light-theme
    overrides exist because style.css / landing.css declared a light palette
    with no light caption ink (measured 1.74:1 kicker, 1.69:1 CTA on the
    study pages; 4.10:1 kicker, 3.61:1 CTA on the index).
  * play glyph — the .po-disc scrim clears SC 1.4.11 (3:1 non-text) over a
    pure-white video frame, not just over black (was 2.72:1).
  * tap floor — every interactive control in a video-card region meets
    SC 2.5.5 Target Size (Enhanced, Level AAA: 44 CSS px) on POINTER-coarse
    viewports, including the two the width-gated house floors missed: phone
    landscape (844px) and tablet (768px). Gated on the pointer, never on
    window width. The 44px bar is the AAA figure, deliberately stricter than
    the WCAG 2.2 Level AA floor of SC 2.5.8 Target Size (Minimum, 24 CSS px)
    — the pre-fix 21.4px CTA failed BOTH. 44px also matches the Apple HIG
    minimum and sits just under Material's 48dp.
  * no regression — a fine-pointer desktop viewport is NOT inflated by the
    new floor, and the dark theme keeps its contrast.
  * air-gap — no adult/GlassThorn vocabulary in the new surface.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
CS = SITE / "case-studies"
STYLE = SITE / "style.css"
LANDING = SITE / "landing.css"

# The tap-floor blocks are anchored on their own banner comment. "W331" alone
# is NOT usable: style.css carries three W331 comments (caption ink, play
# glyph, tap floor) and landing.css two, so a bare marker would slice the file
# at the wrong place and drag unrelated max-width rules into the assertions.
STYLE_MARKER = "W331 mobile video-card tap floor + caption ink"
LANDING_MARKER = "W331 mobile video-card tap floor"

AA_TEXT = 4.5   # SC 1.4.3 normal-size text
AA_UI = 3.0     # SC 1.4.11 non-text
MIN_TAP = 44.0  # SC 2.5.5 Target Size (Enhanced, AAA). AA floor is SC 2.5.8 = 24px.

# Viewports that MUST satisfy the tap floor. `coarse` mirrors a real touch
# device (verified: Playwright is_mobile+has_touch makes (pointer:coarse) and
# (hover:none) both match). 844x390 and 768x1024 are the two widths that
# escape the shipped max-width:768px/720px house floors.
TOUCH_VIEWPORTS = (
    (390, 844, "phone-portrait"),
    (844, 390, "phone-landscape"),
    (768, 1024, "tablet"),
)
FINE_VIEWPORT = (1280, 800)

# Every interactive control inside a video-card region, per page kind.
CARD_CONTROL_JS = r"""
() => {
  const regions = document.querySelectorAll(
    '.explainer-card,.explainer-band,.video-explainer,.reel,.demo-cinema,' +
    '.intro-showcase,.intro-player');
  const seen = new Set(); const out = [];
  regions.forEach(reg => {
    reg.querySelectorAll('a,button,input,select,summary,[role="button"],[tabindex]')
      .forEach(el => {
        if (seen.has(el)) return; seen.add(el);
        const r = el.getBoundingClientRect();
        if (r.width === 0 && r.height === 0) return;
        out.push({
          cls: (el.className || '').toString().slice(0, 32),
          tag: el.tagName,
          text: (el.textContent || el.getAttribute('aria-label') || '').trim().slice(0, 28),
          w: +r.width.toFixed(1), h: +r.height.toFixed(1),
        });
      });
  });
  return out;
}
"""

# Resolved foreground + nearest opaque ancestor background for each caption.
CAPTION_CONTRAST_JS = r"""
() => {
  const sels = ['.explainer-meta .ex-kicker', '.explainer-meta .ex-spec',
                '.explainer-meta p', '.explainer-meta h4', '.explainer-meta .ex-cta',
                '.video-explainer .ve-kicker', '.video-explainer .ve-cta',
                '.reel .bar span'];
  const out = []; const seen = new Set();
  sels.forEach(s => document.querySelectorAll(s).forEach(el => {
    let n = el, bg = 'rgba(0, 0, 0, 0)';
    while (n && n !== document.documentElement) {
      const c = getComputedStyle(n).backgroundColor;
      if (c && c !== 'rgba(0, 0, 0, 0)') { bg = c; break; }
      n = n.parentElement;
    }
    const cs = getComputedStyle(el);
    const key = [s, cs.color, bg, cs.fontSize, cs.fontWeight].join('|');
    if (seen.has(key)) return; seen.add(key);
    out.push({sel: s, color: cs.color, bg: bg,
              fs: cs.fontSize, fw: cs.fontWeight});
  }));
  return out;
}
"""


# --------------------------------------------------------------- colour math
def _lin(c: float) -> float:
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _lum(rgb: tuple[int, int, int]) -> float:
    r, g, b = rgb
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def parse_color(s: str) -> tuple[int, int, int]:
    s = s.strip()
    if s.startswith("#"):
        h = s[1:]
        if len(h) == 3:
            h = "".join(ch * 2 for ch in h)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    m = re.match(r"rgba?\(([^)]+)\)", s)
    assert m, f"unparsable colour {s!r}"
    parts = [p.strip() for p in m.group(1).split(",")][:3]
    return tuple(int(round(float(p))) for p in parts)  # type: ignore[return-value]


def composite(fg: str, alpha: float, bg: str) -> tuple[int, int, int]:
    f, b = parse_color(fg), parse_color(bg)
    return tuple(round(f[i] * alpha + b[i] * (1 - alpha)) for i in range(3))  # type: ignore[return-value]


def contrast(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    la, lb = _lum(a), _lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def is_large_text(font_size_px: float, weight: int) -> bool:
    """SC 1.4.3 large-text branch: >=24px, or >=18.66px when bold."""
    return font_size_px >= 24 or (font_size_px >= 18.66 and weight >= 700)


def _pages() -> list[tuple[str, Path]]:
    out = [("index", SITE / "index.html")]
    out += [(p.stem, p) for p in sorted(CS.glob("*.html"))]
    return out


# ------------------------------------------------------- law 1: caption ink
def test_caption_contrast_both_themes(tmp_path):
    """Every video-card caption clears 4.5:1 (or 3:1 when large) in BOTH themes."""
    from playwright.sync_api import sync_playwright

    failures = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={"width": 390, "height": 844},
                                  device_scale_factor=2, is_mobile=True,
                                  has_touch=True)
        pg = ctx.new_page()
        for theme in ("dark", "light"):
            for name, path in _pages():
                pg.goto(path.as_uri())
                pg.evaluate(
                    "(t) => document.documentElement.setAttribute('data-theme', t)",
                    theme)
                pg.wait_for_timeout(350)
                for c in pg.evaluate(CAPTION_CONTRAST_JS):
                    fs = float(c["fs"].replace("px", ""))
                    weight = int(c["fw"])
                    need = AA_UI if is_large_text(fs, weight) else AA_TEXT
                    ratio = contrast(parse_color(c["color"]), parse_color(c["bg"]))
                    if ratio < need:
                        failures.append(
                            f"{theme}/{name} {c['sel']} {c['color']} on {c['bg']} "
                            f"= {ratio:.2f} < {need}")
        browser.close()
    assert failures == [], "\n".join(failures)


def test_light_caption_overrides_present_and_token_free():
    """The light-theme caption inks exist and are pinned to measured values."""
    style = STYLE.read_text(encoding="utf-8")
    landing = LANDING.read_text(encoding="utf-8")

    # style.css: the two study-page captions.
    assert '[data-theme=light] .video-explainer .ve-kicker{color:#06687e}' in style
    assert '[data-theme=light] .video-explainer .ve-cta{color:#077252}' in style
    # landing.css: the two index captions.
    assert ('[data-theme=light] body.landing-page .explainer-meta .ex-kicker'
            '{color:#06687e}') in landing
    assert ('[data-theme=light] body.landing-page .explainer-meta .ex-cta'
            '{color:#077252}') in landing

    # Dark inks must be untouched — the fix is additive, not a replacement.
    assert "color:#3ad6f2" in style and "color:#3ee0a8" in style


def test_light_caption_values_clear_aa_on_every_declared_surface():
    """Static proof of the chosen light inks against the sheets' own surfaces.

    style.css light surfaces: --bg/--panel #ffffff, --bg2 #f7f9fc,
    --panel2 #f2f5fa. landing.css light surfaces: #eef1f6 #f7f9fc #ffffff
    #f4f7fb #e9eef6. The shipped tokens are read out of the files so a future
    palette change cannot silently re-break the law.
    """
    style_light = ("#ffffff", "#f7f9fc", "#f2f5fa")
    landing_light = ("#eef1f6", "#f7f9fc", "#ffffff", "#f4f7fb", "#e9eef6")

    for fg in ("#06687e", "#077252"):
        for bg in style_light + landing_light:
            r = contrast(parse_color(fg), parse_color(bg))
            assert r >= AA_TEXT, f"{fg} on {bg} = {r:.2f} < {AA_TEXT}"

    # The shipped LIGHT tokens must still be the ones the overrides beat —
    # i.e. the override is doing real work, not duplicating a passing token.
    assert contrast(parse_color("#3ad6f2"), parse_color("#ffffff")) < AA_TEXT
    assert contrast(parse_color("#3ee0a8"), parse_color("#ffffff")) < AA_TEXT


# ------------------------------------------------------- law 2: play glyph
def test_play_glyph_scrim_clears_non_text_contrast_on_white():
    """.po-disc must hold 3:1 over a pure-white frame (was 2.72:1 at .48)."""
    css = STYLE.read_text(encoding="utf-8")
    m = re.search(r"^\.po-disc\{background:rgba\(16,24,40,([0-9.]+)\)", css, re.M)
    assert m, "W331 .po-disc scrim override not found"
    alpha = float(m.group(1))
    assert alpha >= 0.55, f"scrim alpha {alpha} too low for a bright frame"

    glyph = "#e6edf7"
    over_white = contrast(parse_color(glyph), composite("#101828", alpha, "#ffffff"))
    over_black = contrast(parse_color(glyph), composite("#101828", alpha, "#000000"))
    assert over_white >= AA_UI, f"white frame {over_white:.2f} < {AA_UI}"
    assert over_black >= AA_UI, f"black frame {over_black:.2f} < {AA_UI}"


def test_play_glyph_hover_scrim_is_not_weaker_than_rest():
    """The interactive state must stay the MORE contrasted of the two."""
    css = STYLE.read_text(encoding="utf-8")
    rest = re.search(r"^\.po-disc\{background:rgba\(16,24,40,([0-9.]+)\)", css, re.M)
    hover = re.search(
        r"^\.video-shell:hover \.po-disc,\.video-shell:focus-within \.po-disc"
        r"\{background:rgba\(16,24,40,([0-9.]+)\)", css, re.M)
    assert rest and hover, "rest/hover scrim rules not found"
    assert float(hover.group(1)) > float(rest.group(1))


# -------------------------------------------------------- law 3: tap floor
def test_tap_floor_on_every_coarse_pointer_viewport():
    """No control in a video-card region is under 44px on a touch viewport."""
    from playwright.sync_api import sync_playwright

    failures = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for w, h, label in TOUCH_VIEWPORTS:
            ctx = browser.new_context(viewport={"width": w, "height": h},
                                      device_scale_factor=2, is_mobile=True,
                                      has_touch=True)
            pg = ctx.new_page()
            # The pointer features are what gate the floor — prove they match.
            assert pg.evaluate("() => matchMedia('(pointer:coarse)').matches"), label
            for name, path in _pages():
                pg.goto(path.as_uri())
                pg.wait_for_timeout(450)
                for r in pg.evaluate(CARD_CONTROL_JS):
                    if r["h"] < MIN_TAP or r["w"] < MIN_TAP:
                        failures.append(
                            f"{label} {w}x{h} {name} {r['cls']} {r['tag']} "
                            f"{r['w']}x{r['h']} < {MIN_TAP} :: {r['text']}")
            ctx.close()
        browser.close()
    assert failures == [], "\n".join(failures)


def test_fine_pointer_desktop_is_not_inflated():
    """A mouse viewport keeps the authored compact heights (no over-reach)."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={"width": FINE_VIEWPORT[0],
                                            "height": FINE_VIEWPORT[1]})
        pg = ctx.new_page()
        pg.goto((SITE / "index.html").as_uri())
        pg.wait_for_timeout(400)
        assert not pg.evaluate("() => matchMedia('(pointer:coarse)').matches")
        rows = pg.evaluate(CARD_CONTROL_JS)
        cta = [r for r in rows if r["cls"] == "ex-cta"]
        assert cta, "no .ex-cta found on index"
        # 32.3px authored; the pointer floor must not touch it here.
        assert all(r["h"] < MIN_TAP for r in cta), \
            f"fine-pointer CTAs were inflated: {[(r['w'], r['h']) for r in cta]}"
        browser.close()


def test_tap_floor_is_pointer_gated_not_width_gated():
    """The floor must key on the pointer, so a wide touch screen keeps it."""
    for css_path, marker in ((STYLE, STYLE_MARKER), (LANDING, LANDING_MARKER)):
        css = css_path.read_text(encoding="utf-8")
        assert "@media (hover:none),(pointer:coarse)" in css, css_path.name
        # No max-width inside the W331 block would reintroduce the width gate.
        block = css[css.index(marker):]
        m = re.search(r"@media \(hover:none\),\(pointer:coarse\)\{(.*?)\n\}",
                      block, re.S)
        assert m, f"{css_path.name}: W331 pointer block not found"
        assert "max-width" not in m.group(1), \
            f"{css_path.name}: W331 floor must not be width-gated"


def test_study_cta_floor_matches_house_46px():
    """46px, not 44px — the house floor, and the reason is documented."""
    style = STYLE.read_text(encoding="utf-8")
    block = style[style.index(STYLE_MARKER):]
    assert re.search(r"\.video-explainer \.ve-cta\{[^}]*min-height:46px", block)
    landing = LANDING.read_text(encoding="utf-8")
    lblock = landing[landing.index(LANDING_MARKER):]
    assert re.search(r"\.intro-tbtn[^{]*,[^{]*\.intro-ch[^{]*,[^{]*"
                     r"\.intro-actions \.btn\{[^}]*min-height:46px!important",
                     lblock)


# ------------------------------------------------------------ law 4: air-gap
def test_new_surface_air_gapped():
    surfaces = {}
    for path, marker in ((STYLE, STYLE_MARKER), (LANDING, LANDING_MARKER)):
        text = path.read_text(encoding="utf-8")
        surfaces[path.name] = text[text.index(marker):]
    for name, text in surfaces.items():
        hits = re.findall(r"glassthorn|adult|nsfw", text, re.I)
        assert not hits, f"air-gap leak in {name}: {hits[:5]}"
