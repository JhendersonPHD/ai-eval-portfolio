"""Tests for check_svg_a11y.py (w336) — SVG accessibility attribute auditor.

45+ pins mirroring test_check_cli_flag_parity.py conventions: importlib
unique-spec import of the tool, subprocess CLI runs, tiny tmp_path fixtures
only (no repo copies). Fixture corpus pins are derived from the LIVE run of
2026-12-21 (4 pages / 11 svgs / 14 findings, exact order).
"""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

QA = Path(__file__).resolve().parent
TOOL = QA / "check_svg_a11y.py"
FIXTURE = QA / "svg_a11y_fixture"

_modspec = importlib.util.spec_from_file_location("check_svg_a11y_w336", TOOL)
mod = importlib.util.module_from_spec(_modspec)
_modspec.loader.exec_module(mod)

CLEAN_NOTICE = ('CLEAN — every <svg> carries role="img" (or is decorative), '
                "a non-blank accessible name, and a viewBox.")
FIXTURE_SUMMARY = ("Summary: svg_blank_aria_label x1, "
                   "svg_decorative_with_name x1, "
                   "svg_missing_accessible_name x4, svg_missing_role_img x3, "
                   "svg_missing_viewbox x4, svg_missing_xmlns x1")
FIXTURE_STATS = "4 page(s); 11 svg element(s); 14 finding(s)."
# (page, line, kind) in exact emitted order — pinned from the live run.
FIXTURE_ORDER = [
    ("bad.html", 3, "svg_missing_accessible_name"),
    ("bad.html", 3, "svg_missing_role_img"),
    ("bad.html", 3, "svg_missing_viewbox"),
    ("bad.html", 4, "svg_missing_accessible_name"),
    ("bad.html", 6, "svg_missing_viewbox"),
    ("bad.html", 7, "svg_missing_accessible_name"),
    ("bad.html", 7, "svg_missing_role_img"),
    ("bad.html", 8, "svg_missing_viewbox"),
    ("bad.svg", 1, "svg_missing_accessible_name"),
    ("bad.svg", 1, "svg_missing_role_img"),
    ("bad.svg", 1, "svg_missing_viewbox"),
    ("bad.html", 4, "svg_blank_aria_label"),
    ("bad.svg", 1, "svg_missing_xmlns"),
    ("bad.html", 5, "svg_decorative_with_name"),
]


def _run(root, *extra):
    return subprocess.run(
        [sys.executable, str(TOOL), "--root", str(root), *extra],
        capture_output=True, text=True)


def _write(tmp_path, name, text):
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def _table(r):
    return [ln for ln in r.stdout.splitlines()
            if ln.startswith("| P") and not ln.startswith("| Pri ")]


def _kinds(r):
    return [(ln.split("|")[2].strip(), int(ln.split("|")[3].strip()),
             ln.split("|")[4].strip()) for ln in _table(r)]


# ---------------------------------------------------------------- fixture pins

def test_fixture_rc2():
    assert _run(FIXTURE).returncode == 2


def test_fixture_stats_line():
    assert FIXTURE_STATS in _run(FIXTURE).stdout


def test_fixture_summary_line():
    assert FIXTURE_SUMMARY in _run(FIXTURE).stdout


def test_fixture_header_and_separator():
    out = _run(FIXTURE).stdout
    assert "| Pri | Page | Line | Kind | Found | Fix |" in out
    assert "|-----|------|------|------|-------|-----|" in out


def test_fixture_counts_by_kind():
    d = json.loads(_run(FIXTURE, "--json").stdout)
    assert d["counts_by_kind"] == {
        "svg_blank_aria_label": 1,
        "svg_decorative_with_name": 1,
        "svg_missing_accessible_name": 4,
        "svg_missing_role_img": 3,
        "svg_missing_viewbox": 4,
        "svg_missing_xmlns": 1,
    }


def test_fixture_counts_by_priority():
    d = json.loads(_run(FIXTURE, "--json").stdout)
    assert d["counts_by_priority"] == {"P1": 11, "P2": 2, "P3": 1}


def test_fixture_pages_sorted_root_relative():
    d = json.loads(_run(FIXTURE, "--json").stdout)
    assert d["pages"] == ["bad.html", "bad.svg", "good.html", "good.svg"]
    assert d["svgs"] == 11


def test_fixture_exact_row_order():
    assert _kinds(_run(FIXTURE)) == FIXTURE_ORDER


def test_fixture_sort_is_monotonic():
    rows = []
    for ln in _table(_run(FIXTURE)):
        cells = [c.strip() for c in ln.strip("|").split("|")]
        rows.append((int(cells[0][1:]), cells[1], int(cells[2]), cells[3]))
    assert rows == sorted(rows)


def test_fixture_head_title_ignored():
    # bad.html/good.html carry a <head><title> that must NOT satisfy any
    # svg name law; the pinned 14 findings prove it.
    assert len(_table(_run(FIXTURE))) == 14


def test_determinism():
    a = _run(FIXTURE).stdout
    b = _run(FIXTURE).stdout
    assert a == b


def test_out_byte_parity(tmp_path):
    out = tmp_path / "parity.md"
    r = _run(FIXTURE, "--out", str(out))
    assert out.read_text(encoding="utf-8") == r.stdout[:-1]


def test_json_payload_shape():
    d = json.loads(_run(FIXTURE, "--json").stdout)
    assert d["schema"] == "l3-portfolio/check-svg-a11y/v1"
    assert len(d["findings"]) == 14
    assert d["svgs"] == 11
    by_kind, by_pri = mod.counts_of(d["findings"])
    assert d["counts_by_kind"] == by_kind
    assert d["counts_by_priority"] == by_pri


# ------------------------------------------------------------------ rc / edges

def test_missing_root_rc1(tmp_path):
    r = _run(tmp_path / "nope")
    assert r.returncode == 1
    assert "root not a directory" in r.stderr


def test_root_is_file_rc1(tmp_path):
    p = _write(tmp_path, "f.html", "<svg/>")
    assert _run(p).returncode == 1


def test_no_pages_rc2(tmp_path):
    d = tmp_path / "empty"
    d.mkdir()
    r = _run(d)
    assert r.returncode == 2
    assert "NO PAGES — no .html/.htm/.svg under" in r.stdout


def test_page_without_svg_is_clean(tmp_path):
    _write(tmp_path, "page.html", "<html><head><title>T</title></head>"
                                  "<body><p>hi</p></body></html>")
    r = _run(tmp_path)
    assert r.returncode == 0
    assert CLEAN_NOTICE in r.stdout


def test_page_unreadable_p1(tmp_path):
    (tmp_path / "bin.html").write_bytes(b"\xff\xfe<html>")
    r = _run(tmp_path)
    assert r.returncode == 2
    rows = _table(r)
    assert len(rows) == 1
    assert "page_unreadable" in rows[0]
    assert "| 0 |" in rows[0]


def test_bom_tolerated(tmp_path):
    _write(tmp_path, "bom.html",
           '\ufeff<svg role="img" viewBox="0 0 8 8" aria-label="X"/>'
           "<svg role=\"img\" viewBox=\"0 0 8 8\"><title>T</title></svg>")
    assert _run(tmp_path).returncode == 0


def test_htm_and_subdir_scanned_recursive(tmp_path):
    _write(tmp_path, "sub/page.htm",
           "<svg width=\"4\" height=\"4\"><rect/></svg>")
    r = _run(tmp_path)
    rows = _table(r)
    assert any("sub/page.htm" in ln for ln in rows)
    assert len(rows) == 3


# ------------------------------------------------------------- role/name laws

def test_missing_role_img(tmp_path):
    _write(tmp_path, "a.html", "<svg viewBox=\"0 0 8 8\"><title>T</title></svg>")
    assert "svg_missing_role_img" in _run(tmp_path).stdout


def test_role_img_satisfies(tmp_path):
    _write(tmp_path, "a.html",
           "<svg role=\"img\" viewBox=\"0 0 8 8\"><title>T</title></svg>")
    assert _run(tmp_path).returncode == 0


def test_aria_hidden_true_exempt_from_role_and_name(tmp_path):
    _write(tmp_path, "a.html",
           "<svg aria-hidden=\"true\" viewBox=\"0 0 8 8\"><rect/></svg>")
    assert _run(tmp_path).returncode == 0


def test_aria_hidden_false_not_decorative(tmp_path):
    _write(tmp_path, "a.html",
           "<svg aria-hidden=\"false\" viewBox=\"0 0 8 8\"><rect/></svg>")
    out = _run(tmp_path).stdout
    assert "svg_missing_role_img" in out
    assert "svg_missing_accessible_name" in out


def test_aria_hidden_bare_value_not_decorative(tmp_path):
    _write(tmp_path, "a.html", "<svg aria-hidden viewBox=\"0 0 8 8\"><rect/></svg>")
    out = _run(tmp_path).stdout
    assert "svg_missing_role_img" in out
    assert "svg_missing_accessible_name" in out


def test_role_presentation_exempt(tmp_path):
    _write(tmp_path, "a.html",
           "<svg role=\"presentation\" viewBox=\"0 0 8 8\"><rect/></svg>")
    assert _run(tmp_path).returncode == 0


def test_role_none_exempt(tmp_path):
    _write(tmp_path, "a.html",
           "<svg role=\"none\" viewBox=\"0 0 8 8\"><rect/></svg>")
    assert _run(tmp_path).returncode == 0


def test_title_satisfies_name(tmp_path):
    _write(tmp_path, "a.html",
           "<svg role=\"img\" viewBox=\"0 0 8 8\"><title>Real</title></svg>")
    assert _run(tmp_path).returncode == 0


def test_blank_title_no_name(tmp_path):
    _write(tmp_path, "a.html",
           "<svg role=\"img\" viewBox=\"0 0 8 8\"><title></title></svg>")
    assert "svg_missing_accessible_name" in _run(tmp_path).stdout


def test_whitespace_title_no_name(tmp_path):
    _write(tmp_path, "a.html",
           "<svg role=\"img\" viewBox=\"0 0 8 8\"><title>   </title></svg>")
    assert "svg_missing_accessible_name" in _run(tmp_path).stdout


def test_aria_label_satisfies_name(tmp_path):
    _write(tmp_path, "a.html",
           "<svg role=\"img\" aria-label=\"Icon\" viewBox=\"0 0 8 8\"/>")
    assert _run(tmp_path).returncode == 0


def test_blank_aria_label_two_findings(tmp_path):
    _write(tmp_path, "a.html",
           "<svg role=\"img\" aria-label=\"\" viewBox=\"0 0 8 8\"/>")
    out = _run(tmp_path).stdout
    assert "svg_blank_aria_label" in out
    assert "svg_missing_accessible_name" in out


def test_bare_aria_label_is_blank(tmp_path):
    _write(tmp_path, "a.html", "<svg role=\"img\" aria-label viewBox=\"0 0 8 8\"/>")
    out = _run(tmp_path).stdout
    assert "svg_blank_aria_label" in out
    assert "svg_missing_accessible_name" in out


def test_decorative_with_title_p3(tmp_path):
    _write(tmp_path, "a.html",
           "<svg role=\"presentation\" viewBox=\"0 0 8 8\"><title>Hi</title></svg>")
    out = _run(tmp_path).stdout
    assert "svg_decorative_with_name" in out
    assert "svg_missing_role_img" not in out


def test_decorative_with_label_p3(tmp_path):
    _write(tmp_path, "a.html",
           "<svg aria-hidden=\"true\" aria-label=\"Hi\" viewBox=\"0 0 8 8\"/>")
    assert "svg_decorative_with_name" in _run(tmp_path).stdout


# ---------------------------------------------------------------- viewBox law

def test_viewbox_missing_p1(tmp_path):
    _write(tmp_path, "a.html",
           "<svg role=\"img\"><title>T</title></svg>")
    assert "svg_missing_viewbox" in _run(tmp_path).stdout


def test_viewbox_law_universal_including_decorative(tmp_path):
    _write(tmp_path, "a.html", "<svg aria-hidden=\"true\"><rect/></svg>")
    out = _run(tmp_path).stdout
    assert "svg_missing_viewbox" in out
    assert "svg_missing_role_img" not in out


def test_viewbox_blank_value_flagged(tmp_path):
    _write(tmp_path, "a.html",
           "<svg role=\"img\" viewBox=\"\"><title>T</title></svg>")
    assert "svg_missing_viewbox" in _run(tmp_path).stdout


# ------------------------------------------------------------------- xmlns law

def test_missing_xmlns_root_svg_p2(tmp_path):
    _write(tmp_path, "a.svg",
           "<svg role=\"img\" viewBox=\"0 0 8 8\"><title>T</title></svg>")
    assert "svg_missing_xmlns" in _run(tmp_path).stdout


def test_xmlns_present_clean(tmp_path):
    _write(tmp_path, "a.svg",
           "<svg xmlns=\"http://www.w3.org/2000/svg\" role=\"img\" "
           "viewBox=\"0 0 8 8\"><title>T</title></svg>")
    assert _run(tmp_path).returncode == 0


def test_xmlns_not_law_in_html(tmp_path):
    _write(tmp_path, "a.html",
           "<svg role=\"img\" viewBox=\"0 0 8 8\"><title>T</title></svg>")
    assert "svg_missing_xmlns" not in _run(tmp_path).stdout


def test_xmlns_not_law_for_nested_svg(tmp_path):
    _write(tmp_path, "a.svg",
           "<svg xmlns=\"http://www.w3.org/2000/svg\" role=\"img\" "
           "viewBox=\"0 0 8 8\"><title>O</title>"
           "<svg role=\"img\" viewBox=\"0 0 4 4\"><title>I</title></svg></svg>")
    assert _run(tmp_path).returncode == 0


# --------------------------------------------------------------- parser laws

def test_nested_svgs_independent_frames(tmp_path):
    _write(tmp_path, "a.html",
           "<svg role=\"img\" viewBox=\"0 0 8 8\"><title>Outer</title>"
           "<svg width=\"4\" height=\"4\"><rect/></svg></svg>")
    d = json.loads(_run(tmp_path, "--json").stdout)
    assert d["svgs"] == 2
    assert {f["kind"] for f in d["findings"]} == {
        "svg_missing_role_img", "svg_missing_accessible_name",
        "svg_missing_viewbox"}
    assert all(f["line"] == 1 for f in d["findings"])


def test_self_closing_svg_handled(tmp_path):
    _write(tmp_path, "a.html",
           "<svg role=\"img\" viewBox=\"0 0 8 8\" aria-label=\"X\"/>")
    assert _run(tmp_path).returncode == 0


def test_uppercase_tag_and_attributes(tmp_path):
    _write(tmp_path, "a.html",
           "<SVG ROLE=\"img\" VIEWBOX=\"0 0 8 8\"><TITLE>X</TITLE></SVG>")
    assert _run(tmp_path).returncode == 0


def test_line_number_is_svg_start(tmp_path):
    _write(tmp_path, "a.html",
           "<html><body><p>x</p><p>y</p>\n<svg width=\"4\" height=\"4\">"
           "</svg></body></html>")
    rows = _table(_run(tmp_path))
    assert any("| 2 |" in ln for ln in rows)


# -------------------------------------------------------------- found cell law

def test_found_summary_bare_svg():
    frame = {"attrs": {}, "has_title": False, "title_text": ""}
    assert mod._summary(frame) == "role=- aria-label=- title=no viewBox=-"


def test_found_summary_shows_label_and_title():
    frame = {"attrs": {"role": "img", "aria-label": "Icon",
                       "viewbox": "0 0 8 8"},
             "has_title": True, "title_text": "Real"}
    s = mod._summary(frame)
    assert "role=img" in s and "aria-label=Icon" in s
    assert "title=yes" in s and "viewBox=0 0 8 8" in s


def test_found_summary_blank_label_marker():
    frame = {"attrs": {"aria-label": "  "}, "has_title": False,
             "title_text": ""}
    assert "aria-label=(blank)" in mod._summary(frame)


def test_found_summary_clipped_at_100():
    frame = {"attrs": {"aria-label": "x" * 120}, "has_title": False,
             "title_text": ""}
    s = mod._summary(frame)
    assert len(s) <= 100 and s.endswith("...")


def test_found_summary_pipe_escaped_in_row(tmp_path):
    _write(tmp_path, "a.html",
           "<svg viewBox=\"0 0 8 8\" aria-label=\"a|b\"/>")
    rows = _table(_run(tmp_path))
    assert len(rows) == 1
    assert "a\\|b" in rows[0]
    assert rows[0].count("|") == 8


def test_unescaped_detail_row_has_seven_pipes():
    rows = _table(_run(FIXTURE))
    assert all(ln.count("|") == 7 for ln in rows)
