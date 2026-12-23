#!/usr/bin/env python3
"""Wave 218 (2026-12-23) — VideoObject JSON-LD <-> manifest.json 1:1 parity.

Pinned laws (all must hold for exit 0):
  P1 coverage: exactly one schema.org VideoObject per manifest entry,
     matched by contentUrl basename == manifest mp4 basename. No missing,
     no duplicate nodes.
  P2 fields: contentUrl == BASE + mp4, thumbnailUrl == BASE + poster,
     duration == PT{duration_s}S, uploadDate == the git add-date
     (``git log --diff-filter=A``) of the manifest mp4.
  P3 orphans: a VideoObject whose slug is not in the manifest must be in
     the sanctioned allow-list (PORTFOLIO-INTRO-VIDEO-2026-12-10, the 90s
     portfolio intro that predates the manifest).
  P4 embeds: every ``<video>`` embed on the site whose source basename is a
     manifest slug resolves to a site-wide VideoObject (structured data
     lives on index.html; embeds live on the study pages).

Writes ``reports/videoobject-manifest-parity-audit.{json,md}`` under the
repo root. Stdlib-only, hermetic, no network. Run from anywhere:
    python3 tools/videoobject_manifest_parity.py
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MANIFEST = REPO / "site" / "media" / "videos" / "manifest.json"
SITE = REPO / "site"
BASE = "https://jonathonhendersonphd.com/media/videos/"
ORPHAN_ALLOWLIST = {"PORTFOLIO-INTRO-VIDEO-2026-12-10"}
LD_JSON = re.compile(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', re.S)
VIDEO_BLOCK = re.compile(r"<video[^>]*>(.*?)</video>", re.S)
SOURCE_SRC = re.compile(r'<source[^>]*\bsrc="([^"]+)"')
VIDEO_SRC = re.compile(r"<video[^>]*\bsrc=\"([^\"]+)\"")


def iso_duration(duration_s: float) -> str:
    return f"PT{int(duration_s)}S" if float(duration_s).is_integer() else f"PT{duration_s}S"


def git_add_date(rel_path: str) -> str | None:
    out = subprocess.run(
        ["git", "-C", str(REPO), "log", "--diff-filter=A", "--format=%ad",
         "--date=short", "--", rel_path],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    lines = [ln for ln in out.splitlines() if ln.strip()]
    return lines[-1] if lines else None


def video_objects(html_pages: list[Path]) -> list[tuple[str, dict]]:
    found: list[tuple[str, dict]] = []
    for page in html_pages:
        for m in LD_JSON.finditer(page.read_text()):
            try:
                data = json.loads(m.group(1))
            except json.JSONDecodeError:
                continue
            nodes = data.get("@graph") if isinstance(data, dict) else data
            if isinstance(nodes, dict):
                nodes = [nodes]
            for n in nodes or []:
                if isinstance(n, dict) and n.get("@type") == "VideoObject":
                    found.append((str(page.relative_to(REPO)), n))
    return found


def embed_slugs() -> set[str]:
    slugs: set[str] = set()
    for page in sorted(SITE.rglob("*.html")):
        txt = page.read_text()
        for block in VIDEO_BLOCK.findall(txt):
            for src in SOURCE_SRC.findall(block) + (
                VIDEO_SRC.findall(txt) if "<source" not in block else []
            ):
                name = src.rsplit("/", 1)[-1]
                if name.endswith(".mp4"):
                    slugs.add(name[: -len(".mp4")])
    return slugs


def main() -> int:
    manifest = json.loads(MANIFEST.read_text())
    by_slug = {e["slug"]: e for e in manifest}
    pages = sorted(SITE.rglob("*.html"))
    vos = video_objects(pages)

    checks: list[dict] = []

    def add(check: str, ok: bool, detail: str = "") -> None:
        checks.append({"check": check, "ok": ok, "detail": detail})

    vo_slugs: dict[str, list[tuple[str, dict]]] = {}
    for page, node in vos:
        cu = node.get("contentUrl", "")
        slug = cu.rsplit("/", 1)[-1]
        slug = slug[: -len(".mp4")] if slug.endswith(".mp4") else slug
        vo_slugs.setdefault(slug, []).append((page, node))

    # P1 coverage
    missing = [s for s in by_slug if s not in vo_slugs]
    dupes = {s: [p for p, _ in v] for s, v in vo_slugs.items() if len(v) > 1 and s in by_slug}
    add("P1_coverage", not missing and not dupes,
        f"missing={missing} duplicated={dupes}")

    # P2 fields
    bad: list[str] = []
    for slug, entries in sorted(vo_slugs.items()):
        if slug not in by_slug:
            continue
        e = by_slug[slug]
        expect = {
            "contentUrl": BASE + e["mp4"],
            "thumbnailUrl": BASE + e["poster"],
            "duration": iso_duration(e["duration_s"]),
            "uploadDate": git_add_date(f"site/media/videos/{e['mp4']}"),
        }
        for page, node in entries:
            for k, want in expect.items():
                got = node.get(k)
                if got != want:
                    bad.append(f"{page}:{slug}:{k} got={got!r} want={want!r}")
    add("P2_fields", not bad, "; ".join(bad) or "all fields match manifest + git add-date")

    # P3 orphans
    orphans = sorted(s for s in vo_slugs if s not in by_slug)
    un_sanctioned = sorted(s for s in orphans if s not in ORPHAN_ALLOWLIST)
    add("P3_orphans", not un_sanctioned,
        f"orphans={orphans} unsanctioned={un_sanctioned}")

    # P4 embeds resolve to a VO
    embedded = embed_slugs() & set(by_slug)
    un_wired = sorted(s for s in embedded if s not in vo_slugs)
    add("P4_embeds", not un_wired,
        f"embedded_slugs={len(embedded)} un_wired={un_wired}")

    passed = all(c["ok"] for c in checks)
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "base_url": BASE,
        "manifest_entries": len(manifest),
        "video_objects": len(vos),
        "pages_scanned": len(pages),
        "checks": checks,
        "passed": passed,
    }
    (REPO / "reports").mkdir(parents=True, exist_ok=True)
    (REPO / "reports" / "videoobject-manifest-parity-audit.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    md = ["# VideoObject ↔ manifest parity audit",
          "",
          f"- generated: {report['generated_at']}",
          f"- manifest entries: {len(manifest)}; VideoObjects on site: {len(vos)}; pages scanned: {len(pages)}",
          f"- result: {'PASS' if passed else 'FAIL'}",
          ""]
    for c in checks:
        md.append(f"- [{'x' if c['ok'] else ' '}] {c['check']}: {c['detail']}")
    (REPO / "reports" / "videoobject-manifest-parity-audit.md").write_text("\n".join(md) + "\n")
    print(json.dumps({"passed": passed, "checks": checks}, indent=2, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())