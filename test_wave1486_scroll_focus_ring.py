"""Wave 1486: every horizontal-scroll table wrapper gets the .tw focus halo.

W1472 gave only .tw a 5px accent halo + :focus fallback; the other seven
scroll wrappers kept a bare 2px outline. This pins the unified block.
"""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent
CSS = (REPO / "site/style.css").read_text(encoding="utf-8")

WRAPPERS = (
    ".tw", ".oc-wrap", ".ck-table-wrap", ".ar-scroll",
    ".ocm-wrap", ".rifpm-wrap",
    '[class$="-table-scroll"]', '[class$="-table-wrap"]',
)
HALO = "box-shadow:0 0 0 5px color-mix(in srgb,var(--accent) 30%,transparent)"
def _bodies_for(selector: str, text: str = CSS) -> list[str]:
    """Bodies of every rule whose selector list contains `selector` exactly.

    Handles @media nesting (a flat `([^{}]+)\\{` scan pairs the media brace
    with the first inner rule) and :focus vs :focus-visible (lookahead
    requires `,` or `{` right after the selector).
    """
    out = []
    for m in re.finditer(re.escape(selector) + r"(?=[,{])", text):
        open_brace = text.index("{", m.start())
        out.append(text[open_brace + 1:text.index("}", open_brace)])
    return out


def test_all_wrappers_have_focus_visible_halo():
    for w in WRAPPERS:
        bodies = _bodies_for(w + ":focus-visible")
        assert bodies, w
        assert HALO in bodies[-1], (w, bodies[-1])  # mobile override keeps halo
        assert any(HALO in b and "outline:2px solid var(--accent)" in b
                   and "outline-offset:2px" in b for b in bodies), (w, bodies)


def test_all_wrappers_have_focus_fallback():
    for w in WRAPPERS:
        bodies = _bodies_for(w + ":focus")
        assert bodies and HALO in bodies[-1], (w, bodies)


def test_focus_fallback_precedes_focus_visible_block():
    # :focus rule must appear before the unified :focus-visible rule so
    # :focus-visible wins at equal specificity in supporting browsers.
    assert CSS.rindex(".tw:focus,") < CSS.rindex(".tw:focus-visible,")


def test_mobile_focus_keeps_inset_scroll_fade():
    tail = CSS[CSS.rindex("@media (max-width:640px)"):]
    assert "inset -14px 0 14px -14px var(--muted)" in tail
    assert HALO in tail
    for w in WRAPPERS:
        assert w + ":focus-visible" in tail, w


def test_no_l2_terms_leak_into_focus_block():
    block = CSS[CSS.rindex("/* Wave 1486"):]
    for term in ("GlassThorn", "H3", "koopa", "ComfyUI"):
        assert term not in block
