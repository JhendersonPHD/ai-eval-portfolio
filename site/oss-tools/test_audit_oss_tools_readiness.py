"""Wave 479 (sub2_owner_launchpad): Offline unit & CLI tests for
`l3-portfolio/oss-tools/audit_oss_tools_readiness.py`.

Strictly offline ($0.00, zero network sockets, zero restarts, zero writes outside
pytest `tmp_path`).
"""
from __future__ import annotations

import ast
import json
import os
import socket
import sys
from pathlib import Path

import pytest

OSS_DIR = Path(__file__).resolve().parent
if str(OSS_DIR) not in sys.path:
    sys.path.insert(0, str(OSS_DIR))

import audit_oss_tools_readiness as aotr  # noqa: E402


@pytest.fixture(autouse=True)
def _block_network_sockets(monkeypatch: pytest.MonkeyPatch) -> None:
    def _deny(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("Offline OSS tools readiness auditor tests must never open network sockets")

    monkeypatch.setattr(socket, "create_connection", _deny)


def _scaffold_pkg(
    root: Path,
    name: str,
    *,
    with_tutorial: bool = True,
    with_h3: bool = True,
    with_test: bool = True,
    extra_doc_text: str = "",
) -> Path:
    pkg = root / name
    mod = name.replace("-", "_")
    (pkg / "src" / mod).mkdir(parents=True)
    (pkg / "src" / mod / "__init__.py").write_text("VALUE = 42\n", encoding="utf-8")
    (pkg / "pyproject.toml").write_text(
        f"""[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "{name}"
version = "0.1.0"
description = "Synthetic test package {name}"
readme = "README.md"
license = {{text = "MIT"}}
requires-python = ">=3.9"

[project.scripts]
{name} = "{mod}:VALUE"
""",
        encoding="utf-8",
    )
    (pkg / "LICENSE").write_text(
        "MIT License\n\nPermission is hereby granted, free of charge, to any person obtaining a copy...\n",
        encoding="utf-8",
    )
    (pkg / "README.md").write_text(f"# {name}\n\n```bash\n{name} --help\n```\n{extra_doc_text}\n", encoding="utf-8")
    if with_tutorial or with_h3:
        (pkg / "docs").mkdir(exist_ok=True)
    if with_tutorial:
        (pkg / "docs" / "TUTORIAL.md").write_text("# Tutorial\nStep 1.\n", encoding="utf-8")
    if with_h3:
        (pkg / "docs" / "H3_CLIP_STORYBOARD.md").write_text("# H3 Storyboard\nShot 1.\n", encoding="utf-8")
    if with_test:
        (pkg / "tests").mkdir(exist_ok=True)
        (pkg / "tests" / f"test_{mod}.py").write_text(
            f"import {mod}\ndef test_value():\n    assert {mod}.VALUE == 42\n",
            encoding="utf-8",
        )
    return pkg


def test_pure_stdlib_imports_only() -> None:
    """Verify the auditor imports strictly from Python's standard library."""
    src = (OSS_DIR / "audit_oss_tools_readiness.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    stdlib = sys.stdlib_module_names
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    non_stdlib = sorted(mod for mod in imported if mod not in stdlib)
    assert non_stdlib == []


def test_audit_classifies_ready_docs_gap_in_progress_and_blocked_hygiene(tmp_path: Path) -> None:
    """Distinguishes LAUNCH READY, CODE READY (docs/H3 gap), SCAFFOLD IN PROGRESS,
    and BLOCKED (L2/NSFW or secret leak) packages accurately."""
    _scaffold_pkg(tmp_path, "pkg-ready", with_tutorial=True, with_h3=True, with_test=True, extra_doc_text="Strictly SFW: zero L2/concept/NSFW LoRAs.")
    _scaffold_pkg(tmp_path, "pkg-docs-gap", with_tutorial=False, with_h3=False, with_test=True)
    _scaffold_pkg(tmp_path, "pkg-wip", with_tutorial=False, with_h3=False, with_test=False)
    _scaffold_pkg(tmp_path, "pkg-boundary-leak", extra_doc_text="Accidental gla\u0073sthorn ref and HM\u004eSFW-AIO token")

    model = aotr.audit_oss_tools_root(tmp_path, run_pytest=False, generated_at_utc="2026-12-23T12:30:00Z")
    by_name = {p["package"]: p for p in model["packages"]}
    assert by_name["pkg-ready"]["verdict"] == "launch_ready"
    assert len(by_name["pkg-ready"]["hygiene"]["policy_boilerplate_advisories"]) == 1
    assert by_name["pkg-docs-gap"]["verdict"] == "code_ready_docs_gap"
    assert by_name["pkg-wip"]["verdict"] == "scaffold_in_progress"
    assert by_name["pkg-boundary-leak"]["verdict"] == "blocked_hygiene"
    assert len(by_name["pkg-boundary-leak"]["hygiene"]["l2_nsfw_hits"]) == 1

    md = aotr.render_launch_readiness_markdown(model)
    assert aotr.detect_output_leaks(md) == []
    assert "## Launch-Readiness Matrix" in md
    assert "## Real `pytest` Execution Receipts" in md
    assert "pkg-ready" in md and "pkg-boundary-leak" in md


def test_real_pytest_execution_and_cli_exit_codes_and_symlink_guards(tmp_path: Path) -> None:
    """Runs real pytest on a synthetic tmp_path package, verifies CLI JSON/MD outputs,
    --fail-on-blocked (0/1), --strict-exit (2), and fail-closed symlink guards."""
    _scaffold_pkg(tmp_path, "alpha-tool", with_tutorial=True, with_h3=True, with_test=True)

    out_json = tmp_path / "audit.json"
    assert (
        aotr.main(
            [
                "--root",
                str(tmp_path),
                "--format",
                "json",
                "--output",
                str(out_json),
                "--fail-on-blocked",
                "--strict-exit",
            ]
        )
        == 0
    )
    parsed = json.loads(out_json.read_text(encoding="utf-8"))
    assert parsed["summary"]["launch_ready_count"] == 1
    assert parsed["summary"]["total_pytest_passed"] == 1
    assert parsed["packages"][0]["pytest"]["ok"] is True

    # Empty root triggers --strict-exit code 2
    empty_dir = tmp_path / "empty_root"
    empty_dir.mkdir()
    out_md = tmp_path / "empty.md"
    assert aotr.main(["--root", str(empty_dir), "--skip-pytest", "--output", str(out_md), "--strict-exit"]) == 2

    # Blocked package triggers --fail-on-blocked code 1
    canary_ghp = "ghp_" + "1234567890abcdef1234567890abcdef1234"
    _scaffold_pkg(tmp_path, "beta-secret", extra_doc_text=canary_ghp)
    assert aotr.main(["--root", str(tmp_path), "--skip-pytest", "--output", str(out_md), "--fail-on-blocked"]) == 1

    # Symlink output refusal
    sym_out = tmp_path / "sym.md"
    os.symlink(out_md, sym_out)
    with pytest.raises(ValueError, match="symlink"):
        aotr._write_atomic(sym_out, "blocked")
