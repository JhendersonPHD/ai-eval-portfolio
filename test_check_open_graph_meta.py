#!/usr/bin/env python3
"""Behavior tests for scripts/check_open_graph_meta.py (wave 293).

tmp_path fixture-driven behavior tests of the open-graph contract:
og:title / og:description / twitter:card / canonical missing vs empty vs
relative-canonical kinds; attribute-order agnosticism (content-before-
property, href-before-rel); line accuracy; whitespace-only = empty;
deterministic (file, line, kind) sort; present counts; scoped
--include/--exclude globs; hidden-dir skip; read_error; rc law 0/2/1;
--json payload. Importlib unique-spec convention per
test_validate_eval_runs.py; no sys.path binding. NO live-census pin —
the live corpus is verified via the CLI (anti-busywork gate).
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "check_open_graph_meta_wave293",
    HERE / "scripts" / "check_open_graph_meta.py",
)
mod = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(mod)

scan = mod.scan
main = mod.main
scan_text = mod.scan_text
extract_facts = mod.extract_facts

CLEAN = """<!doctype html>
<html><head>
<meta property="og:title" content="Fixture Page">
<meta property="og:description" content="A fixture.">
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="https://jonathonhendersonphd.com/a.html">
</head><body>hi</body></html>
"""


def mk(root: Path, rel: str, text: str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def kinds(violations) -> list:
    return [v["kind"] for v in violations]


def kinds_of(page: str) -> list:
    return kinds(scan_text(page, "a.html")[0])


# ---------------------------------------------------------------- extract_facts


def test_extract_facts_clean_page():
    facts = extract_facts(CLEAN)
    assert facts["og_title"] == "Fixture Page"
    assert facts["og_description"] == "A fixture."
    assert facts["twitter_card"] == "summary_large_image"
    assert facts["canonical"] == "https://jonathonhendersonphd.com/a.html"


def test_extract_facts_missing_is_none():
    facts = extract_facts("<html><head></head></html>")
    assert all(v is None for v in facts.values())


def test_extract_facts_swapped_attribute_order():
    page = (
        '<meta content="Fixture Page" property="og:title">'
        '<meta content="A fixture." property="og:description">'
        '<meta content="summary_large_image" name="twitter:card">'
        '<link href="https://x.example/a.html" rel="canonical">'
    )
    facts = extract_facts(page)
    assert facts["og_title"] == "Fixture Page"
    assert facts["og_description"] == "A fixture."
    assert facts["twitter_card"] == "summary_large_image"
    assert facts["canonical"] == "https://x.example/a.html"
    assert kinds_of(page) == []


# ---------------------------------------------------------------- missing kinds


def test_og_title_missing():
    assert "og_title_missing" in kinds_of(CLEAN.replace(
        '<meta property="og:title" content="Fixture Page">', ""))


def test_og_description_missing():
    assert "og_description_missing" in kinds_of(CLEAN.replace(
        '<meta property="og:description" content="A fixture.">', ""))


def test_twitter_card_missing():
    assert "twitter_card_missing" in kinds_of(CLEAN.replace(
        '<meta name="twitter:card" content="summary_large_image">', ""))


def test_canonical_missing():
    assert "canonical_missing" in kinds_of(CLEAN.replace(
        '<link rel="canonical" '
        'href="https://jonathonhendersonphd.com/a.html">', ""))


def test_all_four_missing_yields_four_violations_line_zero():
    vs = scan_text("<html><head></head></html>", "a.html")[0]
    assert sorted(kinds(vs)) == sorted([
        "canonical_missing", "og_description_missing",
        "og_title_missing", "twitter_card_missing",
    ])
    assert all(v["line"] == 0 for v in vs)


# ---------------------------------------------------------------- empty kinds


@pytest.mark.parametrize("tag,kind,part", [
    ('<meta property="og:title" content="">', "og_title_empty", 2),
    ('<meta property="og:description" content="">', "og_description_empty", 3),
    ('<meta name="twitter:card" content="">', "twitter_card_empty", 4),
    ('<link rel="canonical" href="">', "canonical_empty", 5),
])
def test_empty_value_kind(tag, kind, part):
    parts = [
        '<!doctype html>',
        '<html><head>',
        '<meta property="og:title" content="Fixture Page">',
        '<meta property="og:description" content="A fixture.">',
        '<meta name="twitter:card" content="summary_large_image">',
        '<link rel="canonical" href="https://jonathonhendersonphd.com/a.html">',
        '</head><body>hi</body></html>',
    ]
    parts[part] = tag
    vs = scan_text("\n".join(parts), "a.html")[0]
    assert kind in kinds(vs)


def test_whitespace_only_value_counts_empty():
    page = CLEAN.replace('content="Fixture Page"', 'content="   "')
    vs = scan_text(page, "a.html")[0]
    assert "og_title_empty" in kinds(vs)
    assert "og_title_missing" not in kinds(vs)


def test_empty_value_is_not_counted_present():
    page = CLEAN.replace('content="A fixture."', 'content=""')
    _, present = scan_text(page, "a.html")
    assert present == {"og_title": 1, "og_description": 0,
                       "twitter_card": 1, "canonical": 1}


# ---------------------------------------------------------------- canonical rel


def test_canonical_relative_flagged():
    page = CLEAN.replace(
        'href="https://jonathonhendersonphd.com/a.html"', 'href="/a.html"')
    vs = scan_text(page, "a.html")[0]
    assert kinds(vs) == ["canonical_relative"]


# ---------------------------------------------------------------- line law


def test_empty_tag_reports_its_line():
    lines = CLEAN.splitlines()
    vs = scan_text(CLEAN.replace('content="A fixture."', 'content=""'),
                   "a.html")[0]
    v = vs[0]
    assert v["kind"] == "og_description_empty"
    assert v["line"] == lines.index(
        '<meta property="og:description" content="A fixture.">') + 1


def test_violations_sorted_deterministically(tmp_path):
    root = tmp_path
    mk(root, "b.html", "<html><head></head></html>")
    mk(root, "a.html", "<html><head>"
        '<meta property="og:title" content="">'
        '</head></html>')
    r1 = scan(root)
    r2 = scan(root)
    assert r1["violations"] == r2["violations"]
    files = [v["file"] for v in r1["violations"]]
    assert files == sorted(files)


# ---------------------------------------------------------------- scan contract


def test_scan_present_counts_across_files(tmp_path):
    mk(tmp_path, "one.html", CLEAN)
    mk(tmp_path, "sub/two.html", CLEAN)
    r = scan(tmp_path)
    assert r["files"] == 2
    assert r["present"] == {"canonical": 2, "og_description": 2,
                            "og_title": 2, "twitter_card": 2}
    assert r["violations"] == []
    assert r["by_kind"] == {}


def test_scan_read_error(tmp_path):
    p = mk(tmp_path, "locked.html", CLEAN)
    p.chmod(0o000)
    try:
        r = scan(tmp_path)
        assert r["by_kind"].get("read_error") == 1
        v = r["violations"][0]
        assert v == {"file": "locked.html", "line": 0,
                     "kind": "read_error", "detail": "unreadable"}
    finally:
        p.chmod(0o644)


def test_hidden_dirs_skipped(tmp_path):
    mk(tmp_path, ".hidden/a.html", "<html><head></head></html>")
    mk(tmp_path, "ok.html", CLEAN)
    r = scan(tmp_path)
    assert r["files"] == 1


def test_include_exclude_globs(tmp_path):
    mk(tmp_path, "site/a.html", "<html><head></head></html>")
    mk(tmp_path, "other/b.html", "<html><head></head></html>")
    r = scan(tmp_path, includes=["site/*"], excludes=["site/a.html"])
    assert r["files"] == 0
    r2 = scan(tmp_path, includes=["site/*"])
    assert r2["files"] == 1


# ---------------------------------------------------------------- CLI contract


def test_rc_law(tmp_path, capsys):
    mk(tmp_path, "clean.html", CLEAN)
    assert main(["--root", str(tmp_path)]) == 0
    mk(tmp_path, "bad.html", "<html><head></head></html>")
    assert main(["--root", str(tmp_path)]) == 2
    assert main(["--root", str(tmp_path / "nope")]) == 1


def test_json_payload_parses(tmp_path, capsys):
    mk(tmp_path, "a.html", "<html><head></head></html>")
    assert main(["--root", str(tmp_path), "--json"]) == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload["root"] == str(tmp_path)
    assert payload["files"] == 1
    assert payload["present"] == {"canonical": 0, "og_description": 0,
                                  "og_title": 0, "twitter_card": 0}
    assert payload["by_kind"]["og_title_missing"] == 1
