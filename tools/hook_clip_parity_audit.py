#!/usr/bin/env python3
"""hook_clip_parity_audit.py — 12s social-hook clip parity audit (Wave 230).

The hooks under ``site/media/hooks/`` live OUTSIDE the VideoObject manifest
(``site/media/videos/manifest.json``): check_video_sitemap.py and the W218
manifest parity tool are manifest-scoped by design, so nothing previously
pinned the hook set. This tool closes that gap. Stdlib-only, hermetic, no
network. Run from anywhere:

    python3 tools/hook_clip_parity_audit.py            # human line
    python3 tools/hook_clip_parity_audit.py --json     # machine payload

Laws (all must hold for exit 0):
  H1 registry    hooks.json is a non-empty list, sorted by slug, every entry
                 carries the renderer keys (slug/title/mp4/poster/mp4_bytes/
                 poster_bytes/duration_s/width/height/deep_dive/gates),
                 duration_s == 12.0, width/height == 1280x720, and the mp4
                 basename equals the slug.
  H2 disk        mp4 + poster exist under site/media/hooks/, actual byte
                 sizes equal mp4_bytes/poster_bytes, no un-listed media files
                 in that directory (orphan/missing are both findings).
  H3 embed       every hook is embedded by at most one <video>/<source> PER
                 PAGE, with preload="none" and poster == own webp. The same
                 clip MAY appear on several pages: a hook is wired into its
                 walkthrough, its case-study card and the OSS hub by design,
                 so site-wide single-embed (the W230 law) was wrong once
                 wiring crossed pages — it read every multi-surface clip as
                 a duplicate. Un-embedded hooks are a REPORTED
                 rendered-not-yet-wired census, not a failure.
  H4 jsonld      every (page, hook) embed site has exactly one schema.org
                 VideoObject IN THAT PAGE'S <head> (wave374/375/76 head-side
                 law), whose contentUrl == BASE + mp4, thumbnailUrl ==
                 BASE + poster, duration == "PT12S", and which carries the
                 Google-required name + uploadDate
                 (https://developers.google.com/search/docs/appearance/structured-data/video
                 — required: name, thumbnailUrl, uploadDate). An embed site
                 with NO VideoObject is a finding (jsonld_missing) — the gap
                 a VideoObject-only pass cannot see. A hook VideoObject on a
                 page that does NOT embed it is a finding (stray structured
                 data without a page surface).
  H5 sitemap     NO hook file appears in sitemap.xml (hooks are
                 manifest-external until their wiring wave adds a manifest
                 entry + video:video block + wave325 count re-pin together;
                 a leak without those breaks the sitemap law — fail here).

Exit codes: 0 clean, 2 findings. Payload is deterministic (sorted, no
timestamps).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

REPO = Path(__file__).resolve().parent.parent
SITE = REPO / "site"
HOOKS_DIR = SITE / "media" / "hooks"
BASE = "https://jonathonhendersonphd.com/media/hooks/"
LD_JSON = re.compile(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", re.S)
VIDEO_TAG = re.compile(r"<video\b[^>]*>")
SOURCE_TAG = re.compile(r"<source\b[^>]*\bsrc=\"([^\"]+)\"")
POSTER_ATTR = re.compile(r"\bposter=\"([^\"]+)\"")
HK12_V = re.compile(r"<video class=\"hk12-v\"")
HK12_LINK = re.compile(r"<link[^>]+href=\"hook12\.css\"")
PRELOAD_ATTR = re.compile(r"\bpreload=\"([^\"]+)\"")

# Sanctioned media that lives beside the hooks but is deliberately NOT in
# hooks.json (same pattern as videoobject_manifest_parity.ORPHAN_ALLOWLIST):
# the Wave 351 rendered H3 promo preview, owned by build_h3_clip_showcase_data.
ORPHAN_ALLOWLIST = {"h3-promo-w351-preview-12s.mp4", "h3-promo-w351-preview-12s.webp"}
REQUIRED_KEYS = ("slug", "title", "mp4", "mp4_bytes", "poster", "poster_bytes",
                 "duration_s", "width", "height", "deep_dive", "gates")


def scan() -> Dict[str, Any]:
    findings: List[List[str]] = []
    hooks_path = HOOKS_DIR / "hooks.json"
    if not hooks_path.exists():
        return {"schema": "l3-portfolio/hook-clip-parity/1", "hooks": 0,
                "embedded": 0,
                "findings": [["registry_missing", "hooks.json", "not on disk"]]}
    entries = json.loads(hooks_path.read_text(encoding="utf-8"))
    if not isinstance(entries, list) or not entries:
        findings.append(["registry_empty", "hooks.json", "not a non-empty list"])
        entries = []

    # H1 registry
    slugs = [str(e.get("slug", "")) for e in entries]
    if slugs != sorted(slugs):
        findings.append(["registry_unsorted", "hooks.json", "not sorted by slug"])
    for e in entries:
        slug = str(e.get("slug", "?"))
        miss = [k for k in REQUIRED_KEYS if k not in e]
        if miss:
            findings.append(["registry_keys", slug, "missing " + ",".join(miss)])
            continue
        if float(e["duration_s"]) != 12.0 or int(e["width"]) != 1280 or int(e["height"]) != 720:
            findings.append(["registry_geo", slug,
                             f"duration={e['duration_s']} {e['width']}x{e['height']}"])
        if Path(str(e["mp4"])).stem != slug or str(e["poster"]) != str(e["mp4"]).rsplit(".", 1)[0] + ".webp":
            findings.append(["registry_naming", slug, f"mp4={e['mp4']} poster={e['poster']}"])
    for e in entries:
        for key, field in (("mp4", "mp4_bytes"), ("poster", "poster_bytes")):
            p = HOOKS_DIR / str(e[key])
            if not p.exists():
                findings.append(["disk_missing", str(e["slug"]), str(e[key])])
            elif p.stat().st_size != int(e[field]):
                findings.append(["disk_bytes", str(e["slug"]),
                                 f"{e[key]} disk={p.stat().st_size} json={e[field]}"])
    listed = ({str(e.get("mp4")) for e in entries} | {str(e.get("poster")) for e in entries}
              | {"hooks.json"})
    for p in sorted(HOOKS_DIR.iterdir()):
        if p.name not in listed and p.name not in ORPHAN_ALLOWLIST:
            findings.append(["disk_orphan", p.name, "file not listed in hooks.json"])


    hook_files = {str(e["mp4"]): e for e in entries}
    # Allowlisted clips are sanctioned media, not registry entries, so H1/H2
    # cannot vouch for them — but H3/H4 still apply: they are embedded and
    # MUST carry a VideoObject like any other hook. Synthesize the fields
    # those laws read (poster basename) from the allowlist naming rule.
    for name in sorted(ORPHAN_ALLOWLIST):
        if name.endswith(".mp4"):
            hook_files[name] = {"mp4": name,
                                "poster": name.rsplit(".", 1)[0] + ".webp"}
    pages = [p for p in sorted(SITE.rglob("*.html"))]
    texts: Dict[str, str] = {}
    for p in pages:
        t = p.read_text(encoding="utf-8", errors="replace")
        if "media/hooks/" in t:
            texts[str(p.relative_to(SITE))] = t

    # H3 embed — pass 1 collects embeds site-wide BEFORE the JSON-LD pass,
    # so a page's own VideoObject is never miscounted as embed-less (the
    # <script> may precede or follow the <video> tag in the source).
    embeds: Dict[str, List[str]] = {}
    embed_sites: List[tuple] = []
    for rel, text in texts.items():
        for tag in VIDEO_TAG.finditer(text):
            block = text[tag.start():].split("</video>", 1)[0]
            names = [s.rsplit("/", 1)[1] for s in SOURCE_TAG.findall(block)
                     if s.rsplit("/", 1)[1] in hook_files]
            for name in names:
                embeds.setdefault(name, []).append(rel)
                embed_sites.append((rel, name))
                e = hook_files[name]
                attrs = tag.group(0)
                pl = PRELOAD_ATTR.search(attrs)
                pm = POSTER_ATTR.search(attrs)
                if not pl or pl.group(1) != "none":
                    findings.append(["embed_preload", rel, f"{name} preload attr wrong"])
                if not pm or pm.group(1) != "media/hooks/" + str(e["poster"]):
                    findings.append(["embed_poster", rel,
                                     f"{name} poster={pm.group(1) if pm else None}"])
    # H6 hook12-css — an hk12-v player without the hook12.css link renders at
    # its literal 1280px attribute width (measured: 216px overflow at 1280,
    # 961px at 375). The embed laws above pass on such a page, so pin the
    # stylesheet here too.
    for rel, text in sorted(texts.items()):
        if HK12_V.search(text) and not HK12_LINK.search(text):
            findings.append(["hook12_css_missing", rel,
                             "hk12-v player without hook12.css link"])
    for name, ps in sorted(embeds.items()):
        for rel in sorted(set(ps)):
            if ps.count(rel) > 1:
                findings.append(["embed_dup", name, f"{rel} x{ps.count(rel)}"])

    # H4 jsonld — pass 2 against the completed embed census.
    vo_by_page: Dict[str, Dict[str, int]] = {}
    for rel, text in texts.items():
        head_end = text.find("</head>")
        vo_count: Dict[str, int] = vo_by_page.setdefault(rel, {})
        for m in LD_JSON.finditer(text):
            try:
                node = json.loads(m.group(1))
            except json.JSONDecodeError:
                findings.append(["jsonld_parse", rel, "unparsable ld+json block"])
                continue
            nodes = node.get("@graph", [node]) if isinstance(node, dict) else node
            if not isinstance(nodes, list):
                continue
            for n in nodes:
                if not isinstance(n, dict) or n.get("@type") != "VideoObject":
                    continue
                cu = str(n.get("contentUrl", ""))
                if not cu.startswith(BASE):
                    continue
                name = cu.rsplit("/", 1)[1]
                if name not in hook_files:
                    findings.append(["jsonld_unknown_hook", rel, cu])
                    continue
                vo_count[name] = vo_count.get(name, 0) + 1
                if rel not in embeds.get(name, []):
                    findings.append(["jsonld_without_embed", rel, name])
                    continue
                e = hook_files[name]
                # Google-required trio is name/thumbnailUrl/uploadDate; a
                # node missing name or uploadDate is ineligible for video
                # rich results even when the URLs match.
                missing = [k for k in ("name", "uploadDate") if not str(n.get(k, "")).strip()]
                if missing:
                    findings.append(["jsonld_required", rel,
                                     f"{name} missing {','.join(missing)}"])
                ok = (str(n.get("thumbnailUrl", "")) == BASE + str(e["poster"])
                      and str(n.get("duration", "")) == "PT12S"
                      and head_end != -1 and m.start() < head_end)
                if not ok:
                    findings.append(["jsonld_mismatch", rel,
                                     f"{name} thumb={n.get('thumbnailUrl')} "
                                     f"dur={n.get('duration')} head={head_end != -1 and m.start() < head_end}"])
        for name, cnt in sorted(vo_count.items()):
            if cnt != 1:
                findings.append(["jsonld_dup", rel, f"{name} x{cnt}"])

    # Every embed site needs its own VideoObject. A VideoObject-only pass
    # cannot see a page that embeds a clip and declares nothing, so this is
    # the inverse of jsonld_without_embed and the gap it leaves.
    for rel, name in sorted(set(embed_sites)):
        if not vo_by_page.get(rel, {}).get(name):
            findings.append(["jsonld_missing", rel, name])

    # H5 sitemap exclusion
    sm = (SITE / "sitemap.xml").read_text(encoding="utf-8")
    for e in entries:
        if str(e["mp4"]) in sm or str(e["poster"]) in sm:
            findings.append(["sitemap_leak", str(e["slug"]), "hook file appears in sitemap.xml"])

    embedded = {n for n, ps in embeds.items() if ps}
    return {
        "schema": "l3-portfolio/hook-clip-parity/1",
        "hooks": len(entries),
        "slugs": sorted(slugs),
        "embedded": len(embedded),
        "embedded_slugs": sorted(embedded),
        "embed_sites": len(set(embed_sites)),
        "embed_site_list": sorted(f"{rel}::{name}" for rel, name in set(embed_sites)),
        "rendered_only": sorted(set(hook_files) - embedded),
        "findings": sorted(findings),
    }


def main(argv: List[str]) -> int:
    payload = scan()
    if "--json" in argv:
        print(json.dumps(payload, indent=1, ensure_ascii=False, sort_keys=True))
    else:
        print(f"hooks={payload['hooks']} embedded={payload['embedded']} "
              f"findings={len(payload['findings'])}")
        for f in payload["findings"]:
            print("  FIND " + " | ".join(f))
    return 2 if payload["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
