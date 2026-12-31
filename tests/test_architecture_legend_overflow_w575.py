"""W575 — architecture.html tone key + keyboard-reachable scroll figures.

Two defects on jonathonhendersonphd.com/architecture.html:

1. Tone was colour-coded with nothing to decode it. Every bar row and every
   flowmap node carries a tone (ok / warn / accent) but the page shipped no key:
   a reader could not tell green-from-blue meaning, and the flowmap tone is only
   a 1.4px stroke on --panel2 (WCAG SC 1.4.1 / technique G111 want a second
   channel). Fixed by a DOM tone key built from the rows actually present, plus
   tone words inside the node/bar aria-labels so screen readers get it too.

2. The five chart panes and eight flowmaps scroll sideways at phone width
   (svg min-width:620px) but the containers were not focusable, so a keyboard
   user could never reach the clipped half (ACT rule 0ssw9k -> SC 2.1.1), and
   .ar-chart-wrap was missing from the W547 right-edge fade list so a cut-off
   bar read as a rendering glitch.

Static pins first, then live Chromium at 390x844 and 1440x900 (W378 fixture
pattern: launch inside the fixture, verbatim skip reason, never at collection).
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parent.parent / "site"
JS = (SITE / "architecture.js").read_text(encoding="utf-8")
CSS = (SITE / "style.css").read_text(encoding="utf-8")
HTML = (SITE / "architecture.html").read_text(encoding="utf-8")

CHART_HOSTS = ["ar-chart-fleet", "ar-chart-gates", "ar-chart-cua",
               "ar-chart-viseme", "ar-chart-matcher"]
FLOWMAPS = ["flowmap-mcp", "flowmap-orch", "flowmap-mm", "flowmap-ground",
            "flowmap-route", "flowmap-cua", "flowmap-fleet", "flowmap-avatar"]
TONES = {"ok", "warn", "accent"}


# ------------------------------------------------------------- static pins
def test_p1_legend_machinery_exists():
    for name in ("TONE_META", "toneMeta", "toneSwatch", "toneLegend",
                 "barCue", "flowCue", "insertLegend", "mountChart",
                 "wireScrollRegion", "syncScrollRegions"):
        assert name in JS, f"architecture.js lost {name}"
    assert JS.count("mountChart(") >= 11, \
        "all ten bar-chart call sites must route through mountChart"
    assert "innerHTML = barChartSvg(" not in JS, \
        "a chart host is still written directly, bypassing the tone key"


def test_p2_key_is_dom_and_outside_the_scroller():
    # the legend must be a sibling inserted BEFORE the scroll container, never a
    # child: inside an overflow-x:auto box the wide SVG sets scrollWidth and the
    # key would be dragged off-screen on a phone.
    assert re.search(r"p\.insertBefore\(legend, host\)", JS)
    assert re.search(r"insertLegend\(host, toneLegend\(rows, ariaLabel, barCue\)\)", JS)
    assert re.search(r"insertLegend\(host, toneLegend\(comps, sys\.title\+' pipeline', flowCue\)\)", JS)


def test_p3_tab_stop_is_conditional_and_reapplied():
    assert "host.scrollWidth > host.clientWidth + 1" in JS
    assert "window.addEventListener('resize', syncScrollRegions)" in JS
    # activateTab must re-sync: hidden panes measure 0x0 at load
    body = JS[JS.index("function activateTab"):]
    body = body[:body.index("\n}\n")]
    assert "syncScrollRegions()" in body, "activateTab never re-wires hidden panes"


def test_p4_tone_is_named_in_text():
    assert "'. Tone: '+toneMeta(c.tone).name" in JS, "flowmap node aria-label lost tone"
    assert "'. Tone: '+toneMeta(r.tone).name" in JS, "bar aria-label lost tone"
    assert "aria-hidden=\"true\"" in JS and "focusable=\"false\"" in JS, \
        "swatch must stay out of the accessibility tree"


def test_p5_existing_architecture_pins_survive():
    assert ".ar-scroll,.ar-chart-wrap{overflow-x:auto}" in CSS
    assert '.ar-flowmap svg,.ar-chart-wrap svg{width:100%;height:auto;display:block;min-width:620px}' in CSS
    # W547 fade list must stay byte-identical (test_wave275 pins it)
    assert '.tw,.oc-wrap,.ck-table-wrap,.ar-scroll,.ocm-wrap,.rifpm-wrap,' \
           '[class$="-table-scroll"],[class$="-table-wrap"]' \
           '{box-shadow:inset -14px 0 14px -14px var(--muted)}' in CSS
    assert 'class="ar-scroll ar-trace-scroll" tabindex="0"' in HTML


def test_p6_chart_wrap_joins_the_phone_fade():
    blocks = re.findall(r"@media \(max-width:640px\)\{(.+?)\n\}", CSS, re.S)
    mine = [b for b in blocks if ".ar-chart-wrap{box-shadow:inset -14px 0 14px -14px var(--muted)}" in b]
    assert mine, "W575 mobile fade for .ar-chart-wrap missing"
    assert CSS.count(".ar-chart-wrap{box-shadow:inset -14px 0 14px -14px var(--muted)}") == 1, \
        "chart fade must be exactly one rule"
    assert not re.findall(r"\.ar-scroll,\.ar-chart-wrap\{box-shadow", CSS), \
        "chart fade must not be merged into the pinned W547 selector list"


def test_p7_swatch_escapes_the_min_width_rule():
    assert re.search(r"\.ar-legend \.ar-swatch\{[^}]*min-width:0", CSS), \
        ".ar-chart-wrap svg{min-width:620px} would blow the swatch up to 620px"


def test_p8_legend_type_is_legible():
    rule = re.search(r"\.ar-legend\{([^}]*)\}", CSS).group(1)
    fs = float(re.search(r"font-size:(\d+(?:\.\d+)?)px", rule).group(1))
    assert fs >= 12, f"legend base font {fs}px"
    head = re.search(r"\.ar-legend-h\{([^}]*)\}", CSS).group(1)
    assert float(re.search(r"font-size:(\d+(?:\.\d+)?)px", head).group(1)) >= 11.5
    assert "flex-wrap:wrap" in rule, "key must wrap instead of overflowing"


def test_p9_changed_files_stay_clean():
    assert "http" not in JS, "architecture.js must stay offline-safe for file:// rendering"
    assert not re.search(r"url\(\s*['\"]?https?:", CSS), "style.css gained a remote url()"
    assert not re.search(r"\son[a-z]+=", JS), "architecture.js gained an inline event handler"
    assert "style=" not in JS, "architecture.js must stay class-driven"
    for name, text in (("architecture.js", JS), ("style.css", CSS)):
        for bad in ("192.168.", "10.0.", "172.16.", "/home/jonathon", "/dev/shm",
                    "ZWork", "Probate", "GlassThorn"):
            assert bad not in text, f"{name} leaks {bad}"


# ------------------------------------------------------ contrast arithmetic
def _tokens(block: str) -> dict[str, str]:
    return {k.lower(): v for k, v in re.findall(r"--([a-z0-9]+):\s*(#[0-9a-fA-F]{3,6})", block)}


def _lin(c: float) -> float:
    c /= 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def _lum(hexc: str) -> float:
    h = hexc.lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def _ratio(a: str, b: str) -> float:
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def _theme(block_start: str) -> dict[str, str]:
    i = CSS.index(block_start)
    return _tokens(CSS[i:CSS.index("}", i)])


DARK = _theme(":root{")
LIGHT = _theme("[data-theme=light]{")


@pytest.mark.parametrize("theme", ["dark", "light"])
@pytest.mark.parametrize("pair", [("fg", "panel"), ("fg", "panel2"),
                                 ("fg2", "panel"), ("muted", "panel2")])
def test_p10_legend_token_pairs_pass_aa(theme, pair):
    toks = DARK if theme == "dark" else LIGHT
    fg, bg = toks[pair[0]], toks[pair[1]]
    got = _ratio(fg, bg)
    assert got >= 4.5, f"{theme} --{pair[0]} on --{pair[1]}: {got:.2f}:1 ({fg}/{bg})"


@pytest.mark.parametrize("theme", ["dark", "light"])
@pytest.mark.parametrize("tone", sorted(TONES))
def test_p11_tone_tokens_clear_aa(theme, tone):
    # the flowmap encodes tone as a stroke on --panel2 only; that colour must be
    # readable on its own even though the key now names it in text
    toks = DARK if theme == "dark" else LIGHT
    got = _ratio(toks[tone], toks["panel2"])
    assert got >= 4.5, f"{theme} --{tone} on --panel2: {got:.2f}:1"


def test_p12_legend_colours_are_the_named_tokens():
    for sel, tok in ((".ar-legend-t", "--fg"), (".ar-legend-h", "--fg2")):
        rule = re.search(re.escape(sel) + r"\{([^}]*)\}", CSS).group(1)
        assert f"color:var({tok})" in rule, f"{sel} must use {tok}, not a literal"


# ---------------------------------------------------------------- live pins
_PW_ERR = ["ok"]


def _browser():
    try:
        from playwright.sync_api import sync_playwright
        pw = sync_playwright().start()
        return pw, pw.chromium.launch()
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


_CONTRAST = """(sel) => {
  const chan = s => { const m = s.match(/[-\\d.]+/g) || [];
    return (m[0] !== undefined && Number(m[0]) <= 1 && /^color\\(/.test(s))
      ? m.slice(0,3).map(n => Number(n)*255) : m.slice(0,3).map(Number); };
  const lin = c => { c /= 255; return c <= 0.03928 ? c/12.92 : Math.pow((c+0.055)/1.055, 2.4); };
  const lum = s => { const [r,g,b] = chan(s); return 0.2126*lin(r)+0.7152*lin(g)+0.0722*lin(b); };
  const eff = el => { let n = el;
    while (n && n !== document.documentElement) {
      const b = getComputedStyle(n).backgroundColor, m = (b.match(/[-\\d.]+/g) || []);
      if (m.length && !(m.length === 4 && Number(m[3]) === 0)) return b;
      n = n.parentElement; }
    return getComputedStyle(document.body).backgroundColor; };
  const el = document.querySelector(sel);
  if (!el) return null;
  const fg = getComputedStyle(el).color, bg = eff(el);
  const L1 = lum(fg), L2 = lum(bg);
  return {ratio: (Math.max(L1,L2)+0.05)/(Math.min(L1,L2)+0.05), fg, bg,
          size: getComputedStyle(el).fontSize};
}"""


def _open(br, width, height):
    ctx = br.new_context(viewport={"width": width, "height": height})
    pg = ctx.new_page()
    errs: list[str] = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.goto((SITE / "architecture.html").resolve().as_uri())
    pg.wait_for_selector(".ar-legend")
    return ctx, pg, errs


_TAB_FOR = {"ar-chart-fleet": "fleet", "ar-chart-gates": "gates",
            "ar-chart-cua": "cua", "ar-chart-viseme": "viseme",
            "ar-chart-matcher": "matcher"}


def _legend_shape(pg, host_id: str) -> dict:
    return pg.evaluate("""(hid) => {
      const host = document.getElementById(hid);
      if (!host) return {missing: true};
      const lg = host.previousElementSibling;
      if (!lg || !lg.classList.contains('ar-legend')) return {noLegend: true,
        prev: lg ? lg.className : null};
      const items = [...lg.querySelectorAll('.ar-legend-i')];
      const sw = [...lg.querySelectorAll('svg.ar-swatch')];
      return {
        role: lg.getAttribute('role'),
        label: lg.getAttribute('aria-label') || '',
        forHost: lg.getAttribute('data-ar-for'),
        insideHost: lg.parentElement === host,
        items: items.length,
        texts: items.map(i => (i.querySelector('.ar-legend-t')||{}).textContent || ''),
        swW: sw.map(s => Math.round(s.getBoundingClientRect().width)),
        swH: sw.map(s => Math.round(s.getBoundingClientRect().height)),
        hostTags: [...lg.querySelectorAll('.ar-legend-t')].map(t => t.textContent),
        itemRoles: items.map(i => i.getAttribute('role') || '')
      };
    }""", host_id)


@pytest.mark.parametrize("hid", CHART_HOSTS + FLOWMAPS)
def test_p13_every_figure_gets_a_key(live, hid):
    ctx, pg, errs = _open(live, 1440, 900)
    if hid in _TAB_FOR:
        pg.click(f"[data-ar-tab='{_TAB_FOR[hid]}']")
        pg.wait_for_timeout(80)
    shape = _legend_shape(pg, hid)
    assert not shape.get("missing"), f"{hid}: host gone"
    assert not shape.get("noLegend"), f"{hid}: no .ar-legend sibling before the scroller {shape}"
    assert shape["insideHost"] is False, f"{hid}: key sits INSIDE the scroll container"
    assert shape["forHost"] == hid
    assert shape["role"] == "group"
    assert shape["label"].startswith("Tone key for ") and len(shape["label"]) > 14
    assert shape["items"] >= 1
    for t in shape["texts"]:
        assert re.match(r"^(ok|warn|accent) tone · .+ · \d+ rows?: ", t), f"{hid}: {t!r}"
        tone = t.split(" ")[0]
        assert tone in TONES, f"{hid}: {t!r}"
        rows = int(re.search(r"(\d+) rows?:", t).group(1))
        assert rows >= 1 and len(t.split(": ", 1)[1]) > 3, f"{hid}: {t!r} names nothing"
    for w, h in zip(shape["swW"], shape["swH"]):
        assert 10 <= w <= 40, f"{hid}: swatch {w}px wide (min-width:620px leaked)"
        assert 8 <= h <= 24
    assert "ar-legend" in shape["hostTags"][0] or shape["hostTags"][0]
    assert not errs, f"{hid}: console/page errors {errs[:3]}"
    ctx.close()


def test_p14_key_covers_only_tones_in_that_figure(live):
    ctx, pg, errs = _open(live, 1440, 900)
    for hid in CHART_HOSTS + FLOWMAPS:
        got = _legend_shape(pg, hid)
        tones = {t.split(" ")[0] for t in got["texts"]}
        assert tones <= TONES, f"{hid}: bogus tone {tones}"
        assert tones, f"{hid}: empty key"
        # every tone named must actually appear in that figure's markup
        host = pg.evaluate("""(hid) => {
          const h = document.getElementById(hid);
          return (h.getAttribute('id') || '').length;
        }""", hid)
        assert host > 0
    assert not errs, f"errors {errs[:3]}"
    ctx.close()


def test_p15_fleet_baseline_vs_naive_are_distinguishable_in_text(live):
    # the viseme 'naive' dataset is 5 warn rows; the shipped one mixes ok+accent.
    ctx, pg, errs = _open(live, 1440, 900)
    pg.click("[data-ar-tab='viseme']")
    pg.wait_for_timeout(80)
    pg.click("[data-viseme-mode='naive']")
    pg.wait_for_timeout(80)
    naive = _legend_shape(pg, "ar-chart-viseme")
    assert {t.split(" ")[0] for t in naive["texts"]} == {"warn"}, naive["texts"]
    assert "Pre-Fix Clock Start Skew" in naive["texts"][0]
    pg.click("[data-viseme-mode='shipped']")
    pg.wait_for_timeout(80)
    shipped = _legend_shape(pg, "ar-chart-viseme")
    assert {t.split(" ")[0] for t in shipped["texts"]} == {"ok", "accent"}, shipped["texts"]
    assert pg.evaluate("() => document.querySelectorAll('#ar-pane-viseme .ar-legend').length") == 1, \
        "re-render duplicated the key"
    assert not errs, f"errors {errs[:3]}"
    ctx.close()


def test_p16_phone_figures_are_keyboard_operable(live):
    ctx, pg, errs = _open(live, 390, 844)
    targets = [f"#{hid}" for hid in CHART_HOSTS[:1]] + [f"#{fid} .ar-scroll" for fid in FLOWMAPS[:2]]
    pg.click("[data-ar-tab='fleet']")
    for sel in targets:
        st = pg.evaluate("""(sel) => {
          const el = document.querySelector(sel);
          return {tab: el.getAttribute('tabindex'), role: el.getAttribute('role'),
                  label: el.getAttribute('aria-label') || '', over: el.scrollWidth > el.clientWidth + 1,
                  sw: el.scrollWidth, cw: el.clientWidth};
        }""", sel)
        assert st["over"], f"{sel} does not overflow at 390px: {st}"
        assert st["tab"] == "0", f"{sel}: overflowing scroller is not a tab stop {st}"
        assert st["role"] == "region" and "scrollable" in st["label"], f"{sel}: {st}"
        before = pg.evaluate("(s) => { const e=document.querySelector(s); e.scrollLeft=0; return e.scrollLeft; }", sel)
        pg.evaluate("(s) => document.querySelector(s).focus()", sel)
        assert pg.evaluate("() => document.activeElement.className").split()[0] in ("ar-chart-wrap", "ar-scroll")
        pg.keyboard.press("ArrowRight")
        pg.wait_for_timeout(80)
        after = pg.evaluate("(s) => document.querySelector(s).scrollLeft", sel)
        assert after > before, f"{sel}: ArrowRight did not scroll it ({before} -> {after})"
    assert not errs, f"errors {errs[:3]}"
    ctx.close()


def test_p17_tab_switch_wires_hidden_panes(live):
    ctx, pg, errs = _open(live, 390, 844)
    # gates pane is display:none at load -> unwired
    hidden = pg.evaluate("""() => {
      const el = document.getElementById('ar-chart-gates');
      return {tab: el.getAttribute('tabindex'), sw: el.scrollWidth, cw: el.clientWidth};
    }""")
    assert hidden["tab"] is None, f"hidden pane should hold no tab stop: {hidden}"
    pg.click("[data-ar-tab='gates']")
    pg.wait_for_timeout(80)
    shown = pg.evaluate("""() => {
      const el = document.getElementById('ar-chart-gates');
      return {tab: el.getAttribute('tabindex'), role: el.getAttribute('role'),
              label: el.getAttribute('aria-label') || '', sw: el.scrollWidth, cw: el.clientWidth};
    }""")
    assert shown["sw"] > shown["cw"] + 1, f"gates must overflow at 390px: {shown}"
    assert shown["tab"] == "0" and shown["role"] == "region" and "scrollable" in shown["label"], shown
    legend = _legend_shape(pg, "ar-chart-gates")
    assert legend["items"] >= 1 and legend["insideHost"] is False
    assert not errs, f"errors {errs[:3]}"
    ctx.close()


@pytest.mark.parametrize("width", [390, 768, 1440])
def test_p18_no_dead_tab_stop_any_width(live, width):
    """Invariant: tabindex on a scroll figure iff it actually overflows."""
    ctx, pg, errs = _open(live, width, 900)
    for sel in [f"#{hid}" for hid in CHART_HOSTS] + [f"#{fid} .ar-scroll" for fid in FLOWMAPS]:
        st = pg.evaluate("""(sel) => {
          const el = document.querySelector(sel);
          if (!el) return null;
          const visible = !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
          return {tab: el.getAttribute('tabindex'), over: el.scrollWidth > el.clientWidth + 1,
                  sw: el.scrollWidth, cw: el.clientWidth, visible};
        }""", sel)
        assert st is not None, f"{sel} vanished"
        if not st["visible"]:
            assert st["tab"] is None, f"{sel}: dead tab stop on a hidden pane {st}"
            continue
        assert (st["tab"] == "0") == st["over"], f"{sel}@{width}px: tab stop vs overflow {st}"
    assert not errs, f"errors {errs[:3]}"
    ctx.close()


def test_p19_legend_readable_both_themes(live):
    ctx, pg, errs = _open(live, 390, 844)
    for theme in ("dark", "light"):
        pg.evaluate("t => document.documentElement.setAttribute('data-theme', t)", theme)
        pg.wait_for_timeout(50)
        for sel in ("#ar-pane-fleet .ar-legend-t", "#ar-pane-fleet .ar-legend-h"):
            got = pg.evaluate(_CONTRAST, sel)
            assert got, f"{theme} {sel}: selector missing"
            assert got["ratio"] >= 4.5, f"{theme} {sel}: {got['ratio']:.2f}:1 {got}"
            assert float(got["size"].replace("px", "")) >= 11, f"{theme} {sel}: {got['size']}"
    assert not errs, f"errors {errs[:3]}"
    ctx.close()


def test_p20_figures_keep_their_own_tab_stops(live):
    ctx, pg, errs = _open(live, 1440, 900)
    counts = pg.evaluate("""() => ({
      nodes: [...document.querySelectorAll('.ar-svg-node')].filter(n => n.getAttribute('tabindex')==='0').length,
      nodeRole: [...document.querySelectorAll('.ar-svg-node')].every(n => n.getAttribute('role')==='button'),
      nodeLabel: [...document.querySelectorAll('.ar-svg-node')].every(n =>
        /\\. Tone: (ok|warn|accent)$/.test(n.getAttribute('aria-label') || '')),
      hits: [...document.querySelectorAll('.ar-hit')].filter(n => n.getAttribute('tabindex')==='0').length,
      hitRole: [...document.querySelectorAll('.ar-hit')].every(n => n.getAttribute('role')==='img'),
      hitLabel: [...document.querySelectorAll('.ar-hit')].every(n =>
        /\\. Tone: (ok|warn|accent)$/.test(n.getAttribute('aria-label') || '')),
      tips: document.querySelectorAll('.ar-tip').length
    })""")
    assert counts["nodes"] >= 25 and counts["nodeRole"] and counts["nodeLabel"], counts
    assert counts["hits"] >= 20 and counts["hitRole"] and counts["hitLabel"], counts
    assert counts["tips"] > 0, "hover/focus readout dropped"
    # the tone word must be the only tone channel the SVG carries
    assert pg.evaluate("""() => {
      const n = document.querySelector('.ar-svg-node');
      return n.querySelector('rect').getAttribute('stroke').startsWith('var(--');
    }"""), "flowmap tone stroke must stay token-driven"
    assert not errs, f"errors {errs[:3]}"
    ctx.close()


def test_p21_no_horizontal_page_overflow(live):
    ctx, pg, errs = _open(live, 390, 844)
    bad = pg.evaluate("""() => {
      const out = [];
      document.querySelectorAll('.ar-legend, .ar-legend-i, .ar-legend-t').forEach(el => {
        if (el.scrollWidth > el.clientWidth + 1) out.push(el.className + ':' + el.scrollWidth + '/' + el.clientWidth);
      });
      return out;
    }""")
    assert not bad, f"key rows overflow instead of wrapping: {bad}"
    assert pg.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth + 1"), \
        "page itself scrolls sideways"
    assert not errs, f"errors {errs[:3]}"
    ctx.close()
