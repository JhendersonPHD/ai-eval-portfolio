#!/usr/bin/env python3
"""Wave 102 pins — tools/release_changelog_html.py.

Behavioural laws over the JSON->HTML semantic changelog CLI: schema law,
semver law + duplicate refusal, STRICT-ISO date law (hand-rolled calendar
check, pre-Gregorian floor), order law (releases in input order, sections
in the FIXED Keep-a-Changelog order, entries in input order), semantic
structure (section/ol/article/heading hierarchy per --heading-level),
NO-ARIA-LABEL-ON-TIME, entry law + escaping, empty-section law, summary
law, zero-external-asset law, determinism, and the rc law + JSON payload.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOL = REPO / "release_changelog_html.py"
EXAMPLE = REPO / "release_changelog_example.json"

_spec = importlib.util.spec_from_file_location("crl", TOOL)
crl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(crl)


def _rel(version="1.0.0", date="2026-01-02", changes=None, **extra):
    d = {"version": version, "date": date,
         "changes": changes if changes is not None else
         [{"type": "Added", "text": "a thing"}]}
    d.update(extra)
    return d


def _doc(rels, **extra):
    d = {"schema": crl.SCHEMA, "releases": rels}
    d.update(extra)
    return d


def _json(tmp_path, doc, name="d.json"):
    p = tmp_path / name
    p.write_text(json.dumps(doc), encoding="utf-8")
    return p


def _run(*argv):
    return subprocess.run([sys.executable, str(TOOL), *argv],
                          capture_output=True, text=True)


def _render(doc, title="T", level=2):
    return crl.render(crl.build_payload(doc, title, level))


# ----------------------------------------------------------------- input
def test_example_json_parses():
    doc, errors = crl.read_json(EXAMPLE)
    assert errors == []
    p = crl.build_payload(doc, "T", 2)
    assert p["n_releases"] == 3
    assert p["n_changes"] == 9
    assert p["latest_version"] == "1.4.0"
    assert p["latest_date"] == "2026-12-21"


def test_schema_law(tmp_path):
    for doc in ({"schema": "other", "releases": [_rel()]},
                {"releases": [_rel()]},
                {"schema": crl.SCHEMA, "releases": []},
                {"schema": crl.SCHEMA, "releases": "x"},
                {"schema": crl.SCHEMA},
                [1, 2]):
        _, errors = crl.read_json(_json(tmp_path, doc))
        assert len(errors) == 1, doc
    p = tmp_path / "raw.json"
    p.write_text("{not json", encoding="utf-8")
    assert "bad JSON" in crl.read_json(p)[1][0]
    assert "not a file" in crl.read_json(tmp_path / "no.json")[1][0]
    p.write_bytes(b'{"schema": "\xff"}')
    assert "non-UTF-8" in crl.read_json(p)[1][0]


def test_version_law_rejects_non_semver_and_duplicates(tmp_path):
    doc = _doc([_rel("v1.4.0"), _rel("1.4"), _rel("latest"),
                _rel("1.4.0"), _rel("1.4.0"), _rel("2.0.0-rc.1")])
    _, errors = crl.read_json(_json(tmp_path, doc))
    joined = "\n".join(errors)
    assert "release 1: version 'v1.4.0' is not semver" in joined
    assert "release 2: version '1.4' is not semver" in joined
    assert "release 3: version 'latest' is not semver" in joined
    assert "release 5: duplicate version '1.4.0'" in joined
    assert "release 6" not in joined          # valid prerelease is silent
    assert len(errors) == 4


def test_date_law_strict_iso_and_gregorian(tmp_path):
    bad = ["2026-1-2", "20260102", "2026-W01-1", "2026-02-29",
           "2026-13-01", "2026-00-10", "2026-04-31", "1582-10-14",
           "not-a-date", 20260102, None]
    doc = _doc([_rel(f"{i}.0.0", b) for i, b in enumerate(bad, start=1)]
               + [_rel("9.9.9", "2024-02-29")])
    _, errors = crl.read_json(_json(tmp_path, doc))
    assert len(errors) == len(bad)
    assert all(f"release {i}: date" in e
               for i, e in enumerate(errors, start=1))
    assert "release 12" not in "\n".join(errors)   # 2024 leap day is valid


def test_gregorian_floor_boundary():
    assert crl._valid_day("1582-10-15") is True
    assert crl._valid_day("1582-10-14") is False
    assert crl._valid_day("2000-02-29") is True    # 400-year rule
    assert crl._valid_day("1900-02-29") is False   # 100-year rule


def test_changes_must_be_non_empty_and_typed(tmp_path):
    doc = _doc([
        _rel("1.0.0", changes=[]),
        _rel("1.1.0", changes="x"),
        _rel("1.2.0", changes=[{"type": "Improved", "text": "t"}]),
        _rel("1.3.0", changes=[{"type": "Added", "text": "  "}]),
        _rel("1.4.0", changes=[["not", "object"]]),
        _rel("1.5.0", changes=[{"type": "Added"}]),
        _rel("1.6.0", changes=[{"type": "Added", "text": "ok"}]),
    ])
    _, errors = crl.read_json(_json(tmp_path, doc))
    joined = "\n".join(errors)
    assert "release 1: changes must be a non-empty list" in joined
    assert "release 2: changes must be a non-empty list" in joined
    assert "release 3: change 1: unknown type 'Improved'" in joined
    assert "release 4: change 1: text must be a non-empty string" in joined
    assert "release 5: change 1 is not an object" in joined
    assert "release 6: change 1: text must be a non-empty string" in joined
    assert "release 7" not in joined
    assert len(errors) == 6


def test_release_and_title_shape_laws(tmp_path):
    doc = _doc([["not", "object"], _rel("1.0.0", title=""),
                _rel("1.1.0", title=7), _rel("1.2.0", title="ok")])
    _, errors = crl.read_json(_json(tmp_path, doc))
    joined = "\n".join(errors)
    assert "release 1: not an object" in joined
    assert "release 2: title must be a non-empty string" in joined
    assert "release 3: title must be a non-empty string" in joined
    assert "release 4" not in joined


# --------------------------------------------------------------- payload
def test_section_order_is_canonical_not_input_order():
    doc = _doc([_rel("1.0.0", changes=[
        {"type": "Security", "text": "s"},
        {"type": "Added", "text": "a"},
        {"type": "Fixed", "text": "f"},
        {"type": "Removed", "text": "r"},
        {"type": "Changed", "text": "c"},
        {"type": "Deprecated", "text": "d"},
    ])])
    p = crl.build_payload(doc, "T", 2)
    assert [s["type"] for s in p["releases"][0]["sections"]] == \
        list(crl.SECTION_ORDER)
    assert p["releases"][0]["n_changes"] == 6
    assert p["section_order"] == list(crl.SECTION_ORDER)


def test_entries_keep_input_order_within_a_section():
    doc = _doc([_rel("1.0.0", changes=[
        {"type": "Added", "text": "first"},
        {"type": "Fixed", "text": "mid"},
        {"type": "Added", "text": "second"},
    ])])
    p = crl.build_payload(doc, "T", 2)
    added = p["releases"][0]["sections"][0]
    assert added["entries"] == ["first", "second"]


def test_releases_keep_input_order_and_latest_is_first():
    doc = _doc([_rel("2.0.0", "2026-05-05"), _rel("9.9.9", "2020-01-01")])
    p = crl.build_payload(doc, "T", 2)
    assert [r["version"] for r in p["releases"]] == ["2.0.0", "9.9.9"]
    assert p["latest_version"] == "2.0.0"      # input position, not max()


def test_empty_sections_are_dropped_from_the_payload():
    doc = _doc([_rel("1.0.0", changes=[{"type": "Fixed", "text": "f"}])])
    p = crl.build_payload(doc, "T", 2)
    assert [s["type"] for s in p["releases"][0]["sections"]] == ["Fixed"]
    assert p["n_changes"] == 1


# ---------------------------------------------------------------- render
def test_semantic_structure_and_heading_hierarchy():
    svg = _render(_doc([_rel("1.0.0"), _rel("1.1.0")]))
    assert svg.startswith('<section class="crl-wrap" '
                          'aria-labelledby="crl-h">')
    assert '<h2 id="crl-h" class="crl-title">T</h2>' in svg
    assert '<ol class="crl-releases">' in svg
    assert svg.count('<article class="crl-rel">') == 2
    assert svg.count('<h3 class="crl-relhead">') == 2
    assert svg.count('<h4 class="crl-sechead">') == 2
    assert svg.count('<ul class="crl-entries">') == 2
    assert svg.count('<li class="crl-entry">') == 2
    # releases are <li> children of the <ol>
    assert svg.index("<ol") < svg.index("<article")


def test_heading_level_option_shifts_the_whole_hierarchy():
    svg = _render(_doc([_rel()]), level=1)
    assert '<h1 id="crl-h" class="crl-title">' in svg
    assert '<h2 class="crl-relhead">' in svg
    assert '<h3 class="crl-sechead">' in svg
    svg = _render(_doc([_rel()]), level=4)
    assert '<h4 id="crl-h"' in svg and '<h5 class="crl-relhead">' in svg
    assert '<h6 class="crl-sechead">' in svg


def test_time_element_law():
    svg = _render(_doc([_rel("1.0.0", "2026-03-04")]))
    assert '<time class="crl-date" datetime="2026-03-04">2026-03-04' in svg
    assert "<time " in svg and "aria-label" not in svg.split("<time ")[1] \
        .split(">")[0]


def test_entry_escaping_law():
    doc = _doc([_rel(changes=[{"type": "Added",
                               "text": '<b>"x"</b> & <script>y</script>'}])])
    svg = _render(doc)
    assert "<b>" not in svg and "&lt;b&gt;" in svg
    assert "<script>" not in svg and "&lt;script&gt;" in svg
    assert "&amp;" in svg


def test_release_title_renders_only_when_present():
    with_title = _render(_doc([_rel(title="Summary line")]))
    assert '<p class="crl-reltitle">Summary line</p>' in with_title
    without = _render(_doc([_rel()]))
    assert 'class="crl-reltitle"' not in without


def test_summary_law_states_counts_and_newest_release():
    doc = _doc([_rel("2.0.0", "2026-05-05",
                     changes=[{"type": "Added", "text": "a"},
                              {"type": "Fixed", "text": "b"}]),
                _rel("1.0.0", "2026-01-01")])
    svg = _render(doc)
    summary = svg.split('<p class="crl-summary">')[1].split("</p>")[0]
    assert "2 releases" in summary and "3 changes" in summary
    assert "newest 2.0.0 (2026-05-05)" in summary


def test_singular_plural_in_summary_and_release_head():
    svg = _render(_doc([_rel("1.0.0")]))
    assert "1 release ·" in svg and "1 change ·" in svg
    assert "· 1 change</span>" in svg


def test_zero_external_asset_and_no_script_laws():
    svg = _render(_doc([_rel()]))
    assert "http://" not in svg and "https://" not in svg
    assert "<script" not in svg and "<link" not in svg
    assert "@import" not in svg and "xlink" not in svg and "<img" not in svg
    assert "<style>" in svg
    assert svg.rstrip().endswith("</section>")


def test_determinism():
    doc = _doc([_rel("1.0.0"), _rel("1.1.0")])
    assert _render(doc) == _render(doc)


# ------------------------------------------------------------------- CLI
def test_cli_rc0_snippet_json_and_out(tmp_path):
    p = _json(tmp_path, _doc([_rel("1.0.0"), _rel("1.1.0")]))
    r = _run(str(p))
    assert r.returncode == 0 and r.stdout.startswith("<section")
    payload = json.loads(_run(str(p), "--json").stdout)
    assert payload["n_releases"] == 2 and payload["json"] == str(p)
    assert payload["releases"][0]["sections"][0]["type"] == "Added"
    out = tmp_path / "sub" / "s.html"
    r = _run(str(p), "--out", str(out))
    assert r.returncode == 0 and r.stdout == ""
    assert out.read_text(encoding="utf-8").startswith("<section")


def test_cli_violations_rc1_all_reasons(tmp_path):
    doc = _doc([_rel("1.0"), _rel("1.0.0", "2026-02-30")])
    r = _run(str(_json(tmp_path, doc)))
    assert r.returncode == 1 and r.stdout == ""
    assert "release 1: version '1.0' is not semver" in r.stderr
    assert "release 2: date '2026-02-30' is not a real Gregorian" in r.stderr


def test_cli_heading_level_bounds(tmp_path):
    p = _json(tmp_path, _doc([_rel()]))
    for bad in ("0", "5", "-1"):
        assert _run(str(p), "--heading-level", bad).returncode == 1
    assert _run(str(p), "--heading-level", "3").returncode == 0


def test_cli_title_precedence(tmp_path):
    p = _json(tmp_path, _doc([_rel()], title="from-doc"))
    assert "from-doc" in _run(str(p)).stdout
    r = _run(str(p), "--title", "from-flag")
    assert "from-flag" in r.stdout and "from-doc" not in r.stdout
    assert crl.DEFAULT_TITLE in _run(str(_json(tmp_path, _doc([_rel()])))
                                     ).stdout


def test_cli_example_end_to_end(tmp_path):
    out = tmp_path / "ex.html"
    r = _run(str(EXAMPLE), "--out", str(out))
    assert r.returncode == 0, r.stderr
    html = out.read_text(encoding="utf-8")
    assert "1.4.0" in html and "1.2.0-rc.1" in html
    assert "9 changes" in html
    assert html.count('<article class="crl-rel">') == 3
    assert ">Deprecated<" in html and ">Security<" in html
    # the example must satisfy the zero-CDN law literally, entry text included
    assert "http://" not in html and "https://" not in html
    assert "<script" not in html


def test_module_main_smoke(capsys, tmp_path):
    p = _json(tmp_path, _doc([_rel()]))
    assert crl.main([str(p)]) == 0
    assert capsys.readouterr().out.startswith("<section")
    with contextlib.redirect_stderr(io.StringIO()):
        assert crl.main([str(tmp_path / "missing.json")]) == 1
