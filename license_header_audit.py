"""MIT license header auditor (pure Python, stdlib only).

Checks OSS eval tool folders carry an MIT ``LICENSE`` file and that
Python modules carry clean attribution headers, in the fleet's
convention: the module docstring names the tool ``(MIT-licensed,
L3 Portfolio)``. Inputs are in-memory ``{relative_path: text}`` maps,
so callers can audit a folder without touching the filesystem.

Laws:

* ``LICENSE`` must exist and be MIT: first line ``MIT License``,
  a ``Copyright (c)`` line, ``Permission is hereby granted``, and
  ``THE SOFTWARE IS PROVIDED "AS IS"``.
* Every ``*.py`` file must mention ``MIT`` within its first 15 lines
  (docstring or comment header), must not carry placeholder markers
  (``TODO``, ``TBD``, ``XXX``) in that header, and must keep the
  strict L3 air-gap (no ``L2`` / ``GlassThorn``) in the header.
* Non-Python files are ignored by the header law.

Returns ``{"findings": [{"file", "kind", "detail"}], "ok": bool,
"files": n}``; findings sorted by file then kind.
"""
import re

_HEADER_LINES = 15
_PLACEHOLDERS = ("TODO", "TBD", "XXX")


def is_mit_license(text):
    """True when text is the standard MIT license body."""
    if not isinstance(text, str) or not text.strip():
        return False
    lines = text.strip().splitlines()
    return (lines[0].strip() == "MIT License"
            and re.search(r"Copyright \(c\)", text) is not None
            and "Permission is hereby granted" in text
            and 'THE SOFTWARE IS PROVIDED "AS IS"' in text)


def audit_header(source, filename="module.py"):
    """Audit one Python module's attribution header (first 15 lines)."""
    if not isinstance(source, str):
        raise ValueError("source must be a string")
    header = "\n".join(source.splitlines()[:_HEADER_LINES])
    findings = []
    if "MIT" not in header:
        findings.append({"file": filename, "kind": "missing_mit",
                         "detail": "no MIT attribution in first 15 lines"})
    for marker in _PLACEHOLDERS:
        if re.search(rf"\b{marker}\b", header):
            findings.append({"file": filename, "kind": "placeholder_header",
                             "detail": f"{marker} placeholder in header"})
    if re.search(r"\bL2\b|GlassThorn", header, re.I):
        findings.append({"file": filename, "kind": "air_gap_header",
                         "detail": "L2/GlassThorn reference in header"})
    return findings


def audit_tool_folder(files):
    """Audit a ``{relative_path: text}`` map as one OSS tool folder."""
    if not isinstance(files, dict) or not files:
        raise ValueError("files must be a non-empty dict of path -> text")
    findings = []
    license_text = None
    for path, text in files.items():
        if not isinstance(text, str):
            raise ValueError(f"file {path!r} must be a string")
        if path.rsplit("/", 1)[-1] == "LICENSE":
            license_text = text
    if license_text is None:
        findings.append({"file": "LICENSE", "kind": "missing_license",
                         "detail": "no LICENSE file in folder"})
    elif not is_mit_license(license_text):
        findings.append({"file": "LICENSE", "kind": "not_mit",
                         "detail": "LICENSE is not the standard MIT text"})
    for path, text in files.items():
        if path.endswith(".py"):
            findings.extend(audit_header(text, filename=path))
    findings.sort(key=lambda f: (f["file"], f["kind"]))
    return {"findings": findings, "ok": not findings, "files": len(files)}
