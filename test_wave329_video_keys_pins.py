#!/usr/bin/env python3
"""test_wave329_video_keys_pins.py — W329 keyboard transport + persisted mute
for the explainer video shells (site/video-keys.js).

Wave 149 (neon_1_ci_portfolio, 2026-12-22). Pins:
  * static — the key map (K/Space, J/L ±10s, ←/→ ±5s, M), the
    .video-shell scope, capture registration, the [0,duration] clamp and
    the localStorage "vs-muted" round-trip;
  * wiring — all seven pages load video-keys.js after video-shell.js;
  * CSS — the hint chip is hidden until focus, hidden while playing,
    removed on touch pointers and transition-free under reduced motion;
  * air-gap — no adult/GlassThorn vocabulary in the new surface;
  * Playwright — real MediaRecorder WebM (headless Chromium cannot decode
    the site's H.264 MP4s, so the media law uses a generated seekable
    clip): K toggles, M mutes and survives a reload, Space/K on the body
    do nothing, Ctrl+K is ignored, seek arithmetic and both clamps are
    exact, the chip fades in on focus and out on play, and every shell
    video carries aria-describedby + aria-keyshortcuts.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
KEYS_JS = SITE / "video-keys.js"
CSS_MARKER = "W329 keyboard hint chip"

# 40 frames @ 50 ms recorded in-page -> ~2-3 s seekable VP8 WebM.
RECORD_WEBM = """async () => {
  const c = document.createElement('canvas'); c.width = 96; c.height = 54;
  const g = c.getContext('2d');
  const rec = new MediaRecorder(c.captureStream(10), {mimeType: 'video/webm;codecs=vp8'});
  const chunks = []; rec.ondataavailable = e => chunks.push(e.data);
  rec.start();
  for (let i = 0; i < 40; i++) {
    g.fillStyle = 'rgb(' + (i * 6) + ',40,90)'; g.fillRect(0, 0, 96, 54);
    await new Promise(r => setTimeout(r, 50));
  }
  rec.stop(); await new Promise(r => rec.onstop = r);
  const v = document.querySelector('#demo-reel video');
  v.removeAttribute('preload');
  v.src = URL.createObjectURL(new Blob(chunks, {type: 'video/webm'}));
  v.load();
  await new Promise(r => v.addEventListener('loadeddata', r, {once: true}));
  return v.duration;
}"""

PROBE_SHELL = """() => {
  const s = document.createElement('div');
  s.className = 'video-shell'; s.id = 'vs-probe'; s.tabIndex = -1;
  const v = document.createElement('video');
  s.appendChild(v); document.body.appendChild(s);
  Object.defineProperty(v, 'duration', {value: 100, configurable: true});
  v.currentTime = 50;
  s.focus();
  return v.currentTime;
}"""

REEL = "() => { const v = document.querySelector('#demo-reel video'); return [v.paused, v.muted, v.currentTime]; }"


def _js() -> str:
    return KEYS_JS.read_text(encoding="utf-8")


def _pages() -> list[Path]:
    return [SITE / "index.html", *sorted((SITE / "case-studies").glob("*.html"))]


def _open(pw, **ctx):
    browser = pw.chromium.launch(
        args=["--allow-file-access-from-files", "--autoplay-policy=no-user-gesture-required"]
    )
    context = browser.new_context(**ctx)
    page = context.new_page()
    page.goto((SITE / "index.html").as_uri())
    page.wait_for_load_state("load")
    return browser, page


# ------------------------------------------------------------ static laws

def test_key_map_scope_and_clamp_static():
    src = _js()
    for token in ('k === "k"', 'k === " "', 'k === "m"', 'k === "j"', 'k === "l"',
                  'k === "ArrowLeft"', 'k === "ArrowRight"'):
        assert token in src, token
    assert 'closest(".video-shell")' in src
    assert "}, true);" in src, "keydown must be registered in the capture phase"
    assert "ev.ctrlKey || ev.metaKey || ev.altKey" in src
    assert "Math.max(0, Math.min(end" in src
    assert "isFinite(v.duration)" in src


def test_mute_persistence_static():
    src = _js()
    assert '"vs-muted"' in src
    assert 'v.muted = pref' in src
    assert 'get() === "1"' in src
    assert 'addEventListener("volumechange"' in src
    assert 'set(v.muted ? "1" : "0")' in src


def test_wired_after_shell_on_all_seven_pages():
    pages = _pages()
    assert len(pages) == 7
    for page in pages:
        html = page.read_text(encoding="utf-8")
        up = "../" if page.parent.name == "case-studies" else ""
        shell = '<script src="%svideo-shell.js" defer></script>' % up
        keys = '<script src="%svideo-keys.js" defer></script>' % up
        assert shell in html and keys in html, page.name
        assert html.index(shell) < html.index(keys), page.name


def test_hint_chip_css_laws():
    css = (SITE / "style.css").read_text(encoding="utf-8")
    block = css[css.index(CSS_MARKER):]
    rule = block[block.index(".vs-kbd-hint{"):]
    rule = rule[:rule.index("}")]
    for prop in ("position:absolute", "pointer-events:none", "opacity:0", "z-index:2"):
        assert prop in rule, prop
    assert ".video-shell:focus-within .vs-kbd-hint{opacity:1}" in block
    assert ".video-shell[data-playing] .vs-kbd-hint{opacity:0}" in block
    assert "@media (hover:none),(pointer:coarse){.vs-kbd-hint{display:none}}" in block
    rm = block[block.index("@media (prefers-reduced-motion:reduce){"):]
    assert ".vs-kbd-hint{transition:none}" in rm


def test_new_surface_air_gapped():
    css = (SITE / "style.css").read_text(encoding="utf-8")
    surfaces = {"video-keys.js": _js(),
                "style.css W329 block": css[css.index(CSS_MARKER):]}
    for name, text in surfaces.items():
        hits = re.findall(r"glassthorn|adult|nsfw", text, re.I)
        assert not hits, f"air-gap leak in {name}: {hits[:5]}"


# --------------------------------------------------------- Playwright laws

def test_playwright_k_toggles_and_guards_hold():
    from playwright.sync_api import sync_playwright
    errors = []
    with sync_playwright() as pw:
        browser, page = _open(pw)
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        dur = page.evaluate(RECORD_WEBM)
        assert dur > 1.0, dur
        # no global hijack: focus on the body
        page.evaluate("() => document.activeElement && document.activeElement.blur()")
        page.keyboard.press("k")
        page.keyboard.press(" ")
        assert page.evaluate(REEL)[0] is True
        page.locator("#demo-reel video").focus()
        page.keyboard.press("Control+k")
        assert page.evaluate(REEL)[0] is True, "modifier combos must be ignored"
        # Control+k opens/focuses site search (#ss-input); re-focus the video before pressing k
        page.keyboard.press("Escape")
        page.locator("#demo-reel video").focus()
        page.keyboard.press("k")
        page.wait_for_function("() => !document.querySelector('#demo-reel video').paused")
        page.keyboard.press("k")
        page.wait_for_function("() => document.querySelector('#demo-reel video').paused")
        browser.close()
    assert not errors, errors


def test_playwright_mute_persists_across_reload():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser, page = _open(pw)
        assert page.evaluate(REEL)[1] is False
        page.locator("#demo-reel video").focus()
        page.keyboard.press("m")
        assert page.evaluate(REEL)[1] is True
        assert page.evaluate("() => localStorage.getItem('vs-muted')") == "1"
        page.reload()
        page.wait_for_load_state("load")
        assert page.evaluate(REEL)[1] is True, "mute preference must replay on load"
        muted = page.evaluate(
            "() => Array.from(document.querySelectorAll('.video-shell video'))"
            ".every(v => v.muted)")
        assert muted, "every shell video inherits the preference"
        page.locator("#demo-reel video").focus()
        page.keyboard.press("m")
        assert page.evaluate(REEL)[1] is False
        assert page.evaluate("() => localStorage.getItem('vs-muted')") == "0"
        browser.close()


def test_playwright_seek_steps_and_clamps():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser, page = _open(pw)
        assert page.evaluate(PROBE_SHELL) == 50
        for key, want in (("l", 60), ("j", 50), ("ArrowRight", 55), ("ArrowLeft", 50)):
            page.keyboard.press(key)
            assert page.evaluate("() => document.querySelector('#vs-probe video').currentTime") == want, key
        page.evaluate("() => { document.querySelector('#vs-probe video').currentTime = 95; }")
        page.keyboard.press("l")
        assert page.evaluate("() => document.querySelector('#vs-probe video').currentTime") == 100
        page.evaluate("() => { document.querySelector('#vs-probe video').currentTime = 3; }")
        page.keyboard.press("j")
        assert page.evaluate("() => document.querySelector('#vs-probe video').currentTime") == 0
        browser.close()


def test_playwright_hint_chip_visibility_and_aria():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser, page = _open(pw)
        page.evaluate(RECORD_WEBM)
        hint = page.locator("#demo-reel .vs-kbd-hint")
        assert float(hint.evaluate("e => getComputedStyle(e).opacity")) == 0.0
        page.locator("#demo-reel video").focus()
        page.wait_for_timeout(400)
        assert float(hint.evaluate("e => getComputedStyle(e).opacity")) == 1.0
        page.keyboard.press("k")
        page.wait_for_function("() => !document.querySelector('#demo-reel video').paused")
        page.wait_for_timeout(400)
        assert float(hint.evaluate("e => getComputedStyle(e).opacity")) == 0.0
        wiring = page.evaluate(
            "() => Array.from(document.querySelectorAll('.video-shell')).map(s => {"
            "  const v = s.querySelector('video'); const h = s.querySelector('.vs-kbd-hint');"
            "  return !!(v && h && v.getAttribute('aria-describedby') === h.id"
            "    && h.textContent.indexOf('K or Space') !== -1"
            "    && v.getAttribute('aria-keyshortcuts') === 'k Space j l ArrowLeft ArrowRight m');"
            "})")
        assert len(wiring) == 15 and all(wiring), wiring
        browser.close()
        # touch pointer: the chip is removed, not merely transparent
        browser, page = _open(pw, has_touch=True, is_mobile=True,
                              viewport={"width": 390, "height": 844})
        assert page.locator("#demo-reel .vs-kbd-hint").evaluate(
            "e => getComputedStyle(e).display") == "none"
        browser.close()
