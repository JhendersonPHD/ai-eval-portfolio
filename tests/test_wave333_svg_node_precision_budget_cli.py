#!/usr/bin/env python3
"""W333 offline tests for svg_node_precision_budget_cli.py (tmp_path fixtures
only; no network, no repo reads for laws)."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

CLI = Path(__file__).resolve().parents[1] / "scripts" / "svg_node_precision_budget_cli.py"
spec = importlib.util.spec_from_file_location("svg_node_precision_budget_cli", CLI)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def run(root, *extra):
    return subprocess.run(
        [sys.executable, str(CLI), "--root", str(root), "--json", *extra],
        capture_output=True, text=True,
    )


def kinds(payload):
    return [f["kind"] for f in payload["findings"]]


# ---------------------------------------------------------------- N1/N2 tiers
def test_n1_node_count_strictly_over_cap_and_n2_watch_tier(tmp_path):
    svg = ('<svg viewBox="0 0 10 10">'
           + "".join(f'<rect id="r{i}" x="{i}" y="0" width="1" height="1"/>' for i in range(5))
           + "</svg>")
    (tmp_path / "five.svg").write_text(svg)

    # exactly at cap -> clean; strict > semantics
    at = run(tmp_path, "--max-nodes", "5", "--warn-nodes", "5")
    assert at.returncode == 0, at.stdout
    assert kinds(json.loads(at.stdout)) == []

    # under cap but over warn -> N2 advisory only, rc 0
    watch = run(tmp_path, "--max-nodes", "6", "--warn-nodes", "4")
    assert watch.returncode == 0, watch.stdout
    p = json.loads(watch.stdout)
    assert kinds(p) == ["N2 element_count_watch"]
    assert p["errors"] == 0 and p["advisories"] == 1 and p["clean"] is True

    # over cap -> N1 error, rc 1, and N2 does NOT double-fire
    err = run(tmp_path, "--max-nodes", "4", "--warn-nodes", "2")
    assert err.returncode == 1
    p = json.loads(err.stdout)
    assert kinds(p) == ["N1 element_count_excess"]
    assert p["findings"][0]["nodes"] == 5




def test_n3_flat_siblings_do_not_ratchet_depth(tmp_path):
    """Regression: the first draft only popped on </svg>, so 30 sibling
    <text>a</text> blocks reported depth 30. A name stack must keep depth 1."""
    flat = "<svg>" + "<text x='0'>t</text>" * 30 + "</svg>"
    (tmp_path / "flat.svg").write_text(flat)
    p = json.loads(run(tmp_path, "--max-depth", "5").stdout)
    assert "N3 nesting_depth_excess" not in kinds(p)
    assert p["nodes_total"] == 30

# ---------------------------------------------------------------- nesting
def test_n3_editor_group_ladder_depth(tmp_path):
    ladder = "<svg>" + "<g>" * 14 + '<rect x="0" y="0" width="1" height="1"/>' + "</g>" * 14 + "</svg>"
    (tmp_path / "ladder.svg").write_text(ladder)
    p = json.loads(run(tmp_path, "--max-depth", "12").stdout)
    assert "N3 nesting_depth_excess" in kinds(p)
    hit = [f for f in p["findings"] if f["kind"].startswith("N3")][0]
    assert hit["depth"] == 15  # 14 <g> + the leaf

    ok = json.loads(run(tmp_path, "--max-depth", "15").stdout)
    assert "N3 nesting_depth_excess" not in kinds(ok)


# ---------------------------------------------------------------- precision
def test_d1_hard_cap_and_d2_rounding_advisory(tmp_path):
    hi = '<svg viewBox="0 0 100 100"><path d="M0.1234567 0.5 L2.000001 3.0"/></svg>'
    (tmp_path / "hi.svg").write_text(hi)

    # 7 decimals > hard cap 6 -> D1 error
    d1 = run(tmp_path, "--max-decimals", "6", "--warn-decimals", "3")
    assert d1.returncode == 1
    p = json.loads(d1.stdout)
    assert kinds(p) == ["D1 coordinate_over_precision"]
    assert p["findings"][0]["decimals"] == 7

    # cap 8, warn 3 -> D2 advisory, rc 0, D1 silent (no double fire)
    d2 = json.loads(run(tmp_path, "--max-decimals", "8", "--warn-decimals", "3").stdout)
    assert kinds(d2) == ["D2 coordinate_needs_rounding"]
    assert d2["findings"][0]["numbers"] == 2

    # warn 7 -> silent
    silent = json.loads(run(tmp_path, "--max-decimals", "8", "--warn-decimals", "7").stdout)
    assert kinds(silent) == []


def test_d3_waste_estimate_and_min_gate(tmp_path):
    # 10 numbers each with 6 decimals over a 3-decimal warn budget -> 30 B
    pts = " ".join(f"{i}.123456" for i in range(10))
    (tmp_path / "w.svg").write_text(f'<svg viewBox="0 0 100 100"><polyline points="{pts}"/></svg>')
    p = json.loads(run(tmp_path, "--min-waste-bytes", "25", "--warn-decimals", "3",
                       "--max-decimals", "6").stdout)
    assert "D3 precision_transfer_waste" in kinds(p)
    hit = [f for f in p["findings"] if f["kind"].startswith("D3")][0]
    assert hit["waste_bytes"] == 30

    far = json.loads(run(tmp_path, "--min-waste-bytes", "31", "--warn-decimals", "3",
                         "--max-decimals", "6").stdout)
    assert "D3 precision_transfer_waste" not in kinds(far)


# ---------------------------------------------------------------- scoping
def test_text_content_ids_and_nonnumeric_attrs_are_never_coordinates(tmp_path):
    doc = ('<svg viewBox="0 0 10 10">'
           '<text x="0" y="0">9.123456789</text>'
           '<rect id="shape3.14159265358979" class="pad1.2345678" fill="#1e90ff" '
           'stroke-dasharray="4 2" x="1.25" y="2"/></svg>')
    (tmp_path / "t.html").write_text(f"<main>{doc}</main>")
    p = json.loads(run(tmp_path, "--warn-decimals", "2", "--max-decimals", "6").stdout)
    # 1.25 (2 dec) is over the 2-warn budget? no: 2 !> 2. The ONLY 2-decimal
    # number is inside an id + text, which must NOT count. x=1.25 is 2 dec.
    assert "D2 coordinate_needs_rounding" not in kinds(p)
    assert "D1 coordinate_over_precision" not in kinds(p)
    # and the full 9-decimal text run never appears as a coordinate
    assert p["worst_decimals"] <= 2


def test_html_nested_svg_and_inline_scope(tmp_path):
    inner = '<svg viewBox="0 0 1 1"><rect x="0.1234567" y="0" width="1" height="1"/></svg>'
    outer = f'<svg viewBox="0 0 2 2"><g>{inner}</g></svg>'
    (tmp_path / "p.html").write_text(f"<body><p>{outer}</p><img src='a.svg'/></body>")
    p = json.loads(run(tmp_path, "--warn-decimals", "3", "--max-decimals", "6").stdout)
    # one ROOT-level block; the nested <svg> is counted as a node, not a block
    assert p["svg_blocks"] == 1
    assert p["nodes_total"] == 3  # <g> + nested <svg> + its <rect>
    assert "D1 coordinate_over_precision" in kinds(p)
    assert p["findings"][0]["line"] == 1

    # .svg file: whole document is one block even without trailing newline
    (tmp_path / "q.svg").write_text(inner)
    q = json.loads(run(tmp_path / "q.svg", "--warn-decimals", "3", "--max-decimals", "6").stdout)
    assert q["svg_blocks"] == 1 and q["errors"] == 1


# ---------------------------------------------------------------- contract
def test_determinism_sort_and_rc_semantics(tmp_path):
    (tmp_path / "b.html").write_text('<svg><rect x="1.00009"/></svg>')  # 5 dec: D2 only
    (tmp_path / "a.html").write_text('<svg>' + '<use href="#x"/>' * 400 + '</svg>')
    r1 = run(tmp_path, "--warn-nodes", "100")
    r2 = run(tmp_path, "--warn-nodes", "100")
    assert r1.stdout == r2.stdout  # byte-identical repeat
    p = json.loads(r1.stdout)
    assert [f["file"] for f in p["findings"]] == sorted(f["file"] for f in p["findings"])
    assert r1.returncode == 0 and p["advisories"] == 2 and p["errors"] == 0

    strict = run(tmp_path, "--warn-nodes", "100", "--strict-advisories")
    assert strict.returncode == 1

    # usage errors -> rc 2
    assert run(tmp_path, "--max-nodes", "-1").returncode == 2
    assert subprocess.run([sys.executable, str(CLI), "--json"], capture_output=True).returncode == 2
    assert run(tmp_path / "missing-dir").returncode == 2
    # warn above cap is a config contradiction -> rc 2
    assert run(tmp_path, "--max-nodes", "10", "--warn-nodes", "11").returncode == 2


def test_version_and_no_svg_files_are_quiet(tmp_path):
    v = subprocess.run([sys.executable, str(CLI), "--version"], capture_output=True, text=True)
    assert v.returncode == 0 and v.stdout.strip() == mod.SCHEMA
    (tmp_path / "plain.html").write_text("<p>no vectors here</p>")
    r = run(tmp_path)
    assert r.returncode == 0
    p = json.loads(r.stdout)
    assert p["svg_blocks"] == 0 and p["findings"] == [] and p["nodes_total"] == 0
