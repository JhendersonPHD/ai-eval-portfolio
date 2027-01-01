import sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
from license_header_audit import audit_header, audit_tool_folder, is_mit_license  # noqa: E402

MIT = ('MIT License\n\nCopyright (c) 2026 Jonathon Henderson\n\n'
       'Permission is hereby granted, free of charge.\n\n'
       'THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY.\n')
GOOD_PY = ('#!/usr/bin/env python3\n'
           '"""Demo gate (MIT-licensed, L3 Portfolio).\n\n'
           'Counts only.\n"""\nimport json\n')


def test_is_mit_license():
    assert is_mit_license(MIT) is True
    assert is_mit_license("Apache License 2.0\nCopyright (c) 2026 X\n") is False
    assert is_mit_license(MIT.replace("Permission is hereby granted", "Granted")) is False
    assert is_mit_license("") is False and is_mit_license(42) is False


def test_audit_header_clean_and_dirty():
    assert audit_header(GOOD_PY) == []
    kinds = [f["kind"] for f in audit_header("import json\n")]
    assert kinds == ["missing_mit"]
    kinds = [f["kind"] for f in audit_header(
        '"""Demo (MIT-licensed). TODO: fill in.\n"""\n')]
    assert kinds == ["placeholder_header"]
    kinds = [f["kind"] for f in audit_header(
        '"""Demo (MIT-licensed, L2 GlassThorn).\n"""\n')]
    assert kinds == ["air_gap_header"]
    # MIT only after line 15 does not count.
    late = "\n" * 16 + '"""MIT-licensed."""\n'
    assert [f["kind"] for f in audit_header(late)] == ["missing_mit"]
    with pytest.raises(ValueError):
        audit_header(42)


def test_audit_tool_folder_ok_and_findings():
    good = {"LICENSE": MIT, "tool.py": GOOD_PY, "README.md": "# Demo\n"}
    assert audit_tool_folder(good) == {"findings": [], "ok": True, "files": 3}
    out = audit_tool_folder({"tool.py": "import json\n"})
    assert out["ok"] is False and out["files"] == 1
    assert [(f["file"], f["kind"]) for f in out["findings"]] == [
        ("LICENSE", "missing_license"), ("tool.py", "missing_mit")]
    out = audit_tool_folder({"LICENSE": "GPL\n", "tool.py": GOOD_PY})
    assert out["findings"] == [{"file": "LICENSE", "kind": "not_mit",
                                "detail": "LICENSE is not the standard MIT text"}]
    # Nested LICENSE counts; non-Python files skip the header law.
    assert audit_tool_folder({"sub/LICENSE": MIT, "sub/tool.py": GOOD_PY,
                              "data.json": "{}"})["ok"] is True
    with pytest.raises(ValueError):
        audit_tool_folder({})
    with pytest.raises(ValueError):
        audit_tool_folder({"tool.py": 42})


def test_audit_real_oss_tools_folder(tmp_path):
    # Tiny tmp_path fixture only: copy the real LICENSE + one gate file.
    src = Path(__file__).parent / "site" / "oss-tools"
    (tmp_path / "LICENSE").write_text((src / "LICENSE").read_text())
    (tmp_path / "exact_match_gate.py").write_text(
        (src / "exact_match_gate.py").read_text())
    files = {p.name: p.read_text() for p in tmp_path.iterdir()}
    assert audit_tool_folder(files) == {"findings": [], "ok": True, "files": 2}
