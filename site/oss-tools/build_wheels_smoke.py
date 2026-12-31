#!/usr/bin/env python3
"""Wave 438 wheel-build smoke: build one wheel per OSS tool, install it into
an isolated venv (fully offline), and verify the console-script ``--help`` /
``--version`` exit codes.

Single-convention law: the root scan and per-package shape mirror
``audit_oss_tools_readiness.py`` (the module the other audit tools reuse) —
a subpackage directory with a PEP 621 ``pyproject.toml`` and ``src/``
layout, discovered via sorted ``iterdir`` over real non-symlink children.

Offline by design:
  - ``python -m build --wheel --no-isolation`` (setuptools/wheel already
    installed fleet-wide; no PyPI round-trip for the build environment),
  - ``pip install --no-index --no-deps <wheel>`` inside a fresh venv
    (every package declares ``dependencies = []`` — a first non-empty dep
    list turns that package RED here until an index or wheel cache exists).

Outputs (aotr leak-gated + atomic writes, verify_suite convention):
  runs/build-wheels-smoke/report.json
  runs/build-wheels-smoke/report.md

Exit codes: 0 = all green, 1 = any failure, 2 = usage error.

Usage:
  python3 build_wheels_smoke.py                       # all discovered packages
  python3 build_wheels_smoke.py --packages kv-slo-bench,mcp-firewall-scan
  python3 build_wheels_smoke.py --timeout 120 --keep-tmp
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import tomllib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional, Sequence

OSS_DIR = Path(__file__).resolve().parent
if str(OSS_DIR) not in sys.path:
    sys.path.insert(0, str(OSS_DIR))

import audit_oss_tools_readiness as aotr  # noqa: E402  (single-convention reuse)

SCHEMA_VERSION = "build-wheels-smoke.v1"
DEFAULT_JSON_OUT = "runs/build-wheels-smoke/report.json"
DEFAULT_MD_OUT = "runs/build-wheels-smoke/report.md"
SCRIPT_TIMEOUT_S = 60  # --help / --version must be instant


def discover_packages(root: Path = OSS_DIR) -> list[Path]:
    """Buildable package dirs directly under ``root``, sorted.

    Mirrors the audit_oss_tools_readiness root scan (real dir root, sorted
    non-symlink non-dot children) plus the wheel-build requirement: a PEP
    621 ``pyproject.toml`` must exist.
    """
    st = root.lstat()
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode):
        raise ValueError("Root must be a real non-symlink directory: %s" % root)
    return sorted(
        p
        for p in root.iterdir()
        if p.is_dir()
        and not p.is_symlink()
        and not p.name.startswith(".")
        and (p / "pyproject.toml").is_file()
    )


def read_pyproject(pkg_dir: Path) -> dict[str, Any]:
    """PEP 621 surface this smoke depends on: name, version, console
    scripts, declared dependencies, build backend."""
    data = tomllib.loads((pkg_dir / "pyproject.toml").read_text(encoding="utf-8"))
    project = data.get("project", {})
    build_system = data.get("build-system", {})
    return {
        "name": str(project.get("name", "")),
        "version": str(project.get("version", "")),
        "scripts": dict(project.get("scripts", {})),
        "dependencies": list(project.get("dependencies", [])),
        "build_backend": str(build_system.get("build-backend", "")),
    }


def _run(cmd: Sequence[str], *, timeout_s: int) -> tuple[int, str, str]:
    """Subprocess with capture; TimeoutExpired/OSError -> rc -1. Never raises."""
    try:
        proc = subprocess.run(
            [str(c) for c in cmd],
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
    except subprocess.TimeoutExpired:
        return -1, "", "timeout after %ss" % timeout_s
    except OSError as exc:
        return -1, "", str(exc)
    return proc.returncode, proc.stdout, proc.stderr


def smoke_package(
    pkg_dir: Path,
    *,
    wheels_dir: Path,
    venvs_dir: Path,
    timeout_s: int = 240,
) -> dict[str, Any]:
    """build -> venv -> offline install -> --help/--version for one package.

    Returns a result dict; never raises (every failure lands in an rc field
    plus an ``error_tail`` excerpt).
    """
    meta = read_pyproject(pkg_dir)
    name = meta["name"] or pkg_dir.name
    result: dict[str, Any] = {
        "package": name,
        "package_dir": pkg_dir.name,
        "version": meta["version"],
        "build_backend": meta["build_backend"],
        "declared_dependencies": meta["dependencies"],
        "zero_deps": meta["dependencies"] == [],
        "wheel": None,
        "wheel_bytes": 0,
        "wheel_sha256": "",
        "build_rc": None,
        "install_rc": None,
        "help_rc": None,
        "version_rc": None,
        "help_ok": False,
        "version_ok": False,
        "version_stdout": "",
        "green": False,
        "seconds": {},
    }

    pkg_wheels = wheels_dir / pkg_dir.name
    pkg_venv = venvs_dir / pkg_dir.name
    pkg_wheels.mkdir(parents=True, exist_ok=True)

    t = time.monotonic()
    rc, out, err = _run(
        [sys.executable, "-m", "build", "--wheel", "--no-isolation",
         "--outdir", str(pkg_wheels), str(pkg_dir)],
        timeout_s=timeout_s,
    )
    result["build_rc"] = rc
    result["seconds"]["build"] = round(time.monotonic() - t, 2)
    if rc != 0:
        result["error_tail"] = (err or out).strip()[-400:]
        return result

    wheels = sorted(pkg_wheels.glob("*.whl"))
    if len(wheels) != 1:
        result["error_tail"] = "expected exactly 1 wheel, got %d" % len(wheels)
        return result
    wheel = wheels[0]
    result["wheel"] = wheel.name
    result["wheel_bytes"] = wheel.stat().st_size
    result["wheel_sha256"] = hashlib.sha256(wheel.read_bytes()).hexdigest()

    t = time.monotonic()
    rc, out, err = _run([sys.executable, "-m", "venv", str(pkg_venv)], timeout_s=timeout_s)
    result["seconds"]["venv"] = round(time.monotonic() - t, 2)
    if rc != 0:
        result["error_tail"] = (err or out).strip()[-400:]
        return result

    venv_py = pkg_venv / "bin" / "python"
    t = time.monotonic()
    rc, out, err = _run(
        [str(venv_py), "-m", "pip", "install", "--no-index", "--no-deps", str(wheel)],
        timeout_s=timeout_s,
    )
    result["install_rc"] = rc
    result["seconds"]["install"] = round(time.monotonic() - t, 2)
    if rc != 0:
        result["error_tail"] = (err or out).strip()[-400:]
        return result

    scripts = meta["scripts"]
    if not scripts:
        result["error_tail"] = "no [project.scripts] console entry"
        return result
    console = next(iter(scripts))  # fleet law: exactly one script per package
    console_path = pkg_venv / "bin" / console

    t = time.monotonic()
    rc, out, err = _run([str(console_path), "--help"], timeout_s=SCRIPT_TIMEOUT_S)
    result["help_rc"] = rc
    result["help_ok"] = rc == 0 and bool(out.strip())
    result["seconds"]["help"] = round(time.monotonic() - t, 2)

    t = time.monotonic()
    rc, out, err = _run([str(console_path), "--version"], timeout_s=SCRIPT_TIMEOUT_S)
    result["version_rc"] = rc
    result["version_stdout"] = out.strip()[:200]
    result["version_ok"] = rc == 0 and bool(out.strip())
    result["seconds"]["version"] = round(time.monotonic() - t, 2)

    result["green"] = bool(
        result["build_rc"] == 0
        and result["install_rc"] == 0
        and result["help_ok"]
        and result["version_ok"]
        and result["zero_deps"]
    )
    return result


def _cell(rc: Any, ok: Optional[bool] = None) -> str:
    if ok is None:
        return "PASS" if rc == 0 else "**rc=%s**" % rc
    return "PASS" if ok else "**FAIL(rc=%s)**" % rc


def build_model(
    results: list[dict[str, Any]],
    *,
    root: Path | str,
    timeout_s: int,
    generated_at_utc: Optional[str] = None,
) -> dict[str, Any]:
    """Assemble the report model (pure; no writes). ``root`` is stored as its
    directory NAME — absolute paths stay out of the leak-gated outputs."""
    ts = generated_at_utc or datetime.now(timezone.utc).replace(microsecond=0).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    green = sum(1 for r in results if r["green"])
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at_utc": ts,
        "root": Path(root).name,
        "timeout_s": timeout_s,
        "packages": results,
        "summary": {
            "package_count": len(results),
            "green_count": green,
            "wheels_built": sum(1 for r in results if r["build_rc"] == 0 and r["wheel"]),
            "installed": sum(1 for r in results if r["install_rc"] == 0),
            "help_ok": sum(1 for r in results if r["help_ok"]),
            "version_ok": sum(1 for r in results if r["version_ok"]),
            "zero_dep_packages": sum(1 for r in results if r["zero_deps"]),
            "verdict": "ALL_GREEN" if results and green == len(results) else "FAILURES_PRESENT",
        },
    }


def render_report_md(model: dict[str, Any]) -> str:
    summary = model["summary"]
    lines = [
        "# Work2027 L3 Portfolio — OSS Tools Wheel-Build Smoke",
        "",
        "- schema: `%s`" % model["schema_version"],
        "- generated: %s" % model["generated_at_utc"],
        "- root: `%s`" % model["root"],
        "- per-subprocess timeout: %ss (console scripts capped at %ss)"
        % (model["timeout_s"], SCRIPT_TIMEOUT_S),
        "- offline law: `build --no-isolation` + `pip install --no-index --no-deps`",
        "",
        "| Package | Version | Wheel | Bytes | sha256[:12] | build | install | --help | --version | deps |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for p in model["packages"]:
        lines.append(
            "| `{package}` | {version} | `{wheel}` | {whb} | `{sha}` | {build} | {install} | {help} | {version_cell} | {deps} |".format(
                package=p["package"],
                version=p["version"],
                wheel=p["wheel"] or "—",
                whb=p["wheel_bytes"],
                sha=(p["wheel_sha256"][:12] or "—"),
                build=_cell(p["build_rc"]),
                install=_cell(p["install_rc"]),
                help=_cell(p["help_rc"], p["help_ok"]),
                version_cell=_cell(p["version_rc"], p["version_ok"]),
                deps="0" if p["zero_deps"] else str(len(p["declared_dependencies"])),
            )
        )
    lines += [
        "",
        "## Totals",
        "",
        "- packages: %d — green: %d" % (summary["package_count"], summary["green_count"]),
        "- wheels built: %d / installs ok: %d / --help ok: %d / --version ok: %d / zero-dep: %d"
        % (
            summary["wheels_built"],
            summary["installed"],
            summary["help_ok"],
            summary["version_ok"],
            summary["zero_dep_packages"],
        ),
        "",
        "Verdict: **%s**" % summary["verdict"],
        "",
    ]
    return aotr._assert_leak_free("\n".join(lines))


def write_reports(model: dict[str, Any], json_path: Path, md_path: Path) -> None:
    """Leak-gated atomic JSON + MD writes (aotr helpers)."""
    json_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    aotr._write_atomic(json_path, aotr._assert_leak_free(
        json.dumps(model, indent=2, allow_nan=False) + "\n"))
    aotr._write_atomic(md_path, render_report_md(model))


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="build_wheels_smoke.py",
        description=(
            "Build one wheel per OSS tool, install each into an isolated venv "
            "offline, verify console-script --help/--version exit codes."
        ),
    )
    parser.add_argument("--root", type=Path, default=OSS_DIR,
                        help="oss-tools root (default: this script's directory)")
    parser.add_argument("--packages", default="",
                        help="comma-separated subset of package dir names (default: all discovered)")
    parser.add_argument("--timeout", type=int, default=240,
                        help="per-subprocess timeout seconds for build/venv/install (default 240)")
    parser.add_argument("--json-out", default=DEFAULT_JSON_OUT,
                        help="report JSON path (default runs/build-wheels-smoke/report.json)")
    parser.add_argument("--md-out", default=DEFAULT_MD_OUT,
                        help="report Markdown path (default runs/build-wheels-smoke/report.md)")
    parser.add_argument("--keep-tmp", action="store_true",
                        help="keep the temp wheels/venv tree and print its path")
    parser.add_argument("--version", action="version", version="build_wheels_smoke.py wave 438")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_arg_parser().parse_args(argv)
    root: Path = args.root
    if not root.is_dir():
        print("build_wheels_smoke: root is not a directory: %s" % root, file=sys.stderr)
        return 2

    discovered = discover_packages(root)
    if args.packages.strip():
        want = [w.strip() for w in args.packages.split(",") if w.strip()]
        by_name = {p.name: p for p in discovered}
        missing = [w for w in want if w not in by_name]
        if missing:
            print("build_wheels_smoke: unknown package(s): %s" % ", ".join(missing), file=sys.stderr)
            return 2
        targets = [by_name[w] for w in want]
    else:
        targets = discovered
    if not targets:
        print("build_wheels_smoke: no packages discovered under %s" % root, file=sys.stderr)
        return 2

    tmp_root = Path(tempfile.mkdtemp(prefix="bws-"))
    wheels_dir = tmp_root / "wheels"
    venvs_dir = tmp_root / "venvs"
    results: list[dict[str, Any]] = []
    for pkg in targets:
        sys.stderr.write("bws: smoke %s ...\n" % pkg.name)
        res = smoke_package(pkg, wheels_dir=wheels_dir, venvs_dir=venvs_dir, timeout_s=args.timeout)
        results.append(res)
        total = round(sum(res["seconds"].values()), 1)
        sys.stderr.write(
            "bws: %s %s (%ss)\n" % (res["package"], "GREEN" if res["green"] else "RED", total)
        )
    if args.keep_tmp:
        sys.stderr.write("bws: kept tmp tree at %s\n" % tmp_root)
    else:
        shutil.rmtree(tmp_root, ignore_errors=True)

    model = build_model(results, root=root, timeout_s=args.timeout)
    rc = 0 if model["summary"]["verdict"] == "ALL_GREEN" else 1
    write_reports(model, Path(args.json_out), Path(args.md_out))
    summary = model["summary"]
    print(
        "build_wheels_smoke: %d/%d green -> %s , %s (rc=%d)"
        % (summary["green_count"], summary["package_count"], args.json_out, args.md_out, rc)
    )
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
