"""Tests for mm2_svg_role_audit (W557 — SVG role/title accessibility).

Every law SR01-SR07, the document-scope id map, decorative exemption,
nesting, determinism, report shape, and CLI exit-code contract.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import mm2_svg_role_audit as m


# -- fixtures -----------------------------------------------------------------

CLEAN = ('<svg role="img"><title>Accuracy by model across 4 evals</title>'
         '<rect width="4" height="2"/></svg>')

BARE = '<svg><path d="M0 0"/></svg>'

LABEL_ONLY = '<svg role="img" aria-label="Score chart"><rect/></svg>'

HIDDEN = ('<svg aria-hidden="true" focusable="false"><circle r="3"/>'
          '</svg>')

PRESENT = '<svg role="presentation"><circle r="3"/></svg>'

GRAPHICS_DOC = ('<svg role="graphics-document"><title>Latency by host, '
                'p50 and p99</title><rect/></svg>')

EMPTY_TITLE = '<svg role="img"><title></title><rect/></svg>'
WS_TITLE = '<svg role="img"><title>   \n  </title><rect/></svg>'
SELF_TITLE = '<svg role="img"><title/></svg>'
LATE_TITLE = '<svg role="img"><rect/><title>Bars of pass rate</title></svg>'
VACUOUS = '<svg role="img"><title>Chart</title><rect/></svg>'
NAMED_VACUOUS = '<svg role="img"><title>chart bars by season</title></svg>'


def codes(findings):
    return [f["code"] for f in findings]


def report(markup):
    return m.audit_html(markup)


# -- constants / schema -------------------------------------------------------

def test_schema_string():
    assert m.SCHEMA == "l3-portfolio/mm2-svg-role-audit/v1"


def test_error_codes_membership():
    assert "SR01_missing_role" in m.ERROR_CODES
    assert "SR03_missing_title_node" in m.ERROR_CODES
    assert "SR04_empty_title" in m.ERROR_CODES
    assert "SR06_dangling_labelledby" in m.ERROR_CODES
    for warn in ("SR02_role_not_img", "SR05_title_not_first",
                 "SR07_vacuous_title"):
        assert warn not in m.ERROR_CODES


def test_error_codes_are_frozenset():
    assert isinstance(m.ERROR_CODES, frozenset)
    assert isinstance(m.DECORATIVE_ROLES, frozenset)
    assert isinstance(m.VACUOUS_TITLES, frozenset)
    assert isinstance(m.VALID_ALT_ROLES, frozenset)


def test_decorative_roles():
    assert m.DECORATIVE_ROLES == frozenset({"presentation", "none"})


def test_error_subclass():
    assert issubclass(m.SvgRoleError, ValueError)


def test_all_exports_exist():
    for name in m.__all__:
        assert hasattr(m, name), name


# -- scan_svgs ----------------------------------------------------------------

def test_scan_empty_doc():
    assert m.scan_svgs("") == []


def test_scan_no_svg():
    assert m.scan_svgs("<div><p>hello</p></div>") == []


def test_scan_counts_and_order():
    doc = f"<div>{CLEAN}{BARE}</div>"
    recs = m.scan_svgs(doc)
    assert [r["index"] for r in recs] == [0, 1]


def test_scan_line_numbers():
    doc = "<div>\n<p>x</p>\n" + CLEAN + "</div>"
    assert m.scan_svgs(doc)[0]["line"] == 3


def test_scan_record_fields():
    doc = '<svg id="hero" role="IMG" aria-hidden="false" aria-label=" L " ' \
          'aria-labelledby="a  b" data-junk="keep">' \
          '<title>  Some  Title  </title><rect/></svg>'
    r = m.scan_svgs(doc)[0]
    assert r["id"] == "hero"
    assert r["role"] == "img"           # normalised case
    assert r["aria_hidden"] == "false"
    assert r["label"] == "L"            # stripped, not lowered
    assert r["labelledby_refs"] == ["a", "b"]
    assert r["first_child"] == "title"
    assert r["title_present"] is True
    assert r["title_text"] == "  Some  Title  "


def test_scan_missing_role_is_empty_string():
    assert m.scan_svgs(BARE)[0]["role"] == ""


def test_scan_first_child_void_tag():
    doc = '<svg role="img"><rect/><title>Later named thing</title></svg>'
    assert m.scan_svgs(doc)[0]["first_child"] == "rect"


def test_scan_no_children_first_child_none():
    assert m.scan_svgs('<svg role="img"></svg>')[0]["first_child"] is None


def test_scan_self_closing_svg():
    recs = m.scan_svgs('<div><svg role="img"/><p>after</p></div>')
    assert len(recs) == 1
    assert recs[0]["role"] == "img"


def test_scan_nested_svg_counted():
    doc = ('<svg role="img"><title>Outer wrap frame</title>'
           '<g><svg role="img"><title>Inner widget view</title>'
           '<rect/></svg></g></svg>')
    recs = m.scan_svgs(doc)
    assert len(recs) == 2
    outer, inner = recs
    assert outer["title_text"] == "Outer wrap frame"
    assert inner["title_text"] == "Inner widget view"


def test_scan_nested_root_boundary():
    # a title inside a nested svg belongs to the nested root only
    doc = ('<svg role="img"><svg role="img"><title>Only inner owns this'
           '</title></svg></svg>')
    outer, inner = m.scan_svgs(doc)
    assert outer["title_present"] is False
    assert inner["title_present"] is True


def test_scan_title_in_g_not_root_child():
    doc = ('<svg role="img"><g><title>Grouped sub part</title></g>'
           '<rect/></svg>')
    assert m.scan_svgs(doc)[0]["title_present"] is False


def test_scan_head_title_excluded():
    doc = ('<html><head><title>Whole Page Document</title></head><body>'
           '<svg role="img" aria-label="Solo"></svg></body></html>')
    recs = m.scan_svgs(doc)
    assert len(recs) == 1
    assert recs[0]["title_present"] is False
    assert recs[0]["title_text"] == ""


def test_scan_title_outside_svg():
    doc = '<h1><title>stray</title></h1>' + CLEAN
    recs = m.scan_svgs(doc)
    assert len(recs) == 1
    assert recs[0]["title_present"] is True
    assert recs[0]["title_text"] == "Accuracy by model across 4 evals"


def test_scan_duplicate_title_first_wins():
    doc = ('<svg role="img"><title>First name here</title>'
           '<title>Second copy echo</title><rect/></svg>')
    r = m.scan_svgs(doc)[0]
    assert r["title_text"] == "First name here"


def test_scan_entity_decoding():
    doc = '<svg role="img"><title>Pass &amp; fail rates &lt;90%</title></svg>'
    assert "&" in m.scan_svgs(doc)[0]["title_text"]
    assert "<90" in m.scan_svgs(doc)[0]["title_text"]


def test_scan_multiline_attr():
    doc = ('<svg\n  role="img"\n  aria-labelledby="cap"\n>\n'
           '<title>Whatever text</title><rect/></svg>')
    r = m.scan_svgs(doc)[0]
    assert r["role"] == "img"
    assert r["labelledby_refs"] == ["cap"]


def test_scan_type_error():
    with pytest.raises(TypeError):
        m.scan_svgs(123)  # type: ignore[arg-type]


def test_scan_determinism():
    doc = f"<main>{CLEAN}{BARE}{HIDDEN}{GRAPHICS_DOC}</main>"
    a = json.dumps(m.scan_svgs(doc), sort_keys=True)
    b = json.dumps(m.scan_svgs(doc), sort_keys=True)
    assert a == b


# -- collect_ids --------------------------------------------------------------

def test_ids_from_html_and_svg():
    doc = ('<div id="host"><svg id="sv" role="img"><title>x y</title>'
           '</svg></div><span id="a  b"></span>')
    assert m.collect_ids(doc) == {"host", "sv", "a", "b"}


def test_ids_empty():
    assert m.collect_ids("<p>no ids here</p>") == set()


def test_ids_empty_attr_ignored():
    assert m.collect_ids('<div id=""></div>') == set()


def test_ids_type_error():
    with pytest.raises(TypeError):
        m.collect_ids(None)  # type: ignore[arg-type]


# -- SR01 missing role ---------------------------------------------------------

def test_sr01_informative_without_role():
    doc = '<svg><title>Bars of recall at k</title><rect/></svg>'
    r = report(doc)
    assert codes(r["findings"]) == ["SR01_missing_role"]
    f = r["findings"][0]
    assert f["severity"] == "error"
    assert "role" in f["message"]


def test_clean_doc_no_findings():
    assert report(CLEAN)["findings"] == []


def test_sr01_and_sr03_together_on_bare():
    r = report(BARE)
    assert codes(r["findings"]) == ["SR01_missing_role",
                                    "SR03_missing_title_node"]


def test_finding_id_fallback_and_index():
    f = report(BARE)["findings"][0]
    assert f["id"] == "svg#0"
    assert f["svg_index"] == 0
    assert f["line"] == 1


# -- SR02 role not img ---------------------------------------------------------

def test_sr02_graphics_document():
    r = report(GRAPHICS_DOC)
    assert codes(r["findings"]) == ["SR02_role_not_img"]
    assert r["findings"][0]["severity"] == "warning"
    assert "SVG-AAM valid" in r["findings"][0]["message"]


def test_sr02_symbol_role():
    doc = ('<svg role="graphics-symbol"><title>Star rating glyph'
           '</title><path d="M1 1"/></svg>')
    assert codes(report(doc)["findings"]) == ["SR02_role_not_img"]


def test_sr04_suppresses_sr05_on_empty():
    # empty late title: SR04 is the actionable law; SR05 noise is suppressed
    doc = '<svg role="img"><circle r="1"/><title>  </title></svg>'
    assert codes(report(doc)["findings"]) == ["SR04_empty_title"]


def test_sr02_arbitrary_role():
    doc = '<svg role="button"><title>Refresh control here</title></svg>'
    assert codes(report(doc)["findings"]) == ["SR02_role_not_img"]
    assert "SVG-AAM" not in report(doc)["findings"][0]["message"]


# -- SR03 title-node law (the differentiator) ----------------------------------

def test_sr03_aria_label_alone_does_not_satisfy():
    r = report(LABEL_ONLY)
    assert codes(r["findings"]) == ["SR03_missing_title_node"]
    assert "aria-label" in r["findings"][0]["message"]


def test_sr03_role_img_title_labelledby_no_title():
    doc = ('<h3 id="cap">Pass rate</h3>'
           '<svg role="img" aria-labelledby="cap"><rect/></svg>')
    assert codes(report(doc)["findings"]) == ["SR03_missing_title_node"]


def test_labelledby_resolves_document_scope_no_sr06():
    doc = ('<h3 id="cap">Pass rate</h3>'
           '<svg role="img" aria-labelledby="cap">'
           '<title>Pass rate by cohort, 2027</title></svg>')
    assert report(doc)["findings"] == []


def test_id_declared_later_still_resolves():
    doc = ('<svg role="img" aria-labelledby="late"><title>Forward ref '
           'chart view</title></svg><div id="late"></div>')
    assert codes(report(doc)["findings"]) == []


# -- SR04 empty title -----------------------------------------------------------

def test_sr04_empty_title():
    assert codes(report(EMPTY_TITLE)["findings"]) == ["SR04_empty_title"]


def test_sr04_whitespace_title():
    assert codes(report(WS_TITLE)["findings"]) == ["SR04_empty_title"]


def test_sr04_self_closing_title():
    r = report(SELF_TITLE)
    assert codes(r["findings"]) == ["SR04_empty_title"]
    assert r["counts"]["errors"] == 1


def test_sr04_severity_error():
    f = report(EMPTY_TITLE)["findings"][0]
    assert f["severity"] == "error"


def test_empty_title_not_counted_as_titled():
    assert report(EMPTY_TITLE)["titled"] == 0


# -- SR05 title not first --------------------------------------------------------

def test_sr05_late_title():
    r = report(LATE_TITLE)
    assert codes(r["findings"]) == ["SR05_title_not_first"]
    assert r["findings"][0]["severity"] == "warning"


def test_sr05_message_names_the_first_child():
    msg = report(LATE_TITLE)["findings"][0]["message"]
    assert "<rect>" in msg


# -- SR06 dangling labelledby ------------------------------------------------------

def test_sr06_missing_reference():
    doc = ('<svg role="img" aria-labelledby="ghost"><title>Named fine '
           'anyway</title></svg>')
    r = report(doc)
    assert codes(r["findings"]) == ["SR06_dangling_labelledby"]
    assert r["findings"][0]["severity"] == "error"
    assert "ghost" in r["findings"][0]["message"]


def test_sr06_partial_list():
    doc = ('<h3 id="cap">x</h3>'
           '<svg role="img" aria-labelledby="cap ghost1 ghost2">'
           '<title>Two dead refs here</title></svg>')
    f = report(doc)["findings"][0]
    assert "ghost1" in f["message"] and "ghost2" in f["message"]
    assert "cap" not in f["message"]


def test_sr06_checked_on_decorative():
    doc = '<svg aria-hidden="true" aria-labelledby="ghost"><rect/></svg>'
    assert codes(report(doc)["findings"]) == ["SR06_dangling_labelledby"]


def test_sr06_empty_attr_no_refs():
    doc = '<svg role="img" aria-labelledby="   "><title>Empty refs ok ' \
          'here</title></svg>'
    assert report(doc)["findings"] == []


def test_sr06_resolves_against_sibling_svg_id():
    doc = ('<svg id="anchor" role="img"><title>Anchor node svg'
           '</title></svg>'
           '<svg role="img" aria-labelledby="anchor"><title>Pointing svg'
           '</title></svg>')
    assert report(doc)["findings"] == []


# -- SR07 vacuous title -------------------------------------------------------------

def test_sr07_vacuous():
    r = report(VACUOUS)
    assert codes(r["findings"]) == ["SR07_vacuous_title"]
    assert r["findings"][0]["severity"] == "warning"


def test_sr07_case_insensitive():
    doc = '<svg role="img"><title>LOGO</title><path d="M0 0"/></svg>'
    assert codes(report(doc)["findings"]) == ["SR07_vacuous_title"]


def test_sr07_not_hit_by_real_name():
    assert report(NAMED_VACUOUS)["findings"] == []


def test_sr07_title_counted_as_titled():
    # vacuous but non-empty: it IS titled for the count; the law is the
    # warning layer on top
    assert report(VACUOUS)["titled"] == 1


def test_sr05_plus_sr07():
    doc = '<svg role="img"><rect/><title>Icon</title></svg>'
    assert codes(report(doc)["findings"]) == ["SR05_title_not_first",
                                              "SR07_vacuous_title"]


def test_sr07_n_a_placeholder():
    doc = '<svg role="img"><title>N/A</title></svg>'
    assert codes(report(doc)["findings"]) == ["SR07_vacuous_title"]


# -- decorative exemption -------------------------------------------------------------

def test_aria_hidden_exempt_from_naming_laws():
    assert report(HIDDEN)["findings"] == []


def test_presentation_role_exempt():
    assert report(PRESENT)["findings"] == []


def test_none_role_exempt():
    assert report('<svg role="none"><rect/></svg>')["findings"] == []


def test_decorative_counts_in_report():
    doc = f"<div>{HIDDEN}{CLEAN}</div>"
    r = report(doc)
    assert r["svgs"] == 2
    assert r["decorative"] == 1
    assert r["informative"] == 1


def test_decorative_title_not_counted_titled():
    doc = '<svg role="none"><title>Hidden name still</title><rect/></svg>'
    assert report(doc)["titled"] == 0


def test_aria_hidden_false_is_not_decorative():
    doc = '<svg aria-hidden="false"><title>Visible chart frame' \
          '</title><rect/></svg>'
    assert codes(report(doc)["findings"]) == ["SR01_missing_role"]


def test_hidden_style_attr_is_not_decorative():
    # style="display:none" does not remove AT exposure by itself
    doc = ('<svg style="display:none"><rect/></svg>')
    assert "SR01_missing_role" in codes(report(doc)["findings"])


# -- severity + ordering -------------------------------------------------------------

def test_warning_only_doc_is_ok():
    r = report(VACUOUS)
    assert r["ok"] is True
    assert r["counts"]["errors"] == 0
    assert r["counts"]["warnings"] == 1


def test_findings_sorted_by_index_then_code():
    doc = (f"{BARE}{GRAPHICS_DOC}"
           '<svg role="img"><rect/><title>chart</title></svg>')
    got = [(f["svg_index"], f["code"]) for f in report(doc)["findings"]]
    assert got == sorted(got, key=lambda t: (t[0], t[1]))


def test_mixed_severities_counted():
    doc = f"{BARE}{VACUOUS}"
    r = report(doc)
    assert r["counts"]["errors"] == 2       # SR01 + SR03 on BARE
    assert r["counts"]["warnings"] == 1     # SR07 on VACUOUS
    assert r["ok"] is False


# -- role_findings contract -------------------------------------------------------------

def test_role_findings_bad_ids_type():
    with pytest.raises(m.SvgRoleError):
        m.role_findings(m.scan_svgs(CLEAN), ["not", "a", "set"])


def test_role_findings_pure_over_records():
    recs, ids = m._walk(LABEL_ONLY)
    f = m.role_findings(recs, ids)
    assert codes(f) == ["SR03_missing_title_node"]


def test_role_findings_empty_inputs():
    assert m.role_findings([], set()) == []


# -- audit_html --------------------------------------------------------------------------

def test_report_keys():
    r = report(CLEAN)
    for key in ("schema", "source", "svgs", "informative", "decorative",
                "titled", "findings", "counts", "policy", "ok"):
        assert key in r


def test_report_schema_and_default_source():
    r = report(CLEAN)
    assert r["schema"] == m.SCHEMA
    assert r["source"] == "<inline>"


def test_report_source_kwarg():
    assert m.audit_html(CLEAN, source="page.html")["source"] == "page.html"


def test_report_by_code_counts():
    doc = f"{BARE}{VACUOUS}"
    bc = report(doc)["counts"]["by_code"]
    assert bc == {"SR01_missing_role": 1, "SR03_missing_title_node": 1,
                  "SR07_vacuous_title": 1}


def test_policy_roles_flag():
    r = report(GRAPHICS_DOC)
    assert r["policy"]["roles_img_ok"] is False
    assert r["policy"]["titles_ok"] is True


def test_policy_titles_flag():
    r = report(VACUOUS)
    assert r["policy"]["titles_ok"] is False


def test_policy_clean_doc():
    assert report(CLEAN)["policy"] == {"roles_img_ok": True,
                                       "titles_ok": True}


def test_audit_html_type_error():
    with pytest.raises(TypeError):
        m.audit_html(3.5)  # type: ignore[arg-type]


def test_audit_html_determinism_bytes():
    doc = f"<html><body>{CLEAN}{BARE}{HIDDEN}{GRAPHICS_DOC}</body></html>"
    a = json.dumps(report(doc), sort_keys=True)
    b = json.dumps(report(doc), sort_keys=True)
    assert a == b


def test_empty_doc_report():
    r = report("")
    assert r["svgs"] == 0 and r["ok"] is True
    assert r["informative"] == 0 and r["decorative"] == 0


# -- realistic page integration -----------------------------------------------------------

PAGE_OK = """<!doctype html>
<html lang="en">
<head><title>Eval Results Dashboard</title></head>
<body>
  <div class="icons" aria-hidden="true">
    <svg><path d="M2 2"/><circle r="1"/></svg>
  </div>
  <h3 id="caption-1">Pass rate by model</h3>
  <figure>
    <svg role="img" aria-labelledby="caption-1">
      <title>Pass rate by model, four bars, 2026-12 sweep</title>
      <rect width="10" height="4"/>
    </svg>
    <figcaption>Source: internal evals</figcaption>
  </figure>
</body>
</html>"""

PAGE_BAD = """<!doctype html>
<html>
<head><title>Broken Dashboard</title></head>
<body>
  <svg aria-labelledby="nope"><rect/></svg>
  <svg><rect/><title>chart</title></svg>
</body>
</html>"""


def test_page_ok_clean():
    r = report(PAGE_OK)
    assert r["findings"] == []
    assert r["svgs"] == 2 and r["decorative"] == 1 and r["titled"] == 1


def test_page_bad_fires_expected():
    r = report(PAGE_BAD)
    got = {(f["svg_index"], f["code"]) for f in r["findings"]}
    assert got == {(0, "SR01_missing_role"),
                   (0, "SR03_missing_title_node"),
                   (0, "SR06_dangling_labelledby"),
                   (1, "SR01_missing_role"),
                   (1, "SR05_title_not_first"),
                   (1, "SR07_vacuous_title")}
    assert r["ok"] is False


def test_page_bad_line_numbers():
    lines = {f["svg_index"]: f["line"] for f in report(PAGE_BAD)["findings"]}
    assert lines[0] == 5 and lines[1] == 6


# -- format_report ---------------------------------------------------------------------------

def test_format_report_pass():
    out = m.format_report(report(CLEAN))
    assert "no findings" in out
    assert "-> PASS" in out
    assert "1 svg" in out


def test_format_report_fail_lists_codes():
    out = m.format_report(report(BARE))
    assert "SR01_missing_role" in out
    assert "SR03_missing_title_node" in out
    assert "[ERROR]" in out
    assert "-> FAIL" in out


def test_format_report_source_inline_default():
    assert "<inline>" in m.format_report(report(CLEAN))


def test_format_report_deterministic():
    r = report(PAGE_BAD)
    assert m.format_report(r) == m.format_report(r)


# -- audit_files / CLI ------------------------------------------------------------------------

def _write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


def test_audit_files(tmp_path):
    good = _write(tmp_path, "g.html", PAGE_OK)
    bad = _write(tmp_path, "b.html", PAGE_BAD)
    reps = m.audit_files([good, bad])
    assert [r["source"] for r in reps] == [good, bad]
    assert reps[0]["ok"] is True and reps[1]["ok"] is False


def test_audit_files_replaces_bad_bytes(tmp_path):
    p = tmp_path / "latin.html"
    p.write_bytes(b'<svg role="img"><title>Caf\xe9 results one'
                  b'</title><rect/></svg>')
    rep = m.audit_files([str(p)])[0]
    assert rep["ok"] is True          # replacement char inside title is fine


def test_cli_pass_rc0(tmp_path, capsys):
    rc = m.main(["--file", _write(tmp_path, "a.html", PAGE_OK)])
    assert rc == 0
    assert "-> PASS" in capsys.readouterr().out


def test_cli_error_rc1(tmp_path, capsys):
    rc = m.main(["--file", _write(tmp_path, "a.html", PAGE_BAD)])
    assert rc == 1
    assert "SR06_dangling_labelledby" in capsys.readouterr().out


def test_cli_warning_only_rc0(tmp_path):
    rc = m.main(["--file", _write(tmp_path, "v.html", VACUOUS)])
    assert rc == 0


def test_cli_multiple_files(tmp_path):
    a = _write(tmp_path, "a.html", PAGE_OK)
    b = _write(tmp_path, "b.html", BARE)
    assert m.main(["--file", a, "--file", b]) == 1


def test_cli_json(tmp_path, capsys):
    rc = m.main(["--file", _write(tmp_path, "a.html", BARE), "--json"])
    assert rc == 1
    data = json.loads(capsys.readouterr().out)
    assert isinstance(data, list)
    assert data[0]["schema"] == m.SCHEMA


def test_cli_quiet(tmp_path, capsys):
    rc = m.main(["--file", _write(tmp_path, "a.html", BARE), "--quiet"])
    assert rc == 1
    assert capsys.readouterr().out == ""


def test_cli_no_files_rc2(capsys):
    assert m.main([]) == 2
    assert "--file" in capsys.readouterr().err


def test_cli_unknown_flag_rc2(capsys):
    assert m.main(["--file", "x", "--wat"]) == 2
    assert "unknown argument" in capsys.readouterr().err


def test_cli_dangling_file_flag_rc2(capsys):
    assert m.main(["--file"]) == 2
    assert "needs a path" in capsys.readouterr().err


def test_cli_missing_file_rc2(capsys, tmp_path):
    assert m.main(["--file", str(tmp_path / "nope.html")]) == 2
    assert "error:" in capsys.readouterr().err


def test_cli_deterministic_output(tmp_path, capsys):
    f = _write(tmp_path, "a.html", PAGE_BAD)
    m.main(["--file", f])
    one = capsys.readouterr().out
    m.main(["--file", f])
    assert capsys.readouterr().out == one


def test_cli_main_none_uses_argv(tmp_path, monkeypatch):
    f = _write(tmp_path, "a.html", PAGE_OK)
    monkeypatch.setattr("sys.argv", ["prog", "--file", f])
    assert m.main() == 0


# -- module hygiene ---------------------------------------------------------------------------

def test_module_is_pure_stdlib():
    src = Path(m.__file__).read_text(encoding="utf-8")
    for banned in ("requests", "playwright", "datetime.now",
                   "time.time", "random"):
        assert banned not in src, banned


def test_module_source_air_gap():
    src = Path(m.__file__).read_text(encoding="utf-8").lower()
    for word in ("glass" "thorn", "con" "sulting", "s" "ow",
                 "192" ".168", "pro" "bate"):
        assert word not in src, word


def test_module_has_module_level_docstring():
    assert m.__doc__ and "role/title" in m.__doc__
