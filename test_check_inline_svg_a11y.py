"""W175 — check_inline_svg_a11y.py behavior pins.

Pure-behavior tests: importlib unique-spec, tmp_path fixtures only (tiny
synthetic HTML pages with inline <svg>). No live-census pins, no repo copy.
"""
import importlib.util
import json
import sys
from pathlib import Path

TOOL = Path(__file__).resolve().parent / "scripts" / "check_inline_svg_a11y.py"


def _load():
    spec = importlib.util.spec_from_file_location("inline_svg_a11y_w175", TOOL)
    mod = importlib.util.module_from_spec(spec)
    # dataclasses introspects sys.modules[cls.__module__]; an unregistered
    # unique-spec module makes that None, so register before exec.
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


isa = _load()
audit_site, judge_page_records, render_md, main = (
    isa.audit_site, isa.judge_page_records, isa.render_md, isa.main)
parse_page = isa.parse_page


# --------------------------------------------------------------------------
# fixtures
# --------------------------------------------------------------------------
def _site(tmp_path, pages):
    """Write ``{relpath: html}`` under ``<tmp_path>/site`` and return the root."""
    root = tmp_path / "site"
    for rel, body in pages.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    return root


def _page(svg, extra=""):
    return (f"<!doctype html><html><head><title>t</title></head>"
            f"<body>{extra}{svg}</body></html>")


def _report(tmp_path, pages, glob="**/*.html"):
    root = _site(tmp_path, pages)
    return audit_site(root, glob)


def _only_laws(report):
    return [f["law"] for f in report["findings"]]


def _shapes(report):
    return [r["shape"] for r in report["svg_rows"]]


def _findings_for(report, law):
    return [f for f in report["findings"] if f["law"] == law]


# --------------------------------------------------------------------------
# DECORATIVE shapes
# --------------------------------------------------------------------------
def test_aria_hidden_true_is_decorative_and_clean(tmp_path):
    r = _report(tmp_path, {"a.html": _page(
        '<svg aria-hidden="true" viewBox="0 0 8 8"><path/></svg>')})
    assert r["findings_total"] == 0
    assert r["svgs_decorative"] == 1
    assert _shapes(r) == ["decorative"]


def test_role_presentation_is_decorative(tmp_path):
    r = _report(tmp_path, {"a.html": _page(
        '<svg role="presentation" viewBox="0 0 8 8"><path/></svg>')})
    assert r["findings_total"] == 0
    assert _shapes(r) == ["decorative"]


def test_role_none_is_decorative(tmp_path):
    r = _report(tmp_path, {"a.html": _page(
        '<svg role="none" viewBox="0 0 8 8"><path/></svg>')})
    assert r["findings_total"] == 0
    assert _shapes(r) == ["decorative"]


def test_aria_hidden_false_is_not_decorative(tmp_path):
    # aria-hidden="false" + role=img + no name -> S2 (false does not hide).
    r = _report(tmp_path, {"a.html": _page(
        '<svg aria-hidden="false" role="img" viewBox="0 0 8 8"/>')})
    assert _only_laws(r) == ["S2"]
    assert _shapes(r) == ["violation"]


def test_hidden_plus_role_img_is_a1_advisory_and_rc_independent(tmp_path):
    page = _page('<svg aria-hidden="true" role="img" viewBox="0 0 8 8"/>')
    root = _site(tmp_path, {"a.html": page})
    r = audit_site(root, "**/*.html")
    assert r["advisories_total"] == 1
    assert r["advisories"][0]["law"] == "A1"
    assert r["findings_total"] == 0          # advisory never fails
    assert _shapes(r) == ["decorative"]      # hidden wins over role=img
    assert main(["--root", str(root), "--quiet"]) == 0


# --------------------------------------------------------------------------
# NAMED shapes
# --------------------------------------------------------------------------
def test_role_img_with_aria_label_is_named(tmp_path):
    r = _report(tmp_path, {"a.html": _page(
        '<svg role="img" aria-label="Throughput chart" viewBox="0 0 8 8"/>')})
    assert r["findings_total"] == 0
    assert r["svgs_named"] == 1
    row = r["svg_rows"][0]
    assert row["name_source"] == "aria-label"
    assert row["name_preview"] == "Throughput chart"


def test_unquoted_attributes_are_parsed(tmp_path):
    # HTML5 unquoted attribute values: role=img aria-label=X (live site shape
    # on architecture.html / recruiter-pack.html).
    r = _report(tmp_path, {"a.html": _page(
        '<svg viewBox="0 0 8 8" role=img aria-label="Unquoted label"/>')})
    assert r["findings_total"] == 0
    assert r["svg_rows"][0]["name_source"] == "aria-label"


def test_role_img_with_title_child_is_named(tmp_path):
    r = _report(tmp_path, {"a.html": _page(
        '<svg role="img" viewBox="0 0 8 8"><title>Latency curve</title>'
        '<path/></svg>')})
    assert r["findings_total"] == 0
    assert r["svg_rows"][0]["name_source"] == "title"


def test_labelledby_resolves_page_wide_even_below_the_svg(tmp_path):
    # The id target is defined AFTER the graphic: resolution is deferred to
    # the end of the page parse.
    r = _report(tmp_path, {"a.html": _page(
        '<svg role="img" aria-labelledby="cap" viewBox="0 0 8 8"/>'
        '<p id="cap">Caption defined below</p>')})
    assert r["findings_total"] == 0
    row = r["svg_rows"][0]
    assert row["name_source"] == "aria-labelledby"
    assert row["name_preview"] == "Caption defined below"


def test_labelledby_multiple_ids_concatenate_and_tolerate_dangling(tmp_path):
    r = _report(tmp_path, {"a.html": _page(
        '<svg role="img" aria-labelledby="a b ghost" viewBox="0 0 8 8"/>'
        '<span id="a">Alpha </span><span id="b">Beta</span>')})
    assert r["findings_total"] == 0
    assert r["svg_rows"][0]["name_preview"] == "Alpha Beta"


def test_aria_label_takes_precedence_over_empty_title(tmp_path):
    page = ('<svg role="img" aria-label="Real label" viewBox="0 0 8 8">'
            '<title></title></svg>')
    r = _report(tmp_path, {"a.html": _page(page)})
    assert r["findings_total"] == 0
    assert r["svg_rows"][0]["name_source"] == "aria-label"


def test_labelledby_takes_precedence_over_title(tmp_path):
    page = ('<svg role="img" aria-labelledby="cap" viewBox="0 0 8 8">'
            '<title>ignored</title></svg><span id="cap">Cap</span>')
    r = _report(tmp_path, {"a.html": _page(page)})
    assert r["findings_total"] == 0
    assert r["svg_rows"][0]["name_source"] == "aria-labelledby"


def test_unclosed_svg_still_yields_a_record(tmp_path):
    # html.parser never sees an end tag: the record is created at the start
    # tag, so the judgment does not depend on well-formed nesting.
    r = _report(tmp_path, {"a.html": _page(
        '<svg role="img" aria-label="Unterminated" viewBox="0 0 8 8">'
        '<path d="M0 0"/>')})
    assert r["svgs_total"] == 1
    assert r["findings_total"] == 0
    assert r["svg_rows"][0]["name_source"] == "aria-label"


# --------------------------------------------------------------------------
# VIOLATION shapes
# --------------------------------------------------------------------------
def test_bare_svg_is_s1(tmp_path):
    r = _report(tmp_path, {"a.html": _page(
        '<svg viewBox="0 0 8 8"><path/></svg>')})
    assert _only_laws(r) == ["S1"]
    f = _findings_for(r, "S1")[0]
    assert f["code"] == "svg_missing_role"
    assert f["line"] == 1          # single-line fixture: the svg IS line 1
    assert _shapes(r) == ["violation"]


def test_bare_svg_with_title_child_is_still_s1(tmp_path):
    # The law is about the accessibility-tree SHAPE: a <title> without
    # role="img" does not rescue a bare svg.
    r = _report(tmp_path, {"a.html": _page(
        '<svg viewBox="0 0 8 8"><title>T</title></svg>')})
    assert _only_laws(r) == ["S1"]


def test_role_img_without_name_source_is_s2(tmp_path):
    r = _report(tmp_path, {"a.html": _page(
        '<svg role="img" viewBox="0 0 8 8"><path/></svg>')})
    assert _only_laws(r) == ["S2"]
    assert _findings_for(r, "S2")[0]["code"] == "svg_role_img_unnamed"


def test_empty_aria_label_is_s3(tmp_path):
    r = _report(tmp_path, {"a.html": _page(
        '<svg role="img" aria-label="" viewBox="0 0 8 8"/>')})
    assert _only_laws(r) == ["S3"]
    assert "empty aria-label" in _findings_for(r, "S3")[0]["detail"]


def test_whitespace_aria_label_is_s3(tmp_path):
    r = _report(tmp_path, {"a.html": _page(
        '<svg role="img" aria-label="   " viewBox="0 0 8 8"/>')})
    assert _only_laws(r) == ["S3"]


def test_dangling_labelledby_is_s3(tmp_path):
    r = _report(tmp_path, {"a.html": _page(
        '<svg role="img" aria-labelledby="nope" viewBox="0 0 8 8"/>')})
    assert _only_laws(r) == ["S3"]
    assert "nope" in _findings_for(r, "S3")[0]["detail"]


def test_labelledby_target_with_empty_text_is_s3(tmp_path):
    r = _report(tmp_path, {"a.html": _page(
        '<svg role="img" aria-labelledby="e" viewBox="0 0 8 8"/>'
        '<span id="e">   </span>')})
    assert _only_laws(r) == ["S3"]


def test_empty_title_child_is_s3(tmp_path):
    r = _report(tmp_path, {"a.html": _page(
        '<svg role="img" viewBox="0 0 8 8"><title>  </title></svg>')})
    assert _only_laws(r) == ["S3"]


def test_all_laws_together_in_one_page(tmp_path):
    page = (
        '<svg viewBox="0 0 8 8"/>                        '   # line 1  S1
        '<svg role="img" viewBox="0 0 8 8"/>               '  # line 2  S2
        '<svg role="img" aria-label="" viewBox="0 0 8 8"/> '  # line 3  S3
        '<svg role="img" aria-label="ok" viewBox="0 0 8 8"/>'  # line 4 named
        '<svg aria-hidden="true" viewBox="0 0 8 8"/>')         # line 5 decorative
    r = _report(tmp_path, {"a.html": _page(page)})
    assert _only_laws(r) == ["S1", "S2", "S3"]      # sorted by line
    assert r["svgs_named"] == 1 and r["svgs_decorative"] == 1
    lines = [f["line"] for f in r["findings"]]
    assert lines == sorted(lines)


# --------------------------------------------------------------------------
# nesting
# --------------------------------------------------------------------------
def test_nested_svg_title_belongs_to_innermost_open_svg(tmp_path):
    page = ('<svg role="img" aria-labelledby="outer" viewBox="0 0 8 8">'
            '<title>Outer chart</title>'
            '<svg aria-hidden="true" viewBox="0 0 4 4"><path/></svg>'
            '</svg><span id="outer">Outer name</span>')
    r = _report(tmp_path, {"a.html": _page(page)})
    assert r["svgs_total"] == 2
    rows = sorted(r["svg_rows"], key=lambda x: x["depth"])
    assert rows[0]["shape"] == "named"                 # outer, depth 0
    assert rows[0]["name_source"] == "aria-labelledby"
    assert rows[1]["shape"] == "decorative"            # inner, depth 1
    assert rows[1]["depth"] == 1
    assert r["findings_total"] == 0


def test_nested_bare_svg_is_s1_without_stealing_outer_name(tmp_path):
    page = ('<svg role="img"><title>Named outer</title>'
            '<svg viewBox="0 0 4 4"><path/></svg></svg>')
    r = _report(tmp_path, {"a.html": _page(page)})
    assert _only_laws(r) == ["S1"]
    rows = sorted(r["svg_rows"], key=lambda x: x["depth"])
    assert rows[0]["shape"] == "named"
    assert rows[1]["shape"] == "violation"


# --------------------------------------------------------------------------
# CLI / report contract
# --------------------------------------------------------------------------
def test_main_rc_law_clean_findings_bad_root(tmp_path):
    root_clean = _site(tmp_path / "clean", {"a.html": _page(
        '<svg aria-hidden="true" viewBox="0 0 8 8"/>')})
    root_dirty = _site(tmp_path / "dirty", {"a.html": _page(
        '<svg viewBox="0 0 8 8"/>')})
    assert main(["--root", str(root_clean), "--quiet"]) == 0
    assert main(["--root", str(root_dirty), "--quiet"]) == 2
    assert main(["--root", str(tmp_path / "missing"), "--quiet"]) == 1


def test_json_and_md_reports_are_written_and_consistent(tmp_path):
    root = _site(tmp_path, {"a.html": _page(
        '<svg viewBox="0 0 8 8"/>'
        '<svg role="img" aria-label="ok" viewBox="0 0 8 8"/>')})
    j = tmp_path / "out" / "r.json"
    m = tmp_path / "out" / "r.md"
    rc = main(["--root", str(root), "--quiet", "--json", str(j), "--md", str(m)])
    assert rc == 2
    payload = json.loads(j.read_text(encoding="utf-8"))
    assert payload["schema"] == isa.SCHEMA
    assert payload["findings_total"] == 1 and payload["by_law"] == {"S1": 1}
    md = m.read_text(encoding="utf-8")
    assert "# Inline-SVG accessibility audit" in md
    assert "svg_missing_role" in md
    assert "`a.html`" in md


def test_glob_scoping_excludes_subtree_pages(tmp_path):
    root = _site(tmp_path, {
        "a.html": _page('<svg viewBox="0 0 8 8"/>'),
        "cases/b.html": _page('<svg viewBox="0 0 8 8"/>'),
    })
    r_all = audit_site(root, "**/*.html")
    r_root = audit_site(root, "*.html")
    assert r_all["svgs_total"] == 2
    assert r_root["svgs_total"] == 1
    assert r_root["page_rows"][0]["page"] == "a.html"


def test_determinism_two_runs_byte_identical_json(tmp_path):
    root = _site(tmp_path, {"a.html": _page(
        '<svg viewBox="0 0 8 8"/><svg role="img" viewBox="0 0 8 8"/>'
        '<svg role="img" aria-label="" viewBox="0 0 8 8"/>')})
    j1, j2 = tmp_path / "1.json", tmp_path / "2.json"
    main(["--root", str(root), "--quiet", "--json", str(j1)])
    main(["--root", str(root), "--quiet", "--json", str(j2)])
    assert j1.read_bytes() == j2.read_bytes()


def test_findings_and_advisories_sorted_by_page_line(tmp_path):
    root = _site(tmp_path, {
        "z.html": _page('<svg viewBox="0 0 8 8"/>'
                        '<svg role="img" viewBox="0 0 8 8"/>'),
        "a.html": _page('<svg viewBox="0 0 8 8"/>'),
    })
    r = audit_site(root, "**/*.html")
    keys = [(f["page"], f["line"]) for f in r["findings"]]
    assert keys == sorted(keys)
    assert keys[0][0] == "a.html"


def test_page_rows_census_counts(tmp_path):
    root = _site(tmp_path, {"a.html": _page(
        '<svg aria-hidden="true" viewBox="0 0 8 8"/>'
        '<svg role="img" aria-label="ok" viewBox="0 0 8 8"/>'
        '<svg viewBox="0 0 8 8"/>')})
    r = audit_site(root, "**/*.html")
    row = r["page_rows"][0]
    assert (row["svgs"], row["decorative"], row["named"],
            row["violations"]) == (3, 1, 1, 1)
    assert r["pages_with_svgs"] == 1


def test_subtree_flag_per_page(tmp_path):
    root = _site(tmp_path, {
        "a.html": _page('<svg viewBox="0 0 8 8"/>'),
        "cases/b.html": _page('<svg viewBox="0 0 8 8"/>'),
    })
    r = audit_site(root, "**/*.html")
    flags = {row["page"]: row["subtree"] for row in r["page_rows"]}
    assert flags == {"a.html": False, "cases/b.html": True}


def test_parse_page_returns_read_error_for_missing_file(tmp_path):
    audit, errs = parse_page(tmp_path / "ghost.html", "ghost.html")
    assert errs and errs[0].startswith("read_error")
    assert audit.records == []


def test_head_title_is_not_attributed_to_any_svg(tmp_path):
    # <title> in <head> (no open svg) must not become a stray name source;
    # the body svg is bare -> S1 only, name_source stays None.
    r = _report(tmp_path, {"a.html": _page(
        '<svg viewBox="0 0 8 8"><path/></svg>')})
    assert _only_laws(r) == ["S1"]
    assert r["svg_rows"][0]["name_source"] is None