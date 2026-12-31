"""W929: skip-link keyboard feedback + reduced-motion note (JS-only).

The skip link (HTML, href="#alm-main") previously relied on native anchor
behaviour only: no focus move, no announcement. wireSkipLink() now moves
focus to the main landmark (tabindex=-1) and announces via lm-status.
On init, a prefers-reduced-motion: reduce match announces the guard via
fm-status. Distinct from W61 (lab build) / W202 (landmark roles).
"""
import re
import subprocess
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "site" / "a11y-landmark-motion-lab.js").read_text(encoding="utf-8")
HTML = (ROOT / "site" / "a11y-landmark-motion-lab.html").read_text(encoding="utf-8")


def test_skip_link_wired_to_main_landmark():
    assert 'document.querySelector(".alm-skip")' in JS
    assert 'target.setAttribute("tabindex", "-1")' in JS
    assert "target.focus()" in JS
    assert 'setStatus("lm-status", SKIP_FEEDBACK_TEXT)' in JS
    assert 'setStatus("lm-status", SKIP_MISSING_TEXT)' in JS
    assert 'href="#alm-main"' in HTML and 'id="alm-main"' in HTML


def test_reduced_motion_note_uses_matchmedia():
    assert 'window.matchMedia("(prefers-reduced-motion: reduce)")' in JS
    assert "function reducedMotionPreferred()" in JS
    assert "function reducedMotionNote()" in JS
    assert 'setStatus("fm-status", motionNote)' in JS
    assert "WCAG 2.3.3" in JS and "prefers-reduced-motion: reduce" in JS
    assert "reduced-motion-audit.json" in JS


def test_wiring_runs_at_initial_render():
    init = JS[JS.index("/* ---------- Initial Render ---------- */"):]
    assert "wireSkipLink();" in init
    assert "reducedMotionNote()" in init
    # Note only when preferred; no unconditional overwrite of fm-status.
    assert 'if (motionNote) setStatus("fm-status", motionNote);' in init


def test_js_syntax_valid_and_air_gap():
    assert "GlassThorn" not in JS and "192.168." not in JS
    assert not re.search(r"\b(?:10|172|192)\.\d+\.\d+\.\d+", JS)
    node = shutil.which("node")
    if node:
        r = subprocess.run([node, "--check", str(ROOT / "site" / "a11y-landmark-motion-lab.js")],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
