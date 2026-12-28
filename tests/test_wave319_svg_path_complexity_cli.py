#!/usr/bin/env python3
"""W319 offline tests for svg_path_complexity_cli.py (tmp_path fixtures only)."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

CLI = Path(__file__).resolve().parents[1] / "scripts" / "svg_path_complexity_cli.py"
spec = importlib.util.spec_from_file_location("svg_path_complexity_cli", CLI)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def run(root, *extra):
    return subprocess.run(
        [sys.executable, str(CLI), "--root", str(root), "--json", *extra],
        capture_output=True, text=True,
    )


def test_p1_threshold_boundaries_and_command_counting(tmp_path):
    """P1 fires strictly above --max-commands; letters outside `d` never count."""
    heavy = "M0 0 " + " ".join("L%d %d" % (i, i) for i in range(10))  # 11 commands
    (tmp_path / "a.svg").write_text(
        f'<svg viewBox="0 0 10 10"><path id="ZzMmLl" d="{heavy}"/></svg>\n')
    # exactly at the cap: clean
    at_cap = run(tmp_path, "--max-commands", "11", "--warn-commands", "0")
    assert at_cap.returncode == 0, at_cap.stdout + at_cap.stderr
    assert json.loads(at_cap.stdout)["counts"]["max_commands"] == 11
    # one over: P1 error
    over = run(tmp_path, "--max-commands", "10", "--warn-commands", "0")
    assert over.returncode == 1
    laws = {f["law"] for f in json.loads(over.stdout)["findings"]}
    assert "P1" in laws
    # id="ZzMmLl" contributed zero commands: count is d-data only
    assert json.loads(over.stdout)["counts"]["command_total"] == 11
    # warn band is advisory only
    warn = run(tmp_path, "--max-commands", "100", "--warn-commands", "5")
    assert warn.returncode == 0
    assert [f["law"] for f in json.loads(warn.stdout)["findings"]] == ["A1"]


def test_p2_compound_requires_p1_and_no_viewbox(tmp_path):
    """P2 only when P1 fires AND the owning root lacks viewBox; census routes the rest."""
    heavy = "M0 0 " + " ".join("L%d %d" % (i, i) for i in range(10))
    (tmp_path / "noscale.svg").write_text(f'<svg width="10" height="10"><path d="{heavy}"/></svg>\n')
    (tmp_path / "scaled.svg").write_text(f'<svg viewBox="0 0 10 10"><path d="{heavy}"/></svg>\n')
    (tmp_path / "light.svg").write_text('<svg><path d="M0 0 L1 1"/></svg>\n')
    r = run(tmp_path, "--max-commands", "5", "--warn-commands", "0")
    assert r.returncode == 1
    data = json.loads(r.stdout)
    p2 = [f for f in data["findings"] if f["law"] == "P2"]
    assert [f["file"] for f in p2] == ["noscale.svg"]
    # viewBox presence is never an error here (owned by W103/W128/W213/W309)
    assert not [f for f in data["findings"] if "viewbox" in f["rule"].lower()]
    assert data["counts"]["routed_missing_viewbox"] == 2


def test_transform_identity_classification(tmp_path):
    """T1 fires on every-function-identity and empty; effective/unparsed do not."""
    (tmp_path / "t.svg").write_text(
        '<svg viewBox="0 0 1 1">'
        '<g transform="translate(0 0) scale(1)"/>'
        '<g transform="translate(0,0) matrix(1 0 0 1 0 0)"/>'
        '<g transform="rotate(0)"/>'
        '<g transform="rotate(360)"/>'
        '<g transform="  "/>'
        '<g transform="translate(5 0)"/>'
        '<g transform="rotate(0.0001)"/>'
        '<g transform="scale(2)"/>'
        '<g transform="weird(3)"/>'
        '</svg>\n')
    r = run(tmp_path)
    assert r.returncode == 1
    data = json.loads(r.stdout)
    t1 = [f["line"] for f in data["findings"] if f["law"] == "T1"]
    assert t1 == [1, 1, 1, 1, 1]  # 5 identity/empty rows, same single line
    assert data["counts"]["identity_transforms"] == 5
    assert data["counts"]["unparsed_transforms"] == 1
    assert {f["law"] for f in data["findings"]} == {"T1", "A4"}


def test_a2_a3_and_parser_contract(tmp_path):
    """Chained transforms, dead paths, comments/strings, quote-aware tags, html inline."""
    (tmp_path / "p.svg").write_text(
        '<!-- <path d="M0 0 L9 9 L9 9"/> -->\n'
        '/* <path d="M0 0 L9 9"/> */\n'
        '<svg viewBox="0 0 1 1" data-x="a>b">\n'
        '  <g transform="translate(1 1) scale(2) rotate(5) skewX(3)"/>\n'
        '  <path d="   "/>\n'
        '  <path/>\n'
        '  <path d="M0 0 L1 1"/>\n'
        '</svg>\n')
    (tmp_path / "page.html").write_text(
        '<html><body><svg viewBox="0 0 2 2"><path d="M0 0 L1 1 L2 2"/></svg></body></html>\n')
    r = run(tmp_path, "--max-transforms", "3")
    data = json.loads(r.stdout)
    assert r.returncode == 0, data
    by_law = {}
    for f in data["findings"]:
        by_law.setdefault(f["law"], []).append(f)
    assert len(by_law["A2"]) == 1
    assert len(by_law["A3"]) == 2
    # commented-out paths never count as paths
    assert data["counts"]["paths"] == 4
    # inline svg in html is in scope, line numbers absolute in the html file
    assert data["counts"]["files"] == 2
    assert data["counts"]["svg_roots"] == 2


def test_rc_ladder_determinism_and_protected_refusal(tmp_path):
    """rc 0/1/2/3, byte-stable JSON, --strict-advisories, protected never echoed."""
    (tmp_path / "clean.svg").write_text('<svg viewBox="0 0 1 1"><path d="M0 0 L1 1"/></svg>\n')
    a = run(tmp_path)
    b = run(tmp_path)
    assert a.returncode == 0 and a.stdout == b.stdout
    out = tmp_path / "r.json"
    assert run(tmp_path, "--json-out", str(out)).returncode == 0
    assert out.read_text() == a.stdout
    # strict flips advisory-only to 1
    (tmp_path / "adv.svg").write_text('<svg viewBox="0 0 1 1"><path d=""/></svg>\n')
    assert run(tmp_path).returncode == 0
    assert run(tmp_path, "--strict-advisories").returncode == 1
    # usage ladder
    assert subprocess.run([sys.executable, str(CLI)], capture_output=True).returncode == 2
    assert run(tmp_path / "nope").returncode == 2
    assert run(tmp_path, "--max-commands", "0").returncode == 2
    assert run(tmp_path, "--warn-commands", "99999").returncode == 2
    # boundary: refused, path never echoed
    p = subprocess.run([sys.executable, str(CLI), "--root", "/home/jonathon/ZWork"],
                       capture_output=True, text=True)
    assert p.returncode == 3
    assert "ZWork" not in p.stdout + p.stderr
    assert mod.classify_transform("translate(0 0)")[0] == "identity"
