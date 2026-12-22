#!/usr/bin/env python3
"""W325 — video-sitemap XML schema & URL parity validator (XML -> JSON/MD).

SCHEMA l3-portfolio/video-sitemap-validator/v1. Pure stdlib, no deps.

Validates a Google video sitemap (<video:video> extension, namespace
http://www.google.com/schemas/sitemap-video/1.1) against the site video
manifest (slug-keyed mp4/poster/duration_s entries) under four laws:

  S1 schema   — every <video:video> needs a non-empty <video:title> AND
                <video:content_loc> or <video:player_loc>;
                <video:thumbnail_loc> is recommended (thumbnail_missing).
  S2 parity   — every manifest slug has a video:video whose
                content_loc/thumbnail_loc basenames match the manifest
                mp4/poster (content_mismatch / thumbnail_mismatch), and
                every sitemap entry maps back to a manifest slug
                (missing_sitemap_entry / orphan_sitemap_entry).
  S3 duration — <video:duration> accepts bare seconds ("30") or ISO-8601
                (PT30S / PT#H#M#S / #S); |sitemap - manifest| <= 0.51 s
                (duration_mismatch / duration_unparsable).
  S4 disk     — loc URLs resolve under the site root (scheme+host stripped)
                to existing files (loc_file_missing).

Fail-closed (rc 2, no partial report): missing_sitemap / malformed_xml /
no_video_entries / missing_manifest. Exit 0 clean / 2 findings.
Markdown report is deterministic (no timestamps -> byte-identical re-runs).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/video-sitemap-validator/v1"
SM_NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
VIDEO_NS = "http://www.google.com/schemas/sitemap-video/1.1"
DURATION_TOL_S = 0.51

REPO_ROOT = Path(__file__).resolve().parents[1]

BARE_SECS_RX = re.compile(r"^\d+(?:\.\d+)?$")
BARE_S_RX = re.compile(r"^(\d+(?:\.\d+)?)S$", re.IGNORECASE)
ISO_PT_RX = re.compile(
    r"^PT(?:(\d+(?:\.\d+)?)H)?(?:(\d+(?:\.\d+)?)M)?(?:(\d+(?:\.\d+)?)S)?$",
    re.IGNORECASE,
)


def resolve_input(p: str) -> Path:
    """cwd-first-then-repo-root path resolution (W324 pattern)."""
    cand = Path(p)
    if cand.is_absolute():
        return cand
    for base in (Path.cwd(), REPO_ROOT):
        q = base / cand
        if q.exists():
            return q
    return Path.cwd() / cand


def parse_duration_s(txt: str | None) -> float | None:
    """Bare seconds, '#S', or ISO-8601 PT#H#M#S -> seconds; else None."""
    if txt is None:
        return None
    t = txt.strip()
    if not t:
        return None
    if BARE_SECS_RX.match(t):
        return float(t)
    m = BARE_S_RX.match(t)
    if m:
        return float(m.group(1))
    m = ISO_PT_RX.match(t)
    if m and any(m.groups()):
        h, mi, s = (float(g) if g else 0.0 for g in m.groups())
        return h * 3600.0 + mi * 60.0 + s
    return None


def text_of(el: ET.Element, tag: str) -> str | None:
    child = el.find(f"{{{VIDEO_NS}}}{tag}")
    if child is None or child.text is None:
        return None
    t = child.text.strip()
    return t or None


def loc_to_path(loc: str, site_root: Path) -> Path:
    """Absolute URL -> site-root-relative path; bare path -> as-is."""
    parts = urlsplit(loc)
    if parts.scheme in ("http", "https") and parts.netloc:
        return site_root / parts.path.lstrip("/")
    return site_root / loc.lstrip("/")


def audit(sitemap_path: Path, manifest_path: Path, site_root: Path) -> dict:
    findings: list[dict] = []

    def add(code: str, slug: str | None = None, detail: str = "") -> None:
        findings.append({"code": code, "slug": slug, "detail": detail})

    if not sitemap_path.exists():
        add("missing_sitemap", None, str(sitemap_path))
        return {"schema": SCHEMA, "findings": findings, "fatal": True}
    try:
        tree = ET.parse(sitemap_path)
    except ET.ParseError as exc:
        add("malformed_xml", None, str(exc))
        return {"schema": SCHEMA, "findings": findings, "fatal": True}
    root = tree.getroot()

    url_entries = root.findall(f"{{{SM_NS}}}url")
    video_els = list(root.iter(f"{{{VIDEO_NS}}}video"))
    if not video_els:
        add("no_video_entries", None, str(sitemap_path))

    if not manifest_path.exists():
        add("missing_manifest", None, str(manifest_path))
        return {"schema": SCHEMA, "findings": findings, "fatal": True}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, list) or not manifest:
        add("missing_manifest", None, "manifest not a non-empty list")
        return {"schema": SCHEMA, "findings": findings, "fatal": True}

    # S1+S3+S4 per sitemap entry (parse everything once).
    parsed_entries: list[dict] = []
    for vel in video_els:
        thumb = text_of(vel, "thumbnail_loc")
        content = text_of(vel, "content_loc")
        player = text_of(vel, "player_loc")
        title = text_of(vel, "title")
        dur_raw = text_of(vel, "duration")
        entry = {
            "thumb": thumb,
            "content": content,
            "player": player,
            "title": title,
            "dur_raw": dur_raw,
            "dur_s": parse_duration_s(dur_raw),
        }
        if not title:
            add("title_empty", None, thumb or content or "(no loc)")
        if not content and not player:
            add("content_loc_missing", None, thumb or title or "(no title)")
        if not thumb:
            add("thumbnail_missing", None, title or content or "(no content)")
        if dur_raw is not None and entry["dur_s"] is None:
            add("duration_unparsable", None, dur_raw)
        for loc, kind in ((thumb, "thumbnail"), (content, "content"), (player, "player")):
            if loc and not loc_to_path(loc, site_root).exists():
                add("loc_file_missing", None, f"{kind}: {loc}")
        parsed_entries.append(entry)

    # S2 parity: manifest slug <-> sitemap entry by media basenames.
    matched: set[int] = set()
    for m in manifest:
        slug = m.get("slug") or "(no-slug)"
        mp4 = m.get("mp4") or ""
        poster = m.get("poster") or ""
        dur = m.get("duration_s")
        hit = None
        for i, e in enumerate(parsed_entries):
            tb = Path(urlsplit(e["thumb"]).path).name if e["thumb"] else ""
            cb = Path(urlsplit(e["content"]).path).name if e["content"] else ""
            if (poster and tb == poster) or (mp4 and cb == mp4):
                hit = i
                break
        if hit is None:
            add("missing_sitemap_entry", slug, f"{poster} / {mp4}")
            continue
        matched.add(hit)
        e = parsed_entries[hit]
        tb = Path(urlsplit(e["thumb"]).path).name if e["thumb"] else ""
        cb = Path(urlsplit(e["content"]).path).name if e["content"] else ""
        if mp4 and cb and cb != mp4:
            add("content_mismatch", slug, f"sitemap={cb} manifest={mp4}")
        if poster and tb and tb != poster:
            add("thumbnail_mismatch", slug, f"sitemap={tb} manifest={poster}")
        if e["dur_s"] is not None and isinstance(dur, (int, float)):
            if abs(e["dur_s"] - float(dur)) > DURATION_TOL_S:
                add("duration_mismatch", slug,
                    f"sitemap={e['dur_s']} manifest={dur}")
    for i, e in enumerate(parsed_entries):
        if i in matched:
            continue
        slug = Path(urlsplit(e["content"] or e["thumb"] or "").path).name or "(unknown)"
        add("orphan_sitemap_entry", slug, e["title"] or "(no title)")

    codes = sorted({f["code"] for f in findings})
    return {
        "schema": SCHEMA,
        "sitemap": str(sitemap_path),
        "manifest": str(manifest_path),
        "url_entries": len(url_entries),
        "video_entries": len(video_els),
        "manifest_entries": len(manifest),
        "coverage": f"{len(matched)}/{len(manifest)}",
        "duration_tol_s": DURATION_TOL_S,
        "findings": findings,
        "codes": codes,
        "fatal": False,
    }


def render_md(r: dict) -> str:
    lines = [
        "# Video sitemap schema & URL parity audit",
        "",
        f"- **Schema:** `{r['schema']}`",
    ]
    if r.get("fatal"):
        lines += ["", "## Findings (fail-closed)", ""]
        lines += [f"- `{f['code']}`" + (f" — {f['detail']}" if f.get("detail") else "")
                  for f in r["findings"]]
        lines += ["", "## Summary", "", "- **Status:** FATAL (rc 2)", ""]
        return "\n".join(lines)
    lines += [
        f"- **Sitemap:** `{r['sitemap']}`",
        f"- **Manifest:** `{r['manifest']}`",
        f"- **URL entries:** {r['url_entries']}",
        f"- **Video entries:** {r['video_entries']}",
        f"- **Manifest entries:** {r['manifest_entries']}",
        f"- **Coverage:** {r['coverage']} manifest slugs matched",
        f"- **Duration tolerance:** {r['duration_tol_s']} s",
        "",
        "## Findings",
        "",
    ]
    if r["findings"]:
        lines += ["| # | code | slug | detail |", "|---|------|------|--------|"]
        for i, f in enumerate(r["findings"], 1):
            lines.append(f"| {i} | `{f['code']}` | {f.get('slug') or '-'} | "
                         f"{f.get('detail') or '-'} |")
    else:
        lines += ["None — all laws clean."]
    lines += [
        "",
        "## Summary",
        "",
        f"- **Findings:** {len(r['findings'])}",
        f"- **Codes:** {', '.join(r['codes']) if r['codes'] else 'none'}",
        f"- **Coverage:** {r['coverage']}",
        f"- **Status:** {'CLEAN (rc 0)' if not r['findings'] else 'FINDINGS (rc 2)'}",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sitemap", default="site/sitemap.xml")
    ap.add_argument("--manifest", default="site/media/videos/manifest.json")
    ap.add_argument("--site-root", default="site",
                    help="web root that absolute loc URLs resolve under")
    ap.add_argument("--json", action="store_true", help="emit JSON payload")
    ap.add_argument("--out", default=None, help="write report to file")
    args = ap.parse_args(argv)

    sitemap = resolve_input(args.sitemap)
    manifest = resolve_input(args.manifest)
    site_root = resolve_input(args.site_root)

    r = audit(sitemap, manifest, site_root)
    if args.json:
        payload = json.dumps(r, indent=1, sort_keys=True) + "\n"
    else:
        payload = render_md(r)

    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        sys.stdout.write(payload)

    fatal = r.get("fatal") or bool(r.get("findings"))
    return 2 if fatal else 0


if __name__ == "__main__":
    raise SystemExit(main())