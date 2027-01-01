"""Public repo license header tag checker (pure Python, stdlib only).

Folder-level complement to ``ft7_repo_license_chk`` (entry/license
file/header cross-check): verifies every source file in a public
artifact folder carries an explicit OSS license tag in its header
-- ``SPDX-License-Identifier: <id>`` or a ``License: <name>`` line
in the first ``max_header_lines`` lines -- and that the tag is a
known open-source license, not ``Proprietary`` / ``No-license``.

Public API:
    normalize_tag(value) -> {key, label, known, oss}
    extract_tag(text, *, max_header_lines=30) -> dict | None
    check_header(text, *, filename=None, allowed_licenses=None,
                 require_oss=True, max_header_lines=30) -> dict
    scan_folder(path, *, require_all=True, allowed_licenses=None,
                max_header_lines=30, max_files=200) -> dict
    check_file(path, **kwargs) -> dict
    render_markdown(report) -> str

Issue codes: ``missing_tag``, ``unknown_tag``, ``not_oss``,
``not_allowed``, ``no_source_files``.
"""
import os
import re
from pathlib import PurePosixPath

SCHEMA = "l3-portfolio/ft7-license-hdr-ok/v1"

_OSS = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "BSD",
        "GPL-2.0-only", "GPL-3.0-only", "GPL-2.0-or-later", "GPL-3.0-or-later",
        "LGPL-2.1-only", "LGPL-3.0-only", "LGPL-2.1-or-later", "LGPL-3.0-or-later",
        "ISC", "Unlicense", "CC0-1.0", "MPL-2.0", "BSL-1.0", "Zlib"}
_NON_OSS = {"Proprietary", "No-license", "All-rights-reserved", "Unlicensed"}
_ALIASES = {
    "mit license": "MIT", "mit": "MIT",
    "apache 2.0": "Apache-2.0", "apache license 2.0": "Apache-2.0",
    "apache-2.0": "Apache-2.0", "apache": "Apache-2.0",
    "bsd 2-clause": "BSD-2-Clause", "bsd 3-clause": "BSD-3-Clause",
    "bsd-2-clause": "BSD-2-Clause", "bsd-3-clause": "BSD-3-Clause",
    "bsd": "BSD",
    "gplv2": "GPL-2.0-only", "gpl-2.0": "GPL-2.0-only", "gpl 2.0": "GPL-2.0-only",
    "gplv3": "GPL-3.0-only", "gpl-3.0": "GPL-3.0-only", "gpl 3.0": "GPL-3.0-only",
    "lgplv3": "LGPL-3.0-only", "lgpl-3.0": "LGPL-3.0-only",
    "lgplv2.1": "LGPL-2.1-only", "lgpl-2.1": "LGPL-2.1-only",
    "isc license": "ISC", "isc": "ISC",
    "unlicense": "Unlicense", "the unlicense": "Unlicense",
    "cc0": "CC0-1.0", "cc0-1.0": "CC0-1.0",
    "mpl-2.0": "MPL-2.0", "mpl 2.0": "MPL-2.0",
    "proprietary": "Proprietary", "no license": "No-license",
    "no-license": "No-license", "all rights reserved": "All-rights-reserved",
    "unlicensed": "Unlicensed",
}
_SPDX_RE = re.compile(r"SPDX-License-Identifier\s*:\s*([^\s#*]+)", re.I)
_LICENSE_LINE_RE = re.compile(r"^\s*(?:[#/*>\-]\s*)*?License\s*:\s*(.+?)\s*$", re.I | re.M)
_UNDER_RE = re.compile(r"under the ([A-Za-z0-9.+\- ]+?)(?:\s+License)?\s*(?:\.|$)", re.I)
_SOURCE_EXTS = {".py", ".js", ".ts", ".mjs", ".cjs", ".sh", ".rb", ".go",
                ".rs", ".java", ".c", ".h", ".cpp", ".html", ".md"}
_SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".hg"}


class LicenseHdrError(ValueError):
    """Raised for malformed inputs or invalid options."""


def _issue(code, message):
    return {"code": code, "message": message, "severity": "error"}


def normalize_tag(value):
    """Canonicalize a license tag to ``{key, label, known, oss}``."""
    if not isinstance(value, str) or not value.strip():
        raise LicenseHdrError(f"license tag must be a non-empty string, got {value!r}")
    cleaned = " ".join(value.strip().split())
    key = _ALIASES.get(cleaned.lower(), cleaned)
    known = key in _OSS or key in _NON_OSS
    return {"key": key, "label": cleaned, "known": known, "oss": key in _OSS}


def _validate_allowed(allowed_licenses):
    if allowed_licenses is None:
        return set(_OSS)
    if not isinstance(allowed_licenses, (list, tuple, set)) or not allowed_licenses:
        raise LicenseHdrError("allowed_licenses must be a non-empty list of tags")
    allowed = set()
    for item in allowed_licenses:
        allowed.add(normalize_tag(item)["key"])
    return allowed


def extract_tag(text, *, max_header_lines=30):
    """Find the license tag in the first *max_header_lines* lines, or None."""
    if not isinstance(text, str):
        raise LicenseHdrError(f"text must be a string, got {text!r}")
    if not isinstance(max_header_lines, int) or isinstance(max_header_lines, bool) \
            or max_header_lines < 1:
        raise LicenseHdrError(f"max_header_lines must be a positive int, got {max_header_lines!r}")
    head = "\n".join(text.splitlines()[:max_header_lines])
    match = _SPDX_RE.search(head) or _LICENSE_LINE_RE.search(head) or _UNDER_RE.search(head)
    if not match:
        return None
    return normalize_tag(match.group(1))


def check_header(text, *, filename=None, allowed_licenses=None, require_oss=True,
                 max_header_lines=30):
    """Check one source file's header license tag."""
    allowed = _validate_allowed(allowed_licenses)
    tag = extract_tag(text, max_header_lines=max_header_lines)
    issues = []
    if tag is None:
        issues.append(_issue("missing_tag", "no SPDX-License-Identifier or License: tag in header"))
    else:
        if not tag["known"]:
            issues.append(_issue("unknown_tag", f"unrecognized license tag: {tag['label']!r}"))
        if require_oss and not tag["oss"]:
            issues.append(_issue("not_oss", f"license tag is not open-source: {tag['key']}"))
        if tag["key"] not in allowed:
            issues.append(_issue("not_allowed", f"license tag not in allowed set: {tag['key']}"))
    result = {"schema": SCHEMA, "ok": not issues, "license": tag, "issues": issues}
    if filename is not None:
        result["path"] = str(filename)
    return result


def _iter_source_files(root, max_files):
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in _SKIP_DIRS)
        for name in sorted(filenames):
            if PurePosixPath(name).suffix.lower() in _SOURCE_EXTS:
                found.append(os.path.join(dirpath, name))
                if len(found) >= max_files:
                    return found
    return found

def scan_folder(path, *, require_all=True, allowed_licenses=None,
                 max_header_lines=30, max_files=200):
    """Audit every source file in a public artifact folder."""
    if not isinstance(max_files, int) or isinstance(max_files, bool) or max_files < 1:
        raise LicenseHdrError(f"max_files must be a positive int, got {max_files!r}")
    if not os.path.isdir(path):
        raise LicenseHdrError(f"not a directory: {path!r}")
    files = []
    for file_path in _iter_source_files(path, max_files):
        try:
            with open(file_path, encoding="utf-8", errors="replace") as handle:
                text = handle.read()
        except OSError as exc:
            files.append({"path": file_path, "ok": False, "license": None,
                          "issues": [_issue("missing_tag", f"cannot read: {exc}")]})
            continue
        result = check_header(text, filename=file_path,
                              allowed_licenses=allowed_licenses,
                              max_header_lines=max_header_lines)
        files.append(result)
    missing = [f["path"] for f in files if not f["ok"]]
    if not files:
        return {"schema": SCHEMA, "folder": str(path), "checked": 0, "ok": False,
                "files": [], "missing": [],
                "issues": [_issue("no_source_files", "folder has no source files to tag")]}
    return {"schema": SCHEMA, "folder": str(path), "checked": len(files),
            "ok": not missing if require_all else any(f["ok"] for f in files),
            "files": files, "missing": missing,
            "issues": [{"path": f["path"], **issue} for f in files for issue in f["issues"]]}


def check_file(path, **kwargs):
    """Check the header license tag of one source file."""
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            text = handle.read()
    except OSError as exc:
        raise LicenseHdrError(f"cannot read {path!r}: {exc}") from exc
    return check_header(text, filename=path, **kwargs)


def render_markdown(report):
    """Render a check_header/check_file/scan_folder report as Markdown."""
    if "files" in report:
        lines = [f"# License Header Audit ({report['schema']})", "",
                 f"- folder: `{report['folder']}`  checked: {report['checked']}  "
                 f"ok: {report['checked'] - len(report['missing']) if report['checked'] else 0}  "
                 f"missing: {len(report['missing'])}  ok: {report['ok']}", ""]
        for entry in report["files"]:
            label = entry["license"]["key"] if entry.get("license") else "no tag"
            status = "OK" if entry["ok"] else "BAD"
            lines.append(f"- [{status}] `{entry['path']}` — {label}")
        return "\n".join(lines) + "\n"
    label = report["license"]["key"] if report.get("license") else "no tag"
    status = "OK" if report["ok"] else "BAD"
    return (f"# License Header Audit ({report['schema']})\n\n"
            f"- [{status}] `{report.get('path', 'text')}` — {label}\n")


# Backwards-friendly alias: folder scans are the primary use.
check_folder = scan_folder
