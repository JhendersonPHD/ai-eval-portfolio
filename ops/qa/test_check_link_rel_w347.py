#!/usr/bin/env python3
"""test_check_link_rel_w347.py — pins for check_link_rel.py (wave 347).

Fixture line numbers are EXACT (fixtures pinned in the same commit):

bad.html findings (sorted by line, kind):
   5  missing-rel      (<a href=no-rel target=_blank>, no rel at all)
   6  missing-referrer (rel="noopener" only)
   7  missing-noopener (rel="noreferrer" only)
  10  missing-rel      (<A ... TARGET="_BLANK">, case-insensitive)
  11  missing-referrer (rel="NOOPENER external" — upper noopener + extra
                       token counts as having noopener; noreferrer missing)
  12  missing-referrer (second of two blank tags on one line)
  12  missing-rel      (first of two blank tags on one line)
  links_total=9, target_blank_total=8, links_in_comments=1 (line 4);
  plain <a> without target (line 9) counted but never flagged.

good.html: 7 links, 5 target=_blank, 1 hidden in comment, 0 findings;
  REL="noopener noreferrer" (line 5), single-quoted rel (line 6),
  padded tokens (line 8) all clean; header/nav chrome (line 9) audited.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "link_rel_fixture"
TOOL = HERE / "check_link_rel.py"
RUNS = HERE.parent.parent / "runs" / "link-rel"
CORPUS = RUNS / "corpus.txt"
REPORT = RUNS / "link_rel_report.md"


def _load():
    spec = importlib.util.spec_from_file_location("check_link_rel_w347",
                                                  TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["check_link_rel_w347"] = mod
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
        (5, "missing-rel"),
        (6, "missing-referrer"),
        (7, "missing-noopener"),
        (10, "missing-rel"),
        (11, "missing-referrer"),
        (12, "missing-referrer"),
        (12, "missing-rel"),
    ]


def test_bad_fixture_stats():
    result = M.audit([BAD])
    fr = result["files"][0]
    assert fr["links_total"] == 9
    assert fr["target_blank_total"] == 8
    assert fr["missing_rel"] == 3
    assert fr["missing_noopener"] == 1
    assert fr["missing_referrer"] == 3
    assert fr["links_in_comments"] == 1


def test_good_fixture_clean():
    result = M.audit([GOOD])
    assert result["files"][0]["findings"] == []
    assert result["files_scanned"] == 1
    fr = result["files"][0]
    assert fr["links_total"] == 7
    assert fr["target_blank_total"] == 5
    assert fr["links_in_comments"] == 1


def test_case_insensitive_target_and_attrs(tmp_path):
    f = tmp_path / "case.html"
    f.write_text('<A HREF="https://x.example" TARGET="_BLANK">u</A>\n',
                 encoding="utf-8")
    assert _findings(f) == [(1, "missing-rel")]


def test_rel_tokens_case_insensitive_and_extra(tmp_path):
    f = tmp_path / "rel.html"
    f.write_text('<a href="x" target="_blank" rel="NOOPENER External">y</a>\n',
                 encoding="utf-8")
    assert _findings(f) == [(1, "missing-referrer")]


def test_noreferrer_only_flagged_missing_noopener(tmp_path):
    f = tmp_path / "nr.html"
    f.write_text('<a href="x" target="_blank" rel="noreferrer">y</a>\n',
                 encoding="utf-8")
    assert _findings(f) == [(1, "missing-noopener")]


def test_noopener_only_flagged_missing_referrer(tmp_path):
    f = tmp_path / "ne.html"
    f.write_text('<a href="x" target="_blank" rel="noopener">y</a>\n',
                 encoding="utf-8")
    assert _findings(f) == [(1, "missing-referrer")]


def test_both_tokens_clean(tmp_path):
    f = tmp_path / "both.html"
    f.write_text('<a href="x" target="_blank" rel="noopener noreferrer">y</a>\n',
                 encoding="utf-8")
    assert _findings(f) == []


def test_missing_rel_when_no_rel(tmp_path):
    f = tmp_path / "norel.html"
    f.write_text('<a href="x" target="_blank">y</a>\n', encoding="utf-8")
    assert _findings(f) == [(1, "missing-rel")]


def test_comment_hidden_links_counted(tmp_path):
    f = tmp_path / "cmt.html"
    f.write_text('<!-- <a href="x" target="_blank">h</a> -->\n'
                 '<a href="y" target="_blank">v</a>\n', encoding="utf-8")
    result = M.audit([f])
    fr = result["files"][0]
    assert fr["links_in_comments"] == 1
    assert fr["links_total"] == 1
    assert _findings(f) == [(2, "missing-rel")]


def test_multiple_blank_links_same_line(tmp_path):
    f = tmp_path / "two.html"
    f.write_text('<a href="x" target="_blank">a</a>'
                 '<a href="y" target="_blank" rel="noopener">b</a>\n',
                 encoding="utf-8")
    assert _findings(f) == [(1, "missing-referrer"), (1, "missing-rel")]


def test_abbr_article_aside_not_links(tmp_path):
    f = tmp_path / "chrome.html"
    f.write_text('<article><abbr title="t">A</abbr><aside>x</aside>'
                 "</article>\n", encoding="utf-8")
    result = M.audit([f])
    assert result["files"][0]["links_total"] == 0
    assert _findings(f) == []


def test_no_target_never_flagged(tmp_path):
    f = tmp_path / "plain.html"
    f.write_text('<a href="https://x.example">plain</a>\n'
                 '<a href="y" rel="noopener">also plain</a>\n',
                 encoding="utf-8")
    result = M.audit([f])
    assert result["files"][0]["links_total"] == 2
    assert result["files"][0]["target_blank_total"] == 0
    assert _findings(f) == []


def test_audit_totals_and_file_order():
    result = M.audit([BAD, GOOD])
    assert result["files_scanned"] == 2
    assert result["links_total"] == 16
    assert result["target_blank_total"] == 13
    assert result["missing_rel"] == 3
    assert result["missing_noopener"] == 1
    assert result["missing_referrer"] == 3
    assert result["links_in_comments"] == 2
    assert [fr["file"] for fr in result["files"]] == [str(BAD), str(GOOD)]


def test_render_and_json_parity():
    result = M.audit([BAD])
    md = M.render_md(result)
    assert "## Findings" in md
    assert "missing-rel" in md
    assert "missing-noopener" in md
    assert "missing-referrer" in md
    js = json.loads(json.dumps(result, indent=2, sort_keys=True) + "\n")
    assert js["schema"] == result["schema"]
    assert js["schema"] == "l3-portfolio/check-link-rel/v1"


def test_rc_codes_and_out_parity(tmp_path, capsys):
    assert M.main([str(BAD)]) == 2
    assert M.main([str(GOOD)]) == 0
    out = tmp_path / "r.md"
    assert M.main([str(BAD), "--out", str(out)]) == 2
    written = out.read_text(encoding="utf-8")
    assert written == M.render_md(M.audit([BAD]))


def test_check_drift_mode(tmp_path, capsys):
    out = tmp_path / "r.md"
    assert M.main([str(BAD), "--out", str(out)]) == 2
    assert M.main([str(BAD), "--check", str(out)]) == 0
    assert "IDENTICAL" in capsys.readouterr().out
    out.write_text(out.read_text(encoding="utf-8").replace(
        "missing_rel: 3", "missing_rel: 99"), encoding="utf-8")
    capsys.readouterr()
    assert M.main([str(BAD), "--check", str(out)]) == 1
    captured = capsys.readouterr().out
    assert "DRIFT" in captured and "@@" in captured


def test_committed_corpus_report_in_sync():
    """Drift gate on the committed artifact: the 877-file HTML corpus must
    re-render byte-identically to the committed report."""
    corpus = [line for line in
              CORPUS.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(corpus) == 877
    assert M.main(corpus + ["--check", str(REPORT)]) == 0
