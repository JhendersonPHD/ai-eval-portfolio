"""Behavior tests for tools/build_prompt_diff.py — the wave-308 diff viewer.

Laws under test (one test per behavior):
  * default built-in synthetic prompt pair renders rc 0 with the dark-theme
    snippet: section.pdx, embedded <style>, #101418 background, ONE table,
    exactly TWO hunk rows
  * zero CDN law: no <link>, no src=, no @import, no "cdn" substring
  * default-pair stats law: added=3 removed=1 changed=3 hunks=2
  * hunk header law: "@@ -1,14 +1,16 @@" and "@@ -20,6 +22,6 @@"
  * skip-row law: exactly one "... 5 unchanged lines" row between hunks
  * merge law: unchanged gap <= 2*context merges into ONE hunk (gap 6)
  * split law: gap 7 (> 2*context) splits into TWO hunks + skip row (1 line)
  * identical templates -> rc 2, zero rows, "No differences" notice, no table
  * row taxonomy: equal/del/ins/chg; del rows carry no new-side fields,
    ins rows carry no old-side fields, equal/chg rows carry both
  * per-side line numbering: 1-based, strictly increasing, no duplicates,
    starts at 1 on both sides
  * html escaping of <, &, quotes in every text cell
  * --before/--after file inputs; --before-label/--after-label land in
    <th scope="col"> headers (exactly two col-scoped th)
  * --title override; default title carries both labels
  * rc laws: 1 = unreadable input / negative --context; 2 = identical
  * --context 0 emits no leading context; header count-omission law
    (count 1 -> "@@ -2 +2 @@" per the difflib.unified_diff rule)
  * --out writes the file and leaves stdout empty
  * --report payload JSON on stderr: schema/counts/hunks/identical/html_sha256
    (sha over the stdout snippet)
  * determinism: two renders byte-identical
  * empty templates: "" vs "" identical rc 2; "" vs 2 lines -> all-ins hunk
  * replace pairing law: min-length pairs become chg rows, unpaired tails
    become del/ins rows (stats + row fields exact)
  * importable API shape: stats keys exact, every row a dict with "kind"

Fixtures are tmp_path-only (no live-census pin); the tool is loaded via a
unique importlib spec per the suite's basename-collision law.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

REPO = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "w308_build_prompt_diff", REPO / "tools" / "build_prompt_diff.py")
pdh = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pdh)

diff_rows = pdh.diff_rows
render = pdh.render
main = pdh.main


# ------------------------------------------------------------ default law


def test_default_render_rc0_dark_theme_and_two_hunks(capsys):
    assert main([]) == 0
    out = capsys.readouterr().out
    assert 'class="pdx"' in out
    assert "<style>" in out
    assert "#101418" in out
    assert out.count("<table") == 1
    assert out.count('class="pdx-hunkrow"') == 2


def test_zero_cdn_law(capsys):
    main([])
    out = capsys.readouterr().out.lower()
    assert "<link" not in out
    assert "src=" not in out
    assert "@import" not in out
    assert "cdn" not in out


def test_default_diff_stats_and_hunk_headers():
    rows, stats = pdh.diff_rows(
        pdh.DEFAULT_BEFORE_TEMPLATE, pdh.DEFAULT_AFTER_TEMPLATE)
    assert stats == {"added": 3, "removed": 1, "changed": 3,
                     "hunks": 2, "identical": False}
    headers = [r["header"] for r in rows if r["kind"] == "hunk"]
    assert headers == ["@@ -1,14 +1,16 @@", "@@ -20,6 +22,6 @@"]


def test_skip_row_law():
    rows, _ = pdh.diff_rows(pdh.DEFAULT_BEFORE_TEMPLATE,
                            pdh.DEFAULT_AFTER_TEMPLATE)
    skips = [r for r in rows if r["kind"] == "skip"]
    assert len(skips) == 1
    assert skips[0]["count"] == 5


# ------------------------------------------------------------ hunk laws


def test_merge_law_gap_le_2context():
    a = "\n".join(["A", "1", "2", "3", "4", "5", "6", "B"]) + "\n"
    b = "\n".join(["A2", "1", "2", "3", "4", "5", "6", "B2"]) + "\n"
    rows, stats = pdh.diff_rows(a, b, context=3)
    assert stats["hunks"] == 1
    assert not [r for r in rows if r["kind"] == "skip"]


def test_split_law_gap_gt_2context():
    a = "\n".join(["A", "1", "2", "3", "4", "5", "6", "7", "B"]) + "\n"
    b = "\n".join(["A2", "1", "2", "3", "4", "5", "6", "7", "B2"]) + "\n"
    rows, stats = pdh.diff_rows(a, b, context=3)
    assert stats["hunks"] == 2
    skips = [r for r in rows if r["kind"] == "skip"]
    assert len(skips) == 1
    assert skips[0]["count"] == 1


def test_identical_templates_rc2_and_notice(tmp_path, capsys):
    p = tmp_path / "t.txt"
    p.write_text("same\n", encoding="utf-8")
    assert main(["--before", str(p), "--after", str(p)]) == 2
    out = capsys.readouterr().out
    assert "No differences" in out
    assert "<table" not in out
    rows, stats = pdh.diff_rows("same\n", "same\n")
    assert rows == []
    assert stats["identical"] is True


# ------------------------------------------------------------ row laws


def test_row_taxonomy_and_side_law():
    rows, _ = pdh.diff_rows(pdh.DEFAULT_BEFORE_TEMPLATE,
                            pdh.DEFAULT_AFTER_TEMPLATE)
    kinds = {r["kind"] for r in rows}
    assert kinds == {"hunk", "skip", "equal", "del", "ins", "chg"}
    for r in rows:
        if r["kind"] == "del":
            assert r["new_no"] is None and r["new_text"] is None
        elif r["kind"] == "ins":
            assert r["old_no"] is None and r["old_text"] is None
        elif r["kind"] in ("equal", "chg"):
            assert r["old_no"] and r["new_no"]


def test_line_numbering_law():
    rows, _ = pdh.diff_rows(pdh.DEFAULT_BEFORE_TEMPLATE,
                            pdh.DEFAULT_AFTER_TEMPLATE)
    old_nos = [r.get("old_no") for r in rows if r.get("old_no") is not None]
    new_nos = [r.get("new_no") for r in rows if r.get("new_no") is not None]
    assert old_nos == sorted(set(old_nos))
    assert new_nos == sorted(set(new_nos))
    assert old_nos[:1] == [1] and new_nos[:1] == [1]


def test_html_escaping():
    rows, stats = pdh.diff_rows('a <b> & "c"\n', 'a <b> & "d"\n')
    snippet = render(rows, stats)
    assert "&lt;b&gt;" in snippet
    assert "&amp;" in snippet
    assert "<b> &" not in snippet


def test_replace_pairing_law():
    rows, stats = pdh.diff_rows("1\n2\n3\n", "1\nX\nY\nZ\n")
    assert stats == {"added": 1, "removed": 0, "changed": 2,
                     "hunks": 1, "identical": False}
    chg = [r for r in rows if r["kind"] == "chg"]
    dels = [r for r in rows if r["kind"] == "del"]
    inss = [r for r in rows if r["kind"] == "ins"]
    assert [(r["old_no"], r["new_no"]) for r in chg] == [(2, 2), (3, 3)]
    assert dels == []
    assert [r["new_no"] for r in inss] == [4]
    rows3, stats3 = pdh.diff_rows("1\n2\n3\n4\n", "1\nX\n")
    assert stats3 == {"added": 0, "removed": 2, "changed": 1,
                      "hunks": 1, "identical": False}
    assert [r["old_no"] for r in rows3 if r["kind"] == "del"] == [3, 4]


def test_gutter_sign_law(capsys):
    main([])
    out = capsys.readouterr().out
    for sign in ("-", "+", "~"):
        assert '<span class="pdx-g">%s</span>' % sign in out
    assert '<span class="pdx-g"> </span>' in out


# ------------------------------------------------------------ CLI laws


def test_file_inputs_labels_and_th_scope(tmp_path, capsys):
    b = tmp_path / "b.txt"
    b.write_text("one\n", encoding="utf-8")
    a = tmp_path / "a.txt"
    a.write_text("two\n", encoding="utf-8")
    assert main(["--before", str(b), "--after", str(a),
                 "--before-label", "OLD", "--after-label", "NEW"]) == 0
    out = capsys.readouterr().out
    assert '<th scope="col">OLD</th>' in out
    assert '<th scope="col">NEW</th>' in out
    assert out.count('<th scope="col"') == 2


def test_title_law(tmp_path, capsys):
    b = tmp_path / "b.txt"
    b.write_text("one\n", encoding="utf-8")
    a = tmp_path / "a.txt"
    a.write_text("two\n", encoding="utf-8")
    assert main(["--before", str(b), "--after", str(a),
                 "--title", "My diff"]) == 0
    assert "My diff" in capsys.readouterr().out


def test_default_title_carries_labels(capsys):
    main([])
    out = capsys.readouterr().out
    assert "baseline v1" in out and "candidate v2" in out


def test_unreadable_input_rc1(tmp_path, capsys):
    assert main(["--before", str(tmp_path / "nope.txt")]) == 1
    assert "nope.txt" in capsys.readouterr().err


def test_negative_context_rc1(capsys):
    assert main(["--context", "-1"]) == 1
    assert "--context" in capsys.readouterr().err


def test_context_zero_law():
    rows, stats = pdh.diff_rows(
        pdh.DEFAULT_BEFORE_TEMPLATE, pdh.DEFAULT_AFTER_TEMPLATE, context=0)
    assert stats["hunks"] > 1
    eq_texts = [r["old_text"] for r in rows if r["kind"] == "equal"]
    assert "## Task" not in eq_texts


def test_header_count_omission_law():
    rows, _ = pdh.diff_rows("x\ny\nz\n", "x\nY\nz\n", context=0)
    headers = [r["header"] for r in rows if r["kind"] == "hunk"]
    assert headers == ["@@ -2 +2 @@"]


def test_out_file_writes_and_stdout_empty(tmp_path, capsys):
    p = tmp_path / "s.html"
    assert main(["--out", str(p)]) == 0
    assert capsys.readouterr().out == ""
    assert p.read_text(encoding="utf-8").startswith("<section")


def test_report_payload(capsys):
    assert main(["--report"]) == 0
    cap = capsys.readouterr()
    payload = json.loads(cap.err)
    assert payload["schema"] == "l3-portfolio/prompt-diff-html/v1"
    assert payload["added"] == 3 and payload["removed"] == 1
    assert payload["changed"] == 3
    assert payload["hunks"] == 2 and payload["identical"] is False
    assert payload["html_sha256"] == hashlib.sha256(
        cap.out.encode("utf-8")).hexdigest()


def test_determinism(capsys):
    main([])
    first = capsys.readouterr().out
    main([])
    second = capsys.readouterr().out
    assert first == second


def test_empty_templates(tmp_path):
    e = tmp_path / "e.txt"
    e.write_text("", encoding="utf-8")
    assert main(["--before", str(e), "--after", str(e)]) == 2
    rows, stats = pdh.diff_rows("", "")
    assert rows == [] and stats["identical"] is True
    rows2, stats2 = pdh.diff_rows("", "x\ny\n")
    assert stats2 == {"added": 2, "removed": 0, "changed": 0,
                      "hunks": 1, "identical": False}
    assert all(r["kind"] in ("hunk", "ins") for r in rows2)
    assert sum(1 for r in rows2 if r["kind"] == "ins") == 2


def test_importable_api_shape():
    rows, stats = pdh.diff_rows("a\n", "b\n")
    assert set(stats) == {"added", "removed", "changed", "hunks",
                          "identical"}
    assert all(isinstance(r, dict) and "kind" in r for r in rows)
