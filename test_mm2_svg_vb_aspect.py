"""Tests for mm2_svg_vb_aspect: XML-side viewBox gate for standalone .svg.

Behaviour pinned per law: XML well-formedness (VA01), root identity/namespace
(VA02/VA03), viewBox case-sensitivity (VA04), viewBox numeric grammar
(VA05/VA06/VA07 via the reused parse_viewbox), missing viewBox (VA08), and
the box-vs-viewBox ratio law under every preserveAspectRatio branch
(VA09/VA10/VA11), plus the CLI rc table, JSON schema, determinism, and
directory walk / banned-root input handling.
"""

import json
import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mm2_svg_vb_aspect as M

REPO = os.path.dirname(os.path.abspath(__file__))

GOOD = ('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="50" '
        'viewBox="0 0 200 100"><rect width="10" height="10"/></svg>')


def codes(rep):
    return [f.code for f in rep.findings]


def check(markup, **kw):
    return M.check_markup(markup, source="t.svg", **kw)


# ---------------------------------------------------------------- VA01 XML


def test_clean_svg_no_findings():
    rep = check(GOOD)
    assert rep.findings == []
    assert rep.census["well_formed"] is True
    assert rep.census["viewbox_state"] == "ok"


def test_undefined_entity_is_unparseable():
    # &nbsp; is legal HTML character data; in XML it breaks the whole file.
    markup = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9">'
              '<text>&nbsp;</text></svg>')
    rep = check(markup)
    assert codes(rep) == [M.VA_UNPARSEABLE]
    assert rep.errors == 1
    assert "undefined entity" in rep.findings[0].message.lower()
    assert "&#" in rep.findings[0].message  # numeric-form advice


def test_defined_entity_passes():
    markup = ('<!DOCTYPE svg [<!ENTITY nbsp "&#160;">]>'
              '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9">'
              '<text>&nbsp;</text></svg>')
    rep = check(markup)
    assert M.VA_UNPARSEABLE not in codes(rep)


def test_numeric_entity_passes():
    markup = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9">'
              '<text>&#160;</text></svg>')
    assert check(markup).findings == []


def test_duplicate_attribute_is_unparseable():
    # XML: duplicate attribute = fatal. HTML parser: first wins, no error.
    markup = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9" '
              'viewBox="1 1 4 4"/>')
    rep = check(markup)
    assert codes(rep) == [M.VA_UNPARSEABLE]


def test_truncated_document_is_unparseable():
    markup = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9">'
              '<rect')
    rep = check(markup)
    assert codes(rep) == [M.VA_UNPARSEABLE]


def test_empty_document_is_unparseable():
    rep = check("")
    assert codes(rep) == [M.VA_UNPARSEABLE]
    assert rep.findings[0].line == 1


def test_unclosed_root_reports_error_line():
    markup = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9">\n'
              '<rect/>\n')
    rep = check(markup)
    f = rep.findings[0]
    assert f.code == M.VA_UNPARSEABLE
    assert f.line >= 1


def test_severity_sets_are_closed():
    assert M.ERROR_CODES | M.WARNING_CODES == M.ALL_CODES
    assert not (M.ERROR_CODES & M.WARNING_CODES)
    assert M.VA_MISSING not in M.ERROR_CODES
    assert M.VA_CROP not in M.ERROR_CODES


# ------------------------------------------------------- VA02/VA03 root


def test_root_not_svg():
    rep = check('<html xmlns="http://www.w3.org/1999/xhtml"><body/></html>')
    assert codes(rep) == [M.VA_NOT_SVG]
    assert rep.errors == 1


def test_root_svg_wrong_namespace():
    markup = '<svg width="10" height="10" viewBox="0 0 10 10"/>'
    rep = check(markup)
    assert codes(rep) == [M.VA_NO_NS]
    assert "xmlns" in rep.findings[0].message


def test_root_prefixed_namespace_ok():
    markup = ('<p:svg xmlns:p="http://www.w3.org/2000/svg" width="10" '
              'height="10" viewBox="0 0 10 10"/>')
    assert check(markup).findings == []


def test_root_line_skips_xml_declaration_and_comment():
    markup = ('<?xml version="1.0"?>\n<!-- chart -->\n' + GOOD)
    rep = check(markup)
    assert rep.findings == []
    # a law on the root must report line 3, not line 1
    bad = ('<?xml version="1.0"?>\n<!-- c -->\n<svg '
           'xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9"/>')
    rep2 = check(bad)
    assert rep2.findings[0].code == M.VA_MALFORMED
    assert rep2.findings[0].line == 3


# ------------------------------------------------- VA04 case sensitivity


def test_wrong_case_viewbox_is_error():
    markup = ('<svg xmlns="http://www.w3.org/2000/svg" viewbox="0 0 10 10" '
              'width="10" height="10"/>')
    rep = check(markup)
    assert codes(rep) == [M.VA_WRONG_CASE]
    assert "case-sensitive" in rep.findings[0].message
    assert rep.census["viewbox_state"] == "wrong_case"


def test_uppercase_viewbox_is_error():
    markup = ('<svg xmlns="http://www.w3.org/2000/svg" VIEWBOX="0 0 10 10"/>')
    rep = check(markup)
    assert codes(rep) == [M.VA_WRONG_CASE]


def test_right_case_and_wrong_case_both_present_uses_right():
    # viewBox exists -> the lowercase sibling is inert foreign markup, no VA04
    markup = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" '
              'viewbox="5 5 1 1" width="10" height="10"/>')
    # duplicate-ish but different names, XML-legal
    rep = check(markup)
    assert rep.findings == []


# -------------------------------------------- VA05-07 viewBox grammar


@pytest.mark.parametrize("vb,code", [
    ("0 0", M.VA_MALFORMED),
    ("0 0 10", M.VA_MALFORMED),
    ("0 0 10 10 20", M.VA_MALFORMED),
    ("0 0 10px 10", M.VA_MALFORMED),
    ("0 0 abc 10", M.VA_MALFORMED),
    ("0 0 10 10,", M.VA_MALFORMED),
    ("0,,0,10,10", M.VA_MALFORMED),  # double comma separator
    ("0 0 inf 10", M.VA_MALFORMED),
    ("0 0 nan 10", M.VA_MALFORMED),
    ("0 0 1e999 10", M.VA_MALFORMED),  # parses to inf -> non-finite
    ("0 0 0 10", M.VA_ZERO),
    ("0 0 10 0", M.VA_ZERO),
    ("0 0 -10 10", M.VA_NEGATIVE),
    ("0 0 10 -1", M.VA_NEGATIVE),
])
def test_viewbox_grammar_matrix(vb, code):
    markup = ('<svg xmlns="http://www.w3.org/2000/svg" width="10" '
              'height="5" viewBox="%s"/>' % vb)
    rep = check(markup)
    assert codes(rep) == [code]
    assert rep.errors == 1


def test_grammar_valid_forms_pass():
    for vb in ("0 0 10 10", "0,0,10,10", " 0 , 0 , 10 , 10 ",
               "-5 -5 10 10", "0.5 .5 1e1 10.0", "+0 +0 10 10"):
        markup = ('<svg xmlns="http://www.w3.org/2000/svg" width="100" '
                  'height="100" viewBox="%s"/>' % vb)
        assert check(markup).findings == [], vb


def test_grammar_error_short_circuits_ratio():
    # zero extent must not also fire a ratio law
    markup = ('<svg xmlns="http://www.w3.org/2000/svg" width="100" '
              'height="10" viewBox="0 0 0 10"/>')
    assert codes(check(markup)) == [M.VA_ZERO]


# ---------------------------------------------------------- VA08 missing


def test_no_viewbox_is_warning_only():
    markup = ('<svg xmlns="http://www.w3.org/2000/svg" width="10" '
              'height="10"/>')
    rep = check(markup)
    assert codes(rep) == [M.VA_MISSING]
    assert rep.errors == 0
    assert rep.warnings == 1


# ------------------------------------------------------------ ratio laws


def test_ratio_match_within_default_tol_passes():
    # 100x50 box, viewBox 0 0 205 100 -> ratio 2.0 vs 2.05 = 2.5% drift
    markup = ('<svg xmlns="http://www.w3.org/2000/svg" width="100" '
              'height="50" viewBox="0 0 204 100"/>')
    assert check(markup).findings == []  # 1.96% <= 2%


def test_ratio_mismatch_default_meet_is_letterbox_error():
    markup = ('<svg xmlns="http://www.w3.org/2000/svg" width="100" '
              'height="50" viewBox="0 0 300 100"/>')
    rep = check(markup)
    assert codes(rep) == [M.VA_LETTERBOX]
    assert rep.errors == 1
    msg = rep.findings[0].message
    assert "width=150.0 px" in msg  # exact fix suggested


def test_ratio_none_is_distortion_error():
    markup = ('<svg xmlns="http://www.w3.org/2000/svg" width="100" '
              'height="50" viewBox="0 0 300 100" '
              'preserveAspectRatio="none"/>')
    assert codes(check(markup)) == [M.VA_DISTORTION]


def test_ratio_slice_is_crop_warning():
    markup = ('<svg xmlns="http://www.w3.org/2000/svg" width="100" '
              'height="50" viewBox="0 0 300 100" '
              'preserveAspectRatio="xMidYMid slice"/>')
    rep = check(markup)
    assert codes(rep) == [M.VA_CROP]
    assert rep.errors == 0 and rep.warnings == 1


def test_invalid_par_falls_back_to_meet_not_guess():
    # garbage preserveAspectRatio resolves to xMidYMid meet -> letterbox
    markup = ('<svg xmlns="http://www.w3.org/2000/svg" width="100" '
              'height="50" viewBox="0 0 300 100" '
              'preserveAspectRatio="bogus"/>')
    assert codes(check(markup)) == [M.VA_LETTERBOX]


def test_ymin_align_still_meet():
    markup = ('<svg xmlns="http://www.w3.org/2000/svg" width="100" '
              'height="50" viewBox="0 0 300 100" '
              'preserveAspectRatio="xMinYMin meet"/>')
    assert codes(check(markup)) == [M.VA_LETTERBOX]


def test_relative_box_never_judged():
    for wh in ('width="100%" height="50"', 'width="10" height="5%"',
               'width="10em" height="5"', 'width="" height="5"',
               'height="50"'):
        markup = ('<svg xmlns="http://www.w3.org/2000/svg" %s '
                  'viewBox="0 0 300 100"/>' % wh)
        assert check(markup).findings == [], wh


def test_zero_or_negative_box_never_judged():
    for wh in ('width="0" height="50"', 'width="-100" height="50"'):
        markup = ('<svg xmlns="http://www.w3.org/2000/svg" %s '
                  'viewBox="0 0 300 100"/>' % wh)
        assert check(markup).findings == [], wh


def test_unit_conversion_before_ratio():
    # 1in x 0.5in = 96x48px = 2:1; viewBox 3:1 -> drift 33% -> letterbox
    markup = ('<svg xmlns="http://www.w3.org/2000/svg" width="1in" '
              'height="0.5in" viewBox="0 0 300 100"/>')
    assert codes(check(markup)) == [M.VA_LETTERBOX]
    # 2in x 1in at 3:1 viewBox-equivalent ratio 2:0... check pass side:
    markup2 = ('<svg xmlns="http://www.w3.org/2000/svg" width="3in" '
               'height="1in" viewBox="0 0 300 100"/>')
    assert check(markup2).findings == []


def test_tol_boundary_inclusive():
    # drift exactly 2% must PASS (law fires only beyond tol)
    # box 102x100 ratio 1.02 vs viewBox 1.0 -> 2.0% drift
    markup = ('<svg xmlns="http://www.w3.org/2000/svg" width="102" '
              'height="100" viewBox="0 0 100 100"/>')
    assert check(markup).findings == []
    # 103 -> 3% -> fires
    markup = markup.replace('102', '103')
    assert codes(check(markup)) == [M.VA_LETTERBOX]
    # custom tol 0.05 -> 103 passes
    assert check(markup, tol=0.05).findings == []
    # tol 0.0 -> even 0.1% fires
    tiny = ('<svg xmlns="http://www.w3.org/2000/svg" width="100.1" '
            'height="100" viewBox="0 0 100 100"/>')
    assert codes(check(tiny, tol=0.0)) == [M.VA_LETTERBOX]


def test_negative_min_xy_does_not_affect_ratio():
    markup = ('<svg xmlns="http://www.w3.org/2000/svg" width="300" '
              'height="100" viewBox="-50 -50 300 100"/>')
    assert check(markup).findings == []


# ----------------------------------------------------------- file layer


def test_check_path_reads_utf8(tmp_path):
    p = tmp_path / "a.svg"
    p.write_text(GOOD, encoding="utf-8")
    rep = M.check_path(str(p))
    assert rep.path == str(p)
    assert rep.findings == []


def test_check_path_bom(tmp_path):
    p = tmp_path / "bom.svg"
    p.write_bytes(b"\xef\xbb\xbf" + GOOD.encode())
    assert M.check_path(str(p)).findings == []


def test_check_path_latin1_bytes(tmp_path):
    p = tmp_path / "l1.svg"
    p.write_bytes('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9">'
                  '<text>caf\xe9</text></svg>'.encode("latin-1"))
    assert M.check_path(str(p)).findings == []


def test_check_path_missing_file(tmp_path):
    rep = M.check_path(str(tmp_path / "nope.svg"))
    assert codes(rep) == [M.VA_UNPARSEABLE]
    assert "cannot read" in rep.findings[0].message
    assert rep.errors == 1


# ------------------------------------------------------------- walking


def test_collect_dir_expands_sorted(tmp_path):
    (tmp_path / "z.svg").write_text(GOOD)
    (tmp_path / "a.svg").write_text(GOOD)
    (tmp_path / "notsvg.txt").write_text(GOOD)
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "m.svg").write_text(GOOD)
    files, errors = M.collect_svg_files([str(tmp_path)])
    assert errors == []
    assert [os.path.basename(f) for f in files] == ["a.svg", "z.svg", "m.svg"]


def test_collect_dedups_same_realpath(tmp_path):
    p = tmp_path / "d.svg"
    p.write_text(GOOD)
    files, _ = M.collect_svg_files([str(p), str(p)])
    assert len(files) == 1


def test_collect_banned_root():
    files, errors = M.collect_svg_files(["/home/jonathon/ZWork"])
    assert files == []
    assert len(errors) == 1 and "banned root" in errors[0]


def test_collect_missing_path():
    files, errors = M.collect_svg_files(["/nonexistent-xyz-mm2"])
    assert files == []
    assert "no such file" in errors[0]


def test_check_files_end_to_end(tmp_path):
    (tmp_path / "bad.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="50" '
        'viewBox="0 0 300 100"/>')
    (tmp_path / "good.svg").write_text(GOOD)
    reps, errors = M.check_files([str(tmp_path)])
    assert errors == []
    assert [r.path for r in reps] == sorted(
        [str(tmp_path / "bad.svg"), str(tmp_path / "good.svg")])
    assert codes(reps[0]) == [M.VA_LETTERBOX]
    assert reps[1].findings == []


# ------------------------------------------------------- determinism/JSON


def test_json_round_trip_shape(tmp_path):
    (tmp_path / "bad.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="50" '
        'viewBox="0 0 300 100"/>')
    reps, errors = M.check_files([str(tmp_path)])
    out = json.loads(M.to_json(reps, errors, tol=0.02, strict=False))
    assert out["schema"] == M.SCHEMA
    assert out["totals"] == {"files": 1, "errors": 1, "warnings": 0}
    assert out["options"] == {"tol": 0.02, "strict": False}
    fd = out["files"][0]["findings"][0]
    assert fd["code"] == M.VA_LETTERBOX and fd["severity"] == "error"
    # determinism: same input, byte-identical output
    reps2, _ = M.check_files([str(tmp_path)])
    assert M.to_json(reps2, errors, tol=0.02, strict=False) == json.dumps(
        out, indent=2, sort_keys=True) + "\n"


def test_format_report_totals_and_lines():
    rep = M.check_markup(GOOD.replace('viewBox="0 0 200 100"',
                                      'viewBox="0 0 300 100"'),
                         source="x.svg")
    text = M.format_report([rep], ["oops"])
    assert "x.svg" in text
    assert "ERROR VA10_ratio_letterbox:" in text
    assert "INPUT-ERROR oops" in text
    assert text.endswith("TOTAL 1 file(s) 1 error(s) 0 warning(s)")


# ------------------------------------------------------------------ CLI


def run_cli(*argv):
    return subprocess.run(
        [sys.executable, os.path.join(REPO, "mm2_svg_vb_aspect.py"), *argv],
        capture_output=True, text=True)


def test_cli_rc0_clean(tmp_path):
    p = tmp_path / "g.svg"
    p.write_text(GOOD)
    r = run_cli(str(p))
    assert r.returncode == 0, r.stderr
    assert "TOTAL 1 file(s) 0 error(s) 0 warning(s)" in r.stdout


def test_cli_rc1_error_and_rc0_warning_default(tmp_path):
    bad = tmp_path / "b.svg"
    bad.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="100" '
                   'height="50" viewBox="0 0 300 100"/>')
    warn = tmp_path / "w.svg"
    warn.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="10" '
                    'height="10"/>')
    r = run_cli(str(bad))
    assert r.returncode == 1
    assert "VA10_ratio_letterbox" in r.stdout
    r = run_cli(str(warn))
    assert r.returncode == 0
    assert "VA08_missing_viewbox" in r.stdout
    r = run_cli(str(warn), "--strict")
    assert r.returncode == 1
    r = run_cli(str(warn), "--quiet")
    assert r.stdout.strip() == "1 file(s), 0 error(s), 1 warning(s)"


def test_cli_json_and_tol(tmp_path):
    p = tmp_path / "r.svg"
    p.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="100" '
                 'height="100" viewBox="0 0 100 101"/>')  # ~1% drift
    assert run_cli(str(p)).returncode == 0
    r = run_cli(str(p), "--tol", "0.005", "--json")
    assert r.returncode == 1
    out = json.loads(r.stdout)
    assert out["options"]["tol"] == 0.005
    assert out["files"][0]["findings"][0]["code"] == M.VA_LETTERBOX


def test_cli_negative_tol_rc2():
    r = run_cli("--tol", "-1", "whatever.svg")
    assert r.returncode == 2
    assert "--tol" in r.stderr


def test_cli_missing_input_rc2(tmp_path):
    r = run_cli(str(tmp_path / "ghost.svg"))
    assert r.returncode == 2
    assert "no such file" in r.stderr


def test_cli_banned_root_rc2():
    r = run_cli("/home/jonathon/ZWork")
    assert r.returncode == 2
    assert "banned root" in r.stderr


def test_cli_dir_over_repo_media():
    r = run_cli(os.path.join(REPO, "site", "media"))
    assert r.returncode in (0, 1)
    assert "TOTAL" in r.stdout


# ------------------------------------------- live corpus regression pins


def test_live_site_media_svgs_wellformed():
    """Every shipped chart .svg must at least be well-formed XML with a
    properly-cased viewBox (the class of bug this module owns)."""
    media = os.path.join(REPO, "site", "media")
    if not os.path.isdir(media):
        pytest.skip("site/media not present")
    reps, _ = M.check_files([media])
    assert reps, "expected .svg files under site/media"
    for r in reps:
        assert M.VA_UNPARSEABLE not in codes(r), r.path
        assert M.VA_WRONG_CASE not in codes(r), r.path
        assert M.VA_NO_NS not in codes(r), r.path


# ------------------------------------------------------------- --fix mode


def write_fix(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def test_fix_entity_to_numeric(tmp_path):
    p = write_fix(tmp_path, "e.svg",
                  '<svg xmlns="http://www.w3.org/2000/svg" '
                  'viewBox="0 0 9 9"><text>&nbsp;</text></svg>')
    changes = M.fix_file(str(p))
    assert len(changes) == 1
    assert "entity &nbsp; -> &#160;" in changes[0]
    assert M.check_path(str(p)).findings == []


def test_fix_multiple_entities_one_each_pass(tmp_path):
    p = write_fix(tmp_path, "m.svg",
                  '<svg xmlns="http://www.w3.org/2000/svg" '
                  'viewBox="0 0 9 9"><text>&nbsp; &amp; &rarr; '
                  'x</text></svg>')
    changes = M.fix_file(str(p))
    assert [c.split(" -> ")[0] for c in changes] == ["entity &nbsp;",
                                                     "entity &rarr;"]
    data = p.read_text()
    assert "&amp;" in data and "&#160;" in data and "&#8594;" in data
    assert M.check_path(str(p)).findings == []


def test_fix_leaves_amp_entity_alone(tmp_path):
    # amp/lt/quot are XML builtins: no VA01, so no rewrite of them.
    p = write_fix(tmp_path, "a.svg",
                  '<svg xmlns="http://www.w3.org/2000/svg" '
                  'viewBox="0 0 9 9"><text>a &amp; b</text></svg>')
    before = p.read_bytes()
    assert M.fix_file(str(p)) == []
    assert p.read_bytes() == before


def test_fix_skips_doctype_defined_entity(tmp_path):
    # &nbsp; IS defined here -> file is well-formed; fixer must not touch it.
    p = write_fix(tmp_path, "d.svg",
                  '<!DOCTYPE svg [<!ENTITY nbsp "&#160;">]>'
                  '<svg xmlns="http://www.w3.org/2000/svg" '
                  'viewBox="0 0 9 9"><text>&nbsp;</text></svg>')
    before = p.read_bytes()
    assert M.fix_file(str(p)) == []
    assert p.read_bytes() == before


def test_fix_unknown_entity_name_left_for_human(tmp_path):
    p = write_fix(tmp_path, "u.svg",
                  '<svg xmlns="http://www.w3.org/2000/svg" '
                  'viewBox="0 0 9 9"><text>&notanentity;</text></svg>')
    before = p.read_bytes()
    assert M.fix_file(str(p)) == []
    assert p.read_bytes() == before
    assert M.VA_UNPARSEABLE in codes(M.check_path(str(p)))


def test_fix_truncated_file_untouched(tmp_path):
    # not an entity error -> never guess; file stays byte-identical.
    p = write_fix(tmp_path, "t.svg",
                  '<svg xmlns="http://www.w3.org/2000/svg" '
                  'viewBox="0 0 9 9"><rect')
    before = p.read_bytes()
    assert M.fix_file(str(p)) == []
    assert p.read_bytes() == before


def test_fix_renames_wrong_case_viewbox(tmp_path):
    p = write_fix(tmp_path, "w.svg",
                  '<svg xmlns="http://www.w3.org/2000/svg" width="100" '
                  'height="50" viewbox="0 0 200 100"/>')
    changes = M.fix_file(str(p))
    assert changes == ["renamed root attribute viewbox -> viewBox"]
    assert 'viewBox="0 0 200 100"' in p.read_text()
    assert M.check_path(str(p)).findings == []


def test_fix_does_not_rename_child_viewbox(tmp_path):
    # only the ROOT tag is rewritten: a child <rect viewbox=...> is not this
    # law's target and must survive untouched (no root viewbox -> no change).
    p = write_fix(tmp_path, "c.svg",
                  '<svg xmlns="http://www.w3.org/2000/svg" '
                  'viewBox="0 0 9 9"><rect viewbox="0 0 1 1"/></svg>')
    before = p.read_bytes()
    assert M.fix_file(str(p)) == []
    assert p.read_bytes() == before


def test_fix_root_width_letterbox(tmp_path):
    p = write_fix(tmp_path, "r.svg",
                  '<svg xmlns="http://www.w3.org/2000/svg" width="100" '
                  'height="50" viewBox="0 0 300 100"/>')
    changes = M.fix_file(str(p))
    assert changes == ["root width rewritten to 150 px "
                       "(matches viewBox ratio)"]
    assert 'width="150"' in p.read_text()
    assert M.check_path(str(p)).findings == []


def test_fix_never_touches_slice_crop(tmp_path):
    # VA11 is a warning about a legitimate crop -> file byte-identical.
    p = write_fix(tmp_path, "s.svg",
                  '<svg xmlns="http://www.w3.org/2000/svg" width="100" '
                  'height="50" viewBox="0 0 300 100" '
                  'preserveAspectRatio="xMidYMid slice"/>')
    before = p.read_bytes()
    assert M.fix_file(str(p)) == []
    assert p.read_bytes() == before
    assert codes(M.check_path(str(p))) == [M.VA_CROP]


def test_fix_latin1_file_rewrites_encoding_decl(tmp_path):
    p = tmp_path / "l1.svg"
    p.write_bytes('<?xml version="1.0" encoding="iso-8859-1"?>\n'
                  '<svg xmlns="http://www.w3.org/2000/svg" '
                  'viewBox="0 0 9 9"><text>caf\xe9 &nbsp;</text>'
                  '</svg>'.encode("iso-8859-1"))
    changes = M.fix_file(str(p))
    assert any("entity &nbsp;" in c for c in changes)
    data = p.read_bytes()
    assert b'encoding="utf-8"' in data
    assert "café".encode("utf-8") in data
    assert M.check_path(str(p)).findings == []


def test_fix_noop_clean_file_bytes_unchanged(tmp_path):
    p = write_fix(tmp_path, "g.svg", GOOD)
    before = p.read_bytes()
    assert M.fix_file(str(p)) == []
    assert p.read_bytes() == before


def test_fix_json_carries_fixes_key(tmp_path):
    reps = [M.check_markup(GOOD)]
    out = json.loads(M.to_json(reps, [], tol=0.02, strict=False,
                               fixes=[{"path": "x.svg",
                                       "changes": ["did a thing"]}]))
    assert out["fixes"] == [{"path": "x.svg", "changes": ["did a thing"]}]
    out2 = json.loads(M.to_json(reps, [], tol=0.02, strict=False))
    assert out2["fixes"] == []


def test_format_report_fix_lines(tmp_path):
    rep = M.check_markup(GOOD)
    text = M.format_report([rep], ["oops"],
                           [{"path": "a.svg", "changes": ["c1", "c2"]}])
    assert text.startswith("FIX a.svg: c1; c2\n")
    assert "INPUT-ERROR oops" in text


def test_cli_fix_roundtrip(tmp_path):
    bad = write_fix(tmp_path, "b.svg",
                    '<svg xmlns="http://www.w3.org/2000/svg" width="100" '
                    'height="50" viewbox="0 0 300 100">'
                    '<text>&nbsp;</text></svg>')
    r = run_cli(str(bad), "--fix")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "FIX" in r.stdout and "entity &nbsp;" in r.stdout
    assert "viewbox -> viewBox" in r.stdout
    r = run_cli(str(bad), "--quiet", "--fix")
    assert r.stdout.strip().endswith("0 file(s) fixed")
    r = run_cli(str(bad))
    assert r.returncode == 0  # fixed on disk, rc reflects what REMAINS
