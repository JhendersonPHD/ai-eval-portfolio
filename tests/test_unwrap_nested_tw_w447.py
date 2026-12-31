"""Wave 447 (mm2) — pins for tools/unwrap_nested_tw_w447.py + live site state.

The tool flattens doubled `.tw` scroll wrappers: for every nested `.tw` pair it
picks ONE survivor (rank: specific aria-label > generic label > role=region >
extra classes > inline style; tie broken toward the tight wrapper when the
outer one carries sibling content), deletes the loser's open/close tags as pure
byte edits, and gives a bare survivor `role=region` + a derived aria-label
(caption > table id > generic). Hooked attributes (id/data-*/on*) are never
dropped: a wrapper one script references survives, and a pair where BOTH are
hooked is skipped rather than guessed.

Parser law (from a real crash): the tolerance MUST mirror html.parser/the DOM —
a stray `</div>` is ignored, a `<div>` never closed ends at EOF with cs=None.
The site shipped 18 pages with exactly those defects; an earlier stack-less
version crashed mid-run and left 3 partial files behind.

tmp_path fixtures write only into tmp_path; the live-site pins only read.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "unwrap_nested_tw_w447.py"
SITE = ROOT / "site"

spec = importlib.util.spec_from_file_location("unwrap_nested_tw_w447", TOOL)
assert spec is not None and spec.loader is not None
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def _unwrapped(decisions):
    return [d for d in decisions if d["action"] == "unwrap"]


# ------------------------------------------------------------- parser law

def test_stray_close_tag_is_ignored_like_the_dom():
    text = "</div><div class='tw'><div class='tw'>T</div></div>"
    assert mod.count_nested(text) == 1
    new, dec = mod.plan(text, label_bare=False)
    assert len(_unwrapped(dec)) == 1
    assert "</div></div>" not in new and mod.count_nested(new) == 0


def test_unclosed_div_ends_at_eof_and_closes_implicitly():
    """The 18 real pages that never close a wrapper: no close tag is invented,
    only its absence tolerated — the surviving inner keeps its own </div>."""
    text = "<div class='tw'><div class='tw'>T</div>"
    spans = [s for s in mod.div_spans(text) if s["tw"]]
    outer = min(spans, key=lambda s: s["os"])
    assert outer["cs"] is None and outer["ce"] == len(text)
    new, dec = mod.plan(text, label_bare=False)
    (d,) = _unwrapped(dec)
    assert len(d["edits"]) == 1          # open tag only — nothing to close
    assert mod.count_nested(new) == 0
    assert new.count("</div>") == 1       # the survivor's real close


def test_mask_opaque_blanks_script_interiors_same_length():
    text = ("<script>if(a<b){x='</div>'}</script><div class='tw'>t"
            "</div><!-- </div> --><style>.tw{color:red}</style>")
    m = mod.mask_opaque(text)
    assert len(m) == len(text)
    assert m.count("<div") == 1            # real tag survives the mask
    assert m.count("</div>") == 1


# ------------------------------------------------------------ survivor rank

def test_outer_bare_yields_to_rich_inner():
    text = ("<div class='tw'><div class='tw' role='region' "
            "aria-label='Scroll the matrix'>TABLE</div></div>")
    new, dec = mod.plan(text, label_bare=False)
    (d,) = _unwrapped(dec)
    assert d["reason"] == "inner outranks outer"
    assert "aria-label='Scroll the matrix'" in new
    assert new.count("class='tw'") == 1 and mod.count_nested(new) == 0


def test_outer_labelled_survivor_keeps_inner_dropped():
    text = ("<div class='tw' role='region' aria-label='Ledger'>"
            "<div class='tw'>TABLE</div></div>")
    new, dec = mod.plan(text, label_bare=False)
    (d,) = _unwrapped(dec)
    assert d["reason"] == "outer carries the label/role/CSS"
    assert "aria-label='Ledger'" in new and mod.count_nested(new) == 0


def test_tie_keeps_tight_port_when_outer_holds_sibling_content():
    text = ("<div class='tw'>Intro note<p>x</p>"
            "<div class='tw'>TABLE</div></div>")
    new, dec = mod.plan(text, label_bare=False)
    (d,) = _unwrapped(dec)
    assert d["reason"] == "tie: outer holds sibling content"
    assert "Intro note" in new and new.count("class='tw'") == 1
    assert mod.count_nested(new) == 0     # the table is still inside a .tw


def test_tie_identical_wrappers_collapse_to_outer():
    text = "<div class='tw'><div class='tw'>TABLE</div></div>"
    new, dec = mod.plan(text, label_bare=False)
    (d,) = _unwrapped(dec)
    assert d["reason"] == "tie: wrappers identical"
    assert new == "<div class='tw'>TABLE</div>"


def test_triple_nesting_flattens_in_one_pass():
    text = ("<div class='tw'><div class='tw'>"
            "<div class='tw' role='region' aria-label='Deep'>T</div>"
            "</div></div>")
    new, dec = mod.plan(text, label_bare=False)
    assert len(_unwrapped(dec)) == 2
    assert new.count("class='tw'") == 1 and "aria-label='Deep'" in new
    assert mod.count_nested(new) == 0


# ------------------------------------------------------------- hook safety

def test_pair_where_both_wrappers_are_hooked_is_skipped():
    """Deleting a div an id-selector targets breaks JS/css silently — refuse."""
    text = ("<div class='tw' id='pin-a'><div class='tw' data-obs='1'>T</div>"
            "</div>")
    new, dec = mod.plan(text, label_bare=False)
    assert _unwrapped(dec) == []
    assert [d["action"] for d in dec] == ["skipped-hooked-pair"]
    assert new == text and mod.count_nested(new) == 1


def test_hooked_loser_swaps_survivor_not_refuses():
    text = ("<div class='tw' id='pin-a'><div class='tw'>T</div></div>")
    new, dec = mod.plan(text, label_bare=False)
    assert len(_unwrapped(dec)) == 1
    assert "id='pin-a'" in new          # the hooked wrapper is the one kept
    assert mod.count_nested(new) == 0


# ----------------------------------------------------------- labelling

def test_label_derivation_caption_then_id_then_generic():
    cap = ("<div class='tw'><table><caption>Seed cost sweep</caption>"
           "<tr><td>1</td></tr></table></div>")
    tid = "<div class='tw'><table id='tbl-x'><tr><td>1</td></tr></table></div>"
    gen = "<div class='tw'><table><tr><td>1</td></tr></table></div>"
    for html in (cap, tid, gen):
        assert mod.count_nested(html) == 0
    assert 'aria-label="Seed cost sweep"' in mod.plan(cap)[0]
    assert ('aria-label="Table tbl-x, scroll horizontally on small screens"'
            in mod.plan(tid)[0])
    assert 'aria-label="%s"' % mod.GENERIC_LABEL in mod.plan(gen)[0]
    # --no-label leaves bare survivors bare
    assert "aria-label" not in mod.plan(gen, label_bare=False)[0]


def test_generic_labels_count_as_bare():
    assert mod.label_kind({"aria-label": "Scrollable Table"}) == 1
    assert mod.label_kind({"aria-label": "Table"}) == 1
    assert mod.label_kind({"aria-label": "Latency by model"}) == 2


def test_no_label_injection_into_a_deleted_tag():
    """A label insert and an unwrap edit can share byte coordinates; the
    survivor keeps its hook and still gets labelled."""
    text = "<div class='tw'><div class='tw' id='keep-me'>T</div></div>"
    new, dec = mod.plan(text)
    assert len(_unwrapped(dec)) == 1
    assert 'role="region"' in new            # survivor got labelled
    assert "id='keep-me'" in new


def test_insert_attrs_rewrites_only_the_tag():
    text = "<div class='tw'>body & more</div>"
    m = mod.TAG_RE.search(text)
    out = mod.insert_attrs(text, m.start(), m.end(), ['role="region"'])
    assert out == "<div class='tw' role=\"region\">body & more</div>"


# ------------------------------------------------------------ idempotence

def test_plan_is_idempotent_on_clean_output():
    text = ("<div class='tw'>pre <div class='tw'>T</div>"
            "<div class='tw' id='z'>Z</div></div>")
    once, dec1 = mod.plan(text)
    twice, dec2 = mod.plan(once)
    assert len(_unwrapped(dec1)) == 1
    assert _unwrapped(dec2) == []
    assert mod.count_nested(twice) == 0


def test_process_and_cli(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    dirty = site / "p.html"
    dirty.write_text("<!doctype html><main><div class='tw'>"
                     "<div class='tw'><table><caption>Rows</caption></table>"
                     "</div></div></main>", encoding="utf-8")
    before = dirty.read_text(encoding="utf-8")
    r = mod.process(dirty, check=True, label_bare=True)
    assert r["unwrapped"] == 1
    assert dirty.read_text(encoding="utf-8") == before   # --check never writes
    assert mod.main(["--site", str(site), "--check"]) == 1
    assert mod.main(["--site", str(site)]) == 0          # fixed, no residual
    assert mod.main(["--site", str(site), "--check"]) == 0
    dirty2 = site / "q.html"
    dirty2.write_text("<div class='tw'><div class='tw'>t</div></div>",
                      encoding="utf-8")
    out = tmp_path / "j.json"
    assert mod.main(["--site", str(site), "--check", "--json", str(out)]) == 1
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert rep["schema"] == mod.SCHEMA and rep["pages"] == 2
    assert rep["unwrapped"] == 1


# ------------------------------------------------------------- live pins

def test_live_site_has_zero_nested_tw_wrappers():
    """count_nested on every real page: the tool sees exactly what the W416
    gate's html.parser census saw — N1 went 62 violations -> 0."""
    bad = {}
    for p in sorted(SITE.glob("*.html")):
        n = mod.count_nested(p.read_text(encoding="utf-8"))
        if n:
            bad[p.name] = n
    assert bad == {}
    assert len(list(SITE.glob("*.html"))) >= 60


def test_live_site_unwrap_check_is_clean(capsys):
    assert mod.main(["--site", str(SITE), "--check"]) == 0
    assert "residual=0" in capsys.readouterr().out


def test_live_floor_is_unscoped_now_that_no_doubled_wrapper_exists():
    css = (SITE / "style.css").read_text(encoding="utf-8")
    floor_lines = [ln for ln in css.splitlines()
                   if "thead th:nth-child(4)" in ln and "min-width" in ln]
    assert len(floor_lines) == 2, floor_lines
    for ln in floor_lines:
        assert ln.lstrip().startswith(".tw table:has(thead th:nth-child(4)) ")
        assert ":not(.tw .tw table)" not in ln


EXEC_RULE = re.compile(r"\.exec-summary\s*\{[^}]*max-width\s*:", re.S)


def _page_css_blobs(page: pathlib.Path) -> str:
    """Inline <style> blocks plus every linked local stylesheet (style.css
    itself included by name — the W1311 rule lives there)."""
    html = page.read_text(encoding="utf-8")
    blobs = ["\n".join(re.findall(r"<style[^>]*>(.*?)</style>", html, re.S))]
    for href in re.findall(r"<link[^>]+href=[\"']([^\"']+\.css)[\"']", html):
        if href.startswith(("http", "//")):
            continue
        f = (page.parent / href).resolve()
        if f.is_file():
            blobs.append(f.read_text(encoding="utf-8"))
    return "\n".join(blobs)


@pytest.mark.parametrize("page", sorted(SITE.glob("*.html")),
                         ids=lambda p: p.name)
def test_every_exec_summary_page_caps_its_measure(page):
    """A .exec-summary section with no max-width renders 130-157ch lines on a
    1280px desk. WCAG 1.4.8 / typography consensus: 45-75 CPL (66 optimal).
    Every page shipping the class must reach a cap rule through its own
    stylesheets (inline or linked, style.css included when linked)."""
    html = page.read_text(encoding="utf-8")
    if 'class="exec-summary"' not in html:
        pytest.skip("page ships no .exec-summary")
    assert EXEC_RULE.search(_page_css_blobs(page)), (
        "%s ships .exec-summary with no max-width rule reachable from it"
        % page.name)
