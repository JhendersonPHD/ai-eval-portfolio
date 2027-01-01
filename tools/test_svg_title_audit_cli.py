import json
import subprocess
import sys
from pathlib import Path

from tools.svg_title_audit_cli import audit_paths, audit_svg_text, main

CLI = Path(__file__).with_name("svg_title_audit_cli.py")
NS = 'xmlns="http://www.w3.org/2000/svg"'
GOOD = f'<svg {NS} role="img" aria-label="Eval accuracy by model"><rect width="10" height="10"/></svg>'
TITLE_ONLY = (f'<svg {NS} role="img"><title>Latency distribution by model</title>'
              '<rect width="10" height="10"/></svg>')


def test_clean_aria_label_and_title_pass():
    assert audit_svg_text(GOOD, "good.svg")["ok"]
    row = audit_svg_text(TITLE_ONLY, "title.svg")
    assert row["ok"] and row["title"] == "Latency distribution by model"


def test_decorative_and_role_rules():
    row = audit_svg_text(f'<svg {NS} aria-hidden="true"><rect width="1" height="1"/></svg>', "d.svg")
    assert row["ok"]
    row = audit_svg_text(f'<svg {NS}><title>Some chart</title></svg>', "norole.svg")
    assert any(i["kind"] == "missing_role" for i in row["issues"])
    row = audit_svg_text(f'<svg {NS} role="img"></svg>', "nolabel.svg")
    assert any(i["kind"] == "missing_label" for i in row["issues"])


def test_title_and_label_defects():
    cases = [
        (f'<svg {NS} role="img"><title>  </title></svg>', "empty_title"),
        (f'<svg {NS} role="img"><title>One</title><title>Two</title></svg>', "multiple_titles"),
        (f'<svg {NS} role="img" aria-label="chart"><title>chart</title></svg>', "placeholder_label"),
        (f'<svg {NS} role="img" aria-label="Accuracy"><title>Latency</title></svg>', "label_mismatch"),
        (f'<svg {NS} role="img" aria-label="L2 GlassThorn chart"><title>x</title></svg>', "air_gap"),
    ]
    for text, kind in cases:
        assert any(i["kind"] == kind for i in audit_svg_text(text, "x.svg")["issues"]), kind


def test_xml_and_root_rules():
    row = audit_svg_text('<svg role="img"><unclosed>', "bad.svg")
    assert any(i["kind"] == "invalid_xml" for i in row["issues"])
    row = audit_svg_text('<html role="img" aria-label="x"></html>', "html.svg")
    assert any(i["kind"] == "not_svg" for i in row["issues"])


def test_paths_and_cli(tmp_path):
    (tmp_path / "good.svg").write_text(GOOD)
    (tmp_path / "bad.svg").write_text('<svg role="img"></svg>')
    rows, summary = audit_paths([str(tmp_path)])
    assert summary["files"] == 2 and summary["pass"] == 1 and summary["fail"] == 1
    r = subprocess.run([sys.executable, str(CLI), str(tmp_path), "--json"],
                       capture_output=True, text=True)
    assert r.returncode == 1 and json.loads(r.stdout)["pass"] == 1
    out = tmp_path / "report.json"
    assert main([str(tmp_path / "good.svg"), "--json", "--out", str(out)]) == 0
    assert json.loads(out.read_text())["schema"] == "l3-portfolio/svg-title-audit/v1"
    r = subprocess.run([sys.executable, str(CLI), str(tmp_path / "missing.svg")],
                       capture_output=True, text=True)
    assert r.returncode == 1 and "not found" in r.stderr
