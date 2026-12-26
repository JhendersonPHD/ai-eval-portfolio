#!/usr/bin/env python3
"""portfolio_table_width_cli.py unit tests (W377).

Pins the width-bounds + scroll-affordance layer: W1 unbounded scroller inside
a shrinking environment (flex ancestor inline/by rule, grid via rules, ch
sizing, min-width:0 escape, percent/vw/fit-content bounds, static-flow
suppression), A1 affordance vocabulary (scrollbar-width, ::-webkit-scrollbar,
gradient/mask, box-shadow, data-scroll-hint, aria-describedby, swipe/scroll
word, arrow glyph, &rarr;), A2 missing viewport meta (wide tables only),
A3 zoom-locked viewport, A4 wrapper-pinned px, the W199 rescue-condition
contract (no wrapper -> silent, presentation tables exempt, site/page.html
never read), linked-sheet rules vs remote-never-frees, rc 0/1/2/3,
--strict-advisories, knob validation, determinism, and a read-only site/
dogfood. tmp_path fixtures only.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

TOOL = ROOT / "portfolio_table_width_cli.py"


def site(tmp_path: Path, files: dict) -> Path:
    root = tmp_path / "site"
    root.mkdir(exist_ok=True)
    for name, text in files.items():
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return root


def run(tmp_path: Path, files: dict, *argv: str):
    root = site(tmp_path, files)
    out = tmp_path / "out.json"
    args = [sys.executable, str(TOOL), "--root", str(root),
            "--json-out", str(out), *argv]
    p = subprocess.run(args, capture_output=True, text=True, timeout=120)
    rep = json.loads(out.read_text(encoding="utf-8")) if out.exists() else None
    return p, rep


def laws(rep) -> list:
    return [f["law"] for f in (rep or {}).get("findings", [])]


VP = '<meta name="viewport" content="width=device-width, initial-scale=1">'


def page(body: str, head: str = VP, css: str = "") -> str:
    extra = ("<style>" + css + "</style>") if css else ""
    return ("<!doctype html><html><head>" + head + extra
            + "</head><body>" + body + "</body></html>")


def cells(n: int = 8) -> str:
    th = "".join(f"<th>h{i}</th>" for i in range(n))
    return f"<tr>{th}</tr>"


def table(n: int = 8) -> str:
    return f"<table><thead>{cells(n)}</thead></table>"


def wrapped(css: str, inner: str, cls: str = "w") -> str:
    return f'<div class="{cls}" style="{css}">{inner}</div>'


# ---------------------------------------------------------------- W1 fires

def test_w1_inline_overflow_unbounded_flex_body(tmp_path):
    html = page(wrapped("overflow-x:auto", table()), css="body{display:flex}")
    p, rep = run(tmp_path, {"a.html": html})
    assert laws(rep) == ["W1"], laws(rep)
    assert p.returncode == 1


def test_w1_class_rule_unbounded_flex_ancestor(tmp_path):
    html = page('<div class="row">' + wrapped("overflow-x:auto", table())
                + "</div>", css=".row{display:flex}")
    p, rep = run(tmp_path, {"a.html": html})
    assert laws(rep) == ["W1"], laws(rep)


def test_w1_grid_ancestor_rule(tmp_path):
    html = page('<div class="g">' + wrapped("overflow-x:auto", table())
                + "</div>",
                css=".g{display:grid;grid-template-columns:1fr 1fr}")
    p, rep = run(tmp_path, {"a.html": html})
    assert laws(rep) == ["W1"], laws(rep)


def test_w1_inline_flex_ancestor(tmp_path):
    html = page('<div style="display:flex">' + wrapped("overflow-x:auto",
                table()) + "</div>")
    p, rep = run(tmp_path, {"a.html": html})
    assert laws(rep) == ["W1"], laws(rep)


def test_w1_ch_sizing_ancestor_inline(tmp_path):
    html = page('<div style="min-width:30ch">' + wrapped("overflow-x:auto",
                table()) + "</div>")
    p, rep = run(tmp_path, {"a.html": html})
    assert laws(rep) == ["W1"], laws(rep)


def test_w1_page_has_grid_decl_anywhere(tmp_path):
    # a grid rule in the same <style> (not necessarily the ancestor):
    # min-width:auto trap is reachable -> W1 still fires
    html = page(wrapped("overflow-x:auto", table()), css=".card{display:grid}")
    p, rep = run(tmp_path, {"a.html": html})
    assert laws(rep) == ["W1"], laws(rep)


def test_w1_overflow_short_hand_fires(tmp_path):
    html = page(wrapped("overflow:auto", table()), css="body{display:flex}")
    p, rep = run(tmp_path, {"a.html": html})
    assert laws(rep) == ["W1"], laws(rep)


def test_w1_overflow_scroll_fires(tmp_path):
    html = page(wrapped("overflow-x:scroll", table()), css="body{display:flex}")
    p, rep = run(tmp_path, {"a.html": html})
    assert "W1" in laws(rep)


# ------------------------------------------------------------ W1 silent

def test_static_flow_unbounded_is_silent(tmp_path):
    # no flex/grid anywhere: auto blocks DO shrink to the viewport
    html = page(wrapped("overflow-x:auto", table()))
    p, rep = run(tmp_path, {"a.html": html})
    assert laws(rep) == [], laws(rep)
    assert rep["census"]["scrollers_static_flow_na"] == 1


def test_min_width_zero_escape(tmp_path):
    html = page(wrapped("overflow-x:auto;min-width:0", table()),
                css="body{display:flex}")
    p, rep = run(tmp_path, {"a.html": html})
    assert "W1" not in laws(rep)
    assert rep["census"]["scrollers_bounded"] == 1


def test_max_width_percent_bounds(tmp_path):
    html = page(wrapped("overflow-x:auto;max-width:100%", table()),
                css="body{display:flex}")
    p, rep = run(tmp_path, {"a.html": html})
    assert "W1" not in laws(rep)
    assert rep["census"]["scrollers_bounded"] == 1


def test_fit_content_bounds(tmp_path):
    html = page(wrapped("overflow-x:auto;width:fit-content", table()),
                css="body{display:flex}")
    p, rep = run(tmp_path, {"a.html": html})
    assert "W1" not in laws(rep)


def test_width_100_percent_bounds(tmp_path):
    html = page(wrapped("overflow-x:auto;width:100%", table()),
                css="body{display:flex}")
    p, rep = run(tmp_path, {"a.html": html})
    assert "W1" not in laws(rep)


def test_vw_bounds(tmp_path):
    html = page(wrapped("overflow-x:auto;width:100vw", table()),
                css="body{display:flex}")
    p, rep = run(tmp_path, {"a.html": html})
    assert "W1" not in laws(rep)


def test_css_rule_max_width_bounds(tmp_path):
    html = page(wrapped("overflow-x:auto", table()),
                css="body{display:flex}.w{max-width:100%}")
    p, rep = run(tmp_path, {"a.html": html})
    assert "W1" not in laws(rep)
    assert rep["census"]["scrollers_bounded"] == 1


def test_css_rule_flex_basis_bounds(tmp_path):
    html = page(wrapped("overflow-x:auto", table()),
                css="body{display:flex}.w{flex-basis:100%}")
    p, rep = run(tmp_path, {"a.html": html})
    assert "W1" not in laws(rep)


def test_px_width_is_not_a_viewport_bound(tmp_path):
    # documented: a px width does not tie the scroller to the viewport, so
    # the min-width:auto trap survives -> W1 fires (census: unbounded)
    html = page(wrapped("overflow-x:auto;width:640px", table()),
                css="body{display:flex}")
    p, rep = run(tmp_path, {"a.html": html})
    assert "W1" in laws(rep)
    assert rep["census"]["scrollers_unbounded"] == 1


# ------------------------------------------------------------ A1 affordances

def test_a1_bounded_no_hint(tmp_path):
    html = page(wrapped("overflow-x:auto;max-width:100%", table()))
    p, rep = run(tmp_path, {"a.html": html})
    assert laws(rep) == ["A1"], laws(rep)
    assert rep["census"]["scrollers_no_hint"] == 1


def test_scrollbar_width_counts(tmp_path):
    html = page(wrapped("overflow-x:auto;max-width:100%;"
                        "scrollbar-width:thin", table()))
    p, rep = run(tmp_path, {"a.html": html})
    assert laws(rep) == []
    assert rep["census"]["scrollers_hinted"] == 1


def test_webkit_scrollbar_rule_counts(tmp_path):
    html = page(wrapped("overflow-x:auto;max-width:100%", table()),
                css=".w::-webkit-scrollbar{height:8px}")
    p, rep = run(tmp_path, {"a.html": html})
    assert laws(rep) == []


def test_gradient_mask_counts(tmp_path):
    html = page(wrapped("overflow-x:auto;max-width:100%;"
                        "mask-image:linear-gradient(to right,#000,#0000)",
                        table()))
    p, rep = run(tmp_path, {"a.html": html})
    assert laws(rep) == []


def test_box_shadow_edge_counts(tmp_path):
    html = page(wrapped("overflow-x:auto;max-width:100%;"
                        "box-shadow:inset 10px 0 10px -10px #000", table()))
    p, rep = run(tmp_path, {"a.html": html})
    assert laws(rep) == []


def test_data_scroll_hint_hook_counts(tmp_path):
    html = page('<div class="w" data-scroll-hint="true" style='
                '"overflow-x:auto;max-width:100%">' + table() + "</div>")
    p, rep = run(tmp_path, {"a.html": html})
    assert laws(rep) == []


def test_aria_describedby_hook_counts(tmp_path):
    html = page('<div class="w" aria-describedby="hint" style='
                '"overflow-x:auto;max-width:100%">' + table() + "</div>"
                + '<p id="hint">scroll sideways</p>')
    p, rep = run(tmp_path, {"a.html": html})
    assert laws(rep) == []


def test_swipe_word_in_caption_counts(tmp_path):
    html = page(wrapped("overflow-x:auto;max-width:100%",
                        "<table><caption>Swipe to see all 8 columns</caption>"
                        + cells() + "</table>"))
    p, rep = run(tmp_path, {"a.html": html})
    assert laws(rep) == []


def test_scroll_word_in_wrapper_text_counts(tmp_path):
    html = page('<div style="overflow-x:auto;max-width:100%"><p>scroll '
                'horizontally</p>' + table() + "</div>")
    p, rep = run(tmp_path, {"a.html": html})
    assert laws(rep) == []


def test_arrow_glyph_counts(tmp_path):
    html = page(wrapped("overflow-x:auto;max-width:100%",
                        "<table><caption>\u2192</caption>" + cells()
                        + "</table>"))
    p, rep = run(tmp_path, {"a.html": html})
    assert laws(rep) == []


def test_rarr_entity_counts(tmp_path):
    html = page(wrapped("overflow-x:auto;max-width:100%",
                        "<table><caption>&rarr;</caption>" + cells()
                        + "</table>"))
    p, rep = run(tmp_path, {"a.html": html})
    assert laws(rep) == []


def test_plain_table_no_false_hint(tmp_path):
    html = page(wrapped("overflow-x:auto;max-width:100%",
                        "<table><caption>Results</caption>" + cells()
                        + "</table>"))
    p, rep = run(tmp_path, {"a.html": html})
    assert laws(rep) == ["A1"]


# ------------------------------------------------------------ A2 viewport

def test_a2_missing_viewport_meta(tmp_path):
    html = page(wrapped("overflow-x:auto;max-width:100%;scrollbar-width:thin",
                        table()), head="")
    p, rep = run(tmp_path, {"a.html": html})
    assert "A2" in laws(rep)
    assert rep["census"]["viewport_missing_pages"] == 1


def test_a2_exempt_without_wide_tables(tmp_path):
    # a narrow table only: not this gate's viewport business
    html = page('<div>' + table(3) + "</div>", head="")
    p, rep = run(tmp_path, {"a.html": html})
    assert "A2" not in laws(rep)
    assert rep["census"]["tables_wide"] == 0


def test_a3_zoom_locked_user_scalable_no(tmp_path):
    html = page(wrapped("overflow-x:auto;max-width:100%", table()),
                head='<meta name="viewport" content='
                     '"width=device-width,user-scalable=no">')
    p, rep = run(tmp_path, {"a.html": html})
    assert "A3" in laws(rep)
    assert rep["census"]["viewport_zoom_locked"] == 1


def test_a3_maximum_scale_below_2(tmp_path):
    html = page(wrapped("overflow-x:auto;max-width:100%", table()),
                head='<meta name="viewport" content='
                     '"width=device-width,initial-scale=1,maximum-scale=1.9">')
    p, rep = run(tmp_path, {"a.html": html})
    assert "A3" in laws(rep)


def test_a3_maximum_scale_2_ok(tmp_path):
    html = page(wrapped("overflow-x:auto;max-width:100%", table()),
                head='<meta name="viewport" content='
                     '"width=device-width,maximum-scale=2">')
    p, rep = run(tmp_path, {"a.html": html})
    assert "A3" not in laws(rep)


# ----------------------------------------------------------------- A4

def test_a4_wrapper_pins_px_width(tmp_path):
    html = page('<div style="overflow-x:auto;width:900px">'
                '<table style="width:900px">' + cells() + "</table></div>")
    p, rep = run(tmp_path, {"a.html": html})
    assert "A4" in laws(rep), laws(rep)


def test_a4_max_width_saves_it(tmp_path):
    html = page('<div style="overflow-x:auto;width:900px;max-width:100%">'
                '<table style="width:900px">' + cells() + "</table></div>")
    p, rep = run(tmp_path, {"a.html": html})
    assert "A4" not in laws(rep)


def test_a4_small_table_no_pin(tmp_path):
    # table under wide_px (640): A4 not applicable even with wrapper px
    html = page('<div style="overflow-x:auto;width:600px">'
                '<table style="width:600px">' + cells(4) + "</table></div>")
    p, rep = run(tmp_path, {"a.html": html})
    assert "A4" not in laws(rep)
    assert rep["census"]["tables_wide"] == 0


# ------------------------------------------------- W199/W367 boundary

def test_no_wrapper_is_w199_not_this_tool(tmp_path):
    html = page(table())
    p, rep = run(tmp_path, {"a.html": html})
    assert laws(rep) == []
    assert rep["census"]["wide_with_scroller"] == 0


def test_presentation_table_exempt(tmp_path):
    html = page('<table role="presentation"><tr><th>1</th><th>2</th>'
                '<th>3</th><th>4</th><th>5</th><th>6</th></tr></table>')
    p, rep = run(tmp_path, {"a.html": html})
    assert laws(rep) == []
    assert rep["census"]["tables_exempt_presentation"] == 1


def test_declaration_on_table_counts_as_scroller(tmp_path):
    # W199 A2 shape: the table itself carries overflow -> scroller = table
    html = page('<table style="overflow-x:auto;max-width:100%">'
                + cells() + "</table>")
    p, rep = run(tmp_path, {"a.html": html})
    assert rep["census"]["wide_with_scroller"] == 1


def test_page_html_never_read(tmp_path):
    bad = page(wrapped("overflow-x:auto", table()), css="body{display:flex}")
    p, rep = run(tmp_path, {"page.html": bad,
                            "clean.html": page(table())})
    assert p.returncode == 0 and laws(rep) == []
    assert rep["census"]["files_scanned"] == 1


# ------------------------------------------------------------ CSS edges

def test_relative_linked_sheet_bounds_and_hints(tmp_path):
    html = ('<!doctype html><html><head>' + VP
            + '<link rel="stylesheet" href="s.css"></head><body>'
            + '<div class="w" style="overflow-x:auto">' + table()
            + "</div></body></html>")
    p, rep = run(tmp_path, {"a.html": html,
                            "s.css": ".w{max-width:100%;scrollbar-width:thin}"})
    assert laws(rep) == [], laws(rep)
    assert rep["census"]["scrollers_bounded"] == 1


def test_remote_css_never_frees(tmp_path):
    html = ('<!doctype html><html><head>' + VP
            + '<link rel="stylesheet" '
            'href="https://cdn.example/x.css"></head><body>'
            + '<div class="w" style="overflow-x:auto">' + table()
            + "</div></body></html>")
    p, rep = run(tmp_path, {"a.html": html, "x.css": ".w{max-width:100%}"})
    # remote sheet unread offline -> no bound -> static-flow silent
    assert "W1" not in laws(rep)
    assert rep["census"]["scrollers_static_flow_na"] == 1


def test_media_query_rule_bounds(tmp_path):
    # documented W367 axis: at-rule bodies harvested unconditionally
    html = page(wrapped("overflow-x:auto", table()),
                css="@media (min-width:100px){.w{max-width:100%}}")
    p, rep = run(tmp_path, {"a.html": html})
    assert "W1" not in laws(rep)


# ------------------------------------------------------------- knobs, rc

def test_rc2_input_laws(tmp_path):
    root = site(tmp_path, {"a.html": page(table())})
    empty = tmp_path / "empty"
    empty.mkdir()
    bad = [("--root", str(tmp_path / "nope")),
           ("--root", str(root), "--min-cols", "0"),
           ("--root", str(root), "--min-width-px", "0"),
           ("--root", str(root), "--wide-px", "1"),
           ("--root", str(empty))]
    for argv in bad:
        p = subprocess.run([sys.executable, str(TOOL), *argv],
                           capture_output=True, text=True, timeout=60)
        assert p.returncode == 2, argv
        assert "InputLaw" in p.stderr, argv


def test_rc3_sfw(tmp_path):
    out = tmp_path / "out.json"
    root = site(tmp_path, {"a.html": page(table())})
    (root / "lewd.html").write_text(page(table()), encoding="utf-8")
    p = subprocess.run([sys.executable, str(TOOL), "--root", str(root),
                        "--json-out", str(out)],
                       capture_output=True, text=True, timeout=60)
    assert p.returncode == 3 and "SfwViolation" in p.stderr
    assert not out.exists()


def test_strict_advisories_promotes_rc(tmp_path):
    html = page(wrapped("overflow-x:auto;max-width:100%", table()))
    p, rep = run(tmp_path, {"a.html": html})
    assert p.returncode == 0 and laws(rep) == ["A1"]
    p2, rep2 = run(tmp_path, {"a.html": html}, "--strict-advisories")
    assert p2.returncode == 1


def test_knob_min_cols_narrows_wide_set(tmp_path):
    html = page(table(4))
    p, rep = run(tmp_path, {"a.html": html})
    assert rep["census"]["tables_wide"] == 0
    p2, rep2 = run(tmp_path, {"a.html": html}, "--min-cols", "4")
    assert rep2["census"]["tables_wide"] == 1


def test_knob_min_width_px_catches_narrow_wide_table(tmp_path):
    html = page('<table style="width:500px"><tr><th>a</th><th>b</th>'
                "<th>c</th></tr></table>")
    p, rep = run(tmp_path, {"a.html": html})
    assert rep["census"]["tables_wide"] == 0
    p2, rep2 = run(tmp_path, {"a.html": html}, "--min-width-px", "400")
    assert rep2["census"]["tables_wide"] == 1


def test_determinism_two_runs_identical(tmp_path):
    html = page(wrapped("overflow-x:auto", table()), css="body{display:flex}")
    p1, r1 = run(tmp_path, {"a.html": html})
    p2, r2 = run(tmp_path, {"a.html": html})
    assert r1 == r2 and p1.stdout == p2.stdout


def test_sort_key_is_page_line_law(tmp_path):
    html = page('<div style="overflow-x:auto">' + table() + "</div>"
                '<div style="overflow-x:auto">' + table() + "</div>",
                css="body{display:flex}")
    p, rep = run(tmp_path, {"a.html": html})
    ws = [f for f in rep["findings"] if f["law"] == "W1"]
    assert [w["line"] for w in ws] == sorted(w["line"] for w in ws)


def test_md_out_and_json_out(tmp_path):
    html = page(wrapped("overflow-x:auto", table()), css="body{display:flex}")
    root = site(tmp_path, {"a.html": html})
    m = tmp_path / "r.md"
    j = tmp_path / "r.json"
    p = subprocess.run([sys.executable, str(TOOL), "--root", str(root),
                        "--md-out", str(m), "--json-out", str(j)],
                       capture_output=True, text=True, timeout=60)
    assert p.returncode == 1
    assert m.read_text().startswith("# Table width-bounds")
    assert json.loads(j.read_text())["schema"] \
        == "l3-portfolio/table-width-affordance/v1"


def test_quiet_prints_nothing(tmp_path):
    html = page(wrapped("overflow-x:auto", table()), css="body{display:flex}")
    p, _ = run(tmp_path, {"a.html": html}, "--quiet")
    assert p.stdout == ""


# ------------------------------------------------------- site/ dogfood

def test_site_readonly_rc(tmp_path):
    site_root = ROOT.parent / "site"
    if not site_root.is_dir():
        return
    before = {p.name: p.stat().st_mtime
              for p in site_root.rglob("*.html")}
    j = tmp_path / "site.json"
    p = subprocess.run([sys.executable, str(TOOL), "--root",
                        str(site_root), "--json-out", str(j)],
                       capture_output=True, text=True, timeout=300)
    assert p.returncode in (0, 1), p.stderr
    after = {p2.name: p2.stat().st_mtime
             for p2 in site_root.rglob("*.html")}
    assert before == after          # read-only: zero mtime movement
    rep = json.loads(j.read_text(encoding="utf-8"))
    assert rep["census"]["files_scanned"] > 50
