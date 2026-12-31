"""W599: the two labs shipped by fadda7d3 declare scroll containment for real.

`scripts/check_scroll_containment_clarity_w596.py` (W596) froze a per-file
ceiling of uncontained table scrollers. Sibling commit `fadda7d3` ("feat(labs):
add LLM Serving Roofline Lab and Agent Eval Forensics Lab") then landed two new
sheets whose table scrollers set `overflow-x: auto` with no `overscroll-behavior`
at all, which drove that gate to exit 1:

    VIOLATION agent-eval-forensics-lab.css axis=x: 1 uncontained ..., ceiling 0
    VIOLATION llm-serving-roofline-lab.css axis=x: 1 uncontained ..., ceiling 0

Per MDN a scroll container only stops handing its leftover scroll delta to its
parent when the CONTAINER ITSELF declares `overscroll-behavior[-x|-y]`; an
ancestor's declaration does not protect it and the default `auto` lets the
gesture continue in the page. So on a phone, swiping `.af-table-scroll` /
`.rf-table-scroll` to its right edge could keep scrolling the document sideways.

  https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/overscroll-behavior-x

W596 cannot be trusted to keep this fixed, because its ratchet has two ways to
"pass" that are not fixes. These pins close both, and each is paired with a
negative control so a vacuous assertion cannot slip through:

* S1/S2 — the declaration is actually present, and REMOVING it re-reds the gate
  (proving the pin is load-bearing, not a text match on a dead rule).
* THE LEDGER — neither sheet may be added as a grandfathered ceiling. A sibling
  could silence the red by writing `("agent-eval-forensics-lab.css", "x"): 1`
  into LEDGER, which records the gap as tolerated instead of fixing it. This
  pins the ceiling at zero, so the only green path is the declaration.
* THE SCROLLER IS LIVE — the wrapper the rule styles is the element the page
  actually renders, so containment cannot be parked on an unused selector.

Read-only over the repo; the mutation fixtures are tiny in-memory strings under
pytest's `tmp_path`, never a copy of the tree.
"""

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
sys.path.insert(0, str(ROOT / "scripts"))

import check_scroll_containment_clarity_w596 as w596  # noqa: E402

# (stylesheet, scroller selector, the page rendering it, the class it uses)
LABS = [
    ("agent-eval-forensics-lab.css", ".af-table-scroll", "agent-eval-forensics-lab.html", "af-table-scroll"),
    ("llm-serving-roofline-lab.css", ".rf-table-scroll", "llm-serving-roofline-lab.html", "rf-table-scroll"),
]


def sheet(css_name):
    return (SITE / css_name).read_text(encoding="utf-8")


def scroller_body(css_name, selector):
    """The declaration block W596's own parser finds for `selector`.

    Going through the gate's parser (not a regex of my own) means this test
    cannot pass on a rule the gate is blind to.
    """
    blanked = w596.COMMENT_RE.sub(lambda m: " " * len(m.group(0)), sheet(css_name))
    blanked = w596.STRING_RE.sub(lambda m: " " * len(m.group(0)), blanked)
    for sel, body, _off in w596.css_rules(blanked):
        if " ".join(sel.split()) == selector:
            return body
    raise AssertionError(f"{css_name}: no rule parsed for {selector!r}")


def uncontained_keys(rows):
    return {(r["source"], r["axis"]) for r in rows if r["family"] == "table" and not r["contained"]}


# ------------------------------------------------------- S1: containment declared

@pytest.mark.parametrize("css_name,selector,page,page_class", LABS)
def test_table_scroller_declares_containment(css_name, selector, page, page_class):
    body = scroller_body(css_name, selector)
    assert w596.OVERSCROLL_RE.search(body), f"{css_name} {selector} scrolls without overscroll-behavior"
    assert re.search(r"(?i)overscroll-behavior-x\s*:\s*(contain|none)", body), (
        f"{css_name} {selector}: containment must be axis-specific (`x`) — a bare "
        "`overscroll-behavior: contain` is legal but this site's house pattern is -x/-y"
    )


@pytest.mark.parametrize("css_name,selector,page,page_class", LABS)
def test_scroller_keeps_the_mobile_house_declarations(css_name, selector, page, page_class):
    """Containment was added alongside, not instead of, the pre-existing scroll set.

    Losing `overflow-x` would stop the sideways scroll entirely and clip content:
    the wrong half of the fix.
    """
    body = scroller_body(css_name, selector)
    assert w596.OVERFLOW_X_RE.search(body), f"{css_name} {selector} no longer scrolls on x"
    for decl in ("max-width", "scrollbar-width", "overflow-wrap"):
        assert re.search(rf"(?i){decl}\s*:", body), f"{css_name} {selector} lost {decl} during the fix"


def test_gate_is_green_over_the_real_site():
    """The live re-measurement must clear the ratchet with nothing new frozen."""
    rows = w596.scan_sources(SITE)
    _, violations = w596.ratchet(rows, w596.LEDGER, strict=False, root=SITE)
    assert not violations, "scroll-containment ratchet is red:\n  " + "\n  ".join(violations)


# -------------------------------------- negative controls: the pins must be load-bearing

@pytest.mark.parametrize("css_name,selector,page,page_class", LABS)
def test_removing_containment_reds_the_gate(css_name, selector, page, page_class, tmp_path):
    """Strip ONLY the overscroll line; the gate must go red for that file alone.

    Without this, a pin on a rule the gate never counts would read as green.
    """
    original = sheet(css_name)
    stripped = re.sub(r"(?im)^\s*overscroll-behavior[^;]*;\s*$", "", original)
    assert stripped != original, f"{css_name}: no overscroll declaration found to strip"

    root = tmp_path / "site"
    root.mkdir()
    (root / css_name).write_text(stripped, encoding="utf-8")
    (root / page).write_text(f'<div class="{page_class}"></div>', encoding="utf-8")

    rows = w596.scan_sources(root)
    measured, violations = w596.ratchet(rows, w596.LEDGER, strict=False, root=root)
    assert (css_name, "x") in uncontained_keys(rows), "stripping containment did not register as uncontained"
    assert any(css_name in v for v in violations), f"gate stayed green with containment removed: {measured}"


# ---------------------------------------------------------- anti-cheat: no new ceiling

@pytest.mark.parametrize("css_name,selector,page,page_class", LABS)
def test_sheet_is_not_grandfathered_into_the_ledger(css_name, selector, page, page_class):
    """A ceiling entry would record the gap as tolerated rather than fix it.

    W596's ratchet reports `now < allowed` as an improvement-FAILURE, so a
    sibling holding a nonzero ceiling here would have to keep it forever. Zero
    is the only honest entry for a sheet that declares containment.
    """
    held = {src for (src, _axis) in w596.LEDGER if src == css_name}
    assert not held, f"{css_name} was added to the LEDGER ({sorted(held)}) instead of declaring containment"


@pytest.mark.parametrize("css_name,selector,page,page_class", LABS)
def test_rule_styles_the_wrapper_the_page_renders(css_name, selector, page, page_class):
    """Containment parked on an unused selector would pass S1 and help nobody."""
    html = (SITE / page).read_text(encoding="utf-8")
    assert page_class in html, f"{page} never uses {page_class}"
    assert selector.lstrip(".") in sheet(css_name)


def test_wrapper_is_an_explicit_a11y_scroll_region():
    """A focusable region is what makes the scroll reachable without chaining."""
    html = (SITE / "agent-eval-forensics-lab.html").read_text(encoding="utf-8")
    frags = re.findall(r"<div[^>]*af-table-scroll[^>]*>", html)
    assert frags, "no af-table-scroll wrapper element found"
    for frag in frags:
        assert 'tabindex="0"' in frag and 'role="region"' in frag, f"unfocusable scroll region: {frag}"
