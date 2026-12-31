"""W382 mm2 — flagship / case-study card hover + focus transitions.

Defects this pins (all measured live in Chromium before the change):

1. The hover lift never painted. ``html.js body.landing-page .reveal.in``
   (0,4,2) outranked ``body.landing-page .card:hover`` (0,3,1), so once the
   IntersectionObserver revealed a card, ``transform`` computed to ``none``
   under ``no-preference`` — only border-color and box-shadow survived.
2. Keyboard focus had no card-level state at all: ``:focus-within`` on
   ``.card`` / ``.sys-card`` was undefined, so tabbing to a study's ``a.more``
   gave the card no affordance (measured identical to the rest state).
3. On a touch device ``(hover: hover)`` is false but ``:hover`` still latches
   on tap, so an ungated lift would strand the card raised after release.
4. Focus was dropped on the floor when a filter hid the focused card: the
   active element stayed inside a ``display:none`` card, so the next Tab
   restarted from the top of the document.
5. A keyboard user could focus a card the observer had not revealed yet and
   land on a link inside a ``translateY(12px)`` / ``opacity:.96`` box.

Reduced-motion contract that must NOT regress (pinned here, not edited):
under ``reduce`` the card gets zero transform and zero transition, but keeps
the border/shadow change so hover/focus feedback survives without motion.

Static pins first, then live Chromium (W378/W379 fixture pattern: launch
inside the fixture, verbatim skip reason, never at collection).
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parent.parent / "site"
CSS = (SITE / "landing.css").read_text(encoding="utf-8")
APP = (SITE / "app.js").read_text(encoding="utf-8")

LIFT = "matrix(1, 0, 0, 1, 0, -3)"          # translateY(-3px) resolved
HOVER_BORDER = "rgba(150, 176, 215, 0.18)"


# ------------------------------------------------------------- static pins
def test_p1_hover_rules_are_motion_free_of_dead_transform():
    """The old ungated ``transform:translateY(-3px)`` on ``.card:hover`` /
    ``.sys-card:hover`` could never win the cascade and would still strand a
    lifted card on touch. Neither bare hover rule may declare a transform."""
    for sel in (r"body\.landing-page \.card:hover",
                r"body\.landing-page \.sys-card:hover"):
        m = re.search(sel + r"\{([^}]*)\}", CSS)
        assert m, f"{sel} rule missing"
        assert "transform" not in m.group(1), \
            f"{sel} must not declare transform outside the motion gate"


def test_p2_lift_is_gated_on_hover_capable_and_no_preference():
    """The lift lives in a single gated block covering hover AND focus-within
    for both card families, at a specificity that beats ``.reveal.in``."""
    gate = "@media (hover:hover) and (prefers-reduced-motion: no-preference)"
    i = CSS.find(gate)
    assert i != -1, "motion gate missing from landing.css"
    body = CSS[i:CSS.find("}", CSS.find("transform:translateY(-3px)", i)) + 1]
    for sel in (".cards .card.reveal.in:hover",
                ".cards .card.reveal.in:focus-within",
                ".cards .card:hover",
                ".cards .card:focus-within",
                ".sys-grid .sys-card.reveal.in:hover",
                ".sys-grid .sys-card.reveal.in:focus-within",
                ".sys-grid .sys-card:hover",
                ".sys-grid .sys-card:focus-within"):
        assert sel in body, f"gated lift must cover {sel}"
    # reveal-in collision: the gated selector must carry the reveal classes
    assert "html.js body.landing-page .cards .card.reveal.in:hover" in body, \
        "lift selector must outrank `html.js body.landing-page .reveal.in`"
    assert "!important" not in body, "no !important in the motion gate"


def test_p3_focus_within_keeps_non_motion_parity():
    """:focus-within must carry the border/shadow feedback UNGATED, so the
    keyboard affordance still exists under ``reduce``."""
    m = re.search(
        r"body\.landing-page \.card:focus-within,\s*body\.landing-page "
        r"\.sys-card:focus-within\{([^}]*)\}", CSS)
    assert m, "ungated :focus-within parity rule missing"
    rule = m.group(1)
    assert "border-color:var(--l-line-2)" in rule
    assert "box-shadow:var(--l-shadow)" in rule
    assert "transform" not in rule


def test_p4_app_wires_focus_reveal_and_focus_rescue():
    assert re.search(r"addEventListener\('focusin'", APP), \
        "app.js must reveal a card the moment keyboard focus enters it"
    # the host card is captured BEFORE the class toggles, checked after them
    cap = APP.find("var focusHost=null;")
    toggles = APP.find("card.classList.toggle('hidden'")
    check = APP.find("focusHost.classList.contains('hidden')")
    target = APP.find(".card:not(.hidden) a.more")
    assert -1 not in (cap, toggles, check, target), "focus rescue wiring missing"
    assert cap < toggles < check < target, \
        "rescue must be captured pre-filter and applied post-filter"


# ---------------------------------------------------------------- fixture
_PW_ERR = ["ok"]


def _browser():
    try:
        from playwright.sync_api import sync_playwright
        pw = sync_playwright().start()
        br = pw.chromium.launch()
        return pw, br
    except BaseException as e:  # pragma: no cover - CI guard path
        _PW_ERR[0] = f"{type(e).__name__}: {str(e)[:200]}"
        return None, None


@pytest.fixture(scope="module")
def live():
    pw, br = _browser()
    if br is None:
        pytest.skip(f"playwright unavailable: {_PW_ERR[0]}")
    yield br
    br.close()
    pw.stop()


URI = (SITE / "index.html").resolve().as_uri()
# `in` only: `html.js .reveal.no-anim{transition:none}` outranks the card's
# own transition list, so leaving `no-anim` on the node would hide the very
# motion these tests observe. app.js clears it two frames after a reveal.
SETTLE = """() => document.querySelectorAll(
  '#studies .cards .card, .sys-grid .sys-card').forEach(c => {
    c.classList.add('in'); c.classList.remove('no-anim');
  })"""


def _page(br, *, reduced="no-preference", touch=False):
    opts = {"viewport": {"width": 390, "height": 844} if touch
            else {"width": 1440, "height": 900}}
    if touch:
        opts.update(is_mobile=True, has_touch=True)
    ctx = br.new_context(**opts)
    pg = ctx.new_page()
    pg.emulate_media(reduced_motion=reduced)
    pg.goto(URI)
    pg.wait_for_selector("#studies .cards .card a.more")
    pg.evaluate(SETTLE)
    pg.wait_for_timeout(600)
    return ctx, pg


_STATE = """(sel) => {
  const s = getComputedStyle(document.querySelector(sel));
  return {t: s.transform, b: s.borderColor, sh: s.boxShadow, tp: s.transitionProperty};
}"""
CARD = "#studies .cards .card"
SYS = ".sys-grid .sys-card"


def _is_lifted(transform_str: str) -> bool:
    if transform_str == LIFT:
        return True
    m = re.match(r"^matrix\(1,\s*0,\s*0,\s*1,\s*0,\s*(-?[0-9.]+)\)$", transform_str or "")
    return bool(m) and abs(float(m.group(1)) - (-3.0)) < 0.05


_WAIT_LIFT = """(sel) => {
  const s = getComputedStyle(document.querySelector(sel));
  const m = /^matrix\\(1,\\s*0,\\s*0,\\s*1,\\s*0,\\s*(-?[0-9.]+)\\)$/.exec(s.transform || '');
  return Boolean(m && Math.abs(parseFloat(m[1]) + 3) < 0.05 && s.boxShadow.startsWith('rgba(0, 0, 0, 0.92)'));
}"""


@pytest.mark.parametrize("sel", [CARD, SYS])
def test_l1_hover_lift_paints_under_no_preference(live, sel):
    """The regression: the lift must actually reach the compositor."""
    ctx, pg = _page(live)
    pg.mouse.move(4, 4)
    pg.wait_for_timeout(500)
    rest = pg.evaluate(_STATE, sel)
    loc = pg.locator(sel).first
    loc.hover()
    pg.wait_for_function(_WAIT_LIFT, arg=sel, timeout=3000)
    hov = pg.evaluate(_STATE, sel)
    ctx.close()
    assert rest["t"] in ("none", "matrix(1, 0, 0, 1, 0, 0)"), rest
    assert _is_lifted(hov["t"]), f"hover transform for {sel} never painted: {hov}"
    assert hov["b"] == HOVER_BORDER
    assert hov["sh"].startswith("rgba(0, 0, 0, 0.92)"), hov


@pytest.mark.parametrize("sel", [CARD, SYS])
def test_l2_focus_within_matches_hover(live, sel):
    """Keyboard focus gets the same card-level affordance as the pointer."""
    ctx, pg = _page(live)
    pg.mouse.move(4, 4)
    pg.evaluate(f"() => document.querySelector('{sel} a.more').focus({{preventScroll:true}})")
    pg.wait_for_function(_WAIT_LIFT, arg=sel, timeout=3000)
    fw = pg.evaluate(_STATE, sel)
    ctx.close()
    assert _is_lifted(fw["t"]), f"focus-within lift missing on {sel}: {fw}"
    assert fw["b"] == HOVER_BORDER
    assert fw["sh"].startswith("rgba(0, 0, 0, 0.92)")
    assert fw["tp"].startswith("transform"), "card must still transition, not snap"


def test_l3_reduced_motion_kills_motion_keeps_feedback(live):
    """SC 2.3.3: under ``reduce`` no transform at all, but colour/shadow state
    still changes so hover/focus is not silent."""
    ctx, pg = _page(live, reduced="reduce")
    pg.mouse.move(4, 4)
    pg.wait_for_timeout(300)
    rest = pg.evaluate(_STATE, CARD)
    loc = pg.locator(CARD).first
    loc.hover()
    pg.wait_for_timeout(400)
    hov = pg.evaluate(_STATE, CARD)
    pg.evaluate(f"() => document.querySelector('{SYS} a.more').focus({{preventScroll:true}})")
    pg.wait_for_timeout(400)
    sysfocus = pg.evaluate(_STATE, SYS)
    ctx.close()
    assert rest["tp"] == "none", f"reduce must kill transitions: {rest}"
    assert rest["t"] == "none"
    assert hov["t"] == "none", f"hover lifted under reduce: {hov}"
    assert hov["b"] == HOVER_BORDER, "non-motion hover feedback lost"
    assert sysfocus["t"] == "none", f"focus lifted under reduce: {sysfocus}"
    assert sysfocus["b"] == HOVER_BORDER, "non-motion focus feedback lost"


def test_l4_touch_never_strands_a_lifted_card(live):
    """``(hover: hover)`` is false on touch, so a tap must not raise the card."""
    ctx, pg = _page(live, touch=True)
    assert pg.evaluate("() => matchMedia('(hover: hover)').matches") is False
    pg.mouse.move(4, 4)
    pg.wait_for_timeout(300)
    rest = pg.evaluate(_STATE, CARD)
    pg.locator(CARD).first.hover()
    pg.wait_for_timeout(500)
    hov = pg.evaluate(_STATE, CARD)
    ctx.close()
    assert rest["t"] in ("none", "matrix(1, 0, 0, 1, 0, 0)"), rest
    assert hov["t"] == "none", f"tap-latched lift on a touch device: {hov}"
    assert hov["b"] == HOVER_BORDER, "hover styling still reachable where it is motionless"


def test_l5_filter_hiding_focused_card_rescues_focus(live):
    ctx, pg = _page(live)
    out = pg.evaluate("""() => {
      const s = document.getElementById('study-search');
      s.value = ''; s.dispatchEvent(new Event('input', {bubbles: true}));
      const cards = [...document.querySelectorAll('#studies .cards .card')];
      const target = cards[3];
      const more = target.querySelector('a.more');
      more.focus({preventScroll: true});
      const hadFocus = document.activeElement === more;
      s.value = 'zzzqqqxxxnope';
      s.dispatchEvent(new Event('input', {bubbles: true}));
      const a = document.activeElement;
      const host = a.closest ? a.closest('.card') : null;
      return {
        hadFocus,
        targetHidden: target.classList.contains('hidden'),
        tag: a.tagName, id: a.id || '',
        strandedInHiddenCard: !!(host && host.classList.contains('hidden')),
        visible: !!(a.offsetParent || a === s),
      };
    }""")
    ctx.close()
    assert out["hadFocus"] and out["targetHidden"]
    assert not out["strandedInHiddenCard"], f"focus left in a hidden card: {out}"
    assert out["tag"] == "INPUT" and out["id"] == "study-search", \
        f"focus was not parked deterministically: {out}"


def test_l6_rescue_prefers_a_visible_card_link(live):
    """When results remain, focus goes to the first visible study, not the box."""
    ctx, pg = _page(live)
    out = pg.evaluate("""() => {
      const s = document.getElementById('study-search');
      s.value = ''; s.dispatchEvent(new Event('input', {bubbles: true}));
      const cards = [...document.querySelectorAll('#studies .cards .card')];
      const target = cards[2];
      target.querySelector('a.more').focus({preventScroll: true});
      // query taken from a different card: the focused one drops out, others stay
      const keep = cards[7].querySelector('h3').textContent.trim().slice(0, 12);
      s.value = keep;
      s.dispatchEvent(new Event('input', {bubbles: true}));
      const a = document.activeElement;
      const host = a.closest ? a.closest('.card') : null;
      const firstVisible = cards.find(c => !c.classList.contains('hidden'));
      return {tag: a.tagName, keep,
              isMore: a.classList ? a.classList.contains('more') : false,
              visible: cards.filter(c => !c.classList.contains('hidden')).length,
              targetHidden: target.classList.contains('hidden'),
              hostHidden: host ? host.classList.contains('hidden') : null,
              isNextVisible: host === firstVisible};
    }""")
    ctx.close()
    assert out["targetHidden"] is True, out
    assert out["isMore"] and out["hostHidden"] is False, \
        f"rescued onto a non-card or hidden link: {out}"
    assert out["isNextVisible"], f"rescue skipped the first visible card: {out}"


def test_l7_focusing_an_unrevealed_card_reveals_it(live):
    ctx, pg = _page(live)
    out = pg.evaluate("""() => {
      const s = document.getElementById('study-search');
      s.value = ''; s.dispatchEvent(new Event('input', {bubbles: true}));
      const cards = [...document.querySelectorAll('#studies .cards .card')];
      const c = cards[cards.length - 1];
      c.classList.remove('in', 'no-anim');
      c.querySelector('a.more').focus({preventScroll: true});
      const st = getComputedStyle(c);
      return {in: c.classList.contains('in'), opacity: st.opacity, t: st.transform};
    }""")
    ctx.close()
    assert out["in"], "focusin must reveal the card the keyboard entered"
    assert out["opacity"] == "1", out
    assert out["t"] in (LIFT, "none"), out


def test_l8_card_link_focus_ring_is_visible(live):
    """Ring parity with the rest of the landing page (--l-cy, 2px, offset 2)."""
    ctx, pg = _page(live)
    for sel in (CARD, SYS):
        ring = pg.evaluate(
            f"() => {{ const a = document.querySelector('{sel} a.more');"
            " a.focus({preventScroll: true});"
            " const s = getComputedStyle(a);"
            " return {o: s.outlineColor, w: s.outlineWidth, off: s.outlineOffset}; }")
        assert ring["w"] == "2px", f"{sel}: thin focus ring {ring}"
        assert ring["off"] == "2px", f"{sel}: ring offset missing {ring}"
        assert ring["o"] == "rgb(58, 214, 242)", f"{sel}: off-token ring {ring}"
    ctx.close()
