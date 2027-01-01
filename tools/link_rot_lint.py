#!/usr/bin/env python3
"""Link rot pattern linter: local Markdown -> malformed URLs, placeholders, bare anchors.

Pure Python, stdlib only. Scans a Markdown file or a directory (recursive
*.md). Extracts inline links [text](url), autolinks <http...>, and bare
http(s) URLs. Flags: empty url, bare '#' anchor, fragment-only link with
empty text, placeholder hosts (example.com/.org/.net, localhost,
127.0.0.1, yourdomain, placeholder, lorem, todo), malformed URLs (spaces,
double scheme, 'http//' typo, bare scheme with no host, absolute host
without a dot), and unbalanced parentheses in inline targets. --json
emits schema l3-portfolio/link-rot/v1. Exit 0 clean, 1 issues, 2 bad input.
"""
import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

SCHEMA = "l3-portfolio/link-rot/v1"
_INLINE = re.compile(r"\[([^\]]*)\]\(([^)]*)\)")
_AUTOLINK = re.compile(r"<(https?://[^>\s]+)>")
_BARE = re.compile(r"https?://[^\s<>\]\)\"']+")
_PLACEHOLDER_HOSTS = {"example.com", "example.org", "example.net", "example.edu",
                      "localhost", "127.0.0.1", "yourdomain.com", "yourdomain",
                      "placeholder.com", "placeholder", "loremipsum.com", "todo.com",
                      "domain.com", "site.com", "your-site.com"}
_SCHEME_TYPO = re.compile(r"^https?[^:/]*://", re.IGNORECASE)


def _host_of(url):
    try:
        return (urlparse(url).hostname or "").lower()
    except ValueError:
        return ""


def check_url(url, text=""):
    """Return issue strings for one extracted URL (text = link label)."""
    issues = []
    if not url:
        return ["empty link target"]
    if url == "#":
        return ["bare anchor '#'"]
    if url.startswith("#"):
        if not text.strip():
            issues.append(f"fragment-only link with empty text ({url})")
        return issues
    if " " in url:
        issues.append(f"space in url {url!r}")
    if url.count("://") > 1:
        issues.append(f"double scheme in url {url!r}")
    if re.match(r"^https?[^:/]", url) and not url.startswith(("http://", "https://")):
        issues.append(f"malformed scheme in url {url!r}")
    if url in ("http://", "https://"):
        issues.append(f"bare scheme with no host {url!r}")
    if url.startswith(("http://", "https://")):
        host = _host_of(url)
        if not host:
            issues.append(f"missing host in url {url!r}")
        elif host in _PLACEHOLDER_HOSTS or any(p in host for p in ("example.", "yourdomain", "placeholder", "lorem")):
            issues.append(f"placeholder host {host!r}")
        elif "." not in host and host != "localhost":
            issues.append(f"host without dot {host!r}")
    return issues


def extract_links(text):
    """Yield (line_no, text, url, kind) for inline/autolink/bare URLs."""
    seen = set()
    for lineno, line in enumerate(text.splitlines(), 1):
        for match in _INLINE.finditer(line):
            yield lineno, match.group(1), match.group(2).strip(), "inline"
        for match in _AUTOLINK.finditer(line):
            yield lineno, "", match.group(1), "autolink"
        masked = _INLINE.sub(" ", line)
        masked = _AUTOLINK.sub(" ", masked)
        for match in _BARE.finditer(masked):
            url = match.group(0).rstrip(".,;:!?")
            if (lineno, url) not in seen:
                seen.add((lineno, url))
                yield lineno, "", url, "bare"


def check_text(text, source="<text>"):
    issues = []
    for lineno, label, url, kind in extract_links(text):
        for problem in check_url(url, label):
            issues.append(f"{source}:{lineno}: {problem}")
        if kind == "inline" and url.count("(") != url.count(")"):
            issues.append(f"{source}:{lineno}: unbalanced parentheses in url {url!r}")
    return issues


def collect_files(path):
    if path.is_file():
        return [path] if path.suffix.lower() == ".md" else []
    if path.is_dir():
        return sorted(p for p in path.rglob("*.md") if ".git" not in p.parts)
    return None


def build_report(files):
    issues, file_count = [], 0
    for path in files:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            issues.append(f"{path}: unreadable ({exc})")
            continue
        file_count += 1
        issues.extend(check_text(text, str(path)))
    return {"schema": SCHEMA, "file_count": file_count,
            "issue_count": len(issues), "issues": issues}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="Markdown file or directory to scan")
    ap.add_argument("--json", action="store_true", help="emit the JSON report")
    ap.add_argument("--out", help="write the JSON report here (implies --json)")
    args = ap.parse_args(argv)
    files = collect_files(Path(args.input))
    if files is None:
        print(f"error: no such file or directory: {args.input}", file=sys.stderr)
        return 2
    if not files:
        print(f"error: no Markdown files under {args.input}", file=sys.stderr)
        return 2
    report = build_report(files)
    if args.json or args.out:
        payload = json.dumps(report, indent=2) + "\n"
        if args.out:
            out = Path(args.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(payload, encoding="utf-8")
        else:
            sys.stdout.write(payload)
    else:
        for issue in report["issues"]:
            print(issue)
        print(f"{report['file_count']} file(s): {report['issue_count']} issue(s)")
    return 1 if report["issues"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
