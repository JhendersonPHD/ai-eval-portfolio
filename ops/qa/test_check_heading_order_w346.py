#!/usr/bin/env python3
"""test_check_heading_order_w346.py — pins for check_heading_order.py (wave 346).

Fixture line numbers are EXACT (fixtures pinned in the same commit):

bad.html findings (sorted by line, kind):
   9  skipped-level   h3 -> h5   (<h5>Skips to five</h5>)
  11  duplicate-h1    occurrence #2 (<h1>Duplicate H1</h1>)
  12  skipped-level   h1 -> h3   (<h3>Jump after h1</h3>)
  13  skipped-level   h2 -> h6   (<H2 CASE> and <h6>UP</h6>, same line)
  15  duplicate-h1    occurrence #3 (<h1 id="third">)
  16  skipped-level   h2 -> h4   (<h2>a</h2><h4>b</h4>, same line)
  headings_total=12, headings_in_comments=1 (line 4, inside <!-- -->);
  <header> (line 14) NOT a heading; descent h5->h4 (line 10) NOT flagged.

good.html: 7 headings, 1 h1, 2 hidden in comments, 0 findings;
  <header>/<nav> (line 10) not headings; uppercase <H2> (line 9) audited.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "heading_order_fixture"
TOOL = HERE / "check_heading_order.py"
RUNS = HERE.parent.parent / "runs" / "heading-order"
CORPUS = RUNS / "corpus.txt"
REPORT = RUNS / "heading_order_report.md"


def _load():
    spec = importlib.util.spec_from_file_location("check_heading_order_w346",
                                                  TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["check_heading_order_w346"] = mod
    spec.loader.exec_module(mod)
    return mod


M = _load()
BAD = FIXTURE / "bad.html"
GOOD = FIXTURE / "good.html"


def _findings(path):
    result = M.audit([path])
    return [(f["line"], f["kind"]) for fr in result["files"]
            for f in fr["findings"]]


def test_bad_fixture_exact_findings():
    assert _findings(BAD) == [
        (9, "skipped-level"),
        (11, "duplicate-h1"),
        (12, "skipped-level"),
        (13, "skipped-level"),
        (15, "duplicate-h1"),
        (16, "skipped-level"),
    ]


def test_bad_fixture_stats():
    result = M.audit([BAD])
    fr = result["files"][0]
    assert fr["headings_total"] == 12
    assert fr["skipped_level"] == 4
    assert fr["duplicate_h1"] == 2
    assert fr["h1_total"] == 3
    assert fr["headings_in_comments"] == 1


def test_good_fixture_clean():
    result = M.audit([GOOD])
    assert result["files"][0]["findings"] == []
    assert result["files"][0]["headings_total"] == 7
    assert result["files"][0]["h1_total"] == 1
    assert result["files"][0]["headings_in_comments"] == 2
    assert result["files_scanned"] == 1


def test_first_heading_never_skipped(tmp_path):
    f = tmp_path / "first.html"
    f.write_text("<h3>x</h3>\n<h2>y</h2>\n", encoding="utf-8")
    assert _findings(f) == []


def test_case_insensitive_detection(tmp_path):
    f = tmp_path / "case.html"
    f.write_text("<H1>a</H1>\n<H3>b</H3>\n", encoding="utf-8")
    assert _findings(f) == [(2, "skipped-level")]


def test_header_nav_not_headings(tmp_path):
    f = tmp_path / "chrome.html"
    f.write_text("<header>x</header>\n<h1>a</h1>\n<nav>y</nav>\n"
                 "<h3>b</h3>\n", encoding="utf-8")
    result = M.audit([f])
    assert [(x["line"], x["kind"]) for x in result["files"][0]["findings"]] \
        == [(4, "skipped-level")]
    # h1 + h3 are the only headings (header/nav are not); both audited.
    assert result["files"][0]["headings_total"] == 2


def test_descent_never_flagged(tmp_path):
    f = tmp_path / "descend.html"
    f.write_text("<h1>a</h1>\n<h5>b</h5>\n<h4>c</h4>\n", encoding="utf-8")
    assert _findings(f) == [(2, "skipped-level")]


def test_duplicate_h1_first_clean_and_numbered(tmp_path):
    f = tmp_path / "dup.html"
    f.write_text("<h1>a</h1>\n<h1>b</h1>\n<h1>c</h1>\n", encoding="utf-8")
    result = M.audit([f])
    fr = result["files"][0]
    assert [(x["line"], x["kind"]) for x in fr["findings"]] \
        == [(2, "duplicate-h1"), (3, "duplicate-h1")]
    assert [x["detail"] for x in fr["findings"]] \
        == ["occurrence #2 in file", "occurrence #3 in file"]
    assert fr["h1_total"] == 3


def test_comment_hidden_headings_counted(tmp_path):
    f = tmp_path / "comment.html"
    f.write_text("<!--\n<h1>gone</h1>\n<h3>gone2</h3>\n-->\n<h2>kept</h2>\n",
                 encoding="utf-8")
    result = M.audit([f])
    fr = result["files"][0]
    assert fr["findings"] == []
    assert fr["headings_total"] == 1
    assert fr["headings_in_comments"] == 2


def test_multiple_headings_same_line(tmp_path):
    f = tmp_path / "sameline.html"
    f.write_text("<h2>a</h2><h4>b</h4>\n", encoding="utf-8")
    assert _findings(f) == [(1, "skipped-level")]


def test_audit_totals_and_file_order():
    result = M.audit([BAD, GOOD])
    assert result["files_scanned"] == 2
    assert result["headings_total"] == 19
    assert result["skipped_level"] == 4
    assert result["duplicate_h1"] == 2
    assert result["h1_total"] == 4
    assert result["headings_in_comments"] == 3
    assert result["schema"] == "l3-portfolio/check-heading-order/v1"
    assert [fr["file"] for fr in result["files"]] == [str(BAD), str(GOOD)]


def test_render_and_json_parity():
    result = M.audit([BAD])
    md = M.render_md(result)
    assert md.startswith("# check-heading-order.md\n")
    assert "schema: l3-portfolio/check-heading-order/v1" in md
    assert "headings_total: 12" in md
    assert "skipped_level: 4" in md
    assert "duplicate_h1: 2" in md
    js = json.loads(json.dumps(result))
    assert js["schema"] == result["schema"]


def test_rc_codes_and_out_parity(tmp_path, capsys):
    assert M.main([str(BAD)]) == 2
    capsys.readouterr()
    assert M.main([str(GOOD)]) == 0
    capsys.readouterr()
    assert M.main([str(tmp_path / "nope.html")]) == 1
    capsys.readouterr()
    out = tmp_path / "r.md"
    assert M.main([str(BAD), "--out", str(out)]) == 2
    written = out.read_text(encoding="utf-8")
    assert written == M.render_md(M.audit([BAD]))


def test_check_drift_mode(tmp_path, capsys):
    out = tmp_path / "r.md"
    assert M.main([str(BAD), "--out", str(out)]) == 2
    capsys.readouterr()
    assert M.main([str(BAD), "--check", str(out)]) == 0
    assert "IDENTICAL sha256=" in capsys.readouterr().out
    assert M.main([str(BAD), "--check", str(tmp_path / "gone.md")]) == 1
    capsys.readouterr()
    lines = out.read_text(encoding="utf-8").splitlines(keepends=True)
    lines[5] = "skipped_level: 999\n"
    out.write_text("".join(lines), encoding="utf-8")
    assert M.main([str(BAD), "--check", str(out)]) == 1
    captured = capsys.readouterr().out
    assert "DRIFT sha_committed=" in captured and "DRIFT" in captured
    assert "@@" in captured


def test_committed_corpus_report_in_sync():
    """Drift gate on the committed artifact: the 874-file HTML corpus must
    re-render runs/heading-order/heading_order_report.md byte-identically."""
    assert CORPUS.exists() and REPORT.exists()
    corpus = [p for p in CORPUS.read_text(encoding="utf-8").splitlines() if p]
    assert len(corpus) == 874
    assert all(Path(p).exists() for p in corpus)
    assert M.main(corpus + ["--check", str(REPORT)]) == 0
