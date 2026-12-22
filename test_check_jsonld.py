"""Behavior tests for tools/check_jsonld.py — the wave-306 JSON-LD checker.

Laws under test (one test per behavior):
  * a well-formed ld+json block (object with @context + @type) is clean
  * invalid JSON -> invalid_json with the decoder's message + position
  * blank block -> empty_block
  * top-level node without @context -> missing_context
  * top-level node without @type -> missing_type (both missing -> two laws)
  * JSON array top level: EVERY item checked (needs_context on each item)
  * @graph children need @type but NOT @context (they inherit it)
  * deep descendants are not node-checked (vocabulary law, not syntax law)
  * @type as a LIST counts as present
  * @context as an object counts as present
  * violations carry the line of the OPENING <script> tag
  * multiple ld+json blocks in one file are each checked
  * non-ld+json <script> blocks (JS, type-less) are ignored
  * type attribute matching is case-insensitive (APPLICATION/LD+JSON)
  * both quote styles on the type attribute are accepted
  * violations sorted by (file, line, kind); line numbers 1-based
  * glob scoping: --include/--exclude semantics
  * unreadable file -> read_error
  * rc laws: 0 clean / 2 violations / 1 bad root; --json payload keys

Fixtures are tmp_path-only (no live-census pin); the tool is loaded via a
unique importlib spec per the suite's basename-collision law.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "w306_check_jsonld", REPO / "tools" / "check_jsonld.py")
cj = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cj)

extract_blocks = cj.extract_blocks
check_block = cj.check_block
scan = cj.scan
main = cj.main


def _page(*blocks: str, extra: str = "") -> str:
    inner = "\n".join(
        f'<script type="application/ld+json">\n{b}\n</script>' for b in blocks)
    return f"<!doctype html>\n<html><head><title>t</title>\n{inner}\n</head><body>{extra}</body></html>\n"


def _write(root: Path, name: str, text: str) -> Path:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def _kinds(violations, kind):
    return [v for v in violations if v["kind"] == kind]


GOOD = json.dumps({"@context": "https://schema.org", "@type": "WebSite",
                   "name": "x", "url": "https://example.com/"})


# ------------------------------------------------------------ core laws


def test_valid_ldjson_block_is_clean(tmp_path):
    _write(tmp_path, "a.html", _page(GOOD))
    p = scan(tmp_path)
    assert p["violations"] == []
    assert p["blocks"] == 1


def test_invalid_json_flagged(tmp_path):
    _write(tmp_path, "a.html", _page('{"@context": "https://schema.org",}'))
    p = scan(tmp_path)
    v = _kinds(p["violations"], "invalid_json")
    assert len(v) == 1
    assert "col" in v[0]["detail"] or "line" in v[0]["detail"]


def test_empty_block_flagged(tmp_path):
    _write(tmp_path, "a.html", _page("   \n  "))
    p = scan(tmp_path)
    assert [v["kind"] for v in p["violations"]] == ["empty_block"]


def test_missing_context_flagged():
    found = check_block(json.dumps({"@type": "WebSite"}))
    assert found == [("missing_context", "node 0 has no @context")]


def test_missing_type_flagged():
    found = check_block('{"@context": "https://schema.org"}')
    assert found == [("missing_type", "node 0 has no @type")]


def test_both_missing_gives_two_violations():
    found = check_block('{"name": "x"}')
    assert sorted(k for k, _ in found) == ["missing_context", "missing_type"]


def test_empty_body_short_circuits():
    assert check_block("  ") == [("empty_block", "empty application/ld+json block")]


# ------------------------------------------------------- node-shape laws


def test_array_top_level_every_item_checked():
    found = check_block(json.dumps(
        [{"@type": "A"}, {"@context": "https://schema.org", "@type": "B"}]))
    assert found == [("missing_context", "node 0 has no @context")]


def test_graph_children_need_type_not_context():
    found = check_block(json.dumps({
        "@context": "https://schema.org", "@type": "ItemList",
        "@graph": [{"@type": "Thing"}, {"name": "no type"}]}))
    assert found == [("missing_type", "node 2 has no @type")]


def test_deep_descendants_not_checked():
    found = check_block(json.dumps({
        "@context": "https://schema.org", "@type": "WebSite",
        "publisher": {"@type": "Organization", "author": {"name": "deep"}}}))
    assert found == []


def test_type_as_list_counts_as_present():
    found = check_block(json.dumps(
        {"@context": "https://schema.org", "@type": ["WebSite", "Organization"]}))
    assert found == []


def test_context_as_object_counts_as_present():
    found = check_block(json.dumps({
        "@context": {"@vocab": "https://schema.org/"}, "@type": "Thing"}))
    assert found == []


def test_scalar_top_level_yields_no_node_laws():
    assert check_block('"just a string"') == []
    assert check_block('42') == []


# ------------------------------------------------------------ text laws


def test_line_numbers_point_at_script_tag():
    text = '<html>\n<body>\n<script type="application/ld+json">\n{}\n</script>'
    # the <script> tag opens on line 3
    assert extract_blocks(text)[0][0] == 3


def test_multiple_blocks_each_checked():
    text = _page(GOOD, '{"@type": "OnlyType"}')
    blocks = extract_blocks(text)
    assert len(blocks) == 2
    assert check_block(blocks[1][1]) == [("missing_context", "node 0 has no @context")]


def test_non_ldjson_scripts_ignored():
    text = ('<html><head>\n<script>var x = {"not": "jsonld"};</script>\n'
            '<script type="text/javascript">{"@type": 1}</script>\n'
            f'</head><body><script type="application/ld+json">{GOOD}</script>'
            '</body></html>\n')
    assert len(extract_blocks(text)) == 1


def test_case_insensitive_type_attribute():
    text = ('<script TYPE="APPLICATION/LD+JSON">' + GOOD + '</script>')
    assert len(extract_blocks(text)) == 1


def test_single_quoted_type_attribute():
    text = ("<script type='application/ld+json'>" + GOOD + "</script>")
    assert len(extract_blocks(text)) == 1


# ------------------------------------------------------------ report laws


def test_violations_sorted_and_1_based(tmp_path):
    _write(tmp_path, "a.html", _page('{"name": "x"}'))
    _write(tmp_path, "b.html", _page(GOOD, '{"@type": "T"}'))
    p = scan(tmp_path)
    keys = [(v["file"], v["line"], v["kind"]) for v in p["violations"]]
    assert keys == sorted(keys)
    assert all(v["line"] >= 1 for v in p["violations"])


def test_include_exclude_scoping(tmp_path):
    _write(tmp_path, "a.html", _page('{"@type": "T"}'))
    _write(tmp_path, "sub/b.html", _page('{"@type": "T"}'))
    p = scan(tmp_path, includes=["a.html"])
    assert p["files"] == 1
    p2 = scan(tmp_path, excludes=["sub/*"])
    assert p2["files"] == 1


def test_read_error_kind(tmp_path):
    import os
    p = _write(tmp_path, "ghost.html", _page(GOOD))
    p.chmod(0)
    if os.geteuid() == 0:
        pytest.skip("root reads chmod-000 files")
    try:
        q = scan(tmp_path)
        assert q["read_errors"] == 1
        assert [v["kind"] for v in q["violations"]] == ["read_error"]
    finally:
        p.chmod(0o644)


def test_rc_laws_and_json_payload(tmp_path, capsys):
    _write(tmp_path, "clean.html", _page(GOOD))
    assert main(["--root", str(tmp_path)]) == 0
    _write(tmp_path, "dirty.html", _page('{"@type": "T"}'))
    assert main(["--root", str(tmp_path)]) == 2
    out = capsys.readouterr().out
    assert main(["--root", str(tmp_path), "--json"]) == 2
    payload = json.loads(capsys.readouterr().out)
    assert set(payload) == {"files", "blocks", "read_errors",
                            "violations", "by_kind"}
    assert payload["blocks"] == 2


def test_bad_root_rc1(tmp_path, capsys):
    assert main(["--root", str(tmp_path / "nope")]) == 1