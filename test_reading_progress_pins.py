"""Wave 61 — reading-progress component + mirror pins.

The CLI emits ONE zero-dependency HTML/CSS/JS snippet: fixed top bar,
ARIA progressbar host, pure readingPercent() scroll math, reduced-motion
transition drop. These pins fence the pure-function mirror law, the ARIA
law, the reduced-motion law, the zero-external law, the self-contrast
law (WCAG 1.4.11 3:1 non-text), the escaping law, the listener/clamp
laws, the single-component law, determinism, the rc law, the demo law
and the committed dogfood.

Offline and deterministic: stdlib only, no network, no browser.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

_REPO = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "reading_progress_pins_mod",
    _REPO / "tools" / "reading_progress_component.py")
assert _SPEC is not None and _SPEC.loader is not None
MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(MOD)

RUNS = _REPO / "runs" / "reading-progress"

# (scroll_top, scroll_height, client_height) -> percent.
# denom always a power-of-ten divisor so st*1000/denom stays integral:
# the Python round() banker's-vs-half-up divergence never enters the grid.
MIRROR_GRID = [
    (0, 1000, 500, 0.0),
    (250, 1000, 500, 50.0),
    (500, 1000, 500, 100.0),
    (-50, 1000, 500, 0.0),          # clamp low
    (5000, 1000, 500, 100.0),       # clamp high
    (300, 800, 800, 100.0),         # denom == 0 -> fully read
    (300, 400, 800, 100.0),         # denom < 0 -> fully read
    (333, 1000, 500, 66.6),
    (667, 2000, 1000, 66.7),
    (1, 2000, 1000, 0.1),
]


def _snippet(tmp: Path, label: str = "Reading progress", demo: str | None = None):
    out = tmp / "snippet.html"
    rc = MOD.main(["--out", str(out), "--label", label,
                   *(["--demo", demo] if demo else [])])
    return rc, (out.read_text() if out.exists() else "")


# ---------------------------------------------------------------- P1 mirror

def test_p1_percent_for_grid_law():
    for st, sh, ch, want in MIRROR_GRID:
        assert MOD.percent_for(st, sh, ch) == want, (st, sh, ch)


def test_p2_mirror_text_law(tmp_path):
    """The JS body IS the mirrored function, verbatim, with 1-decimal round."""
    assert "Math.round(pct * 10) / 10;" in MOD.JS_PERCENT
    assert "if (denom <= 0) return 100;" in MOD.JS_PERCENT
    _, html = _snippet(tmp_path)
    assert MOD.JS_PERCENT in html


# ---------------------------------------------------------------- P3 ARIA

def test_p3_aria_law(tmp_path):
    _, html = _snippet(tmp_path)
    assert html.count('role="progressbar"') == 1
    for law in ('aria-valuemin="0"', 'aria-valuemax="100"',
                'aria-valuenow="0"', 'aria-label="Reading progress"'):
        assert law in html
    assert 'host.setAttribute("aria-valuenow", String(Math.round(p)));' in html


# ---------------------------------------------------------------- P4 motion

def test_p4_reduced_motion_law(tmp_path):
    _, html = _snippet(tmp_path)
    assert html.count("prefers-reduced-motion") == 1
    assert "transition: width 0.12s linear;" in html
    qline = [l for l in html.splitlines()
             if "prefers-reduced-motion" in l]
    assert len(qline) == 1 and "transition: none;" in qline[0]


# ---------------------------------------------------------------- P5 external

def test_p5_zero_external_law(tmp_path):
    _, html = _snippet(tmp_path)
    assert "http://" not in html and "https://" not in html
    assert "<script src" not in html and "<link" not in html
    assert html.count("<style") == 1 and html.count("<script") == 1


# ---------------------------------------------------------------- P6 determinism

def test_p6_determinism_law(tmp_path):
    out = tmp_path / "s.html"
    MOD.main(["--out", str(out)])
    first = out.read_bytes()
    MOD.main(["--out", str(out)])
    assert out.read_bytes() == first


# ---------------------------------------------------------------- P7 escaping

def test_p7_escaping_law(tmp_path):
    _, html = _snippet(tmp_path, label='Read <b>"&x"')
    assert 'aria-label="Read &lt;b&gt;&quot;&amp;x&quot;"' in html
    assert "<b>" not in html


# ---------------------------------------------------------------- P8 contrast

def test_p8_self_contrast_law():
    assert MOD.contrast_ratio(MOD.FILL_HEX, MOD.TRACK_HEX) >= 3.0
    assert MOD.contrast_ratio(MOD.FILL_HEX, MOD.PAGE_BG_HEX) >= 3.0
    assert MOD.contrast_ratio("#zzzzzz", MOD.TRACK_HEX) == 0.0


# ---------------------------------------------------------------- P9 rc law

def test_p9_rc_law(tmp_path):
    rc, _ = _snippet(tmp_path)
    assert rc == 0
    assert MOD.main(["--out", str(tmp_path / "nope" / "s.html")]) == 1


# ---------------------------------------------------------------- P10 demo law

def test_p10_demo_law(tmp_path):
    demo = tmp_path / "demo.html"
    rc, snippet = _snippet(tmp_path, demo=str(demo))
    assert rc == 0
    text = demo.read_text()
    assert snippet in text
    assert text.count("<p>Paragraph") == 10


# ---------------------------------------------------------------- P11 listeners

def test_p11_listener_law(tmp_path):
    _, html = _snippet(tmp_path)
    assert 'window.addEventListener("scroll", update, { passive: true });' in html
    assert 'window.addEventListener("resize", update, { passive: true });' in html
    assert 'window.addEventListener("load", update);' in html
    assert "\n  update();\n" in html          # initial paint, not just events


# ---------------------------------------------------------------- P12 clamp

def test_p12_clamp_law(tmp_path):
    _, html = _snippet(tmp_path)
    assert "if (pct < 0) pct = 0;" in html
    assert "if (pct > 100) pct = 100;" in html


# ---------------------------------------------------------------- P13 single

def test_p13_single_component_law(tmp_path):
    _, html = _snippet(tmp_path)
    assert html.count('id="rp"') == 1
    assert html.count('id="rp-bar"') == 1
    assert html.count("<div") == 2          # host + bar only


# ---------------------------------------------------------------- P14 initial

def test_p14_initial_width_law(tmp_path):
    _, html = _snippet(tmp_path)
    assert "width: 0%;" in html             # no pre-scroll jump


# ---------------------------------------------------------------- P15 dogfood

def test_p15_dogfood_law():
    snap = (RUNS / "snippet.html").read_text()
    demo = (RUNS / "demo.html").read_text()
    assert snap in demo
    assert snap.count('role="progressbar"') == 1
    assert snap.count("prefers-reduced-motion") == 1
    assert "http://" not in snap and "https://" not in snap
    assert MOD.JS_PERCENT in snap