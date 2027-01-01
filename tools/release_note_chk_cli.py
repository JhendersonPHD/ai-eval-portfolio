#!/usr/bin/env python3
"""Release note entry checker (stdlib only).

Validates changelog JSON (``{releases: [...]}`` or a bare list) and
Keep-a-Changelog Markdown (``## [1.2.0] - 2026-01-01`` sections). Each
entry needs a semver version tag (or ``Unreleased``), a real ISO
``YYYY-MM-DD`` date, at least one change, and at least one verifiable
artifact link (http(s) URL or relative ``.md/.json/.svg/.html/.png``
path). Flags duplicate versions, dates out of descending order, and
strict L3 air-gap leaks. Exit 0/1/2, --json/--out.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/release-note-chk/v1"
_VERSION_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_HEADING_RE = re.compile(r"^##\s+(.+?)\s*$")
_MD_LINK_RE = re.compile(r"\]\(([^)\s]+)\)")
_BARE_URL_RE = re.compile(r"https?://[^\s)]+")
_ARTIFACT_EXTS = (".md", ".json", ".svg", ".html", ".htm", ".png", ".csv")


class InputError(ValueError):
    pass


def _is_real_date(value):
    if not isinstance(value, str) or not _DATE_RE.match(value):
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _is_artifact_link(link):
    if not isinstance(link, str) or not link.strip():
        return False
    link = link.strip()
    if link.startswith(("http://", "https://")):
        return len(link) > 8
    return link.split("?")[0].split("#")[0].lower().endswith(_ARTIFACT_EXTS)


def _audit_entry(version, date, changes, links, texts, where):
    issues = []
    if version is None or not str(version).strip():
        issues.append({"kind": "missing_version", "detail": "no version tag"})
    elif str(version).strip().casefold() != "unreleased" \
            and not _VERSION_RE.match(str(version).strip()):
        issues.append({"kind": "bad_version", "detail": f"{version!r} is not semver X.Y.Z"})
    if str(version).strip().casefold() != "unreleased":
        if date is None:
            issues.append({"kind": "missing_date", "detail": "no ISO date"})
        elif not _is_real_date(date):
            issues.append({"kind": "bad_date", "detail": f"{date!r} is not a real YYYY-MM-DD date"})
    if not changes:
        issues.append({"kind": "empty_changes", "detail": "no changes listed"})
    if not links:
        issues.append({"kind": "missing_links", "detail": "no artifact links"})
    for link in links:
        if not _is_artifact_link(link):
            issues.append({"kind": "bad_link", "detail": f"{link!r} is not a verifiable artifact link"})
    for text in texts:
        if isinstance(text, str) and re.search(r"\bL2\b|GlassThorn", text, re.IGNORECASE):
            issues.append({"kind": "air_gap", "detail": "L2 reference breaks the strict L3 air-gap"})
    return issues


def _audit_entries(entries):
    rows, seen_versions, prev_date = [], set(), None
    for index, entry in enumerate(entries, 1):
        version, date, changes, links, texts = entry
        where = f"entry {index} ({version or '?'})"
        issues = _audit_entry(version, date, changes, links, texts, where)
        key = str(version).strip().casefold() if version else None
        if key and key != "unreleased":
            if key in seen_versions:
                issues.append({"kind": "duplicate_version", "detail": f"{version} appears twice"})
            seen_versions.add(key)
        if _is_real_date(date):
            if prev_date and date > prev_date:
                issues.append({"kind": "date_order",
                               "detail": f"{date} is newer than previous entry {prev_date}"})
            prev_date = date
        rows.append({"id": str(version) if version else f"entry-{index}",
                     "ok": not issues, "issues": issues})
    return rows


def audit_json(data):
    if isinstance(data, dict) and isinstance(data.get("releases"), list):
        releases = data["releases"]
    elif isinstance(data, list):
        releases = data
    else:
        raise InputError("JSON input must be {releases: [...]} or a bare list")
    if not releases:
        raise InputError("no releases")
    entries = []
    for index, release in enumerate(releases, 1):
        if not isinstance(release, dict):
            raise InputError(f"release {index}: object required")
        changes = release.get("changes") or []
        if isinstance(changes, str):
            changes = [changes]
        links = release.get("links") or release.get("artifacts") or []
        if isinstance(links, str):
            links = [links]
        if release.get("url"):
            links = list(links) + [release["url"]]
        texts = [release.get("title", "")]
        for change in changes:
            texts.append(change.get("text", "") if isinstance(change, dict) else str(change))
        entries.append((release.get("version"), release.get("date"), changes,
                        list(links), texts))
    return _audit_entries(entries)


def _parse_md_heading(heading):
    match = re.match(r"^\[?([^\]]+?)\]?\s*(?:-\s*(\S+))?\s*$", heading.strip())
    if not match:
        return heading.strip(), None
    return match.group(1).strip(), match.group(2)


def audit_markdown(text):
    sections, current = [], None
    for line in text.splitlines():
        heading = _HEADING_RE.match(line)
        if heading:
            if current is not None:
                sections.append(current)
            version, date = _parse_md_heading(heading.group(1))
            current = {"version": version, "date": date, "body": []}
        elif current is not None:
            current["body"].append(line)
    if current is not None:
        sections.append(current)
    if not sections:
        raise InputError("no '##' release sections found")
    entries = []
    for section in sections:
        body = "\n".join(section["body"])
        changes = [ln for ln in section["body"] if re.match(r"^\s*[-*]\s+", ln)]
        links = _MD_LINK_RE.findall(body) + _BARE_URL_RE.findall(body)
        entries.append((section["version"], section["date"], changes, links,
                        [body]))
    return _audit_entries(entries)


def audit_text(text, filename=""):
    stripped = text.lstrip()
    if stripped.startswith("{") or stripped.startswith("["):
        try:
            return audit_json(json.loads(text))
        except json.JSONDecodeError as exc:
            raise InputError(f"invalid JSON: {exc}") from exc
    if filename.endswith(".json"):
        raise InputError("JSON file did not parse")
    return audit_markdown(text)


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="changelog Markdown or JSON file, or - for stdin")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="write JSON report to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        rows = audit_text(text, args.input)
    except (InputError, OSError, json.JSONDecodeError) as exc:
        print(f"release_note_chk: {exc}", file=sys.stderr)
        return 2
    summary = {"schema": SCHEMA, "entries": len(rows),
               "pass": sum(r["ok"] for r in rows), "fail": sum(not r["ok"] for r in rows)}
    if args.json:
        payload = json.dumps({"rows": rows, **summary}, indent=2) + "\n"
    else:
        lines = [f"{r['id']}: {'PASS' if r['ok'] else 'FAIL'}"
                 + (f" ({'; '.join(i['detail'] for i in r['issues'])})" if r["issues"] else "")
                 for r in rows]
        lines.append(f"{summary['pass']}/{summary['entries']} entries pass")
        payload = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 1 if summary["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
