#!/usr/bin/env python3
"""Case-study image alt completeness audit (stdlib only).

Scans portfolio case-study Markdown/HTML files (paths, directories, globs)
and ensures every image carries descriptive alt text: non-empty, at least
``--min-alt-chars`` (default 10), not generic ("image", "chart", ...), not
derived from the filename, not prefixed "image of ...", not duplicated
across distinct sources, with a non-empty src. HTML images marked
decorative (``aria-hidden="true"`` or a ``decorative`` class) may use an
empty alt; Markdown reference-style images are resolved against their
link definitions and fenced code blocks are ignored. Strict L3 air-gap:
L2/GlassThorn in alt text is flagged. Exit 0/1/2, --json/--out.
"""
import argparse
import glob
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/case-img-alt/v1"
_EXTS = {".md", ".markdown", ".html", ".htm"}
_SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv",
              "_site", "dist", "build", ".tox", ".mypy_cache"}
_MD_EXTS = {".md", ".markdown"}
_GENERIC_RE = re.compile(
    r"^(?:an?\s+)?(?:image|photo|picture|graphic|screenshot|icon|logo|"
    r"illustration|chart|graph|plot|figure|diagram|banner|alt\s*text|"
    r"placeholder|test|untitled|img|pic|image\s*\d*|photo\s*\d*)$", re.I)
_REDUNDANT_RE = re.compile(
    r"^(?:an?\s+)?(?:image|photo|picture|graphic|screenshot|icon|logo|"
    r"illustration|chart|graph|plot|figure|diagram)\s+"
    r"(?:of|showing|depicting|with)\b", re.I)
_MD_INLINE_RE = re.compile(
    r"(?<!\\)!\[([^\]]*)\]\(\s*(?:<([^>]*)>|([^)\s]*))[^)]*\)")
_MD_REF_USE_RE = re.compile(r"(?<!\\)!\[([^\]]*)\]\[([^\]]*)\]")
_MD_REF_DEF_RE = re.compile(r"^\s{0,3}\[([^\]]+)\]:\s*(?:<([^>]*)>|(\S+))", re.M)
_FENCE_RE = re.compile(r"^\s*(?:```|~~~)")


class InputError(ValueError):
    pass


class _ImgCollector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.images = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "img":
            self.images.append((self.getpos()[0], dict(attrs)))

    handle_startendtag = handle_starttag


def _blank_fences(text):
    out, fenced = [], False
    for line in text.splitlines():
        if _FENCE_RE.match(line):
            fenced = not fenced
            out.append("")
        else:
            out.append("" if fenced else line)
    return "\n".join(out)


def _html_images(text):
    parser = _ImgCollector()
    parser.feed(text)
    return [{"line": line, "src": attrs.get("src", ""), "alt": attrs.get("alt"),
             "alt_present": "alt" in attrs, "decorative":
                 attrs.get("aria-hidden", "").strip().lower() == "true"
                 or "decorative" in attrs.get("class", "").lower().split()}
            for line, attrs in parser.images]

def _md_images(text):
    text = _blank_fences(text)
    defs = {}
    for m in _MD_REF_DEF_RE.finditer(text):
        defs[m.group(1).strip().lower()] = m.group(2) or m.group(3) or ""
    images = []
    for m in _MD_INLINE_RE.finditer(text):
        images.append({"line": text.count("\n", 0, m.start()) + 1,
                       "src": m.group(2) or m.group(3) or "", "alt": m.group(1),
                       "alt_present": True, "decorative": False})
    for m in _MD_REF_USE_RE.finditer(text):
        label = (m.group(2) or m.group(1)).strip().lower()
        if label in defs:
            images.append({"line": text.count("\n", 0, m.start()) + 1,
                           "src": defs[label], "alt": m.group(1),
                           "alt_present": True, "decorative": False})
    images.extend(_html_images(text))
    return sorted(images, key=lambda img: img["line"])


def _stem(src):
    name = src.rsplit("/", 1)[-1].split("?")[0].split("#")[0]
    return name.rsplit(".", 1)[0].lower() if "." in name else name.lower()


def audit_text(text, path, min_alt_chars=10):
    """Audit one document -> record dict (never raises on content)."""
    if not isinstance(min_alt_chars, int) or isinstance(min_alt_chars, bool) \
            or not 0 <= min_alt_chars <= 500:
        raise InputError("--min-alt-chars must be an integer 0..500")
    suffix = Path(path).suffix.lower()
    images = _md_images(text) if suffix in _MD_EXTS else _html_images(text)
    findings, seen_alt = [], {}
    for img in images:
        alt = (img.get("alt") or "").strip()
        src = (img.get("src") or "").strip()
        def add(code, message):
            findings.append({"line": img["line"], "code": code, "message": message,
                             "src": src, "alt": alt})
        if not src:
            add("missing_src", "image has no src")
        if not img.get("alt_present", True):
            add("missing_alt", "no alt attribute")
        elif not alt and not img.get("decorative"):
            add("missing_alt", "empty alt text")
        elif alt:
            if len(alt) < min_alt_chars:
                add("too_short", f"alt text is {len(alt)} chars (< {min_alt_chars})")
            if _GENERIC_RE.match(alt) or (src and alt.lower() == _stem(src)):
                add("generic_alt", f"alt text {alt!r} is generic or filename-derived")
            if _REDUNDANT_RE.match(alt):
                add("redundant_prefix", "alt text repeats 'image of ...' (screen readers announce it)")
            if re.search(r"\bL2\b|GlassThorn", alt, re.I):
                add("air_gap", "L2 reference breaks the strict L3 air-gap")
            key = alt.lower()
            if key in seen_alt and seen_alt[key] != src:
                add("duplicate_alt", f"alt text also used for {seen_alt[key]}")
            else:
                seen_alt.setdefault(key, src)
    return {"file": str(path), "images": len(images), "findings": findings,
            "ok": not findings}


def _iter_files(paths):
    files = []
    for raw in paths:
        expanded = glob.glob(raw, recursive=True) or [raw]
        for item in expanded:
            path = Path(item)
            if path.is_dir():
                files.extend(p for p in sorted(path.rglob("*"))
                             if p.is_file() and p.suffix.lower() in _EXTS
                             and not _SKIP_DIRS.intersection(p.parts))
            elif path.is_file() and path.suffix.lower() in _EXTS:
                files.append(path)
            elif not path.exists():
                raise InputError(f"no such file or directory: {raw}")
    if not files:
        raise InputError("no Markdown/HTML files matched")
    return sorted(set(files))


def scan(paths, min_alt_chars=10):
    records = [audit_text(p.read_text(encoding="utf-8", errors="replace"), str(p),
                          min_alt_chars) for p in _iter_files(paths)]
    by_code = {}
    for record in records:
        for finding in record["findings"]:
            by_code[finding["code"]] = by_code.get(finding["code"], 0) + 1
    summary = {"schema": SCHEMA, "files": len(records),
               "images": sum(r["images"] for r in records),
               "pass": sum(r["ok"] for r in records),
               "fail": sum(not r["ok"] for r in records),
               "findings": sum(len(r["findings"]) for r in records),
               "by_code": dict(sorted(by_code.items()))}
    return records, summary


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="+", help="Markdown/HTML files, directories, or globs")
    ap.add_argument("--min-alt-chars", type=int, default=10,
                    help="minimum descriptive alt length (default 10)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="write JSON report to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        records, summary = scan(args.paths, args.min_alt_chars)
    except (InputError, OSError) as exc:
        print(f"case_img_alt: {exc}", file=sys.stderr)
        return 2
    if args.json:
        payload = json.dumps({"records": records, **summary}, indent=2) + "\n"
    else:
        lines = [f"{r['file']}: {'PASS' if r['ok'] else 'FAIL'} "
                 f"({r['images']} images, {len(r['findings'])} findings)"
                 for r in records]
        lines.append(f"{summary['pass']}/{summary['files']} files pass, "
                     f"{summary['images']} images, {summary['findings']} findings")
        payload = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 1 if summary["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
