"""Wave 460 — the W439 gate's named-wrapper blind spot, closed.

Phase A of check_tw_affordance_media_safe.py skipped every page whose class
attributes carry no bare `tw` token — precisely the case-study lab pattern
(check_all_tables_scroll.py law): tables scroll inside a NAMED wrapper
(`.cst-table-wrap`, `.atl-table-scroll`, …) with `overflow-x:auto` and NO
affordance. case-study-taxonomy-lab sat silent for 53 waves. Fix: taxonomy's
own sheet now carries the canonical W404 scrolling-shadows pair
(https://lea.verou.me/blog/2012/04/background-attachment-local/, cue law per
https://www.nngroup.com/articles/mobile-tables) on `.cst-table-wrap` itself —
covers pinned `local`, shadows pinned `scroll` — while keeping `overflow-x:auto`
so the W407 scroll-law pin still passes: one scroll path, now visible.

The remaining 20 named scrollers are real debt, not imaginary: they enter
site/tw-affordance-debt.json so the gate PASSES with the debt on record, and
--strict-debt fails on every entry for burn-down. This test pins all of it:
taxonomy cued, gate green, ledger complete, blind spot actually blind pre-fix.
"""
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_tw_affordance_media_safe as gate  # noqa: E402

SITE = ROOT / "site"
LEDGER = SITE / "tw-affordance-debt.json"

TAXONOMY = "case-study-taxonomy-lab"
WRAP = ".cst-table-wrap"


def _combined_css(page_slug: str) -> str:
    p = SITE / f"{page_slug}.html"
    text = p.read_text(encoding="utf-8")
    css = "\n".join(m.group(1) for m in
                    re.finditer(r"<style[^>]*>([\s\S]*?)</style>", text, re.I))
    for href in re.findall(r'<link[^>]+href="([^"]+\.css)"', text):
        if href.startswith(("http://", "https://", "//")):
            continue
        f = (p.parent / href).resolve()
        if f.is_file():
            css += "\n" + f.read_text(encoding="utf-8")
    return css


def _wrapper_bodies(text: str) -> str:
    """Every top-level `.cst-table-wrap` rule body, joined: the W407 overflow
    block and the W460 cue block are separate sibling rules."""
    return "\n".join(
        b for sel, b in gate.split_rules(text)
        if any(re.fullmatch(re.escape(WRAP), re.sub(r"\s+", "", x))
               for x in sel.split(",")))


def test_taxonomy_wrapper_rule_carries_the_local_scroll_pair():
    body = _wrapper_bodies(_combined_css(TAXONOMY))
    assert body, "taxonomy .cst-table-wrap top-level rule vanished"
    assert gate.PAIR_RE.search(body), \
        "W460 cue pair (no-repeat local + no-repeat scroll) lost from .cst-table-wrap"


def test_taxonomy_wrapper_keeps_the_w407_scroll_law():
    # test_mobile_scroll_and_exec_bluf_w407.py pins overflow-x:auto + contain +
    # thin scrollbar on .cst-table-wrap — the cue layer MUST NOT replace them.
    body = _wrapper_bodies(_combined_css(TAXONOMY))
    assert re.search(r"overflow-x\s*:\s*auto", body), "overflow-x:auto gone"


def test_gate_resolver_sees_the_taxonomy_cue():
    state, note = gate.resolve_named(gate.css_sources(SITE / f"{TAXONOMY}.html"), WRAP)
    assert state is True, (state, note)


def test_taxonomy_page_passes_phase_b():
    p = SITE / f"{TAXONOMY}.html"
    html = p.read_text(encoding="utf-8")
    assert not gate.has_tw_class(html), "taxonomy went bare-.tw; Phase A no longer skips it for a reason"
    assert gate.page_can_render_table(p, html), "JS table factory detection broke"
    assert gate.silent_named_wrappers(p, html, gate.css_sources(p)) == []


def test_blind_spot_reproduces_without_the_cue():
    """Strip the W460 cue rule from a copy — Phase B MUST flag the page."""
    with tempfile.TemporaryDirectory() as td:
        d = Path(td) / "site"
        d.mkdir()
        html = (SITE / f"{TAXONOMY}.html").read_text(encoding="utf-8")
        names = ([f"{TAXONOMY}.html"]
                 + re.findall(r'<link[^>]+href="([^"]+\.css)"', html)
                 + re.findall(r'<script src="([^"]+\.js)"', html))
        for name in names:
            shutil.copy2(SITE / name, d / name)
        css = d / f"{TAXONOMY}.css"
        text = css.read_text(encoding="utf-8")
        stripped = re.sub(re.escape(WRAP) + r"\s*\{[^{}]*no-repeat local[^{}]*\}",
                          "", text, count=1)
        assert stripped != text, "could not strip the cue for the negative control"
        css.write_text(stripped, encoding="utf-8")
        p = d / f"{TAXONOMY}.html"
        assert gate.silent_named_wrappers(p, p.read_text(encoding="utf-8"),
                                          gate.css_sources(p)) == [WRAP]


def test_ledger_lists_only_gate_blind_pages():
    data = json.loads(LEDGER.read_text(encoding="utf-8"))
    pages = [e["page"] for e in data["pages"]]
    assert pages and pages == sorted(pages)
    assert f"{TAXONOMY}.html" not in pages, "fixed page still in the ledger"
    for e in data["pages"]:
        p = SITE / e["page"]
        html = p.read_text(encoding="utf-8")
        assert not gate.has_tw_class(html), f"{e['page']} is bare-.tw; Phase A owns it"
        silent = gate.silent_named_wrappers(p, html, gate.css_sources(p))
        assert silent, f"{e['page']} no longer silent — delete its ledger entry"
        assert set(e["wrappers"]) == set(silent), (e["page"], e["wrappers"], silent)


def test_gate_green_and_strict_debt_red():
    assert gate.main(["--root", str(SITE)]) == 0
    assert gate.main(["--root", str(SITE), "--strict-debt"]) == 1


def test_unledged_silent_page_fails_the_gate(tmp_path, capsys):
    (tmp_path / "x.html").write_text(
        '<link rel="stylesheet" href="x.css"><script src="x.js"></script>'
        '<div class="zzz-table-wrap"><table><tr><td>a</td></tr></table></div>',
        encoding="utf-8")
    (tmp_path / "x.css").write_text(
        ".zzz-table-wrap{overflow-x:auto;max-width:100%}", encoding="utf-8")
    (tmp_path / "x.js").write_text(
        "document.querySelector('.zzz-table-wrap').innerHTML="
        "'<table><tr><td>b</td></tr></table>';", encoding="utf-8")
    assert gate.main(["--root", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "named table scroller(s) with NO cue" in out
    assert ".zzz-table-wrap" in out
