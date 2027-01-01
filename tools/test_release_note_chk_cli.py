import json
import subprocess
import sys
from pathlib import Path

from tools.release_note_chk_cli import InputError, audit_json, audit_markdown, audit_text, main

CLI = Path(__file__).with_name("release_note_chk_cli.py")
GOOD_JSON = {"releases": [
    {"version": "1.2.0", "date": "2027-01-01", "title": "SVG audits",
     "changes": [{"type": "Added", "text": "svg_title_audit_cli.py"}],
     "links": ["https://example.com/releases/1.2.0", "docs/release-1.2.0.md"]},
    {"version": "1.1.0", "date": "2026-12-01", "changes": ["Fix badge contrast."],
     "links": ["reports/1.1.0.json"]},
]}
GOOD_MD = """# Changelog

## [1.2.0] - 2027-01-01
### Added
- svg_title_audit_cli.py ([notes](docs/release-1.2.0.md))

## [1.1.0] - 2026-12-01
- Fix badge contrast. See https://example.com/1.1.0
"""


def test_json_clean_and_defects():
    rows, = [audit_json(GOOD_JSON)]
    assert all(r["ok"] for r in rows)
    rows = audit_json({"releases": [
        {"version": "1.x", "date": "2027-02-30", "changes": [], "links": ["nowhere"]},
        {"version": "1.2.0", "date": "2027-01-01", "changes": ["x"],
         "links": ["https://example.com"]},
        {"version": "1.2.0", "date": "2027-01-02", "changes": ["y"],
         "links": ["https://example.com"]}]})
    kinds = [i["kind"] for r in rows for i in r["issues"]]
    assert {"bad_version", "bad_date", "empty_changes", "bad_link",
            "duplicate_version", "date_order"} <= set(kinds)
    rows = audit_json([{"version": "Unreleased", "changes": ["wip"],
                        "links": ["docs/wip.md"]}])
    assert rows[0]["ok"]


def test_markdown_clean_and_defects():
    assert all(r["ok"] for r in audit_markdown(GOOD_MD))
    rows = audit_markdown("## 1.0.0\n- No date, no links.\n")
    kinds = {i["kind"] for i in rows[0]["issues"]}
    assert {"missing_date", "missing_links"} <= kinds
    rows = audit_markdown("## [1.0.0] - 2027-01-01\n- L2 GlassThorn mention.\n")
    assert any(i["kind"] == "air_gap" for i in rows[0]["issues"])
    try:
        audit_markdown("# No sections here\n")
        raise AssertionError("expected InputError")
    except InputError:
        pass


def test_audit_text_dispatch():
    assert audit_text(json.dumps(GOOD_JSON), "x.json")[0]["ok"]
    assert audit_text(GOOD_MD, "CHANGELOG.md")[0]["ok"]
    try:
        audit_text("{not json", "x.json")
        raise AssertionError("expected InputError")
    except InputError:
        pass


def test_cli_json_out_and_stdin(tmp_path):
    src = tmp_path / "CHANGELOG.md"
    src.write_text(GOOD_MD)
    r = subprocess.run([sys.executable, str(CLI), str(src), "--json"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["pass"] == 2
    out = tmp_path / "report.json"
    assert main([str(src), "--json", "--out", str(out)]) == 0
    assert json.loads(out.read_text())["schema"] == "l3-portfolio/release-note-chk/v1"
    r = subprocess.run([sys.executable, str(CLI), "-"], input=GOOD_MD,
                       capture_output=True, text=True)
    assert r.returncode == 0
    r = subprocess.run([sys.executable, str(CLI), str(src)], capture_output=True, text=True)
    assert r.returncode == 0 and "1.2.0: PASS" in r.stdout
