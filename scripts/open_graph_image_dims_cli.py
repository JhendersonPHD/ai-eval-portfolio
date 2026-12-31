#!/usr/bin/env python3
"""open_graph_image_dims_cli.py — og:image social-preview guidance AUDIT (report CLI).

For every local HTML page under ``--root`` (default ``site/``), collect the
``<meta property="og:image">`` tags (exact property match — ``og:image:width``
/ ``og:image:height`` / ``og:image:secure_url`` are NOT og:image tags), map
each content URL to a file under ``--root``, and parse its INTRINSIC
dimensions from the file header only — PNG IHDR / JPEG SOFn / WebP
VP8X|VP8|VP8L. The header probes are delegated to ``check_og_image_dims.py``
via importlib (W405 reuse precedent, same as ``video_poster_dims_cli.py``);
stdlib struct only, zero image libraries, zero network.

The parsed dimensions are checked against the 1200x630 social-preview
guidance (Facebook "Images in Link Shares" hi-res recommendation; the OG
protocol itself mandates no size — platform convention, live-cited 2026-12-24):

  IDEAL = 1200x630 (ratio 1.904762 ~ 1.91:1).

Laws (one verdict per og:image tag, first law wins):
  H1 ``og_asset_missing``   content URL maps to no local file under --root
                            (data: URIs and unresolvable external hosts)
  H2 ``dims_undecidable``   file resolves, but no header probe decodes it
  H3 ``below_guideline``    w < 1200 or h < 630 (below FB's hi-res card)
  H4 ``aspect_mismatch``    |actual_ratio - 1.904762| / 1.904762 exceeds
                            ``--tolerance`` (default 1% relative)
  A1 ``og_meta_absent``     ADVISORY, rc-neutral: page carries zero og:image
                            meta (the per-asset ``check_og_image_dims.py`` G1
                            law owns og_meta_missing as an error; this CLI's
                            page-level surface is the guidance check)

Absolute URLs map host-independently: the URL's path is resolved against
``--root`` (``https://site.example/media/x.webp`` -> ``<root>/media/x.webp``);
relative URLs resolve against the page's directory.

Outputs a Markdown report (``--md-out``, or stdout when omitted) plus optional
JSON (``--json-out``). Deterministic: pages sorted, records in document
order, byte-identical across runs. Zero clock.

rc: 0 clean | 1 findings | 2 InputLaw (root missing / not a dir / zero pages /
negative tolerance / missing probe module).
Schema: ``l3-portfolio/open-graph-image-dims/v1``
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote, urlparse
from importlib import util

SCHEMA = "l3-portfolio/open-graph-image-dims/v1"
GUIDELINE_W = 1200
GUIDELINE_H = 630
GUIDELINE_RATIO = GUIDELINE_W / GUIDELINE_H
DEFAULT_TOLERANCE = 0.01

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


class _OGCollector(HTMLParser):
    """One-pass collector of <meta property="og:image"> tags (exact match)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.og_images: List[Tuple[int, str]] = []  # (line, content)

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag != "meta":
            return
        d = {(k or "").lower(): (v or "") for k, v in attrs}
        if d.get("property") == "og:image":
            self.og_images.append((self.getpos()[0], d.get("content", "")))


def _asset_target(url: str, page: Path, root: Path) -> Tuple[Optional[Path], str]:
    """Resolve an og:image content URL to a local file. Returns (path|None, kind).

    kind: "local" (resolves), "missing" (data:/external-no file), "empty".
    Absolute URLs map host-independently: the URL path resolves under --root.
    """
    raw = unquote(url).strip()
    if not raw:
        return (None, "empty")
    parsed = urlparse(raw)
    if parsed.scheme in ("http", "https"):
        rel = parsed.path.lstrip("/")
        if not rel:
            return (None, "missing")
        return (root / rel, "local")
    if parsed.scheme:  # data:, mailto:, ...
        return (None, "missing")
    if raw.startswith("/"):  # root-relative path
        return (root / raw.lstrip("/"), "local")
    return (page.parent / raw, "local")  # page-relative path


def audit_page(page: Path, root: Path, tolerance: float) -> Dict[str, Any]:
    """Audit one HTML page; every og:image tag record carries its verdict."""
    collector = _OGCollector()
    try:
        collector.feed(page.read_text(encoding="utf-8", errors="replace"))
    except OSError as exc:  # unreadable page -> honest error record
        return {"page": str(page.relative_to(root)), "error": str(exc),
                "records": []}
    records: List[Dict[str, Any]] = []
    for line_no, url in collector.og_images:
        rec: Dict[str, Any] = {"line": line_no, "og_image": url}
        target, kind = _asset_target(url, page, root)
        if kind == "missing" or target is None or not target.is_file():
            rec["verdict"] = "og_asset_missing"
            records.append(rec)
            continue
        try:
            rel = str(target.resolve().relative_to(root.resolve()))
        except ValueError:
            rel = str(target)
        rec["asset_path"] = rel
        dims = _probe_dims(target)
        if not dims:
            rec["verdict"] = "dims_undecidable"
            records.append(rec)
            continue
        w, h = dims
        rec["actual_wh"] = [w, h]
        rec["actual_ratio"] = round(w / h, 6)
        if w < GUIDELINE_W or h < GUIDELINE_H:
            rec["verdict"] = "below_guideline"
        else:
            ratio = w / h
            dev = abs(ratio - GUIDELINE_RATIO) / GUIDELINE_RATIO
            rec["rel_deviation"] = round(dev, 6)
            if dev > tolerance:
                rec["verdict"] = "aspect_mismatch"
            else:
                rec["verdict"] = "ok"
        records.append(rec)
    return {"page": str(page.relative_to(root)), "records": records}


def summarize(root: Path, tolerance: float) -> Dict[str, Any]:
    pages = sorted(p for p in root.rglob("*.html") if p.is_file())
    results = [audit_page(p, root, tolerance) for p in pages]
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    checked = 0
    for res in results:
        recs = res["records"]
        checked += len(recs)
        if not recs:
            advisories.append({"page": res["page"], "law": "og_meta_absent"})
        for rec in recs:
            if rec["verdict"] == "ok":
                continue
            findings.append({"page": res["page"], **rec})
    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["verdict"]] = by_law.get(f["verdict"], 0) + 1
    return {
        "schema": SCHEMA,
        "root": str(root),
        "tolerance": tolerance,
        "guideline": [GUIDELINE_W, GUIDELINE_H],
        "summary": {
            "pages": len(pages),
            "pages_with_og": len(pages) - sum(
                1 for r in results if not r["records"]),
            "og_tags_checked": checked,
            "og_meta_absent": sum(1 for r in results if not r["records"]),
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
    gw, gh = payload["guideline"]
    lines = [f"# {title}", "",
             f"- schema: `{payload['schema']}`",
             f"- root: `{payload['root']}`  tolerance: {payload['tolerance']}"
             f"  guideline: {gw}x{gh}",
             f"- pages: {s['pages']}  with og:image: {s['pages_with_og']}"
             f"  og tags checked: {s['og_tags_checked']}"
             f"  og-meta-absent (advisory): {s['og_meta_absent']}",
             f"- findings: {s['findings']}  by_law:"
             f" {json.dumps(s['by_law'], sort_keys=True)}",
             f"- verdict: {'CLEAN' if s['clean'] else 'FINDINGS'}", ""]
    if s["findings"]:
        lines += ["## Findings", "",
                  "|page|line|law|og:image|actual|dev|",
                  "|---|---|---|---|---|---|"]
        for f in payload["findings"]:
            aw = f.get("actual_wh")
            actual = (f"{aw[0]}x{aw[1]}" if aw else "-")
            lines.append(
                f"|{f['page']}|{f['line']}|{f['verdict']}|{f['og_image']}"
                f"|{actual}|{f.get('rel_deviation', '-')}|")
        lines.append("")
    if payload["advisories"]:
        lines += ["## Advisories (rc-neutral)", ""]
        for a in payload["advisories"]:
            lines.append(f"- {a['page']} `{a['law']}`")
        lines.append("")
    lines += ["## Per-page rollup", "",
              "|page|og_tags|findings|advisory|",
              "|---|---|---|---|"]
    fmap: Dict[str, int] = {}
    amap: Dict[str, int] = {}
    for f in payload["findings"]:
        fmap[f["page"]] = fmap.get(f["page"], 0) + 1
    for a in payload["advisories"]:
        amap[a["page"]] = amap.get(a["page"], 0) + 1
    for res in payload["pages"]:
        lines.append(f"|{res['page']}|{len(res['records'])}"
                     f"|{fmap.get(res['page'], 0)}"
                     f"|{amap.get(res['page'], 0)}|")
    lines.append("")
    return "\n".join(lines)


def _inputlaw(msg: str) -> int:
    print(f"open-graph-image-dims InputLaw: {msg}", file=sys.stderr)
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

    md = render_md(payload, "Open Graph image dimensions audit (1200x630 guidance)")
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    else:
        print(md)
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1, sort_keys=True) + "\n",
            encoding="utf-8")
    s = payload["summary"]
    print(f"open-graph-image-dims: pages={s['pages']} checked={s['og_tags_checked']}"
          f" findings={s['findings']} advisories={s['og_meta_absent']}"
          f" by_law={json.dumps(s['by_law'], sort_keys=True)}")
    return 0 if s["clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
