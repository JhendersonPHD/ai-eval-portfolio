#!/usr/bin/env python3
"""a11y_alt_text_chk_cli.py — missing / generic image alt audit (HTML + Markdown).

Pure stdlib, deterministic, NO CLOCK, NO NETWORK. Schema
``l3-portfolio/a11y-alt-text/v1``.

WHY THIS TOOL EXISTS (sibling delta, verified by reading the shipped alt
tools before designing a law):

  * ``tools/check_alt_text_quality.py`` (schema alt-text-quality/v1) owns the
    per-``<img>`` CONTENT axis for ONE HTML file: missing, whitespace-only,
    generic word, filename, >125 chars, redundant prefix.
  * ``tools/alt_text_coverage.py`` owns HTML+SVG coverage (inline SVG
    ``<title>``/aria-label) with a 300-char ceiling.
  * ``tools/portfolio_img_alt_cli.py`` owns alt IN CONTEXT across a corpus
    (stem length, near-duplicate alt) — ``--pattern`` is ``*.html`` only.
  * ``tools/chart_alt_text_coverage.py`` audits a JSON figure MANIFEST, not
    pages.
  * ``check_md_citation_links.py`` lints Markdown LINKS, never images.

Nothing in ``tools/`` reads Markdown image syntax at all, and nothing scores
a page's descriptive-alt COVERAGE as a gate. This tool unifies HTML pages
and Markdown pages (inline ``![alt](src)``, reference ``![alt][ref]``, and
inline ``<img>`` inside Markdown) behind one law set, counts decorative
images separately from covered ones, and turns coverage into a floor
(``--min-coverage``) so a page of decorative-only images fails even though
it has zero findings.

Laws (findings, exit 1):
  M1 alt_missing      <img> has no alt attribute at all (WCAG 1.1.1)
  M2 alt_empty        alt present but whitespace-only; in Markdown an EMPTY
                      alt is also M2 (Markdown has no decorative marker,
                      so ``![]()`` is an omission, not a decision — exempt
                      with --allow-empty-md). In HTML ``alt=""`` is the
                      spec's decorative marker and is NOT a finding.
  G1 alt_generic      normalized alt is a bare generic noun, optionally
                      numbered ("photo", "Image 2", "chart_3", "icon-1")
  G2 alt_filename     alt is an image file name, or equals the src basename
  V1 alt_oversized    alt longer than --max-alt-chars (default 125)
  R1 alt_redundant    alt opens with "image of" / "photo showing" / ... —
                      the screen reader already announces the element
  D1 alt_duplicate    one alt reused for DIFFERENT src values in one file
Decorative exemptions (counted, never findings): ``alt=""``, bare ``alt``,
``aria-hidden="true"``, ``role="presentation"|"none"``, ``data:`` src.

Exit 0 clean / 1 findings or coverage below --min-coverage / 2 bad input
(missing path, nothing matched, protected output path, unwritable --out).
Deterministic: sorted paths, stable finding order (line, then code).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from html.parser import HTMLParser

SCHEMA = "l3-portfolio/a11y-alt-text/v1"
VERSION = "1.0.0"

DEFAULT_EXTS = (".html", ".htm", ".md", ".markdown")
SKIP_DIRS = frozenset({".git", "node_modules", "__pycache__", ".venv", "venv",
                       "_site", "dist", "build", ".tox", ".mypy_cache"})
MD_EXTS = frozenset({".md", ".markdown"})

IMG_EXT_RE = re.compile(r"\.(?:png|jpe?g|gif|svg|webp|avif|bmp|ico|tiff?)$", re.I)
GENERIC_RE = re.compile(
    r"^(?:image|photo|picture|pic|icon|logo|chart|graph|figure|diagram|"
    r"screenshot|graphic|thumbnail|thumb|banner|placeholder|spacer|img|alt|"
    r"test|untitled)[\s._-]*\d*$", re.I)
REDUNDANT_RE = re.compile(
    r"^(?:an?\s+)?(?:image|photo|picture|graphic|screenshot|icon|logo|"
    r"illustration)\s+(?:of|showing|depicting|with)\b", re.I)

FENCE_RE = re.compile(r"^\s*(?:```|~~~)")
INLINE_CODE_RE = re.compile(r"`[^`]*`")
MD_INLINE_RE = re.compile(
    r"(?<!\\)!\[([^\]]*)\]\(\s*(?:<([^>]*)>|([^)>\s]+))[^)]*\)")
MD_REF_RE = re.compile(r"(?<!\\)!\[([^\]]*)\]\[([^\]]*)\]")

PROTECTED_ROOTS = ("/home/jonathon/ZWork", "/home/jonathon/Probate",
                   "/mnt/backup")

DEMO_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Demo</title></head>
<body>
  <h1>Demo page</h1>
  <img src="assets/latency.png" alt="Median latency by model, 2026 Q4">
  <img src="assets/divider.png" alt="">
  <img src="assets/hero.png">
  <img src="assets/accuracy.png" alt="Image 2">
</body></html>
"""

DEMO_MD = """# Demo notes

![Cost per 1k tokens by provider](assets/cost.png)

![](assets/unlabelled.png)

```
![fenced example](assets/never-scanned.png)
```
"""


class InputError(Exception):
    """Bad input: missing path, nothing matched, refused output path."""


def _protected(path):
    ap = os.path.abspath(path)
    return any(ap == root or ap.startswith(root + os.sep)
               for root in PROTECTED_ROOTS)


class _ImgCollector(HTMLParser):
    """Collect <img> tags with line numbers and normalized attributes."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.imgs = []

    def handle_starttag(self, tag, attrs):
        if tag != "img":
            return
        d = {}
        for k, v in attrs:
            d[k.lower()] = "" if v is None else v
        self.imgs.append((self.getpos()[0], d))

    handle_startendtag = handle_starttag


def _decorative_html(attrs, alt_present, alt):
    if attrs.get("aria-hidden", "").strip().lower() == "true":
        return True
    if attrs.get("role", "").strip().lower() in ("presentation", "none"):
        return True
    if attrs.get("src", "").strip().lower().startswith("data:"):
        return True
    return alt_present and alt == ""


def _html_images(text):
    """[(line, image_dict)] for every <img> in an HTML document."""
    col = _ImgCollector()
    col.feed(text)
    col.close()
    out = []
    for line, attrs in col.imgs:
        alt_present = "alt" in attrs
        alt = attrs.get("alt", "")
        out.append((line, {
            "src": attrs.get("src", ""),
            "alt_present": alt_present,
            "alt": alt,
            "decorative": _decorative_html(attrs, alt_present, alt),
            "source": "html",
        }))
    return out


def _blank_fences(text):
    """Replace fenced-code lines with empty lines, preserving line numbers."""
    out = []
    fenced = False
    for line in text.splitlines():
        if FENCE_RE.match(line):
            fenced = not fenced
            out.append("")
            continue
        out.append("" if fenced else line)
    return out


def _md_images(text):
    """[(line, image_dict)] for Markdown image syntax + inline <img>."""
    lines = _blank_fences(text)
    out = []
    for lineno, raw in enumerate(lines, 1):
        line = INLINE_CODE_RE.sub("", raw)
        for m in MD_INLINE_RE.finditer(line):
            src = m.group(2) if m.group(2) is not None else m.group(3)
            out.append((lineno, _md_image(m.group(1), src)))
        for m in MD_REF_RE.finditer(line):
            label = m.group(2) or m.group(1)
            out.append((lineno, _md_image(m.group(1), "[%s]" % label)))
    out.extend(_html_images("\n".join(lines)))
    out.sort(key=lambda pair: pair[0])
    return out


def _md_image(alt, src):
    return {
        "src": src,
        "alt_present": True,
        "alt": alt,
        "decorative": src.strip().lower().startswith("data:"),
        "source": "md",
    }


def extract_images(text, path):
    """[(line, image_dict)] for a page, dispatching on the file extension."""
    if os.path.splitext(path)[1].lower() in MD_EXTS:
        return _md_images(text)
    return _html_images(text)


def _finding(line, code, message, img):
    return {"line": line, "code": code, "message": message,
            "src": img["src"], "alt": img["alt"]}


def audit_text(text, path, max_alt_chars=125, allow_empty_md=False):
    """Audit one page -> file record dict (never raises on content)."""
    images = extract_images(text, path)
    findings = []
    counts: dict = {"images": len(images), "decorative": 0, "covered": 0,
                    "missing": 0}
    seen_alt = {}
    for line, img in images:
        if img["decorative"]:
            counts["decorative"] += 1
            continue
        alt_raw = img["alt"]
        if not img["alt_present"]:
            counts["missing"] += 1
            findings.append(_finding(line, "M1",
                                     "img has no alt attribute", img))
            continue
        if not alt_raw.strip():
            if img["source"] == "md" and alt_raw == "":
                if allow_empty_md:
                    counts["decorative"] += 1
                    continue
                counts["missing"] += 1
                findings.append(_finding(
                    line, "M2",
                    "Markdown image has empty alt (write descriptive text, "
                    "or pass --allow-empty-md if it is decorative)", img))
                continue
            counts["missing"] += 1
            findings.append(_finding(
                line, "M2", "alt attribute is whitespace-only", img))
            continue
        alt = " ".join(alt_raw.split())
        norm = alt.lower().strip(" .!,;:")
        flagged = False
        if GENERIC_RE.match(norm):
            flagged = True
            findings.append(_finding(
                line, "G1",
                "generic alt %r carries no information" % alt, img))
        elif IMG_EXT_RE.search(alt) or (
                img["src"] and norm == os.path.basename(img["src"]).lower()):
            flagged = True
            findings.append(_finding(
                line, "G2", "alt is a file name %r" % alt, img))
        if len(alt) > max_alt_chars:
            flagged = True
            findings.append(_finding(
                line, "V1",
                "alt is %d chars (> %d)" % (len(alt), max_alt_chars), img))
        m = REDUNDANT_RE.match(alt)
        if m:
            flagged = True
            findings.append(_finding(
                line, "R1", "redundant prefix %r" % m.group(0), img))
        prev = seen_alt.setdefault(norm, img["src"])
        if prev != img["src"]:
            flagged = True
            findings.append(_finding(
                line, "D1",
                "alt %r reused for a different src (%s)" % (alt, prev), img))
        if flagged:
            counts["missing"] += 1
        else:
            counts["covered"] += 1
    findings.sort(key=lambda f: (f["line"], f["code"]))
    counts["findings"] = len(findings)
    informative = counts["images"] - counts["decorative"]
    counts["coverage_pct"] = (round(100.0 * counts["covered"] / informative, 1)
                              if informative else 100.0)
    return {"file": path, "counts": counts, "findings": findings}


def _iter_files(paths, exts, excludes):
    files = []
    for root in paths:
        if not os.path.exists(root):
            raise InputError("no such path: %s" % root)
        if os.path.isfile(root):
            files.append(root)
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
            for name in sorted(filenames):
                if os.path.splitext(name)[1].lower() in exts:
                    files.append(os.path.join(dirpath, name))
    out = []
    for f in files:
        if any(ex in f for ex in excludes):
            continue
        out.append(f)
    return sorted(set(out))


def scan(paths, exts=DEFAULT_EXTS, excludes=(), max_alt_chars=125,
         allow_empty_md=False):
    """Audit every matched page -> (file_records, summary)."""
    files = _iter_files(paths, tuple(e.lower() for e in exts), tuple(excludes))
    if not files:
        raise InputError("no files matched under: %s" % ", ".join(paths))
    records = []
    for path in files:
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError as exc:
            raise InputError("cannot read %s: %s" % (path, exc))
        records.append(audit_text(text, path, max_alt_chars, allow_empty_md))
    by_code = {}
    for rec in records:
        for f in rec["findings"]:
            by_code[f["code"]] = by_code.get(f["code"], 0) + 1
    images = sum(r["counts"]["images"] for r in records)
    covered = sum(r["counts"]["covered"] for r in records)
    decorative = sum(r["counts"]["decorative"] for r in records)
    informative = images - decorative
    summary = {
        "files": len(records),
        "images": images,
        "decorative": decorative,
        "covered": covered,
        "missing": sum(r["counts"]["missing"] for r in records),
        "findings": sum(r["counts"]["findings"] for r in records),
        "by_code": {k: by_code[k] for k in sorted(by_code)},
        "coverage_pct": (round(100.0 * covered / informative, 1)
                         if informative else 100.0),
    }
    return records, summary


def render_text(records, summary):
    lines = []
    for rec in records:
        for f in rec["findings"]:
            lines.append("%s:%d: %s %s [%s]" % (
                rec["file"], f["line"], f["code"], f["message"], f["src"]))
    lines.append("%d files, %d images (%d decorative, %d covered, %d flagged), "
                 "coverage %.1f%%, %d findings" % (
                     summary["files"], summary["images"], summary["decorative"],
                     summary["covered"], summary["missing"],
                     summary["coverage_pct"], summary["findings"]))
    return "\n".join(lines) + "\n"


def render_markdown(records, summary):
    lines = ["# Alt-text audit", "",
             "| file | line | code | alt | src | message |",
             "| --- | --- | --- | --- | --- | --- |"]
    for rec in records:
        for f in rec["findings"]:
            lines.append("| %s | %d | %s | %s | %s | %s |" % (
                rec["file"], f["line"], f["code"],
                f["alt"].replace("|", "\\|"), f["src"].replace("|", "\\|"),
                f["message"].replace("|", "\\|")))
    lines += ["", "coverage %.1f%% — %d images, %d decorative, %d covered, "
              "%d findings" % (summary["coverage_pct"], summary["images"],
                               summary["decorative"], summary["covered"],
                               summary["findings"])]
    return "\n".join(lines) + "\n"


def envelope(records, summary, paths):
    return {"schema": SCHEMA, "tool": "a11y_alt_text_chk_cli",
            "version": VERSION, "paths": list(paths), "summary": summary,
            "files": records}


def demo(directory):
    """Write a demo HTML + Markdown pair into DIR; rc 0/2."""
    if _protected(directory):
        sys.stderr.write("error: refusing to write into protected path: %s\n"
                         % directory)
        return 2
    try:
        os.makedirs(directory, exist_ok=True)
        hp = os.path.join(directory, "demo.html")
        mp = os.path.join(directory, "demo.md")
        with open(hp, "w", encoding="utf-8") as fh:
            fh.write(DEMO_HTML)
        with open(mp, "w", encoding="utf-8") as fh:
            fh.write(DEMO_MD)
    except OSError as exc:
        sys.stderr.write("error: %s\n" % exc)
        return 2
    sys.stdout.write("demo written: %s %s\n" % (hp, mp))
    return 0


def build_parser():
    ap = argparse.ArgumentParser(
        prog="a11y_alt_text_chk_cli.py",
        description="Audit HTML + Markdown pages for missing or generic "
                    "image alt text.")
    ap.add_argument("paths", nargs="*", help="files or directories")
    ap.add_argument("--ext", default=",".join(DEFAULT_EXTS),
                    help="comma-separated extensions to scan")
    ap.add_argument("--exclude", action="append", default=[],
                    help="substring filter on the path (repeatable)")
    ap.add_argument("--max-alt-chars", type=int, default=125)
    ap.add_argument("--allow-empty-md", action="store_true",
                    help="treat ![](src) as decorative, not M2")
    ap.add_argument("--min-coverage", type=float, default=0.0,
                    help="fail (rc 1) when descriptive-alt coverage is below "
                         "this percentage")
    ap.add_argument("--json", action="store_true", help="machine envelope")
    ap.add_argument("--markdown", action="store_true", help="markdown table")
    ap.add_argument("--out", default=None, help="write the report to PATH")
    ap.add_argument("--quiet", action="store_true",
                    help="no stdout on a clean scan")
    ap.add_argument("--demo", metavar="DIR",
                    help="write a demo HTML + Markdown pair into DIR")
    ap.add_argument("--version", action="store_true")
    return ap


def run(argv=None):
    args = build_parser().parse_args(argv)
    if args.version:
        sys.stdout.write("%s %s\n" % (SCHEMA, VERSION))
        return 0
    if args.demo:
        return demo(args.demo)
    if not args.paths:
        sys.stderr.write("error: no paths given\n")
        return 2
    if args.json and args.markdown:
        sys.stderr.write("error: --json and --markdown are exclusive\n")
        return 2
    exts = tuple(e.strip().lower() for e in args.ext.split(",") if e.strip())
    try:
        records, summary = scan(args.paths, exts, args.exclude,
                                args.max_alt_chars, args.allow_empty_md)
    except InputError as exc:
        sys.stderr.write("error: %s\n" % exc)
        return 2
    if args.json:
        body = json.dumps(envelope(records, summary, args.paths), indent=2) + "\n"
    elif args.markdown:
        body = render_markdown(records, summary)
    else:
        body = render_text(records, summary)
    if args.out:
        if _protected(args.out):
            sys.stderr.write("error: refusing to write into protected path: "
                             "%s\n" % args.out)
            return 2
        try:
            with open(args.out, "w", encoding="utf-8") as fh:
                fh.write(body)
        except OSError as exc:
            sys.stderr.write("error: cannot write %s: %s\n" % (args.out, exc))
            return 2
    if not (args.quiet and summary["findings"] == 0
            and args.min_coverage <= summary["coverage_pct"]):
        sys.stdout.write(body)
    gate = args.min_coverage > summary["coverage_pct"]
    if gate:
        sys.stderr.write("gate: coverage %.1f%% < --min-coverage %.1f%%\n"
                         % (summary["coverage_pct"], args.min_coverage))
    return 1 if (summary["findings"] or gate) else 0


if __name__ == "__main__":
    sys.exit(run())
