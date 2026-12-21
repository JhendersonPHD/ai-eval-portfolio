"""Behavior tests for tools/build_grant_evidence_table.py (wave 90)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "build_grant_evidence_table.py"
FIXTURE = ROOT / "tools" / "grant_evidence_table_example.json"


def _mod():
    spec = importlib.util.spec_from_file_location(
        "build_grant_evidence_table_w90", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PAYLOAD = {
    "title": "Grant Compliance Evidence",
    "items": [
        {"requirement": "Data Management Plan", "level": "federal",
         "agency": "NSF", "evidence": "DMP uploaded",
         "status": "satisfied", "due": "2027-01-15"},
        {"requirement": "Animals section", "level": "federal",
         "agency": "NIH", "evidence": "Draft pending review",
         "status": "at_risk"},
        {"requirement": "Match letters", "level": "state",
         "agency": "TEF", "evidence": "2 letters collected",
         "status": "satisfied"},
        {"requirement": "Env memo", "level": "state",
         "agency": "CA Energy", "evidence": "Not started",
         "status": "not_started", "due": "2027-03-10"},
    ],
}


def _entries(payload=PAYLOAD):
    mod = _mod()
    items, violations = mod.compute(payload)
    return mod, items, violations


def _render(payload=PAYLOAD, title="Grant Compliance Evidence Checklist"):
    mod, items, _ = _entries(payload)
    return mod.render(items, title)


def _manifest(tmp_path, payload=PAYLOAD):
    path = tmp_path / "checklist.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_section_landmark_law():
    body = _render()
    assert body.startswith('<section class="grant-evidence" '
                           'aria-labelledby="grant-evidence-heading">')
    assert ('  <h2 class="grant-evidence-heading" '
            'id="grant-evidence-heading">'
            "Grant Compliance Evidence Checklist</h2>") in body


def test_title_cli_override_law(tmp_path, capsys):
    manifest = _manifest(tmp_path)
    mod = _mod()
    assert mod.main([str(manifest), "--title", "NSF Award Readiness"]) == 0
    assert "NSF Award Readiness</h2>" in capsys.readouterr().out


def test_title_escape_law():
    body = _render(title='<i>T</i> & "Z"')
    assert ('id="grant-evidence-heading">'
            "&lt;i&gt;T&lt;/i&gt; &amp; &quot;Z&quot;</h2>") in body


def test_caption_law():
    body = _render()
    assert ('    <caption class="grant-caption">Compliance evidence '
            "checklist (4 items)</caption>") in body


def test_caption_before_thead_law():
    body = _render()
    assert body.index("<caption") < body.index("<thead")


def test_thead_scope_col_law():
    body = _render()
    assert body.count('<th scope="col">') == 6
    assert ('      <tr><th scope="col">Requirement</th><th scope="col">Level</th>'
            '<th scope="col">Agency</th><th scope="col">Evidence</th>'
            '<th scope="col">Status</th><th scope="col">Due</th></tr>') in body


def test_row_scope_law():
    body = _render()
    assert body.count('<th scope="row">') == 4


def test_field_order_law():
    body = _render()
    markers = ['<th scope="row">', 'grant-level--federal">',
               '<td>NSF</td>', '<td>DMP uploaded</td>',
               'grant-status--satisfied">', '<td>2027-01-15</td>']
    positions = [body.index(marker) for marker in markers]
    assert positions == sorted(positions)


def test_status_badge_law():
    body = _render()
    assert ('<span class="grant-status grant-status--satisfied">'
            "Satisfied</span>") in body
    assert ('<span class="grant-status grant-status--at_risk">At risk</span>'
            in body)
    assert ('<span class="grant-status grant-status--not_started">'
            "Not started</span>") in body


def test_status_text_not_colour_only_law():
    body = _render()
    assert body.count("Satisfied</span>") == 2
    assert body.count("At risk</span>") == 1
    assert body.count("Not started</span>") == 1


def test_status_invalid_law():
    payload = {"items": [{"requirement": "R", "evidence": "E",
                          "status": "maybe"}]}
    _, items, violations = _entries(payload)
    assert violations == [{"kind": "status_invalid", "detail": "index 0"}]
    assert items[0]["status"] == "not_started"
    assert ("grant-status--not_started\">Not started</span>"
            in _render(payload))


def test_status_absent_law():
    payload = {"items": [{"requirement": "R", "evidence": "E"}]}
    _, items, violations = _entries(payload)
    assert violations == []
    assert items[0]["status"] == "not_started"


def test_level_badge_law():
    body = _render()
    assert ('<span class="grant-level grant-level--federal">Federal</span>'
            in body)
    assert ('<span class="grant-level grant-level--state">State</span>'
            in body)


def test_level_absent_law():
    payload = {"items": [{"requirement": "R", "evidence": "E"}]}
    _, items, violations = _entries(payload)
    assert violations == []
    assert items[0]["level"] is None
    assert "<td>\u2014</td>" in _render(payload)


def test_level_invalid_law():
    payload = {"items": [{"requirement": "R", "evidence": "E",
                          "level": "county"}]}
    _, items, violations = _entries(payload)
    assert violations == [{"kind": "level_invalid", "detail": "index 0"}]
    assert items[0]["level"] is None


def test_due_absent_law():
    payload = {"items": [{"requirement": "R", "evidence": "E"}]}
    body = _render(payload)
    assert body.count("<td>\u2014</td>") == 3  # agency + level + due placeholders


def test_agency_absent_law():
    payload = {"items": [{"requirement": "R", "evidence": "E"}]}
    _, items, _ = _entries(payload)
    assert items[0]["agency"] is None


def test_escape_law():
    payload = {"items": [
        {"requirement": "<b>A&B</b>", "agency": '"9" & <z>',
         "evidence": "x & y", "status": "satisfied", "due": "a<b>"}]}
    body = _render(payload)
    assert '<th scope="row">&lt;b&gt;A&amp;B&lt;/b&gt;</th>' in body
    assert "<td>&quot;9&quot; &amp; &lt;z&gt;</td>" in body
    assert "<td>x &amp; y</td>" in body
    assert "<td>a&lt;b&gt;</td>" in body


def test_zero_cdn_law():
    body = _render()
    for banned in ("<script", "<link", "url(", "@import", "xlink"):
        assert banned not in body


def test_dark_theme_law():
    body = _render()
    assert "#101418" in body and "#e5e7eb" in body and "#161b22" in body


def test_responsive_scroll_law():
    body = _render()
    assert "overflow-x: auto" in body
    assert "min-width: 48rem" in body


def test_summary_law():
    body = _render()
    assert ('  <p class="grant-summary">2 of 4 satisfied (50%) '
            "\u2014 1 at risk, 1 not started</p>") in body


def test_summary_pct_rounding_law():
    mod = _mod()
    items, _ = mod.compute({"items": [
        {"requirement": "A", "evidence": "E", "status": "satisfied"},
        {"requirement": "B", "evidence": "E", "status": "satisfied"},
        {"requirement": "C", "evidence": "E", "status": "at_risk"}]})
    summary = mod.summarize(items)
    assert summary["compliance_pct"] == 67  # round(66.66...) hand-computed
    assert summary["n_total"] == 3 and summary["n_at_risk"] == 1


def test_summary_excludes_violating_items_law():
    mod = _mod()
    payload = {"items": [
        {"requirement": "A", "evidence": "E", "status": "satisfied"},
        {"requirement": "", "evidence": "E", "status": "at_risk"}]}
    items, violations = mod.compute(payload)
    assert len(items) == 1
    assert violations == [{"kind": "requirement_missing", "detail": "index 1"}]
    assert mod.summarize(items)["compliance_pct"] == 100


def test_trailing_newline_law():
    body = _render()
    assert body.endswith("</section>\n")
    assert "\n\n" not in body


def test_element_order_law():
    body = _render()
    markers = ['<section class="grant-evidence"', "<style>",
               'class="grant-summary"', 'class="grant-scroll"',
               '<table class="grant-table">', "<caption", "<thead>",
               "<tbody>", "</tbody>", "</table>", "</div>", "</section>"]
    positions = [body.index(marker) for marker in markers]
    assert positions == sorted(positions)


def test_items_missing_law():
    _, items, violations = _entries({})
    assert items == []
    assert violations == [{"kind": "items_missing",
                           "detail": "items absent or not a list"}]


def test_not_object_law():
    _, items, violations = _entries([1, 2])
    assert violations == [{"kind": "items_missing",
                           "detail": "top level not an object"}]


def test_item_not_object_law():
    _, items, violations = _entries({"items": [7]})
    assert items == []
    assert violations == [{"kind": "item_not_object", "detail": "index 0"}]


def test_requirement_missing_law():
    payload = {"items": [{"evidence": "V"},
                         {"requirement": "R", "evidence": "V2"}]}
    _, items, violations = _entries(payload)
    assert len(items) == 1
    assert violations == [{"kind": "requirement_missing", "detail": "index 0"}]


def test_evidence_missing_law():
    _, items, violations = _entries(
        {"items": [{"requirement": "R", "evidence": "  "}]})
    assert items == []
    assert violations == [{"kind": "evidence_missing", "detail": "index 0"}]


def test_violations_sorted_law():
    payload = {"items": [7, {"evidence": "V"}, {"requirement": "R"},
                         {"requirement": "R2", "evidence": "E2",
                          "status": "nope", "level": "county"}]}
    _, _, violations = _entries(payload)
    kinds = [violation["kind"] for violation in violations]
    assert kinds == ["evidence_missing", "item_not_object",
                     "level_invalid", "requirement_missing",
                     "status_invalid"]


def test_rc_clean_law(tmp_path, capsys):
    manifest = _manifest(tmp_path)
    mod = _mod()
    assert mod.main([str(manifest)]) == 0
    assert capsys.readouterr().out.startswith("<section")


def test_rc_unreadable_law(tmp_path, capsys):
    mod = _mod()
    assert mod.main([str(tmp_path / "nope.json")]) == 1


def test_rc_bad_json_law(tmp_path, capsys):
    manifest = tmp_path / "checklist.json"
    manifest.write_text("{oops", encoding="utf-8")
    mod = _mod()
    assert mod.main([str(manifest)]) == 1


def test_rc_items_missing_law(tmp_path, capsys):
    manifest = _manifest(tmp_path, {})
    mod = _mod()
    assert mod.main([str(manifest)]) == 1


def test_rc_empty_law(tmp_path, capsys):
    manifest = _manifest(tmp_path, {"items": []})
    mod = _mod()
    assert mod.main([str(manifest)]) == 2
    assert "No checklist items" in capsys.readouterr().err


def test_missing_arg_rc2_law(capsys):
    mod = _mod()
    with pytest.raises(SystemExit) as excinfo:
        mod.main([])
    assert excinfo.value.code == 2


def test_out_file_law(tmp_path, capsys):
    manifest = _manifest(tmp_path)
    out = tmp_path / "snippet.html"
    mod = _mod()
    assert mod.main([str(manifest), "--out", str(out)]) == 0
    stdout_body = capsys.readouterr().out
    assert stdout_body == ""
    assert out.read_text(encoding="utf-8") == _render()


def test_report_payload_law(tmp_path, capsys):
    manifest = _manifest(tmp_path)
    mod = _mod()
    assert mod.main([str(manifest), "--report"]) == 0
    captured = capsys.readouterr()
    report = json.loads(captured.err)
    digest = hashlib.sha256(captured.out.encode("utf-8")).hexdigest()
    assert report["schema"] == "l3-portfolio/grant-evidence-table/v1"
    assert report["n_items"] == 4
    assert report["violations"] == []
    assert report["summary"] == {"n_total": 4, "n_satisfied": 2,
                                 "n_at_risk": 1, "n_not_started": 1,
                                 "compliance_pct": 50}
    assert report["html_sha256"] == digest


def test_committed_fixture_law(tmp_path, capsys):
    mod = _mod()
    assert mod.main([str(FIXTURE), "--report"]) == 0
    report = json.loads(capsys.readouterr().err)
    assert report["n_items"] == 6 and report["violations"] == []
    assert report["summary"] == {"n_total": 6, "n_satisfied": 3,
                                 "n_at_risk": 2, "n_not_started": 1,
                                 "compliance_pct": 50}


def test_determinism_law():
    assert _render() == _render()


def test_importable_api_shape():
    mod = _mod()
    assert callable(mod.compute) and callable(mod.render)
    assert callable(mod.summarize) and callable(mod.main)