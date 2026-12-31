"""Bounded tests for build_wheels_smoke.py (wave 438).

Offline; the two synthetic end-to-end runs (green + red) are the only
subprocess-heavy part (~30 s worst case). Convention mirrors
test_verify_suite.py: sys.path pin, import the module under test, tiny
tmp_path fixtures, never the full repo tree.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

OSS_DIR = Path(__file__).resolve().parent
if str(OSS_DIR) not in sys.path:
    sys.path.insert(0, str(OSS_DIR))

import build_wheels_smoke as bws  # noqa: E402

KNOWN_PACKAGES = {
    "agent-zombie-trace",
    "cua-ruler-bench",
    "h3-video-eval",
    "jepa-occlusion-probe",
    "judge-drift-check",
    "kv-slo-bench",
    "mcp-firewall-scan",
    "rag-injection-fuzz",
}

SYNTH_PYPROJECT = """[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "{dist}"
version = "0.1.0"
requires-python = ">=3.9"
dependencies = []

[project.scripts]
"{dist}" = "{mod}.cli:main"

[tool.setuptools.packages.find]
where = ["src"]
"""

SYNTH_CLI_WITH_VERSION = '''"""Synthetic CLI."""
from __future__ import annotations

import argparse

from . import __version__


def main() -> int:
    parser = argparse.ArgumentParser(prog="{dist}")
    parser.add_argument("--version", action="version", version=f"{dist} " + __version__)
    parser.parse_args()
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
'''

SYNTH_CLI_NO_VERSION = '''"""Synthetic CLI without --version (red-path fixture)."""
from __future__ import annotations

import argparse

from . import __version__


def main() -> int:
    parser = argparse.ArgumentParser(prog="{dist}")
    parser.parse_args()
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
'''


def _write_synth_pkg(root: Path, dist: str, *, with_version: bool = True) -> Path:
    mod = dist.replace("-", "_")
    pkg = root / dist
    src = pkg / "src" / mod
    src.mkdir(parents=True)
    (src / "__init__.py").write_text('__version__ = "0.1.0"\n', encoding="utf-8")
    cli_tpl = SYNTH_CLI_WITH_VERSION if with_version else SYNTH_CLI_NO_VERSION
    (src / "cli.py").write_text(cli_tpl.format(dist=dist), encoding="utf-8")
    (pkg / "pyproject.toml").write_text(
        SYNTH_PYPROJECT.format(dist=dist, mod=mod), encoding="utf-8"
    )
    return pkg


def _synth_result(name: str, *, green: bool) -> dict:
    return {
        "package": name,
        "package_dir": name,
        "version": "0.1.0",
        "build_backend": "setuptools.build_meta",
        "declared_dependencies": [],
        "zero_deps": True,
        "wheel": "%s-0.1.0-py3-none-any.whl" % name.replace("-", "_"),
        "wheel_bytes": 1234,
        "wheel_sha256": "0" * 64,
        "build_rc": 0,
        "install_rc": 0,
        "help_rc": 0,
        "version_rc": 0 if green else 2,
        "help_ok": True,
        "version_ok": green,
        "version_stdout": ("%s 0.1.0" % name) if green else "",
        "green": green,
        "seconds": {"build": 1.0, "venv": 1.0, "install": 1.0, "help": 0.1, "version": 0.1},
    }


def test_discovery_matches_fleet_law():
    """The 8-package fleet law: discovery pins exactly the known set."""
    names = {p.name for p in bws.discover_packages(OSS_DIR)}
    assert names == KNOWN_PACKAGES


def test_pyproject_surface_is_uniform():
    """Wheel prerequisites hold fleet-wide: setuptools backend, one console
    script named after the distribution, zero declared deps (offline law)."""
    for pkg in bws.discover_packages(OSS_DIR):
        meta = bws.read_pyproject(pkg)
        assert meta["name"], pkg.name
        assert meta["version"], pkg.name
        assert meta["build_backend"] == "setuptools.build_meta", pkg.name
        assert list(meta["scripts"]) == [meta["name"]], (pkg.name, meta["scripts"])
        assert meta["dependencies"] == [], (pkg.name, "zero-dep law")


def test_smoke_package_green_end_to_end(tmp_path):
    pkg = _write_synth_pkg(tmp_path / "fleet-green", "synth-green-tool")
    res = bws.smoke_package(
        pkg,
        wheels_dir=tmp_path / "wheels",
        venvs_dir=tmp_path / "venvs",
        timeout_s=240,
    )
    assert res["green"] is True, res
    assert res["package"] == "synth-green-tool"
    assert res["wheel"] and res["wheel"].endswith(".whl")
    assert res["wheel_bytes"] > 0
    assert len(res["wheel_sha256"]) == 64
    assert res["build_rc"] == 0 and res["install_rc"] == 0
    assert res["help_ok"] is True and res["version_ok"] is True
    assert res["zero_deps"] is True


def test_smoke_package_red_without_version_flag(tmp_path):
    """The checker has teeth: a CLI missing --version must turn RED even
    though build + install succeed (argparse exits 2 on unknown argument)."""
    pkg = _write_synth_pkg(tmp_path / "fleet-red", "synth-red-tool", with_version=False)
    res = bws.smoke_package(
        pkg,
        wheels_dir=tmp_path / "wheels",
        venvs_dir=tmp_path / "venvs",
        timeout_s=240,
    )
    assert res["build_rc"] == 0 and res["install_rc"] == 0
    assert res["help_ok"] is True
    assert res["version_rc"] == 2
    assert res["version_ok"] is False
    assert res["green"] is False


def test_report_writer_roundtrip_and_totals(tmp_path):
    green = _synth_result("synth-a", green=True)
    red = _synth_result("synth-b", green=False)
    model = bws.build_model(
        [green, red],
        root=OSS_DIR,
        timeout_s=240,
        generated_at_utc="2026-12-23T00:00:00Z",
    )
    assert model["summary"]["verdict"] == "FAILURES_PRESENT"
    json_path = tmp_path / "report.json"
    md_path = tmp_path / "report.md"
    bws.write_reports(model, json_path, md_path)
    back = json.loads(json_path.read_text(encoding="utf-8"))
    assert back["schema_version"] == bws.SCHEMA_VERSION
    assert back["generated_at_utc"] == "2026-12-23T00:00:00Z"
    assert back["summary"]["package_count"] == 2
    assert back["summary"]["green_count"] == 1
    md = md_path.read_text(encoding="utf-8")
    assert "synth-a" in md and "synth-b" in md
    assert "PASS" in md and "FAIL" in md


def test_build_model_all_green_verdict():
    model = bws.build_model(
        [_synth_result("synth-a", green=True)],
        root=OSS_DIR,
        timeout_s=240,
        generated_at_utc="2026-12-23T00:00:00Z",
    )
    assert model["summary"]["verdict"] == "ALL_GREEN"
    assert model["root"] == OSS_DIR.name  # name only — absolute paths stay gated out
