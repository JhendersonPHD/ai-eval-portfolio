"""Unit tests for mm2_font_preload_ok (W562): engine-accepted font preload
``type``, credentials-mode match, head placement and media gating.
Pure stdlib + pytest tmp_path."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

import mm2_font_preload_ok as fp

HERE = Path(__file__).resolve().parent

GOOD = ('<link rel="preload" as="font" type="font/woff2" '
        'crossorigin href="/f.woff2">')


def page(body: str, head: str = "") -> str:
    return "<html><head>%s</head><body>%s</body></html>" % (head, body)


# -- population ---------------------------------------------------------------


def test_scan_keeps_only_preload_font_links():
    markup = page(
        '<link rel="stylesheet" href="a.css">'
        '<link rel="preload" as="image" href="a.png">'
        '<link rel="preload" as="style" href="a.css">',
        head=GOOD)
    recs = fp.scan_font_preloads(markup)
    assert len(recs) == 1
    assert recs[0]["href"] == "/f.woff2"


def test_scan_rel_and_as_are_ascii_case_insensitive():
    recs = fp.scan_font_preloads('<link REL="PRELOAD" AS="FONT" href="f.woff2">')
    assert len(recs) == 1


def test_scan_rel_token_list_membership():
    recs = fp.scan_font_preloads(
        '<link rel="preload stylesheet" as="font" href="f.woff2">')
    assert len(recs) == 1


def test_scan_rejects_modulepreload_and_prefetch():
    recs = fp.scan_font_preloads(
        '<link rel="modulepreload" as="font" href="a">'
        '<link rel="prefetch" as="font" href="b">')
    assert recs == []


def test_scan_requires_as_font():
    assert fp.scan_font_preloads('<link rel="preload" href="f.woff2">') == []


def test_scan_document_order_and_positions():
    markup = ('<head><link rel="preload" as="font" href="a"></head>'
              '<body><link rel="preload" as="font" href="b"></body>')
    recs = fp.scan_font_preloads(markup)
    assert [r["href"] for r in recs] == ["a", "b"]
    assert [r["index"] for r in recs] == [0, 1]
    assert (recs[0]["line"], recs[0]["col"]) < (recs[1]["line"], recs[1]["col"])


def test_scan_first_occurrence_wins_on_duplicate_attrs():
    rec = fp.scan_font_preloads(
        '<link rel="preload" as="font" type="font/woff2" '
        'type="font/ttf" href="f.woff2">')[0]
    assert rec["attrs"]["type"] == "font/woff2"
    assert rec["duplicate_attrs"] == 1


def test_scan_self_closing_link_is_recorded():
    rec = fp.scan_font_preloads(
        '<link rel="preload" as="font" href="f.woff2"/>')[0]
    assert rec["self_closed"] is True


def test_scan_non_str_raises():
    with pytest.raises(TypeError):
        fp.scan_font_preloads(b"<link>")


def test_scan_in_head_flag_tracks_ancestry():
    markup = page('<link rel="preload" as="font" href="b">',
                  head='<link rel="preload" as="font" href="a">')
    recs = fp.scan_font_preloads(markup)
    assert recs[0]["in_head"] is True
    assert recs[1]["in_head"] is False
    assert recs[1]["in_body"] is True


# -- type_verdict -------------------------------------------------------------


@pytest.mark.parametrize("value", ["font/woff", "font/woff2", "font/otf",
                                   "font/ttf", "font/sfnt", "FONT/WOFF2",
                                   "font/WOFF"])
def test_type_verdict_accepts_engine_subtypes(value):
    assert fp.type_verdict(value)["verdict"] == "supported"


@pytest.mark.parametrize("value", [
    "font/truetype", "font/opentype", "font/eot", "font/svg",
    "font/woff3", "font/collection", "font/x-woff2", "font/",
    "fonts/woff2", "text/css", "image/png", "font",
])
def test_type_verdict_rejects_unaccepted_mimes(value):
    v = fp.type_verdict(value)
    assert v["verdict"] == "unsupported"
    assert v["supported"] is False


@pytest.mark.parametrize("value", [
    "application/font-woff", "application/x-font-ttf",
    "application/vnd.ms-fontobject", "application/woff2",
])
def test_type_verdict_flags_legacy_aliases(value):
    v = fp.type_verdict(value)
    assert v["verdict"] == "legacy_alias"
    assert v["legacy"] is True


@pytest.mark.parametrize("value", [
    "font/woff2; charset=utf-8", "font/woff2 ", " font/woff2",
    "font/ woff2", "font/woff2;",
])
def test_type_verdict_flags_parameters_and_padding(value):
    v = fp.type_verdict(value)
    assert v["verdict"] == "parameters"
    assert v["has_params"] is True


def test_type_verdict_absent_and_empty():
    assert fp.type_verdict(None)["verdict"] == "absent"
    assert fp.type_verdict(None)["present"] is False
    assert fp.type_verdict("")["verdict"] == "empty"
    assert fp.type_verdict("   ")["verdict"] == "empty"


def test_type_verdict_is_deterministic():
    a = fp.type_verdict("font/WOFF2")
    b = fp.type_verdict("font/WOFF2")
    assert a == b


# -- media_verdict ------------------------------------------------------------


@pytest.mark.parametrize("value", [
    None, "", "   ", "screen", "all", "not print",
    "screen and (min-width: 600px)", "(min-width: 600px)",
    "print, screen", "screen, print", "only screen",
    "unknowntype", "(min-width: 600px), print",
])
def test_media_verdict_keeps_possibly_matching(value):
    assert fp.media_verdict(value)["can_match_screen"] is True


@pytest.mark.parametrize("value", [
    "print", "only print", "not screen", "speech", "tty", "projection",
    "print, speech", "only tv", "not all",
    "print and (min-width: 600px)",
])
def test_media_verdict_flags_screen_excluding(value):
    v = fp.media_verdict(value)
    assert v["can_match_screen"] is False
    assert v["present"] is True


def test_media_verdict_ignores_commas_inside_parentheses():
    v = fp.media_verdict("(min-width: 100px), print")
    assert v["queries"] == ["(min-width: 100px)", "print"]
    assert v["can_match_screen"] is True


# -- findings -----------------------------------------------------------------


def codes(markup: str):
    rep = fp.inspect_markup(markup)
    return [f["code"] for f in rep["findings"]]


def test_clean_hint_has_no_findings():
    rep = fp.inspect_markup(page("", head=GOOD))
    assert rep["findings"] == []
    assert rep["ok"] is True
    assert rep["font_preloads"] == 1


def test_fp01_unsupported_type_is_error():
    rep = fp.inspect_markup(page("", head=(
        '<link rel="preload" as="font" type="font/truetype" '
        'crossorigin href="/f.ttf">')))
    assert [f["code"] for f in rep["findings"]] == [fp.FP_TYPE_UNSUPPORTED]
    assert rep["findings"][0]["severity"] == "error"
    assert rep["ok"] is False


def test_fp01_fires_for_font_collection():
    assert fp.FP_TYPE_UNSUPPORTED in codes(page("", head=(
        '<link rel="preload" as="font" type="font/collection" '
        'crossorigin href="/f.ttc">')))


def test_fp02_legacy_alias_is_error():
    rep = fp.inspect_markup(page("", head=(
        '<link rel="preload" as="font" type="application/font-woff" '
        'crossorigin href="/f.woff">')))
    assert [f["code"] for f in rep["findings"]] == [fp.FP_TYPE_LEGACY]
    assert rep["counts"]["errors"] == 1


def test_fp03_parameters_is_error():
    rep = fp.inspect_markup(page("", head=(
        '<link rel="preload" as="font" type="font/woff2; charset=utf-8" '
        'crossorigin href="/f.woff2">')))
    assert [f["code"] for f in rep["findings"]] == [fp.FP_TYPE_PARAMETERS]


def test_fp03_takes_precedence_over_legacy_and_unsupported():
    rep = fp.inspect_markup(page("", head=(
        '<link rel="preload" as="font" type="application/font-woff; x=1" '
        'crossorigin href="/f.woff">')))
    assert [f["code"] for f in rep["findings"]] == [fp.FP_TYPE_PARAMETERS]


def test_fp04_use_credentials_is_error():
    rep = fp.inspect_markup(page("", head=(
        '<link rel="preload" as="font" type="font/woff2" '
        'crossorigin="use-credentials" href="/f.woff2">')))
    assert [f["code"] for f in rep["findings"]] == [fp.FP_CREDENTIALS]
    assert rep["ok"] is False


def test_fp04_bare_and_anonymous_crossorigin_pass():
    for attr in ('crossorigin', 'crossorigin=""', 'crossorigin="anonymous"',
                 'crossorigin="ANONYMOUS"'):
        rep = fp.inspect_markup(page("", head=(
            '<link rel="preload" as="font" type="font/woff2" %s '
            'href="/f.woff2">' % attr)))
        assert rep["findings"] == [], attr


def test_fp04_does_not_double_report_invalid_keyword():
    rep = fp.inspect_markup(page("", head=(
        '<link rel="preload" as="font" type="font/woff2" '
        'crossorigin="usecredential" href="/f.woff2">')))
    assert fp.FP_CREDENTIALS not in [f["code"] for f in rep["findings"]]
    assert rep["census"]["crossorigin_invalid_keyword"] == 1


def test_fp05_outside_head_is_warning():
    rep = fp.inspect_markup(page(
        '<link rel="preload" as="font" type="font/woff2" crossorigin '
        'href="/f.woff2">', head="<title>t</title>"))
    assert [f["code"] for f in rep["findings"]] == [fp.FP_NOT_IN_HEAD]
    assert rep["findings"][0]["severity"] == "warning"
    assert rep["ok"] is True


def test_fp05_silent_on_headless_fragment():
    rep = fp.inspect_markup(GOOD)
    assert rep["findings"] == []


def test_fp06_media_excluding_screen_is_warning():
    rep = fp.inspect_markup(page("", head=(
        '<link rel="preload" as="font" type="font/woff2" crossorigin '
        'media="print" href="/f.woff2">')))
    assert [f["code"] for f in rep["findings"]] == [fp.FP_MEDIA_EXCLUDES]
    assert rep["counts"]["warnings"] == 1


def test_multiple_laws_stack_on_one_link():
    rep = fp.inspect_markup(page("", head=(
        '<link rel="preload" as="font" type="font/eot" '
        'crossorigin="use-credentials" media="print" href="/f.eot">')))
    assert sorted(f["code"] for f in rep["findings"]) == sorted([
        fp.FP_TYPE_UNSUPPORTED, fp.FP_CREDENTIALS, fp.FP_MEDIA_EXCLUDES])
    assert rep["counts"]["errors"] == 2


def test_findings_sorted_and_deterministic():
    markup = page(
        '<link rel="preload" as="font" type="font/eot" crossorigin href="b">'
        '<link rel="preload" as="font" type="font/svg" crossorigin href="c">',
        head='<link rel="preload" as="font" type="font/woff3" crossorigin '
             'href="a">')
    first = fp.inspect_markup(markup)
    second = fp.inspect_markup(markup)
    assert first == second
    lines = [f["line"] for f in first["findings"]]
    assert lines == sorted(lines)


def test_finding_carries_line_and_href():
    rep = fp.inspect_markup(page("", head="\n" + (
        '<link rel="preload" as="font" type="font/eot" crossorigin '
        'href="/f.eot">')))
    f = rep["findings"][0]
    assert f["line"] == 2
    assert f["href"] == "/f.eot"
    assert f["element"] == "link"


# -- census -------------------------------------------------------------------


def test_census_counts_missing_crossorigin_without_finding():
    rep = fp.inspect_markup(page("", head=(
        '<link rel="preload" as="font" type="font/woff2" href="/f.woff2">')))
    assert rep["findings"] == []
    assert rep["census"]["missing_crossorigin"] == 1
    assert rep["ok"] is True


def test_census_counts_missing_type_without_finding():
    rep = fp.inspect_markup(page("", head=(
        '<link rel="preload" as="font" crossorigin href="/f.woff2">')))
    assert rep["findings"] == []
    assert rep["census"]["missing_type"] == 1


def test_census_counts_type_ext_mismatch_without_finding():
    rep = fp.inspect_markup(page("", head=(
        '<link rel="preload" as="font" type="font/woff2" crossorigin '
        'href="/f.ttf">')))
    assert rep["findings"] == []
    assert rep["census"]["type_ext_mismatch"] == 1


def test_census_ignores_query_and_fragment_for_extension():
    rep = fp.inspect_markup(page("", head=(
        '<link rel="preload" as="font" type="font/woff2" crossorigin '
        'href="/f.woff2?v=3#x">')))
    assert rep["census"]["type_ext_mismatch"] == 0


def test_census_tallies_supported_and_anonymous():
    rep = fp.inspect_markup(page("", head=GOOD + (
        '<link rel="preload" as="font" type="font/eot" crossorigin '
        'href="/f.eot">')))
    c = rep["census"]
    assert c["type_supported"] == 1
    assert c["type_unsupported"] == 1
    # both links carry a bare crossorigin, which HTML reads as "anonymous"
    assert c["anonymous"] == 2
    assert c["missing_crossorigin"] == 0
    assert c["in_head"] == 2


def test_report_policy_lists_owners_and_engine_subtypes():
    rep = fp.inspect_markup(page("", head=GOOD))
    assert rep["policy"]["engine_font_subtypes"] == [
        "otf", "sfnt", "ttf", "woff", "woff2"]
    assert "missing_crossorigin" in rep["policy"]["owners"]
    assert rep["schema"] == fp.SCHEMA


def test_report_is_json_round_trippable():
    rep = fp.inspect_markup(page("", head=GOOD))
    assert json.loads(json.dumps(rep)) == rep


def test_empty_document_reports_zero():
    rep = fp.inspect_markup("")
    assert rep["font_preloads"] == 0
    assert rep["findings"] == []
    assert rep["ok"] is True


# -- files / CLI --------------------------------------------------------------


def test_inspect_path_and_format_report(tmp_path):
    p = tmp_path / "p.html"
    p.write_text(page("", head='<link rel="preload" as="font" '
                               'type="font/eot" crossorigin href="/f.eot">'),
                 encoding="utf-8")
    rep = fp.inspect_path(str(p))
    lines = fp.format_report(rep)
    assert lines[0].startswith(fp.FP_TYPE_UNSUPPORTED + " error line 1")
    assert lines[-1].endswith("FAIL")


def test_inspect_path_unreadable_raises(tmp_path):
    with pytest.raises(OSError):
        fp.inspect_path(str(tmp_path / "missing.html"))


def test_inspect_files_aggregates_and_lists_unreadable(tmp_path):
    good = tmp_path / "good.html"
    good.write_text(page("", head=GOOD), encoding="utf-8")
    bad = tmp_path / "bad.html"
    bad.write_text(page("", head='<link rel="preload" as="font" '
                                'type="font/eot" crossorigin href="/f.eot">'),
                   encoding="utf-8")
    agg = fp.inspect_files([str(good), str(bad), str(tmp_path / "gone.html")])
    assert agg["totals"]["files"] == 2
    assert agg["totals"]["errors"] == 1
    assert agg["totals"]["font_preloads"] == 2
    assert agg["unreadable"] == [str(tmp_path / "gone.html")]
    assert agg["ok"] is False


def test_inspect_files_empty_list_is_ok():
    agg = fp.inspect_files([])
    assert agg["ok"] is True
    assert agg["totals"]["files"] == 0


def test_cli_requires_file(capsys):
    assert fp.main([]) == 2
    assert "--file is required" in capsys.readouterr().err


def test_cli_pass_and_fail_rc(tmp_path, capsys):
    good = tmp_path / "good.html"
    good.write_text(page("", head=GOOD), encoding="utf-8")
    assert fp.main(["--file", str(good), "--quiet"]) == 0
    assert "PASS" in capsys.readouterr().out
    bad = tmp_path / "bad.html"
    bad.write_text(page("", head='<link rel="preload" as="font" '
                                'type="font/eot" crossorigin href="/f.eot">'),
                   encoding="utf-8")
    assert fp.main(["--file", str(bad), "--quiet"]) == 1
    assert "FAIL" in capsys.readouterr().out


def test_cli_unreadable_rc2(tmp_path, capsys):
    assert fp.main(["--file", str(tmp_path / "nope.html")]) == 2
    assert "unreadable" in capsys.readouterr().err


def test_cli_json_emits_aggregate(tmp_path, capsys):
    p = tmp_path / "p.html"
    p.write_text(page("", head=GOOD), encoding="utf-8")
    assert fp.main(["--file", str(p), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["schema"] == fp.SCHEMA
    assert data["totals"]["font_preloads"] == 1


def test_cli_subprocess(tmp_path):
    p = tmp_path / "p.html"
    p.write_text(page("", head=GOOD), encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(HERE / "mm2_font_preload_ok.py"),
         "--file", str(p), "--quiet"],
        capture_output=True, text=True, cwd=str(HERE))
    assert proc.returncode == 0
    assert "PASS" in proc.stdout
