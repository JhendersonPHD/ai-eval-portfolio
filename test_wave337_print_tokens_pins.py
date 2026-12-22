#!/usr/bin/env python3
"""test_wave337_print_tokens_pins.py — W337 (Wave 157) pins for the print-CSS
tokenization: the W334 recruiter-PDF block used to re-type four literal hex
colours (#334155, #0f5132, #111, #94a3b8) at every use site. They are now
dedicated light-surface --print-* custom properties defined inside the
@media print theme-override block of site/style.css, byte-identical values.

Strict L2/L3 air-gap: tmp_path fixtures + subprocess CLI + one unique
importlib load of the auditor, no network. Two live ties at the end (the
real audit stays at 0 violations; a real browser resolves the tokens to the
exact rgb() values the literals carried).

Laws pinned:
  L1  the four --print-* tokens are defined exactly once, inside @media
      print scope, with the expected values; the W334 block carries NO
      literal ink/line hex any more; every var(--print-*) usage resolves to
      a known token; token values are byte-identical to the literals they
      replaced (contrast re-derived, not assumed); the stale "all colours
      are literal on purpose" docstring is gone.
  L2  air-gap fixture: tokens + var() usages resolve, an undefined var is
      disclosed not fatal, and the W262 auditor's own merged print scope
      sees the token block.
  L3  live tie: the audit stays at 0 violations / 6 pages with a print
      block, and computed print styles equal the rgb() of the replaced
      literals on all six case-study pages.
"""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
CS = SITE / "case-studies"
STYLE = SITE / "style.css"
CLI = REPO / "scripts" / "check_print_css.py"

CSS_MARKER = "W334 (Wave 154)"
NEXT_MARKER = "W330 case-study breadcrumb + prev/next pager (Wave 150)"
TOKEN_MARKER = "W337 (Wave 157)"

# token name (without the --print- prefix) -> value, and the literals each
# one replaced. #111 and #111111 are the same colour; the token uses the
# canonical 6-digit form that the print override block already uses for
# --fg.
EXPECTED = {
    "ink": "#111111",        # replaced `color:#111`
    "ink-soft": "#334155",   # replaced ve-kicker `#334155`
    "accent": "#0f5132",     # replaced ve-cta `#0f5132`
    "line": "#94a3b8",       # replaced chip border `#94a3b8`
}
REPLACED_LITERALS = {"#111111", "#334155", "#0f5132", "#94a3b8"}

TOKEN_DECL_RE = re.compile(r"--print-([a-z][a-z0-9-]*)\s*:\s*(#[0-9a-fA-F]{3,6})\s*;")
VAR_USAGE_RE = re.compile(r"var\(\s*--print-([a-z-]+?)\s*(?:,[^)]*)?\)")
# The four replaced colours in either shorthand; #fff (paper) and #475569
# (the ::after URL grey) are deliberately NOT tokenized this wave.
LITERAL_HEX_RE = re.compile(r"#(?:111111|111|334155|0f5132|94a3b8)\b", re.I)

MIN_CONTRAST = 4.5  # SC 1.4.3 AA, same floor the W334 suite enforces.


def _strip_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def _style() -> str:
    return STYLE.read_text(encoding="utf-8")


def _pages() -> list[Path]:
    pages = sorted(CS.glob("*.html"))
    assert len(pages) == 6, len(pages)
    return pages


def _w334_block() -> str:
    """The W334 comment + print block, extent derived from the markers
    (same law as the W334 suite: the block must precede the W330 marker)."""
    css = _style()
    at = css.index(CSS_MARKER)
    assert NEXT_MARKER in css[at:], (
        "the W334 block must precede the W330 marker")
    start = css.rindex("/*", 0, at)
    return css[start:css.index(NEXT_MARKER, at)]


def _lum(h: str) -> float:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    vals = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
           for v in vals]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _ratio(fg: str, bg: str = "#ffffff") -> float:
    a, b = _lum(fg), _lum(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


def _inside_print_scope(css: str, needle: str) -> bool:
    """True when `needle` sits inside an @media print { ... } block
    (comment-stripped brace depth >= 1 after the last print opener)."""
    stripped = _strip_comments(css)
    for m in re.finditer(re.escape(needle), stripped):
        pos = m.start()
        opener = stripped.rindex("@media print{", 0, pos)
        window = stripped[opener:pos]
        if window.count("{") - window.count("}") >= 1:
            return True
    return False


# ------------------------------------------------------------------- L1 laws
def test_print_tokens_defined_exactly_once_inside_print_scope():
    css = _style()
    stripped = _strip_comments(css)
    found: dict[str, list[str]] = {}
    for name, value in TOKEN_DECL_RE.findall(stripped):
        found.setdefault(name, []).append(value.lower())
    assert {k for k in found} == set(EXPECTED), (
        f"--print-* definitions drifted: {sorted(found)}")
    for name, values in found.items():
        assert len(values) == 1, f"--print-{name} defined {len(values)}x"
        assert values[0] == EXPECTED[name].lower(), (name, values)
        assert _inside_print_scope(css, f"--print-{name}:"), (
            f"--print-{name} must live inside @media print scope; a bare "
            ":root definition would leak the paper contract onto screen")


def test_w334_block_is_free_of_literal_ink_hex():
    block = _strip_comments(_w334_block())
    assert not LITERAL_HEX_RE.search(block), (
        f"W334 block still carries literal print hex: "
        f"{LITERAL_HEX_RE.findall(block)}")


def test_every_var_usage_resolves_to_a_known_token():
    block = _strip_comments(_w334_block())
    used = VAR_USAGE_RE.findall(block)
    assert used, "the W334 block must consume the --print-* tokens"
    unknown = sorted(set(used) - set(EXPECTED))
    assert not unknown, f"var(--print-*) names with no definition: {unknown}"
    counts: dict[str, int] = {}
    for name in used:
        counts[name] = counts.get(name, 0) + 1
    assert counts.get("ink-soft", 0) >= 1, counts
    assert counts.get("accent", 0) >= 2, counts   # ve-cta colour + border
    assert counts.get("line", 0) >= 1, counts
    assert counts.get("ink", 0) >= 2, counts      # chip ink x2


def test_token_values_are_byte_identical_to_the_literals_they_replaced():
    assert {v.lower() for v in EXPECTED.values()} == REPLACED_LITERALS
    # Contrast re-derived from the token values, not assumed: the three ink
    # tokens keep the W334 SC 1.4.3 wins (kicker 1.74:1 -> >=4.5, CTA
    # 1.69:1 -> >=4.5 on white paper).
    for name in ("ink", "ink-soft", "accent"):
        r = _ratio(EXPECTED[name])
        assert r >= MIN_CONTRAST, f"--print-{name}: {r:.2f}:1 < {MIN_CONTRAST}"
    # The border token is decorative (SC 1.4.11 non-text 3:1 is exempted by
    # the W334 suite's retained measurement); pin its neighbourhood so a
    # future value swap cannot silently darken/lighten it.
    r_line = _ratio(EXPECTED["line"])
    assert 2.4 < r_line < 2.7, f"--print-line drifted: {r_line:.2f}:1"


def test_stale_literal_docstring_is_gone():
    css = _style()
    assert "All colours are literal on purpose" not in css, (
        "the W334 docstring still claims literal colours after W337")
    assert TOKEN_MARKER in css, "the token block must name its wave"
    assert "Colours are NOT literals since W337" in _w334_block()


# ------------------------------------------------------------- L2 air-gap
def _fixture(tmp_path: Path, name: str, html: str,
             sheets: dict | None = None) -> Path:
    site = tmp_path / "site"
    cs = site / "case-studies"
    cs.mkdir(parents=True)
    (cs / name).write_text(html, encoding="utf-8")
    for rel, css in (sheets or {}).items():
        target = site / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(css, encoding="utf-8")
    return site


FIXTURE_PAGE = """<!doctype html><html><head>
<link rel="stylesheet" href="../style.css">
</head><body><nav class="nav">n</nav>
<div class="card"><span class="ve-kicker">k</span>
<span class="ghost">g</span></div></body></html>"""

FIXTURE_SHEET = """
.nav { color: #333; }
@media print {
  :root,[data-theme=dark],[data-theme=light]{
    --print-ink:#111111;--print-ink-soft:#334155;
    --print-accent:#0f5132;--print-line:#94a3b8;
  }
  .card { break-inside: avoid; page-break-inside: avoid; }
  .nav { display: none; }
  .ve-kicker { color: var(--print-ink-soft) !important; }
}
@media print {
  .ghost { color: var(--print-missing) !important; }
}
@page { size: letter; margin: 8mm 10mm; }
"""


def _run(site: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(CLI), "--site", str(site), *extra],
        capture_output=True, text=True, timeout=30,
    )


def _load_auditor():
    """Unique importlib spec — never bind sys.path (repo convention)."""
    spec = importlib.util.spec_from_file_location("cpc_w337", CLI)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_fixture_tokens_resolve_and_undefined_var_is_disclosed():
    stripped = _strip_comments(FIXTURE_SHEET)
    defs = dict(TOKEN_DECL_RE.findall(stripped))
    assert defs == {k: v.lower() for k, v in EXPECTED.items()}
    used = set(VAR_USAGE_RE.findall(stripped))
    assert used == {"ink-soft", "missing"}, used
    unresolved = sorted(used - set(defs))
    assert unresolved == ["missing"], (
        "an undefined --print-* var must be enumerable, never fatal")
    resolved = {n: defs[n] for n in used & set(defs)}
    assert resolved == {"ink-soft": "#334155"}, resolved


def test_fixture_audits_clean_and_auditor_scope_sees_the_tokens(tmp_path):
    site = _fixture(tmp_path, "tok.html", FIXTURE_PAGE,
                    {"style.css": FIXTURE_SHEET})
    r = _run(site, "--json")
    assert r.returncode == 0, r.stderr
    rep = json.loads(r.stdout)
    assert rep["violations"] == [], rep["violations"]
    assert rep["pages_with_print_block"] == 1
    assert rep["pages_with_sheets_parsed"] == 1
    cpc = _load_auditor()
    merged = cpc._extract_media_print_block([FIXTURE_SHEET])
    assert "--print-ink:#111111" in merged, (
        "the auditor's merged print scope must contain the token block")
    assert "var(--print-ink-soft)" in merged


# ------------------------------------------------------------- L3 live ties
def test_live_audit_stays_at_zero_violations():
    r = _run(SITE, "--json")
    assert r.returncode == 0, r.stderr
    rep = json.loads(r.stdout)
    assert rep["violations"] == [], rep["violations"]
    assert rep["pages_with_print_block"] == 6
    assert rep["pages_with_sheets_parsed"] == 6


def test_computed_print_colors_equal_the_replaced_literals():
    """The whole point of the tokenization: the browser must resolve
    var(--print-*) to the EXACT rgb() the literals carried, on all six
    pages, under print media emulation."""
    from playwright.sync_api import sync_playwright

    want = {
        "kicker": "rgb(51, 65, 85)",      # #334155
        "cta": "rgb(15, 81, 50)",         # #0f5132
        "ctaBorder": "rgb(15, 81, 50)",   # #0f5132
        "chipBorder": "rgb(148, 163, 184)",  # #94a3b8
        "chipColor": "rgb(17, 17, 17)",   # #111111
    }
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for page in _pages():
            pg = browser.new_context(
                viewport={"width": 794, "height": 1123}).new_page()
            pg.goto(page.as_uri())
            pg.wait_for_load_state("load")
            pg.wait_for_timeout(400)
            pg.emulate_media(media="print")
            pg.wait_for_timeout(150)
            r = pg.evaluate(
                """() => {
                  const g = (el) => el ? getComputedStyle(el) : null;
                  const k = g(document.querySelector(
                    '.video-explainer .ve-kicker'));
                  const c = g(document.querySelector(
                    '.video-explainer .ve-cta'));
                  const ch = g(document.querySelector(
                    '.cs24-chip,.cs24-verdict,.kv-verdict,.av-verdict'));
                  return {
                    kicker: k && k.color,
                    cta: c && c.color,
                    ctaBorder: c && c.borderTopColor,
                    chipBorder: ch && ch.borderTopColor,
                    chipColor: ch && ch.color,
                  };
                }""")
            pg.context.close()
            assert r["kicker"] == want["kicker"], (page.name, r)
            assert r["cta"] == want["cta"], (page.name, r)
            assert r["ctaBorder"] == want["ctaBorder"], (page.name, r)
            if r["chipBorder"] is not None:
                assert r["chipBorder"] == want["chipBorder"], (page.name, r)
                assert r["chipColor"] == want["chipColor"], (page.name, r)
        browser.close()
