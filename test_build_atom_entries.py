"""Behavior tests for tools/build_atom_entries.py (wave 317)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "build_atom_entries.py"
FIXTURE = ROOT / "tools" / "atom_example.json"


def _mod():
    spec = importlib.util.spec_from_file_location("build_atom_entries_w317", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PAYLOAD = {
    "entries": [
        {"id": "tag:x,2026:a", "title": "Full entry",
         "updated": "2026-12-21T10:00:00Z", "link": "https://e.com/r",
         "category": "release", "summary": "Sum."},
        {"id": "tag:x,2026:b", "title": "Minimal", "updated": "2026-12-21"},
        {"id": "tag:x,2026:c", "title": "A & B <c>",
         "updated": "2026-12-21T11:00:00-08:00",
         "link": "https://e.com/x?a=1&b=2", "category": "n & m",
         "summary": '<b> & "q"'},
        {"id": "tag:x,2026:d", "title": "Bad optionals",
         "updated": "2026-12-21T12:00:00Z", "link": 7, "category": "",
         "summary": "   "},
    ]
}


def _entries(payload=PAYLOAD):
    mod = _mod()
    entries, violations = mod.compute(payload)
    return mod, entries, violations


def _render(payload=PAYLOAD):
    mod, entries, _ = _entries(payload)
    return mod.render(entries)


def _manifest(tmp_path, payload=PAYLOAD):
    path = tmp_path / "entries.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_entry_count_law():
    body = _render()
    assert body.count("<entry>") == 4
    assert body.count("</entry>") == 4


def test_full_element_order_law():
    payload = {"entries": [PAYLOAD["entries"][0]]}
    body = _render(payload)
    assert body == (
        "<entry>\n"
        "  <id>tag:x,2026:a</id>\n"
        "  <title>Full entry</title>\n"
        "  <updated>2026-12-21T10:00:00Z</updated>\n"
        '  <link href="https://e.com/r" rel="alternate"/>\n'
        '  <category term="release"/>\n'
        "  <summary>Sum.</summary>\n"
        "</entry>\n")


def test_minimal_entry_law():
    payload = {"entries": [PAYLOAD["entries"][1]]}
    body = _render(payload)
    assert body == (
        "<entry>\n"
        "  <id>tag:x,2026:b</id>\n"
        "  <title>Minimal</title>\n"
        "  <updated>2026-12-21</updated>\n"
        "</entry>\n")


def test_indent_law():
    body = _render()
    for line in body.splitlines():
        assert line == "" or line.startswith("<") or line.startswith("  ")


def test_link_self_closing_law():
    body = _render()
    assert ('  <link href="https://e.com/r" rel="alternate"/>') in body


def test_category_law():
    body = _render()
    assert '  <category term="release"/>' in body


def test_summary_law():
    body = _render()
    assert "  <summary>Sum.</summary>" in body


def test_date_offset_form_law():
    body = _render()
    assert "  <updated>2026-12-21T11:00:00-08:00</updated>" in body


def test_date_only_form_law():
    body = _render()
    assert "  <updated>2026-12-21</updated>" in body


def test_text_escape_law():
    body = _render()
    assert "  <title>A &amp; B &lt;c&gt;</title>" in body
    assert '  <summary>&lt;b&gt; &amp; "q"</summary>' in body


def test_attr_escape_law():
    body = _render()
    assert ('  <link href="https://e.com/x?a=1&amp;b=2" rel="alternate"/>') in body
    assert '  <category term="n &amp; m"/>' in body


def test_id_missing_law():
    payload = {"entries": [{"title": "T", "updated": "2026-12-21"}]}
    _, entries, violations = _entries(payload)
    assert entries == []
    assert violations == [{"kind": "id_missing", "detail": "index 0"}]


def test_id_whitespace_invalid_law():
    payload = {"entries": [{"id": "tag:x a", "title": "T",
                            "updated": "2026-12-21"}]}
    _, entries, violations = _entries(payload)
    assert entries == []
    assert violations == [{"kind": "id_invalid", "detail": "index 0"}]


def test_title_missing_law():
    payload = {"entries": [{"id": "tag:x", "updated": "2026-12-21"}]}
    _, entries, violations = _entries(payload)
    assert entries == []
    assert violations == [{"kind": "title_missing", "detail": "index 0"}]


def test_updated_missing_law():
    payload = {"entries": [{"id": "tag:x", "title": "T"}]}
    _, entries, violations = _entries(payload)
    assert entries == []
    assert violations == [{"kind": "updated_missing", "detail": "index 0"}]


def test_updated_invalid_law():
    payload = {"entries": [{"id": "tag:x", "title": "T",
                            "updated": "21/12/2026"}]}
    _, entries, violations = _entries(payload)
    assert entries == []
    assert violations == [{"kind": "updated_invalid", "detail": "index 0"}]


def test_optional_degrade_laws():
    mod, entries, violations = _entries()
    assert len(entries) == 4
    kinds = [violation["kind"] for violation in violations]
    assert kinds == ["category_invalid", "link_invalid", "summary_invalid"]
    assert all(violation["detail"] == "index 3" for violation in violations)
    body = mod.render(entries)
    last_block = body.split("</entry>")[-2]
    assert "<link" not in last_block
    assert "<category" not in last_block
    assert "<summary" not in last_block
    assert "<id>tag:x,2026:d</id>" in last_block


def test_optional_absent_law():
    body = _render()
    minimal = body.split("</entry>")[1]
    assert "<link" not in minimal and "<category" not in minimal
    assert "<summary" not in minimal


def test_entries_missing_law():
    _, entries, violations = _entries({})
    assert entries == []
    assert violations == [{"kind": "entries_missing",
                           "detail": "entries absent or not a list"}]


def test_not_object_law():
    _, entries, violations = _entries([1, 2])
    assert violations == [{"kind": "entries_missing",
                           "detail": "top level not an object"}]


def test_entry_not_object_law():
    _, entries, violations = _entries({"entries": [7]})
    assert entries == []
    assert violations == [{"kind": "entry_not_object", "detail": "index 0"}]


def test_violations_sorted_law():
    payload = {"entries": [7, {"id": "tag:a b", "title": "T",
                               "updated": "2026-12-21"},
                           {"id": "tag:x", "updated": "2026-12-21"},
                           {"id": "tag:y", "title": "T", "updated": "nope"}]}
    _, entries, violations = _entries(payload)
    kinds = [violation["kind"] for violation in violations]
    assert kinds == sorted(kinds)
    assert kinds == ["entry_not_object", "id_invalid", "title_missing",
                     "updated_invalid"]


def test_rc_clean_law(tmp_path, capsys):
    manifest = _manifest(tmp_path)
    mod = _mod()
    rc = mod.main([str(manifest)])
    assert rc == 0
    assert capsys.readouterr().out.startswith("<entry>")


def test_rc_unreadable_law(tmp_path, capsys):
    mod = _mod()
    assert mod.main([str(tmp_path / "nope.json")]) == 1


def test_rc_bad_json_law(tmp_path, capsys):
    manifest = tmp_path / "entries.json"
    manifest.write_text("{oops", encoding="utf-8")
    mod = _mod()
    assert mod.main([str(manifest)]) == 1


def test_rc_entries_missing_law(tmp_path, capsys):
    manifest = tmp_path / "entries.json"
    manifest.write_text("{}", encoding="utf-8")
    mod = _mod()
    assert mod.main([str(manifest)]) == 1


def test_rc_empty_law(tmp_path, capsys):
    manifest = _manifest(tmp_path, {"entries": []})
    mod = _mod()
    rc = mod.main([str(manifest)])
    assert rc == 2
    assert "No entries" in capsys.readouterr().err


def test_missing_arg_rc2_law(capsys):
    mod = _mod()
    with pytest.raises(SystemExit) as excinfo:
        mod.main([])
    assert excinfo.value.code == 2


def test_out_file_law(tmp_path, capsys):
    manifest = _manifest(tmp_path)
    mod = _mod()
    out = tmp_path / "snippet.xml"
    assert mod.main([str(manifest), "--out", str(out)]) == 0
    assert mod.main([str(manifest)]) == 0
    stdout_body = capsys.readouterr().out
    assert out.read_text(encoding="utf-8") == stdout_body


def test_report_payload_law(tmp_path, capsys):
    manifest = _manifest(tmp_path)
    mod = _mod()
    out = tmp_path / "snippet.xml"
    assert mod.main([str(manifest), "--out", str(out), "--report"]) == 0
    report = json.loads(capsys.readouterr().err)
    assert report["schema"] == "l3-portfolio/atom-entries-xml/v1"
    assert report["n_entries"] == 4
    digest = hashlib.sha256(out.read_bytes()).hexdigest()
    assert report["xml_sha256"] == digest


def test_committed_fixture_law(tmp_path, capsys):
    mod = _mod()
    rc = mod.main([str(FIXTURE), "--out", str(tmp_path / "f.xml"), "--report"])
    assert rc == 0
    report = json.loads(capsys.readouterr().err)
    assert report["n_entries"] == 4 and report["violations"] == []


def test_xml_parse_law():
    root = ET.fromstring("<root>" + _render() + "</root>")
    assert len(root) == 4
    assert root[0].find("id").text == "tag:x,2026:a"


def test_determinism_law():
    assert _render() == _render()


def test_importable_api_shape():
    mod = _mod()
    assert callable(mod.compute) and callable(mod.render) and callable(mod.main)
