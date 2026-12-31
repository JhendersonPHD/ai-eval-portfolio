"""Wave 128 - portfolio_svg_viewbox_audit_cli laws (E1-E3, A1-A4, CLI rc).

Five tests, each pinned to a consumer-visible behaviour that a regression
would silently break: a false positive or a missed accessibility failure,
not an implementation detail. The two false-positive guards (script-built
<svg>, runtime viewBox) are the reason A4 exists at all - they were found
against the real tree, so they are tested against real shapes.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

SCRIPT = (Path(__file__).resolve().parent.parent / "scripts"
          / "portfolio_svg_viewbox_audit_cli.py")
spec = importlib.util.spec_from_file_location("svba", SCRIPT)
svba = importlib.util.module_from_spec(spec)
sys.modules["svba"] = svba
spec.loader.exec_module(svba)


def tree(tmp_path, name, body):
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(body, encoding="utf-8")
    return tmp_path


def laws(findings):
    return {(f.law, f.path, f.line) for f in findings}


def test_role_img_without_name_is_an_error_and_title_child_cures_it(tmp_path):
    """E3 must fire on role=img with an empty name and clear on a <title>."""
    tree(tmp_path, "a.html",
         '<svg viewBox="0 0 10 10" role="img"><rect width="4" height="4"/>'
         '</svg>\n'
         '<svg viewBox="0 0 10 10" role="img"><title>Revenue by quarter'
         '</title><rect width="4" height="4"/></svg>\n')
    findings, census = svba.scan(tmp_path, [])
    assert census["svg_elements"] == 2
    assert census["e3_role_img_no_name"] == 1
    assert census["with_title_child"] == 1
    assert census["with_accessible_name"] == 1
    assert ("E3_role_img_without_accessible_name", "a.html", 1) in laws(findings)
    assert not [f for f in findings if f.line == 2]


def test_bare_aria_hidden_is_decorative_not_advisory(tmp_path):
    """A BARE aria-hidden attribute must read as present (W126 class of bug),
    and aria-hidden plus a name must raise A2, not A1."""
    tree(tmp_path, "b.html",
         '<svg viewBox="0 0 10 10" aria-hidden><rect/></svg>\n'
         '<svg viewBox="0 0 10 10" aria-hidden aria-label="legend">'
         '<rect/></svg>\n'
         '<svg viewBox="0 0 10 10"><rect/></svg>\n')
    findings, census = svba.scan(tmp_path, [])
    assert census["aria_hidden"] == 2
    assert census["a1_no_metadata"] == 1, "only the third element is undeclared"
    assert census["a2_hidden_with_name"] == 1
    assert ("A1_svg_no_accessibility_metadata", "b.html", 3) in laws(findings)
    assert ("A2_aria_hidden_with_name", "b.html", 2) in laws(findings)
    assert not [f for f in findings if f.line == 1]


def test_script_built_svg_yields_no_findings(tmp_path):
    """An <svg> concatenated inside <script> is a string literal, not markup:
    its viewBox is a JS expression, so no viewBox law may be reported."""
    tree(tmp_path, "c.html",
         '<script>var W=10,H=10;\n'
         "var s = ['<svg viewBox=\"0 0 ' + W + ' ' + H + '\" role=\"img\">',"
         "'<rect/>','</svg>'].join('');</script>\n"
         '<svg viewBox="0 0 10 10" role="img" aria-label="real"><rect/></svg>\n')
    findings, census = svba.scan(tmp_path, [])
    assert census["script_built_svg_elements"] == 1
    assert census["svg_elements"] == 1, "only the real element is markup"
    assert census["e2_viewbox_invalid"] == 0
    assert census["e1_missing_viewbox"] == 0
    assert not findings, f"script-built svg leaked findings: {findings}"


def test_runtime_viewbox_downgrades_e1_to_a4(tmp_path):
    """A shell with no viewBox in a file that assigns one at runtime is A4,
    never E1 - and a file with no such assignment still gets E1."""
    tree(tmp_path, "shell.html",
         '<svg id="c" role="img" aria-label="curve"></svg>\n'
         '<script>el.curve.setAttribute("viewBox", "0 0 10 10");</script>\n')
    tree(tmp_path, "static.html", '<svg id="d" role="img" aria-label="x">'
                                  '<rect/></svg>\n')
    findings, census = svba.scan(tmp_path, [])
    assert census["a4_viewbox_set_at_runtime"] == 1
    assert census["e1_missing_viewbox"] == 1
    assert ("A4_viewbox_set_at_runtime", "shell.html", 1) in laws(findings)
    assert ("E1_svg_missing_viewbox", "static.html", 1) in laws(findings)
    assert not [f for f in findings
                if f.path == "shell.html" and f.level == "error"]


def test_cli_rc_json_contract_and_sfw_fail_closed(tmp_path):
    """rc 0 on advisories, 1 on errors, 1 under --strict-advisories, 2 on a
    missing root, 3 with nothing written when an L2 token is on a path."""
    tree(tmp_path, "clean.html", '<svg viewBox="0 0 10 10" role="img" '
                                'aria-label="ok"><rect/></svg>\n')
    out = tmp_path / "out.json"
    assert svba.main(["--root", str(tmp_path), "--quiet",
                      "--json-out", str(out)]) == 0
    blob = json.loads(out.read_text())
    assert blob["schema"] == svba.SCHEMA
    assert blob["findings"] == []
    assert blob["census"]["svg_elements"] == 1

    tree(tmp_path, "bad.html", '<svg role="img"><rect/></svg>\n')
    assert svba.main(["--root", str(tmp_path), "--quiet"]) == 1
    assert svba.main(["--root", str(tmp_path), "--quiet",
                      "--strict-advisories"]) == 1
    assert svba.main(["--root", str(tmp_path / "nope"), "--quiet"]) == 2

    tree(tmp_path, "nude/icon.svg", '<svg viewBox="0 0 1 1"><rect/></svg>\n')
    gate = tmp_path / "gate.json"
    assert svba.main(["--root", str(tmp_path), "--quiet",
                      "--json-out", str(gate)]) == 3
    assert not gate.exists(), "SFW law must write nothing"
