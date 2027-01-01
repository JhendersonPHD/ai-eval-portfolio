#!/usr/bin/env python3
"""Pre-push consulting-scrub & zero-leak gate, pure and in-memory.

Distinct from ``site/oss-tools/pre_push_scrub_gate.py`` (file-based CLI):
this takes ``pages`` mapping a page name to its HTML and returns counts
per finding, so callers can gate a push without touching the filesystem.

Laws (case-insensitive unless noted): ``consulting`` word, standalone
``SOW``, ``href="...audit...html"`` links, ``audit*.html`` page names,
``GlassThorn`` / ``glass-thorn``, ``L2`` lane references (``L2-GlassThorn``
or ``lane 2`` only — bare ``L2/L3`` air-gap prose and ``L1-L2`` gate codes
are not leaks), and ``PrivateLaneBrand`` (case-sensitive, the
private lane brand). ``allowlist`` maps a page name to a set of kinds
that are legitimate prose there; default allows ``sow`` in
``phd-grant-eval-crosswalk.html`` (SOW = scope-of-work there).

Returns ``{"findings": [{"page", "kind", "count"}], "counts": {...},
"pages": n, "ok": bool}``; ``ok`` is True only with zero findings.
"""
from __future__ import annotations

import re

DEFAULT_ALLOWLIST = {"phd-grant-eval-crosswalk.html": {"sow"}}

_PATTERNS = [
    ("consulting", re.compile(r"\bconsulting\b", re.IGNORECASE)),
    ("sow", re.compile(r"\bSOW\b")),
    ("audit_link", re.compile(r'href="[^"]*audit[^"]*\.html"', re.IGNORECASE)),
    ("glassthorn", re.compile(r"glass[- ]?thorn", re.IGNORECASE)),
    ("l2_ref", re.compile(r"\bL2[-/]GlassThorn|\blane 2\b", re.IGNORECASE)),
    ("private_lane", re.compile(r"PrivateLaneBrand")),
]


def check_pre_push(pages: dict, allowlist: dict | None = None) -> dict:
    """Check pages; raises ValueError on non-dict/empty input."""
    if not isinstance(pages, dict) or not pages:
        raise ValueError("pages must be a non-empty dict of name -> HTML")
    allowed = DEFAULT_ALLOWLIST if allowlist is None else allowlist
    findings: list[dict] = []
    for name, html in pages.items():
        if not isinstance(html, str):
            raise ValueError(f"page {name!r} must be a string")
        page_allowed = set(allowed.get(str(name), set()))
        if re.match(r"audit.*\.html$", str(name), re.IGNORECASE) \
                and "audit_filename" not in page_allowed:
            findings.append({"page": name, "kind": "audit_filename", "count": 1})
        for kind, pattern in _PATTERNS:
            if kind in page_allowed:
                continue
            count = len(pattern.findall(html))
            if count:
                findings.append({"page": name, "kind": kind, "count": count})
    findings.sort(key=lambda f: (str(f["page"]), f["kind"]))
    counts: dict[str, int] = {}
    for finding in findings:
        counts[finding["kind"]] = counts.get(finding["kind"], 0) + finding["count"]
    return {"findings": findings, "counts": counts, "pages": len(pages),
            "ok": not findings}
