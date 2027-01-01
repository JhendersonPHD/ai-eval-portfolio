"""Public license header auditor (pure Python, stdlib only).

Checks that public artifact directories declare an explicit OSS
license tag, consistently across three places that must agree:

  * structured metadata (``license`` / ``license_tag`` field),
  * a ``LICENSE*`` file in the directory (or a ``license_file`` name),
  * an ``SPDX-License-Identifier:`` (or ``License:``) header in
    source files, when ``require_header`` is set.

Distinct from ``repo_stat_badges.normalize_license`` (badge rendering):
this module audits declarations and cross-checks them.

Public API:
    normalize_license(value) -> {key, label, known}
    extract_header_license(text, *, max_header_lines=30) -> str | None
    check_entry(entry, **kwargs) -> dict
    check_entries(entries, **kwargs) -> dict
    scan_directory(path, **kwargs) -> dict
    check_source_file(path, **kwargs) -> dict
    render_header(license, *, style="python") -> str
    render_markdown(report) -> str

Issue codes: ``missing_license``, ``unknown_license``,
``non_oss_license``, ``missing_license_file``, ``header_mismatch``,
``missing_header``, ``air_gap``.
"""
import json
import os
import re
from pathlib import PurePosixPath

SCHEMA = "l3-portfolio/ft7-repo-license/v1"

_LICENSES = {
    "mit": ("mit", "MIT"), "apache-2.0": ("apache-2.0", "Apache-2.0"),
    "apache 2.0": ("apache-2.0", "Apache-2.0"), "apache2": ("apache-2.0", "Apache-2.0"),
    "apache-2.0-only": ("apache-2.0", "Apache-2.0"),
    "bsd-3-clause": ("bsd-3-clause", "BSD-3-Clause"), "bsd3": ("bsd-3-clause", "BSD-3-Clause"),
    "bsd-2-clause": ("bsd-2-clause", "BSD-2-Clause"), "bsd2": ("bsd-2-clause", "BSD-2-Clause"),
    "gpl-3.0": ("gpl-3.0", "GPL-3.0"), "gplv3": ("gpl-3.0", "GPL-3.0"),
    "gpl-3.0-only": ("gpl-3.0", "GPL-3.0"), "gpl-2.0": ("gpl-2.0", "GPL-2.0"),
    "gplv2": ("gpl-2.0", "GPL-2.0"), "gpl-2.0-only": ("gpl-2.0", "GPL-2.0"),
    "lgpl-3.0": ("lgpl-3.0", "LGPL-3.0"), "lgplv3": ("lgpl-3.0", "LGPL-3.0"),
    "isc": ("isc", "ISC"), "unlicense": ("unlicense", "Unlicense"),
    "proprietary": ("proprietary", "Proprietary"),
    "no license": ("no-license", "No License"), "none": ("no-license", "No License"),
    "": ("no-license", "No License"),
}
_NON_OSS = {"proprietary", "no-license"}
_LICENSE_KEYS = ("license", "license_tag", "license_id", "spdx")
_FILE_KEYS = ("license_file", "license_path", "license_filename")
_HEADER_KEYS = ("header_license", "header", "spdx_header")
_ID_KEYS = ("id", "name", "path", "slug", "repo")
_SPDX_RE = re.compile(r"SPDX-License-Identifier\s*:\s*([^\s#*]+)", re.I)
_LICENSE_LINE_RE = re.compile(r"^\s*(?:[#/*>\-]\s*)*?License\s*:\s*(.+?)\s*$", re.I | re.M)
_UNDER_RE = re.compile(r"under the ([A-Za-z0-9.+\- ]+?)(?:\s+License)?\s*(?:\.|$)", re.I)
_AIRGAP_RE = re.compile(r"\bL2\b|GlassThorn", re.I)
_SOURCE_EXTS = {".py", ".js", ".ts", ".mjs", ".cjs", ".sh", ".rb", ".go",
                ".rs", ".java", ".c", ".h", ".cpp", ".html", ".md"}
_SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".hg"}


class LicenseChkError(ValueError):
    """Raised for malformed inputs or invalid options."""


def _first_present(mapping, keys):
    for key in keys:
        if mapping.get(key) is not None:
            return mapping[key]
    return None


def _issue(code, message, severity="error"):
    return {"code": code, "message": message, "severity": severity}


def normalize_license(value):
    """Canonicalize a license string to ``{key, label, known}``."""
    if not isinstance(value, str) or not value.strip():
        raise LicenseChkError(f"license must be a non-empty string, got {value!r}")
    cleaned = value.strip()
    if cleaned.lower() in _LICENSES:
        key, label = _LICENSES[cleaned.lower()]
        return {"key": key, "label": label, "known": True}
    key = re.sub(r"[^a-z0-9]+", "-", cleaned.lower()).strip("-")
    if not key:
        raise LicenseChkError(f"license has no usable token: {value!r}")
    return {"key": key, "label": cleaned, "known": False}


def extract_header_license(text, *, max_header_lines=30):
    """Find the license declared in the first *max_header_lines* lines.

    Prefers ``SPDX-License-Identifier:``; falls back to a ``License:``
    line or ``under the <Name> License`` prose. Returns None if absent.
    """
    if not isinstance(text, str):
        raise LicenseChkError(f"text must be a string, got {text!r}")
    if not isinstance(max_header_lines, int) or isinstance(max_header_lines, bool) \
            or max_header_lines < 1:
        raise LicenseChkError(
            f"max_header_lines must be a positive int, got {max_header_lines!r}")
    header = "\n".join(text.splitlines()[:max_header_lines])
    match = _SPDX_RE.search(header)
    if match:
        return match.group(1).strip()
    match = _LICENSE_LINE_RE.search(header)
    if match:
        return match.group(1).strip().strip("`\"'").rstrip("*/").strip()
    match = _UNDER_RE.search(header)
    if match:
        return match.group(1).strip()
    return None


def _validate_allowed(allowed_licenses):
    if allowed_licenses is None:
        return None
    if isinstance(allowed_licenses, (str, bytes)) or not isinstance(allowed_licenses, (list, tuple, set)):
        raise LicenseChkError("allowed_licenses must be a list/tuple/set of license strings")
    keys = set()
    for value in allowed_licenses:
        keys.add(normalize_license(value)["key"])
    return keys


def check_entry(entry, *, allowed_licenses=None, require_license_file=True,
                require_header=False, max_header_lines=30):
    """Check one artifact/repo entry dict; return ``{schema, ok, issues, normalized}``."""
    if not isinstance(entry, dict):
        raise LicenseChkError(f"entry must be a dict: {entry!r}")
    allowed = _validate_allowed(allowed_licenses)
    ident = _first_present(entry, _ID_KEYS)
    raw_license = _first_present(entry, _LICENSE_KEYS)
    raw_file = _first_present(entry, _FILE_KEYS)
    header_raw = _first_present(entry, _HEADER_KEYS)
    issues = []
    if isinstance(ident, str) and _AIRGAP_RE.search(ident):
        issues.append(_issue("air_gap", f"id breaks the strict L3 air-gap: {ident!r}"))

    normalized_license = None
    if raw_license is None or (isinstance(raw_license, str) and not raw_license.strip()):
        issues.append(_issue("missing_license", "entry declares no license tag"))
    else:
        try:
            normalized_license = normalize_license(raw_license)
        except LicenseChkError as exc:
            issues.append(_issue("missing_license", str(exc)))
        else:
            if not normalized_license["known"]:
                issues.append(_issue("unknown_license",
                                     f"unrecognized license: {raw_license!r}",
                                     severity="warning"))
            if normalized_license["key"] in _NON_OSS:
                issues.append(_issue("non_oss_license",
                                     f"license is not OSS: {normalized_license['label']}"))
            if allowed is not None and normalized_license["key"] not in allowed:
                issues.append(_issue("unknown_license",
                                     f"license {normalized_license['label']} not in allowed set"))

    license_file = None
    if raw_file is not None:
        if not isinstance(raw_file, str) or not raw_file.strip():
            issues.append(_issue("missing_license_file", "license_file is present but empty"))
        else:
            license_file = PurePosixPath(raw_file.strip().replace("\\", "/")).name
            if not license_file.upper().startswith("LICENSE"):
                issues.append(_issue("missing_license_file",
                                     f"license_file should start with LICENSE: {license_file!r}"))
    elif require_license_file:
        issues.append(_issue("missing_license_file", "entry names no LICENSE file"))

    header_license = None
    if isinstance(header_raw, str) and header_raw.strip():
        try:
            header_license = normalize_license(header_raw)["key"]
        except LicenseChkError:
            header_license = None
    elif isinstance(header_raw, str) and not header_raw.strip():
        header_license = ""
    if require_header and not header_license:
        issues.append(_issue("missing_header", "no SPDX / License header declared"))
    if header_license and normalized_license \
            and header_license != normalized_license["key"]:
        issues.append(_issue("header_mismatch",
                             f"header {header_license} != declared {normalized_license['key']}"))

    return {"schema": SCHEMA,
            "ok": not any(i["severity"] == "error" for i in issues),
            "issues": issues,
            "normalized": {
                "id": ident if isinstance(ident, str) else None,
                "license": normalized_license,
                "license_file": license_file,
                "header_license": header_license or None}}


def check_entries(entries, **kwargs):
    """Check a list (or ``{entries|repos|artifacts|items}`` wrapper)."""
    if isinstance(entries, dict):
        entries = next((entries[k] for k in ("entries", "repos", "artifacts", "items")
                        if isinstance(entries.get(k), list)), None)
    if not isinstance(entries, (list, tuple)):
        raise LicenseChkError("entries must be a list or a {entries|repos|artifacts|items} wrapper")
    results = [check_entry(entry, **kwargs) for entry in entries]
    return {"schema": SCHEMA, "checked": len(results),
            "ok": all(r["ok"] for r in results), "entries": results,
            "issues": [{"index": i, **issue} for i, r in enumerate(results)
                       for issue in r["issues"]]}


def _declared_from_manifests(directory):
    """Best-effort license from pyproject.toml / package.json / README.md."""
    try:
        import tomllib
    except ImportError:  # pragma: no cover - Python < 3.11
        tomllib = None
    pyproject = os.path.join(directory, "pyproject.toml")
    if tomllib is not None and os.path.isfile(pyproject):
        try:
            with open(pyproject, "rb") as handle:
                data = tomllib.load(handle)
            value = data.get("project", {}).get("license")
            if isinstance(value, dict):
                value = value.get("text") or value.get("file")
            if isinstance(value, str) and value.strip():
                return value.strip()
        except (OSError, ValueError):
            pass
    package_json = os.path.join(directory, "package.json")
    if os.path.isfile(package_json):
        try:
            with open(package_json, encoding="utf-8") as handle:
                value = json.load(handle).get("license")
            if isinstance(value, str) and value.strip():
                return value.strip()
            if isinstance(value, dict) and isinstance(value.get("type"), str):
                return value["type"].strip()
        except (OSError, ValueError):
            pass
    readme = os.path.join(directory, "README.md")
    if os.path.isfile(readme):
        try:
            with open(readme, encoding="utf-8", errors="replace") as handle:
                found = extract_header_license(handle.read(), max_header_lines=200)
            if found:
                return found
        except OSError:
            pass
    return None


def scan_directory(path, *, allowed_licenses=None, require_header=False,
                   max_header_lines=30, max_files=200):
    """Audit a public artifact directory on disk.

    Checks for a ``LICENSE*`` file, a declared license in
    pyproject.toml / package.json / README, and (when
    ``require_header``) SPDX headers in top-level source files.
    """
    if not isinstance(max_files, int) or isinstance(max_files, bool) or max_files < 1:
        raise LicenseChkError(f"max_files must be a positive int, got {max_files!r}")
    if not os.path.isdir(path):
        raise LicenseChkError(f"not a directory: {path!r}")
    license_files = sorted(
        name for name in os.listdir(path)
        if name.upper().startswith("LICENSE") and os.path.isfile(os.path.join(path, name)))
    declared = _declared_from_manifests(path)
    entry = {"id": os.path.basename(os.path.abspath(path)) or str(path),
             "license": declared,
             "license_file": license_files[0] if license_files else None}
    header_licenses = []
    scanned = 0
    for root, dirs, files in os.walk(path):
        dirs[:] = sorted(d for d in dirs if d not in _SKIP_DIRS)
        for name in sorted(files):
            if scanned >= max_files:
                break
            if PurePosixPath(name).suffix.lower() not in _SOURCE_EXTS:
                continue
            full = os.path.join(root, name)
            try:
                with open(full, encoding="utf-8", errors="replace") as handle:
                    found = extract_header_license(handle.read(),
                                                   max_header_lines=max_header_lines)
            except OSError:
                continue
            scanned += 1
            if found:
                header_licenses.append({"file": os.path.relpath(full, path),
                                        "license": found})
        if scanned >= max_files:
            break
    if header_licenses:
        entry["header_license"] = header_licenses[0]["license"]
    result = check_entry(entry, allowed_licenses=allowed_licenses,
                         require_license_file=True, require_header=require_header,
                         max_header_lines=max_header_lines)
    result["path"] = str(path)
    result["license_files"] = license_files
    result["header_licenses"] = header_licenses
    result["files_scanned"] = scanned
    return result


def check_source_file(path, *, max_header_lines=30):
    """Check the license header of one source file."""
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            text = handle.read()
    except OSError as exc:
        raise LicenseChkError(f"cannot read {path!r}: {exc}") from exc
    found = extract_header_license(text, max_header_lines=max_header_lines)
    normalized = None
    if found:
        try:
            normalized = normalize_license(found)
        except LicenseChkError:
            normalized = None
    return {"schema": SCHEMA, "path": str(path),
            "ok": normalized is not None,
            "issues": [] if normalized is not None else [
                _issue("missing_header", "no SPDX / License header in first "
                                         f"{max_header_lines} lines")],
            "license": normalized}


def render_header(license, *, style="python"):
    """Render a one-line license header for *style* (python/js/hash/html/plain)."""
    normalized = normalize_license(license)
    line = f"SPDX-License-Identifier: {normalized['label']}"
    if style == "python" or style == "hash":
        return f"# {line}\n"
    if style == "js":
        return f"// {line}\n"
    if style == "html":
        return f"<!-- {line} -->\n"
    if style == "plain":
        return f"{line}\n"
    raise LicenseChkError(f"unknown header style: {style!r}")


def render_markdown(report):
    """Render a check_entries / scan_directory report as Markdown."""
    if "entries" in report:
        lines = [f"# Repo License Audit ({report['schema']})", "",
                 f"- entries checked: {report['checked']}  ok: "
                 f"{sum(1 for e in report['entries'] if e['ok'])}  "
                 f"bad: {sum(1 for e in report['entries'] if not e['ok'])}", ""]
        for entry in report["entries"]:
            label = entry["normalized"].get("id") or "unnamed"
            lic = entry["normalized"].get("license")
            lic_text = lic["label"] if lic else "none"
            if entry["ok"]:
                lines.append(f"- OK `{label}` ({lic_text})")
            else:
                codes = ", ".join(i["code"] for i in entry["issues"])
                lines.append(f"- BAD `{label}` ({lic_text}: {codes})")
    else:
        lines = [f"# Repo License Audit ({report['schema']})", "",
                 f"- path: `{report.get('path', '?')}`  ok: {report['ok']}  "
                 f"license files: {', '.join(report.get('license_files', [])) or 'none'}  "
                 f"files scanned: {report.get('files_scanned', 0)}", ""]
        for issue in report["issues"]:
            lines.append(f"- {issue['code']}: {issue['message']}")
        for header in report.get("header_licenses", []):
            lines.append(f"- header `{header['file']}`: {header['license']}")
    return "\n".join(lines) + "\n"
