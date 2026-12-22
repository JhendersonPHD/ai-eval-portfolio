#!/usr/bin/env python3
r"""check_link_rel.py — external-link rel/target security linter (HTML -> MD).

Audits every <a> opening tag with target=_blank (case-insensitive) across
local HTML files and flags the classic reverse-tabnabbing security gap:
blank-target links whose rel attribute is missing noopener and/or noreferrer.

Law (cited 2026-12-22, MDN <a target> + web.dev reverse-tabnabbing):
- A target=_blank link without rel=noopener hands the opened page a
  window.opener reference — it can then navigate the ORIGINAL tab
  ("tabnabbing"). rel=noreferrer additionally suppresses the Referer header.
- House convention: every target=_blank link carries rel="noopener noreferrer".

Findings (per offending tag, sorted by (line, kind)):
- missing-rel:      target=_blank with no rel attribute at all
- missing-noopener: rel present but no "noopener" token (case-insensitive)
- missing-referrer: rel present but no "noreferrer" token

Scope law: single-line tags only (same law as check_img_alt.py and
check_heading_order.py) — an <a> tag wrapped across lines is not seen.
HTML comments are stripped with line numbers preserved; <a> tags inside
comments are counted separately as links_in_comments. Multiple <a> tags
on one line are all audited.

Schema: l3-portfolio/check-link-rel/v1. rc: 0 clean / 2 findings / 1 error.
NO CLOCK (drift-stable). --out / --format json / --check drift mode.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/check-link-rel/v1"

KIND_STAT_KEY = {"missing-rel": "missing_rel",
                 "missing-noopener": "missing_noopener",
                 "missing-referrer": "missing_referrer"}

ANCHOR_RE = re.compile(r"<a(?=[\s>])[^>]*>", re.IGNORECASE)
COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
ATTR_RE = re.compile(
    r"""([A-Za-z_:][-A-Za-z0-9_:.]*)\s*=\s*("[^"]*"|'[^']*'|[^\s"'`=<>]+)""")


def _strip_comments(text: str) -> tuple[str, int]:
    """Blank HTML comments, preserving line numbers (newlines kept).
    Returns (stripped_text, links_hidden_in_comments)."""
    hidden = 0

    def repl(m: re.Match) -> str:
        nonlocal hidden
        hidden += len(ANCHOR_RE.findall(m.group(0)))
        return re.sub(r"[^\n]", " ", m.group(0))

    return COMMENT_RE.sub(repl, text), hidden


def _attrs(tag: str) -> dict:
    """Extract attributes from an <a ...> tag text: lowercased names,
    quotes stripped. Duplicate attrs: first wins (HTML parser behaviour)."""
    out: dict = {}
    for m in ATTR_RE.finditer(tag):
        name = m.group(1).lower()
        if name not in out:
            value = m.group(2)
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            out[name] = value
    return out


def scan_text(text: str) -> tuple[list[dict], dict]:
    """Audit one file's text. Returns (findings, file_stats)."""
    stripped, hidden = _strip_comments(text)
    findings: list[dict] = []
    stats = {"links_total": 0, "target_blank_total": 0, "missing_rel": 0,
             "missing_noopener": 0, "missing_referrer": 0,
             "links_in_comments": hidden}

    def record(kind: str, line: int, detail: str) -> None:
        findings.append({"line": line, "kind": kind, "detail": detail})
        stats[KIND_STAT_KEY[kind]] += 1

    for idx, line in enumerate(stripped.splitlines()):
        lineno = idx + 1
        for m in ANCHOR_RE.finditer(line):
            stats["links_total"] += 1
            attrs = _attrs(m.group(0))
            if attrs.get("target", "").lower() != "_blank":
                continue
            stats["target_blank_total"] += 1
            href = attrs.get("href", "(no href)")
            if "rel" not in attrs:
                record("missing-rel", lineno,
                       'target=_blank with no rel (href=%s)' % href)
                continue
            rel_tokens = set(attrs["rel"].lower().split())
            if "noopener" not in rel_tokens:
                record("missing-noopener", lineno,
                       'rel lacks noopener (href=%s, rel="%s")'
                       % (href, attrs["rel"]))
            if "noreferrer" not in rel_tokens:
                record("missing-referrer", lineno,
                       'rel lacks noreferrer (href=%s, rel="%s")'
                       % (href, attrs["rel"]))
    findings.sort(key=lambda f: (f["line"], f["kind"]))
    return findings, stats


def _walk(paths: list[Path]) -> list[Path]:
    files: list[Path] = []
    for p in paths:
        if p.is_dir():
            files.extend(sorted(list(p.rglob("*.html")) + list(p.rglob("*.htm"))))
        elif p.is_file():
            files.append(p)
    return files


def audit(paths: list[Path]) -> dict:
    files = _walk(paths)
    file_reports = []
    totals = {"files_scanned": len(files), "links_total": 0,
              "target_blank_total": 0, "missing_rel": 0, "missing_noopener": 0,
              "missing_referrer": 0, "links_in_comments": 0}
    for f in files:
        text = f.read_text(encoding="utf-8", errors="replace")
        findings, stats = scan_text(text)
        file_reports.append({"file": str(f), "findings": findings,
                             **stats})
        for k in totals:
            if k != "files_scanned":
                totals[k] += stats.get(k, 0)
    return {"schema": SCHEMA, **totals, "files": file_reports}


def render_md(result: dict) -> str:
    lines = [
        "# check-link-rel.md",
        "",
        "schema: %s" % result["schema"],
        "",
        "files_scanned: %d" % result["files_scanned"],
        "links_total: %d" % result["links_total"],
        "target_blank_total: %d" % result["target_blank_total"],
        "missing_rel: %d" % result["missing_rel"],
        "missing_noopener: %d" % result["missing_noopener"],
        "missing_referrer: %d" % result["missing_referrer"],
        "links_in_comments: %d" % result["links_in_comments"],
        "",
        "## Findings",
        "",
    ]
    findings_total = (result["missing_rel"] + result["missing_noopener"]
                      + result["missing_referrer"])
    if findings_total == 0:
        lines.append("_(none — every target=_blank link carries"
                     ' rel="noopener noreferrer")_')
    for fr in result["files"]:
        for f in fr["findings"]:
            lines.append("- `%s:%d` **%s**: %s"
                         % (fr["file"], f["line"], f["kind"], f["detail"]))
    lines.append("")
    lines.append("## Per-file totals")
    lines.append("")
    for fr in result["files"]:
        if fr["target_blank_total"] or fr["findings"]:
            lines.append("- `%s`: links=%d blank=%d missing_rel=%d"
                         " missing_noopener=%d missing_referrer=%d"
                         % (fr["file"], fr["links_total"],
                            fr["target_blank_total"], fr["missing_rel"],
                            fr["missing_noopener"], fr["missing_referrer"]))
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="External-link rel/target security linter (HTML -> MD).")
    ap.add_argument("paths", nargs="+", type=Path)
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--check", type=Path, default=None,
                    help="drift mode: re-render and sha256-compare against "
                         "this committed report; rc 0 identical, rc 1 drift "
                         "+ unified diff")
    args = ap.parse_args(argv)

    missing = [str(p) for p in args.paths if not p.exists()]
    if missing:
        print("check-link-rel: no such path: %s" % ", ".join(missing),
              file=sys.stderr)
        return 1

    result = audit(args.paths)
    rendered = (render_md(result) if args.format == "md"
                else json.dumps(result, indent=2, sort_keys=True) + "\n")
    if args.check is not None:
        if not args.check.exists():
            print("check-link-rel: --check target missing: %s"
                  % args.check, file=sys.stderr)
            return 1
        old = args.check.read_text(encoding="utf-8")
        old_sha = hashlib.sha256(old.encode("utf-8")).hexdigest()
        new_sha = hashlib.sha256(rendered.encode("utf-8")).hexdigest()
        if old == rendered:
            print("IDENTICAL sha256=%s" % new_sha)
            return 0
        sys.stdout.write("".join(difflib.unified_diff(
            old.splitlines(keepends=True),
            rendered.splitlines(keepends=True),
            fromfile="%s (committed)" % args.check,
            tofile="re-render")))
        print("DRIFT sha_committed=%s sha_rerender=%s" % (old_sha, new_sha))
        return 1
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)

    findings = (result["missing_rel"] + result["missing_noopener"]
                + result["missing_referrer"])
    return 2 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
