#!/usr/bin/env python3
"""Targeted tests for tools/check_svg_desc_a11y.py (W372, mm4).

Every test asserts a law a consumer would hit: a desc that exists but is never
wired, a describedby that points nowhere, a desc doubling as the name, and a
role=img with no name. Fixtures are tiny tmp_path files only.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_svg_desc_a11y as mod  # noqa: E402


def kinds(res: dict) -> list[str]:
    return [f["kind"] for f in res["findings"]]


def laws(res: dict) -> list[str]:
    return sorted({f["law"] for f in res["findings"]})


# ---------------------------------------------------------------- D1 orphan
def test_desc_without_id_is_orphan():
    res = mod.audit_text(
        '<svg role="img" aria-label="Chart"><title>Chart</title>'
        "<desc>Quarterly revenue rising.</desc></svg>"
    )
    assert "orphan_desc" in kinds(res)
    assert res["census"]["desc_present"] == 1
    assert res["census"]["desc_wired"] == 0


def test_desc_with_id_never_cited_is_orphan():
    res = mod.audit_text(
        '<svg role="img" aria-label="Chart"><title>Chart</title>'
        '<desc id="d1">Revenue rose.</desc></svg>'
    )
    assert "orphan_desc" in kinds(res)
    assert res["census"]["desc_wired"] == 0


def test_wired_desc_is_clean():
    res = mod.audit_text(
        '<svg role="img" aria-label="Chart" aria-describedby="d1">'
        "<title>Chart</title>"
        '<desc id="d1">Revenue rose 12%.</desc></svg>'
    )
    assert res["findings"] == []
    assert res["census"]["desc_wired"] == 1
    assert res["census"]["desc_present"] == 1


def test_desc_cited_by_a_sibling_element_counts_as_wired():
    """Census is document-wide: any aria-describedby citing the id wires it."""
    res = mod.audit_text(
        '<figure><svg role="img" aria-label="Chart">'
        '<desc id="d1">Revenue rose.</desc></svg>'
        '<p aria-describedby="d1">caption</p></figure>'
    )
    assert "orphan_desc" not in kinds(res)
    assert res["census"]["desc_wired"] == 1


def test_desc_cited_only_by_labelledby_is_not_an_orphan():
    """Regression: real site/charts cite desc via aria-labelledby. That desc
    DOES reach AT, so it is a D3 misuse and must not also fire D1."""
    res = mod.audit_text(
        '<svg role="img" aria-label="CS 35" '
        'aria-labelledby="t d1">'
        '<title id="t">Chart</title>'
        '<desc id="d1">Four-panel bar chart.</desc></svg>'
    )
    assert "orphan_desc" not in kinds(res)
    assert "desc_used_as_name" in kinds(res)
    assert res["census"]["desc_wired"] == 0


def test_standalone_file_downgrades_d3_to_advisory():
    """A bare .svg is embedded via <img src>, making internal markup inert."""
    src = ('<svg role="img" aria-labelledby="d1">'
           '<desc id="d1">Long description.</desc></svg>')
    inline = mod.audit_text(src, standalone=False)
    alone = mod.audit_text(src, standalone=True)
    assert "D3" in laws(inline)
    assert "A5" in laws(alone)
    assert "D3" not in laws(alone)
    assert not any(f["law"].startswith("D") for f in alone["findings"])


def test_standalone_file_keeps_d1_as_fail():
    """D1 is not downgraded: an unwired desc is dead text either way."""
    res = mod.audit_text('<svg role="img" aria-label="C">'
                         "<desc>Unwired.</desc></svg>", standalone=True)
    assert "D1" in laws(res)


def test_one_file_yields_one_finding_per_desc():
    """D1 and D3 must never both fire for the same desc element."""
    res = mod.audit_text(
        '<svg role="img" aria-labelledby="d1"><desc id="d1">Text.</desc></svg>'
    )
    assert sum(1 for f in res["findings"]
               if f["kind"] in ("orphan_desc", "desc_used_as_name")) == 1


# ------------------------------------------------------- D2 dangling ref
def test_describedby_to_missing_id_fails():
    res = mod.audit_text('<svg role="img" aria-label="C" '
                         'aria-describedby="nope"></svg>')
    assert "dangling_describedby" in kinds(res)
    assert "D2" in laws(res)


def test_describedby_to_empty_element_fails():
    res = mod.audit_text('<svg role="img" aria-label="C" '
                         'aria-describedby="e"></svg><p id="e"></p>')
    assert "empty_describedby_target" in kinds(res)


def test_multiple_refs_only_the_bad_one_is_reported():
    res = mod.audit_text(
        '<svg role="img" aria-label="C" aria-describedby="a missing">'
        '<title>C</title><desc id="a">Real description.</desc></svg>'
    )
    dangling = [f for f in res["findings"]
                if f["kind"] == "dangling_describedby"]
    assert len(dangling) == 1
    assert 'missing' in dangling[0]["detail"]
    assert "orphan_desc" not in kinds(res)


# ---------------------------------------------------- D3 desc used as name
def test_desc_used_as_labelledby_name_fails():
    res = mod.audit_text(
        '<svg role="img" aria-labelledby="d1" aria-describedby="d1">'
        '<desc id="d1">A long description.</desc></svg>'
    )
    assert "desc_used_as_name" in kinds(res)
    assert "D3" in laws(res)


def test_desc_identical_to_title_fails():
    res = mod.audit_text(
        '<svg role="img" aria-describedby="d1"><title>Revenue</title>'
        '<desc id="d1">  Revenue  </desc></svg>'
    )
    assert "desc_duplicates_title" in kinds(res)


def test_desc_differing_from_title_is_not_d3():
    res = mod.audit_text(
        '<svg role="img" aria-describedby="d1"><title>Revenue</title>'
        '<desc id="d1">Q3 revenue rose 12% YoY.</desc></svg>'
    )
    assert "D3" not in laws(res)


# -------------------------------------------------------- D4 role=img unnamed
def test_role_img_without_any_name_fails():
    res = mod.audit_text('<svg role="img"><rect width="10" height="10"/></svg>')
    assert "role_img_unnamed" in kinds(res)
    assert res["census"]["overlap_w175_s2"] == 1


def test_role_img_aria_hidden_is_exempt():
    res = mod.audit_text('<svg role="img" aria-hidden="true"></svg>')
    assert "role_img_unnamed" not in kinds(res)


def test_role_img_with_title_child_is_named():
    res = mod.audit_text('<svg role="img"><title>Chart</title></svg>')
    assert "role_img_unnamed" not in kinds(res)


def test_role_img_with_resolvable_labelledby_is_named():
    res = mod.audit_text(
        '<svg role="img" aria-labelledby="h"></svg><h2 id="h">Chart</h2>'
    )
    assert "role_img_unnamed" not in kinds(res)
    assert res["census"]["named_total"] == 1


def test_empty_title_does_not_count_as_a_name():
    res = mod.audit_text('<svg role="img"><title>   </title></svg>')
    assert "role_img_unnamed" in kinds(res)


# ------------------------------------------------------------- advisories
def test_desc_on_unnamed_root_is_advisory_not_fail():
    res = mod.audit_text('<svg aria-describedby="d1">'
                         '<desc id="d1">Floating text.</desc></svg>')
    assert "desc_on_unnamed_root" in kinds(res)
    assert "A1" in laws(res)
    assert not any(f["law"].startswith("D") for f in res["findings"])


def test_describedby_to_non_desc_element_is_advisory():
    res = mod.audit_text(
        '<svg role="img" aria-label="C" aria-describedby="p1"></svg>'
        '<p id="p1">Prose caption.</p>'
    )
    assert "describedby_non_desc" in kinds(res)
    assert not any(f["law"].startswith("D") for f in res["findings"])


def test_duplicate_desc_text_across_roots_is_advisory():
    res = mod.audit_text(
        '<svg role="img" aria-label="A" aria-describedby="d1"><desc id="d1">'
        "Same text.</desc></svg>"
        '<svg role="img" aria-label="B" aria-describedby="d2"><desc id="d2">'
        "Same   text.</desc></svg>"
    )
    dupes = [f for f in res["findings"] if f["kind"] == "duplicate_desc_text"]
    assert len(dupes) == 2
    assert "A3" in laws(res)


def test_aria_hidden_svg_with_desc_is_advisory_only():
    res = mod.audit_text(
        '<svg aria-hidden="true"><desc id="d1">Unreachable.</desc></svg>'
    )
    assert "aria_hidden_with_desc" in kinds(res)
    assert "orphan_desc" not in kinds(res)


# ----------------------------------------------------------------- scoping
def test_nested_svg_title_belongs_to_inner_root():
    """A descendant <title> belongs to the innermost svg, per SVG's model."""
    res = mod.audit_text(
        '<svg role="img" aria-label="Outer">'
        '<svg><title>Inner</title></svg></svg>'
    )
    assert "role_img_unnamed" not in kinds(res)
    assert res["census"]["svg_total"] == 2


def test_script_interior_is_ignored():
    res = mod.audit_text(
        "<script>const t='<svg role=\"img\"><title>x</title></svg>';</script>"
        '<svg role="img" aria-label="Real"></svg>'
    )
    assert res["census"]["svg_total"] == 1


def test_empty_desc_is_not_reported():
    res = mod.audit_text('<svg role="img" aria-label="C">'
                         '<desc id="d1">   </desc></svg>')
    assert res["findings"] == []
    assert res["census"]["desc_present"] == 0


def test_findings_are_deterministic():
    src = ('<svg role="img" aria-describedby="gone"></svg>'
           '<svg><desc id="x">Orphan.</desc></svg>')
    assert mod.audit_text(src) == mod.audit_text(src)


def test_findings_sorted_by_line_then_law():
    res = mod.audit_text(
        '<svg role="img"></svg>\n'
        '<svg role="img" aria-label="B"><desc>Orphan.</desc></svg>'
    )
    lines = [(f["line"], f["law"]) for f in res["findings"]]
    assert lines == sorted(lines)


# --------------------------------------------------------------- CLI / rc
def test_cli_clean_file_exits_zero(tmp_path: Path):
    f = tmp_path / "ok.html"
    f.write_text('<svg role="img" aria-label="C" aria-describedby="d1">'
                 '<desc id="d1">Text.</desc></svg>', encoding="utf-8")
    proc = subprocess.run([sys.executable, mod.__file__, str(f)],
                          capture_output=True, text=True)
    assert proc.returncode == 0
    assert "No findings" in proc.stdout


def test_cli_advisory_only_exits_zero(tmp_path: Path):
    f = tmp_path / "adv.html"
    f.write_text('<svg aria-describedby="d1"><desc id="d1">Text.</desc></svg>',
                 encoding="utf-8")
    proc = subprocess.run([sys.executable, mod.__file__, str(f)],
                          capture_output=True, text=True)
    assert proc.returncode == 0


def test_cli_fail_exits_one(tmp_path: Path):
    f = tmp_path / "bad.html"
    f.write_text('<svg role="img"><desc>Orphan.</desc></svg>',
                 encoding="utf-8")
    proc = subprocess.run([sys.executable, mod.__file__, str(f)],
                          capture_output=True, text=True)
    assert proc.returncode == 1


def test_cli_missing_path_exits_two(tmp_path: Path):
    proc = subprocess.run(
        [sys.executable, mod.__file__, str(tmp_path / "nope.html")],
        capture_output=True, text=True)
    assert proc.returncode == 2
    assert "no such file" in proc.stderr


def test_cli_json_schema_and_census(tmp_path: Path):
    f = tmp_path / "b.html"
    f.write_text('<svg role="img"><desc>Orphan.</desc></svg>', encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, mod.__file__, str(f), "--format", "json"],
        capture_output=True, text=True)
    payload = json.loads(proc.stdout)
    assert payload["schema"] == mod.SCHEMA
    assert payload["census"]["files_total"] == 1
    assert payload["census"]["svg_total"] == 1
    assert payload["census"]["d1"] == 1


def test_cli_directory_recursion(tmp_path: Path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "a.html").write_text('<svg role="img"></svg>',
                                             encoding="utf-8")
    (tmp_path / "sub" / "b.svg").write_text('<svg role="img"></svg>',
                                            encoding="utf-8")
    (tmp_path / "sub" / "c.txt").write_text("ignore", encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, mod.__file__, str(tmp_path), "--format", "json"],
        capture_output=True, text=True)
    payload = json.loads(proc.stdout)
    assert payload["census"]["files_total"] == 2


def test_cli_out_file_and_quiet(tmp_path: Path):
    f = tmp_path / "o.html"
    f.write_text('<svg role="img" aria-label="C"></svg>', encoding="utf-8")
    out = tmp_path / "r.md"
    proc = subprocess.run(
        [sys.executable, mod.__file__, str(f), "--out", str(out), "--quiet"],
        capture_output=True, text=True)
    assert proc.returncode == 0
    assert proc.stdout == ""
    assert out.exists() and "SVG description reachability" in out.read_text()


def test_standalone_svg_file_is_audited(tmp_path: Path):
    f = tmp_path / "chart.svg"
    f.write_text('<svg xmlns="http://www.w3.org/2000/svg" role="img">'
                 "<title>Chart</title><desc>Unwired.</desc></svg>",
                 encoding="utf-8")
    proc = subprocess.run([sys.executable, mod.__file__, str(f)],
                          capture_output=True, text=True)
    assert proc.returncode == 1
    assert "orphan_desc" in proc.stdout


@pytest.mark.parametrize("src,expected", [
    ('<svg role="img"></svg>', "role_img_unnamed"),
    ('<svg role="img" aria-label="C" aria-describedby="z"></svg>',
     "dangling_describedby"),
    ('<svg role="img" aria-label="C"><desc>Unwired.</desc></svg>',
     "orphan_desc"),
])
def test_parametrized_fail_laws(src: str, expected: str):
    assert expected in kinds(mod.audit_text(src))
