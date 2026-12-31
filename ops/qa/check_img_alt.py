#!/usr/bin/env python3
"""check_img_alt.py — image alt-text completeness linter (Markdown -> MD).

Wave 344 (et6_l7_repo_hygiene_and_tests): audits every image in Markdown
files — both `![alt](src)` syntax and HTML `<img>` tags — for the three
classic alt-text defects, with exact 1-based line numbers:

  missing-alt        HTML `<img>` with NO alt attribute at all (the browser
                     may fall back to announcing the filename);
  empty-alt          alt="" (or whitespace-only) WITHOUT a decorative marker
                     (aria-hidden="true", role="presentation", role="none").
                     WCAG 1.1.1: an empty alt IS the decorative marker —
                     anything without one must carry text;
  filename-only-alt  alt equals the src filename or stem (case-insensitive),
                     ends with a known image extension, or is a generic word
                     (image/img/photo/picture/screenshot/pic/graphic) — the
                     alt adds no information over the filename (WebAIM/ou.edu
                     alt-text guides).

Laws:
- Fenced code blocks (``` or ~~~) and inline code spans are stripped before
  scanning — syntax examples in docs are not content. Line numbers are
  preserved (stripped regions blanked in place).
- `[text](x.png)` is a LINK, not an image — not scanned.
- Decorative-marked empties count as `decorative_ok`, never findings.
- Single-line HTML tags only; single or double quoted attribute values.
- Per-file scope; findings sorted by (line, kind, src); totals aggregated.
- rc 0 = clean, 2 = findings, 1 = IO/usage error. NO CLOCK. Zero deps.

Usage:
  python3 check_img_alt.py <paths...> [--format md|json] [--out FILE]
  python3 check_img_alt.py <paths...> --check REPORT.md
      Drift mode (wave 345): re-render from the corpus and sha256-compare
      against the committed REPORT.md; rc 0 IDENTICAL, rc 1 DRIFT + diff.

Schema: l3-portfolio/check-img-alt/v1
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/check-img-alt/v1"

GENERIC_ALTS = frozenset(
    {"image", "img", "photo", "picture", "screenshot", "pic", "graphic"})
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".bmp",
              ".avif")
DECORATIVE_ROLES = frozenset({"presentation", "none"})

KIND_STAT_KEY = {"missing-alt": "missing_alt", "empty-alt": "empty_alt",
                 "filename-only-alt": "filename_only_alt"}

FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
INLINE_CODE_RE = re.compile(r"`[^`]*`")
MD_IMG_RE = re.compile(r"!\[([^\]]*)\]\(\s*([^)\s]+)[^)]*\)")
HTML_IMG_RE = re.compile(r"<img\b[^>]*>", re.IGNORECASE)


def _attr(tag: str, name: str) -> str | None:
    """Return the value of an HTML attribute (single or double quotes),
    or None when absent. Empty-string values return ""."""
    m = re.search(
        name + r"""\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>"'`]+))""",
        tag, re.IGNORECASE)
    if m is None:
        return None
    return m.group(1) if m.group(1) is not None else (
        m.group(2) if m.group(2) is not None else m.group(3))


def _is_decorative(tag: str) -> bool:
    aria = _attr(tag, "aria-hidden")
    if aria is not None and aria.strip().lower() == "true":
        return True
    role = _attr(tag, "role")
    return role is not None and role.strip().lower() in DECORATIVE_ROLES


def _filename_only(alt: str, src: str) -> bool:
    a = alt.strip().lower()
    if not a:
        return False
    if a in GENERIC_ALTS:
        return True
    base = src.rsplit("/", 1)[-1]
    stem = re.sub(r"\.[A-Za-z0-9]+$", "", base)
    if a == base.lower() or a == stem.lower():
        return True
    return a.endswith(IMAGE_EXTS)


def _strip_code(lines: list[str]) -> tuple[list[str], int]:
    """Blank out fenced code blocks and inline code spans, preserving
    line/column count. Returns (stripped_lines, stripped_line_count)."""
    out: list[str] = []
    fence: str | None = None
    stripped = 0
    for line in lines:
        m = FENCE_RE.match(line)
        if fence is None:
            if m is not None:
                fence = m.group(1)[0] * 3
                out.append("")
                stripped += 1
                continue
            cleaned = INLINE_CODE_RE.sub(
                lambda mm: " " * len(mm.group(0)), line)
            out.append(cleaned)
        else:
            out.append("")
            stripped += 1
            if m is not None and m.group(1)[0] == fence[0]:
                fence = None
    return out, stripped


def scan_text(text: str) -> tuple[list[dict], dict]:
    """Audit one file's text. Returns (findings, file_stats)."""
    lines = text.splitlines()
    stripped_lines, _ = _strip_code(lines)
    findings: list[dict] = []
    stats = {"images_total": 0, "missing_alt": 0, "empty_alt": 0,
             "filename_only_alt": 0, "decorative_ok": 0}

    def record(kind: str, line: int, alt, src: str) -> None:
        findings.append({"line": line, "kind": kind, "alt": alt, "src": src})
        stats[KIND_STAT_KEY[kind]] += 1

    for idx, line in enumerate(stripped_lines):
        lineno = idx + 1
        for m in MD_IMG_RE.finditer(line):
            alt, src = m.group(1), m.group(2)
            stats["images_total"] += 1
            if alt.strip() == "":
                record("empty-alt", lineno, alt, src)
            elif _filename_only(alt, src):
                record("filename-only-alt", lineno, alt, src)
        for m in HTML_IMG_RE.finditer(line):
            tag = m.group(0)
            stats["images_total"] += 1
            src = _attr(tag, "src") or ""
            alt = _attr(tag, "alt")
            if alt is None:
                record("missing-alt", lineno, None, src)
            elif alt.strip() == "":
                if _is_decorative(tag):
                    stats["decorative_ok"] += 1
                else:
                    record("empty-alt", lineno, alt, src)
            elif _filename_only(alt, src):
                record("filename-only-alt", lineno, alt, src)

    findings.sort(key=lambda f: (f["line"], f["kind"], f["src"]))
    return findings, stats


def _walk(paths: list[Path]) -> list[Path]:
    files: list[Path] = []
    for p in paths:
        if p.is_dir():
            files.extend(sorted(p.rglob("*.md")))
        elif p.is_file():
            files.append(p)
    return files


def audit(paths: list[Path]) -> dict:
    files = _walk(paths)
    file_reports = []
    totals = {"files_scanned": len(files), "images_total": 0,
              "missing_alt": 0, "empty_alt": 0, "filename_only_alt": 0,
              "decorative_ok": 0}
    for f in files:
        text = f.read_text(encoding="utf-8")
        findings, stats = scan_text(text)
        file_reports.append({"file": str(f), "findings": findings,
                             **stats})
        for k in totals:
            if k != "files_scanned":
                totals[k] += stats.get(k, 0)
    return {"schema": SCHEMA, **totals, "files": file_reports}


def render_md(result: dict) -> str:
    lines = [
        "# check-img-alt.md",
        "",
        "schema: %s" % result["schema"],
        "",
        "files_scanned: %d" % result["files_scanned"],
        "images_total: %d" % result["images_total"],
        "missing_alt: %d" % result["missing_alt"],
        "empty_alt: %d" % result["empty_alt"],
        "filename_only_alt: %d" % result["filename_only_alt"],
        "decorative_ok: %d" % result["decorative_ok"],
        "",
        "## Findings",
        "",
    ]
    if result["missing_alt"] + result["empty_alt"] \
            + result["filename_only_alt"] == 0:
        lines.append("_(none — every image carries informative alt text"
                     " or a decorative marker)_")
    for fr in result["files"]:
        for f in fr["findings"]:
            alt = "(no alt attribute)" if f["alt"] is None \
                else 'alt="%s"' % f["alt"]
            lines.append("- `%s:%d` **%s**: %s src=`%s`"
                         % (fr["file"], f["line"], f["kind"], alt, f["src"]))
    lines.append("")
    lines.append("## Per-file totals")
    lines.append("")
    for fr in result["files"]:
        if fr["images_total"] or fr["findings"]:
            lines.append("- `%s`: images=%d missing=%d empty=%d "
                         "filename_only=%d decorative_ok=%d"
                         % (fr["file"], fr["images_total"], fr["missing_alt"],
                            fr["empty_alt"], fr["filename_only_alt"],
                            fr["decorative_ok"]))
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Image alt-text completeness linter (Markdown -> MD).")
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
        print("check-img-alt: no such path: %s" % ", ".join(missing),
              file=sys.stderr)
        return 1

    result = audit(args.paths)
    rendered = (render_md(result) if args.format == "md"
                else json.dumps(result, indent=2, sort_keys=True) + "\n")
    if args.check is not None:
        if not args.check.exists():
            print("check-img-alt: --check target missing: %s" % args.check,
                  file=sys.stderr)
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

    findings = result["missing_alt"] + result["empty_alt"] \
        + result["filename_only_alt"]
    return 2 if findings else 0


if __name__ == "__main__":
    sys.exit(main())