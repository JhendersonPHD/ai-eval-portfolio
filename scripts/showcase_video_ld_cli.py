#!/usr/bin/env python3
"""showcase_video_ld_cli.py — FT7 Wave 80: VideoObject JSON-LD required-field checker.

Per local HTML file: extracts <script type="application/ld+json"> blocks
(including @graph and @type-as-array), finds VideoObject nodes, checks the
Google/schema.org required set with real value semantics (not regex shape):
  V1 no VideoObject node found, V2 invalid JSON in an ld+json block,
  V3 block containing a VideoObject lacks @context,
  V4 missing/empty name, V5 missing/empty description,
  V6 missing uploadDate, V7 uploadDate not a real ISO 8601 datetime,
  V8 missing duration, V9 duration not a valid ISO 8601 PT duration (or PT0S),
  V10 missing thumbnailUrl, V11 thumbnailUrl not a non-empty array of
      absolute https URLs (bare string flagged),
  V12 neither contentUrl nor embedUrl present, V13 contentUrl/embedUrl
      not absolute https,
  V14 publisher present but not an object with a non-empty name.
Distinct from check_videoobject_jsonld.py (V1-V12 presence + uploadDate regex
shape), portfolio_jsonld_req_cli.py (all-type date semantics), and
port_jsonld_vid_cli.py (hasPart/potentialAction/expires). Stdlib only;
rc 0 clean / 1 findings / 2 usage-IO. Air-gap guard.
Ref: https://schema.org/VideoObject (required: name, description, uploadDate,
duration, thumbnailUrl, contentUrl|embedUrl).
"""
from __future__ import annotations
import argparse, json, os, re, sys
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/showcase-video-ld/v1"
BANNED_PREFIXES = ("/home/jonathon/ZWork", "/home/jonathon/Probate")
BANNED_NEEDLES = ("/mnt/backup",)
DUR_RE = re.compile(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?$")


class InputError(Exception):
    pass


def guard_path(path: str) -> Path:
    norm = os.path.normpath(os.path.abspath(os.path.expanduser(path)))
    if any(norm == p or norm.startswith(p + "/") for p in BANNED_PREFIXES) or any(n in norm for n in BANNED_NEEDLES):
        raise InputError(f"guarded path (L2/L3 air-gap): {path}")
    return Path(norm)


def _is_video(node) -> bool:
    if not isinstance(node, dict):
        return False
    t = node.get("@type")
    return t == "VideoObject" or (isinstance(t, list) and "VideoObject" in t)


def _nodes(data):
    """Yield (node, in_graph) for dict/list/@graph payloads."""
    if isinstance(data, dict):
        if "@graph" in data and isinstance(data["@graph"], list):
            for n in data["@graph"]:
                yield n, True
        else:
            yield data, False
    elif isinstance(data, list):
        for n in data:
            yield n, False


def _valid_datetime(value) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def _valid_duration(value) -> bool:
    if not isinstance(value, str):
        return False
    m = DUR_RE.match(value.strip())
    if not m or not any(m.groups()):
        return False
    return any(float(g) > 0 for g in m.groups() if g)


def _abs_https(value) -> bool:
    return isinstance(value, str) and value.strip().startswith("https://") and " " not in value.strip()


class LdParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []  # (line, text)
        self._in_ld, self._buf, self._line = False, [], 0
    def handle_starttag(self, tag, attrs):
        if tag == "script" and (dict(attrs).get("type") or "").strip().lower() == "application/ld+json":
            self._in_ld, self._buf, self._line = True, [], self.getpos()[0]
    def handle_endtag(self, tag):
        if tag == "script" and self._in_ld:
            self.blocks.append((self._line, "".join(self._buf)))
            self._in_ld = False
    def handle_data(self, data):
        if self._in_ld:
            self._buf.append(data)


def scan_file(path: Path) -> dict:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        raise InputError(f"{path}: {e}")
    p = LdParser(); p.feed(text)
    errors = []
    def add(law, line, msg):
        errors.append({"law": law, "line": line, "message": msg})
    found = 0
    for line, raw in p.blocks:
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as e:
            add("V2", line, f"invalid JSON in ld+json block: {e.msg}")
            continue
        videos = [(n, g) for n, g in _nodes(data) if _is_video(n)]
        if not videos:
            continue
        if isinstance(data, dict) and "@context" not in data:
            add("V3", line, "ld+json block with VideoObject lacks @context")
        for node, _g in videos:
            found += 1
            if not isinstance(node.get("name"), str) or not node["name"].strip():
                add("V4", line, "VideoObject missing/empty name")
            if not isinstance(node.get("description"), str) or not node["description"].strip():
                add("V5", line, "VideoObject missing/empty description")
            if "uploadDate" not in node:
                add("V6", line, "VideoObject missing uploadDate")
            elif not _valid_datetime(node["uploadDate"]):
                add("V7", line, f"uploadDate not a real ISO 8601 datetime: {node['uploadDate']!r}")
            if "duration" not in node:
                add("V8", line, "VideoObject missing duration")
            elif not _valid_duration(node["duration"]):
                add("V9", line, f"duration not a valid ISO 8601 PT duration: {node['duration']!r}")
            thumbs = node.get("thumbnailUrl")
            if "thumbnailUrl" not in node:
                add("V10", line, "VideoObject missing thumbnailUrl")
            elif not isinstance(thumbs, list) or not thumbs or not all(_abs_https(u) for u in thumbs):
                add("V11", line, f"thumbnailUrl must be a non-empty array of absolute https URLs: {thumbs!r}")
            if "contentUrl" not in node and "embedUrl" not in node:
                add("V12", line, "VideoObject needs contentUrl or embedUrl")
            for key in ("contentUrl", "embedUrl"):
                if key in node and not _abs_https(node[key]):
                    add("V13", line, f"{key} not absolute https: {node[key]!r}")
            if "publisher" in node:
                pub = node["publisher"]
                if not isinstance(pub, dict) or not isinstance(pub.get("name"), str) or not pub["name"].strip():
                    add("V14", line, f"publisher must be an object with a non-empty name: {pub!r}")
    if not found:
        add("V1", 0, "no VideoObject node found in any ld+json block")
    return {"schema": SCHEMA, "file": str(path), "video_objects": found,
            "errors": sorted(errors, key=lambda e: (e["line"], e["law"]))}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("targets", nargs="+", help="HTML files to check")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        results = [scan_file(guard_path(t)) for t in args.targets]
    except InputError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for r in results:
            for e in r["errors"]:
                print(f"{r['file']}:{e['line']} {e['law']} {e['message']}")
            print(f"{r['file']}: {r['video_objects']} VideoObject(s), {len(r['errors'])} findings")
    return 1 if any(r["errors"] for r in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
