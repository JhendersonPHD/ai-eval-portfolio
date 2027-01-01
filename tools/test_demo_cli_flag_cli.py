import json
import subprocess
import sys
from pathlib import Path

from tools.demo_cli_flag_cli import check_pair, defined_flags, documented_flags, main

CLI = Path(__file__).with_name("demo_cli_flag_cli.py")
CODE = '''import argparse
ap = argparse.ArgumentParser()
ap.add_argument("input")
ap.add_argument("--json", action="store_true")
ap.add_argument("--out", "-o")
ap.add_argument("--decimals", type=int, default=2)
'''
README_OK = """# Demo

```sh
python3 demo.py input.json --json --out report.json --decimals 2 -o report.json
```

Use `--json` for machine output.
"""


def test_flag_extraction():
    assert documented_flags(README_OK) == {"--json", "--out", "--decimals", "-o"}
    # Prose mentions outside fences/backticks do not count.
    assert documented_flags("Run with --verbose to debug.\n") == set()
    assert defined_flags(CODE) == {"--json", "--out", "-o", "--decimals"}


def test_matching_pair_passes():
    rec = check_pair(README_OK, CODE, "README.md", "demo.py")
    assert rec["ok"] and rec["issues"] == []
    assert "--help" not in rec["documented"] and "-h" not in rec["defined"]


def test_doc_only_and_code_only():
    readme = README_OK.replace("--decimals 2", "--strict")
    rec = check_pair(readme, CODE)
    assert {i["kind"] for i in rec["issues"]} == {"doc_only", "code_only"}
    assert {i["flag"] for i in rec["issues"] if i["kind"] == "doc_only"} == {"--strict"}
    assert {i["flag"] for i in rec["issues"] if i["kind"] == "code_only"} == {"--decimals"}
    rec = check_pair("# Demo\n\n```sh\npython3 demo.py --json --out x --decimals 2\n```\n", CODE)
    assert any(i["kind"] == "code_only" and i["flag"] == "-o" for i in rec["issues"])


def test_cli_positional_and_repeatable(tmp_path):
    readme, code = tmp_path / "README.md", tmp_path / "demo.py"
    readme.write_text(README_OK)
    code.write_text(CODE)
    r = subprocess.run([sys.executable, str(CLI), str(readme), str(code), "--json"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["pass"] == 1
    out = tmp_path / "report.json"
    assert main(["--readme", str(readme), "--code", str(code), "--json",
                 "--out", str(out)]) == 0
    assert json.loads(out.read_text())["results"][0]["ok"] is True
    assert main([str(readme)]) == 2
    assert main(["--readme", str(readme)]) == 2
    assert main([str(tmp_path / "missing.md"), str(code)]) == 2
    r = subprocess.run([sys.executable, str(CLI), str(readme), str(code)],
                       capture_output=True, text=True)
    assert r.returncode == 0 and "PASS" in r.stdout
