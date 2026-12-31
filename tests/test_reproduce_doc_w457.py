"""Wave 457: docs/REPRODUCE.md pins the verified rerun commands.

The doc's headline claim is run live: run_all_benchmarks.py --summary
must print the exact SUMMARY line the doc quotes.
"""

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DOC = REPO / "docs" / "REPRODUCE.md"

EXPECTED_COMMANDS = [
    "python3 run_all_benchmarks.py --summary",
    "python3 -m pytest tests/ -q",
    "python3 -m pytest matcher-bench/tests -q",
    "python3 tools/check_jsonld_schema_keys.py --root site",
    "python3 tools/check_relative_path_depth.py --root site",
    "python3 tools/asset_manifest.py --root site --check /tmp/manifest.json",
]


def test_doc_names_all_verified_commands():
    text = DOC.read_text()
    for command in EXPECTED_COMMANDS:
        assert command in text, command
    assert "SUMMARY: 5 not-reproducible · 14 reproduced" in text


def test_headline_command_matches_doc():
    result = subprocess.run(
        [sys.executable, "run_all_benchmarks.py", "--summary"],
        capture_output=True, text=True, cwd=REPO, timeout=120,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "SUMMARY: 5 not-reproducible · 14 reproduced" in result.stdout
