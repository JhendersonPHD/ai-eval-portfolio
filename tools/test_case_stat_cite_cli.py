import json
import subprocess
import sys
from pathlib import Path

from tools.case_stat_cite_cli import audit_markdown, main

CLI = Path(__file__).with_name("case_stat_cite_cli.py")
GOOD = """# Case study

Accuracy improved [@smith2026] and latency fell [@jones2026; @smith2026, p. 4].

## References

[@smith2026] Smith, A. (2026). Eval harness design. https://example.com/smith
[@jones2026] Jones, B. (2026). Latency budgets. https://example.com/jones
"""


def test_clean_document_passes():
    rows, summary = audit_markdown(GOOD)
    assert summary["pass"] == 1 and rows[0]["cited"] == ["jones2026", "smith2026"]


def test_unresolved_unused_and_empty():
    rows, _ = audit_markdown(
        "Claim [@missing2026].\n\n## References\n[@unused2026]\n")
    kinds = {i["kind"] for i in rows[0]["issues"]}
    assert {"unresolved", "unused_ref", "empty_ref"} <= kinds
    rows, _ = audit_markdown(GOOD, allow_unused=True)
    assert rows[0]["ok"]


def test_bibtex_and_duplicates():
    rows, _ = audit_markdown(
        "See [@doe2025].\n\n## Bibliography\n"
        "@article{doe2025,\n  title={X}\n}\n"
        "[@doe2025] Doe, C. (2025). X.\n")
    kinds = {i["kind"] for i in rows[0]["issues"]}
    assert "duplicate_def" in kinds and "unresolved" not in kinds


def test_fences_and_air_gap():
    rows, _ = audit_markdown(
        "```\n[@fenced2026] not a citation\n```\n\n"
        "Real claim [@real2026].\n\n## References\n"
        "[@real2026] L2 GlassThorn source.\n")
    kinds = {i["kind"] for i in rows[0]["issues"]}
    assert kinds == {"air_gap"}


def test_cli_json_out_and_stdin(tmp_path):
    src = tmp_path / "case.md"
    src.write_text(GOOD)
    r = subprocess.run([sys.executable, str(CLI), str(src), "--json"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["pass"] == 1
    out = tmp_path / "report.json"
    assert main([str(src), "--json", "--out", str(out)]) == 0
    assert json.loads(out.read_text())["schema"] == "l3-portfolio/case-stat-cite/v1"
    r = subprocess.run([sys.executable, str(CLI), "-"], input=GOOD,
                       capture_output=True, text=True)
    assert r.returncode == 0
    r = subprocess.run([sys.executable, str(CLI), str(src)], capture_output=True, text=True)
    assert r.returncode == 0 and "document: PASS" in r.stdout
