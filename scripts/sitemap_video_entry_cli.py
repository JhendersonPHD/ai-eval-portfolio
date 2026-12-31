#!/usr/bin/env python3
"""W525 — sitemap video-entry legality validator (standalone, manifest-free).

SCHEMA ``l3-portfolio/sitemap-video-entry/v1``. Pure stdlib, offline,
read-only, byte-deterministic (no clock, no randomness, sorted walks).

WHY THIS EXISTS — the incumbency carve (source-read 2026-12-29)
--------------------------------------------------------------
* ``scripts/check_video_sitemap.py`` (W325, ``l3-portfolio/video-sitemap-validator/v1``)
  grades a sitemap against the site video MANIFEST. Its S1 demands only
  ``<video:title>`` plus one of content_loc/player_loc and treats
  ``<video:thumbnail_loc>`` as RECOMMENDED; it never reads
  ``<video:description>`` on its own; its S3 accepts ISO-8601 durations. The
  Google reference makes thumbnail_loc, title and description REQUIRED and
  states duration is "in seconds", 1..28800.
* ``scripts/check_video_meta_parity.py`` (W141) L6 only grades entries that
  have a manifest counterpart, by field EQUALITY — an entry whose required
  tag is simply absent has no manifest expectation to violate, and an entry
  with no manifest row at all is invisible.
* ``scripts/check_robots_sitemap_alignment.py`` (W251) owns the robots.txt
  reachability axis for the same URLs — not re-judged here.

So this CLI owns STANDALONE entry legality over the video-sitemap namespace,
with no manifest, no site tree and no network: required tags, the duration
domain, single-occurrence, the two "must not equal the parent ``<loc>``"
rules, the 2048-character description cap, URL usability, and the
unsupported media formats — discovered by namespace URI, never by a
hard-coded ``video:`` prefix.

LAWS — findings (rc 1)
  V0 malformed_xml              a scanned ``*.xml`` file does not parse.
  V1 required_tag_missing       ``video:thumbnail_loc`` / ``video:title`` /
                                ``video:description`` absent or empty.
  V2 media_location_missing     neither ``video:content_loc`` nor
                                ``video:player_loc`` carries a URL (the docs'
                                own Vimeo/YouTube examples ship player_loc
                                alone, so at-least-one is the honest law).
  V3 duration_domain            ``video:duration`` is not bare integer
                                seconds inside [1, 28800]; ISO-8601 is
                                rejected with that reason named.
  V4 duplicate_tag              a tag that may appear only once per video
                                appears more than once (``video:tag`` exempt).
  V5 parent_loc_collision       content_loc or player_loc equals the parent
                                ``<loc>`` ("Must not be the same as the URL
                                in the parent ``<loc>`` tag").
  V6 description_over_max       description longer than --max-description
                                (2048) characters.
  V7 url_unusable               thumbnail/content/player URL is not absolute
                                http/https/ftp, or carries whitespace.
  V8 content_format_unsupported content_loc points at HTML or Flash
                                ("HTML and Flash aren't supported formats").
  V9 orphan_video_entry         a ``video:video`` whose parent element is not
                                a ``<url>`` — the entry belongs to no page.

ADVISORIES (rc-neutral unless --strict-advisories)
  A1 optional_value_domain      rating outside 0.0-5.0, view_count not a
                                non-negative integer, a date that is not W3C
                                (YYYY-MM-DD[Thh:mm:ss(+TZD|Z)]),
                                family_friendly/requires_subscription/live
                                outside yes|no, restriction/platform without
                                relationship=allow|deny, uploader without
                                info=.
  A2 thumbnail_format_unexpected  thumbnail extension outside BMP/GIF/JPEG/
                                PNG/WebP/SVG/AVIF.
  A3 url_without_video          a ``<url>`` with no ``video:video`` child, in
                                a file that DOES carry video entries.
  A4 namespace_version_unexpected the video namespace is not the documented
                                ``.../sitemap-video/1.1``.

EXIT CODES: 0 clean (advisories allowed) · 1 findings (or advisories with
--strict-advisories) · 2 usage/fail-closed (no --root/--sitemap, a missing
path, a protected tree, a root that is not a directory, ZERO video entries
found anywhere, an output path inside a scanned root, or an impossible
threshold). The 2=findings convention of ``check_video_sitemap.py`` is
deliberately not copied: every ``scripts/*_cli.py`` gate this joins returns
1 on findings and 2 on usage.

Documented non-goals: entity escaping / CDATA cannot be graded after
ElementTree has already decoded the text, and raw-byte regex grading would
duplicate the parser — title/description content is judged for presence,
emptiness and length only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/sitemap-video-entry/v1"
TOOL = "sitemap_video_entry_cli.py"

VIDEO_NS_FAMILY = "http://www.google.com/schemas/sitemap-video/"
VIDEO_NS_DOC = VIDEO_NS_FAMILY + "1.1"

REQUIRED_TAGS = ("thumbnail_loc", "title", "description")
MEDIA_TAGS = ("content_loc", "player_loc")
URL_TAGS = ("thumbnail_loc", "content_loc", "player_loc")
REPEATABLE_TAGS = frozenset({"tag"})
YES_NO_TAGS = ("family_friendly", "requires_subscription", "live")
RELATIONSHIP_TAGS = ("restriction", "platform")
DATE_TAGS = ("expiration_date", "publication_date")

THUMBNAIL_EXTS = frozenset(
    {".bmp", ".gif", ".jpg", ".jpeg", ".png", ".webp", ".svg", ".avif"})
UNSUPPORTED_MEDIA_EXTS = frozenset({".html", ".htm", ".xhtml", ".swf"})
USABLE_SCHEMES = frozenset({"http", "https", "ftp"})

DEFAULT_MAX_DESCRIPTION = 2048
DEFAULT_MIN_DURATION = 1
DEFAULT_MAX_DURATION = 28800

PROTECTED_PARTS = frozenset({"ZWork", "Probate"})

INT_RX = re.compile(r"^\d+$")
ISO_DURATION_RX = re.compile(r"^P(?=\d|T)", re.IGNORECASE)
FLOAT_RX = re.compile(r"^-?\d+(?:\.\d+)?$")
DATE_RX = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})"
    r"(?:T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?)?$")
XMLNS_DECL_RX = re.compile(
    r"xmlns(?::([A-Za-z_][\w.-]*))?\s*=\s*[\"']("
    + re.escape(VIDEO_NS_FAMILY) + r"[^\"']*)[\"']")


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def namespace_of(tag: str) -> str:
    return tag[1:].split("}", 1)[0] if tag.startswith("{") else ""


def is_video_element(tag: str) -> bool:
    """A video-namespace element of ANY local name (children included)."""
    return namespace_of(tag).rstrip("/").startswith(VIDEO_NS_FAMILY)


def is_video_entry(tag: str) -> bool:
    """Only ``<video:video>`` — the entry, not its video-namespace children."""
    return is_video_element(tag) and local_name(tag) == "video"


def text_of(el: ET.Element) -> str:
    return (el.text or "").strip()


def rel_of(path: Path, roots: list[Path]) -> str:
    for root in roots:
        try:
            return path.relative_to(root).as_posix()
        except ValueError:
            continue
    return path.name


def is_protected(path: Path) -> bool:
    return any(part in PROTECTED_PARTS for part in path.resolve().parts)


def usable_url(url: str) -> str | None:
    """None when usable, else the reason it is not."""
    if not url:
        return "empty"
    if any(ch.isspace() for ch in url):
        return "contains whitespace"
    parts = urlsplit(url)
    if not parts.scheme:
        return "not absolute (no scheme)"
    if parts.scheme.lower() not in USABLE_SCHEMES:
        return f"scheme {parts.scheme!r} is not http/https/ftp"
    if not parts.netloc:
        return "no host"
    return None


def path_ext(url: str) -> str:
    path = urlsplit(url).path
    dot = path.rfind(".")
    slash = path.rfind("/")
    return path[dot:].lower() if dot > slash else ""


def check_optional_domain(name: str, values: list[str],
                          attrs: list[dict[str, str]]) -> list[str]:
    """Advisory reasons for one optional tag's value domain."""
    reasons: list[str] = []
    for value in values:
        if name == "rating":
            if not FLOAT_RX.match(value) or not 0.0 <= float(value) <= 5.0:
                reasons.append(f"rating {value!r} is outside 0.0-5.0")
        elif name == "view_count":
            if not INT_RX.match(value):
                reasons.append(f"view_count {value!r} is not a non-negative "
                               "integer")
        elif name in DATE_TAGS:
            m = DATE_RX.match(value)
            if not m:
                reasons.append(f"{name} {value!r} is not a W3C date "
                               "(YYYY-MM-DD[Thh:mm:ss+TZD])")
            else:
                try:
                    date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
                except ValueError:
                    reasons.append(f"{name} {value!r} is not a real date")
        elif name in YES_NO_TAGS:
            if value.lower() not in ("yes", "no"):
                reasons.append(f"{name} {value!r} is not yes|no")
    for attr in attrs:
        if name in RELATIONSHIP_TAGS:
            rel = attr.get("relationship", "")
            if rel not in ("allow", "deny"):
                reasons.append(f"{name} relationship={rel!r} is not "
                               "allow|deny")
        elif name == "uploader" and not attr.get("info", "").strip():
            reasons.append("uploader carries no info= URL")
    return reasons


def scan_entry(el: ET.Element, parent: ET.Element | None, parent_loc: str,
               index: int, rel: str, opts: argparse.Namespace,
               findings: list[dict], advisories: list[dict]) -> dict:
    """Judge one <video:video>; append findings/advisories; return its row."""
    by_name: dict[str, list[str]] = {}
    attrs_by_name: dict[str, list[dict[str, str]]] = {}
    for child in el:
        if not is_video_element(child.tag):
            continue
        name = local_name(child.tag)
        by_name.setdefault(name, []).append(text_of(child))
        attrs_by_name.setdefault(name, []).append(dict(child.attrib))

    def finding(law: str, detail: str) -> None:
        findings.append({"path": rel, "index": index, "law": law,
                         "detail": detail})

    def advisory(law: str, detail: str) -> None:
        advisories.append({"path": rel, "index": index, "law": law,
                           "detail": detail})

    if parent is None or local_name(parent.tag) != "url":
        finding("V9", f"video:video parent is "
                      f"{local_name(parent.tag) if parent is not None else 'none'}"
                      ", not <url>")

    for name in REQUIRED_TAGS:
        values = by_name.get(name)
        if values is None:
            finding("V1", f"video:{name} is absent (required)")
        elif not any(values):
            finding("V1", f"video:{name} is empty (required)")

    media = [by_name.get(name, [""]) for name in MEDIA_TAGS]
    if not any(values and any(values) for values in media):
        finding("V2", "neither video:content_loc nor video:player_loc "
                      "carries a URL")

    for name, values in sorted(by_name.items()):
        if name in REPEATABLE_TAGS or len(values) < 2:
            continue
        finding("V4", f"video:{name} appears {len(values)} times; each tag "
                      "may be added only once per video")

    for name in ("duration",):
        for value in by_name.get(name, []):
            if ISO_DURATION_RX.match(value):
                finding("V3", f"video:duration {value!r} is ISO-8601; the "
                              "reference states duration in seconds")
            elif not INT_RX.match(value):
                finding("V3", f"video:duration {value!r} is not an integer "
                              "number of seconds")
            elif not (opts.min_duration <= int(value) <= opts.max_duration):
                finding("V3", f"video:duration {value} is outside "
                              f"[{opts.min_duration}, {opts.max_duration}]")

    for name in MEDIA_TAGS:
        for value in by_name.get(name, []):
            if value and parent_loc and value == parent_loc:
                finding("V5", f"video:{name} equals the parent <loc> "
                              f"{parent_loc!r}")

    for value in by_name.get("description", []):
        if len(value) > opts.max_description:
            finding("V6", f"video:description is {len(value)} characters, "
                          f"over the {opts.max_description} maximum")

    for name in URL_TAGS:
        for value in by_name.get(name, []):
            reason = usable_url(value)
            if reason:
                finding("V7", f"video:{name} {value!r} is unusable: {reason}")

    for value in by_name.get("content_loc", []):
        ext = path_ext(value)
        if ext in UNSUPPORTED_MEDIA_EXTS:
            finding("V8", f"video:content_loc {value!r} is {ext}; HTML and "
                          "Flash are not supported formats")

    for name in sorted(by_name):
        if name in ("duration",) or name in REQUIRED_TAGS + MEDIA_TAGS:
            continue
        for reason in check_optional_domain(name, by_name[name],
                                            attrs_by_name.get(name, [])):
            advisory("A1", f"video:{reason}")

    for value in by_name.get("thumbnail_loc", []):
        ext = path_ext(value)
        if ext and ext not in THUMBNAIL_EXTS:
            advisory("A2", f"video:thumbnail_loc {value!r} has extension "
                            f"{ext}, outside BMP/GIF/JPEG/PNG/WebP/SVG/AVIF")

    return {"path": rel, "index": index, "parent_loc": parent_loc,
            "tags": {name: by_name[name] for name in sorted(by_name)}}


def scan_file(path: Path, rel: str, opts: argparse.Namespace,
              census: dict) -> tuple[list[dict], list[dict], list[dict]]:
    """Return (entries, findings, advisories) for one XML file."""
    findings: list[dict] = []
    advisories: list[dict] = []
    entries: list[dict] = []
    try:
        raw = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        findings.append({"path": rel, "index": -1, "law": "V0",
                         "detail": f"unreadable file: {exc}"})
        census["sitemaps"] += 1
        return entries, findings, advisories
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        findings.append({"path": rel, "index": -1, "law": "V0",
                         "detail": f"unparsable XML: {exc}"})
        census["sitemaps"] += 1
        return entries, findings, advisories

    if local_name(root.tag) not in ("urlset", "sitemapindex"):
        census["skipped"] += 1
        return entries, findings, advisories
    census["sitemaps"] += 1

    videos = [el for el in root.iter() if is_video_entry(el.tag)]
    if not videos:
        census["sitemaps_without_video"] += 1
        return entries, findings, advisories

    declarations = sorted((prefix or "(default namespace)", uri)
                           for prefix, uri in XMLNS_DECL_RX.findall(raw))
    for prefix, uri in declarations:
        census["prefixes"].add(prefix)
        if uri.rstrip("/") != VIDEO_NS_DOC:
            advisories.append({"path": rel, "index": -1, "law": "A4",
                               "detail": f"video namespace {uri!r} is not "
                                         f"{VIDEO_NS_DOC!r}"})
    if not declarations:
        census["prefixes"].add("(undeclared)")

    parent_map = {child: parent for parent in root.iter()
                  for child in parent}
    url_els = [el for el in root.iter() if local_name(el.tag) == "url"]
    video_children = {id(child) for parent in url_els for child in parent
                      if is_video_element(child.tag)}
    for el in url_els:
        if not any(id(child) in video_children for child in el):
            loc = next((text_of(c) for c in el if local_name(c.tag) == "loc"),
                       "")
            advisories.append({"path": rel, "index": -1, "law": "A3",
                               "detail": f"<url> {loc!r} declares no "
                                         "video:video"})

    for index, el in enumerate(videos):
        parent = parent_map.get(el)
        parent_loc = ""
        if parent is not None and local_name(parent.tag) == "url":
            parent_loc = next((text_of(c) for c in parent
                               if local_name(c.tag) == "loc"), "")
        entries.append(scan_entry(el, parent, parent_loc, index, rel, opts,
                                  findings, advisories))
    census["video_entries"] += len(videos)
    return entries, findings, advisories


def discover(roots: list[Path], explicit: list[Path]) -> list[Path]:
    found: dict[Path, None] = {}
    for path in explicit:
        found[path.resolve()] = None
    for root in roots:
        for path in sorted(root.rglob("*.xml")):
            if not path.is_file():
                continue
            if ".git" in path.relative_to(root).parts:
                continue
            found[path.resolve()] = None
    return sorted(found)


def tally(rows: list[dict], key: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in rows:
        counts[row[key]] = counts.get(row[key], 0) + 1
    return dict(sorted(counts.items()))


def render_markdown(report: dict) -> str:
    census = report["census"]
    summary = report["summary"]
    lines = [
        "# Sitemap video-entry audit",
        "",
        f"- schema: `{report['schema']}`",
        f"- tool: `{report['tool']}`",
        f"- roots: {', '.join(report['inputs']['roots']) or '(none)'}",
        f"- files scanned: {census['files_scanned']} · sitemaps: "
        f"{census['sitemaps']} · without video: "
        f"{census['sitemaps_without_video']} · skipped non-sitemaps: "
        f"{census['skipped']} · video entries: {census['video_entries']}",
        f"- prefixes seen: {', '.join(census['prefixes']) or '(none)'}",
        f"- findings: {summary['findings_total']} · advisories: "
        f"{summary['advisories_total']} · exit: {report['exit_code']}",
        "",
        "## Entries with findings or advisories",
        "",
        "| file | entry | parent loc | findings | advisories |",
        "| --- | --- | --- | --- | --- |",
    ]
    for entry in report["entries"]:
        laws = [f["law"] for f in entry["findings"]]
        adv = [a["law"] for a in entry["advisories"]]
        if not laws and not adv:
            continue
        lines.append(f"| `{entry['path']}` | {entry['index']} | "
                     f"`{entry['parent_loc']}` | {', '.join(laws) or '-'} | "
                     f"{', '.join(adv) or '-'} |")
    if len(lines) == 13:
        lines.append("| - | - | - | - | - |")
    lines += ["", "## Totals by law", "",
              "| law | count |", "| --- | --- |"]
    for law, count in summary["findings_by_law"].items():
        lines.append(f"| {law} | {count} |")
    for law, count in summary["advisories_by_law"].items():
        lines.append(f"| {law} (advisory) | {count} |")
    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=TOOL,
        description="Validate video-sitemap entries standalone (no manifest).")
    parser.add_argument("--root", action="append", default=[],
                        help="directory walked recursively for *.xml")
    parser.add_argument("--sitemap", action="append", default=[],
                        help="explicit sitemap file")
    parser.add_argument("--md-out")
    parser.add_argument("--json-out")
    parser.add_argument("--max-description", type=int,
                        default=DEFAULT_MAX_DESCRIPTION)
    parser.add_argument("--min-duration", type=int,
                        default=DEFAULT_MIN_DURATION)
    parser.add_argument("--max-duration", type=int,
                        default=DEFAULT_MAX_DURATION)
    parser.add_argument("--strict-advisories", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        opts = parser.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0

    if not opts.root and not opts.sitemap:
        print("fail-closed: no --root and no --sitemap", file=sys.stderr)
        return 2
    if opts.max_description < 1 or opts.min_duration < 1:
        print("fail-closed: --max-description and --min-duration must be "
              ">= 1", file=sys.stderr)
        return 2
    if opts.max_duration < opts.min_duration:
        print("fail-closed: --max-duration < --min-duration", file=sys.stderr)
        return 2

    roots: list[Path] = []
    for raw in opts.root:
        path = Path(raw)
        if not path.exists():
            print(f"fail-closed: no such path {raw!r}", file=sys.stderr)
            return 2
        if not path.is_dir():
            print(f"fail-closed: {raw!r} is not a directory", file=sys.stderr)
            return 2
        if is_protected(path):
            print(f"fail-closed: {raw!r} is a protected tree", file=sys.stderr)
            return 2
        roots.append(path.resolve())
    explicit: list[Path] = []
    for raw in opts.sitemap:
        path = Path(raw)
        if not path.is_file():
            print(f"fail-closed: no such sitemap {raw!r}", file=sys.stderr)
            return 2
        if is_protected(path):
            print(f"fail-closed: {raw!r} is a protected tree", file=sys.stderr)
            return 2
        explicit.append(path.resolve())

    files = discover(roots, explicit)
    if not files:
        print("fail-closed: no *.xml found", file=sys.stderr)
        return 2

    scanned = set(files)
    for out in (opts.md_out, opts.json_out):
        if not out:
            continue
        target = Path(out).resolve()
        if target in scanned:
            print(f"fail-closed: output {out!r} is one of the scanned files",
                  file=sys.stderr)
            return 2

    census = {"files_scanned": len(files), "sitemaps": 0,
              "sitemaps_without_video": 0, "skipped": 0, "video_entries": 0,
              "prefixes": set()}
    entries: list[dict] = []
    findings: list[dict] = []
    advisories: list[dict] = []
    for path in files:
        rel = rel_of(path, roots)
        file_entries, file_findings, file_advisories = scan_file(
            path, rel, opts, census)
        entries += file_entries
        findings += file_findings
        advisories += file_advisories

    if census["video_entries"] == 0:
        print("fail-closed: zero video entries found", file=sys.stderr)
        return 2

    if opts.strict_advisories:
        findings = sorted(findings + advisories,
                          key=lambda r: (r["path"], r["index"], r["law"]))
        advisories = []

    for entry in entries:
        entry["findings"] = [f for f in findings
                             if f["path"] == entry["path"]
                             and f["index"] == entry["index"]]
        entry["advisories"] = [a for a in advisories
                               if a["path"] == entry["path"]
                               and a["index"] == entry["index"]]
    findings.sort(key=lambda r: (r["path"], r["index"], r["law"], r["detail"]))
    advisories.sort(key=lambda r: (r["path"], r["index"], r["law"],
                                   r["detail"]))
    entries.sort(key=lambda e: (e["path"], e["index"]))

    exit_code = 1 if findings else 0
    report = {
        "schema": SCHEMA,
        "tool": TOOL,
        "inputs": {
            "roots": sorted(r.as_posix() for r in roots),
            "sitemaps": sorted(p.as_posix() for p in explicit),
            "max_description": opts.max_description,
            "min_duration": opts.min_duration,
            "max_duration": opts.max_duration,
            "strict_advisories": opts.strict_advisories,
        },
        "census": {**census, "prefixes": sorted(census["prefixes"])},
        "summary": {
            "findings_total": len(findings),
            "advisories_total": len(advisories),
            "findings_by_law": tally(findings, "law"),
            "advisories_by_law": tally(advisories, "law"),
        },
        "entries": entries,
        "file_level_findings": [f for f in findings if f["index"] == -1],
        "file_level_advisories": [a for a in advisories if a["index"] == -1],
        "exit_code": exit_code,
    }

    if opts.json_out:
        Path(opts.json_out).write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8")
    if opts.md_out:
        Path(opts.md_out).write_text(render_markdown(report), encoding="utf-8")
    if not opts.json_out and not opts.md_out:
        print(json.dumps(report["summary"], indent=2, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
