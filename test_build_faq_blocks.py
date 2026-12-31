"""Behavior tests for tools/build_faq_blocks.py (wave 316)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "build_faq_blocks.py"
FIXTURE = ROOT / "tools" / "faq_example.json"


def _mod():
    spec = importlib.util.spec_from_file_location("build_faq_blocks_w316", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PAYLOAD = {
    "faqs": [
        {"q": "What is Pass@k?", "a": "One of k correct.", "id": "pass-at-k"},
        {"q": "What does GSM8K measure?", "a": "Math word problems."},
        {"q": "Need JS?", "a": "No.", "open": True},
        {"q": "What does GSM8K measure?", "a": "Dup.\n\nSecond."},
    ]
}


def _entries(payload=PAYLOAD):
    mod = _mod()
    entries, violations = mod.compute(payload)
    return mod, entries, violations


def _render(payload=PAYLOAD, title="FAQ"):
    mod, entries, _ = _entries(payload)
    return mod.render(entries, title)


def _manifest(tmp_path, payload=PAYLOAD):
    path = tmp_path / "faqs.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_section_landmark_law():
    body = _render()
    first, second = body.splitlines()[0], body.splitlines()[1]
    assert first == '<section class="faq" aria-labelledby="faq-heading">'
    assert second == ('  <h2 class="faq-heading" id="faq-heading">'
                      "FAQ</h2>")
    assert body.count("<section") == 1


def test_title_law():
    body = _render(title="Eval FAQ")
    assert ('  <h2 class="faq-heading" id="faq-heading">'
            "Eval FAQ</h2>") in body


def test_title_cli_override_law(tmp_path, capsys):
    manifest = _manifest(tmp_path)
    mod = _mod()
    rc = mod.main([str(manifest), "--out", str(tmp_path / "o.html"),
                   "--title", "Real FAQ"])
    assert rc == 0
    body = (tmp_path / "o.html").read_text(encoding="utf-8")
    assert "Real FAQ</h2>" in body


def test_title_escape_law():
    body = _render(title='<i>T</i> & "Z"')
    assert ('<h2 class="faq-heading" id="faq-heading">'
            "&lt;i&gt;T&lt;/i&gt; &amp; &quot;Z&quot;</h2>") in body


def test_details_count_law():
    body = _render()
    assert body.count('<details class="faq-item"') == 4
    assert body.count("</details>") == 4


def test_summary_law():
    body = _render()
    assert "    <summary>What is Pass@k?</summary>" in body


def test_answer_p_law():
    body = _render()
    assert "    <p>One of k correct.</p>" in body


def test_explicit_id_law():
    body = _render()
    assert '<details class="faq-item" id="pass-at-k">' in body


def test_auto_slug_law():
    body = _render()
    assert '<details class="faq-item" id="what-does-gsm8k-measure">' in body


def test_collision_suffix_law():
    body = _render()
    assert 'id="what-does-gsm8k-measure-2"' in body


def test_open_law():
    body = _render()
    assert '<details class="faq-item" id="need-js" open>' in body


def test_closed_default_law():
    body = _render()
    assert body.count(" open>") == 1


def test_open_invalid_law():
    payload = {"faqs": [{"q": "Q", "a": "A", "open": "yes"}]}
    mod, entries, violations = _entries(payload)
    assert violations == [{"kind": "open_invalid", "detail": "index 0"}]
    assert entries[0]["open"] is False
    body = mod.render(entries, "T")
    assert " open>" not in body


def test_id_invalid_law():
    payload = {"faqs": [{"q": "Real Q?", "a": "A", "id": 7}]}
    mod, entries, violations = _entries(payload)
    assert violations == [{"kind": "id_invalid", "detail": "index 0"}]
    assert entries[0]["id"] == "real-q"
    body = mod.render(entries, "T")
    assert '<details class="faq-item" id="real-q">' in body


def test_escape_law():
    payload = {"faqs": [{"q": "<b>Q&A</b>", "a": '"x" & <y>'}]}
    body = _render(payload)
    assert "<summary>&lt;b&gt;Q&amp;A&lt;/b&gt;</summary>" in body
    assert "<p>&quot;x&quot; &amp; &lt;y&gt;</p>" in body


def test_paragraph_split_law():
    body = _render()
    assert "    <p>Dup.</p>\n    <p>Second.</p>" in body


def test_single_p_law():
    body = _render()
    assert "    <p>One of k correct.</p>\n  </details>" in body


def test_zero_js_law():
    body = _render()
    for banned in ("<script", "<link", "onclick", "url(", "@import"):
        assert banned not in body


def test_element_order_law():
    body = _render()
    positions = [body.index("<section"), body.index("<h2"),
                 body.index("<details"), body.index("</section>")]
    assert positions == sorted(positions)


def test_summary_before_p_law():
    body = _render()
    block = body.split("<details")[1]
    assert block.index("<summary>") < block.index("<p>")


def test_trailing_newline_law():
    body = _render()
    assert body.endswith("</section>\n")
    assert "\n\n" not in body


def test_faqs_missing_law():
    _, entries, violations = _entries({})
    assert entries == []
    assert violations == [{"kind": "faqs_missing",
                           "detail": "faqs absent or not a list"}]


def test_not_object_law():
    _, entries, violations = _entries([1, 2])
    assert violations == [{"kind": "faqs_missing",
                           "detail": "top level not an object"}]


def test_faq_not_object_law():
    _, entries, violations = _entries({"faqs": [7]})
    assert entries == []
    assert violations == [{"kind": "faq_not_object", "detail": "index 0"}]


def test_q_missing_law():
    payload = {"faqs": [{"a": "A"}, {"q": "Q", "a": "A2"}]}
    _, entries, violations = _entries(payload)
    assert len(entries) == 1 and entries[0]["q"] == "Q"
    assert violations == [{"kind": "q_missing", "detail": "index 0"}]


def test_a_missing_law():
    _, entries, violations = _entries({"faqs": [{"q": "Q", "a": "  "}]})
    assert entries == []
    assert violations == [{"kind": "a_missing", "detail": "index 0"}]


def test_violations_sorted_law():
    payload = {"faqs": [7, {"a": "A"}, {"q": "Q"},
                        {"q": "Q2", "a": "A2", "open": "yes"}]}
    _, entries, violations = _entries(payload)
    kinds = [violation["kind"] for violation in violations]
    assert kinds == sorted(kinds)
    assert kinds == ["a_missing", "faq_not_object", "open_invalid", "q_missing"]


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
    manifest = tmp_path / "faqs.json"
    manifest.write_text("{oops", encoding="utf-8")
    mod = _mod()
    assert mod.main([str(manifest)]) == 1


def test_rc_faqs_missing_law(tmp_path, capsys):
    manifest = tmp_path / "faqs.json"
    manifest.write_text("{}", encoding="utf-8")
    mod = _mod()
    assert mod.main([str(manifest)]) == 1


def test_rc_empty_law(tmp_path, capsys):
    manifest = _manifest(tmp_path, {"faqs": []})
    mod = _mod()
    rc = mod.main([str(manifest)])
    assert rc == 2
    assert "No FAQs" in capsys.readouterr().err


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
    assert report["schema"] == "l3-portfolio/faq-blocks-html/v1"
    assert report["n_faqs"] == 4
    assert report["violations"] == []
    digest = hashlib.sha256(out.read_bytes()).hexdigest()
    assert report["html_sha256"] == digest


def test_committed_fixture_law(tmp_path, capsys):
    mod = _mod()
    rc = mod.main([str(FIXTURE), "--out", str(tmp_path / "f.html"), "--report"])
    assert rc == 0
    report = json.loads(capsys.readouterr().err)
    assert report["n_faqs"] == 4 and report["violations"] == []


def test_determinism_law():
    assert _render() == _render()


def test_importable_api_shape():
    mod = _mod()
    assert callable(mod.compute) and callable(mod.render) and callable(mod.main)
