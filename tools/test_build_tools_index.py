import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from build_tools_index import build_index, catalog_entry, main  # noqa: E402


@pytest.fixture
def tools_dir(tmp_path):
    d = tmp_path / "tools"
    d.mkdir()
    (d / "good_tool.py").write_text(
        '#!/usr/bin/env python3\n"""Good tool summary.\n\nLonger description here.\n"""\n'
        'if __name__ == "__main__":\n    pass\n')
    (d / "bare.py").write_text("x = 1\n")
    (d / "broken.py").write_text('"""Broken.\n')
    (d / "test_good_tool.py").write_text('"""Test module."""\n')
    return d


def test_catalog_entry_docstring_and_main(tools_dir):
    entry = catalog_entry(tools_dir / "good_tool.py", tools_dir.parent)
    assert entry["name"] == "good_tool"
    assert entry["summary"] == "Good tool summary."
    assert entry["description"] == "Longer description here."
    assert entry["has_main"] is True
    assert entry["size_bytes"] > 0


def test_build_index_sorted_excludes_tests_and_handles_errors(tools_dir):
    entries = build_index(tools_dir)
    assert [e["name"] for e in entries] == ["bare", "broken", "good_tool"]
    assert entries[0]["summary"] == "" and entries[0]["has_main"] is False
    assert entries[1]["error"].startswith("SyntaxError")
    with_tests = build_index(tools_dir, include_tests=True)
    assert "test_good_tool" in [e["name"] for e in with_tests]


def test_main_require_docstring_and_output(tools_dir, tmp_path, capsys):
    out = tmp_path / "index.json"
    assert main(["--tools-dir", str(tools_dir), "--output", str(out),
                "--require-docstring"]) == 1
    entries = json.loads(out.read_text())
    assert entries[0]["path"] == "tools/bare.py"
    assert main(["--tools-dir", str(tools_dir)]) == 0
    assert json.loads(capsys.readouterr().out)[0]["name"] == "bare"
    assert main(["--tools-dir", str(tmp_path / "nope")]) == 2
