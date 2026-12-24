#!/usr/bin/env python3
"""video_poster_dims_cli.py — video-poster declared-aspect AUDIT (report CLI).

For every local HTML page under ``--root`` (default ``site/``), collect the
``<video>`` elements that carry a ``poster`` attribute, resolve each poster on
disk relative to the page, and parse its INTRINSIC dimensions from the file
header only — PNG IHDR / JPEG SOFn / WebP VP8X|VP8|VP8L. The header probes are
delegated to ``check_og_image_dims.py`` via importlib (W405 reuse precedent);
stdlib struct only, zero image libraries, zero network.

The parsed aspect ratio is compared against the DECLARED aspect ratio of the
same ``<video>`` tag:

  declared = ``width``/``height`` attributes when both are positive integers,
  else the inline ``style`` ``aspect-ratio: W / H`` pair,
  else advisory A1 (nothing declared -> ratio unchecked, rc-neutral).

Laws:
  V1 ``poster_missing``    poster attribute set, file does not resolve on disk
  V2 ``dims_undecidable``  poster resolves, but no header probe decodes it
  V3 ``aspect_mismatch``   |actual_ratio - declared_ratio| / declared_ratio
                           exceeds ``--tolerance`` (default 1% relative)
  A1 ``no_declared_dims``  ADVISORY, rc-neutral: neither width/height nor
                           aspect-ratio declared on the tag

A ``<video>`` with no poster attribute is skipped and counted as
``posters_absent`` (the W318 manifest auditor owns manifest-side posters).
Ratio comparison, not absolute-dimension comparison: a 640x360 declaration
over a 1280x720 poster PASSES (both 16:9) — the contract is the aspect.

Outputs a Markdown report (``--md-out``, or stdout when omitted) plus optional
JSON (``--json-out``). Deterministic: pages sorted, records in page order,
byte-identical across runs.

rc: 0 clean | 1 findings | 2 InputLaw (root missing / not a dir / zero pages /
missing probe module).
Schema: ``l3-portfolio/video-poster-dims/v1``
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote
from importlib import util

SCHEMA = "l3-portfolio/video-poster-dims/v1"
DEFAULT_TOLERANCE = 0.01
_AR_RX = re.compile(r"aspect-ratio\s*:\s*(\d+(?:\.\d+)?)\s*(?:/|\s)\s*(\d+(?:\.\d+)?)", re.I)

_dims_of = None  # lazy importlib delegate


def _probe_dims(path: Path) -> Optional[Tuple[int, int]]:
    """Intrinsic dims via check_og_image_dims probes (importlib, W405 pattern)."""
    global _dims_of
    if _dims_of is None:
        sibling = Path(__file__).resolve().parent / "check_og_image_dims.py"
        if not sibling.is_file():
            raise FileNotFoundError(f"probe module missing: {sibling}")
        spec = util.spec_from_file_location("_og_image_dims_probe", sibling)
        mod = util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _dims_of = mod.dims_of
    return _dims_of(path)


class _VideoCollector(HTMLParser):
    """One-pass collector of <video> tag attributes (poster/width/height/style)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.videos: List[Dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag == "video":
            self.videos.append({k: (v or "") for k, v in attrs})


def _declared_ratio(attrs: Dict[str, str]) -> Tuple[Optional[float], str]:
    """Resolve the declared aspect ratio. Returns (ratio|None, source)."""
    w_raw, h_raw = attrs.get("width", ""), attrs.get("height", "")
    try:
        w, h = int(w_raw), int(h_raw)
    except ValueError:
        w = h = 0
    if w > 0 and h > 0:
        return (w / h, "width/height-attrs")
    m = _AR_RX.search(attrs.get("style", ""))
    if m:
        aw, ah = float(m.group(1)), float(m.group(2))
        if aw > 0 and ah > 0:
            return (aw / ah, "style-aspect-ratio")
    return (None, "none")


def _poster_rel(attrs: Dict[str, str]) -> Optional[str]:
    poster = unquote(attrs.get("poster", "")).strip()
    return poster or None


def audit_page(page: Path, root: Path, tolerance: float) -> Dict[str, Any]:
    """Audit one HTML page; every <video poster> record carries its verdict."""
    collector = _VideoCollector()
    try:
        collector.feed(page.read_text(encoding="utf-8", errors="replace"))
    except OSError as exc:  # unreadable page -> InputLaw upstream; be honest
        return {"page": str(page.relative_to(root)), "error": str(exc),
                "records": [], "posters_absent": 0}
    records: List[Dict[str, Any]] = []
    absent = 0
    for line_no, attrs in ((i + 1, a) for i, a in enumerate(collector.videos)):
        poster = _poster_rel(attrs)
        if poster is None:
            absent += 1
            continue
        declared, source = _declared_ratio(attrs)
        target = (page.parent / poster).resolve()
        rec: Dict[str, Any] = {
            "line": line_no, "poster": poster,
            "declared_ratio": round(declared, 6) if declared else None,
            "declared_source": source,
            "declared_wh": [attrs.get("width", ""), attrs.get("height", "")],
        }
        try:
            rel = str(target.relative_to(root.resolve()))
        except ValueError:
            rel = str(target)
        rec["poster_path"] = rel
        if not target.is_file():
            rec["verdict"] = "poster_missing"
            records.append(rec)
            continue
        dims = _probe_dims(target)
        if not dims:
            rec["verdict"] = "dims_undecidable"
            records.append(rec)
            continue
        aw, ah = dims
        rec["actual_wh"] = [aw, ah]
        rec["actual_ratio"] = round(aw / ah, 6)
        if declared is None:
            rec["verdict"] = "no_declared_dims"  # advisory A1, rc-neutral
        elif abs(aw / ah - declared) / declared > tolerance:
            rec["verdict"] = "aspect_mismatch"
            rec["rel_deviation"] = round(abs(aw / ah - declared) / declared, 6)
        else:
            rec["verdict"] = "ok"
        records.append(rec)
    return {"page": str(page.relative_to(root)), "records": records,
            "posters_absent": absent}


def summarize(root: Path, tolerance: float) -> Dict[str, Any]:
    pages = sorted(p for p in root.rglob("*.html") if p.is_file())
    results = [audit_page(p, root, tolerance) for p in pages]
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    checked = 0
    for res in results:
        for rec in res["records"]:
            if rec["verdict"] in ("poster_missing", "dims_undecidable",
                                  "aspect_mismatch"):
                checked += 1
                findings.append({"page": res["page"], **rec})
            elif rec["verdict"] == "no_declared_dims":
                checked += 1
                advisories.append({"page": res["page"], **rec})
            elif rec["verdict"] == "ok":
                checked += 1

    # posters_absent is per-page; recount deterministically
    absent = sum(res.get("posters_absent", 0) for res in results)
    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["verdict"]] = by_law.get(f["verdict"], 0) + 1
    return {
        "schema": SCHEMA,
        "root": str(root),
        "tolerance": tolerance,
        "summary": {
            "pages": len(pages),
            "videos_checked": checked,
            "posters_absent": absent,
            "findings": len(findings),
            "advisories": len(advisories),
            "by_law": dict(sorted(by_law.items())),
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
             f"- root: `{payload['root']}`  tolerance: {payload['tolerance']}",
             f"- pages: {s['pages']}  videos checked: {s['videos_checked']}"
             f"  posters absent (skipped): {s['posters_absent']}",
             f"- findings: {s['findings']}  advisories: {s['advisories']}"
             f"  by_law: {json.dumps(s['by_law'], sort_keys=True)}",
             f"- verdict: {'CLEAN' if s['clean'] else 'FINDINGS'}", ""]
    if s["findings"]:
        lines += ["## Findings", "",
                  "|page|line|law|poster|declared|actual|dev|",
                  "|---|---|---|---|---|---|---|"]
        for f in payload["findings"]:
            lines.append(
                f"|{f['page']}|{f['line']}|{f['verdict']}|{f['poster']}"
                f"|{f.get('declared_ratio')}"
                f"|{f.get('actual_wh', ['?', '?'])[0]}x{f.get('actual_wh', ['?', '?'])[1]}"
                f"|{f.get('rel_deviation', '-')}|")
        lines.append("")
    if payload["advisories"]:
        lines += ["## Advisories (rc-neutral)", ""]
        for a in payload["advisories"]:
            lines.append(f"- {a['page']}:{a['line']} `{a['poster']}` "
                         f"({a['declared_source']})")
        lines.append("")
    lines += ["## Per-page rollup", "",
              "|page|videos|checked|findings|advisories|absent|",
              "|---|---|---|---|---|---|"]
    fmap: Dict[str, int] = {}
    amap: Dict[str, int] = {}
    for f in payload["findings"]:
        fmap[f["page"]] = fmap.get(f["page"], 0) + 1
    for a in payload["advisories"]:
        amap[a["page"]] = amap.get(a["page"], 0) + 1
    for res in payload["pages"]:
        recs = res.get("records", [])
        chk = sum(1 for r in recs if r["verdict"] != "no_declared_dims")
        adv = sum(1 for r in recs if r["verdict"] == "no_declared_dims")
        lines.append(f"|{res['page']}|{len(recs) + res.get('posters_absent', 0)}"
                     f"|{chk}|{fmap.get(res['page'], 0)}|{amap.get(res['page'], 0)}"
                     f"|{res.get('posters_absent', 0)}|")
    lines.append("")
    return "\n".join(lines)


def _inputlaw(msg: str) -> int:
    print(f"video-poster-dims InputLaw: {msg}", file=sys.stderr)
    return 2


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default="site",
                    help="HTML root to scan (default: site)")
    ap.add_argument("--md-out", default=None,
                    help="write the Markdown report here (default: stdout)")
    ap.add_argument("--json-out", default=None,
                    help="write the JSON payload here")
    ap.add_argument("--tolerance", type=float, default=DEFAULT_TOLERANCE,
                    help="relative aspect tolerance (default 0.01 = 1%%)")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.exists():
        return _inputlaw(f"root missing: {root}")
    if not root.is_dir():
        return _inputlaw(f"root not a directory: {root}")
    if args.tolerance < 0:
        return _inputlaw(f"negative tolerance: {args.tolerance}")
    try:
        payload = summarize(root, args.tolerance)
    except FileNotFoundError as exc:
        return _inputlaw(str(exc))
    if payload["summary"]["pages"] == 0:
        return _inputlaw(f"zero HTML pages under {root}")

    md = render_md(payload, "Video poster declared-aspect audit")
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    else:
        print(md)
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1, sort_keys=True) + "\n",
            encoding="utf-8")
    s = payload["summary"]
    print(f"video-poster-dims: pages={s['pages']} checked={s['videos_checked']}"
          f" findings={s['findings']} advisories={s['advisories']}"
          f" by_law={json.dumps(s['by_law'], sort_keys=True)}",
          file=sys.stderr)
    return 0 if s["clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())