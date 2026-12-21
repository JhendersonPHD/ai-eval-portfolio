#!/usr/bin/env python3
"""test_rubric_diff_html.py — Wave 93 pins for tools/rubric_diff_html.py.

Laws under test (tool docstring is the contract): input validation,
classification/order/delta/tags/cell laws, document + a11y laws, CLI
rc 0/1/2, --json/--out/--title.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "rubric_diff_html.py"
V1 = ROOT / "rubric_diff_example_v1.json"
V2 = ROOT / "rubric_diff_example_v2.json"


def _load():
    spec = importlib.util.spec_from_file_location("rubric_diff_html", TOOL)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


rdh = _load()


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def _write(tmp_path: Path, name: str, body: str) -> Path:
    p = tmp_path / name
    p.write_text(body, encoding="utf-8")
    return p


def _rub(tmp_path: Path, name: str, criteria: list, version: str = "vX",
         rubric_name: str = "R") -> Path:
    p = _write(tmp_path, name, json.dumps(
        {"rubric_name": rubric_name, "version": version,
         "criteria": criteria}))
    return p


# ------------------------------------------------------------- module ------
def test_tool_exists_and_loads():
    assert TOOL.is_file()
    assert callable(rdh.main)


def test_status_rank_law():
    assert rdh.STATUS_RANK == {"CHANGED": 0, "ADDED": 1, "REMOVED": 2,
                               "UNCHANGED": 3}


def test_badge_colors():
    assert rdh.BADGE_COLORS["ADDED"] == "#3fb950"
    assert rdh.BADGE_COLORS["REMOVED"] == "#f85149"
    assert rdh.BADGE_COLORS["CHANGED"] == "#d29922"
    assert rdh.BADGE_COLORS["UNCHANGED"] == "#8b949e"


# ---------------------------------------------------------- load_rubric ----
def test_load_fixture_v1():
    r = rdh.load_rubric(V1)
    assert r["rubric_name"] == "VexPivot Answer-Quality Rubric"
    assert r["version"] == "v1"
    assert len(r["criteria"]) == 4
    assert r["criteria"]["RC-01"]["tags"] == ["citation"]


def test_missing_criteria_key(tmp_path):
    p = _write(tmp_path, "a.json", '{"version": "v1"}')
    with pytest.raises(ValueError, match="missing required 'criteria'"):
        rdh.load_rubric(p)


def test_criteria_not_list(tmp_path):
    p = _write(tmp_path, "a.json", '{"criteria": {"RC-01": {}}}')
    with pytest.raises(ValueError, match="must be a list"):
        rdh.load_rubric(p)


def test_item_not_dict(tmp_path):
    p = _rub(tmp_path, "a.json", ["RC-01"])
    with pytest.raises(ValueError, match="must be an object"):
        rdh.load_rubric(p)


def test_id_missing_or_empty(tmp_path):
    p = _rub(tmp_path, "a.json", [{"criterion": "c", "weight": 0.5}])
    with pytest.raises(ValueError, match="non-empty str id"):
        rdh.load_rubric(p)
    p2 = _rub(tmp_path, "b.json",
              [{"id": "", "criterion": "c", "weight": 0.5}])
    with pytest.raises(ValueError, match="non-empty str id"):
        rdh.load_rubric(p2)


def test_duplicate_id(tmp_path):
    p = _rub(tmp_path, "a.json", [
        {"id": "X", "criterion": "c", "weight": 0.5},
        {"id": "X", "criterion": "d", "weight": 0.5}])
    with pytest.raises(ValueError, match="duplicate id"):
        rdh.load_rubric(p)


def test_criterion_not_str(tmp_path):
    p = _rub(tmp_path, "a.json", [{"id": "X", "criterion": 7, "weight": 0.5}])
    with pytest.raises(ValueError, match="str criterion"):
        rdh.load_rubric(p)


def test_weight_bad_types_and_range(tmp_path):
    for bad in ["0.5", True, None, 1.5, -0.1]:
        p = _rub(tmp_path, "w%s.json" % bad,
                 [{"id": "X", "criterion": "c", "weight": bad}])
        with pytest.raises(ValueError, match="numeric weight in \\[0,1\\]"):
            rdh.load_rubric(p)


def test_tags_not_list_of_str(tmp_path):
    p = _rub(tmp_path, "a.json",
             [{"id": "X", "criterion": "c", "weight": 0.5, "tags": "x"}])
    with pytest.raises(ValueError, match="list\\[str\\]"):
        rdh.load_rubric(p)


def test_bad_json_and_non_utf8(tmp_path):
    p = _write(tmp_path, "a.json", "{not json")
    with pytest.raises(ValueError, match="bad JSON"):
        rdh.load_rubric(p)
    q = tmp_path / "b.json"
    q.write_bytes(b'{"criteria": [], "v": "\xff\xfe"}')
    with pytest.raises(ValueError, match="not valid UTF-8"):
        rdh.load_rubric(q)


def test_name_version_default_to_stem(tmp_path):
    p = _write(tmp_path, "myrubric.json", '{"criteria": []}')
    r = rdh.load_rubric(p)
    assert r["rubric_name"] == "myrubric"
    assert r["version"] == "myrubric"


# ------------------------------------------------------------- diff laws ---
def test_fixture_classification():
    r1, r2 = rdh.load_rubric(V1), rdh.load_rubric(V2)
    rows = {r["id"]: r["status"] for r in rdh.diff_rubrics(r1, r2)}
    assert rows == {"RC-01": "CHANGED", "RC-02": "CHANGED",
                    "RC-03": "REMOVED", "RC-04": "UNCHANGED",
                    "RC-05": "ADDED"}


def test_fixture_order_law():
    r1, r2 = rdh.load_rubric(V1), rdh.load_rubric(V2)
    order = [r["id"] for r in rdh.diff_rubrics(r1, r2)]
    assert order == ["RC-01", "RC-02", "RC-05", "RC-03", "RC-04"]


def test_delta_laws():
    r1, r2 = rdh.load_rubric(V1), rdh.load_rubric(V2)
    rows = {r["id"]: r for r in rdh.diff_rubrics(r1, r2)}
    assert rows["RC-05"]["delta"] == pytest.approx(0.2)     # ADDED +w2
    assert rows["RC-03"]["delta"] == pytest.approx(-0.25)   # REMOVED -w1
    assert rows["RC-01"]["delta"] == pytest.approx(0.05)    # CHANGED w2-w1
    assert rows["RC-02"]["delta"] == pytest.approx(0.0)     # zero-delta change
    assert rows["RC-04"]["delta"] is None                   # UNCHANGED


def test_delta_formatting():
    assert rdh._fmt_delta(0.05) == "+0.05"
    assert rdh._fmt_delta(-0.25) == "-0.25"
    assert rdh._fmt_delta(0.0) == "+0"
    assert rdh._fmt(0.35) == "0.35"
    assert rdh._fmt_delta(1 / 3) == "+0.333333"  # rounded to 6dp


def test_tags_order_sensitive(tmp_path):
    a = _rub(tmp_path, "a.json",
             [{"id": "X", "criterion": "c", "weight": 0.5,
               "tags": ["a", "b"]}], version="v1")
    b = _rub(tmp_path, "b.json",
             [{"id": "X", "criterion": "c", "weight": 0.5,
               "tags": ["b", "a"]}], version="v2")
    row = rdh.diff_rubrics(rdh.load_rubric(a), rdh.load_rubric(b))[0]
    assert row["status"] == "CHANGED"


def test_identical_rubrics_all_unchanged(tmp_path):
    a = _rub(tmp_path, "a.json",
             [{"id": "X", "criterion": "c", "weight": 0.5}], version="v1")
    b = _rub(tmp_path, "b.json",
             [{"id": "X", "criterion": "c", "weight": 0.5}], version="v2")
    rows = rdh.diff_rubrics(rdh.load_rubric(a), rdh.load_rubric(b))
    assert [r["status"] for r in rows] == ["UNCHANGED"]


def test_both_empty_no_rows(tmp_path):
    a = _rub(tmp_path, "a.json", [], version="v1")
    b = _rub(tmp_path, "b.json", [], version="v2")
    assert rdh.diff_rubrics(rdh.load_rubric(a), rdh.load_rubric(b)) == []


# --------------------------------------------------------- document law ---
def _fixture_doc() -> str:
    return rdh.render_html(rdh.diff_rubrics(rdh.load_rubric(V1),
                                            rdh.load_rubric(V2)),
                           rdh.load_rubric(V1), rdh.load_rubric(V2))


def test_document_skeleton():
    doc = _fixture_doc()
    assert doc.startswith("<!DOCTYPE html>")
    assert '<html lang="en">' in doc
    assert '<meta charset="utf-8">' in doc
    assert "<style>" in doc and "</style>" in doc
    assert "<main>" in doc
    assert "Generated offline by tools/rubric_diff_html.py" in doc


def test_zero_cdn():
    doc = _fixture_doc()
    assert "<script" not in doc
    assert "<link" not in doc
    assert "http" not in doc  # no external URLs at all


def test_a11y_caption_and_scopes():
    doc = _fixture_doc()
    assert "<caption>Eval-rubric criteria diff" in doc
    assert '<th scope="col">Status</th>' in doc
    assert '<th scope="col">\u0394</th>' in doc
    assert '<th scope="row">RC-01</th>' in doc


def test_badges_text_and_color():
    doc = _fixture_doc()
    for status, color in rdh.BADGE_COLORS.items():
        assert 'class="badge" style="background:%s">%s</span>' % (
            color, status) in doc


def test_summary_and_meta_lines():
    doc = _fixture_doc()
    assert ('<p class="summary" role="status">2 changed \u00b7 1 added '
            '\u00b7 1 removed \u00b7 1 unchanged</p>') in doc
    assert ("VexPivot Answer-Quality Rubric \u2014 v1 \u2192 v2 \u00b7 "
            "v1 has 4 criteria, v2 has 4") in doc


def test_title_default_and_override():
    doc = _fixture_doc()
    assert ("<title>VexPivot Answer-Quality Rubric rubric diff \u2014 "
            "v1 \u2192 v2</title>") in doc
    doc2 = rdh.render_html([], rdh.load_rubric(V1), rdh.load_rubric(V2),
                           title="Recruiter Pack")
    assert "<h1>Recruiter Pack</h1>" in doc2


def test_html_escape_in_criteria():
    r1 = {"path": "a", "rubric_name": "R", "version": "v1",
          "criteria": {"X": {"id": "X", "criterion": "a < b & \"c\"",
                             "weight": 0.5, "tags": []}}}
    r2 = {"path": "b", "rubric_name": "R", "version": "v2",
          "criteria": {"X": {"id": "X", "criterion": "a < b & \"c\"",
                             "weight": 0.5, "tags": []}}}
    doc = rdh.render_html(rdh.diff_rubrics(r1, r2), r1, r2)
    assert "a &lt; b &amp; &quot;c&quot;" in doc


def test_delta_cell_classes():
    rows = [{"id": "P", "status": "ADDED", "criterion_v1": None,
             "criterion_v2": "c", "weight_v1": None, "weight_v2": 0.2,
             "delta": 0.2, "tags_v1": None, "tags_v2": ["t"]},
            {"id": "N", "status": "REMOVED", "criterion_v1": "c",
             "criterion_v2": None, "weight_v1": 0.3, "weight_v2": None,
             "delta": -0.3, "tags_v1": None, "tags_v2": None},
            {"id": "Z", "status": "UNCHANGED", "criterion_v1": "c",
             "criterion_v2": "c", "weight_v1": 0.1, "weight_v2": 0.1,
             "delta": None, "tags_v1": None, "tags_v2": None}]
    html_out = "".join(rdh._delta_cell(r) for r in rows)
    assert '<span class="delta-pos">+0.2</span>' in html_out
    assert '<span class="delta-neg">-0.3</span>' in html_out
    assert rdh._delta_cell(rows[2]) == rdh.EM_DASH


def test_tags_cell_law():
    base = {"tags_v1": None, "tags_v2": None}
    assert rdh._tags_cell({**base, "tags_v1": ["a"], "tags_v2": ["a"]}) == "a"
    assert rdh._tags_cell({**base, "tags_v1": ["a"], "tags_v2": ["b"]}) == \
        "a \u2192 b"
    assert rdh._tags_cell({**base, "tags_v1": None, "tags_v2": ["a"]}) == \
        "\u2014 \u2192 a"
    assert rdh._tags_cell(base) == rdh.EM_DASH


def test_absent_side_cells_em_dash():
    doc = _fixture_doc()
    # RC-05 ADDED: v1 criterion + weight cells are em-dash
    row = [ln for ln in doc.splitlines() if "<th scope=\"row\">RC-05</th>"
           in ln][0]
    assert row.count(rdh.EM_DASH) >= 3


def test_render_deterministic():
    assert _fixture_doc() == _fixture_doc()


# ------------------------------------------------------------------ CLI ----
def test_cli_fixture_stdout_rc0():
    r = _run(str(V1), str(V2))
    assert r.returncode == 0
    assert r.stdout.startswith("<!DOCTYPE html>")


def test_cli_out_file_and_empty_stdout():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "d.html"
        r = _run(str(V1), str(V2), "--out", str(out))
        assert r.returncode == 0
        assert r.stdout == ""
        assert out.read_text() == _run(str(V1), str(V2)).stdout


def test_cli_json_payload():
    r = _run(str(V1), str(V2), "--json")
    assert r.returncode == 0
    p = json.loads(r.stdout)
    assert p["counts"] == {"changed": 2, "added": 1, "removed": 1,
                           "unchanged": 1}
    assert [row["id"] for row in p["rows"]] == \
        ["RC-01", "RC-02", "RC-05", "RC-03", "RC-04"]
    assert p["v1"]["n_criteria"] == 4 and p["v2"]["n_criteria"] == 4
    assert "<!DOCTYPE html>" not in r.stdout


def test_cli_missing_file_rc1():
    r = _run(str(V1), "ghost.json")
    assert r.returncode == 1
    assert "ghost.json" in r.stderr


def test_cli_bad_json_rc1(tmp_path):
    p = _write(tmp_path, "bad.json", "{oops")
    r = _run(str(V1), str(p))
    assert r.returncode == 1
    assert "bad JSON" in r.stderr


def test_cli_shape_violation_rc1(tmp_path):
    p = _rub(tmp_path, "dup.json", [
        {"id": "X", "criterion": "c", "weight": 0.5},
        {"id": "X", "criterion": "d", "weight": 0.5}])
    r = _run(str(V1), str(p))
    assert r.returncode == 1
    assert "duplicate id" in r.stderr


def test_cli_zero_args_rc2():
    r = _run()
    assert r.returncode == 2


def test_cli_title_override_end_to_end(tmp_path):
    out = tmp_path / "d.html"
    r = _run(str(V1), str(V2), "--out", str(out), "--title", "Wave 93 Pack")
    assert r.returncode == 0
    assert "<h1>Wave 93 Pack</h1>" in out.read_text()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))