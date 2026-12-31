import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from unused_import_detector import analyze_source, main  # noqa: E402

HERE = Path(__file__).resolve().parent


def _unused(source):
    return [(b.name, b.module, b.line) for b in analyze_source(source).unused_imports]


def test_flags_plain_and_aliased_imports():
    src = "import os\nimport json as js\nfrom pathlib import Path\nprint(os.getcwd())\n"
    assert _unused(src) == [("js", "json", 2), ("Path", "pathlib", 3)]


def test_dotted_import_binds_top_package():
    assert _unused("import os.path\nprint(os.getcwd())\n") == []
    assert _unused("import os.path\n") == [("os", "os.path", 1)]


def test_from_import_alias_and_used_attribute_root():
    src = "from collections import defaultdict as dd\nfrom sys import argv\ndd()\n"
    assert _unused(src) == [("argv", "sys", 2)]


def test_future_star_and_all_reexport_not_flagged():
    src = ("from __future__ import annotations\nfrom x import *\n"
           "from pkg import helper\n__all__ = ['helper']\n")
    assert _unused(src) == []


def test_string_annotation_counts_as_use():
    src = 'from typing import TYPE_CHECKING\nfrom pkg import Widget\ndef f(x: "Widget") -> None: ...\n'
    assert _unused(src) == [("TYPE_CHECKING", "typing", 1)]


def test_syntax_error_reported():
    report = analyze_source("def broken(:\n")
    assert report.parse_error
    assert report.unused_imports == []


def test_helpers_only_with_flag(tmp_path):
    p = tmp_path / "mod.py"
    p.write_text("def used_helper():\n    return 1\ndef orphan_helper():\n    return 2\n"
                 "print(used_helper())\n")
    assert main([str(p)]) == 0  # imports only by default
    assert main([str(p), "--helpers"]) == 1
    assert main([str(p), "--helpers", "--ignore", "orphan_helper"]) == 0


def test_cli_json_and_directory_scan(tmp_path, capsys):
    (tmp_path / "a.py").write_text("import os\n")
    (tmp_path / "b.py").write_text("import sys\nprint(sys.argv)\n")
    assert main([str(tmp_path), "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    by_path = {Path(r["path"]).name: r for r in report}
    assert [u["name"] for u in by_path["a.py"]["unused_imports"]] == ["os"]
    assert by_path["b.py"]["unused_imports"] == []
    assert main([str(tmp_path), "--exclude", "a.py"]) == 0
    assert main([str(tmp_path / "missing.py")]) == 2


def test_self_clean_and_subprocess_smoke():
    # The detector itself must scan clean (no unused imports in its own source).
    assert main([str(HERE / "unused_import_detector.py")]) == 0
    r = subprocess.run([sys.executable, str(HERE / "unused_import_detector.py"),
                        str(HERE / "unused_import_detector.py")],
                       capture_output=True, text=True, check=False)
    assert r.returncode == 0 and r.stdout == ""
