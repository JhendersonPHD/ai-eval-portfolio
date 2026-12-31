#!/usr/bin/env python3
"""check_video_object_parity.py — W351 VideoObject JSON-LD thumbnail parity audit.

Parses synthetic HTML pages, extracts every ``<script type="application/ld+json">``
block (including ``@graph`` containers) and every ``<video>`` element, and audits
each VideoObject against Google video rich-result law:

  J0  ld+json block fails json.loads                    -> finding
  V1  VideoObject without duration                      -> finding
  V2  VideoObject without uploadDate                    -> finding
  V3  VideoObject without thumbnailUrl                  -> finding
  V4  VideoObject without contentUrl                    -> finding
  V5  duration is not an ISO-8601 duration              -> finding
  V6  uploadDate is not ISO-8601 (YYYY-MM-DD prefix)    -> finding
  P1  <video src==contentUrl> poster != thumbnailUrl
      (poster absent also fires; thumbnailUrl absent is V3, not P1) -> finding
  A1  contentUrl with no matching <video> on the page   -> advisory
  A2  thumbnailUrl is not WebP                          -> advisory

Citations (search_hub 2026-12-23):
  schemacheck.dev/schema-types/video — contentUrl/duration ISO 8601
    (e.g. PT4M30S), rich-result-tagged properties.
  mironsoft.de/en/blog/seo-videoobject-schema-video-seo-implementation —
    thumbnailUrl + uploadDate mandatory for rich-result eligibility;
    duration ISO-8601 (PT10M32S), plain second counts wrong.
  brandstory.in/blogs/video-schema; frontendchecklist.io/rules/seo/video —
    VideoObject required fields.

Exit-code law: 0 clean, 1 findings, 2 read errors (read errors win).
Stdlib only. No clock. Deterministic sort by (file, line, law).
"""
import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/video-object-parity/v1"

_LAWS = ("J0", "V1", "V2", "V3", "V4", "V5", "V6", "P1")
_ADVS = ("A1", "A2")
_KINDS = {
    "J0": "ldjson_parse_error",
    "V1": "video_missing_duration",
    "V2": "video_missing_uploadDate",
    "V3": "video_missing_thumbnailUrl",
    "V4": "video_missing_contentUrl",
    "V5": "video_duration_format",
    "V6": "video_uploadDate_format",
    "P1": "thumbnail_parity_mismatch",
    "A1": "thumbnail_parity_orphan",
    "A2": "thumbnail_non_webp",
}

_DUR_RE = re.compile(
    r"^P(?:\d+[YWMD])*(?:T(?:\d+H)?(?:\d+M)?(?:\d+(?:\.\d+)?S)?)?$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}")


class _PageParser(HTMLParser):
    """Collect ld+json blocks and <video> elements with 1-based line numbers."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []   # {"line": int, "text": str}
        self.videos = []   # {"line": int, "src": str|None, "poster": str|None}
        self._cur = None

    def handle_starttag(self, tag, attrs):
        m = dict(attrs)
        if tag == "script" and (m.get("type") or "").strip() == "application/ld+json":
            self._cur = {"line": self.getpos()[0], "parts": []}
        elif tag == "video":
            self.videos.append({"line": self.getpos()[0],
                                "src": m.get("src"),
                                "poster": m.get("poster")})

    def handle_data(self, data):
        if self._cur is not None:
            self._cur["parts"].append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self._cur is not None:
            self._flush_block()

    def close(self):
        super().close()
        if self._cur is not None:
            self._flush_block()

    def _flush_block(self):
        text = "".join(self._cur.pop("parts"))
        self.blocks.append({"line": self._cur["line"], "text": text})
        self._cur = None


def _zero_counts():
    counts = {"blocks_total": 0, "videoobjects_total": 0}
    counts.update({k: 0 for k in _LAWS + _ADVS})
    return counts


def _types(node):
    t = node.get("@type")
    if isinstance(t, str):
        return [t]
    if isinstance(t, list):
        return [x for x in t if isinstance(x, str)]
    return []


def _is_video_object(node):
    return "VideoObject" in _types(node)


def _iter_nodes(data):
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    if isinstance(data, dict):
        g = data.get("@graph")
        if isinstance(g, list):
            return [x for x in g if isinstance(x, dict)]
        return [data]
    return []


def _missing(v):
    return v is None or (isinstance(v, str) and not v.strip())


def _fmt(v):
    return "-" if v is None else str(v)


def _video_line(v):
    return ("VideoObject %r duration=%s uploadDate=%s thumbnailUrl=%s "
            "contentUrl=%s" % (v["name"], _fmt(v["duration"]),
                               _fmt(v["uploadDate"]), _fmt(v["thumbnailUrl"]),
                               _fmt(v["contentUrl"])))


def _audit_video_object(node, line, videos, counts, findings, advisories, out):
    def fire(law, detail):
        counts[law] += 1
        findings.append({"line": line, "law": law, "kind": _KINDS[law],
                         "detail": detail})

    name = node.get("name")
    dur = node.get("duration")
    if _missing(dur):
        fire("V1", "VideoObject %r has no duration" % (name,))
    elif (not isinstance(dur, str) or not _DUR_RE.match(dur)
          or not any(c.isdigit() for c in dur)):
        fire("V5", "duration %r is not an ISO-8601 duration (e.g. PT2M30S)"
             % (dur,))

    ud = node.get("uploadDate")
    if _missing(ud):
        fire("V2", "VideoObject %r has no uploadDate" % (name,))
    elif not isinstance(ud, str) or not _DATE_RE.match(ud):
        fire("V6", "uploadDate %r is not ISO-8601 (YYYY-MM-DD...)" % (ud,))

    tu = node.get("thumbnailUrl")
    if _missing(tu):
        fire("V3", "VideoObject %r has no thumbnailUrl" % (name,))
    elif isinstance(tu, str) and not tu.lower().endswith(".webp"):
        counts["A2"] += 1
        advisories.append({"line": line, "law": "A2", "kind": _KINDS["A2"],
                           "detail": "thumbnailUrl %r is not WebP" % (tu,)})

    cu = node.get("contentUrl")
    if _missing(cu):
        fire("V4", "VideoObject %r has no contentUrl" % (name,))
    else:
        matched = None
        for v in videos:
            if v["src"] == cu:
                matched = v
                break
        if matched is None:
            counts["A1"] += 1
            advisories.append({
                "line": line, "law": "A1", "kind": _KINDS["A1"],
                "detail": ("contentUrl %r has no embedded <video> on the "
                           "page — poster parity unverifiable" % (cu,))})
        else:
            poster = matched["poster"]
            if tu is not None and poster != tu:
                fire("P1", "poster %s != thumbnailUrl %s"
                     % (_fmt(poster), tu))

    out.append({"line": line, "name": name, "duration": dur,
                "uploadDate": ud, "thumbnailUrl": tu, "contentUrl": cu})


def audit_text(name, text):
    """Audit one HTML document; returns the per-file record."""
    p = _PageParser()
    p.feed(text)
    p.close()
    videos = p.videos

    findings = []
    advisories = []
    block_census = []
    videos_out = []
    counts = _zero_counts()

    for b in p.blocks:
        counts["blocks_total"] += 1
        try:
            data = json.loads(b["text"])
        except ValueError as exc:
            counts["J0"] += 1
            findings.append({
                "line": b["line"], "law": "J0", "kind": _KINDS["J0"],
                "detail": "ld+json block at line %d failed to parse: %s"
                          % (b["line"], exc)})
            block_census.append({"line": b["line"], "parse": "error",
                                 "videoobjects": 0})
            continue
        nvo = 0
        for node in _iter_nodes(data):
            if not _is_video_object(node):
                continue
            nvo += 1
            counts["videoobjects_total"] += 1
            _audit_video_object(node, b["line"], videos, counts, findings,
                                advisories, videos_out)
        block_census.append({"line": b["line"], "parse": "ok",
                             "videoobjects": nvo})

    findings.sort(key=lambda x: (x["line"], x["law"]))
    advisories.sort(key=lambda x: (x["line"], x["law"]))
    return {"file": name, "blocks": block_census, "videos": videos_out,
            "counts": counts, "findings": findings, "advisories": advisories}


def audit_paths(paths):
    files = []
    for pth in paths:
        try:
            text = Path(pth).read_text(encoding="utf-8")
        except OSError as exc:
            files.append({"file": pth, "read_error": str(exc), "blocks": [],
                          "videos": [], "counts": _zero_counts(),
                          "findings": [], "advisories": []})
            continue
        files.append(audit_text(pth, text))

    all_findings = []
    all_advisories = []
    for f in files:
        for x in f["findings"]:
            all_findings.append(dict(x, file=f["file"]))
        for x in f["advisories"]:
            all_advisories.append(dict(x, file=f["file"]))
    all_findings.sort(key=lambda x: (x["file"], x["line"], x["law"]))
    all_advisories.sort(key=lambda x: (x["file"], x["line"], x["law"]))

    return {"schema": SCHEMA, "files_scanned": len(files),
            "blocks_total": sum(f["counts"]["blocks_total"] for f in files),
            "videoobjects_total":
                sum(f["counts"]["videoobjects_total"] for f in files),
            "by_law": {k: sum(f["counts"][k] for f in files) for k in _LAWS},
            "advisories": {k: sum(f["counts"][k] for f in files)
                           for k in _ADVS},
            "read_errors": sum(1 for f in files if "read_error" in f),
            "findings": all_findings, "advisories_list": all_advisories,
            "files": files}


def render_md(res):
    L = ["# video-object-parity audit", ""]
    L.append("schema: %s" % SCHEMA)
    L.append("")
    L.append("files_scanned: %d" % res["files_scanned"])
    L.append("blocks_total: %d" % res["blocks_total"])
    L.append("videoobjects_total: %d" % res["videoobjects_total"])
    for k in _LAWS:
        L.append("%s %s: %d" % (k, _KINDS[k], res["by_law"][k]))
    for k in _ADVS:
        L.append("%s %s (advisory): %d" % (k, _KINDS[k], res["advisories"][k]))
    L.append("")
    for f in res["files"]:
        L.append("## %s" % f["file"])
        L.append("")
        if "read_error" in f:
            L.append("read error: %s" % f["read_error"])
            L.append("")
            continue
        nerr = sum(1 for b in f["blocks"] if b["parse"] == "error")
        L.append("blocks: %d (parse errors %d) | videoobjects: %d | "
                 "findings: %d | advisories: %d"
                 % (f["counts"]["blocks_total"], nerr,
                    f["counts"]["videoobjects_total"], len(f["findings"]),
                    len(f["advisories"])))
        L.append("")
        if f["videos"]:
            L.append("### VideoObjects")
            for v in f["videos"]:
                L.append("- line %d: %s" % (v["line"], _video_line(v)))
            L.append("")
        if f["findings"]:
            L.append("### Findings")
            for x in f["findings"]:
                L.append("- line %d: [%s] %s — %s"
                         % (x["line"], x["law"], x["kind"], x["detail"]))
            L.append("")
        if f["advisories"]:
            L.append("### Advisories")
            for x in f["advisories"]:
                L.append("- line %d: [%s] %s — %s"
                         % (x["line"], x["law"], x["kind"], x["detail"]))
            L.append("")
    return "\n".join(L)


def main(argv):
    ap = argparse.ArgumentParser(
        prog="check_video_object_parity.py",
        description="VideoObject JSON-LD thumbnail parity audit (W351).")
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--json", action="store_true",
                    help="print the full audit JSON")
    ap.add_argument("--md", action="store_true",
                    help="print the Markdown report")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the default per-video listing")
    args = ap.parse_args(argv)

    res = audit_paths(args.paths)

    if args.json:
        print(json.dumps(res, indent=2, sort_keys=True))
    elif args.md:
        print(render_md(res), end="")
    elif not args.quiet:
        for f in res["files"]:
            for v in f["videos"]:
                print("- line %d: %s" % (v["line"], _video_line(v)))

    if res["read_errors"]:
        return 2
    return 1 if res["findings"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
