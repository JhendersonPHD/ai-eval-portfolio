"""Showcase asset naming checker (pure Python, stdlib only).

Enforces lowercase slug filenames for showcase posters/assets and a
consistent extension set across a batch or directory. A valid name is
``<slug>.<ext>`` where the slug is lowercase ``[a-z0-9]`` segments
joined by single hyphens and the extension is lowercase and in the
allowed set (default: png, jpg, jpeg, webp, svg, gif, mp4, webm).

Public API:
    validate_name(name, *, allowed_extensions=None) -> dict
    validate_batch(names, *, allowed_extensions=None) -> dict
    check_extension_consistency(names, *, allowed_extensions=None) -> dict
    audit_directory(path, *, allowed_extensions=None) -> dict
    render_markdown(report) -> str

Each name result is ``{"name", "ok", "issues"}`` where each issue is
``{"code", "message"}``. Codes: ``empty``, ``path_separator``,
``whitespace``, ``uppercase``, ``bad_characters``, ``empty_stem``,
``missing_extension``, ``extension_case``, ``unexpected_extension``,
``double_hyphen``, ``leading_hyphen``, ``trailing_hyphen``,
``double_dot``.
"""
import os
import re

SCHEMA = "l3-portfolio/ft7-poster-name-audit/v1"
DEFAULT_EXTENSIONS = ("png", "jpg", "jpeg", "webp", "svg", "gif", "mp4", "webm")
_SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_BAD_CHAR_RE = re.compile(r"[^a-z0-9._-]")


class PosterNameError(ValueError):
    """Raised for malformed inputs or allowed-extension sets."""


def _allowed(allowed_extensions):
    if allowed_extensions is None:
        return set(DEFAULT_EXTENSIONS)
    if isinstance(allowed_extensions, str) or not allowed_extensions:
        raise PosterNameError("allowed_extensions must be a non-empty iterable of strings")
    allowed = set()
    for ext in allowed_extensions:
        if not isinstance(ext, str) or not ext or ext != ext.lower() or ext.startswith("."):
            raise PosterNameError(f"allowed extension must be lowercase without dot: {ext!r}")
        allowed.add(ext)
    return allowed


def _issue(code, message):
    return {"code": code, "message": message}


def validate_name(name, *, allowed_extensions=None):
    """Validate one filename against slug + extension rules."""
    if not isinstance(name, str):
        raise PosterNameError(f"name must be a string, got {name!r}")
    allowed = _allowed(allowed_extensions)
    issues = []
    if not name.strip():
        return {"name": name, "ok": False, "issues": [_issue("empty", "filename is empty")]}
    if "/" in name or "\\" in name:
        issues.append(_issue("path_separator", "filename must not contain path separators"))
    if name != name.strip() or any(ch.isspace() for ch in name):
        issues.append(_issue("whitespace", "filename must not contain whitespace"))
    if any(ch.isupper() for ch in name):
        issues.append(_issue("uppercase", "filename must be lowercase"))
    if _BAD_CHAR_RE.search(name.lower()):
        issues.append(_issue("bad_characters", "only lowercase letters, digits, hyphens and one dot allowed"))
    if ".." in name:
        issues.append(_issue("double_dot", "filename must not contain consecutive dots"))
    stem, dot, ext = name.rpartition(".")
    if not dot:
        issues.append(_issue("missing_extension", "filename must have an extension"))
        stem, ext = name, ""
    if not stem:
        issues.append(_issue("empty_stem", "filename stem must not be empty"))
    else:
        if stem.startswith("-"):
            issues.append(_issue("leading_hyphen", "stem must not start with a hyphen"))
        if stem.endswith("-"):
            issues.append(_issue("trailing_hyphen", "stem must not end with a hyphen"))
        if "--" in stem:
            issues.append(_issue("double_hyphen", "stem must not contain consecutive hyphens"))
        if not _SLUG_RE.match(stem.lower()) and not any(
            i["code"] in ("uppercase", "bad_characters", "whitespace", "double_hyphen",
                          "leading_hyphen", "trailing_hyphen") for i in issues):
            issues.append(_issue("bad_characters", "stem must be lowercase slug segments joined by single hyphens"))
    if dot:
        if ext != ext.lower():
            issues.append(_issue("extension_case", "extension must be lowercase"))
        elif ext.lower() not in allowed:
            issues.append(_issue("unexpected_extension", f"extension {ext!r} not in allowed set {sorted(allowed)}"))
    return {"name": name, "ok": not issues, "issues": issues}


def validate_batch(names, *, allowed_extensions=None):
    """Validate a sequence of filenames and summarise the batch."""
    if not isinstance(names, (list, tuple)):
        raise PosterNameError("names must be a list or tuple of strings")
    allowed = _allowed(allowed_extensions)
    results = [validate_name(name, allowed_extensions=allowed) for name in names]
    return {
        "schema": SCHEMA,
        "total": len(results),
        "ok_count": sum(1 for r in results if r["ok"]),
        "bad_count": sum(1 for r in results if not r["ok"]),
        "results": results,
    }


def check_extension_consistency(names, *, allowed_extensions=None):
    """Report extension usage across a batch; ok when all are allowed."""
    allowed = _allowed(allowed_extensions)
    counts = {}
    for name in names:
        if isinstance(name, str) and "." in name:
            counts[name.rpartition(".")[2].lower()] = counts.get(name.rpartition(".")[2].lower(), 0) + 1
        else:
            counts["<none>"] = counts.get("<none>", 0) + 1
    unexpected = sorted(e for e in counts if e != "<none>" and e not in allowed)
    return {
        "schema": SCHEMA,
        "by_extension": counts,
        "unexpected": unexpected,
        "missing_extension_count": counts.get("<none>", 0),
        "ok": not unexpected and "<none>" not in counts,
    }


def audit_directory(path, *, allowed_extensions=None):
    """Audit regular files directly inside ``path`` (non-recursive)."""
    if not os.path.isdir(path):
        raise PosterNameError(f"not a directory: {path!r}")
    names = sorted(
        entry.name for entry in os.scandir(path)
        if entry.is_file(follow_symlinks=False)
    )
    batch = validate_batch(names, allowed_extensions=allowed_extensions)
    return {
        "schema": SCHEMA,
        "path": str(path),
        "total": batch["total"],
        "ok_count": batch["ok_count"],
        "bad_count": batch["bad_count"],
        "results": batch["results"],
        "extensions": check_extension_consistency(names, allowed_extensions=allowed_extensions),
    }


def render_markdown(report):
    """Render an audit_directory/validate_batch report as Markdown."""
    lines = [f"# Poster Name Audit ({report['schema']})", "",
             f"- total: {report['total']}  ok: {report['ok_count']}  bad: {report['bad_count']}", ""]
    for result in report["results"]:
        if result["ok"]:
            lines.append(f"- OK `{result['name']}`")
        else:
            codes = ", ".join(i["code"] for i in result["issues"])
            lines.append(f"- BAD `{result['name']}` ({codes})")
    return "\n".join(lines) + "\n"
