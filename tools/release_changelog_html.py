#!/usr/bin/env python3
"""release_changelog_html.py — JSON -> accessible semantic dark-theme HTML
changelog snippet for tool releases.

Pure stdlib (argparse, datetime-free date validation, html, json, re, sys,
pathlib); no external deps, no CDN: the snippet is a self-contained
<section> with one <article> per release (class-prefixed crl-*, one inline
<style>, no <script>, no <link>, no fetched resources). Wave 102
(neon_1_ci_portfolio). Research anchors: Keep a Changelog + Semantic
Versioning (keepachangelog.com/en/1.1.0; the six canonical sections
Added / Changed / Deprecated / Removed / Fixed / Security, newest-first
ordering), heading-hierarchy discipline for embedded fragments
(github.com/alexnault/react-headings), and the wave-99 sibling laws
(tools/grant_timeline_html.py: STRICT-ISO without date.fromisoformat,
NO-PRE-GREGORIAN, NO-ARIA-LABEL-ON-TIME).

INPUT (JSON object, UTF-8):
  {"schema": "l3-portfolio/release-changelog/v1",
   "title": str?,                          # optional, overridden by --title
   "releases": [{"version": "1.4.0",       # semver, unique
                 "date": "2026-12-01",     # strict ISO calendar day
                 "title": str?,            # optional one-line summary
                 "changes": [{"type": "Added", "text": str}, ...]}, ...]}

LAWS
  SCHEMA law: schema MUST equal the constant above; releases MUST be a
    non-empty list of objects; changes MUST be a non-empty list (a release
    with no entries is not a changelog entry — refused, not rendered
    empty). Violations -> rc 1, ALL reported on stderr, each carrying the
    1-based RELEASE index (0 for corpus-level kinds).
  VERSION law: version matches ^\\d+\\.\\d+\\.\\d+(-[0-9A-Za-z.-]+)?$ and is
    unique across releases. A non-semver tag (v1.4, 1.4, latest) is
    rejected: a changelog whose versions cannot be compared cannot be
    read as a history.
  DATE law: date matches ^\\d{4}-\\d{2}-\\d{2}$ AND is a real calendar day
    (validated by hand, NOT date.fromisoformat, which on Python 3.11+ also
    accepts 20240101 and week strings), AND is not before 1582-10-15
    (HTML forbids <time> for pre-Gregorian dates).
  ORDER law: releases keep INPUT order (no re-sort — the author owns the
    newest-first ordering); within a release the sections render in the
    FIXED canonical Keep-a-Changelog order (Added, Changed, Deprecated,
    Removed, Fixed, Security) regardless of input order; entries within a
    section keep input order. An unknown change type is REJECTED.
  SEMANTIC law: root <section class="crl-wrap" aria-labelledby="crl-h">
    with an <hN id="crl-h">; releases in an <ol class="crl-releases">
    (ordered, newest-first); each release is an <article class="crl-rel">
    whose heading is <h(N+1)> containing the version and the <time
    datetime="YYYY-MM-DD">; each section is a <section> with an <h(N+2)>
    and a <ul> of <li> entries. --heading-level N in [1, 4] so an embedding
    page keeps a contiguous heading hierarchy.
  NO-ARIA-LABEL-ON-TIME law (WCAG 2.5.3): <time> carries only its
    datetime attribute; the spoken name is its visible text.
  ENTRY law: every entry text is non-empty after strip; text is
    HTML-escaped, so markup in an entry renders as text, never as elements.
  EMPTY-SECTION law: a section with no entries is NOT rendered (no empty
    <ul>, no empty heading).
  SUMMARY law: a visible <p class="crl-summary"> states the release count,
    the total change count, and the newest release by INPUT position with
    its date — never colour alone.
  NO-XMLNS / zero-CDN law: the snippet contains NO http:// or https://
    substring, no <script>, <link>, @import, <img>, xlink; ids are prefixed
    crl- so an embedding page's own ids cannot collide.
  Determinism: no clock, no hostname, no randomness -> byte-identical
    re-renders (the "today" of a changelog is the input's, not the run's).
  CLI: rc 0 rendered (stdout snippet, or --out FILE); rc 1 usage/IO/law
    violations; rc 2 argparse. --json prints the payload {json, title,
    heading_level, n_releases, n_changes, latest_version, latest_date,
    section_order[], releases[{version, date, title, n_changes, sections
    [{type, entries[]}]}]}.

Usage:
  release_changelog_html.py releases.json [--out snippet.html]
      [--title T] [--heading-level 2] [--json]
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/release-changelog/v1"
DEFAULT_TITLE = "Release notes"
SECTION_ORDER = ("Added", "Changed", "Deprecated", "Removed", "Fixed",
                 "Security")
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")
ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
GREGORIAN_FLOOR = (1582, 10, 15)
_DAYS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


def _esc(s: object) -> str:
    return html.escape(str(s), quote=True)


def _valid_day(value: str) -> bool:
    """Hand-rolled calendar check (STRICT-ISO + NO-PRE-GREGORIAN)."""
    if not ISO_RE.match(value):
        return False
    y, m, d = (int(p) for p in value.split("-"))
    if not 1 <= m <= 12:
        return False
    leap = (y % 4 == 0 and y % 100 != 0) or y % 400 == 0
    dim = 29 if (m == 2 and leap) else _DAYS[m - 1]
    if not 1 <= d <= dim:
        return False
    return (y, m, d) >= GREGORIAN_FLOOR


# ----------------------------------------------------------------- input
def read_json(path: Path) -> tuple[dict, list[str]]:
    """-> (doc, errors). errors: rc-1 reasons (SCHEMA/VERSION/DATE laws)."""
    if not path.is_file():
        return {}, [f"{path}: not a file"]
    try:
        raw = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        return {}, [f"{path}: non-UTF-8 ({exc})"]
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as exc:
        return {}, [f"{path}: bad JSON ({exc})"]
    if not isinstance(doc, dict):
        return {}, [f"{path}: top level must be a JSON object"]
    errors: list[str] = []
    if doc.get("schema") != SCHEMA:
        errors.append(f"{path}: schema must be {SCHEMA!r} "
                      f"(got {doc.get('schema')!r})")
    rels = doc.get("releases")
    if not isinstance(rels, list) or not rels:
        errors.append(f"{path}: releases must be a non-empty list")
        return doc, errors
    seen: set[str] = set()
    for i, rel in enumerate(rels, start=1):
        if not isinstance(rel, dict):
            errors.append(f"release {i}: not an object")
            continue
        version = rel.get("version")
        if not isinstance(version, str) or not VERSION_RE.match(version):
            errors.append(f"release {i}: version {version!r} is not semver "
                          f"(MAJOR.MINOR.PATCH[-prerelease])")
            version = None
        elif version in seen:
            errors.append(f"release {i}: duplicate version {version!r}")
        else:
            seen.add(version)
        date = rel.get("date")
        if not isinstance(date, str) or not _valid_day(date):
            errors.append(f"release {i}: date {date!r} is not a real "
                          f"Gregorian ISO calendar day (YYYY-MM-DD)")
        title = rel.get("title")
        if title is not None and (not isinstance(title, str)
                                  or not title.strip()):
            errors.append(f"release {i}: title must be a non-empty string "
                          f"when present")
        changes = rel.get("changes")
        if not isinstance(changes, list) or not changes:
            errors.append(f"release {i}: changes must be a non-empty list")
            continue
        for j, ch in enumerate(changes, start=1):
            if not isinstance(ch, dict):
                errors.append(f"release {i}: change {j} is not an object")
                continue
            if ch.get("type") not in SECTION_ORDER:
                errors.append(f"release {i}: change {j}: unknown type "
                              f"{ch.get('type')!r} (expected one of "
                              f"{list(SECTION_ORDER)})")
            text = ch.get("text")
            if not isinstance(text, str) or not text.strip():
                errors.append(f"release {i}: change {j}: text must be a "
                              f"non-empty string")
    return doc, errors


# --------------------------------------------------------------- payload
def build_payload(doc: dict, title: str, heading_level: int) -> dict:
    """-> payload dict (SECTION + ORDER laws applied here)."""
    releases: list[dict] = []
    total_changes = 0
    for rel in doc["releases"]:
        by_type: dict[str, list[str]] = {}
        for ch in rel["changes"]:
            by_type.setdefault(ch["type"], []).append(ch["text"].strip())
        sections = [{"type": t, "entries": by_type[t]}
                    for t in SECTION_ORDER if t in by_type]
        n_changes = sum(len(s["entries"]) for s in sections)
        total_changes += n_changes
        releases.append({"version": rel["version"], "date": rel["date"],
                         "title": rel.get("title"), "n_changes": n_changes,
                         "sections": sections})
    return {
        "title": title,
        "heading_level": heading_level,
        "n_releases": len(releases),
        "n_changes": total_changes,
        "latest_version": releases[0]["version"],
        "latest_date": releases[0]["date"],
        "section_order": list(SECTION_ORDER),
        "releases": releases,
    }


# ---------------------------------------------------------------- render
def render(payload: dict) -> str:
    lvl = payload["heading_level"]
    h_top, h_rel, h_sec = f"h{lvl}", f"h{lvl + 1}", f"h{lvl + 2}"
    summary = (f"{payload['n_releases']} release"
               f"{'' if payload['n_releases'] == 1 else 's'} · "
               f"{payload['n_changes']} change"
               f"{'' if payload['n_changes'] == 1 else 's'} · newest "
               f"{payload['latest_version']} ({payload['latest_date']})")
    out: list[str] = []
    out.append('<section class="crl-wrap" aria-labelledby="crl-h">')
    out.append(f'<{h_top} id="crl-h" class="crl-title">'
               f"{_esc(payload['title'])}</{h_top}>")
    out.append(f'<p class="crl-summary">{_esc(summary)}</p>')
    out.append("<style>"
               ".crl-wrap{background:#0d1117;color:#c9d1d9;"
               "font:14px/1.55 sans-serif;border:1px solid #30363d;"
               "border-radius:6px;padding:16px 20px}"
               ".crl-title{margin:0 0 4px;font-size:18px;color:#e6edf3}"
               ".crl-summary{margin:0 0 12px;font-size:12px;color:#8b949e}"
               ".crl-releases{margin:0;padding-left:20px}"
               ".crl-rel{margin:0 0 16px}"
               ".crl-relhead{margin:0 0 4px;font-size:15px;color:#e6edf3}"
               ".crl-ver{font-family:ui-monospace,monospace}"
               ".crl-date{color:#8b949e;font-size:12px;font-weight:400}"
               ".crl-reltitle{margin:0 0 6px;color:#8b949e;font-size:12px}"
               ".crl-sec{margin:0 0 8px}"
               ".crl-sechead{margin:0 0 2px;font-size:12px;"
               "text-transform:uppercase;letter-spacing:.04em;"
               "color:#58a6ff}"
               ".crl-entries{margin:0;padding-left:18px}"
               ".crl-entry{margin:0 0 2px}"
               ".crl-count{color:#8b949e;font-weight:400}"
               "</style>")
    out.append('<ol class="crl-releases">')
    for rel in payload["releases"]:
        out.append('<li><article class="crl-rel">')
        head = (f'<{h_rel} class="crl-relhead">'
                f'<span class="crl-ver">{_esc(rel["version"])}</span> — '
                f'<time class="crl-date" datetime="{_esc(rel["date"])}">'
                f'{_esc(rel["date"])}</time>'
                f'<span class="crl-count"> · {rel["n_changes"]} change'
                f'{"" if rel["n_changes"] == 1 else "s"}</span>'
                f"</{h_rel}>")
        out.append(head)
        if rel.get("title"):
            out.append(f'<p class="crl-reltitle">'
                       f'{_esc(rel["title"])}</p>')
        for sec in rel["sections"]:
            out.append('<section class="crl-sec">')
            out.append(f'<{h_sec} class="crl-sechead">'
                       f'{_esc(sec["type"])}</{h_sec}>')
            out.append('<ul class="crl-entries">')
            for entry in sec["entries"]:
                out.append(f'<li class="crl-entry">{_esc(entry)}</li>')
            out.append("</ul>")
            out.append("</section>")
        out.append("</article></li>")
    out.append("</ol>")
    out.append("</section>")
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------- CLI
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("json_file", type=Path)
    ap.add_argument("--out", type=Path, default=None,
                    help="write the snippet here instead of stdout")
    ap.add_argument("--title", default=None)
    ap.add_argument("--heading-level", type=int, default=2,
                    help="heading level of the snippet title (1-4); "
                         "releases use N+1, sections N+2")
    ap.add_argument("--json", action="store_true",
                    help="print the JSON payload instead of the snippet")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not 1 <= args.heading_level <= 4:
        print("error: --heading-level must be in 1..4", file=sys.stderr)
        return 1
    doc, errors = read_json(args.json_file)
    if errors:
        for e in errors:
            print(e, file=sys.stderr)
        return 1
    title = args.title or doc.get("title") or DEFAULT_TITLE
    if not isinstance(title, str) or not title.strip():
        print("error: title must be a non-empty string", file=sys.stderr)
        return 1
    payload = build_payload(doc, title, args.heading_level)
    payload["json"] = str(args.json_file)
    if args.json:
        text = json.dumps(payload, ensure_ascii=False, indent=1) + "\n"
    else:
        text = render(payload)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
