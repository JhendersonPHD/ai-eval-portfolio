#!/usr/bin/env python3
"""Validate portfolio case-study header metadata (stdlib only).

Case studies carry no YAML frontmatter: the header is an H1 title plus a
bold-field block (``**Repo path:**``, ``**Date:**`` ...) followed by a
sanitization note. This validator checks the five fields every case
study must carry, in either that convention or YAML frontmatter:

  title    H1 (or YAML ``title:``), non-empty, not a placeholder.
  summary  first ``##`` section (Executive Summary / Context) with
           >= 200 chars of prose (or YAML ``summary:`` >= 40 chars).
  metrics  >= 3 numeric tokens in the first 6000 chars (grounded
           numbers, not prose-only claims).
  repo_link ``**Repo path:**`` / ``**Artifact path:**`` / companion
           link resolving on disk, or YAML ``repo_link:``.
  air_gap  header claims zero LAN IPs / secrets / hostnames AND the
           file contains no raw RFC1918 address anywhere.

Usage: python3 scripts/validate_case_frontmatter.py [dir] [--json]
Exit 0 when every case study passes, 1 otherwise.
"""
import argparse
import json
import re
import sys
from pathlib import Path

H1_RE = re.compile(r"^# (.+)$", re.M)
FIELD_RE = re.compile(r"^\*\*([^*]+):\*\*\s*(.+)$", re.M)
SECTION_RE = re.compile(r"^## .+$", re.M)
NUMBER_RE = re.compile(r"\d+(?:\.\d+)?\s*(?:%|tok/s|ms|FPS|GiB|MB|pp)?")
LAN_RE = re.compile(
    r"\b(?:192\.168|10|172\.(?:1[6-9]|2\d|3[01]))\.\d+\.\d+\b")
LINK_RE = re.compile(r"\]\(([^)]+)\)")
AIRGAP_RE = re.compile(
    r"sanitized|no hostnames|zero[^.\n]{0,60}(?:LAN|secret|hostname|api credential|private)",
    re.I)


def parse_yaml_frontmatter(text):
    """Return {key: value} for a leading --- ... --- block, else {}."""
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---", 4)
    if end < 0:
        return {}
    out = {}
    for line in text[4:end].splitlines():
        m = re.match(r"^([A-Za-z_]+):\s*(.+)$", line)
        if m:
            out[m.group(1).lower()] = m.group(2).strip().strip("\"'")
    return out

def header_block(text):
    """Text before the first ## section (or first --- rule)."""
    m = SECTION_RE.search(text)
    return text[: m.start()] if m else text
PLACEHOLDERS = {"todo", "tbd", "placeholder", "title", "untitled"}
def first_section_prose(text):
    """Prose in the first ## section (up to the next ##), markup stripped.

    Sections often open with a short question line then a blockquote or
    list; counting the whole section body (capped) is the honest signal
    that a real summary exists, not a stub heading.
    """
    m = SECTION_RE.search(text)
    if not m:
        return ""
    body = text[m.end():]
    nxt = SECTION_RE.search(body)
    if nxt:
        body = body[: nxt.start()]
    return re.sub(r"[`*_\[\]()#>\-]", "", body[:2000]).strip()



def validate(path, repo):
    """Return list of (field, problem) failures for one case study."""
    text = path.read_text(encoding="utf-8", errors="replace")
    yaml_fm = parse_yaml_frontmatter(text)
    header = header_block(text)
    fields = {m.group(1).lower(): m.group(2).strip()
              for m in FIELD_RE.finditer(header)}
    failures = []

    # title
    h1 = H1_RE.search(text)
    title = (yaml_fm.get("title") or (h1.group(1).strip() if h1 else ""))
    if not title or title.lower() in PLACEHOLDERS:
        failures.append(("title", "missing or placeholder H1 title"))

    # summary
    summary = yaml_fm.get("summary", "")
    if len(summary) < 40:
        prose = first_section_prose(text)
        if len(prose) < 200:
            failures.append(("summary",
                             f"first section prose {len(prose)} chars < 200"))

    # metrics: grounded numbers near the top of the document
    if len(NUMBER_RE.findall(text[:6000])) < 3:
        failures.append(("metrics", "fewer than 3 numeric tokens in first 6000 chars"))

    # repo_link: Repo path self-reference, Artifact path, or companion link
    repo_ok = False
    for key in ("repo path", "artifact path"):
        value = fields.get(key, "")
        if value:
            target = value.strip("`").split()[0]
            if (repo / target).is_file():
                repo_ok = True
    if not repo_ok and yaml_fm.get("repo_link"):
        repo_ok = True
    if not repo_ok:
        for href in LINK_RE.findall(header):
            if not href.startswith(("http", "#", "mailto:")) and \
                    (path.parent / href.split("#")[0]).is_file():
                repo_ok = True
                break
    if not repo_ok:
        failures.append(("repo_link", "no Repo/Artifact path or companion link resolves"))

    # air_gap: claim in header + no raw RFC1918 address in the file
    if not yaml_fm.get("air_gap") and not AIRGAP_RE.search(header):
        failures.append(("air_gap", "no zero-LAN/secrets/hostnames claim in header"))
    if LAN_RE.search(text):
        failures.append(("air_gap", "raw RFC1918 address present"))
    return failures


def validate_dir(directory, repo):
    results = {}
    for path in sorted(Path(directory).glob("*.md")):
        results[str(path)] = validate(path, repo)
    return results


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("directory", nargs="?", default="case-studies")
    ap.add_argument("--repo", default=".", help="repo root for path resolution")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    repo = Path(args.repo).resolve()
    results = validate_dir(Path(args.directory), repo)
    bad = {k: v for k, v in results.items() if v}
    if args.json:
        print(json.dumps({"checked": len(results), "broken": bad}, indent=2))
    else:
        print(f"case studies checked: {len(results)}")
        for path, failures in sorted(bad.items()):
            for field, problem in failures:
                print(f"  {path}: {field}: {problem}")
        print(f"BROKEN ({len(bad)}): "
              + ("all case studies carry title/summary/metrics/repo_link/air_gap"
                 if not bad else "see failures above"))
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
