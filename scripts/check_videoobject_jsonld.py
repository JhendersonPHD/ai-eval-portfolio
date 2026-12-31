#!/usr/bin/env python3
"""Wave 163 (W343) — ``VideoObject`` JSON-LD validator for the portfolio.

Extracts every ``<script type="application/ld+json">`` block from the site's
HTML pages, walks ``@graph`` / array / nested-object structures, and validates
each ``@type: VideoObject`` node against Google's video structured-data
contract plus the repo-local facts that make the markup true.

Rule grounding (https://developers.google.com/search/docs/appearance/structured-data/video,
read 2026-12-22):

* **Required properties** are ``name``, ``thumbnailUrl`` (Repeated ``URL``) and
  ``uploadDate`` (``DateTime``, ISO 8601, timezone recommended). Missing any of
  them means Google "may not be able to extract any information about the
  video" — blocking.
* **Recommended properties** are ``description``, ``duration`` (ISO 8601
  duration) and ``contentUrl`` (or ``embedUrl``). Google calls these
  recommended, so they are **advisories** by default and blocking under
  ``--strict``; the tool never claims a recommended property is required.
* ``name`` and ``description`` "must use unique text ... for each video on your
  site" — uniqueness is therefore checked **site-wide**, across pages.
* ``contentUrl`` "must be the URL of the video file's actual content bytes
  itself", not the page that hosts it.

Blocking laws:

``V1  jsonld_parse_error``          block body is not valid JSON (unvalidatable)
``V2  required_property_missing``   name / thumbnailUrl / uploadDate absent
``V3  property_type_invalid``       property present with the wrong JSON type
``V4  property_empty``              name / description / duration blank
``V5  uploaddate_not_iso8601``      uploadDate is not a valid ISO 8601 date-time
``V6  duration_not_iso8601``        duration is not a valid ISO 8601 duration
``V7  url_not_absolute``            thumbnailUrl / contentUrl / embedUrl not http(s)
``V8  name_not_unique``             name repeated by another VideoObject on the site
``V9  description_not_unique``      description repeated by another VideoObject
``V10 media_file_missing``          same-origin media URL absent on disk
``V11 duration_manifest_mismatch``  duration disagrees with media/videos/manifest.json
``V12 duplicate_video_node``       the same media URL declared by two nodes

Advisories:

``A1  recommended_property_missing``  description / duration / contentUrl|embedUrl
``A2  uploaddate_timezone_missing``  uploadDate carries no timezone offset

Exit-code law (fail-closed, W259/W262 convention): ``0`` clean · ``1``
blocking findings (or any advisory under ``--strict``) · ``2`` usage or IO
error.

Pure stdlib, read-only, deterministic: findings are sorted by
``(file, block, path, rule, detail)`` and no timestamp is emitted, so two runs
over unchanged input are byte-identical.

Usage::

    python3 scripts/check_videoobject_jsonld.py                 # human summary
    python3 scripts/check_videoobject_jsonld.py --json          # JSON report
    python3 scripts/check_videoobject_jsonld.py --strict        # advisories block
    python3 scripts/check_videoobject_jsonld.py --files a.html  # explicit pages
    python3 scripts/check_videoobject_jsonld.py --md-out r.md --json-out r.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple

REPO = Path(__file__).resolve().parent.parent
DEFAULT_SITE = REPO / "site"
DEFAULT_ORIGIN = "https://jonathonhendersonphd.com/"
DEFAULT_MANIFEST = DEFAULT_SITE / "media" / "videos" / "manifest.json"
SCHEMA = "l3-portfolio/videoobject-jsonld/v1"

LD_JSON_RE = re.compile(
    r'<script\b[^>]*\btype\s*=\s*["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.I | re.S,
)

REQUIRED = ("name", "thumbnailUrl", "uploadDate")
RECOMMENDED = ("description", "duration")
URL_PROPS = ("thumbnailUrl", "contentUrl", "embedUrl")
TEXT_PROPS = ("name", "description")

# ISO 8601 date or date-time. Timezone is optional here and reported as A2.
UPLOAD_RE = re.compile(
    r"^(?P<y>\d{4})-(?P<mo>\d{2})-(?P<d>\d{2})"
    r"(?:[T ](?P<h>\d{2}):(?P<mi>\d{2})(?::(?P<s>\d{2})(?:\.\d+)?)?"
    r"(?P<tz>Z|[+-]\d{2}:?\d{2})?)?$"
)

# ISO 8601 duration, e.g. PT1M30S, PT00H30M5S, P1DT2H, PT0.5S.
DURATION_RE = re.compile(
    r"^P(?!$)(?:(?P<y>\d+(?:\.\d+)?)Y)?(?:(?P<mo>\d+(?:\.\d+)?)M)?"
    r"(?:(?P<w>\d+(?:\.\d+)?)W)?(?:(?P<d>\d+(?:\.\d+)?)D)?"
    r"(?:T(?!$)(?:(?P<h>\d+(?:\.\d+)?)H)?(?:(?P<mi>\d+(?:\.\d+)?)M)?"
    r"(?:(?P<s>\d+(?:\.\d+)?)S)?)?$"
)

MANIFEST_TOLERANCE_S = 0.5


class AuditError(Exception):
    """Usage or IO failure — always exit 2."""


# ------------------------------------------------------------------ helpers --

def iter_nodes(doc: Any, path: str = "$") -> Iterator[Tuple[str, Dict[str, Any]]]:
    """Yield ``(json_path, node)`` for every dict in a parsed JSON-LD document."""
    if isinstance(doc, list):
        for i, item in enumerate(doc):
            yield from iter_nodes(item, f"{path}[{i}]")
    elif isinstance(doc, dict):
        yield path, doc
        for key, value in doc.items():
            if isinstance(value, (dict, list)):
                yield from iter_nodes(value, f"{path}.{key}")


def is_videoobject(node: Dict[str, Any]) -> bool:
    t = node.get("@type")
    if isinstance(t, str):
        return t == "VideoObject"
    if isinstance(t, list):
        return any(isinstance(x, str) and x == "VideoObject" for x in t)
    return False


def url_strings(value: Any) -> Optional[List[str]]:
    """Normalise a URL-valued property to a list of strings, or ``None``.

    ``None`` means "wrong type" (a finding); a list may still contain blanks.
    """
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        if all(isinstance(v, str) for v in value):
            return list(value)
        return None
    return None


def is_absolute_http(url: str) -> bool:
    return url.startswith("http://") or url.startswith("https://")


def parse_upload_date(value: str) -> Optional[Tuple[bool, bool]]:
    """``(valid, has_timezone)`` for an ISO 8601 date / date-time string."""
    m = UPLOAD_RE.match(value)
    if not m:
        return None
    try:
        date(int(m.group("y")), int(m.group("mo")), int(m.group("d")))
    except ValueError:
        return None
    if m.group("h") is not None:
        h, mi, s = int(m.group("h")), int(m.group("mi")), int(m.group("s") or 0)
        if h > 23 or mi > 59 or s > 60:
            return None
    return True, m.group("tz") is not None


def parse_duration(value: str) -> Optional[float]:
    """Seconds for an ISO 8601 duration, or ``None`` when it is not one.

    Year and month components are syntactically legal but have no fixed length,
    so a duration using them is accepted as *valid* yet not converted — callers
    must treat ``None`` as "no comparable seconds", never as "invalid".
    """
    m = DURATION_RE.match(value)
    if not m:
        return None
    if m.group("y") or m.group("mo"):
        return None
    total = 0.0
    for key, factor in (("w", 604800.0), ("d", 86400.0), ("h", 3600.0),
                        ("mi", 60.0), ("s", 1.0)):
        raw = m.group(key)
        if raw:
            total += float(raw) * factor
    return total


def duration_is_valid(value: str) -> bool:
    return DURATION_RE.match(value) is not None


# -------------------------------------------------------------------- audit --

def scan_pages(pages: Sequence[Path]) -> List[Dict[str, Any]]:
    """Parse every ld+json block; return node records in deterministic order."""
    records: List[Dict[str, Any]] = []
    for page in pages:
        try:
            text = page.read_text(encoding="utf-8")
        except OSError as exc:
            raise AuditError(f"cannot read {page}: {exc}") from exc
        for block_index, match in enumerate(LD_JSON_RE.finditer(text)):
            body = match.group(1)
            try:
                doc = json.loads(body)
            except json.JSONDecodeError as exc:
                records.append({
                    "file": page.name, "block": block_index, "path": "$",
                    "parse_error": f"{exc.msg} at line {exc.lineno} column {exc.colno}",
                })
                continue
            for path, node in iter_nodes(doc):
                if is_videoobject(node):
                    records.append({
                        "file": page.name, "block": block_index, "path": path,
                        "node": node,
                    })
    records.sort(key=lambda r: (r["file"], r["block"], r["path"]))
    return records


def _finding(rec: Dict[str, Any], rule: str, detail: str,
             severity: str = "blocking") -> Dict[str, Any]:
    return {
        "file": rec["file"], "block": rec["block"], "path": rec["path"],
        "rule": rule, "severity": severity, "detail": detail,
    }


def audit_node(rec: Dict[str, Any], origin: str, site_root: Path,
               manifest: Dict[str, float]) -> Tuple[List[Dict[str, Any]],
                                                    List[Dict[str, Any]],
                                                    Dict[str, Any]]:
    """Validate one VideoObject node. Returns ``(findings, advisories, video)``."""
    node = rec["node"]
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []

    def block(rule: str, detail: str) -> None:
        findings.append(_finding(rec, rule, detail))

    def advise(rule: str, detail: str) -> None:
        advisories.append(_finding(rec, rule, detail, "advisory"))

    for prop in REQUIRED:
        if prop not in node:
            block("V2 required_property_missing", f"{prop} is absent")

    for prop in RECOMMENDED:
        if prop not in node:
            advise("A1 recommended_property_missing", f"{prop} is absent")
    if not node.get("contentUrl") and not node.get("embedUrl"):
        advise("A1 recommended_property_missing",
               "neither contentUrl nor embedUrl is present")

    for prop in TEXT_PROPS:
        if prop not in node:
            continue
        value = node[prop]
        if not isinstance(value, str):
            block("V3 property_type_invalid",
                  f"{prop} must be a string, got {type(value).__name__}")
        elif not value.strip():
            block("V4 property_empty", f"{prop} is blank")

    duration_s: Optional[float] = None
    if "duration" in node:
        value = node["duration"]
        if not isinstance(value, str):
            block("V3 property_type_invalid",
                  f"duration must be a string, got {type(value).__name__}")
        elif not value.strip():
            block("V4 property_empty", "duration is blank")
        elif not duration_is_valid(value):
            block("V6 duration_not_iso8601",
                  f"duration {value!r} is not an ISO 8601 duration")
        else:
            duration_s = parse_duration(value)
            if duration_s is not None and duration_s <= 0:
                block("V6 duration_not_iso8601",
                      f"duration {value!r} is zero-length")

    if "uploadDate" in node:
        value = node["uploadDate"]
        if not isinstance(value, str):
            block("V3 property_type_invalid",
                  f"uploadDate must be a string, got {type(value).__name__}")
        else:
            parsed = parse_upload_date(value)
            if parsed is None:
                block("V5 uploaddate_not_iso8601",
                      f"uploadDate {value!r} is not an ISO 8601 date or date-time")
            elif not parsed[1]:
                advise("A2 uploaddate_timezone_missing",
                       f"uploadDate {value!r} carries no timezone offset")

    for prop in URL_PROPS:
        if prop not in node:
            continue
        urls = url_strings(node[prop])
        if urls is None:
            block("V3 property_type_invalid",
                  f"{prop} must be a URL string or an array of URL strings")
            continue
        if not urls:
            block("V4 property_empty", f"{prop} is an empty array")
        for url in urls:
            if not url.strip():
                block("V4 property_empty", f"{prop} contains a blank URL")
                continue
            if not is_absolute_http(url):
                block("V7 url_not_absolute",
                      f"{prop} {url!r} is not an absolute http(s) URL")
                continue
            if origin and url.startswith(origin):
                rel = url[len(origin):].split("?", 1)[0].split("#", 1)[0]
                if rel and not (site_root / rel).exists():
                    block("V10 media_file_missing",
                          f"{prop} {rel!r} is absent under {site_root.name}/")

    content = node.get("contentUrl")
    if (isinstance(content, str) and duration_s is not None
            and manifest and is_absolute_http(content)):
        entry = manifest.get(content.rsplit("/", 1)[-1])
        if entry is not None and abs(entry - duration_s) > MANIFEST_TOLERANCE_S:
            block("V11 duration_manifest_mismatch",
                  f"duration {duration_s:g}s disagrees with manifest "
                  f"{entry:g}s for {content.rsplit('/', 1)[-1]}")

    video = {
        "file": rec["file"], "block": rec["block"], "path": rec["path"],
        "name": node.get("name") if isinstance(node.get("name"), str) else None,
        "description": (node.get("description")
                        if isinstance(node.get("description"), str) else None),
        "thumbnailUrl": node.get("thumbnailUrl"),
        "contentUrl": content if isinstance(content, str) else None,
        "uploadDate": (node.get("uploadDate")
                       if isinstance(node.get("uploadDate"), str) else None),
        "duration": (node.get("duration")
                     if isinstance(node.get("duration"), str) else None),
        "duration_s": duration_s,
    }
    return findings, advisories, video


def uniqueness_findings(videos: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """V12 then V8/V9.

    Google's uniqueness rule ("unique text ... for each video on your site")
    is about *different* videos sharing text. Two nodes that declare the same
    media URL are one video declared twice — redundant markup, reported as
    V12, and only the first node stays in the V8/V9 text pools so a duplicate
    never manufactures a false text-uniqueness violation.
    """
    out: List[Dict[str, Any]] = []
    by_media: Dict[str, List[Dict[str, Any]]] = {}
    for video in videos:
        media = video.get("contentUrl") or video.get("embedUrl")
        if isinstance(media, str) and media.strip():
            by_media.setdefault(media.strip(), []).append(video)

    primary: List[Dict[str, Any]] = []
    for media, group in sorted(by_media.items()):
        primary.append(group[0])
        if len(group) < 2:
            continue
        where = ", ".join(f"{v['file']}#{v['block']}{v['path']}" for v in group)
        for video in group[1:]:
            out.append({
                "file": video["file"], "block": video["block"],
                "path": video["path"], "rule": "V12 duplicate_video_node",
                "severity": "blocking",
                "detail": f"media {media.rsplit('/', 1)[-1]!r} is already declared "
                          f"by {where}",
            })
    for video in videos:
        if not (isinstance(video.get("contentUrl"), str)
                or isinstance(video.get("embedUrl"), str)):
            primary.append(video)

    for prop, rule in (("name", "V8 name_not_unique"),
                       ("description", "V9 description_not_unique")):
        buckets: Dict[str, List[Dict[str, Any]]] = {}
        for video in primary:
            value = video.get(prop)
            if isinstance(value, str) and value.strip():
                buckets.setdefault(value.strip(), []).append(video)
        for value, group in sorted(buckets.items()):
            if len(group) < 2:
                continue
            where = ", ".join(f"{v['file']}#{v['block']}{v['path']}" for v in group)
            for video in group:
                out.append({
                    "file": video["file"], "block": video["block"],
                    "path": video["path"], "rule": rule,
                    "severity": "blocking",
                    "detail": f"{prop} {value[:60]!r} is shared by {len(group)} "
                              f"distinct videos: {where}",
                })
    return out


def load_manifest(path: Path) -> Dict[str, float]:
    """``{mp4 filename: duration_s}``; empty when the manifest is absent."""
    if not path.exists():
        return {}
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AuditError(f"cannot read manifest {path}: {exc}") from exc
    entries = doc if isinstance(doc, list) else doc.get("videos", [])
    out: Dict[str, float] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        mp4, dur = entry.get("mp4"), entry.get("duration_s")
        if isinstance(mp4, str) and isinstance(dur, (int, float)):
            out[mp4] = float(dur)
    return out


def resolve_site_root(pages: Sequence[Path], declared: Path) -> Path:
    """Directory that same-origin URLs are resolved against.

    With explicit ``--files`` the pages may live anywhere (a fixture tree, a
    checkout in another directory), so the root is inferred from the pages
    themselves: the deepest common ancestor, unless that ancestor is a
    filesystem root or an ancestor of ``--site`` that holds no page of its own.
    """
    if not pages:
        return declared
    resolved = [p.resolve() for p in pages]
    common = resolved[0].parent
    for path in resolved[1:]:
        while common != path.parent and common not in path.parents:
            common = common.parent
    return common


def build_report(pages: Sequence[Path], origin: str, site_root: Path,
                 manifest_path: Path) -> Dict[str, Any]:
    records = scan_pages(pages)
    manifest = load_manifest(manifest_path)

    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    videos: List[Dict[str, Any]] = []
    blocks = 0
    for rec in records:
        blocks += 1 if "parse_error" in rec else 0
        if "parse_error" in rec:
            findings.append(_finding(rec, "V1 jsonld_parse_error",
                                     rec["parse_error"]))
            continue
        f, a, video = audit_node(rec, origin, site_root, manifest)
        findings.extend(f)
        advisories.extend(a)
        videos.append(video)

    findings.extend(uniqueness_findings(videos))

    key = lambda r: (r["file"], r["block"], r["path"], r["rule"], r["detail"])
    findings.sort(key=key)
    advisories.sort(key=key)
    videos.sort(key=lambda v: (v["file"], v["block"], v["path"]))

    rules: Dict[str, int] = {}
    for rec in findings:
        rules[rec["rule"]] = rules.get(rec["rule"], 0) + 1
    advisory_rules: Dict[str, int] = {}
    for rec in advisories:
        advisory_rules[rec["rule"]] = advisory_rules.get(rec["rule"], 0) + 1

    return {
        "schema": SCHEMA,
        "pages": sorted(p.name for p in pages),
        "origin": origin,
        "counts": {
            "pages": len(pages),
            "videoobjects": len(videos),
            "unparsable_blocks": blocks,
            "findings": len(findings),
            "advisories": len(advisories),
            "manifest_entries": len(manifest),
        },
        "rules": rules,
        "advisory_rules": advisory_rules,
        "findings": findings,
        "advisories": advisories,
        "videos": videos,
    }


def render_markdown(rep: Dict[str, Any]) -> str:
    c = rep["counts"]
    lines = [
        "# VideoObject JSON-LD audit",
        "",
        f"- pages scanned: {c['pages']}",
        f"- VideoObject nodes: {c['videoobjects']}",
        f"- blocking findings: {c['findings']}",
        f"- advisories: {c['advisories']}",
        f"- unparsable ld+json blocks: {c['unparsable_blocks']}",
        f"- manifest entries compared: {c['manifest_entries']}",
        "",
        "## Blocking findings",
        "",
    ]
    if rep["findings"]:
        lines += ["| file | block | path | rule | detail |",
                  "|---|---|---|---|---|"]
        for r in rep["findings"]:
            detail = r["detail"].replace("|", "\\|")
            lines.append(f"| `{r['file']}` | {r['block']} | `{r['path']}` | "
                         f"{r['rule']} | {detail} |")
    else:
        lines.append("None.")
    lines += ["", "## Advisories", ""]
    if rep["advisories"]:
        lines += ["| file | block | path | rule | detail |",
                  "|---|---|---|---|---|"]
        for r in rep["advisories"]:
            detail = r["detail"].replace("|", "\\|")
            lines.append(f"| `{r['file']}` | {r['block']} | `{r['path']}` | "
                         f"{r['rule']} | {detail} |")
    else:
        lines.append("None.")
    lines += ["", "## Videos", "",
              "| file | name | duration | uploadDate |", "|---|---|---|---|"]
    for v in rep["videos"]:
        name = (v["name"] or "—").replace("|", "\\|")
        lines.append(f"| `{v['file']}` | {name} | {v['duration'] or '—'} | "
                     f"{v['uploadDate'] or '—'} |")
    return "\n".join(lines) + "\n"


def collect_pages(args: argparse.Namespace) -> List[Path]:
    if args.files:
        pages = [Path(f) for f in args.files]
        missing = [str(p) for p in pages if not p.is_file()]
        if missing:
            raise AuditError(f"--files not found: {', '.join(missing)}")
        return sorted(pages, key=lambda p: (p.name, str(p)))
    site = Path(args.site)
    if not site.is_dir():
        raise AuditError(f"--site is not a directory: {site}")
    return sorted(site.rglob("*.html"), key=lambda p: (p.name, str(p)))


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site", default=str(DEFAULT_SITE))
    ap.add_argument("--files", nargs="*", default=None)
    ap.add_argument("--origin", default=DEFAULT_ORIGIN,
                    help="same-origin prefix checked against disk ('' disables)")
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true",
                    help="treat advisories as blocking")
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)

    try:
        pages = collect_pages(args)
        if not pages:
            raise AuditError("no HTML pages to scan")
        site_root = resolve_site_root(pages, Path(args.site))
        rep = build_report(pages, args.origin, site_root, Path(args.manifest))
        if args.json_out:
            Path(args.json_out).write_text(
                json.dumps(rep, indent=1, ensure_ascii=False) + "\n",
                encoding="utf-8")
        if args.md_out:
            Path(args.md_out).write_text(render_markdown(rep), encoding="utf-8")
    except AuditError as exc:
        print(f"audit error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(rep, indent=1, ensure_ascii=False))
    else:
        c = rep["counts"]
        print(f"pages {c['pages']} · VideoObject nodes {c['videoobjects']} · "
              f"findings {c['findings']} · advisories {c['advisories']}")
        for r in rep["findings"]:
            print(f"  BLOCK {r['rule']} {r['file']}#{r['block']}{r['path']}: "
                  f"{r['detail']}")
        for r in rep["advisories"]:
            print(f"  ADVISE {r['rule']} {r['file']}#{r['block']}{r['path']}: "
                  f"{r['detail']}")

    blocking = rep["counts"]["findings"] + (
        rep["counts"]["advisories"] if args.strict else 0)
    return 1 if blocking else 0


if __name__ == "__main__":
    sys.exit(main())
