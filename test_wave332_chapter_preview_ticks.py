#!/usr/bin/env python3
"""test_wave332_chapter_preview_ticks.py — W332 hover/focus chapter preview
ticks under the 90s intro and the 30s explainer shells (Wave 152, 2026-12-22).

The load-bearing claim is that **no beat was invented**. The 30s explainers
carry zero embedded MP4 chapters (ffprobe `chapters: []`), so the ticks are
generated from the renderer's own `VIDEOS_SPEC` scenes (`start = idx * 7.5`);
the intro's eight beats are read out of the file with ffprobe. Both paths are
re-derived here rather than trusted.

Laws pinned:

* data provenance — site/video-chapters.js is byte-identical to a fresh
  `build_video_chapters.py` run, and the intro beats equal what ffprobe reads.
* SC 1.4.13 Content on Hover or Focus (AA) — the three obligations, each
  exercised live: **Dismissible** (Esc closes without moving hover or focus,
  including a pointer-only hover that never moved keyboard focus),
  **Hoverable** (the pointer can travel onto the panel), **Persistent** (no
  auto-timeout). A bare `title` tooltip would be exempt from 1.4.13 but is not
  used, because it is neither keyboard reachable nor stylable.
* SC 2.5.5 Target Size — every tick is >= 44x44 CSS px, clearing the W331
  coarse-pointer floor that scans .explainer-card and .intro-player.
* structure — ticks are real `<button>`s outside `.video-shell`, so the W326
  skeleton/CLS laws and the W319 overlay laws are untouched.
* air-gap — no adult/GlassThorn vocabulary in the new surface.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
CS = SITE / "case-studies"
STYLE = SITE / "style.css"
TICKS_JS = SITE / "chapter-ticks.js"
DATA_JS = SITE / "video-chapters.js"
BUILDER = REPO / "scripts" / "build_video_chapters.py"
CSS_MARKER = "W332 (Wave 152) chapter preview ticks"

MIN_TAP = 44.0  # SC 2.5.5 Target Size (Enhanced, AAA); AA floor is SC 2.5.8 = 24px.
BEAT = 7.5

BANNED = ("glassthorn", "uncensored", "nsfw", "porn", "adult", "hentai",
          "onlyfans", "patreon", "lingerie", "nude")


def _pages() -> list[tuple[str, Path]]:
    out = [("index", SITE / "index.html")]
    out += [(p.stem, p) for p in sorted(SITE.glob("*.html"))
            if p.name != "index.html"]
    out += [(p.stem, p) for p in sorted(CS.glob("*.html"))]
    return out


def _data() -> dict:
    text = DATA_JS.read_text(encoding="utf-8")
    body = text[text.index("window.__VIDEO_CHAPTERS__=") + len("window.__VIDEO_CHAPTERS__="):]
    return json.loads(body.strip().rstrip(";"))


def _specs() -> list[dict]:
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "gen", REPO / "scripts" / "generate_project_overview_videos.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return list(mod.VIDEOS_SPEC)


# ------------------------------------------------------- law 1: data provenance
def test_data_file_matches_a_fresh_build():
    """A hand-edited video-chapters.js is caught by re-running the builder."""
    r = subprocess.run([sys.executable, str(BUILDER), "--check"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_intro_beats_equal_ffprobe_chapters():
    """The intro's beats are the file's own chapters, not a copy of the spec."""
    video = SITE / "media" / "PORTFOLIO-INTRO-VIDEO-2026-12-10.mp4"
    assert video.is_file(), video
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_chapters", "-of", "json", str(video)],
        capture_output=True, text=True, check=True).stdout
    want = [round(float(c["start_time"]), 3) for c in json.loads(out)["chapters"]]
    got = [b["t"] for b in _data()["intro"]]
    assert got == want, f"{got} != {want}"
    assert len(want) == 8


def test_explainer_beats_are_the_renderers_scenes():
    """Each explainer's beats equal VIDEOS_SPEC at idx*(30/n_scenes) — never invented.

    Two derivations replace two literals that every wave rendering a new video
    used to have to re-pin:

    * the registry is gated on the MP4 existing on disk
      (``scripts/build_video_chapters.py``), so the law is
      ``registry == {specs whose MP4 ships}``, not ``registry == VIDEOS_SPEC``;
    * the beat length is ``30 / n_scenes`` per spec — the builder's OWN formula
      — not a frozen ``BEAT``. A 5-scene explainer beats at 6.0 s, so a single
      literal silently mis-pins every spec that is not 4 scenes.

    The tiling law is pinned independently of both: beats start at 0.0, each
    beat ends exactly where the next begins, and the last ends at 30.0 s within
    a 0.01 s rounding tolerance (``30/n`` is not exact for every n).
    """
    data = _data()["videos"]
    specs = _specs()
    shipped = [s for s in specs if (SITE / f"media/videos/{s['slug']}.mp4").is_file()]
    assert len(data) == len(shipped), (len(data), len(shipped))
    for spec in shipped:
        key = f"media/videos/{spec['slug']}.mp4"
        assert key in data, key
        beat = round(30.0 / len(spec["scenes"]), 3)
        want = [{"t": round(i * beat, 3),
                 "end": round(i * beat + beat, 3),
                 "label": sc["kicker"]}
                for i, sc in enumerate(spec["scenes"])]
        assert data[key] == want, key
        got = data[key]
        assert got[0]["t"] == 0.0, key
        assert all(got[i]["end"] == got[i + 1]["t"] for i in range(len(got) - 1)), key
        assert abs(got[-1]["end"] - 30.0) <= 0.01, (key, got[-1]["end"])
        assert len(got) == len(spec["scenes"]), key
    # the gate is load-bearing: a spec with no MP4 on disk has no key
    for spec in specs:
        if not (SITE / f"media/videos/{spec['slug']}.mp4").is_file():
            assert f"media/videos/{spec['slug']}.mp4" not in data, spec["slug"]


# -------------------------------------------------------- law 2: SC 1.4.13 AA
def test_preview_opens_on_hover_and_on_focus():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        pg = browser.new_context(viewport={"width": 1280, "height": 900}).new_page()
        errors: list[str] = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto((SITE / "index.html").as_uri())
        pg.wait_for_load_state("load")
        pg.wait_for_timeout(900)

        sel = ".explainer-card .vch-btn"
        panel = ".explainer-card .vch-panel"
        assert pg.evaluate(f"() => !!document.querySelector('{sel}')")

        pg.hover(sel)
        pg.wait_for_timeout(200)
        assert pg.evaluate(f"() => !document.querySelector('{panel}').hidden"), "hover"

        pg.mouse.move(4, 4)
        pg.wait_for_timeout(150)
        assert pg.evaluate(f"() => document.querySelector('{panel}').hidden"), "unhover"

        pg.focus(sel)
        pg.wait_for_timeout(200)
        assert pg.evaluate(f"() => !document.querySelector('{panel}').hidden"), "focus"
        assert pg.evaluate(
            f"() => document.querySelector('{sel}').getAttribute('aria-expanded')") == "true"

        browser.close()
    assert errors == [], errors


def test_preview_is_dismissible_hoverable_and_persistent():
    """SC 1.4.13: Esc without moving pointer/focus, panel hoverable, no timeout."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        pg = browser.new_context(viewport={"width": 1280, "height": 900}).new_page()
        pg.goto((SITE / "index.html").as_uri())
        pg.wait_for_load_state("load")
        pg.wait_for_timeout(900)

        sel = ".explainer-card .vch-btn"
        panel = ".explainer-card .vch-panel"
        is_open = f"() => !document.querySelector('{panel}').hidden"

        # Hoverable: the pointer may travel onto the panel without it closing.
        pg.hover(sel)
        pg.wait_for_timeout(200)
        pg.hover(panel)
        pg.wait_for_timeout(250)
        assert pg.evaluate(is_open), "panel closed when the pointer moved onto it"

        # Persistent: nothing auto-hides on a timer.
        pg.wait_for_timeout(1500)
        assert pg.evaluate(is_open), "panel auto-hid on a timer"

        # Dismissible: a POINTER-ONLY hover never moves keyboard focus into the
        # widget, so Esc must still reach it.
        assert pg.evaluate("() => document.activeElement === document.body")
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(200)
        assert not pg.evaluate(is_open), "Esc did not dismiss a pointer-only hover"

        # And the keyboard path dismisses too.
        pg.focus(sel)
        pg.wait_for_timeout(200)
        assert pg.evaluate(is_open)
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(200)
        assert not pg.evaluate(is_open), "Esc did not dismiss a focused preview"

        browser.close()


def test_ticks_are_buttons_outside_the_shell():
    """Real buttons, and never inside .video-shell (W319/W326 untouched)."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        pg = browser.new_context(viewport={"width": 1280, "height": 900}).new_page()
        pg.goto((SITE / "index.html").as_uri())
        pg.wait_for_load_state("load")
        pg.wait_for_timeout(900)
        row = pg.evaluate(
            """() => {
              const w = [...document.querySelectorAll('.vch')];
              return {
                wrappers: w.length,
                insideShell: w.filter(x => x.closest('.video-shell')).length,
                nonButton: [...document.querySelectorAll('.vch-btn')]
                             .filter(b => b.tagName !== 'BUTTON').length,
                shells: document.querySelectorAll('.video-shell').length,
                introBeats: document.querySelectorAll(
                    '#intro-player ~ .vch .vch-btn').length,
              };
            }""")
        browser.close()

    assert row["wrappers"] == 15, row          # 14 explainers + 1 intro
    assert row["insideShell"] == 0, row
    assert row["nonButton"] == 0, row
    assert row["shells"] == 15, row            # W326 count unchanged
    assert row["introBeats"] == 8, row         # the 8 ffprobe chapters


def test_every_tick_clears_the_44px_floor():
    """SC 2.5.5 — and the W331 coarse-pointer floor scans these regions."""
    from playwright.sync_api import sync_playwright

    failures = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for w, h, label in ((390, 844, "phone"), (1280, 900, "desktop")):
            ctx = browser.new_context(viewport={"width": w, "height": h})
            pg = ctx.new_page()
            for name, path in _pages():
                if "chapter-ticks.js" not in path.read_text(encoding="utf-8"):
                    continue
                pg.goto(path.as_uri())
                pg.wait_for_load_state("load")
                pg.wait_for_timeout(500)
                for r in pg.evaluate(
                    """() => [...document.querySelectorAll('.vch-btn')].map(b => {
                         const x = b.getBoundingClientRect();
                         return {w: +x.width.toFixed(1), h: +x.height.toFixed(1),
                                 lbl: (b.getAttribute('aria-label')||'').slice(0,24)};
                       })"""
                ):
                    if r["w"] < MIN_TAP or r["h"] < MIN_TAP:
                        failures.append(f"{label} {name} {r['w']}x{r['h']} {r['lbl']}")
            ctx.close()
        browser.close()
    assert failures == [], "\n".join(failures)


# ------------------------------------------------------------ law 4: CSS law
def test_css_block_is_token_only():
    """No literal colours: the block must inherit both themes and print."""
    css = STYLE.read_text(encoding="utf-8")
    block = css[css.index(CSS_MARKER):]
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", block), "literal hex in the new block"
    assert not re.search(r"rgba?\(", block), "literal rgb() in the new block"
    for token in ("var(--panel)", "var(--panel2)", "var(--line)",
                  "var(--line2)", "var(--accent)", "var(--fg)", "var(--fg2)",
                  "var(--radius)", "var(--mono)", "var(--sans)"):
        assert token in block, token
    # The panel must be hidden by the attribute, not only by a colour swap.
    assert ".vch-panel[hidden]{display:none}" in block
    assert "prefers-reduced-motion" in block


def test_css_declares_no_auto_hiding_transition():
    """Persistent: a transition on the panel could reintroduce a timed hide."""
    css = STYLE.read_text(encoding="utf-8")
    block = css[css.index(CSS_MARKER):]
    panel_rule = re.search(r"^\.vch-panel\{([^}]*)\}", block, re.M)
    assert panel_rule, ".vch-panel rule missing"
    assert "transition" not in panel_rule.group(1)


def test_ticks_script_has_no_network_or_title_dependency():
    js = TICKS_JS.read_text(encoding="utf-8")
    assert 'title="' not in js and ".title" not in js, "must not rely on title"
    for banned in ("fetch(", "XMLHttpRequest", "import(", "eval(", "innerHTML"):
        assert banned not in js, banned


# ------------------------------------------------------------ law 5: air-gap
def test_new_surface_air_gapped():
    surfaces = {
        "chapter-ticks.js": TICKS_JS.read_text(encoding="utf-8"),
        "video-chapters.js": DATA_JS.read_text(encoding="utf-8"),
        "build_video_chapters.py": BUILDER.read_text(encoding="utf-8"),
        "style.css block": STYLE.read_text(encoding="utf-8")[
            STYLE.read_text(encoding="utf-8").index(CSS_MARKER):],
    }
    for name, text in surfaces.items():
        low = text.lower()
        for word in BANNED:
            assert word not in low, f"{name}: banned term {word!r}"
