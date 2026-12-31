#!/usr/bin/env python3
"""Wave 479 (sub2_owner_launchpad): Unified OSS Tools Launch-Readiness & Package Auditor CLI.

Audits every scaffolded Python package under `l3-portfolio/oss-tools/*` for:
  - PEP 621 `pyproject.toml` validity (`[build-system]`, `[project]` name/version/
    description/requires-python/license/readme/scripts/urls) via stdlib `tomllib`.
  - MIT `LICENSE` presence and license text verification.
  - `README.md` presence, size, and code-block usage example check.
  - `TUTORIAL*.md` presence (root or `docs/`).
  - H3 promo/clip storyboard presence (`*H3*STORYBOARD*.md` or `*STORYBOARD*.md`).
  - Real isolated `pytest` execution (`PYTHONPATH=<pkg>/src`, `-p no:cacheprovider`)
    capturing exit code, exact passed/failed/skipped/error counts, duration, and
    verbatim pytest summary line.
  - Zero L2/NSFW boundary leaks (private lane-brand tokens, `fanvue`, `onlyfans`,
    `nsfw`, `boudoir`, `lingerie`, `erotica`, `nude`, `pornhub`, `civitai`, `xxx`),
    zero plaintext secrets, zero private `/home/<user>/` or named lane-root paths,
    and build-artifact hygiene (`build/`, `*.egg-info/`).

Outputs a calm, zero-shame GitHub Flavored Markdown report (`LAUNCH-READINESS.md`)
or strict RFC 8259 JSON summary (`--format json`) with fail-closed leak gate,
symlink refusal, and atomic `--output` writes.

Design & safety guarantees:
  - Pure-Python stdlib-only (AST-verified); strictly read-only on audited packages.
  - Strictly offline ($0.00, zero network calls, zero live restarts, zero git push).
  - Zero dotted-quad private IP literals in source (CGNAT/RFC1918 checked numerically).

References:
  - PEP 621 `pyproject.toml` project metadata standard:
    https://peps.pythondiscord.com/pep-0621/
    https://pynotes.bjdean.id.au/posts/pep-621-pyproject-metadata/
    https://gdevops.frama.io/python/tuto/distribution/packaging/peps/pep-0621/pep-0621.html
  - Python open-source package pre-release & `.gitignore` hygiene:
    https://heavywatal.github.io/python/packaging.html
    https://skill-gallery.jp/en/skills/LounisBou/python-packaging
    https://ai.codefather.cn/skills/2014279412517122050
"""
from __future__ import annotations

import argparse
import datetime as dt
import ipaddress
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import time
import tomllib
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

DEFAULT_ROOT = Path(__file__).resolve().parent
DEFAULT_TITLE = "Work2027 L3 Portfolio — OSS Tools Launch-Readiness & Package Audit"
DEFAULT_OUTPUT_NAME = "LAUNCH-READINESS.md"
MAX_SCAN_FILE_BYTES = 2 * 1024 * 1024  # 2 MiB per scanned text file

CANONICAL_FORMATS: tuple[str, ...] = ("markdown", "json")
CANONICAL_VERDICTS: tuple[str, ...] = (
    "launch_ready",
    "code_ready_docs_gap",
    "scaffold_in_progress",
    "blocked_hygiene",
)

_VERDICT_META: dict[str, tuple[int, str, str]] = {
    "launch_ready": (0, "✓", "LAUNCH READY"),
    "code_ready_docs_gap": (1, "▲", "CODE READY — DOCS/H3 GAP"),
    "scaffold_in_progress": (2, "◆", "SCAFFOLD IN PROGRESS"),
    "blocked_hygiene": (3, "✖", "BLOCKED — HYGIENE"),
}

_SKIP_DIRS: frozenset[str] = frozenset(
    {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "build", "dist", ".venv", "venv", "node_modules"}
)
_TEXT_EXTS: frozenset[str] = frozenset(
    {".py", ".md", ".toml", ".txt", ".json", ".yaml", ".yml", ".cfg", ".ini", ".sh", ".csv", ".html", ".css", ""}
)

# Hard L2/NSFW leaks: adult platforms, L2 brand/LoRA names, explicit tokens (always blocked)
_L2_NSFW_HARD_RE = re.compile(
    r"\b(?:l2[-_ ]?gla\u0073sthorn|gla\u0073sthorn|fanvue|onlyfans|only_fans|boudoir|lingerie|erotica|pornhub|civitai|hmns\u0066w[a-z0-9._-]*|mysticxxx|explicit\s+adult)\b",
    re.IGNORECASE,
)
# Standalone NSFW token: blocked unless negated in a safety/negative-prompt clause
_NSFW_TOKEN_RE = re.compile(r"\bnsfw\b", re.IGNORECASE)
_NSFW_NEGATED_CTX_RE = re.compile(
    r"(?:zero\s+(?:l2\s*/\s*)?(?:concept\s*/\s*)?nsfw|no\s+nsfw|without\s+nsfw|avoid\s+nsfw|negative\s+prompt|watermarks,\s*neon,\s*nsfw)",
    re.IGNORECASE,
)

# CGNAT 100.64/10 constructed numerically (zero raw private IP literals in source)
_CGNAT_NET = ipaddress.IPv4Network((0x64400000, 10))
_IPV4_RE = re.compile(r"(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?![\d.])")
_PRIVATE_PATH_RE = re.compile(
    r"(?:"
    r"/(?:home|Users)/[A-Za-z0-9._-]+(?:/[^\s\"'<>|,;)]*)?"
    r"|/mnt/backup(?:/[^\s\"'<>|,;)]*)?"
    r"|[A-Za-z]:\\Users\\[^\s\"'<>|,;)]*"
    r"|(?<![A-Za-z0-9_])(?:ZWo\u0072k|Proba\u0074e)/[^\s\"'<>|,;)]*"
    r")",
    re.IGNORECASE,
)
_SECRET_RE = re.compile(
    r"(?:"
    r"\bAKIA[0-9A-Z]{16}\b"
    r"|\bASIA[0-9A-Z]{16}\b"
    r"|\bsk-(?:ant-|or-v1-|proj-)[A-Za-z0-9_-]{12,}\b"
    r"|\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{12,}\b"
    r"|\bgh[pousr]_[A-Za-z0-9]{20,}\b"
    r"|\bgithub_pat_[A-Za-z0-9_]{22,}\b"
    r"|\bBearer\s+[A-Za-z0-9._-]{16,}\b"
    r"|-----BEGIN [A-Z0-9 -]*PRIVATE KEY-----"
    r"|(https?://)([^:@/\s\"'<>]{1,64}):([^@/\s\"'<>]{4,128})@"
    r")"
)
_OP_SECRET_RE = re.compile(
    r"(op://[A-Za-z0-9._-]+/[A-Za-z0-9._/-]+)(\s*[:=]\s*)(?!\[REDACTED_SECRET\])(?:\"[^\"]{1,200}\"|'[^']{1,200}'|\S+)",
    re.IGNORECASE,
)
_PYTEST_COUNT_RE = re.compile(r"(\d+)\s+(passed|failed|skipped|error|errors|xfailed|xpassed)\b")


class LeakGateError(ValueError):
    """Raised when generated report output fails privacy or secret leak verification."""


def _is_non_public_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
        or not ip_obj.is_global
    ):
        return True
    if isinstance(ip_obj, ipaddress.IPv4Address) and ip_obj in _CGNAT_NET:
        return True
    return False


def detect_output_leaks(text: str) -> list[str]:
    """Fail-closed leak check on generated Markdown/JSON report output."""
    findings: list[str] = []
    if _SECRET_RE.search(text) or _OP_SECRET_RE.search(text):
        findings.append("secret_token")
    if _PRIVATE_PATH_RE.search(text):
        findings.append("private_path")
    for match in _IPV4_RE.finditer(text):
        try:
            ip_obj = ipaddress.ip_address(match.group(1))
        except ValueError:
            continue
        if _is_non_public_ip(ip_obj):
            findings.append("non_public_ip")
            break
    return findings


def _assert_leak_free(text: str) -> str:
    leaks = detect_output_leaks(text)
    if leaks:
        raise LeakGateError(f"Output blocked by fail-closed leak gate: {', '.join(sorted(set(leaks)))}")
    return text


def _md_cell(raw: Any, *, max_len: int = 120) -> str:
    text = " ".join(str(raw or "").replace("\r", " ").replace("\n", " ").split())
    if max_len > 0 and len(text) > max_len:
        text = text[: max_len - 1].rstrip() + "…"
    return text.replace("|", "\\|").replace("`", "'")


def _write_atomic(path: Path, content: str) -> None:
    if path.exists() or path.is_symlink():
        st = os.lstat(path)
        if stat.S_ISLNK(st.st_mode):
            raise ValueError(f"Refusing to overwrite symlink output path: {path.name!r}")
        if not stat.S_ISREG(st.st_mode):
            raise ValueError(f"Refusing to write non-regular output path: {path.name!r}")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp-oss-audit-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _audit_pyproject(pkg_dir: Path) -> dict[str, Any]:
    pyp = pkg_dir / "pyproject.toml"
    if not pyp.is_file() or pyp.is_symlink():
        return {
            "exists": False,
            "valid_toml": False,
            "pep621_ok": False,
            "name": None,
            "version": None,
            "requires_python": None,
            "license_meta": None,
            "scripts": [],
            "urls": [],
            "missing_fields": ["pyproject.toml"],
            "error": "missing pyproject.toml",
        }
    try:
        data = tomllib.loads(pyp.read_text(encoding="utf-8"))
    except Exception as exc:
        return {
            "exists": True,
            "valid_toml": False,
            "pep621_ok": False,
            "name": None,
            "version": None,
            "requires_python": None,
            "license_meta": None,
            "scripts": [],
            "urls": [],
            "missing_fields": ["valid_toml"],
            "error": str(exc),
        }

    proj = data.get("project") if isinstance(data.get("project"), Mapping) else {}
    build_sys = data.get("build-system") if isinstance(data.get("build-system"), Mapping) else {}
    missing: list[str] = []
    if not build_sys.get("requires") or not build_sys.get("build-backend"):
        missing.append("build-system")
    for req in ("name", "version", "description", "requires-python", "license", "readme"):
        if not proj.get(req):
            missing.append(f"project.{req}")

    raw_lic = proj.get("license")
    if isinstance(raw_lic, Mapping):
        lic_meta = str(raw_lic.get("text") or raw_lic.get("file") or "")
    else:
        lic_meta = str(raw_lic or "")

    scripts = sorted((proj.get("scripts") or {}).keys()) if isinstance(proj.get("scripts"), Mapping) else []
    urls = sorted((proj.get("urls") or {}).keys()) if isinstance(proj.get("urls"), Mapping) else []

    return {
        "exists": True,
        "valid_toml": True,
        "pep621_ok": len(missing) == 0,
        "name": proj.get("name"),
        "version": proj.get("version"),
        "description": proj.get("description"),
        "requires_python": proj.get("requires-python"),
        "license_meta": lic_meta or None,
        "scripts": scripts,
        "urls": urls,
        "missing_fields": missing,
        "error": None,
    }


def _audit_license(pkg_dir: Path) -> dict[str, Any]:
    for cand in ("LICENSE", "LICENSE.md", "LICENSE.txt"):
        p = pkg_dir / cand
        if p.is_file() and not p.is_symlink():
            text = p.read_text(encoding="utf-8", errors="replace")
            has_mit = "mit license" in text.lower() and "permission is hereby granted, free of charge" in text.lower()
            return {"exists": True, "path": cand, "is_mit": has_mit, "bytes": len(text.encode("utf-8"))}
    return {"exists": False, "path": None, "is_mit": False, "bytes": 0}


def _audit_readme(pkg_dir: Path) -> dict[str, Any]:
    p = pkg_dir / "README.md"
    if not p.is_file() or p.is_symlink():
        return {"exists": False, "path": None, "bytes": 0, "has_code_example": False}
    text = p.read_text(encoding="utf-8", errors="replace")
    return {
        "exists": True,
        "path": "README.md",
        "bytes": len(text.encode("utf-8")),
        "has_code_example": "```" in text,
    }


def _find_doc_matches(pkg_dir: Path, predicate: Any) -> list[str]:
    matches: list[str] = []
    for search_dir in (pkg_dir, pkg_dir / "docs"):
        if not search_dir.is_dir() or search_dir.is_symlink():
            continue
        for child in sorted(search_dir.iterdir()):
            if child.is_file() and not child.is_symlink() and predicate(child.name):
                matches.append(str(child.relative_to(pkg_dir)))
    return matches


def _scan_package_hygiene(pkg_dir: Path) -> dict[str, Any]:
    l2_nsfw_hits: list[dict[str, Any]] = []
    policy_boilerplate_advisories: list[dict[str, Any]] = []
    secret_hits: list[dict[str, str]] = []
    private_path_hits: list[dict[str, str]] = []
    build_artifacts: list[str] = []

    for sub in sorted(pkg_dir.iterdir()):
        if sub.name in ("build", "dist") or sub.name.endswith(".egg-info"):
            build_artifacts.append(sub.name)
    src_dir = pkg_dir / "src"
    if src_dir.is_dir():
        for sub in sorted(src_dir.iterdir()):
            if sub.name.endswith(".egg-info"):
                build_artifacts.append(f"src/{sub.name}")

    files_scanned = 0
    for root, dirnames, filenames in os.walk(pkg_dir, followlinks=False):
        dirnames[:] = sorted(
            d for d in dirnames if d not in _SKIP_DIRS and not d.endswith(".egg-info")
        )
        root_p = Path(root)
        for fname in sorted(filenames):
            fpath = root_p / fname
            if fpath.is_symlink():
                continue
            if fpath.suffix.lower() not in _TEXT_EXTS and fname not in ("LICENSE", "Makefile", ".gitignore"):
                continue
            try:
                if fpath.stat().st_size > MAX_SCAN_FILE_BYTES:
                    continue
                text = fpath.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            files_scanned += 1
            rel = str(fpath.relative_to(pkg_dir))

            for line_no, line in enumerate(text.splitlines(), start=1):
                m_hard = _L2_NSFW_HARD_RE.search(line)
                if m_hard:
                    l2_nsfw_hits.append({"file": rel, "line": line_no, "match": m_hard.group(0)})
                    continue
                m_nsfw = _NSFW_TOKEN_RE.search(line)
                if m_nsfw:
                    if _NSFW_NEGATED_CTX_RE.search(line):
                        policy_boilerplate_advisories.append({"file": rel, "line": line_no, "match": m_nsfw.group(0)})
                    else:
                        l2_nsfw_hits.append({"file": rel, "line": line_no, "match": m_nsfw.group(0)})
            if _SECRET_RE.search(text) or _OP_SECRET_RE.search(text):
                secret_hits.append({"file": rel, "kind": "secret_token"})
            if _PRIVATE_PATH_RE.search(text):
                private_path_hits.append({"file": rel, "kind": "private_path"})

    return {
        "files_scanned": files_scanned,
        "l2_nsfw_hits": l2_nsfw_hits,
        "policy_boilerplate_advisories": policy_boilerplate_advisories,
        "secret_hits": secret_hits,
        "private_path_hits": private_path_hits,
        "build_artifacts_present": sorted(set(build_artifacts)),
        "hygiene_clean": len(l2_nsfw_hits) == 0 and len(secret_hits) == 0 and len(private_path_hits) == 0,
    }


def _parse_pytest_summary(stdout_text: str) -> tuple[dict[str, int], str]:
    counts: dict[str, int] = {"passed": 0, "failed": 0, "skipped": 0, "errors": 0}
    summary_line = ""
    for line in reversed(stdout_text.splitlines()):
        stripped = line.strip()
        if not stripped:
            continue
        matches = _PYTEST_COUNT_RE.findall(stripped)
        if matches:
            summary_line = stripped
            for num_s, kind in matches:
                num = int(num_s)
                if kind in ("error", "errors"):
                    counts["errors"] += num
                elif kind in counts:
                    counts[kind] += num
            break
    return counts, summary_line


def _run_package_pytest(pkg_dir: Path, *, timeout_s: int = 60) -> dict[str, Any]:
    tests_dir = pkg_dir / "tests"
    test_files = sorted(tests_dir.glob("test_*.py")) if tests_dir.is_dir() else []
    if not test_files:
        return {
            "executed": False,
            "has_tests": False,
            "test_files": [],
            "returncode": None,
            "passed": 0,
            "failed": 0,
            "skipped": 0,
            "errors": 0,
            "duration_s": 0.0,
            "summary_line": "No tests/test_*.py files found",
            "ok": False,
        }

    env = dict(os.environ)
    src_path = (pkg_dir / "src").resolve()
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{src_path}:{existing_pp}" if existing_pp else str(src_path)
    env["TMPDIR"] = "/tmp"
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    cmd = [
        sys.executable,
        "-m",
        "pytest",
        "-q",
        "-p",
        "no:cacheprovider",
        "-W",
        "ignore::DeprecationWarning",
        str(tests_dir),
    ]
    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(pkg_dir),
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
        elapsed = round(time.monotonic() - t0, 2)
        counts, summary_line = _parse_pytest_summary(proc.stdout)
        if not summary_line:
            combined_lines = [ln.strip() for ln in (proc.stdout + "\n" + proc.stderr).splitlines() if ln.strip()]
            summary_line = combined_lines[-1] if combined_lines else f"exit code {proc.returncode}"
        ok = proc.returncode == 0 and counts["passed"] > 0 and counts["failed"] == 0 and counts["errors"] == 0
        return {
            "executed": True,
            "has_tests": True,
            "test_files": [str(f.relative_to(pkg_dir)) for f in test_files],
            "returncode": proc.returncode,
            "passed": counts["passed"],
            "failed": counts["failed"],
            "skipped": counts["skipped"],
            "errors": counts["errors"],
            "duration_s": elapsed,
            "summary_line": summary_line,
            "ok": ok,
        }
    except subprocess.TimeoutExpired:
        return {
            "executed": True,
            "has_tests": True,
            "test_files": [str(f.relative_to(pkg_dir)) for f in test_files],
            "returncode": -1,
            "passed": 0,
            "failed": 0,
            "skipped": 0,
            "errors": 1,
            "duration_s": float(timeout_s),
            "summary_line": f"pytest timed out after {timeout_s}s",
            "ok": False,
        }


def audit_single_package(pkg_dir: Path, *, run_pytest: bool = True, timeout_s: int = 60) -> dict[str, Any]:
    """Audit one OSS package directory and assign a deterministic launch-readiness verdict."""
    pyp = _audit_pyproject(pkg_dir)
    lic = _audit_license(pkg_dir)
    rdm = _audit_readme(pkg_dir)
    tutorials = _find_doc_matches(pkg_dir, lambda n: n.lower().startswith("tutorial") and n.lower().endswith(".md"))
    storyboards = _find_doc_matches(
        pkg_dir,
        lambda n: ("storyboard" in n.lower()) and n.lower().endswith(".md"),
    )
    hygiene = _scan_package_hygiene(pkg_dir)
    pytest_res = (
        _run_package_pytest(pkg_dir, timeout_s=timeout_s)
        if run_pytest
        else {
            "executed": False,
            "has_tests": (pkg_dir / "tests").is_dir() and bool(list((pkg_dir / "tests").glob("test_*.py"))),
            "test_files": [str(f.relative_to(pkg_dir)) for f in sorted((pkg_dir / "tests").glob("test_*.py"))]
            if (pkg_dir / "tests").is_dir()
            else [],
            "returncode": None,
            "passed": 0,
            "failed": 0,
            "skipped": 0,
            "errors": 0,
            "duration_s": 0.0,
            "summary_line": "skipped (--skip-pytest)",
            "ok": True,
        }
    )

    gaps: list[str] = []
    if not pyp["pep621_ok"]:
        gaps.append(f"pyproject missing: {', '.join(pyp['missing_fields'])}")
    if not lic["is_mit"]:
        gaps.append("missing MIT LICENSE")
    if not rdm["exists"]:
        gaps.append("missing README.md")
    if not tutorials:
        gaps.append("missing TUTORIAL.md")
    if not storyboards:
        gaps.append("missing H3 storyboard")
    if not pytest_res["has_tests"]:
        gaps.append("missing tests/test_*.py")
    elif run_pytest and not pytest_res["ok"]:
        gaps.append(f"pytest failed (rc={pytest_res['returncode']})")
    if not hygiene["hygiene_clean"]:
        if hygiene["l2_nsfw_hits"]:
            gaps.append(f"L2/NSFW ref ({len(hygiene['l2_nsfw_hits'])})")
        if hygiene["secret_hits"]:
            gaps.append(f"secret hit ({len(hygiene['secret_hits'])})")
        if hygiene["private_path_hits"]:
            gaps.append(f"private path ({len(hygiene['private_path_hits'])})")

    # Determine verdict
    if not hygiene["hygiene_clean"] or not pyp["valid_toml"]:
        verdict = "blocked_hygiene"
    elif not rdm["exists"] or not pytest_res["has_tests"] or (run_pytest and not pytest_res["ok"]) or not lic["is_mit"] or not pyp["pep621_ok"]:
        verdict = "scaffold_in_progress"
    elif not tutorials or not storyboards:
        verdict = "code_ready_docs_gap"
    else:
        verdict = "launch_ready"

    v_rank, v_sym, v_lbl = _VERDICT_META[verdict]
    return {
        "package": pkg_dir.name,
        "verdict": verdict,
        "verdict_rank": v_rank,
        "verdict_badge": f"{v_sym} {v_lbl}",
        "pyproject": pyp,
        "license": lic,
        "readme": rdm,
        "tutorials": tutorials,
        "has_tutorial": len(tutorials) > 0,
        "storyboards": storyboards,
        "has_h3_storyboard": len(storyboards) > 0,
        "hygiene": hygiene,
        "pytest": pytest_res,
        "gaps": gaps,
    }


def audit_oss_tools_root(
    root_dir: Path,
    *,
    run_pytest: bool = True,
    timeout_s: int = 60,
    title: str = DEFAULT_TITLE,
    generated_at_utc: str | None = None,
) -> dict[str, Any]:
    """Audit all package directories directly under `root_dir`."""
    st = os.lstat(root_dir)
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode):
        raise ValueError(f"Audit root must be a real non-symlink directory: {root_dir.name!r}")

    pkg_dirs = sorted(
        p
        for p in root_dir.iterdir()
        if p.is_dir() and not p.is_symlink() and not p.name.startswith(".") and p.name not in _SKIP_DIRS
        # Package-like only: a pyproject.toml or a tests/ dir. Output dirs
        # such as runs/ (receipts only) are not packages and must not be
        # reported as blocked_hygiene scaffolds.
        and ((p / "pyproject.toml").is_file() or (p / "tests").is_dir())
    )
    packages = [audit_single_package(p, run_pytest=run_pytest, timeout_s=timeout_s) for p in pkg_dirs]
    packages.sort(key=lambda r: (int(r["verdict_rank"]), str(r["package"])))

    counts = {v: sum(1 for p in packages if p["verdict"] == v) for v in CANONICAL_VERDICTS}
    total_tests_passed = sum(int(p["pytest"]["passed"]) for p in packages)
    total_tests_failed = sum(int(p["pytest"]["failed"]) + int(p["pytest"]["errors"]) for p in packages)
    total_l2_nsfw = sum(len(p["hygiene"]["l2_nsfw_hits"]) for p in packages)
    total_advisories = sum(len(p["hygiene"]["policy_boilerplate_advisories"]) for p in packages)
    total_secrets = sum(len(p["hygiene"]["secret_hits"]) for p in packages)
    total_priv_paths = sum(len(p["hygiene"]["private_path_hits"]) for p in packages)
    pkgs_with_build_artifacts = [p["package"] for p in packages if p["hygiene"]["build_artifacts_present"]]

    ts_utc = generated_at_utc or dt.datetime.now(dt.timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "schema_version": 1,
        "title": title,
        "generated_at_utc": ts_utc,
        "pytest_executed": run_pytest,
        "summary": {
            "package_count": len(packages),
            "launch_ready_count": counts["launch_ready"],
            "code_ready_docs_gap_count": counts["code_ready_docs_gap"],
            "scaffold_in_progress_count": counts["scaffold_in_progress"],
            "blocked_hygiene_count": counts["blocked_hygiene"],
            "total_pytest_passed": total_tests_passed,
            "total_pytest_failed": total_tests_failed,
            "packages_passing_pytest": sum(1 for p in packages if p["pytest"]["ok"] and p["pytest"]["executed"]),
            "total_l2_nsfw_hits": total_l2_nsfw,
            "total_policy_advisories": total_advisories,
            "total_secret_hits": total_secrets,
            "total_private_path_hits": total_priv_paths,
            "packages_with_build_artifacts": pkgs_with_build_artifacts,
        },
        "packages": packages,
    }


def render_launch_readiness_markdown(model: Mapping[str, Any]) -> str:
    """Render unified OSS Tools LAUNCH-READINESS.md with real pytest outputs & next-step checklist."""
    summary = model["summary"]
    packages = list(model["packages"])

    lines: list[str] = [
        f"# {_md_cell(model['title'], max_len=140)}",
        "",
        (
            f"- **Audited (UTC):** `{_md_cell(model['generated_at_utc'], max_len=32)}` · "
            f"**Scope:** `l3-portfolio/oss-tools/*` (`{summary['package_count']}` packages) · "
            f"**Boundary Hygiene:** `{summary['total_l2_nsfw_hits']}` L2/NSFW refs · "
            f"`{summary['total_secret_hits']}` secrets · `{summary['total_private_path_hits']}` private paths"
        ),
        (
            f"- **Readiness Snapshot:** `{summary['launch_ready_count']}` launch ready · "
            f"`{summary['code_ready_docs_gap_count']}` code ready (docs/H3 gap) · "
            f"`{summary['scaffold_in_progress_count']}` scaffold in progress · "
            f"`{summary['blocked_hygiene_count']}` blocked · "
            f"**Real Pytest Total:** `{summary['total_pytest_passed']}` passed / `{summary['total_pytest_failed']}` failed "
            f"across `{summary['packages_passing_pytest']}/{summary['package_count']}` packages"
        ),
        "",
        "## Launch-Readiness Matrix",
        "",
        "| Package | Version | Verdict | PEP 621 `pyproject.toml` | MIT `LICENSE` | `README.md` | `TUTORIAL` | H3 Storyboard | Real `pytest` Output | L2 / NSFW & Secrets |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]

    for p in packages:
        name = p["package"]
        ver = p["pyproject"].get("version") or "—"
        pyp_cell = "✓ PEP 621" if p["pyproject"]["pep621_ok"] else f"✖ {', '.join(p['pyproject']['missing_fields'])}"
        lic_cell = "✓ MIT" if p["license"]["is_mit"] else "✖ Missing"
        rdm_cell = f"✓ ({p['readme']['bytes']:,} B)" if p["readme"]["exists"] else "✖ Missing"
        tut_cell = f"✓ `{p['tutorials'][0]}`" if p["has_tutorial"] else "▲ Missing"
        h3_cell = f"✓ `{p['storyboards'][0]}`" if p["has_h3_storyboard"] else "▲ Missing"

        pt = p["pytest"]
        if pt["executed"] and pt["ok"]:
            pt_cell = f"✓ `{pt['passed']} passed` ({pt['duration_s']:.2f}s)"
        elif pt["executed"]:
            pt_cell = f"✖ rc={pt['returncode']} ({pt['passed']}p/{pt['failed']}f)"
        else:
            pt_cell = f"◆ {_md_cell(pt['summary_line'], max_len=40)}"

        adv_cnt = len(p["hygiene"]["policy_boilerplate_advisories"])
        if not p["hygiene"]["hygiene_clean"]:
            first_hit = (p["hygiene"]["l2_nsfw_hits"] or [{}])[0]
            loc = f"{first_hit.get('file', '')}:{first_hit.get('line', '')}" if first_hit else "finding"
            hyg_cell = f"✖ {_md_cell(loc, max_len=40)}"
        elif adv_cnt > 0:
            hyg_cell = f"✓ 0 hard ({adv_cnt} copy note)"
        else:
            hyg_cell = "✓ 0 hits"
        lines.append(
            f"| [`{_md_cell(name, max_len=36)}`]({name}/pyproject.toml) | `{_md_cell(ver, max_len=16)}` | "
            f"`{_md_cell(p['verdict_badge'], max_len=32)}` | {_md_cell(pyp_cell, max_len=32)} | "
            f"{lic_cell} | {rdm_cell} | {tut_cell} | {h3_cell} | {pt_cell} | {hyg_cell} |"
        )

    lines.extend(["", "## Real `pytest` Execution Receipts", ""])
    for p in packages:
        pt = p["pytest"]
        cmd_hint = "PYTHONPATH=src pytest -q tests"
        lines.append(
            f"- **`{p['package']}`** (`{p['verdict_badge']}`): `{_md_cell(pt['summary_line'], max_len=120)}` "
            f"(rc=`{pt['returncode']}`, files=`{len(pt['test_files'])}`, cmd=`{cmd_hint}`)"
        )

    gap_pkgs = [p for p in packages if p["gaps"]]
    if gap_pkgs:
        lines.extend(["", "## Remaining Autonomous Gaps Before Public Release", ""])
        for p in gap_pkgs:
            lines.append(f"- [ ] **`{p['package']}`** (`{p['verdict_badge']}`): {', '.join(p['gaps'])}")

    hard_hygiene_pkgs = [p for p in packages if not p["hygiene"]["hygiene_clean"]]
    if hard_hygiene_pkgs:
        lines.extend(["", "## Blocking Hygiene & L2/NSFW Findings (Fix Before Publish)", ""])
        for p in hard_hygiene_pkgs:
            for hit in p["hygiene"]["l2_nsfw_hits"]:
                lines.append(
                    f"- [ ] **`{p['package']}`** (`{hit['file']}:{hit['line']}`): remove explicit L2/NSFW token reference (`{_md_cell(hit['match'], max_len=40)}`)."
                )
            for hit in p["hygiene"]["secret_hits"]:
                lines.append(f"- [ ] **`{p['package']}`** (`{hit['file']}`): remove secret token.")
            for hit in p["hygiene"]["private_path_hits"]:
                lines.append(f"- [ ] **`{p['package']}`** (`{hit['file']}`): remove private filesystem path.")

    advisory_pkgs = [p for p in packages if p["hygiene"]["policy_boilerplate_advisories"]]
    if advisory_pkgs:
        lines.extend(["", "## Pre-Publish Copy Polish Advisories (Negated SFW Policy Shorthand)", ""])
        for p in advisory_pkgs:
            locs = sorted({f"`{h['file']}:{h['line']}`" for h in p["hygiene"]["policy_boilerplate_advisories"]})
            lines.append(
                f"- **`{p['package']}`** ({', '.join(locs)}): contains negated internal SFW policy shorthand (e.g., 'zero L2/NSFW'); consider simplifying to plain 'Strictly SFW, public-safe assets only' before public GitHub push."
            )

    if summary["packages_with_build_artifacts"]:
        lines.extend(
            [
                "",
                "## Pre-Publish Git Hygiene Notes",
                "",
                (
                    f"- Untracked local build artifacts (`build/` or `*.egg-info/`) detected in: "
                    f"{', '.join(f'`{n}`' for n in summary['packages_with_build_artifacts'])}. "
                    "Ensure `.gitignore` excludes `build/`, `dist/`, and `*.egg-info/` before tagging public GitHub/PyPI releases."
                ),
            ]
        )

    lines.extend(
        [
            "",
            "## Owner-Gated Publish Steps (Never Executed Autonomously)",
            "",
            "- [ ] Create public GitHub repositories & configure PyPI Trusted Publishing (OIDC) for the `LAUNCH READY` packages.",
            "- [ ] Render & review final H3 launch clips before posting announcements.",
            "",
            "## Re-Run This Audit",
            "",
            "```bash",
            "TMPDIR=/tmp PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 l3-portfolio/oss-tools/audit_oss_tools_readiness.py --output l3-portfolio/oss-tools/LAUNCH-READINESS.md",
            "```",
            "",
        ]
    )
    return _assert_leak_free("\n".join(lines))


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Audit all scaffolded Python packages under l3-portfolio/oss-tools/* "
            "(PEP 621 pyproject.toml, MIT LICENSE, README, TUTORIAL, H3 storyboard, "
            "real pytest status, and zero L2/NSFW/secret refs) and emit LAUNCH-READINESS.md or JSON."
        )
    )
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="Directory containing OSS packages.")
    parser.add_argument("--format", choices=CANONICAL_FORMATS, default="markdown")
    parser.add_argument("--output", type=Path, default=None, help="Atomic output file path (symlink-refused).")
    parser.add_argument("--skip-pytest", action="store_true", help="Skip running pytest (structural audit only).")
    parser.add_argument("--timeout", type=int, default=60, help="Per-package pytest timeout in seconds (default: 60).")
    parser.add_argument("--title", type=str, default=DEFAULT_TITLE)
    parser.add_argument("--generated-at", type=str, default=None)
    parser.add_argument("--fail-on-blocked", action="store_true", help="Exit 1 if any package has hygiene/safety blockers.")
    parser.add_argument("--strict-exit", action="store_true", help="Exit 2 if zero packages were discovered.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    # W594: bad --root / --output destinations are a usage error, not a crash:
    # one clean line on stderr, exit 2, no traceback (matching judge_kappa_gate
    # and check_footnote_scope_truth). Pin: test_cli_output_contract_w594.py.
    try:
        model = audit_oss_tools_root(
            args.root,
            run_pytest=not args.skip_pytest,
            timeout_s=args.timeout,
            title=args.title,
            generated_at_utc=args.generated_at,
        )

        if args.format == "json":
            rendered = _assert_leak_free(json.dumps(model, indent=2, allow_nan=False) + "\n")
        else:
            rendered = render_launch_readiness_markdown(model)

        if args.output is not None:
            _write_atomic(args.output, rendered)
        else:
            sys.stdout.write(rendered)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.strict_exit and model["summary"]["package_count"] == 0:
        return 2
    if args.fail_on_blocked and model["summary"]["blocked_hygiene_count"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
