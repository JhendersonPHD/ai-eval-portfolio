#!/usr/bin/env python3
"""test_check_img_alt_w344.py — pins for check_img_alt.py (wave 344).

Fixture line numbers are EXACT (the fixture is pinned in the same commit):

bad.md findings (sorted by line, kind, src):
  5  missing-alt        <img src="photos/team.png"> (no alt attribute)
  9  empty-alt          <img src="charts/q4.png" alt="">
  13 filename-only-alt  <img src="logo.svg" alt="logo.svg">
  17 filename-only-alt  ![screenshot](shots/shot-01.png)
  21 empty-alt          <img src="hero.webp" alt="   "> (whitespace-only)
  25 empty-alt          ![](assets/empty.png)
  29 decorative_ok      <img src="divider.svg" alt="" role="presentation">
  34/35 fenced example NOT audited; 37 inline code NOT audited.
  images_total = 7 (audited only).

good.md: 6 images, 2 decorative_ok (aria-hidden + role=none), 0 findings;
  line 13 link-not-image; line 11 single-quoted attrs; line 15 title form.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "img_alt_fixture"
TOOL = HERE / "check_img_alt.py"


def _load():
    spec = importlib.util.spec_from_file_location("check_img_alt_w344", TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["check_img_alt_w344"] = mod
    spec.loader.exec_module(mod)
    return mod


M = _load()
BAD = FIXTURE / "bad.md"
GOOD = FIXTURE / "good.md"

BAD_EXPECTED = [
    (5, "missing-alt", "photos/team.png"),
    (9, "empty-alt", "charts/q4.png"),
    (13, "filename-only-alt", "logo.svg"),
    (17, "filename-only-alt", "shots/shot-01.png"),
    (21, "empty-alt", "hero.webp"),
    (25, "empty-alt", "assets/empty.png"),
]


def _findings(path: Path):
    findings, stats = M.scan_text(path.read_text(encoding="utf-8"))
    return findings, stats


def test_bad_corpus_exact_findings():
    findings, _ = _findings(BAD)
    got = [(f["line"], f["kind"], f["src"]) for f in findings]
    assert got == BAD_EXPECTED


def test_bad_corpus_stats():
    _, stats = _findings(BAD)
    assert stats == {"images_total": 7, "missing_alt": 1, "empty_alt": 3,
                     "filename_only_alt": 2, "decorative_ok": 1}


def test_good_corpus_is_clean():
    findings, stats = _findings(GOOD)
    assert findings == []
    assert stats["images_total"] == 6
    assert stats["decorative_ok"] == 2
    assert stats["missing_alt"] == stats["empty_alt"] \
        == stats["filename_only_alt"] == 0


def test_rc_codes():
    assert M.main([str(BAD)]) == 2
    assert M.main([str(GOOD)]) == 0
    assert M.main([str(HERE / "no_such_file.md")]) == 1


def test_fenced_examples_not_audited():
    findings, _ = _findings(BAD)
    lines = {f["line"] for f in findings}
    srcs = {f["src"] for f in findings}
    assert 34 not in lines and 35 not in lines
    assert "docs/example.png" not in srcs


def test_inline_code_not_audited():
    findings, _ = _findings(BAD)
    lines = {f["line"] for f in findings}
    srcs = {f["src"] for f in findings}
    assert 37 not in lines
    assert "inline/example.png" not in srcs


def test_decorative_markers_suppress_empty_alt():
    _, stats = _findings(GOOD)
    assert stats["decorative_ok"] == 2
    assert stats["empty_alt"] == 0
    _, stats = _findings(BAD)
    assert stats["decorative_ok"] == 1  # role="presentation" at line 29


def test_whitespace_only_alt_counts_empty():
    findings, _ = _findings(BAD)
    ws = [f for f in findings if f["line"] == 21]
    assert len(ws) == 1
    assert ws[0]["kind"] == "empty-alt"
    assert ws[0]["alt"] == "   "


def test_filename_match_is_case_insensitive(tmp_path: Path):
    f = tmp_path / "ci.md"
    f.write_text('<img src="brand/LOGO.SVG" alt="logo.svg">\n',
                 encoding="utf-8")
    findings, _ = _findings(f)
    assert [(x["line"], x["kind"]) for x in findings] \
        == [(1, "filename-only-alt")]


def test_generic_words_flagged(tmp_path: Path):
    f = tmp_path / "gen.md"
    f.write_text("![photo](x.png)\n\n![Image](y.jpg)\n", encoding="utf-8")
    findings, _ = _findings(f)
    assert sorted((x["line"], x["kind"]) for x in findings) \
        == [(1, "filename-only-alt"), (3, "filename-only-alt")]


def test_extension_suffix_alt_flagged(tmp_path: Path):
    f = tmp_path / "ext.md"
    f.write_text("![chart.PNG](c.png)\n", encoding="utf-8")
    findings, _ = _findings(f)
    assert [(x["line"], x["kind"]) for x in findings] \
        == [(1, "filename-only-alt")]


def test_link_is_not_an_image(tmp_path: Path):
    f = tmp_path / "link.md"
    f.write_text("[revenue chart](charts/revenue.png)\n", encoding="utf-8")
    findings, stats = _findings(f)
    assert findings == []
    assert stats["images_total"] == 0


def test_json_schema_sort_and_determinism(tmp_path: Path, capsys):
    rc1 = M.main([str(BAD), str(GOOD), "--format", "json"])
    out1 = capsys.readouterr().out
    rc2 = M.main([str(BAD), str(GOOD), "--format", "json"])
    out2 = capsys.readouterr().out
    assert rc1 == rc2 == 2
    assert out1 == out2
    d = json.loads(out1)
    assert d["schema"] == "l3-portfolio/check-img-alt/v1"
    assert d["files_scanned"] == 2
    assert d["images_total"] == 13
    assert d["missing_alt"] == 1 and d["empty_alt"] == 3
    assert d["filename_only_alt"] == 2 and d["decorative_ok"] == 3
    all_findings = [f for fr in d["files"] for f in fr["findings"]]
    assert all_findings == sorted(
        all_findings, key=lambda f: (f["line"], f["kind"], f["src"]))


def test_out_file_parity(tmp_path: Path, capsys):
    out = tmp_path / "sub" / "report.md"
    rc = M.main([str(BAD), "--out", str(out)])
    assert rc == 2
    assert capsys.readouterr().out == ""
    text = out.read_text(encoding="utf-8")
    assert "schema: l3-portfolio/check-img-alt/v1" in text
    assert "`photos/team.png`" in text
    rc2 = M.main([str(BAD)])
    assert rc2 == 2
    assert capsys.readouterr().out == text


def test_totals_aggregate_across_files():
    result = M.audit([BAD, GOOD])
    assert result["files_scanned"] == 2
    assert result["images_total"] == 13
    assert result["missing_alt"] == 1
    assert result["empty_alt"] == 3
    assert result["filename_only_alt"] == 2
    assert result["decorative_ok"] == 3


def test_check_mode_identical(tmp_path: Path, capsys):
    report = tmp_path / "rep.md"
    rc = M.main([str(BAD), "--out", str(report)])
    assert rc == 2
    capsys.readouterr()
    rc = M.main([str(BAD), "--check", str(report)])
    out = capsys.readouterr().out
    assert rc == 0
    assert out.startswith("IDENTICAL sha256=")


def test_check_mode_drift_with_diff(tmp_path: Path, capsys):
    report = tmp_path / "rep.md"
    M.main([str(BAD), "--out", str(report)])
    stale = report.read_text(encoding="utf-8").replace(
        "missing_alt: 1", "missing_alt: 99")
    report.write_text(stale, encoding="utf-8")
    rc = M.main([str(BAD), "--check", str(report)])
    out = capsys.readouterr().out
    assert rc == 1
    assert out.startswith("---")
    assert "+++ " in out
    assert "DRIFT sha_committed=" in out and "sha_rerender=" in out


def test_check_mode_missing_target(capsys):
    rc = M.main([str(BAD), "--check", str(HERE / "no_such_report.md")])
    assert rc == 1
    assert "--check target missing" in capsys.readouterr().err


def test_check_mode_determinism(tmp_path: Path, capsys):
    report = tmp_path / "rep.md"
    M.main([str(BAD), str(GOOD), "--out", str(report)])
    rc1 = M.main([str(BAD), str(GOOD), "--check", str(report)])
    out1 = capsys.readouterr().out
    rc2 = M.main([str(BAD), str(GOOD), "--check", str(report)])
    out2 = capsys.readouterr().out
    assert rc1 == rc2 == 0
    assert out1 == out2


def test_check_mode_json_format(tmp_path: Path, capsys):
    report = tmp_path / "rep.json"
    M.main([str(BAD), "--format", "json", "--out", str(report)])
    capsys.readouterr()
    rc = M.main([str(BAD), "--format", "json", "--check", str(report)])
    assert rc == 0
    assert capsys.readouterr().out.startswith("IDENTICAL")


def test_committed_corpus_report_is_in_sync():
    """Drift gate on the committed artifact: the 170-file corpus must
    re-render runs/img-alt/img_alt_report.md byte-identically (wave 345)."""
    root = HERE.parent.parent
    corpus_file = root / "runs" / "img-alt" / "corpus.txt"
    report = root / "runs" / "img-alt" / "img_alt_report.md"
    corpus = corpus_file.read_text(encoding="utf-8").splitlines()
    assert len(corpus) == 170
    assert all(Path(p).exists() for p in corpus)
    assert M.main(corpus + ["--check", str(report)]) == 0