"""Wave 454: docs/LOCAL-VERIFY.md pins the verified commands.

The doc is only useful if every command it names exists and runs.
This test asserts the four site-wide commands are documented and
that the two fast ones behave as the doc claims (jsonld clean,
tokens exit 1 with real dead tokens).
"""

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DOC = REPO / "docs" / "LOCAL-VERIFY.md"

EXPECTED_COMMANDS = [
    "python3 -m pytest tests/ -q",
    "python3 tools/check_jsonld_schema_keys.py --root site",
    "python3 tools/check_anchor_fragments.py --root site",
    "python3 tools/check_heading_hierarchy.py site/index.html",
    "python3 tools/audit_html_css_tokens.py --root site",
    "python3 ops/auth/precommit_secret_gate.py --files",
]


def test_doc_names_all_verified_commands():
    text = DOC.read_text()
    for command in EXPECTED_COMMANDS:
        assert command in text, command
    assert "git commit --only" in text
    assert "git add -A" in text  # the never-do-it line


def test_documented_fast_checkers_behave_as_claimed():
    jsonld = subprocess.run(
        [sys.executable, "tools/check_jsonld_schema_keys.py", "--root", "site"],
        capture_output=True, text=True, cwd=REPO,
    )
    assert jsonld.returncode == 0, jsonld.stdout + jsonld.stderr
    assert "0 with JSON-LD key issues" in jsonld.stdout

    tokens = subprocess.run(
        [sys.executable, "tools/audit_html_css_tokens.py", "--root", "site"],
        capture_output=True, text=True, cwd=REPO,
    )
    assert tokens.returncode == 1, tokens.stdout + tokens.stderr
    assert "checked 147 page(s)" in tokens.stdout
