"""Unit tests for mm2_svg_viewbox_ok (W561): viewBox validity, root titles,
and <img> pair-vs-file-ratio reconciliation. Pure stdlib + pytest tmp_path."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

import mm2_svg_viewbox_ok as vo
from mm2_svg_viewbox_chk import DEFAULT_TOL

HERE = Path(__file__).resolve().parent


# -- scanning -----------------------------------------------------------------


def test_scan_records_roots_in_document_order():
    markup = ('<p>x</p><svg viewBox="0 0 10 10"><title>A</title></svg>'
              '<svg width="4" height="2"><svg viewBox="0 0 1 1"></svg></svg>')
    recs = vo.scan_svg_roots(markup)
    assert [r["index"] for r in recs] == [0, 1, 2]
    assert recs[0]["title_text"] == "A"
    assert recs[2]["attrs"]["viewbox"] == "0 0 1 1"


def test_scan_title_decodes_entities_and_is_first_direct_child():
    markup = ('<svg><title>a &amp; b &gt; c</title><g><title>g</title></g>'
              '<title>late</title></svg>')
    rec = vo.scan_svg_roots(markup)[0]
    assert rec["title_present"] is True
    assert rec["title_text"] == "a & b > c"


def test_scan_nested_group_title_is_not_root_title():
    rec = vo.scan_svg_roots('<svg><g><title>g</title></g></svg>')[0]
    assert rec["title_present"] is False


def test_scan_self_closing_root_has_no_title():
    rec = vo.scan_svg_roots('<svg src="a.svg"/>')[0]
    assert rec["self_closed"] is True
    assert rec["title_present"] is False


def test_scan_hidden_effective_inherits_from_non_svg_ancestor():
    markup = ('<div aria-hidden="true"><svg viewBox="0 0 2 2">'
              '<span aria-hidden="false"><svg viewBox="0 0 4 4"></svg>'
              '</span></svg></div>')
    recs = vo.scan_svg_roots(markup)
    assert recs[0]["hidden_effective"] == "true"
    assert recs[1]["hidden_effective"] == "true"  # W557 lesson


def test_title_is_rcdata_until_close():
    markup = '<svg><title>ok<img src="x.png">still</title><g></g></svg>'
    rec = vo.scan_svg_roots(markup)[0]
    assert "ok" in rec["title_text"] and "still" in rec["title_text"]


def test_scan_rejects_non_str():
    with pytest.raises(TypeError):
        vo.scan_svg_roots(b"<svg/>")  # type: ignore[arg-type]


# -- root_geometry ------------------------------------------------------------


def _rec(**attrs):
    return {"index": 0, "line": 1, "self_closed": False, "id": "",
            "role": "", "aria_hidden": "", "hidden_effective": "false",
            "label": "", "attrs": dict(attrs), "title_present": False,
            "title_text": ""}


def test_geometry_viewbox_wins_over_agreeing_size():
    g = vo.root_geometry(_rec(viewbox="0 0 100 50", width="300",
                              height="150"))
    assert g["ratio_source"] == "viewbox"
    assert g["ratio"] == 2.0
    assert g["conflict_drift"] is None  # pair 300/150 == 2.0


def test_geometry_conflict_drift_reported():
    g = vo.root_geometry(_rec(viewbox="0 0 100 50", width="100",
                              height="60"))
    assert g["ratio_source"] == "viewbox"
    assert g["conflict_drift"] is not None
    assert g["conflict_drift"] > DEFAULT_TOL


def test_geometry_unit_conversion_and_pct_pair():
    g = vo.root_geometry(_rec(width="1in", height="0.5in"))
    assert g["ratio"] == 2.0 and g["ratio_source"] == "attrs"
    gp = vo.root_geometry(_rec(width="50%", height="25%"))
    assert gp["ratio"] is None and gp["ratio_source"] == "none"


def test_geometry_no_ratio_paths():
    assert vo.root_geometry(_rec())["ratio"] is None
    assert vo.root_geometry(_rec(viewbox="0 0 0 10"))["ratio"] is None
    assert vo.root_geometry(_rec(width="10"))["ratio"] is None


# -- svg_findings VO01-VO05 -----------------------------------------------------


def _codes(findings):
    return [f["code"] for f in findings]


def test_vo01_bad_viewbox_is_error():
    rec = vo.scan_svg_roots('<svg viewBox="0 0 10"></svg>')[0]
    f = vo.svg_findings([rec])[0]
    assert f["code"] == vo.VO_BAD_VIEWBOX and f["severity"] == "error"


def test_vo02_no_intrinsic_ratio():
    recs = vo.scan_svg_roots('<svg></svg><svg width="10" height="5"></svg>')
    fs = vo.svg_findings(recs)
    assert _codes([f for f in fs if f["element"] == "svg#0"]) == [
        vo.VO_NO_RATIO, vo.VO_MISSING_TITLE]
    assert vo.VO_NO_RATIO not in _codes(
        [f for f in fs if f["element"] == "svg#1"])


def test_vo03_ratio_conflict_and_tol_boundary():
    rec = vo.scan_svg_roots('<svg viewBox="0 0 100 50" width="100" '
                            'height="52" role="img" '
                            'aria-label="x"><title>t</title></svg>')[0]
    assert _codes(vo.svg_findings([rec])) == [vo.VO_RATIO_CONFLICT]
    assert _codes(vo.svg_findings([rec], tol=0.1)) == []


def test_vo04_missing_title_decorative_exempt():
    a = vo.scan_svg_roots('<svg viewBox="0 0 2 1"></svg>')[0]
    b = vo.scan_svg_roots('<svg viewBox="0 0 2 1" aria-hidden="true"></svg>')[0]
    c = vo.scan_svg_roots('<svg viewBox="0 0 2 1" role="presentation"></svg>')[0]
    assert vo.VO_MISSING_TITLE in _codes(vo.svg_findings([a]))
    assert _codes(vo.svg_findings([b])) == []
    assert _codes(vo.svg_findings([c])) == []


def test_vo05_vacuous_and_empty_title():
    v = vo.scan_svg_roots('<svg viewBox="0 0 2 1"><title> chart </title>'
                          '</svg>')[0]
    e = vo.scan_svg_roots('<svg viewBox="0 0 2 1"><title></title></svg>')[0]
    assert _codes(vo.svg_findings([v])) == [vo.VO_VACUOUS_TITLE]
    assert _codes(vo.svg_findings([e])) == [vo.VO_VACUOUS_TITLE]


def test_findings_sorted_document_order():
    markup = ('<svg viewBox="0 0 2 1"><title>a</title></svg>'
              '<svg viewBox="bad"></svg>')
    recs = vo.scan_svg_roots(markup)
    fs = vo.svg_findings(recs)
    assert _codes(fs) == [vo.VO_BAD_VIEWBOX, vo.VO_NO_RATIO,
                          vo.VO_MISSING_TITLE]


def test_svg_findings_rejects_bad_tol():
    with pytest.raises(vo.SvgViewboxError):
        vo.svg_findings([], tol=-0.1)


# -- pairing VO06-VO07 ----------------------------------------------------------


@pytest.fixture()
def site(tmp_path):
    (tmp_path / "img").mkdir()
    (tmp_path / "img" / "c.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 50">'
        '<title>chart</title></svg>', encoding="utf-8")
    (tmp_path / "img" / "bare.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg"></svg>', encoding="utf-8")
    return tmp_path


def _imgs(markup, base, root=None, tol=DEFAULT_TOL):
    _, imgs = vo._walk(markup)
    return vo.pair_findings(imgs, base_dir=str(base), root=root, tol=tol)


def test_vo06_pair_disagrees_with_file(site):
    fs, census = _imgs('<img src="img/c.svg" width="100" height="100">',
                       site)
    f = fs[0]
    assert f["code"] == vo.VO_IMG_RATIO_MISMATCH and f["severity"] == "error"
    assert f["file_ratio"] == 2.0 and f["pair_ratio"] == 1.0
    assert census["pairs_checked"] == 1


def test_vo06_match_and_pt_units_pass(site):
    fs, _ = _imgs('<img src="img/c.svg" width="100pt" height="50pt">', site)
    assert fs == []


def test_vo07_unreserved_dimensionless(site):
    fs, census = _imgs('<img src="img/bare.svg">', site)
    assert _codes(fs) == [vo.VO_IMG_UNRESERVED]
    assert census["files_ratioless"] == 1


def test_pair_skips_non_svg_and_remote(site):
    markup = ('<img src="a.png" width="1" height="9"><img '
              'src="https://x/y.svg" width="1" height="9">'
              '<img src="data:image/svg+xml,%3Csvg/%3E" width="1" height="9">')
    fs, census = _imgs(markup, site)
    assert fs == [] and census["svg_refs"] == 0


def test_pair_missing_file_counted(site):
    fs, census = _imgs('<img src="img/none.svg" width="1" height="9">', site)
    assert fs == [] and census["files_missing"] == 1


def test_pair_absolute_src_with_root(site):
    fs, census = _imgs('<img src="/img/c.svg" width="50" height="50">',
                       site, root=str(site))
    assert _codes(fs) == [vo.VO_IMG_RATIO_MISMATCH]
    assert census["files_read"] == 1


def test_pair_absolute_src_without_root(site):
    _, census = _imgs('<img src="/img/c.svg" width="50" height="50">', site)
    assert census["files_missing"] == 1


def test_pair_data_uri_case_insensitive(site):
    _, census = _imgs('<img src="DATA:image/svg+xml,%3Csvg/%3E">', site)
    assert census["svg_refs"] == 0


def test_pair_pct_width_not_absolute(site):
    # file has ratio; img declares relative pair -> no pair, no error
    fs, _ = _imgs('<img src="img/c.svg" width="50%" height="25%">', site)
    assert fs == []


def test_pair_tol_wiggle(site):
    (site / "img" / "w.svg").write_text(
        '<svg viewBox="0 0 100 50"/>', encoding="utf-8")
    fs, _ = _imgs('<img src="img/w.svg" width="100" height="51">', site)
    assert fs == []  # drift 1/101 ~= 0.99% <= 2%
    fs2, _ = _imgs('<img src="img/w.svg" width="100" height="48">', site)
    assert _codes(fs2) == [vo.VO_IMG_RATIO_MISMATCH]


def test_pair_query_fragment_and_percent_encoded(site):
    fs, _ = _imgs('<img src="img/c.svg?v=2#x" width="30" height="30">', site)
    assert _codes(fs) == [vo.VO_IMG_RATIO_MISMATCH]
    _, c2 = _imgs('<img src="img/c%2Esvg" width="30" height="30">', site)
    assert c2["files_read"] == 1


def test_pair_uses_injected_reader(site):
    calls = []

    def reader(p: Path):
        calls.append(str(p))
        return '<svg viewBox="0 0 10 10"></svg>'
    _, imgs = vo._walk('<img src="img/c.svg" width="30" height="10">')
    fs, _ = vo.pair_findings(imgs, base_dir=str(site), read_file=reader)
    assert _codes(fs) == [vo.VO_IMG_RATIO_MISMATCH] and len(calls) == 1


def test_pair_cache_single_read(site):
    calls = []

    def reader(p: Path):
        calls.append(str(p))
        return '<svg viewBox="0 0 10 10"></svg>'
    _, imgs = vo._walk('<img src="img/c.svg" width="10" height="10">'
                       '<img src="img/c.svg" width="10" height="30">')
    fs, _ = vo.pair_findings(imgs, base_dir=str(site), read_file=reader)
    assert len(calls) == 1 and len(fs) == 1


def test_unescape_percent_and_backslash():
    assert vo._unquote("a%20b") == "a b"
    assert vo._unquote("a\\b") == "a/b"
    assert vo._unquote("%FF") == "ÿ"  # latin-1 fallback on bad utf-8
    assert vo._unquote("plain") == "plain"


# -- reports / files ------------------------------------------------------------


def test_inspect_markup_html_shape(site):
    markup = ('<svg viewBox="0 0 2 1"><title>t</title></svg>'
              '<img src="img/c.svg" width="100" height="100">')
    rep = vo.inspect_markup(markup, source="p.html", base_dir=str(site))
    assert rep["schema"] == vo.SCHEMA and rep["kind"] == "html"
    assert rep["roots"] == 1 and rep["informative"] == 1
    assert rep["counts"]["errors"] == 1
    assert rep["ok"] is False
    codes = _codes(rep["findings"])
    assert vo.VO_MISSING_TITLE not in codes
    assert vo.VO_IMG_RATIO_MISMATCH in codes


def test_inspect_markup_svg_file_skips_imgs(site):
    text = (site / "img" / "c.svg").read_text(encoding="utf-8")
    rep = vo.inspect_markup(text, source=str(site / "img" / "c.svg"))
    assert rep["kind"] == "svg"
    assert _codes(rep["findings"]) == [vo.VO_VACUOUS_TITLE]


def test_inspect_markup_rejects_bad_inputs():
    with pytest.raises(TypeError):
        vo.inspect_markup(1)  # type: ignore[arg-type]
    with pytest.raises(vo.SvgViewboxError):
        vo.inspect_markup("<svg></svg>", tol=True)


def test_inspect_path_and_unreadable(tmp_path):
    p = tmp_path / "a.html"
    p.write_text('<svg viewBox="0 0 4 2"><title>ok</title></svg>',
                 encoding="utf-8")
    rep = vo.inspect_path(str(p))
    assert rep["ok"] and rep["roots"] == 1
    agg = vo.inspect_files([str(p), str(tmp_path / "missing.html")])
    assert agg["unreadable"] == [str(tmp_path / "missing.html")]
    assert agg["ok"] is False
    with pytest.raises(OSError):
        vo.inspect_path(str(tmp_path / "missing.html"))


def test_format_report_lines(site):
    rep = vo.inspect_markup('<img src="img/c.svg" width="9" height="9">',
                            source="p.html", base_dir=str(site))
    lines = vo.format_report(rep)
    assert any("VO06_img_pair_ratio_mismatch" in ln for ln in lines)
    assert "FAIL" in lines[-1]


def test_json_round_trip(site):
    agg = vo.inspect_files([str(site / "img" / "c.svg")])
    assert json.loads(json.dumps(agg))["totals"]["warnings"] == 1


def test_determinism(site):
    args = (str(site / "img" / "c.svg"), str(site / "img" / "bare.svg"))
    a = json.dumps(vo.inspect_files(args), sort_keys=True)
    b = json.dumps(vo.inspect_files(args), sort_keys=True)
    assert a == b


def test_empty_markup():
    rep = vo.inspect_markup("", source="x.html")
    assert rep["roots"] == 0 and rep["ok"] and rep["findings"] == []


# -- CLI ------------------------------------------------------------------------


def test_cli_files_quiet_json(site, capsys):
    rc = vo.main(["--file", str(site / "img" / "c.svg"), "--quiet"])
    assert rc == 0
    assert "0 error(s), 1 warning(s)" in capsys.readouterr().out
    rc = vo.main(["--file", str(site / "img" / "c.svg"), "--json"])
    assert rc == 0
    assert json.loads(capsys.readouterr().out)["schema"] == vo.SCHEMA


def test_cli_img_page_fails_on_vo06(site, capsys):
    page = site / "p.html"
    page.write_text('<img src="img/c.svg" width="9" height="9">',
                    encoding="utf-8")
    assert vo.main(["--file", str(page)]) == 1
    out = capsys.readouterr().out
    assert "VO06_img_pair_ratio_mismatch" in out and "FAIL" in out


def test_cli_no_files_and_bad_tol():
    assert vo.main([]) == 2
    assert vo.main(["--file", "x", "--tol", "-1"]) == 2


def test_cli_unreadable_is_2(tmp_path, capsys):
    assert vo.main(["--file", str(tmp_path / "nope.html")]) == 2
    assert "unreadable" in capsys.readouterr().err


def test_cli_subprocess_rc(site):
    page = site / "q.html"
    page.write_text('<svg viewBox="0 0 2 1"><title>real chart</title></svg>',
                    encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(HERE / "mm2_svg_viewbox_ok.py"),
         "--file", str(page)],
        capture_output=True, text=True, cwd=str(HERE), timeout=60)
    assert proc.returncode == 0
    assert "PASS" in proc.stdout
