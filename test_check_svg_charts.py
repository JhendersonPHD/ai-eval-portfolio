#!/usr/bin/env python3
"""Behavior tests for scripts/check_svg_charts.py (wave 289).

tmp_path fixture-driven behavior tests of the SVG chart contract:
non-empty ``<title>``, non-empty ``<desc>``, valid positive ``viewBox``;
plus the scoped --include/--exclude mode, rc contract, --json payload,
deterministic sort, hidden/vendor exclusion and the read-only pin.
Importlib unique-spec convention per test_validate_eval_runs.py; no
sys.path binding. NO live-census pin — the live corpus is verified via
the CLI, per the lane anti-busywork gate (wave-283/288 precedent).
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "check_svg_charts_wave289",
    HERE / "scripts" / "check_svg_charts.py",
)
mod = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(mod)

scan = mod.scan
main = mod.main
scan_text = mod.scan_text

CLEAN = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 280" role="img"'
    ' aria-labelledby="t d"><title id="t">Chart</title>'
    '<desc id="d">A chart.</desc><rect/></svg>'
)


def mk(root: Path, rel: str, text: str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def test_clean_svg_zero_violations(tmp_path):
    root = tmp_path / "site"
    mk(root, "c.svg", CLEAN)
    r = scan(root)
    assert r["files"] == 1
    assert r["violations"] == [] and r["by_kind"] == {}


def test_missing_title(tmp_path):
    root = tmp_path / "site"
    mk(root, "c.svg", CLEAN.replace('<title id="t">Chart</title>', ""))
    assert [v["kind"] for v in scan(root)["violations"]] == ["missing_title"]


def test_empty_title(tmp_path):
    root = tmp_path / "site"
    mk(root, "c.svg", CLEAN.replace("Chart", "   \n "))
    assert [v["kind"] for v in scan(root)["violations"]] == ["empty_title"]


def test_multiline_nonempty_title_valid(tmp_path):
    root = tmp_path / "site"
    mk(root, "c.svg", CLEAN.replace("Chart", "\n  Real Chart Title\n  "))
    assert scan(root)["violations"] == []


def test_missing_and_empty_desc(tmp_path):
    root = tmp_path / "site"
    mk(root, "a.svg", CLEAN.replace('<desc id="d">A chart.</desc>', ""))
    mk(root, "b.svg", CLEAN.replace("A chart.", " "))
    kinds = sorted(v["kind"] for v in scan(root)["violations"])
    assert kinds == ["empty_desc", "missing_desc"]


def test_missing_viewbox(tmp_path):
    root = tmp_path / "site"
    mk(root, "c.svg", CLEAN.replace(' viewBox="0 0 420 280"', ""))
    assert [v["kind"] for v in scan(root)["violations"]] == ["missing_viewbox"]


@pytest.mark.parametrize(
    "vb",
    ["0 0 0 280", "0 0 420", "a b c d", "0 0 420 -1", "0 0 420 280 1"],
)
def test_invalid_viewbox(tmp_path, vb):
    root = tmp_path / "site"
    mk(root, "c.svg", CLEAN.replace('viewBox="0 0 420 280"', f'viewBox="{vb}"'))
    assert [v["kind"] for v in scan(root)["violations"]] == ["invalid_viewbox"]


def test_viewbox_comma_and_single_quote_valid(tmp_path):
    root = tmp_path / "site"
    mk(root, "a.svg", CLEAN.replace('viewBox="0 0 420 280"', 'viewBox="0,0,420,280"'))
    mk(root, "b.svg", CLEAN.replace('viewBox="0 0 420 280"', "viewBox='0 0 420 280'"))
    r = scan(root)
    assert r["files"] == 2 and r["violations"] == []


def test_violation_file_is_root_relative(tmp_path):
    root = tmp_path / "site"
    mk(root, "deep/nested/c.svg", CLEAN.replace("Chart", ""))
    assert scan(root)["violations"][0]["file"] == "deep/nested/c.svg"


def test_include_exclude_filters(tmp_path):
    root = tmp_path / "site"
    mk(root, "keep/bad.svg", CLEAN.replace("Chart", ""))
    mk(root, "skip/bad.svg", CLEAN.replace("Chart", ""))
    r = scan(root, includes=["keep/*.svg"])
    assert r["files"] == 1
    assert r["violations"][0]["file"] == "keep/bad.svg"
    assert r["includes"] == ["keep/*.svg"] and r["excludes"] == []
    r2 = scan(root, includes=["*.svg"], excludes=["skip/*"])
    assert r2["files"] == 1
    assert r2["excludes"] == ["skip/*"]


def test_rc_contract(tmp_path):
    root = tmp_path / "site"
    mk(root, "c.svg", CLEAN)
    assert main(["--root", str(root)]) == 0
    mk(root, "d.svg", CLEAN.replace("Chart", ""))
    assert main(["--root", str(root)]) == 2
    assert main(["--root", str(tmp_path / "nope")]) == 1


def test_json_payload(capsys, tmp_path):
    root = tmp_path / "site"
    mk(root, "c.svg", CLEAN.replace("Chart", ""))
    main(["--root", str(root), "--json", "--include", "c.svg"])
    d = json.loads(capsys.readouterr().out)
    assert d["includes"] == ["c.svg"] and d["excludes"] == []
    assert d["files"] == 1
    assert d["by_kind"] == {"empty_title": 1}
    assert d["violations"] == [{"file": "c.svg", "kind": "empty_title"}]


def test_deterministic_sort(tmp_path):
    root = tmp_path / "site"
    for name in ("z.svg", "a.svg"):
        mk(
            root,
            name,
            CLEAN.replace("Chart", "").replace("A chart.", ""),
        )
    r1 = scan(root)
    r2 = scan(root)
    assert r1 == r2
    assert [(v["file"], v["kind"]) for v in r1["violations"]] == [
        ("a.svg", "empty_desc"),
        ("a.svg", "empty_title"),
        ("z.svg", "empty_desc"),
        ("z.svg", "empty_title"),
    ]


def test_hidden_and_non_svg_ignored(tmp_path):
    root = tmp_path / "site"
    mk(root, ".hidden/c.svg", CLEAN.replace("Chart", ""))
    mk(root, "node_modules/c.svg", CLEAN.replace("Chart", ""))
    mk(root, "page.html", "<svg></svg>")
    mk(root, "c.svg", CLEAN)
    r = scan(root)
    assert r["files"] == 1 and r["violations"] == []


def test_readonly_mtime(tmp_path):
    root = tmp_path / "site"
    p = mk(root, "c.svg", CLEAN.replace("Chart", ""))
    before = p.stat().st_mtime_ns
    scan(root)
    assert p.stat().st_mtime_ns == before


def test_scan_text_api():
    vs = scan_text(CLEAN.replace("Chart", ""), "x.svg")
    assert vs == [{"file": "x.svg", "kind": "empty_title"}]
