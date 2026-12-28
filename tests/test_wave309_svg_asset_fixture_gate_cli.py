"""Wave 309 — svg_asset_fixture_gate_cli tests (standalone-SVG magnitude).

Pins: G1 oversize (px math, unit conversion, style-over-attribute), G2
fixed-size-unscalable (no viewBox + absolute box), G3 oversize_unnamed
(title outside comments / aria-label satisfy), A1 relative-only census +
A3 name-incumbent census, rc semantics (0/1/2/3 incl. protected tree with
no path echo and SFW fail-closed), byte determinism of --json-out.
Pure tmp_path fixtures, offline.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import svg_asset_fixture_gate_cli as gate  # noqa: E402

TOOL = REPO / "scripts" / "svg_asset_fixture_gate_cli.py"


def laws(fs):
    return sorted(f["law"] for f in fs)


def test_g1_unit_conversion_and_style_override():
    # 34in = 3264px > 3000 -> G1 via attr
    fs, _ = gate.judge_svg_text(
        "big.svg",
        '<svg xmlns="http://www.w3.org/2000/svg" width="34in" height="2000"'
        ' viewBox="0 0 3264 2000"><title>ok</title></svg>', 3000)
    assert laws(fs) == ["G1"]
    # inline style width beats the attribute: 6000px via style
    fs2, _ = gate.judge_svg_text(
        "styled.svg",
        '<svg width="100" height="100" style="width:6000px" '
        'viewBox="0 0 100 100"><title>t</title></svg>', 4096)
    assert laws(fs2) == ["G1"]
    assert any("via style" in f["detail"] for f in fs2)
    # clean small asset with name -> nothing
    fs3, _ = gate.judge_svg_text(
        "ok.svg",
        '<svg width="320" height="200" viewBox="0 0 320 200">'
        "<title>chart</title></svg>", 4096)
    assert fs3 == []


def test_g2_fixed_size_unscalable():
    fs, _ = gate.judge_svg_text(
        "fixed.svg",
        '<svg xmlns="http://www.w3.org/2000/svg" width="800" height="600">'
        "<rect/></svg>", 4096)
    # 800x600 not oversized -> no G1/G3; no viewBox + abs box -> G2;
    # unnamed but not oversized -> A3 census only
    assert laws(fs) == ["A3", "G2"]
    assert "cannot scale" in [f["detail"] for f in fs if f["law"] == "G2"][0]


def test_g3_oversize_unnamed_and_name_sources():
    body = '<svg width="9000" height="500" viewBox="0 0 9000 500">'
    # comment-only title = no name -> G3
    fs, _ = gate.judge_svg_text("c.svg", body + "<!--<title>x</title>--></svg>",
                                4096)
    assert laws(fs) == ["G1", "G3"]
    # descendant <title> satisfies (nested, not root)
    fs2, _ = gate.judge_svg_text("t.svg",
                                 body + "<g><title> Quarterly sales </title>"
                                        "</g></svg>", 4096)
    assert laws(fs2) == ["G1"]
    # non-empty aria-label on root satisfies; empty does not
    fs3, _ = gate.judge_svg_text("a.svg",
                                 body.replace("<svg ", '<svg aria-label="map" ')
                                     + "</svg>", 4096)
    assert laws(fs3) == ["G1"]
    fs4, _ = gate.judge_svg_text("e.svg",
                                 body.replace("<svg ", '<svg aria-label="" ')
                                     + "</svg>", 4096)
    assert laws(fs4) == ["G1", "G3"]


def test_relative_box_advisories():
    # relative-only box, no viewBox -> A2 (no gateable abs side) + A3
    fs, _ = gate.judge_svg_text(
        "rel.svg", '<svg width="100%" height="auto"><path/></svg>', 4096)
    assert laws(fs) == ["A2", "A3"]
    # relative box WITH viewBox -> A1 census, no errors; rc stays 0
    # unless --strict-advisories
    fs2, _ = gate.judge_svg_text(
        "fluid.svg",
        '<svg width="100%" viewBox="0 0 100 50"><title>t</title></svg>', 4096)
    assert laws(fs2) == ["A1"]


def test_cli_exit_codes_determinism_and_fail_closed(tmp_path):
    (tmp_path / "bad.svg").write_text(
        '<svg width="99999" height="99999"><circle r="5"/></svg>')
    rc = gate.main(["--root", str(tmp_path), "--quiet"])
    assert rc == 1  # G1+G2+G3 on one file
    out = tmp_path / "r.json"
    assert gate.main(["--root", str(tmp_path), "--quiet",
                      "--json-out", str(out)]) == 1
    first = out.read_bytes()
    gate.main(["--root", str(tmp_path), "--quiet", "--json-out", str(out)])
    assert out.read_bytes() == first  # byte determinism

    clean = tmp_path / "c"
    clean.mkdir()
    (clean / "ok.svg").write_text(
        '<svg width="64" height="64" viewBox="0 0 64 64">'
        "<title>icon</title></svg>")
    assert gate.main(["--root", str(clean), "--quiet"]) == 0
    assert gate.main(["--root", str(tmp_path / "nope"), "--quiet"]) == 2

    # protected tree: rc 3, path never echoed
    proc = subprocess.run([sys.executable, str(TOOL), "--root",
                           "/home/jonathon/ZWork", "--quiet"],
                          capture_output=True, text=True)
    assert proc.returncode == 3
    assert "ZWork" not in proc.stdout and "ZWork" not in proc.stderr

    # SFW token in svg body: fail-closed rc 3, nothing written
    (tmp_path / "x.svg").write_text(
        "<svg><title>erotic chart</title></svg>")
    jout = tmp_path / "never.json"
    rc3 = gate.main(["--root", str(tmp_path), "--quiet",
                     "--json-out", str(jout)])
    assert rc3 == 3 and not jout.exists()
