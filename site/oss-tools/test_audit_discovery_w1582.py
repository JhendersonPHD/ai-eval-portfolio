"""W1582: audit discovery counts only package-like dirs (pyproject or tests/).

Regression: l3-portfolio/oss-tools/runs/ (receipts only) was audited as a
blocked_hygiene package, making 9 real packages read as 8/9 launch-ready.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_oss_tools_readiness as aotr  # noqa: E402

PYPROJECT = """\
[project]
name = "demo-pkg"
version = "0.1.0"
description = "demo"
readme = "README.md"
license = { text = "MIT" }
requires-python = ">=3.9"
"""


def _make(root: Path, name: str, *, pyproject: bool, tests: bool) -> Path:
    pkg = root / name
    pkg.mkdir(parents=True)
    if pyproject:
        (pkg / "pyproject.toml").write_text(PYPROJECT)
    if tests:
        (pkg / "tests").mkdir()
        (pkg / "tests" / "test_demo.py").write_text("def test_ok():\n    assert True\n")
    (pkg / "README.md").write_text("# demo\n")
    return pkg


def test_output_dirs_without_pyproject_or_tests_are_skipped(tmp_path):
    _make(tmp_path, "demo-pkg", pyproject=True, tests=True)
    _make(tmp_path, "runs", pyproject=False, tests=False)
    _make(tmp_path, "receipts-only", pyproject=False, tests=False)
    _make(tmp_path, "tests-only-pkg", pyproject=False, tests=True)
    model = aotr.audit_oss_tools_root(tmp_path, run_pytest=False)
    names = [p["package"] for p in model["packages"]]
    assert names == ["demo-pkg", "tests-only-pkg"]
    assert model["summary"]["package_count"] == 2


def test_real_oss_tools_root_excludes_runs():
    root = Path(__file__).resolve().parents[3] / "oss-tools"
    if not root.is_dir():
        return
    model = aotr.audit_oss_tools_root(root, run_pytest=False)
    names = [p["package"] for p in model["packages"]]
    assert "runs" not in names
    assert model["summary"]["package_count"] == 8
    assert all(p["license"]["is_mit"] for p in model["packages"])
    assert all(p["pyproject"]["pep621_ok"] for p in model["packages"])
    assert model["summary"]["total_secret_hits"] == 0
    assert model["summary"]["total_private_path_hits"] == 0
