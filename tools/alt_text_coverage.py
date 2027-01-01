#!/usr/bin/env python3
"""Alt-text coverage checker: HTML <img> + inline/file SVG accessible names.

Pure Python, stdlib only. Unifies the img-only scripts/check_img_alt.py
and the SVG-only tools/svg_a11y_check.py into one coverage report:
- HTML <img>: non-empty alt, not generic (image/photo/chart/...), not a
  filename (extension or basename), <= --max-alt-chars (default 300,
  measured live max 288 on 2026-12-31); decorative images exempt via
  aria-hidden="true", role="presentation"/"none", or data: src.
  Duplicate alt text for different src values is flagged.
- Inline <svg> in HTML and standalone .svg files: non-empty <title>
  text or a non-empty aria-label (SVG files must also parse as XML).
Accepts files or directories (recursive, *.html/*.htm/*.svg, skipping
__pycache__). --json emits schema l3-portfolio/alt-text-coverage/v1
with per-file counts and a coverage summary. Exit 0 all covered,
1 issues found, 2 bad input.
"""
import argparse
import json
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/alt-text-coverage/v1"
DEFAULT_MAX_ALT_CHARS = 300
_GENERIC = {"image", "img", "photo", "picture", "graphic", "chart",
            "diagram", "screenshot", "plot", "figure", "icon", "logo"}
_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".avif", ".bmp")


def _norm(text):
    return " ".join(text.lower().split())


def _is_decorative(attrs):
    if attrs.get("aria-hidden", "").lower() == "true":
        return True
    if attrs.get("role", "").lower() in ("presentation", "none"):
        return True
    return attrs.get("src", "").startswith("data:")


class _HTMLChecker(HTMLParser):
    def __init__(self, max_alt_chars=DEFAULT_MAX_ALT_CHARS):
        super().__init__(convert_charrefs=True)
        self.max_alt_chars = max_alt_chars
        self.issues = []
        self.checked = 0
        self._alt_by_src = {}
        self._in_svg = False
        self._svg_line = None
        self._svg_name = False
        self._in_title = False
        self._title_text = []

    def handle_starttag(self, tag, attrs_list):
        attrs = dict(attrs_list)
        line = self.getpos()[0]
        if tag == "img":
            self._check_img(attrs, line)
        elif tag == "svg":
            self._in_svg = True
            self._svg_line = line
            self._svg_name = bool(attrs.get("aria-label", "").strip())
        elif tag == "title" and self._in_svg:
            self._in_title = True
            self._title_text = []

    def handle_endtag(self, tag):
        if tag == "title" and self._in_svg:
            self._in_title = False
            if "".join(self._title_text).strip():
                self._svg_name = True
        elif tag == "svg" and self._in_svg:
            self._in_svg = False
            self.checked += 1
            if not self._svg_name:
                self.issues.append(f"line {self._svg_line}: inline <svg> missing <title> or aria-label")

    def handle_data(self, data):
        if self._in_title:
            self._title_text.append(data)

    def _check_img(self, attrs, line):
        if _is_decorative(attrs):
            return
        self.checked += 1
        src = attrs.get("src", "")
        label = src or "(no src)"
        if "alt" not in attrs:
            self.issues.append(f"line {line}: <img> {label} missing alt")
            return
        alt = attrs["alt"]
        if not alt.strip():
            self.issues.append(f"line {line}: <img> {label} empty alt")
            return
        norm = _norm(alt)
        if norm in _GENERIC or norm.startswith(("image ", "img ", "photo ")):
            self.issues.append(f"line {line}: <img> {label} generic alt {alt!r}")
        if norm.endswith(_EXTENSIONS) or norm == Path(src).name.lower():
            self.issues.append(f"line {line}: <img> {label} filename alt {alt!r}")
        if len(alt) > self.max_alt_chars:
            self.issues.append(f"line {line}: <img> {label} alt over {self.max_alt_chars} chars")
        if norm in self._alt_by_src and self._alt_by_src[norm] != src:
            self.issues.append(f"line {line}: <img> {label} duplicate alt {alt!r} (also used for {self._alt_by_src[norm]})")
        self._alt_by_src.setdefault(norm, src)


def check_html_text(text, max_alt_chars=DEFAULT_MAX_ALT_CHARS):
    parser = _HTMLChecker(max_alt_chars)
    parser.feed(text)
    parser.close()
    return parser.checked, parser.issues


def check_svg_text(text):
    """(checked, issues) for a standalone SVG document."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        return 1, [f"malformed XML: {exc}"]
    title = ""
    for elem in root.iter():
        if elem.tag.rsplit("}", 1)[-1] == "title":
            title = "".join(elem.itertext()).strip()
            break
    if title or root.get("aria-label", "").strip():
        return 1, []
    return 1, ["missing <title> or aria-label"]


def check_file(path, max_alt_chars=DEFAULT_MAX_ALT_CHARS):
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    if Path(path).suffix.lower() == ".svg":
        checked, issues = check_svg_text(text)
    else:
        checked, issues = check_html_text(text, max_alt_chars)
    return {"path": str(path), "checked": checked, "issues": issues}


def collect_targets(path):
    p = Path(path)
    if not p.exists():
        return None, f"no such file or directory: {path}"
    if p.is_file():
        if p.suffix.lower() not in (".html", ".htm", ".svg"):
            return None, f"not an .html/.htm/.svg file: {path}"
        return [p], None
    files = sorted(f for f in p.rglob("*")
                   if f.is_file() and f.suffix.lower() in (".html", ".htm", ".svg")
                   and "__pycache__" not in f.parts)
    if not files:
        return None, f"no .html/.svg files under {path}"
    return files, None


def build_report(targets, max_alt_chars=DEFAULT_MAX_ALT_CHARS):
    entries = [check_file(p, max_alt_chars) for p in targets]
    checked = sum(e["checked"] for e in entries)
    issue_files = sum(1 for e in entries if e["issues"])
    return {
        "schema": SCHEMA,
        "max_alt_chars": max_alt_chars,
        "files": entries,
        "checked": checked,
        "issue_count": sum(len(e["issues"]) for e in entries),
        "files_with_issues": issue_files,
        "file_count": len(entries),
        "coverage_pct": round(100.0 * (len(entries) - issue_files) / len(entries), 2) if entries else 0.0,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("path", help="HTML/SVG file or directory to scan recursively")
    ap.add_argument("--max-alt-chars", type=int, default=DEFAULT_MAX_ALT_CHARS)
    ap.add_argument("--json", action="store_true", help="emit the JSON report")
    ap.add_argument("--out", help="write the JSON report here (implies --json)")
    args = ap.parse_args(argv)
    if args.max_alt_chars <= 0:
        print("error: --max-alt-chars must be > 0", file=sys.stderr)
        return 2
    targets, error = collect_targets(args.path)
    if error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    report = build_report(targets, args.max_alt_chars)
    if args.json or args.out:
        payload = json.dumps(report, indent=2) + "\n"
        if args.out:
            out = Path(args.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(payload, encoding="utf-8")
        else:
            sys.stdout.write(payload)
    else:
        for entry in report["files"]:
            for issue in entry["issues"]:
                print(f"{entry['path']}: {issue}")
        print(f"checked {report['checked']} media entries in {report['file_count']} file(s): "
              f"{report['issue_count']} issue(s), coverage {report['coverage_pct']}%")
    return 1 if report["issue_count"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
