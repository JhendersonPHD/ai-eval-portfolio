"""Wave 504 tests: table_scroll_caption_cli (schema table-scroll-caption/v1).

Offline only: tiny HTML/CSS fixtures in tmp_path; no network, no site reads.
"""
import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "table_scroll_caption_cli.py"

WIDE8 = "".join(f"<td>{i}</td>" for i in range(8))
ROW = f"<tr><th>h</th>{WIDE8}</tr>"  # 9 columns >= default min_cols 6


def page(body, head=""):
    return f"<!doctype html><html><head>{head}</head><body>{body}</html>"


def wrap(inner, div_open='<div class="tw" style="overflow-x:auto;tabindex=0">'):
    return f"{div_open}{inner}</div>"


def run_cli(root, *extra):
    return subprocess.run([sys.executable, str(SCRIPT), "--root", str(root),
                           *extra], capture_output=True, text=True)


def audit(tmp_path, html, css=None, extra=()):
    root = tmp_path / "site"
    root.mkdir(parents=True, exist_ok=True)
    head = ""
    if css is not None:
        (root / "s.css").write_text(css)
        head = '<link rel="stylesheet" href="s.css">'
    (root / "p.html").write_text(page(html, head))
    out = root.parent / "r.json"
    r = run_cli(root, "--json-out", str(out), *extra)
    return r, json.loads(out.read_text())


# ---------------------------------------------------------------- T1 clip

def test_t1_inline_clip(tmp_path):
    r, rep = audit(tmp_path, wrap(f"<table>{ROW}</table>",
                 '<div class="tw" style="overflow-x:clip">'))
    assert rep["census"]["by_law"].get("T1") == 1
    assert rep["findings"][0]["severity"] == "ERROR"
    assert r.returncode == 1


def test_t1_inline_hidden(tmp_path):
    r, rep = audit(tmp_path, wrap(f"<table>{ROW}</table>",
                 '<div class="tw" style="overflow-x:hidden">'))
    assert rep["census"]["by_law"].get("T1") == 1


def test_t1_clip_wins_over_outer_auto(tmp_path):
    # inner clip is nearer than outer auto -> trap (nearest-declaration rule)
    html = ('<div style="overflow-x:auto"><div class="tw" '
            'style="overflow-x:clip"><table>' + ROW + "</table></div></div>")
    r, rep = audit(tmp_path, html)
    assert rep["census"]["by_law"].get("T1") == 1
    assert rep["census"]["by_law"].get("T2") is None


def test_auto_rescues_before_hidden_above(tmp_path):
    # inner auto nearer than outer hidden -> no T1
    html = ('<div style="overflow:hidden"><div class="tw" '
            'style="overflow-x:auto"><table>' + ROW + "</table></div></div>")
    r, rep = audit(tmp_path, html)
    assert rep["census"]["by_law"].get("T1") is None


def test_shorthand_first_token_hidden_fires(tmp_path):
    r, rep = audit(tmp_path, wrap(f"<table>{ROW}</table>",
                 '<div class="tw" style="overflow:hidden auto">'))
    assert rep["census"]["by_law"].get("T1") == 1


def test_shorthand_pair_auto_scroll_ok(tmp_path):
    r, rep = audit(tmp_path, wrap(f"<table>{ROW}</table>",
                 '<div class="tw" style="overflow:auto hidden">'))
    assert rep["census"]["by_law"].get("T1") is None


def test_narrow_table_exempt(tmp_path):
    narrow = "<tr><th>h</th><td>a</td></tr>"
    r, rep = audit(tmp_path, wrap(f"<table>{narrow}</table>",
                 '<div class="tw" style="overflow-x:clip">'))
    assert rep["findings"] == []
    assert r.returncode == 0


def test_role_presentation_exempt(tmp_path):
    r, rep = audit(tmp_path, wrap(f'<table role="presentation">{ROW}</table>',
                 '<div class="tw" style="overflow-x:clip">'))
    assert rep["findings"] == []


# ---------------------------------------------------------------- T2 growth

def test_t2_inline_block_wrapper(tmp_path):
    r, rep = audit(tmp_path, wrap(f"<table>{ROW}</table>",
                 '<div class="tw" style="overflow-x:auto;display:inline-block">'))
    assert rep["census"]["by_law"].get("T2") == 1
    assert r.returncode == 1


def test_t2_max_content_via_sheet(tmp_path):
    r, rep = audit(tmp_path, wrap(f"<table>{ROW}</table>",
                 '<div class="tw" style="overflow-x:auto">'),
                   css=".tw{min-width:max-content}")
    assert rep["census"]["by_law"].get("T2") == 1


def test_plain_auto_wrapper_clean(tmp_path):
    r, rep = audit(tmp_path, wrap(f"<table>{ROW}</table>",
                 '<div class="tw" style="overflow-x:auto" tabindex="0" '
                 'aria-label="x">'), css=".tw{max-width:100%}")
    assert rep["census"]["errors"] == 0


# ---------------------------------------------------------------- T3 name

def test_t3_focusable_unnamed(tmp_path):
    r, rep = audit(tmp_path, wrap(f"<table>{ROW}</table>",
                 '<div class="tw" style="overflow-x:auto" tabindex="0">'))
    assert rep["census"]["by_law"].get("T3") == 1
    assert rep["census"]["errors"] == 0
    assert r.returncode == 0                     # advisory alone


def test_t3_named_region_clean(tmp_path):
    r, rep = audit(tmp_path, wrap(f"<table>{ROW}</table>",
                 '<div class="tw" style="overflow-x:auto" tabindex="0" '
                 'aria-label="Benchmark results, scroll right">'))
    assert rep["census"]["by_law"].get("T3") is None
    assert rep["census"]["by_law"].get("T4") is None


def test_strict_advisories_promote_rc(tmp_path):
    r, rep = audit(tmp_path, wrap(f"<table>{ROW}</table>",
                 '<div class="tw" style="overflow-x:auto" tabindex="0">'),
                   extra=("--strict-advisories",))
    assert rep["census"]["advisories"] >= 1
    assert rep["census"]["errors"] == 0
    assert r.returncode == 1


# ---------------------------------------------------------------- T4 trapped caption

def test_t4_caption_scrolls_away(tmp_path):
    html = wrap('<table><caption>SWE-bench, units: pass@1</caption>'
                + ROW + "</table>",
                '<div class="tw" style="overflow-x:auto" tabindex="0">')
    r, rep = audit(tmp_path, html)
    assert rep["census"]["by_law"].get("T4") == 1


def test_t4_sticky_caption_exempt(tmp_path):
    html = wrap('<table><caption class="sc">acc</caption>' + ROW + "</table>",
                '<div class="tw" style="overflow-x:auto">')
    r, rep = audit(tmp_path, html, css=".sc{position:sticky;left:0}")
    assert rep["census"]["by_law"].get("T4") is None


def test_no_caption_no_t4(tmp_path):
    r, rep = audit(tmp_path, wrap(f"<table>{ROW}</table>",
                 '<div class="tw" style="overflow-x:auto">'))
    assert rep["census"]["by_law"].get("T4") is None


# ---------------------------------------------------------------- T5 hidden caption

def test_t5_negative_text_indent(tmp_path):
    html = wrap(f'<table><caption>Accuracy</caption>{ROW}</table>',
                '<div class="tw" style="overflow-x:auto">')
    r, rep = audit(tmp_path, html, css="caption, .tw caption{text-indent:-9999px}")
    assert rep["census"]["by_law"].get("T5") == 1


def test_t5_opacity0_inline(tmp_path):
    html = wrap('<table><caption style="opacity:0">Accuracy</caption>'
                + ROW + "</table>",
                '<div class="tw" style="overflow-x:auto">')
    r, rep = audit(tmp_path, html)
    assert rep["census"]["by_law"].get("T5") == 1


def test_t5_class_selector_via_sheet(tmp_path):
    html = wrap('<table><caption class="vh">Accuracy</caption>'
                + ROW + "</table>",
                '<div class="tw" style="overflow-x:auto">')
    r, rep = audit(tmp_path, html, css=".vh{clip:rect(0 0 0 0)}")
    assert rep["census"]["by_law"].get("T5") == 1


def test_display_none_not_t5(tmp_path):
    # display:none strips the accessible name: W267's turf, not T5
    html = wrap('<table><caption style="display:none">Accuracy</caption>'
                + ROW + "</table>",
                '<div class="tw" style="overflow-x:auto">')
    r, rep = audit(tmp_path, html)
    assert rep["census"]["by_law"].get("T5") is None


# ---------------------------------------------------------------- CLI surface

def test_rc2_bad_root(tmp_path):
    r = run_cli(tmp_path / "nope")
    assert r.returncode == 2


def test_rc3_banned_path():
    r = run_cli("/home/jonathon/ZWork")
    assert r.returncode == 3


def test_deterministic_bytes(tmp_path):
    html = wrap(f'<table><caption>C</caption>{ROW}</table>',
                '<div class="tw" style="overflow-x:auto">')
    audit(tmp_path, html)                        # writes r.json
    out = tmp_path / "r2.json"
    run_cli(tmp_path / "site", "--json-out", str(out))
    assert out.read_bytes() == (tmp_path / "r.json").read_bytes()


def test_linked_sheet_grounds_t1(tmp_path):
    html = '<div class="tw"><table>' + ROW + "</table></div>"
    r, rep = audit(tmp_path, html, css=".tw{overflow-x:hidden}")
    assert rep["census"]["by_law"].get("T1") == 1


def test_remote_sheet_never_grounds(tmp_path):
    root = tmp_path / "site"
    root.mkdir()
    (root / "p.html").write_text(page(
        '<div class="tw"><table>' + ROW + "</table></div>",
        '<link rel="stylesheet" href="https://cdn.example/s.css">'))
    out = tmp_path / "r.json"
    run_cli(root, "--json-out", str(out))
    rep = json.loads(out.read_text())
    # no local CSS ground truth: wrapper declares nothing -> neither scroller
    # nor clipper: no findings (W199 owns the unwrapped case, not us)
    assert rep["census"]["errors"] == 0


def test_md_out_written(tmp_path):
    root = tmp_path / "site"
    root.mkdir()
    (root / "p.html").write_text(page(wrap(f"<table>{ROW}</table>",
          '<div class="tw" style="overflow-x:clip">')))
    md = tmp_path / "r.md"
    run_cli(root, "--md-out", str(md))
    t = md.read_text()
    assert "table-scroll-caption/v1" in t and "T1" in t


def test_media_screen_trap_grounds_t1(tmp_path):
    # @media screen-width overflow rules ARE indexed: responsive trap is real
    html = wrap(f"<table>{ROW}</table>", '<div class="tw" style="overflow-x:auto">')
    r, rep = audit(tmp_path, html,
                   css="@media (max-width:700px){.tw{overflow-x:hidden}}")
    assert rep["census"]["by_law"].get("T1") == 1


def test_media_print_not_t1(tmp_path):
    # print pagination is W503 turf; a print-only rule must not fire T1
    html = wrap(f"<table>{ROW}</table>", '<div class="tw" style="overflow-x:auto">')
    r, rep = audit(tmp_path, html,
                   css="@media print{.tw{overflow:visible!important}} "
                       "@media screen{.tw{overflow-x:clip}}")
    assert rep["census"]["by_law"].get("T1") == 1   # screen rule counts
    r2, rep2 = audit(tmp_path, html,
                     css="@media print{.tw{overflow-x:hidden}}")
    assert rep2["census"]["by_law"].get("T1") is None  # print-only: ignored
