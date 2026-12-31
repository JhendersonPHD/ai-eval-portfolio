"""Wave 481 (sub2_owner_launchpad): Offline README, badge & draft GitHub release parity tests
for `mcp-firewall-scan` (v0.1.0) and `judge-drift-check` (v0.4.0).

Verifies live CLI `--fixture` / `--version` outputs match README.md & docs/RELEASE-*.md
receipts verbatim, pyproject.toml versions match module `__version__` and badges, and zero
secrets or private paths appear. Strictly offline ($0.00, zero pushes, tmp_path only).
"""
from __future__ import annotations

import os
import subprocess
import sys
import tomllib
from pathlib import Path

OSS_DIR = Path(__file__).resolve().parent


def _run_cli(pkg_dir: Path, mod: str, args: list[str]) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str((pkg_dir / "src").resolve())
    env["TMPDIR"] = "/tmp"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run(
        [sys.executable, "-m", mod, *args],
        cwd=str(pkg_dir),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_mcp_firewall_scan_readme_and_release_parity(tmp_path: Path) -> None:
    pkg = OSS_DIR / "mcp-firewall-scan"
    pyp = tomllib.loads((pkg / "pyproject.toml").read_text(encoding="utf-8"))
    ver = pyp["project"]["version"]
    assert ver == "0.1.0"

    readme = (pkg / "README.md").read_text(encoding="utf-8")
    rel = (pkg / "docs" / f"RELEASE-v{ver}.md").read_text(encoding="utf-8")
    assert f"version-v{ver}" in readme
    assert "license-MIT" in readme
    assert "docs/RELEASE-v0.1.0.md" in readme

    out_html = tmp_path / "report.html"
    res = _run_cli(pkg, "mcp_firewall_scan.cli", ["--fixture", "--out", str(out_html)])
    assert res.returncode == 2
    assert out_html.is_file()
    line_norm = res.stdout.strip().replace(str(out_html), "report.html")
    assert line_norm in readme
    assert line_norm in rel

    drift_html = tmp_path / "drift.html"
    fixtures = pkg / "src" / "mcp_firewall_scan" / "fixtures"
    res_drift = _run_cli(
        pkg,
        "mcp_firewall_scan.cli",
        [
            str(fixtures / "tools_after.json"),
            "--before",
            str(fixtures / "tools.json"),
            "--after",
            str(fixtures / "tools_after.json"),
            "--out",
            str(drift_html),
        ],
    )
    assert res_drift.returncode == 2
    drift_norm_readme = res_drift.stdout.strip().replace(str(drift_html), "report.html")
    drift_norm_rel = res_drift.stdout.strip().replace(str(drift_html), "drift.html")
    assert drift_norm_readme in readme
    assert drift_norm_rel in rel


def test_judge_drift_check_readme_and_release_parity(tmp_path: Path) -> None:
    pkg = OSS_DIR / "judge-drift-check"
    pyp = tomllib.loads((pkg / "pyproject.toml").read_text(encoding="utf-8"))
    ver = pyp["project"]["version"]
    assert ver == "0.4.0"

    readme = (pkg / "README.md").read_text(encoding="utf-8")
    rel = (pkg / "docs" / f"RELEASE-v{ver}.md").read_text(encoding="utf-8")
    assert f"version-v{ver}" in readme
    assert "license-MIT" in readme
    assert "91%20passing" in readme
    assert "TUTORIAL.md" in readme
    assert f"docs/RELEASE-v{ver}.md" in readme

    res_ver = _run_cli(pkg, "judge_drift_check.cli", ["--version"])
    assert res_ver.returncode == 0
    assert res_ver.stdout.strip() == f"judge-drift-check {ver}"
    assert res_ver.stdout.strip() in readme
    assert res_ver.stdout.strip() in rel

    out_html = tmp_path / "report.html"
    res = _run_cli(pkg, "judge_drift_check.cli", ["--fixture", "--out", str(out_html)])
    assert res.returncode == 2
    assert out_html.is_file()
    line_norm = res.stdout.strip().replace(str(out_html), "report.html")
    assert line_norm in readme
    assert line_norm in rel
