"""Behavior tests for tools/build_callout_cards.py (wave 315)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "build_callout_cards.py"
FIXTURE = ROOT / "tools" / "callout_cards_example.json"


def _mod():
    spec = importlib.util.spec_from_file_location("build_callout_cards_w315", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PAYLOAD = {
    "cards": [
        {"label": "Pass@1 (GSM8K)", "value": "92.4%", "delta": "+18.2 pts",
         "direction": "up", "note": "before 74.2%"},
        {"label": "Hallucination rate", "value": "3.1%", "delta": "-5.9 pts",
         "direction": "down"},
        {"label": "Latency p50", "value": "812 ms", "delta": "+4 ms",
         "direction": "flat"},
        {"label": "Cost per task", "value": "$0.041", "delta": "-38%"},
    ]
}


def _entries(payload=PAYLOAD):
    mod = _mod()
    entries, violations = mod.compute(payload)
    return mod, entries, violations


def _render(payload=PAYLOAD, title="Key Outcomes"):
    mod, entries, _ = _entries(payload)
    return mod.render(entries, title)


def _manifest(tmp_path, payload=PAYLOAD):
    path = tmp_path / "cards.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_section_landmark_law():
    body = _render()
    first, second = body.splitlines()[0], body.splitlines()[1]
    assert first == '<section class="metric-callouts" aria-labelledby="callouts-heading">'
    assert second == ('  <h2 class="callouts-heading" id="callouts-heading">'
                      "Key Outcomes</h2>")
    assert '  <ul class="callouts">' in body


def test_title_law():
    body = _render(title="Fleet Outcomes")
    assert ('  <h2 class="callouts-heading" id="callouts-heading">'
            "Fleet Outcomes</h2>") in body


def test_title_cli_override_law(tmp_path, capsys):
    manifest = _manifest(tmp_path)
    mod = _mod()
    rc = mod.main([str(manifest), "--out", str(tmp_path / "o.html"),
                   "--title", "Real Numbers"])
    assert rc == 0
    body = (tmp_path / "o.html").read_text(encoding="utf-8")
    assert "Real Numbers</h2>" in body


def test_title_escape_law():
    body = _render(title='<i>T</i> & "Z"')
    assert ('<h2 class="callouts-heading" id="callouts-heading">'
            "&lt;i&gt;T&lt;/i&gt; &amp; &quot;Z&quot;</h2>") in body


def test_li_count_law():
    body = _render()
    assert body.count('<li class="callout">') == 4


def test_card_field_order_law():
    body = _render()
    li = body.split('<li class="callout">')[1]
    positions = [li.index("callout-label"), li.index("callout-value"),
                 li.index("callout-delta"), li.index("callout-note")]
    assert positions == sorted(positions)


def test_delta_direction_class_law():
    body = _render()
    assert '<span class="callout-delta callout-delta--up">+18.2 pts</span>' in body
    assert '<span class="callout-delta callout-delta--down">-5.9 pts</span>' in body
    assert '<span class="callout-delta callout-delta--flat">+4 ms</span>' in body


def test_no_direction_plain_delta_law():
    body = _render()
    assert '<span class="callout-delta">-38%</span>' in body


def test_delta_omitted_law():
    body = _render({"cards": [{"label": "L", "value": "V"}]})
    assert '<span class="callout-delta' not in body


def test_note_omitted_law():
    body = _render()
    assert body.count('<span class="callout-note">') == 1


def test_escape_law():
    payload = {"cards": [{"label": "<b>A&B</b>", "value": '"9" & <z>',
                          "delta": "+1 <2", "note": "x & y"}]}
    body = _render(payload)
    assert '<span class="callout-label">&lt;b&gt;A&amp;B&lt;/b&gt;</span>' in body
    assert '<span class="callout-value">&quot;9&quot; &amp; &lt;z&gt;</span>' in body
    assert '<span class="callout-delta">+1 &lt;2</span>' in body
    assert '<span class="callout-note">x &amp; y</span>' in body


def test_zero_cdn_law():
    body = _render()
    for banned in ("<script", "<link", "url(", "@import", "xlink"):
        assert banned not in body


def test_dark_theme_law():
    body = _render()
    assert "#101418" in body and "#e5e7eb" in body and "#161b22" in body


def test_responsive_grid_law():
    body = _render()
    assert "grid-template-columns: repeat(auto-fit, minmax(12rem, 1fr))" in body


def test_trailing_newline_law():
    body = _render()
    assert body.endswith("</section>\n")
    assert "\n\n" not in body


def test_element_order_law():
    body = _render()
    positions = [body.index("<section"), body.index("<style>"),
                 body.index("<ul"), body.index("</section>")]
    assert positions == sorted(positions)


def test_cards_missing_law():
    _, entries, violations = _entries({})
    assert entries == []
    assert violations == [{"kind": "cards_missing",
                           "detail": "cards absent or not a list"}]


def test_not_object_law():
    _, entries, violations = _entries([1, 2])
    assert violations == [{"kind": "cards_missing",
                           "detail": "top level not an object"}]


def test_card_not_object_law():
    _, entries, violations = _entries({"cards": [7]})
    assert entries == []
    assert violations == [{"kind": "card_not_object", "detail": "index 0"}]


def test_label_missing_law():
    payload = {"cards": [{"value": "V"}, {"label": "L", "value": "V2"}]}
    _, entries, violations = _entries(payload)
    assert len(entries) == 1 and entries[0]["label"] == "L"
    assert violations == [{"kind": "label_missing", "detail": "index 0"}]


def test_value_missing_law():
    _, entries, violations = _entries({"cards": [{"label": "L", "value": "  "}]})
    assert entries == []
    assert violations == [{"kind": "value_missing", "detail": "index 0"}]


def test_direction_invalid_law():
    payload = {"cards": [{"label": "L", "value": "V", "delta": "+1",
                          "direction": "sideways"}]}
    mod, entries, violations = _entries(payload)
    assert violations == [{"kind": "direction_invalid", "detail": "index 0"}]
    assert entries[0]["direction"] == "flat"
    body = mod.render(entries, "T")
    assert '<span class="callout-delta callout-delta--flat">+1</span>' in body


def test_violations_sorted_law():
    payload = {"cards": [7, {"value": "V"}, {"label": "L"},
                         {"label": "L2", "value": "V2", "direction": "up"}]}
    _, entries, violations = _entries(payload)
    kinds = [violation["kind"] for violation in violations]
    assert kinds == sorted(kinds)
    assert kinds == ["card_not_object", "label_missing", "value_missing"]


def test_rc_clean_law(tmp_path, capsys):
    manifest = _manifest(tmp_path)
    mod = _mod()
    rc = mod.main([str(manifest)])
    assert rc == 0
    assert capsys.readouterr().out.startswith("<section")


def test_rc_unreadable_law(tmp_path, capsys):
    mod = _mod()
    assert mod.main([str(tmp_path / "nope.json")]) == 1


def test_rc_bad_json_law(tmp_path, capsys):
    manifest = tmp_path / "cards.json"
    manifest.write_text("{oops", encoding="utf-8")
    mod = _mod()
    assert mod.main([str(manifest)]) == 1


def test_rc_cards_missing_law(tmp_path, capsys):
    manifest = tmp_path / "cards.json"
    manifest.write_text("{}", encoding="utf-8")
    mod = _mod()
    assert mod.main([str(manifest)]) == 1


def test_rc_empty_law(tmp_path, capsys):
    manifest = _manifest(tmp_path, {"cards": []})
    mod = _mod()
    rc = mod.main([str(manifest)])
    assert rc == 2
    assert "No cards" in capsys.readouterr().err


def test_missing_arg_rc2_law(capsys):
    mod = _mod()
    with pytest.raises(SystemExit) as excinfo:
        mod.main([])
    assert excinfo.value.code == 2


def test_out_file_law(tmp_path, capsys):
    manifest = _manifest(tmp_path)
    mod = _mod()
    out = tmp_path / "snippet.html"
    assert mod.main([str(manifest), "--out", str(out)]) == 0
    assert mod.main([str(manifest)]) == 0
    stdout_body = capsys.readouterr().out
    assert out.read_text(encoding="utf-8") == stdout_body


def test_report_payload_law(tmp_path, capsys):
    manifest = _manifest(tmp_path)
    mod = _mod()
    out = tmp_path / "snippet.html"
    assert mod.main([str(manifest), "--out", str(out), "--report"]) == 0
    report = json.loads(capsys.readouterr().err)
    assert report["schema"] == "l3-portfolio/callout-cards-html/v1"
    assert report["n_cards"] == 4
    assert report["violations"] == []
    digest = hashlib.sha256(out.read_bytes()).hexdigest()
    assert report["html_sha256"] == digest


def test_committed_fixture_law(tmp_path, capsys):
    mod = _mod()
    rc = mod.main([str(FIXTURE), "--out", str(tmp_path / "f.html"), "--report"])
    assert rc == 0
    report = json.loads(capsys.readouterr().err)
    assert report["n_cards"] == 4 and report["violations"] == []


def test_determinism_law():
    assert _render() == _render()


def test_importable_api_shape():
    mod = _mod()
    assert callable(mod.compute) and callable(mod.render) and callable(mod.main)
