#!/usr/bin/env python3
"""OSS tool packaging precheck (Wave 1030, L7 et6).

Offline, stdlib-only (tomllib, Python >= 3.11). Validates a repo's
``pyproject.toml`` [project] table (PEP 621) plus license completeness:

  * pyproject.toml exists and parses as TOML.
  * [project] present with non-empty string ``name``, ``version``,
    ``description``, and ``requires-python``.
  * ``license`` present and well-formed: a non-empty string, or a table
    with exactly one of ``text`` (non-empty) / ``file`` (path exists).
  * ``readme`` present; if a string path, the file must exist.
  * a LICENSE* file exists at the repo root (any case).

Exit codes: 0 = clean, 2 = findings, 1 = usage/IO error.
Findings are ``(code, detail)`` sorted by code then detail.
``check_pyproject(path)`` is importable for pytest pins.
"""
from __future__ import annotations

import argparse
import json
import sys
import tomllib
from pathlib import Path
from typing import Any, Dict, List, Tuple

REPO = Path(__file__).resolve().parent.parent
DEFAULT_PYPROJECT = REPO / "pyproject.toml"

_REQUIRED_FIELDS = ("name", "version", "description", "requires-python")


def _finding(findings: List[Tuple[str, str]], code: str, detail: str) -> None:
    findings.append((code, detail))


def check_pyproject(pyproject: Path) -> Dict[str, Any]:
    """Return {"pyproject": str, "findings": [[code, detail], ...]}."""
    findings: List[Tuple[str, str]] = []
    root = pyproject.parent
    if not pyproject.is_file():
        return {"pyproject": pyproject.as_posix(),
                "findings": [["missing-pyproject", pyproject.as_posix()]]}
    try:
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        return {"pyproject": pyproject.as_posix(),
                "findings": [["parse-error", str(exc)[:80]]]}
    project = data.get("project")
    if not isinstance(project, dict):
        _finding(findings, "missing-project", "[project] table required")
    else:
        for field in _REQUIRED_FIELDS:
            value = project.get(field)
            if not isinstance(value, str) or not value.strip():
                _finding(findings, "missing-field", f"project.{field}")
        license_ = project.get("license")
        if license_ is None:
            _finding(findings, "missing-field", "project.license")
        elif isinstance(license_, str):
            if not license_.strip():
                _finding(findings, "bad-license", "project.license: empty string")
        elif isinstance(license_, dict):
            if "text" in license_:
                if not isinstance(license_["text"], str) or not license_["text"].strip():
                    _finding(findings, "bad-license", "project.license.text: empty")
            elif "file" in license_:
                target = root / str(license_["file"])
                if not target.is_file():
                    _finding(findings, "license-file-missing", str(license_["file"]))
            else:
                _finding(findings, "bad-license", "project.license: need 'text' or 'file'")
        else:
            _finding(findings, "bad-license", f"project.license: {type(license_).__name__}")
        readme = project.get("readme")
        if readme is None:
            _finding(findings, "missing-field", "project.readme")
        elif isinstance(readme, str) and readme and not (root / readme).is_file():
            _finding(findings, "readme-file-missing", readme)
        elif isinstance(readme, dict) and isinstance(readme.get("file"), str) \
                and not (root / readme["file"]).is_file():
            _finding(findings, "readme-file-missing", readme["file"])
    if not any(p.is_file() and p.name.upper().startswith("LICENSE")
               for p in root.iterdir()):
        _finding(findings, "missing-license-file", "no LICENSE* file at repo root")
    findings.sort()
    return {"pyproject": pyproject.as_posix(),
            "findings": [list(f) for f in findings]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pyproject", type=Path, default=DEFAULT_PYPROJECT,
                    help="path to pyproject.toml (default: repo root)")
    ap.add_argument("--json", action="store_true", help="emit result as JSON")
    args = ap.parse_args(argv)
    if not args.pyproject.parent.is_dir():
        print(f"PACKAGING PRECHECK: parent dir not found: {args.pyproject.parent}",
              file=sys.stderr)
        return 1
    res = check_pyproject(args.pyproject)
    if args.json:
        print(json.dumps(res, indent=2, sort_keys=True))
    else:
        print(f"PACKAGING PRECHECK: {args.pyproject} findings={len(res['findings'])}")
        for code, detail in res["findings"]:
            print(f"  {code}: {detail}")
    return 2 if res["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
