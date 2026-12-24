#!/usr/bin/env python3
"""check_walkthrough_hook_parity.py — VideoObject/preload parity over the 8 hook surfaces (wave 401).

Every tool in ``site/media/hooks/hooks.json`` (8 entries, 2026-12-23) has a
12s social-hook mp4 + webp poster and a surface page that must expose the
same metadata (PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md, VideoObject
parity follow-up from w394/w399):

    hooks.json entry  ->  surface page <video preload="none"> + poster/source
                       ->  VideoObject JSON-LD (duration / thumbnailUrl /
                           contentUrl)  ->  mp4 + webp exist on disk

Laws (violation kinds)
----------------------
L1 hook-files — the entry's mp4 and webp poster exist under site/media/hooks/.
   kinds: hook_files_missing
L2 video-preload — the surface page hosts at least one ``<video>`` with
   ``preload="none"`` (Core Web Vitals: no eager video fetch).
   kinds: video_missing_or_preload
L3 videoobject — the page's ld+json graph carries a VideoObject whose
   ``duration`` == PT<n>S derived from ``duration_s``, ``thumbnailUrl`` ==
   BASE/media/hooks/<poster>, ``contentUrl`` == BASE/media/hooks/<mp4>.
   kinds: videoobject_missing, videoobject_duration, videoobject_thumbnail,
          videoobject_content
L4 hk12-poster — every ``<video class="hk12-v">`` on the page carries
   ``poster="media/hooks/<poster>"`` and a ``<source>`` pointing at
   ``media/hooks/<mp4>`` (pages without an hk12 player pass vacuously;
   mcp-firewall-scan's own h3-hook player is a different asset).
   kinds: hk12_poster_mismatch, hk12_source_mismatch
L5 hook12-css — a page carrying an ``<video class="hk12-v">`` must link
   ``hook12.css``, which owns ``.hk12-v{width:100%;max-width:100%;
   height:auto}``; without it the player renders at its literal 1280px
   attribute width and the page overflows on every narrower viewport
   (measured W401: 216px @1280, 961px @375 on four walkthrough pages).
   kinds: hook12_css_missing

Surface map (title -> page): kv-slo-bench ships the simulator page and
mcp-firewall-scan ships its own walkthrough plus the hub card (the hub's
hk12 player passes the same laws).

Stdlib only, no network, deterministic. Check mode is READ-ONLY; ``--inject``
idempotently repairs: adds the missing hk12 player section (before the first
``<section>``) and the VideoObject node (into the first ld+json ``@graph``).

Usage::

    python3 scripts/check_walkthrough_hook_parity.py [--root ROOT] [--json] [--inject]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

BASE_URL = "https://jonathonhendersonphd.com"
UPLOAD_DATE = "2026-12-23T12:00:00+00:00"

PAGE_MAP: dict[str, str] = {
    "agent-zombie-trace": "agent-zombie-trace-walkthrough.html",
    "cua-ruler-bench": "cua-ruler-bench-walkthrough.html",
    "h3-video-eval": "h3-video-eval-walkthrough.html",
    "jepa-occlusion-probe": "jepa-occlusion-probe-walkthrough.html",
    "judge-drift-check": "judge-drift-check-walkthrough.html",
    "kv-slo-bench": "kv-slo-simulator.html",
    "mcp-firewall-scan": "mcp-firewall-scan-walkthrough.html",
    "rag-injection-fuzz": "rag-injection-fuzz-walkthrough.html",
}

_LD_JSON_RE = re.compile(
    r'<script type="application/ld\+json">(.*?)</script>', re.S
)
_VIDEO_RE = re.compile(r"<video\b[^>]*>", re.S)
_HK12_V_RE = re.compile(r'<video class="hk12-v"[^>]*>', re.S)
_HK12_SECTION_RE = re.compile(r'<section class="hk12"')
# hook12.css owns `.hk12-v{width:100%;max-width:100%;height:auto}`. Without
# that link the player keeps its literal 1280px attribute width and pushes
# the page into horizontal overflow on every viewport narrower than 1280.
_HK12_LINK_RE = re.compile(r'<link[^>]+href="hook12\.css"')
_STYLESHEET_LINK_RE = re.compile(r'<link[^>]+rel="stylesheet"[^>]*>')


def _hooks(root: Path) -> list[dict]:
    path = root / "media" / "hooks" / "hooks.json"
    if not path.is_file():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def _duration_iso(duration_s: float) -> str:
    # 12.0 -> PT12S (whole seconds only; the hooks are all 12s).
    secs = int(round(duration_s))
    return f"PT{secs}S"


def _videoobject_nodes(text: str) -> list[dict]:
    """Collect VideoObject nodes from every ld+json script on a page."""
    nodes: list[dict] = []
    for m in _LD_JSON_RE.finditer(text):
        try:
            data = json.loads(m.group(1))
        except ValueError:
            continue
        queue = data if isinstance(data, list) else [data]
        while queue:
            node = queue.pop(0)
            if not isinstance(node, dict):
                continue
            t = node.get("@type")
            types = t if isinstance(t, list) else [t]
            if "VideoObject" in types:
                nodes.append(node)
            graph = node.get("@graph")
            if isinstance(graph, list):
                queue.extend(graph)
    return nodes


def _violations_for(root: Path, entry: dict) -> list[dict]:
    page_rel = PAGE_MAP.get(entry["title"])
    out: list[dict] = []
    if page_rel is None:
        return [{"title": entry["title"], "kind": "no_surface_page"}]
    poster = entry["poster"]
    mp4 = entry["mp4"]

    # L1 hook-files
    hooks_dir = root / "media" / "hooks"
    for name in (mp4, poster):
        if not (hooks_dir / name).is_file():
            out.append({"title": entry["title"], "kind": "hook_files_missing",
                        "file": f"media/hooks/{name}"})

    page = root / page_rel
    if not page.is_file():
        return out + [{"title": entry["title"], "kind": "surface_page_missing",
                       "page": page_rel}]
    text = page.read_text(encoding="utf-8")

    # L2 video-preload
    if not any("preload=\"none\"" in tag for tag in _VIDEO_RE.findall(text)):
        out.append({"title": entry["title"], "kind": "video_missing_or_preload",
                    "page": page_rel})

    # L3 videoobject
    expected = {
        "duration": _duration_iso(entry["duration_s"]),
        "thumbnailUrl": f"{BASE_URL}/media/hooks/{poster}",
        "contentUrl": f"{BASE_URL}/media/hooks/{mp4}",
    }
    vos = _videoobject_nodes(text)
    if not vos:
        out.append({"title": entry["title"], "kind": "videoobject_missing",
                    "page": page_rel})
    else:
        ok = any(
            all(vo.get(k) == v for k, v in expected.items()) for vo in vos
        )
        if not ok:
            vo = vos[0]
            for key, want in expected.items():
                if vo.get(key) != want:
                    out.append({"title": entry["title"],
                                "kind": f"videoobject_{key.lower()}",
                                "page": page_rel, "got": vo.get(key),
                                "want": want})

    # L4 hk12-poster / hk12-source
    for tag in _HK12_V_RE.findall(text):
        m = re.search(r'poster="([^"]*)"', tag)
        if m and m.group(1) != f"media/hooks/{poster}":
            out.append({"title": entry["title"], "kind": "hk12_poster_mismatch",
                        "page": page_rel, "got": m.group(1)})
        block = text[text.index(tag): text.index(tag) + 600]
        sm = re.search(r"<source\s+src=\"([^\"]*)\"", block)
        if sm and sm.group(1) != f"media/hooks/{mp4}":
            out.append({"title": entry["title"], "kind": "hk12_source_mismatch",
                        "page": page_rel, "got": sm.group(1)})
    # L5 hook12-css — any page with an hk12 player must link hook12.css, or
    # the .hk12-v element renders at its intrinsic 1280px width and the page
    # overflows horizontally (measured W401: 216px at 1280, 961px at 375).
    if _HK12_V_RE.search(text) and not _HK12_LINK_RE.search(text):
        out.append({"title": entry["title"], "kind": "hook12_css_missing",
                    "page": page_rel})
    return out


def check_site(root: Path) -> list[dict]:
    """All violations across the 8 hook surfaces (empty == parity)."""
    violations: list[dict] = []
    for entry in _hooks(root):
        violations.extend(_violations_for(root, entry))
    return violations


def _hk12_section(entry: dict) -> str:
    title = entry["title"]
    eyebrow = entry["eyebrow"]
    poster = entry["poster"]
    mp4 = entry["mp4"]
    w = entry.get("width", 1280)
    h = entry.get("height", 720)
    return (
        f'<section class="hk12" aria-labelledby="hk12-{title}">\n'
        f"<h2 id=\"hk12-{title}\">12-second social hook — {title}</h2>\n"
        f'<figure class="hk12-fig">\n'
        f'<video class="hk12-v" poster="media/hooks/{poster}" preload="none" '
        f'controls playsinline width="{w}" height="{h}" '
        f'aria-label="12-second social hook for {title}">\n'
        f'<source src="media/hooks/{mp4}" type="video/mp4">\n'
        f"Your browser cannot play this video. File: media/hooks/{mp4}\n"
        f"</video>\n"
        f'<figcaption class="hk12-cap"><span class="hk12-k">{title} · '
        f"{eyebrow}</span><span class=\"hk12-m\">{int(entry['duration_s'])} s · "
        f"{w}×{h} · H.264 · SFW</span></figcaption>\n"
        f"</figure>\n"
        f"</section>\n"
    )


def _videoobject_node(entry: dict) -> dict:
    return {
        "@type": "VideoObject",
        "name": f"{entry['title']} 12s Social Hook",
        "description": (
            f"Twelve-second social hook for {entry['title']}: "
            f"{entry['eyebrow']}."
        ),
        "thumbnailUrl": f"{BASE_URL}/media/hooks/{entry['poster']}",
        "uploadDate": UPLOAD_DATE,
        "duration": _duration_iso(entry["duration_s"]),
        "contentUrl": f"{BASE_URL}/media/hooks/{entry['mp4']}",
    }


def inject_site(root: Path) -> list[str]:
    """Idempotently repair the 8 surfaces; return the change log."""
    changes: list[str] = []
    for entry in _hooks(root):
        page_rel = PAGE_MAP.get(entry["title"])
        if page_rel is None:
            continue
        page = root / page_rel
        if not page.is_file():
            continue
        text = page.read_text(encoding="utf-8")
        original = text

        # L2/L4: missing hk12 player section.
        if not _HK12_SECTION_RE.search(text):
            block = _hk12_section(entry)
            m = re.search(r"<section\b", text)
            if m:
                text = text[: m.start()] + block + text[m.start():]
            else:
                text = text.replace("</body>", block + "</body>", 1)
            changes.append(f"{page_rel}: added hk12 player section")

        # L3: missing VideoObject in the first ld+json @graph.
        vos = _videoobject_nodes(text)
        canonical = _videoobject_node(entry)

        def _vo_matches(vo: dict) -> bool:
            return all(vo.get(k) == canonical[k]
                       for k in ("duration", "thumbnailUrl", "contentUrl"))

        if not any(_vo_matches(vo) for vo in vos):
            node = canonical
            done = False
            for m in _LD_JSON_RE.finditer(text):
                try:
                    data = json.loads(m.group(1))
                except ValueError:
                    continue
                graph = data.get("@graph") if isinstance(data, dict) else None
                if isinstance(graph, list):
                    graph.append(node)
                    new_body = "\n" + json.dumps(data, indent=2) + "\n  "
                    text = (text[: m.start(1)] + new_body
                            + text[m.end(1):])
                    done = True
                    break
            if not done:
                script = ("<script type=\"application/ld+json\">\n"
                          + json.dumps({"@context": "https://schema.org",
                                        "@graph": [node]}, indent=2)
                          + "\n</script>\n")
                text = text.replace("</head>", script + "</head>", 1)
            changes.append(f"{page_rel}: added VideoObject JSON-LD")

        # L5: hook12.css link. The player section above is unusable without
        # it, so repair it after the last existing stylesheet link (the
        # convention every correct page follows: style.css, then hook12.css).
        if _HK12_V_RE.search(text) and not _HK12_LINK_RE.search(text):
            links = list(_STYLESHEET_LINK_RE.finditer(text))
            if links:
                at = links[-1].end()
                text = text[:at] + '\n<link rel="stylesheet" href="hook12.css">' + text[at:]
            else:
                text = text.replace(
                    "</head>", '<link rel="stylesheet" href="hook12.css">\n'
                    "</head>", 1)
            changes.append(f"{page_rel}: added hook12.css stylesheet link")


        if text != original:
            page.write_text(text, encoding="utf-8")
    return changes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    default_root = Path(__file__).resolve().parent.parent / "site"
    parser.add_argument("--root", type=Path, default=default_root,
                        help="site root (default: <repo>/site)")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--inject", action="store_true",
                        help="idempotently repair missing players/VideoObjects")
    args = parser.parse_args(argv)

    if args.inject:
        changes = inject_site(args.root)
        if args.json:
            print(json.dumps({"changed": changes,
                              "violations_after": check_site(args.root)},
                             indent=2))
        else:
            for c in changes:
                print(c)
            print(f"inject: {len(changes)} change(s)")
        return 0

    violations = check_site(args.root)
    if args.json:
        print(json.dumps({"violations": violations,
                          "count": len(violations)}, indent=2))
    else:
        for v in violations:
            print(f"{v['kind']}: {v.get('title')} {v.get('page', '')} "
                  f"got={v.get('got')!r} want={v.get('want')!r}")
        print(f"hook-parity: {len(violations)} violation(s) across "
              f"{len(PAGE_MAP)} surfaces")
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())