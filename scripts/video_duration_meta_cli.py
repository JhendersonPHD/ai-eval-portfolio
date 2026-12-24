#!/usr/bin/env python3
"""video_duration_meta_cli.py — ISO-8601 VideoObject ``duration`` validator.

Read-only stdlib audit for the portfolio site: walks every JSON-LD block on
every local HTML page, collects all ``VideoObject`` nodes (including
``@graph``/nested arrays), and validates each node's ``duration`` field as
an ISO-8601 duration, then reports into Markdown.

Laws
----
R1 ``duration_missing`` — a VideoObject carries no ``duration`` (Google's
   video rich results require it; rc 1).
R2 ``duration_not_iso8601`` — the value is not an ISO-8601 duration string
   (bare ``"30"``, clock ``"0:30"``, empty ``"PT"``, or a JSON number
   instead of a string; case-insensitive P/T/H/M/S/W/Y/D grammar accepted;
   rc 1).
R3 ``duration_out_of_range`` — the parsed duration is <= 0 s or > 28800 s
   (Google video 1-28800 s band; rc 1).
A1 ``duration_noninteger_seconds`` advisory — a fractional component
   (e.g. ``PT12.25S``): valid ISO-8601, but int-second consumers
   (sitemap ``<video:duration>``, manifest ``duration_s``) truncate it
   (W325 check_video_sitemap.py tolerates |sitemap - manifest| <= 0.51 s);
   rc-neutral.

Total-seconds model: W=604800, Y=31557600, M=2629800 (30.44-day mean month
— video durations never carry Y/M in practice), D=86400, H=3600, M=60, S.

Exit codes: 0 clean, 1 findings, 2 InputLaw (missing root, zero pages).

Schema: ``l3-portfolio/video-duration-meta/v1``.

Complements ``check_videoobject_jsonld.py`` (node required fields +
name-uniqueness) and ``check_video_meta_parity.py`` (sitemap/manifest
parity); this CLI owns the duration FIELD format/range band.

Usage::

    python3 scripts/video_duration_meta_cli.py --root site \
        --md-out reports/video-duration-meta-2026-12-24.md \
        --json-out reports/video-duration-meta-2026-12-24.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

SCHEMA = "l3-portfolio/video-duration-meta/v1"

# ISO-8601 duration grammar (case-insensitive; every component optional but
# at least one must be present — "PT" alone is invalid).
_ISO_DUR_RE = re.compile(
    r"^[Pp](?:(?P<w>\d+(?:[.,]\d+)?)W)?"
    r"(?:(?P<y>\d+(?:[.,]\d+)?)Y)?"
    r"(?:(?P<m>\d+(?:[.,]\d+)?)M)?"
    r"(?:(?P<d>\d+(?:[.,]\d+)?)D)?"
    r"(?:[Tt](?:(?P<h>\d+(?:[.,]\d+)?)H)?"
    r"(?:(?P<mi>\d+(?:[.,]\d+)?)M)?"
    r"(?:(?P<s>\d+(?:[.,]\d+)?)S)?)?$",
    re.IGNORECASE)

_UNIT_SECONDS = {"w": 604800, "y": 31557600, "m": 2629800, "d": 86400,
                 "h": 3600, "mi": 60, "s": 1}

GOOGLE_MIN_S = 1.0
GOOGLE_MAX_S = 28800.0


def _parse_iso_duration(value: str) -> Optional[float]:
    """Parse an ISO-8601 duration into total seconds. None if not ISO."""
    match = _ISO_DUR_RE.match(value.strip())
    if not match or not any(match.groupdict().values()):
        return None
    total = 0.0
    for unit, seconds in _UNIT_SECONDS.items():
        raw = match.group(unit)
        if raw:
            total += float(raw.replace(",", ".")) * seconds
    return total


def _is_fractional(value: str) -> bool:
    return "." in value or "," in value


def _collect_videoobjects(data: Any) -> List[Dict[str, Any]]:
    """Every VideoObject node in a parsed JSON-LD payload, walk order."""
    out: List[Dict[str, Any]] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("@type") == "VideoObject":
                out.append(node)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(data)
    return out


def audit_page(page: Path, root: Path) -> Dict[str, Any]:
    """Audit one HTML page's JSON-LD VideoObject durations."""
    txt = page.read_text(encoding="utf-8", errors="replace")
    records: List[Dict[str, Any]] = []
    for block in re.finditer(
            r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>',
            txt, re.S | re.I):
        try:
            data = json.loads(block.group(1))
        except json.JSONDecodeError:
            continue
        for node in _collect_videoobjects(data):
            name = str(node.get("name", "?"))
            duration = node.get("duration")
            rec: Dict[str, Any] = {"page": str(page.relative_to(root)),
                                   "name": name, "duration": duration}
            if duration is None or (isinstance(duration, str)
                                    and not duration.strip()):
                rec["law"] = "duration_missing"
            elif not isinstance(duration, str):
                rec["law"] = "duration_not_iso8601"  # JSON number, not ISO
                rec["seconds"] = None
            else:
                seconds = _parse_iso_duration(duration)
                if seconds is None:
                    rec["law"] = "duration_not_iso8601"
                    rec["seconds"] = None
                elif seconds <= 0 or seconds > GOOGLE_MAX_S:
                    rec["law"] = "duration_out_of_range"
                    rec["seconds"] = seconds
                else:
                    rec["law"] = None
                    rec["seconds"] = seconds
                    rec["noninteger"] = _is_fractional(duration)
            records.append(rec)
    return {"page": str(page.relative_to(root)), "videoobjects": records}


def summarize(root: Path) -> Dict[str, Any]:
    """Audit every page. Deterministic (pages sorted, records in block
    order, findings law-sorted)."""
    pages = sorted(p for p in root.rglob("*.html") if p.is_file())
    results = [audit_page(p, root) for p in pages]
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    nodes_checked = 0
    for res in results:
        for rec in res["videoobjects"]:
            nodes_checked += 1
            if rec["law"]:
                findings.append({"page": rec["page"], "name": rec["name"],
                                 "law": rec["law"],
                                 "duration": rec["duration"]})
            elif rec.get("noninteger"):
                advisories.append({"page": rec["page"], "name": rec["name"],
                                   "law": "duration_noninteger_seconds",
                                   "duration": rec["duration"]})
    findings.sort(key=lambda f: (f["law"], f["page"], f["name"]))
    advisories.sort(key=lambda a: (a["page"], a["name"]))
    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    by_advice: Dict[str, int] = {}
    for a in advisories:
        by_advice[a["law"]] = by_advice.get(a["law"], 0) + 1
    return {
        "schema": SCHEMA,
        "root": str(root),
        "google_range_s": [GOOGLE_MIN_S, GOOGLE_MAX_S],
        "summary": {
            "pages": len(pages),
            "videoobjects_checked": nodes_checked,
            "findings": len(findings),
            "advisories": len(advisories),
            "by_law": dict(sorted(by_law.items())),
            "by_advisory": dict(sorted(by_advice.items())),
            "clean": not findings,
        },
        "findings": findings,
        "advisories": advisories,
        "pages": results,
    }


def render_md(payload: Dict[str, Any], title: str) -> str:
    s = payload["summary"]
    lines = [f"# {title}", "",
             f"- schema: `{payload['schema']}`",
             f"- root: `{payload['root']}`"
             f"  google duration band: {payload['google_range_s'][0]:g}"
             f"-{payload['google_range_s'][1]:g} s",
             f"- pages: {s['pages']}  VideoObject nodes: "
             f"{s['videoobjects_checked']}",
             f"- findings: {s['findings']}"
             f"  advisories: {s['advisories']}"
             f"  by_law: {json.dumps(s['by_law'], sort_keys=True)}"
             f"  by_advisory: {json.dumps(s['by_advisory'], sort_keys=True)}",
             f"- verdict: {'CLEAN' if s['clean'] else 'FINDINGS'}", ""]
    if s["findings"]:
        lines += ["## Findings", "",
                  "|page|name|law|duration|", "|---|---|---|---|"]
        for f in payload["findings"]:
            lines.append(f"|{f['page']}|{f['name']}|{f['law']}"
                         f"|{f.get('duration')!r}|")
        lines.append("")
    if payload["advisories"]:
        lines += ["## Advisories (rc-neutral)", "",
                  "|page|name|law|duration|", "|---|---|---|---|"]
        for a in payload["advisories"]:
            lines.append(f"|{a['page']}|{a['name']}|{a['law']}"
                         f"|{a['duration']}|")
        lines.append("")
    lines += ["## Per-page rollup", "",
              "|page|videoobjects|findings|advisories|",
              "|---|---|---|---|"]
    fmap: Dict[str, int] = {}
    amap: Dict[str, int] = {}
    for f in payload["findings"]:
        fmap[f["page"]] = fmap.get(f["page"], 0) + 1
    for a in payload["advisories"]:
        amap[a["page"]] = amap.get(a["page"], 0) + 1
    for res in payload["pages"]:
        n = len(res["videoobjects"])
        if n or fmap.get(res["page"]) or amap.get(res["page"]):
            lines.append(f"|{res['page']}|{n}"
                         f"|{fmap.get(res['page'], 0)}"
                         f"|{amap.get(res['page'], 0)}|")
    lines.append("")
    return "\n".join(lines)


def _inputlaw(msg: str) -> int:
    print(f"video-duration-meta InputLaw: {msg}", file=sys.stderr)
    return 2


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default="site",
                    help="HTML root to scan (default: site)")
    ap.add_argument("--md-out", default=None,
                    help="write the Markdown report here (default: stdout)")
    ap.add_argument("--json-out", default=None,
                    help="write the JSON payload here")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.exists():
        return _inputlaw(f"root missing: {root}")
    if not root.is_dir():
        return _inputlaw(f"root not a directory: {root}")
    payload = summarize(root)
    if payload["summary"]["pages"] == 0:
        return _inputlaw(f"zero HTML pages under {root}")

    md = render_md(payload, "VideoObject duration meta audit "
                            "(ISO-8601 field laws)")
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    else:
        print(md)
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1, sort_keys=True) + "\n",
            encoding="utf-8")
    s = payload["summary"]
    print(f"video-duration-meta: pages={s['pages']}"
          f" videoobjects={s['videoobjects_checked']}"
          f" findings={s['findings']} advisories={s['advisories']}"
          f" by_law={json.dumps(s['by_law'], sort_keys=True)}")
    return 0 if s["clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
