import json, subprocess, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
from requirements_lint import lint, normalize, parse_line

def write(tmp_path, text):
    p = tmp_path / "requirements.txt"; p.write_text(text); return p

def test_clean_pinned(tmp_path):
    r = lint(write(tmp_path, "requests==2.32.3\nflask>=3.0,<4 ; python_version>='3.10'\n"))
    assert r["ok"] and r["entries"] == 2 and r["issues"] == []

def test_unpinned_and_duplicate_normalized(tmp_path):
    r = lint(write(tmp_path, "My_Pkg==1.0\nmy-pkg>=2.0\nrequests\n"))
    kinds = [(i["kind"], i["name"]) for i in r["issues"]]
    assert ("duplicate", "my-pkg") in kinds and ("unpinned", "requests") in kinds
    assert normalize("My_Pkg") == normalize("my-pkg")

def test_invalid_and_extras(tmp_path):
    r = lint(write(tmp_path, "pkg[extra]===1.0\nbad>>1.0\n# comment\n-r other.txt\n\n"))
    assert any(i["kind"] == "invalid" and i["name"] == "bad" for i in r["issues"])
    assert r["entries"] == 2  # comment/-r skipped

def test_parse_line_edges():
    assert parse_line("  # x") is None
    assert parse_line("--index-url https://x") is None
    assert parse_line("pkg[unclosed")["error"] == "unterminated extras"

def test_cli_json_and_exit_codes(tmp_path):
    p = write(tmp_path, "requests\n")
    out = subprocess.run([sys.executable, str(Path(__file__).parent / "requirements_lint.py"), str(p), "--json"], capture_output=True, text=True)
    assert out.returncode == 1 and json.loads(out.stdout)["issues"][0]["kind"] == "unpinned"
    missing = subprocess.run([sys.executable, str(Path(__file__).parent / "requirements_lint.py"), str(tmp_path / "nope.txt")], capture_output=True, text=True)
    assert missing.returncode == 2
