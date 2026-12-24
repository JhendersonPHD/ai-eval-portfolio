#!/usr/bin/env python3
"""check_video_explainer_parity.py — case-study MP4 <-> VideoObject JSON-LD parity.

Wave 425 (ft5_l3_jobhunt_outreach_packs lane; PORTFOLIO-VIDEO-OVERHAUL-SPEC-
2026-12-22.md: "30s visual explainer videos for remaining projects/studies,
VideoObject JSON-LD parity").

For every local case-study HTML page (``site/case-studies/*.html``) that
embeds at least one MP4 (``<video src>`` or ``<source src>``), the CLI checks
the page carries a matching ``VideoObject`` JSON-LD node whose DURATION and
TITLE agree with the site's video manifest (``site/media/videos/manifest.json``
— the ffprobe-pinned source of truth: ``duration_s`` + ``title`` per ``mp4``
basename).

Laws (pinned by tests/test_wave425_video_explainer_parity.py):

  - MP4_LAW: an embedded mp4 absent from the manifest -> ``manifest_missing``
    (the page references a video the manifest does not know).
  - VIDEOOBJECT_MISSING_LAW: an embedded mp4 with a manifest entry but no
    VideoObject node whose ``contentUrl`` basename equals the mp4 basename
    -> ``videoobject_missing``.
  - DURATION_LAW: the matching node's ``duration`` must equal
    ``PT{int(round(duration_s))}S`` (the site ISO-8601 convention, same
    derivation as check_walkthrough_hook_parity._duration_iso)
    -> else ``duration_mismatch``.
  - TITLE_LAW: the matching node's ``name`` must equal the manifest entry's
    ``title`` -> else ``title_mismatch``.
  - InputLaw rc 2: missing/unreadable page or manifest, page is a directory,
    malformed JSON-LD block, manifest entry without mp4/title/duration_s.

Node discovery: every ``<script type="application/ld+json">`` block is parsed
and walked through ``@graph`` / lists / nested dicts for ``@type ==
"VideoObject"`` (or a list containing it). Matching is by contentUrl BASENAME,
never by position — a page may embed several videos.

Exit codes (W343/W259 fail-closed convention): 0 = clean, 1 = findings,
2 = InputLaw.

Pure stdlib, read-only, deterministic: findings sorted by
(page, mp4, kind); no clock; byte-identical across runs.

Usage::

    python3 scripts/check_video_explainer_parity.py                 # summary
    python3 scripts/check_video_explainer_parity.py --json          # JSON
    python3 scripts/check_video_explainer_parity.py --page a.html b.html
    python3 scripts/check_video_explainer_parity.py --md-out r.md --json-out r.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
MANIFEST = SITE / "media" / "videos" / "manifest.json"
DEFAULT_PAGES_GLOB = "case-studies/*.html"

OUT_SCHEMA = "ai-eval-portfolio/video-explainer-parity/v1"
_KINDS = ("manifest_missing", "videoobject_missing",
          "duration_mismatch", "title_mismatch")

_LD_RE = re.compile(
    r'<script[^>]+type="application/ld\+json"[^>]*>(.*?)</script>', re.S)
_VIDEO_SRC_RE = re.compile(
    r'<(?:video|source)[^>]*\bsrc="([^"]+\.mp4)"', re.I)


def duration_iso(duration_s: float) -> str:
    """Site convention: PT{int(round(s))}S (30.0 -> PT30S, 12.0 -> PT12S)."""
    return "PT%dS" % int(round(duration_s))


def _walk_video_objects(node, out: list) -> None:
    if isinstance(node, dict):
        t = node.get("@type")
        if t == "VideoObject" or (isinstance(t, list)
                                  and "VideoObject" in t):
            out.append(node)
        for v in node.values():
            _walk_video_objects(v, out)
    elif isinstance(node, list):
        for v in node:
            _walk_video_objects(v, out)


def video_objects(html: str) -> list:
    nodes = []
    for m in _LD_RE.finditer(html):
        try:
            doc = json.loads(m.group(1))
        except json.JSONDecodeError as exc:
            raise ValueError(f"malformed JSON-LD block: {exc}") from exc
        _walk_video_objects(doc, nodes)
    return nodes


def embedded_mp4_basenames(html: str) -> list:
    seen = []
    for m in _VIDEO_SRC_RE.finditer(html):
        base = m.group(1).rsplit("/", 1)[-1]
        if base not in seen:
            seen.append(base)
    return seen


def load_manifest(path: Path) -> dict:
    if not path.exists():
        raise ValueError(f"manifest not found: {path}")
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"manifest unreadable: {exc}") from exc
    if not isinstance(doc, list):
        raise ValueError("manifest must be a JSON array")
    by_mp4 = {}
    for entry in doc:
        mp4 = entry.get("mp4")
        if not mp4 or "title" not in entry or "duration_s" not in entry:
            raise ValueError(
                "manifest entry without mp4/title/duration_s: "
                f"{str(entry)[:80]}")
        by_mp4[mp4] = entry
    return by_mp4


def _node_for(nodes: list, mp4: str):
    for n in nodes:
        cu = n.get("contentUrl") or n.get("embedUrl") or ""
        if isinstance(cu, str) and cu.rsplit("/", 1)[-1] == mp4:
            return n
    return None


def check_page(page: Path, by_mp4: dict):
    """Return (findings, n_manifest_mp4s) for one page. InputLaw raises."""
    if page.is_dir():
        raise ValueError(f"page is a directory: {page}")
    try:
        html = page.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"cannot read {page}: {exc}") from exc
    findings = []
    nodes = video_objects(html)
    n_manifest = 0
    for mp4 in embedded_mp4_basenames(html):
        entry = by_mp4.get(mp4)
        rec = {"page": page.name, "mp4": mp4}
        if entry is None:
            findings.append({**rec, "kind": "manifest_missing",
                             "detail": "embedded mp4 absent from manifest"})
            continue
        n_manifest += 1
        node = _node_for(nodes, mp4)
        if node is None:
            findings.append({**rec, "kind": "videoobject_missing",
                             "detail": "no VideoObject node whose contentUrl "
                                       f"ends in {mp4}"})
            continue
        want_dur = duration_iso(entry["duration_s"])
        got_dur = node.get("duration")
        if got_dur != want_dur:
            findings.append({**rec, "kind": "duration_mismatch",
                             "detail": f"node duration {got_dur!r} != "
                                       f"manifest {want_dur!r}"})
        want_title = entry["title"]
        got_title = node.get("name")
        if got_title != want_title:
            findings.append({**rec, "kind": "title_mismatch",
                             "detail": f"node name {got_title!r} != "
                                       f"manifest title {want_title!r}"})
    return findings, n_manifest


def render_md(results: list, pages: list, embedded: int) -> str:
    total = sum(len(r) for r in results)
    lines = ["# Video explainer parity sheet — case-study MP4s vs "
             "VideoObject JSON-LD (W425 family)", ""]
    by_kind = {k: 0 for k in _KINDS}
    for r in results:
        for f in r:
            by_kind[f["kind"]] += 1
    lines.append(
        f"**Pages:** {len(pages)}  ·  **Embedded manifest MP4s:** {embedded}"
        f"  ·  **Findings:** {total}  ·  "
        + "  ·  ".join(f"**{k}:** {by_kind[k]}" for k in _KINDS))
    lines.append("")
    if not total:
        lines.append("Every case-study page's embedded MP4s carry matching "
                     "VideoObject duration + title nodes.")
        lines.append("")
    else:
        lines.append("| page | mp4 | kind | detail |")
        lines.append("|---|---|---|---|")
        for r in results:
            for f in r:
                lines.append(f"| {f['page']} | {f['mp4']} | {f['kind']} | "
                             f"{f['detail']} |")
        lines.append("")
    lines.append(
        "_Laws: MP4_LAW (embedded mp4 absent from manifest) / "
        "VIDEOOBJECT_MISSING_LAW (no VideoObject node whose contentUrl "
        "basename equals the mp4) / DURATION_LAW (node duration == "
        "PT{int(round(duration_s))}S, site ISO convention) / TITLE_LAW "
        "(node name == manifest title). Node matching by contentUrl "
        "basename, never position. Findings sorted by (page, mp4, kind); "
        "manifest = site/media/videos/manifest.json (ffprobe-pinned)._")
    lines.append("")
    return "\n".join(lines)


def render_json(results: list, pages: list, embedded: int) -> str:
    doc = {
        "schema": OUT_SCHEMA,
        "counts": {
            "pages": len(pages),
            "embedded_mp4s": embedded,
            "findings": sum(len(r) for r in results),
            "by_kind": {k: sum(1 for r in results for f in r
                               if f["kind"] == k) for k in _KINDS},
        },
        "pages": [str(p) for p in pages],
        "violations": [f for r in results for f in r],
    }
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Case-study MP4 <-> VideoObject JSON-LD duration/title "
                    "parity checker (manifest-pinned).")
    ap.add_argument("--page", type=Path, nargs="+", default=None,
                    help="explicit page(s); default: %s under site/"
                         % DEFAULT_PAGES_GLOB)
    ap.add_argument("--manifest", type=Path, default=MANIFEST)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out", type=Path, default=None)
    ap.add_argument("--json-out", type=Path, default=None)
    args = ap.parse_args(argv)

    try:
        by_mp4 = load_manifest(args.manifest)
    except ValueError as exc:
        print(f"InputLaw: {exc}", file=sys.stderr)
        return 2

    if args.page:
        pages = sorted(args.page, key=str)
    else:
        pages = sorted(SITE.glob(DEFAULT_PAGES_GLOB), key=str)
        if not pages:
            print(f"InputLaw: no pages match {DEFAULT_PAGES_GLOB} under "
                  f"{SITE}", file=sys.stderr)
            return 2

    results = []
    embedded = 0
    for p in pages:
        try:
            r, n_man = check_page(p, by_mp4)
        except ValueError as exc:
            print(f"InputLaw: {exc}", file=sys.stderr)
            return 2
        embedded += n_man
        r.sort(key=lambda f: (f["page"], f["mp4"], f["kind"]))
        results.append(r)
    results.sort(key=lambda r: [(f["page"], f["mp4"], f["kind"])
                                for f in r])

    if args.md_out:
        args.md_out.write_text(
            render_md(results, pages, embedded), encoding="utf-8")
    if args.json_out:
        args.json_out.write_text(
            render_json(results, pages, embedded), encoding="utf-8")
    if args.md_out or args.json_out:
        total = sum(len(r) for r in results)
        print(f"wrote outputs ({total} findings)")
    else:
        print(render_json(results, pages, embedded) if args.json
              else render_md(results, pages, embedded), end="")
    return 1 if any(results) else 0


if __name__ == "__main__":
    sys.exit(main())
