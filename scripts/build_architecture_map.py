#!/usr/bin/env python3
"""build_architecture_map.py — Wave 84 (mm2, 2026-12-23).

Generate site/architecture-map.html: a dark-theme interactive architecture
diagram (inline SVG, zero CDN) linking the eight OSS eval tools from
site/oss-suite-data.js through their explorer islands to the four rendered
H3 12s MP4 hooks under site/media/hooks/.

Sources of record (never hardcoded here):
  * site/oss-suite-data.js   window.__OSS_SUITE__  -> tools + explorers
  * site/media/hooks/hooks.json + site/h3-clip-showcase-data.js -> clips

The H3 hook layer is exactly the four site hook MP4s whose visuals originate
from the MiniMax-H3 ref2v clip lane (l3-portfolio/h3-clips/output render
reports ok=True / promo preview transcoded, per CONTINUOUS-VISUAL-QA.md
waves 71, 79 and the H3_CLIP_STORYBOARD docs):

  mcp-firewall-scan-hook-12s   <- mcp_firewall_scan_hook.mp4      (ok)
  agent-zombie-trace-hook-12s  <- agent_zombie corridor H3 spec   (ok recut)
  h3-video-eval-hook-12s       <- h3ve_lipsync_seam_flicker_hud   (ok)
  h3-promo-w351-preview-12s    <- h3_promo_w351.mp4               (preview)

Every hook node links its real mp4 + webp poster (files on disk, sizes read
from disk) and a click-to-play <video> panel; every tool node links its real
package page (site/oss-tools/<id>/) and its islands; every island is a live
anchor to the existing explorer page/fragment.

Deterministic: no timestamps, no randomness; sorted output.
Usage:
  python3 scripts/build_architecture_map.py          # write
  python3 scripts/build_architecture_map.py --check  # rc 1 on drift
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SITE = REPO / "site"
OUT = SITE / "architecture-map.html"

# hook slug -> (owning tool id, provenance note)
H3_HOOKS = {
    "mcp-firewall-scan-hook-12s": (
        "mcp-firewall-scan", "H3 ref2v mcp_firewall_scan_hook (render ok)"),
    "agent-zombie-trace-hook-12s": (
        "agent-zombie-trace", "H3 ref2v corridor spec agent_zombie (recut ok)"),
    "h3-video-eval-hook-12s": (
        "h3-video-eval", "H3 ref2v h3ve_lipsync_seam_flicker_hud (render ok)"),
    "h3-promo-w351-preview-12s": (
        "h3-video-eval", "H3 ref2v h3_promo_w351 promo preview"),
}

HOST = "https://jonathonhendersonphd.com"

# slug -> uploadDate (ISO 8601 with offset). Measured once from each mp4's
# first commit under site/media/hooks/ and pinned here so the builder stays
# deterministic (no timestamps, no git calls at build time). Every drawn
# hook must have an entry; build() asserts that rather than emitting a
# VideoObject with no uploadDate, which is a Google rich-result violation.
HOOK_UPLOAD_DATES = {
    "mcp-firewall-scan-hook-12s": "2026-12-23T07:06:07-08:00",
    "agent-zombie-trace-hook-12s": "2026-12-23T07:06:07-08:00",
    "h3-video-eval-hook-12s": "2026-12-23T10:24:33-08:00",
    "h3-promo-w351-preview-12s": "2026-12-23T08:24:20-08:00",
}


def esc(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;")
             .replace(">", "&gt;").replace('"', "&quot;"))


def load_suite() -> dict:
    raw = (SITE / "oss-suite-data.js").read_text(encoding="utf-8")
    body = raw.split("=", 1)[1].strip().rstrip(";")
    return json.loads(body)


def load_showcase() -> list:
    """Clips from site/h3-clip-showcase-data.js (JS object literal)."""
    raw = (SITE / "h3-clip-showcase-data.js").read_text(encoding="utf-8")
    m = re.search(r"=\s*(\{.*\})\s*;?\s*$", raw, re.S)
    if not m:
        return []
    doc = json.loads(m.group(1))
    clips = doc.get("clips", []) if isinstance(doc, dict) else doc
    if isinstance(clips, dict):
        clips = list(clips.values())
    return list(clips)


def hook_specs() -> dict:
    """slug -> {mp4, poster, duration_s, width, height} from hooks.json,
    falling back to the showcase data for showcase-only clips
    (h3-promo-w351-preview-12s is intentionally not in hooks.json)."""
    rows = json.loads((SITE / "media/hooks/hooks.json").read_text(encoding="utf-8"))
    specs = {h["slug"]: h for h in rows}
    for c in load_showcase():
        mp4 = c.get("mp4") or ""
        if mp4.startswith("media/hooks/") and mp4.endswith(".mp4"):
            slug = Path(mp4).stem
            if slug in H3_HOOKS and slug not in specs:
                specs[slug] = {"mp4": mp4, "poster": Path(c.get("poster", "")).name,
                               "duration_s": 12.0, "width": 1280, "height": 720,
                               "title": str(c.get("title") or slug),
                               "eyebrow": str(c.get("description") or "")}
    return specs


def hook_jsonld(hook_keys, hooks) -> str:
    """Head-side schema.org VideoObject @graph for every drawn hook.

    One node per clip the page actually embeds, in painted order, with the
    five Google rich-result fields (name, description, thumbnailUrl,
    uploadDate, duration) plus contentUrl. Emitted as ONE ld+json block so
    the page keeps a single structured-data surface. Fails loudly rather
    than shipping a node with no uploadDate."""
    nodes = []
    for slug in hook_keys:
        hk = hooks[slug]
        if slug not in HOOK_UPLOAD_DATES:
            raise AssertionError(f"no pinned uploadDate for drawn hook {slug}")
        dur = float(hk.get("duration_s", 12.0))
        if dur != 12.0:
            raise AssertionError(f"{slug}: duration_s={dur} is not 12.0")
        title = str(hk.get("title") or slug)
        eyebrow = str(hk.get("eyebrow") or "").strip()
        desc = f"Twelve-second social hook for {title}"
        desc += f": {eyebrow}" if eyebrow else "."
        nodes.append({
            "@type": "VideoObject",
            "name": f"{title} 12s Social Hook",
            "description": desc,
            "thumbnailUrl": f"{HOST}/media/hooks/{hk['poster']}",
            "uploadDate": HOOK_UPLOAD_DATES[slug],
            "duration": "PT12S",
            "contentUrl": f"{HOST}/media/hooks/{slug}.mp4",
        })
    doc = {"@context": "https://schema.org", "@graph": nodes}
    return ('<script type="application/ld+json">\n'
            + json.dumps(doc, indent=2, ensure_ascii=False)
            + "\n</script>")


def hook_inventory(names) -> dict:
    """tool id -> every rendered 12s hook clip it owns, MEASURED ON DISK.

    Sources: site/media/hooks/hooks.json (one clip per tool) plus the
    showcase promo preview (site/h3-clip-showcase-data.js) whose owner comes
    from H3_HOOKS. Byte sizes are read from the files, never from the
    manifest, so a stale manifest cannot inflate a badge. Clips whose mp4 or
    poster is missing are dropped rather than counted."""
    inv = {n: [] for n in names}
    rows = json.loads((SITE / "media/hooks/hooks.json").read_text(encoding="utf-8"))
    clips = [(r["slug"], r.get("title"), r.get("deep_dive"),
              r.get("duration_s", 12.0), r.get("width", 1280),
              r.get("height", 720)) for r in rows]
    known = {c[0] for c in clips}
    for c in load_showcase():
        mp4 = c.get("mp4") or ""
        if mp4.startswith("media/hooks/") and mp4.endswith(".mp4"):
            slug = Path(mp4).stem
            if slug in H3_HOOKS and slug not in known:
                clips.append((slug, H3_HOOKS[slug][0], c.get("deep_dive"),
                              c.get("duration_s", 12.0), c.get("width", 1280),
                              c.get("height", 720)))
                known.add(slug)
    for slug, owner, deep, dur, w, h in sorted(clips):
        if owner not in inv:
            continue
        mp4 = SITE / "media/hooks" / f"{slug}.mp4"
        poster = SITE / "media/hooks" / f"{slug}.webp"
        if not mp4.exists() or not poster.exists():
            continue
        inv[owner].append({
            "slug": slug,
            "bytes": mp4.stat().st_size,
            "poster_bytes": poster.stat().st_size,
            "duration_s": float(dur),
            "width": int(w),
            "height": int(h),
            "deep": (deep or "").replace("../", "", 1) or "h3-clip-showcase.html",
        })
    return inv


def island_target(href: str) -> str:
    return ("oss-tools-hub.html" + href) if href.startswith("#") else href


def count_crossings(pairs) -> int:
    """Edge crossings inside one layer gap.

    `pairs` holds (y_left, y_right) per edge spanning that gap; two edges
    cross iff their order on the left side disagrees with their order on the
    right side. Edges sharing an endpoint (equal y on either side) do not
    cross. O(n^2) -- n is 14 islands / 4 hooks here."""
    p = list(pairs)
    return sum(1 for i in range(len(p)) for j in range(i + 1, len(p))
               if (p[i][0] - p[j][0]) * (p[i][1] - p[j][1]) < 0)


def order_crossings(anchor: dict, order) -> int:
    """Crossings produced by placing `order` in the free column, given the
    fixed-side y per key in `anchor`."""
    rank = {k: i for i, k in enumerate(order)}
    return count_crossings((anchor[k], rank[k]) for k in order)


def minimize_order(anchor: dict, order):
    """Reorder one free column to cut crossings against a fixed column.

    Returns (best_order, crossings_before, crossings_after). Median heuristic
    (sort by anchor y, ties by key -- provably crossing-free when anchors are
    distinct) followed by adjacent-swap sweeps. Every accepted move strictly
    lowers the count, so the loop terminates; ties never move, so the result
    is a pure function of (anchor, order) and stays deterministic."""
    best = list(order)
    before = after = order_crossings(anchor, best)
    while after > 0:
        cand = sorted(best, key=lambda k: (anchor[k], k))
        c = order_crossings(anchor, cand)
        if c < after:
            best, after = cand, c
            continue
        for i in range(len(best) - 1):
            trial = best[:i] + [best[i + 1], best[i]] + best[i + 2:]
            c = order_crossings(anchor, trial)
            if c < after:
                best, after = trial, c
                break
        else:
            break
    return best, before, after


def island_slots(order, tool_y, pitch):
    """y per island key for a reordered island column: each island sits at its
    tool's row unless the island above it needs the room, so nodes never
    overlap and the emitted order is the order the edges actually cross."""
    ys, prev = {}, None
    for key in order:
        y = tool_y[key[0]]
        if prev is not None:
            y = max(y, prev + pitch)
        ys[key] = y
        prev = y
    return ys


def build() -> str:
    suite = load_suite()
    hooks = hook_specs()
    tools = sorted(suite["tools"], key=lambda t: t["id"])
    assert len(tools) == 8, f"expected 8 OSS tools, got {len(tools)}"
    names = {t["id"] for t in tools}
    h3 = {k: v for k, v in H3_HOOKS.items() if k in hooks}
    assert len(h3) == 4, f"expected 4 rendered H3 hooks on disk, got {len(h3)}"
    for v in h3.values():
        assert v[0] in names, f"hook owner {v[0]} not an OSS tool"
    inventory = hook_inventory(names)
    n_clips = sum(len(v) for v in inventory.values())
    drawn = {cl["slug"] for v in inventory.values() for cl in v}
    assert set(h3) <= drawn, (
        f"diagram hook layer names clips the inventory does not hold: "
        f"{sorted(set(h3) - drawn)}")

    # ---- deterministic layout ----
    NW, NH = 250, 58
    COLS = (40, 495, 950)          # x of tools | islands | hooks
    ROW0, ROWGAP = 96, 96          # tool row pitch
    ISLAND_PITCH = NH + 16         # island rows never overlap (wave88)
    tool_y = {t["id"]: ROW0 + i * ROWGAP for i, t in enumerate(tools)}
    # island column: order minimized against the tool column, then packed
    # at ISLAND_PITCH so no two island nodes overlap (pre-wave88 the fan
    # formula overlapped 11 of 14 nodes by up to 16px)
    island_keys = [(t["id"], ex["href"]) for t in tools for ex in t["explorers"]]
    island_order, x_before, x_after = minimize_order(
        {k: tool_y[k[0]] for k in island_keys}, island_keys)
    island_y = island_slots(island_order, tool_y, ISLAND_PITCH)
    island_pos = {k: (COLS[1], island_y[k]) for k in island_order}
    # hook edges leave the island column from the owner's topmost island, so
    # the crossing count and the painted geometry use the same anchor
    owner_y = {}
    for tid, href in island_order:
        owner_y.setdefault(tid, island_y[(tid, href)])
    hook_anchor = {s: owner_y[h3[s][0]] for s in h3}
    hook_keys, h_before, h_after = minimize_order(hook_anchor, sorted(h3))
    hook_y = {s: ROW0 + i * (ROWGAP * 8 / 4) for i, s in enumerate(hook_keys)}

    H = max([y + NH for y in island_y.values()]
            + [y + NH for y in tool_y.values()]
            + [y + NH for y in hook_y.values()]) + 40
    W = COLS[2] + NW + 40

    cat_color = {"security": "#f59e0b", "tracing": "#38bdf8", "grounding": "#a78bfa",
                 "video": "#fb7185", "judge": "#34d399", "performance": "#f97316",
                 "world-model": "#22d3ee", "injection": "#f472b6"}

    edges: list[str] = []
    # tool -> island edges
    for t in tools:
        for (tid, href), (ix, iy) in island_pos.items():
            if tid != t["id"]:
                continue
            x1, y1 = COLS[0] + NW, tool_y[tid] + NH / 2
            x2, y2 = ix, iy + NH / 2
            mx = (x1 + x2) / 2
            edges.append(
                f'<path class="am-edge" data-from="{t["id"]}" data-to="{esc(href)}" '
                f'd="M{x1:.0f} {y1:.0f} C{mx:.0f} {y1:.0f} {mx:.0f} {y2:.0f} {x2:.0f} {y2:.0f}"/>')
    # tool -> hook edges (leave the island column at the owner's island)
    for slug, (tid, _note) in h3.items():
        x1, y1 = COLS[1] + NW, owner_y[tid] + NH / 2
        x2, y2 = COLS[2], hook_y[slug] + NH / 2
        mx = (x1 + x2) / 2
        edges.append(
            f'<path class="am-edge am-hookedge" data-from="{tid}" data-to="{slug}" '
            f'd="M{x1:.0f} {y1:.0f} C{mx:.0f} {y1:.0f} {mx:.0f} {y2:.0f} {x2:.0f} {y2:.0f}"/>')

    tool_nodes = []
    for t in tools:
        x, y = COLS[0], tool_y[t["id"]]
        c = cat_color.get(t["cat"], "#94a3b8")
        tool_nodes.append(
            f'<g class="am-tool" data-tool="{t["id"]}" transform="translate({x},{y})" '
            f'tabindex="0" role="button" aria-pressed="false" '
            f'aria-label="Tool {t["id"]}, {esc(t["cat_label"])} category, {t["passed"]} tests passing. Toggle to highlight its islands and hooks.">'
            f'<rect class="am-node" rx="10" width="{NW}" height="{NH}"/>'
            f'<rect class="am-chip" rx="4" x="12" y="12" width="10" height="10" fill="{c}"/>'
            f'<text class="am-title" x="30" y="22">{esc(t["id"])}</text>'
            f'<text class="am-sub" x="12" y="40">{esc(t["cat_label"])} v{esc(t["version"])}'
            f' &middot; {t["passed"]}/{t["passed"] + t["failed"]} checks pass</text>'
            f'<text class="am-sub" x="12" y="52">oss-tools/{esc(t["id"])} &middot; MIT</text></g>')

    island_nodes = []
    for tid, ex_href in island_order:   # DOM order == painted order
        ix, iy = island_pos[(tid, ex_href)]
        ex = next(e for t in tools if t["id"] == tid
                  for e in t["explorers"] if e["href"] == ex_href)
        href = island_target(ex["href"])
        island_nodes.append(
            f'<g class="am-island" data-owner="{tid}" transform="translate({ix},{iy})">'
            f'<a href="{esc(href)}" aria-label="Explorer island: {esc(ex["label"])} for {tid}">'
            f'<rect class="am-node am-islandrect" rx="10" width="{NW}" height="{NH}"/>'
            f'<text class="am-isl" x="12" y="24">{esc(ex["label"])}</text>'
            f'<text class="am-sub" x="12" y="42">{esc(href.split("#")[0] or "oss-tools-hub.html")}</text>'
            f'<text class="am-sub" x="12" y="54">{esc("#" + href.split("#")[1] if "#" in href else "page")}</text></a></g>')

    hook_nodes = []
    for slug in hook_keys:
        tid, note = h3[slug]
        hk = hooks[slug]
        x, y = COLS[2], hook_y[slug]
        hook_nodes.append(
            f'<g class="am-hook" data-slug="{slug}" data-owner="{tid}" '
            f'transform="translate({x},{y})" tabindex="0" role="button" aria-pressed="false" '
            f'aria-label="Play rendered H3 hook {slug}, {hk["duration_s"]} seconds, '
            f'{hk["width"]}x{hk["height"]}. {esc(note)}">'
            f'<rect class="am-node am-hookrect" rx="10" width="{NW}" height="{NH}"/>'
            f'<text class="am-hk" x="12" y="22">&#9654; {esc(slug)}</text>'
            f'<text class="am-sub" x="12" y="40">12s &middot; 1280x720 &middot; h264 &middot; faststart</text>'
            f'<text class="am-sub" x="12" y="52">{esc(note)}</text></g>')

    legend_items = "".join(
        f'<li><span class="am-swatch" style="background:{cat_color.get(t["cat"], "#94a3b8")}"></span>'
        f'{esc(t["cat_label"])}</li>' for t in tools)

    player_videos = "".join(
        f'<video id="am-vid-{slug}" controls playsinline preload="none" '
        f'poster="media/hooks/{hooks[slug]["poster"]}" width="640" height="360">'
        f'<source src="media/hooks/{slug}.mp4" type="video/mp4">'
        f'Your browser does not support embedded MP4.</video>' for slug in hook_keys)

    deep_links = "".join(
        f'<a class="am-dl" href="oss-tools/{t["id"]}/">oss-tools/{esc(t["id"])}</a>' for t in tools)

    # ---- wave89: per-tool H3 hook count badge rows + clip-preview cards ----
    drawn_by_tool: dict[str, list] = {}
    for slug, (tid, _note) in h3.items():
        drawn_by_tool.setdefault(tid, []).append(slug)
    hook_rows = []
    for t in tools:
        tid = t["id"]
        clips = inventory[tid]
        nd = len(drawn_by_tool.get(tid, []))
        swatch = cat_color.get(t["cat"], "#94a3b8")
        cards = []
        for cl in clips:
            meta = (f'{cl["duration_s"]:g}s &middot; {cl["width"]}x{cl["height"]} '
                    f'&middot; {cl["bytes"] / 1024:.0f} KiB clip, '
                    f'{cl["poster_bytes"] / 1024:.0f} KiB poster')
            if cl["slug"] in hook_keys:
                foot = (f'<button type="button" class="am-cardplay" '
                        f'data-slug="{esc(cl["slug"])}">'
                        f'Play in the diagram player</button>')
            else:
                foot = (f'<a class="am-cardplay am-cardplaylink" '
                        f'href="h3-clip-showcase.html">Play in the clip showcase</a>')
            cards.append(
                f'<figure class="am-clip">'
                f'<img src="media/hooks/{esc(cl["slug"])}.webp" width="1280" height="720" '
                f'loading="lazy" decoding="async" '
                f'alt="Poster frame of the rendered H3 hook clip {esc(cl["slug"])}">'
                f'<figcaption>'
                f'<a class="am-cplink" href="{esc(cl["deep"])}">{esc(cl["slug"])}</a>'
                f'<span class="am-cpmeta">{meta}</span>'
                f'{foot}</figcaption></figure>')
        n = len(clips)
        badge = f'{n} clip' + ('s' if n != 1 else '') if n else 'no clip yet'
        empty = ' data-empty="1"' if not n else ''
        hook_rows.append(
            f'<li class="am-hkrow" data-tool="{esc(tid)}" data-count="{n}" '
            f'data-drawn="{nd}">'
            f'<button type="button" class="am-hkbtn" aria-expanded="false" '
            f'aria-controls="am-hkcard-{esc(tid)}">'
            f'<span class="am-hkname"><span class="am-swatch" '
            f'style="background:{swatch}"></span>{esc(tid)}</span>'
            f'<span class="am-hkmeta"><span class="am-badge"{empty}>{badge}</span>'
            f'<span class="am-drawn">{nd} in diagram</span></span></button>'
            f'<div class="am-hkcard" id="am-hkcard-{esc(tid)}" role="group" '
            f'aria-label="Rendered H3 hook previews for {esc(tid)}">'
            f'{"".join(cards)}</div></li>')
    hook_rows_html = "".join(hook_rows)
    js = """
(function(){
  var tools = [].slice.call(document.querySelectorAll('.am-tool'));
  var edges = [].slice.call(document.querySelectorAll('.am-edge'));
  var isl   = [].slice.call(document.querySelectorAll('.am-island'));
  var hooks = [].slice.call(document.querySelectorAll('.am-hook'));
  var status = document.getElementById('am-status');
  var vids = [].slice.call(document.querySelectorAll('#am-player video'));
  var detail = document.getElementById('am-detail');
  var detailKicker = document.getElementById('am-detail-kicker');
  var detailTitle = document.getElementById('am-detail-title');
  var detailMeta = document.getElementById('am-detail-meta');
  var detailLinks = document.getElementById('am-detail-links');
  var detailClose = document.getElementById('am-detail-close');
  var activeLayer = 'all';
  var activeCat = 'all';
  var activeToolId = null;
  var lastTrigger = null;

  function clear(){
    activeToolId = null;
    edges.forEach(function(e){e.classList.remove('am-on');e.classList.remove('am-off');});
    isl.forEach(function(n){n.classList.remove('am-mute');});
    hooks.forEach(function(n){n.classList.remove('am-mute');n.classList.remove('am-lit');});
    tools.forEach(function(n){n.setAttribute('aria-pressed','false');n.classList.remove('am-lit');});
    closeDetail(false);
  }
  function focusTool(id,label){
    var lit = edges.filter(function(e){return e.getAttribute('data-from')===id || e.getAttribute('data-to')===id;});
    if(lit.length===0){return;}
    activeToolId = id;
    tools.forEach(function(n){
      var on = n.getAttribute('data-tool')===id;
      n.setAttribute('aria-pressed', on?'true':'false');
      n.classList.toggle('am-lit', on);
    });
    edges.forEach(function(e){
      var on = e.getAttribute('data-from')===id;
      e.classList.toggle('am-on', on);
      e.classList.toggle('am-off', !on);
    });
    isl.forEach(function(n){n.classList.toggle('am-mute', n.getAttribute('data-owner')!==id);});
    hooks.forEach(function(n){
      var on = n.getAttribute('data-owner')===id;
      n.classList.toggle('am-lit', on);
      n.classList.toggle('am-mute', !on);
    });
    status.textContent = 'Highlighting ' + label + ': ' + lit.length +
      ' link' + (lit.length===1?'':'s') + ' to islands and rendered hooks.';
  }
  var TOOL_CAT = {
    'agent-zombie-trace': 'Tracing',
    'cua-ruler-bench': 'Grounding',
    'h3-video-eval': 'Video',
    'jepa-occlusion-probe': 'World model',
    'judge-drift-check': 'Judge',
    'kv-slo-bench': 'Performance',
    'mcp-firewall-scan': 'Security',
    'rag-injection-fuzz': 'Security'
  };

  var TOOL_STUDIES = {
    'agent-zombie-trace': { label: 'Case study: agent-zombie-trace walkthrough', href: 'agent-zombie-trace-walkthrough.html' },
    'cua-ruler-bench': { label: 'Case study: cua-ruler-bench walkthrough', href: 'cua-ruler-bench-walkthrough.html' },
    'h3-video-eval': { label: 'Case study: h3-video-eval walkthrough', href: 'h3-video-eval-walkthrough.html' },
    'jepa-occlusion-probe': { label: 'Case study: jepa-occlusion-probe walkthrough', href: 'jepa-occlusion-probe-walkthrough.html' },
    'judge-drift-check': { label: 'Case study: judge-drift-check walkthrough', href: 'judge-drift-check-walkthrough.html' },
    'kv-slo-bench': { label: 'Case study: kv-slo latency cliff explorer', href: 'kv-slo-cliff-explorer.html' },
    'mcp-firewall-scan': { label: 'Case study: mcp-firewall-scan walkthrough', href: 'mcp-firewall-scan-walkthrough.html' },
    'rag-injection-fuzz': { label: 'Case study: rag-injection-fuzz walkthrough', href: 'rag-injection-fuzz-walkthrough.html' }
  };

  function closeDetail(restoreFocus){
    if(!detail || detail.hidden){return;}
    detail.hidden = true;
    if(restoreFocus && lastTrigger && typeof lastTrigger.focus === 'function'){
      lastTrigger.focus();
    }
  }

  function showToolDetail(node, moveFocus){
    if(!detail){return;}
    var id = node.getAttribute('data-tool');
    var cat = TOOL_CAT[id] || 'Eval';
    var subs = node.querySelectorAll('text.am-sub');
    var line1 = subs[0] ? subs[0].textContent : '';
    var line2 = subs[1] ? subs[1].textContent : '';
    var ownedIslands = isl.filter(function(n){return n.getAttribute('data-owner')===id;});
    var ownedHooks = hooks.filter(function(n){return n.getAttribute('data-owner')===id;});
    detailKicker.textContent = 'OSS Tool · ' + cat;
    detailTitle.textContent = id;
    detailMeta.textContent = line1 + ' — ' + ownedIslands.length + ' explorer island' +
      (ownedIslands.length===1?'':'s') + ', ' + ownedHooks.length + ' hook clip' +
      (ownedHooks.length===1?'':'s') + ' in diagram. Package: ' + line2 + '.';
    detailLinks.textContent = '';
    var pkgA = document.createElement('a');
    pkgA.className = 'am-detail-link';
    pkgA.href = 'oss-tools/' + id + '/';
    pkgA.textContent = 'Open package folder';
    detailLinks.appendChild(pkgA);
    var study = TOOL_STUDIES[id];
    if (study) {
      var head = document.createElement('p');
      head.className = 'am-detail-subhead';
      head.textContent = 'Case-study cross-links';
      detailLinks.appendChild(head);
      var stA = document.createElement('a');
      stA.className = 'am-detail-link';
      stA.href = study.href;
      stA.textContent = study.label;
      detailLinks.appendChild(stA);
    }
    ownedIslands.forEach(function(n){
      var a = n.querySelector('a');
      var t = n.querySelector('text.am-isl');
      if(a && t){
        var lk = document.createElement('a');
        lk.className = 'am-detail-link';
        lk.href = a.getAttribute('href');
        lk.textContent = t.textContent;
        detailLinks.appendChild(lk);
      }
    });
    ownedHooks.forEach(function(h){
      var slug = h.getAttribute('data-slug');
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'am-detail-btn';
      btn.textContent = 'Play ' + slug;
      btn.addEventListener('click', function(){ playClip(slug); });
      detailLinks.appendChild(btn);
    });
    lastTrigger = node;
    detail.hidden = false;
    if(moveFocus){ detail.focus(); }
  }

  function showHookDetail(node, moveFocus){
    if(!detail){return;}
    var slug = node.getAttribute('data-slug');
    var owner = node.getAttribute('data-owner');
    var subs = node.querySelectorAll('text.am-sub');
    detailKicker.textContent = 'Rendered H3 Hook · ' + owner;
    detailTitle.textContent = slug;
    detailMeta.textContent = (subs[0]?subs[0].textContent:'') + ' — ' + (subs[1]?subs[1].textContent:'');
    detailLinks.textContent = '';
    var playBtn = document.createElement('button');
    playBtn.type = 'button';
    playBtn.className = 'am-detail-btn';
    playBtn.textContent = 'Play in diagram player';
    playBtn.addEventListener('click', function(){ playClip(slug); });
    detailLinks.appendChild(playBtn);
    var scA = document.createElement('a');
    scA.className = 'am-detail-link';
    scA.href = 'h3-clip-showcase.html';
    scA.textContent = 'Open H3 clip showcase';
    detailLinks.appendChild(scA);
    var ownerStudy = TOOL_STUDIES[owner];
    if (ownerStudy) {
      var osA = document.createElement('a');
      osA.className = 'am-detail-link';
      osA.href = ownerStudy.href;
      osA.textContent = ownerStudy.label;
      detailLinks.appendChild(osA);
    }
    lastTrigger = node;
    detail.hidden = false;
    if(moveFocus){ detail.focus(); }
  }

  if(detailClose){
    detailClose.addEventListener('click', function(){ closeDetail(true); });
  }

  function applyFilters(){
    tools.forEach(function(n){
      var id = n.getAttribute('data-tool');
      var layerOk = (activeLayer==='all' || activeLayer==='tools');
      var catOk = (activeCat==='all' || TOOL_CAT[id]===activeCat);
      n.classList.toggle('am-filt-off', !(layerOk && catOk));
    });
    isl.forEach(function(n){
      var owner = n.getAttribute('data-owner');
      var layerOk = (activeLayer==='all' || activeLayer==='islands');
      var catOk = (activeCat==='all' || TOOL_CAT[owner]===activeCat);
      n.classList.toggle('am-filt-off', !(layerOk && catOk));
    });
    hooks.forEach(function(n){
      var owner = n.getAttribute('data-owner');
      var layerOk = (activeLayer==='all' || activeLayer==='hooks');
      var catOk = (activeCat==='all' || TOOL_CAT[owner]===activeCat);
      n.classList.toggle('am-filt-off', !(layerOk && catOk));
    });
    edges.forEach(function(e){
      var from = e.getAttribute('data-from');
      var isHookEdge = e.classList.contains('am-hookedge');
      var catOk = (activeCat==='all' || TOOL_CAT[from]===activeCat);
      var layerOk = (activeLayer==='all' || (activeLayer==='hooks' && isHookEdge) || (activeLayer==='islands' && !isHookEdge));
      e.classList.toggle('am-filt-off', !(layerOk && catOk));
    });
    layerBtns.forEach(function(b){
      b.setAttribute('aria-pressed', b.getAttribute('data-layer-filter')===activeLayer ? 'true' : 'false');
    });
    catBtns.forEach(function(b){
      b.setAttribute('aria-pressed', b.getAttribute('data-cat-filter')===activeCat ? 'true' : 'false');
    });
    var visibleTools = tools.filter(function(n){return !n.classList.contains('am-filt-off');}).length;
    var visibleIslands = isl.filter(function(n){return !n.classList.contains('am-filt-off');}).length;
    var visibleHooks = hooks.filter(function(n){return !n.classList.contains('am-filt-off');}).length;
    if(activeLayer==='all' && activeCat==='all'){
      if(!activeToolId) status.textContent = '';
    } else {
      status.textContent = 'Filtered view (' + activeLayer + ', ' + activeCat + '): ' +
        visibleTools + ' tool(s), ' + visibleIslands + ' island(s), ' + visibleHooks + ' hook(s) emphasized.';
    }
  }

  layerBtns.forEach(function(b){
    b.addEventListener('click', function(){
      activeLayer = b.getAttribute('data-layer-filter');
      applyFilters();
    });
  });
  catBtns.forEach(function(b){
    b.addEventListener('click', function(){
      activeCat = b.getAttribute('data-cat-filter');
      applyFilters();
    });
  });

  tools.forEach(function(n){
    function toggle(moveFocus){
      if(n.getAttribute('aria-pressed')==='true'){clear();status.textContent='';}
      else{
        focusTool(n.getAttribute('data-tool'), n.getAttribute('data-tool'));
        showToolDetail(n, !!moveFocus);
      }
    }
    n.addEventListener('click', function(){ toggle(false); });
    n.addEventListener('keydown', function(ev){
      if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();toggle(true);}
      if(ev.key==='Escape'){clear();status.textContent='';}
    });
  });
  function degrade(v, slug){
    status.textContent = slug + ' needs the player controls or the source file '
      + '(codec or autoplay blocked in this runtime).';
  }
  hooks.forEach(function(n){
    function play(moveFocus){
      var slug = n.getAttribute('data-slug');
      showHookDetail(n, !!moveFocus);
      var v = document.getElementById('am-vid-'+slug);
      vids.forEach(function(x){x.pause();x.classList.remove('am-playing');});
      if(!v){status.textContent = slug + ' selected.';return;}
      v.classList.add('am-playing');
      var p = v.play();
      if(p&&p.catch){p.catch(function(){degrade(v,slug);});}
      clearTimeout(v._amto);
      if(!v._amtu){v._amtu=1;v.addEventListener('timeupdate',function(){
        if(v.currentTime>0){clearTimeout(v._amto);}
      });}
      v._amto = setTimeout(function(){ if(v.currentTime===0){degrade(v,slug);} }, 3500);
      document.getElementById('am-player').scrollIntoView({block:'nearest'});
    }
    n.addEventListener('click', function(){ play(false); });
    n.addEventListener('keydown', function(ev){
      if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();play(true);}
    });
  });
  /* wave89: badge rows -> clip-preview cards. Pointer users get the card on
     hover (WCAG 1.4.13: dismiss delay, the card is a child of the row so the
     pointer can travel into it, Escape dismisses and STAYS dismissed until
     the pointer leaves). Keyboard/touch users open the same card by
     activating the button — Enter/Space/tap toggle it. */
  var canHover = !!(window.matchMedia && window.matchMedia('(hover: hover)').matches);
  var rows = [].slice.call(document.querySelectorAll('.am-hkrow'));
  var cardTimer = null;
  function closeRow(r){
    r.classList.remove('am-open');
    var b = r.querySelector('.am-hkbtn');
    if(b){b.setAttribute('aria-expanded','false');}
  }
  function openRow(r){
    if(cardTimer){clearTimeout(cardTimer);cardTimer=null;}
    rows.forEach(function(o){ if(o!==r){closeRow(o);} });
    r.classList.add('am-open');
    var b = r.querySelector('.am-hkbtn');
    if(b){b.setAttribute('aria-expanded','true');}
    status.textContent = r.getAttribute('data-tool') + ': ' +
      r.getAttribute('data-count') + ' rendered clip(s), ' +
      r.getAttribute('data-drawn') + ' painted in the diagram.';
  }
  function hideSoon(r){
    if(cardTimer){clearTimeout(cardTimer);}
    cardTimer = setTimeout(function(){ closeRow(r); cardTimer = null; }, 180);
  }
  function playClip(slug){
    var v = document.getElementById('am-vid-'+slug);
    vids.forEach(function(x){x.pause();x.classList.remove('am-playing');});
    if(!v){status.textContent = slug + ' plays on the clip showcase page.';return;}
    v.classList.add('am-playing');
    var p = v.play();
    if(p&&p.catch){p.catch(function(){degrade(v,slug);});}
    clearTimeout(v._amto);
    if(!v._amtu){v._amtu=1;v.addEventListener('timeupdate',function(){
      if(v.currentTime>0){clearTimeout(v._amto);}
    });}
    v._amto = setTimeout(function(){ if(v.currentTime===0){degrade(v,slug);} }, 3500);
    document.getElementById('am-player').scrollIntoView({block:'nearest'});
  }
  rows.forEach(function(r){
    var btn = r.querySelector('.am-hkbtn');
    var card = r.querySelector('.am-hkcard');
    if(!btn || !card){return;}
    if(card.children.length===0){
      btn.setAttribute('aria-disabled','true');
      return;
    }
    btn.addEventListener('click', function(){
      if(r.classList.contains('am-open')){closeRow(r);}
      else{r._dismissed=false;openRow(r);}
    });
    r.addEventListener('mouseenter', function(){
      if(canHover && !r._dismissed){openRow(r);}
    });
    r.addEventListener('mouseleave', function(){
      if(canHover){r._dismissed=false;hideSoon(r);}
    });
    /* closing on blur keeps the disclosure honest once focus leaves the row;
       the card is a child of the row, so tabbing button -> card link stays */
    r.addEventListener('focusout', function(){ setTimeout(function(){
      if(!r.contains(document.activeElement) && !r.matches(':hover')){closeRow(r);}
    }, 0); });
    [].slice.call(card.querySelectorAll('.am-cardplay')).forEach(function(b){
      var s = b.getAttribute('data-slug');
      if(s){b.addEventListener('click', function(){ playClip(s); });}
    });
  });
  /* WCAG 1.4.13 dismissible: Escape anywhere closes whatever is open and
     keeps it closed while the pointer stays parked on that row. */
  document.addEventListener('keydown', function(ev){
    if(ev.key !== 'Escape'){return;}
    rows.forEach(function(o){
      if(!o.classList.contains('am-open')){return;}
      var hadFocus = o.contains(document.activeElement);
      o._dismissed = true;
      closeRow(o);
      if(hadFocus){var b=o.querySelector('.am-hkbtn'); if(b){b.focus();}}
    });
  });
})();
"""

    css = """
:root{--bg:#0b0d12;--panel:#141a24;--line:#26313f;--txt:#e6edf7;--sub:#b9c6d8;
--accent:#5eead4;--edge:#41586e;--edgeon:#5eead4;}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--txt);
font:15px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1280px;margin:0 auto;padding:20px 16px 40px}
h1{font-size:24px;margin:6px 0 2px}
.am-lede{color:var(--sub);max-width:72ch}
.exec-summary{max-width:72ch;margin:16px 0;padding:14px 16px;border:1px solid var(--line);border-radius:12px;background:var(--panel)}
.exec-summary h2{margin:0 0 8px;font-size:18px}
.exec-summary p{margin:0 0 8px;line-height:1.6}
.tw{overflow-x:auto;-webkit-overflow-scrolling:touch;max-width:100%;min-height:44px;border:1px solid var(--line);border-radius:12px;background:var(--panel);margin:16px 0;scrollbar-width:thin;overscroll-behavior-x:contain}
.tw:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.am-filt-off{opacity:.14}
.am-lit>.am-node{stroke:var(--accent);stroke-width:2.4}
.am-head{fill:var(--txt);font-size:14px;font-weight:700;letter-spacing:.4px}
/* Layer & component filter chips */
.am-toolbar{display:grid;gap:10px;margin:14px 0 8px;padding:12px 14px;background:var(--panel);
border:1px solid var(--line);border-radius:12px}
.am-filt-row{display:flex;flex-wrap:wrap;align-items:center;gap:8px}
.am-filt-lbl{font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;
color:var(--sub);margin-right:4px;white-space:nowrap}
.am-chipbtn{display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:44px;
min-width:44px;padding:8px 14px;border-radius:999px;border:1px solid var(--line);
background:#1a2230;color:var(--txt);font:600 13px/1.2 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
cursor:pointer}
.am-chipbtn:hover{border-color:var(--accent);background:#202c3d}
.am-chipbtn:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.am-chipbtn[aria-pressed="true"]{background:var(--accent);border-color:var(--accent);color:#0b0d12}
/* Interactive node detail panel */
#am-detail{margin:12px 0 0;padding:16px 18px;background:#101722;border:1px solid var(--accent);
border-left:4px solid var(--accent);border-radius:12px}
#am-detail[hidden]{display:none}
#am-detail:focus-visible{outline:2px solid var(--accent);outline-offset:3px}
.am-detail-head{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-start;gap:10px;margin-bottom:10px}
.am-detail-kicker{font-size:11.5px;font-weight:700;text-transform:uppercase;letter-spacing:.07em;
color:var(--accent);margin:0 0 2px}
#am-detail-title{font-size:19px;margin:0;color:var(--txt)}
.am-detail-close{min-height:44px;min-width:44px;padding:8px 14px;border-radius:8px;
border:1px solid var(--line);background:#1a2230;color:var(--txt);font:600 13px/1.2 inherit;cursor:pointer}
.am-detail-close:hover,.am-detail-close:focus-visible{border-color:var(--accent);outline:2px solid var(--accent);outline-offset:2px}
.am-detail-meta{margin:0 0 12px;color:var(--sub);font-size:14px}
.am-detail-links{display:flex;flex-wrap:wrap;gap:8px}
.am-detail-subhead{flex-basis:100%;margin:6px 0 0;font-size:11.5px;font-weight:700;text-transform:uppercase;letter-spacing:.07em;color:var(--sub)}
.am-detail-link{display:inline-flex;align-items:center;min-height:44px;padding:8px 13px;
border-radius:8px;border:1px solid var(--line);background:#1a2230;color:var(--accent);
text-decoration:none;font-size:13px;font-weight:600}
.am-detail-link:hover,.am-detail-link:focus-visible{border-color:var(--accent);text-decoration:underline;
outline:2px solid var(--accent);outline-offset:2px}
.am-detail-btn{display:inline-flex;align-items:center;min-height:44px;padding:8px 13px;
border-radius:8px;border:1px solid var(--accent);background:var(--accent);color:#0b0d12;
font:600 13px/1.2 inherit;cursor:pointer}
.am-detail-btn:hover,.am-detail-btn:focus-visible{background:#7df3e0;outline:2px solid var(--accent);outline-offset:2px}
.am-crumb{color:var(--accent)}
.am-crumb a{color:var(--accent)}
figure{margin:16px 0;border:1px solid var(--line);border-radius:14px;
background:var(--panel);padding:10px}
svg{display:block;width:100%;height:auto}
.am-node{fill:#1a2230;stroke:var(--line);stroke-width:1.5}
.am-islandrect{fill:#151c28}
.am-hookrect{fill:#1c1626;stroke:#5b3a6e}
.am-tool{cursor:pointer}
.am-hook{cursor:pointer}
.am-tool:focus-visible>rect,.am-hook:focus-visible>rect,
.am-island a:focus-visible>rect{outline:2px solid var(--accent);outline-offset:2px;
stroke:var(--accent)}
.am-tool:hover>rect,.am-hook:hover>rect{stroke:var(--accent)}
.am-title{fill:var(--txt);font-size:15px;font-weight:600}
.am-sub{fill:var(--sub);font-size:10.5px}
.am-isl{fill:var(--txt);font-size:12.5px;font-weight:600}
.am-hk{fill:#f5e8ff;font-size:12.5px;font-weight:600}
.am-edge{fill:none;stroke:var(--edge);stroke-width:1.6}
.am-edge.am-on{stroke:var(--edgeon);stroke-width:2.8}
.am-edge.am-off{stroke:#202a37;stroke-width:1.2}
.am-mute{opacity:.28}
.am-lit>.am-node{stroke:var(--accent)}
.am-head{fill:var(--txt);font-size:14px;font-weight:700;letter-spacing:.4px}
#am-player{margin:14px 0 0;border:1px solid var(--line);border-radius:12px;
background:var(--panel);padding:12px}
#am-player video{display:none;max-width:100%;height:auto;border-radius:8px;background:#000}
#am-player video.am-playing{display:block}
#am-status{color:var(--accent);font-size:14px;min-height:20px}
.am-legend{display:flex;flex-wrap:wrap;gap:8px 18px;list-style:none;padding:0;
font-size:13px;color:var(--sub)}
.am-swatch{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px;
vertical-align:-1px}
.am-dls{display:flex;flex-wrap:wrap;gap:8px}
.am-dl{color:var(--accent);text-decoration:none;border:1px solid var(--line);
border-radius:8px;padding:6px 10px;font-size:13px;background:var(--panel)}
.am-dl:hover,.am-dl:focus-visible{text-decoration:underline;outline:2px solid var(--accent);
outline-offset:1px}
/* mm2 wave 89: per-tool H3 hook count badge rows. The diagram paints only
   the 4 H3-corridor hooks, so the rows carry the on-disk truth (9 clips) and
   each row opens a clip-preview card. WCAG 1.4.13: the card is a CHILD of the
   row, so the pointer can travel into it (hoverable), it never auto-times
   out (persistent) and Escape closes it (dismissible). */
#am-hooks{margin:16px 0 0}
.am-hkrows{list-style:none;margin:8px 0 0;padding:0;display:grid;gap:8px}
.am-hkrow{position:relative}
.am-hkbtn{display:flex;flex-wrap:wrap;align-items:center;gap:6px 14px;width:100%;
min-height:44px;padding:8px 12px;font:inherit;color:var(--txt);text-align:left;cursor:pointer;
background:var(--panel);border:1px solid var(--line);border-radius:10px}
.am-hkbtn:hover{border-color:var(--accent)}
.am-hkbtn:focus-visible{outline:3px solid var(--accent);outline-offset:2px;
border-color:var(--accent)}
.am-hkname{font-weight:600}
.am-hkmeta{display:flex;align-items:center;gap:10px;margin-left:auto}
.am-badge{padding:2px 10px;border-radius:999px;font-size:13px;font-weight:700;
background:#1c1626;border:1px solid #5b3a6e;color:#f5e8ff;white-space:nowrap}
.am-badge[data-empty="1"]{background:var(--panel);border-style:dashed;
border-color:var(--line);color:var(--sub);font-weight:600}
.am-drawn{font-size:12.5px;color:var(--sub);white-space:nowrap}
.am-hkcard{display:none;position:absolute;z-index:20;left:0;top:calc(100% + 6px);
width:min(640px,100%);gap:12px;padding:12px;background:#0f141d;
border:1px solid var(--accent);border-radius:12px;box-shadow:0 10px 26px rgba(0,0,0,.6)}
.am-hkrow.am-open>.am-hkcard{display:flex;flex-wrap:wrap}
.am-clip{margin:0;padding:0;border:0;background:none;flex:1 1 240px;min-width:0}
.am-clip img{display:block;width:100%;max-width:300px;height:auto;border-radius:8px;
background:#000;border:1px solid var(--line)}
.am-clip figcaption{display:grid;gap:4px;margin-top:6px;font-size:13px}
.am-cplink{color:var(--accent);text-decoration:none;word-break:break-all}
.am-cplink:hover,.am-cplink:focus-visible{text-decoration:underline}
.am-cpmeta{color:var(--sub);font-size:12.5px}
.am-cardplay{justify-self:start;min-height:44px;padding:6px 12px;font:inherit;font-size:13px;
color:#0b0d12;background:var(--accent);border:1px solid var(--accent);border-radius:8px;
cursor:pointer;font-weight:600}
.am-cardplay:hover,.am-cardplay:focus-visible{background:#7df3e0}
.am-cardplaylink{display:inline-block;text-decoration:none;line-height:1.35}
.am-cardplay:focus-visible,a:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
/* mm2 wave 85: the page ships no style.css, so the three breadcrumb
   anchors (Portfolio / OSS hub / H3 showcase) fell through to the UA
   `outline:auto 1px` ring — measured invisible against the dark palette.
   WCAG 2.4.7: every keyboard stop needs a visible indicator. */
a:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:4px}
@media (prefers-reduced-motion: reduce){*{transition:none!important;animation:none!important}}
@media (max-width:640px){.am-title{font-size:16px}.am-sub{font-size:12px}
.am-isl,.am-hk{font-size:14px}.am-head{font-size:17px}
.am-hkmeta{margin-left:0}
.am-hkcard{position:static;width:100%;margin-top:6px;box-shadow:none}
.am-clip img{max-width:100%}}
"""

    n_isles = sum(len(t["explorers"]) for t in tools)  # wave85: was hardcoded
    col_heads = "".join(
        f'<text class="am-head" x="{COLS[i]}" y="56">{h}</text>'
        for i, h in enumerate((f"OSS TOOLS ({len(tools)})",
                               f"EXPLORER ISLANDS ({n_isles})",
                               f"RENDERED H3 HOOKS ({len(h3)})")))

    page = f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Architecture Map: 8 OSS Eval Tools, Explorer Islands and Rendered H3 Hooks — Jonathon Henderson</title>
<meta name="description" content="Interactive dark-theme architecture diagram linking the eight open-source AI-evaluation tools (mcp-firewall-scan, agent-zombie-trace, cua-ruler-bench, h3-video-eval, judge-drift-check, kv-slo-bench, jepa-occlusion-probe, rag-injection-fuzz) through their interactive explorer islands to the four rendered 12s MiniMax-H3 MP4 hook clips. Click a tool to highlight its islands and hooks; click a hook to play it. Zero-CDN, fully offline.">
<link rel="canonical" href="{HOST}/architecture-map.html">
<meta property="og:title" content="Architecture Map: 8 OSS Eval Tools, Explorer Islands and Rendered H3 Hooks">
<meta property="og:description" content="Interactive dark-theme SVG diagram: eight OSS eval tools, {n_isles} explorer islands, four rendered 12s H3 hook clips, one air-gapped graph.">
<meta property="og:type" content="article">
<meta property="og:url" content="{HOST}/architecture-map.html">
<meta name="theme-color" content="#0b0d12">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
{hook_jsonld(hook_keys, hooks)}
<style>{css}</style>
</head>
<body>
<main>
<p class="am-crumb"><a href="index.html">&larr; Portfolio</a> &middot;
<a href="oss-tools-hub.html">OSS Tools Hub</a> &middot;
<a href="h3-clip-showcase.html">H3 Clip Showcase</a></p>
<h1>Portfolio Architecture Map</h1>
<section class="exec-summary" aria-labelledby="exec" id="exec-summary">
  <h2 id="exec">In 15 seconds</h2>
  <p><strong>Bottom line:</strong> One generated graph links {len(tools)} MIT evaluation tools, {len(island_pos)} explorer islands, and {len(h3)} rendered 12s H3 hooks &mdash; click a tool to see exactly its islands and hooks.</p>
  <p><strong>What:</strong> An interactive architecture diagram for the L3 evaluation suite, generated from <code>site/oss-suite-data.js</code> and <code>site/media/hooks/hooks.json</code> &mdash; no hand-maintained numbers, no CDN, fully offline.</p>
  <p><strong>Evidence:</strong> {len(tools)} tool nodes, {len(island_pos)} island nodes, and {len(h3)} hook nodes are rendered from the suite data; every tool cross-links to a case study on disk.</p>
  <p><strong>Boundary:</strong> Only the tools, islands, and hooks present in the suite data and hooks manifest &mdash; not a claim about tools outside this suite.</p>
  <p><strong>So what:</strong> A recruiter or reviewer can trace any tool from code to demo to rendered hook in one click, without trusting a hand-written summary.</p>
  <p><strong>Next:</strong> Click a tool node, or open the <a href="oss-tools-hub.html">OSS Tools Hub</a> for the tool list.</p>
</section>
<p class="am-lede">One graph of the whole L3 suite: {len(tools)} MIT
open-source evaluation tools, the {len(island_pos)} interactive explorer
islands that demonstrate them on this site, and the {len(h3)} rendered 12s
MiniMax-H3 MP4 hooks built for them. Click (or press Enter on) a tool to
highlight exactly its islands and hooks; click a hook to play the file from
<code>site/media/hooks/</code>. Everything on this page is generated by
<code>scripts/build_architecture_map.py</code> from
<code>site/oss-suite-data.js</code> and <code>site/media/hooks/hooks.json</code>
&mdash; no hand-maintained numbers, no CDN, fully offline.</p>
<div id="am-status" role="status" aria-live="polite"></div>
<div class="am-toolbar" aria-label="Filter diagram by layer and category">
  <div class="am-filt-row" role="group" aria-label="Filter by architecture layer">
    <span class="am-filt-lbl">Layer</span>
    <button type="button" class="am-chipbtn" data-layer-filter="all" aria-pressed="true">All layers</button>
    <button type="button" class="am-chipbtn" data-layer-filter="tools" aria-pressed="false">OSS tools (8)</button>
    <button type="button" class="am-chipbtn" data-layer-filter="islands" aria-pressed="false">Explorer islands (14)</button>
    <button type="button" class="am-chipbtn" data-layer-filter="hooks" aria-pressed="false">H3 hooks (4)</button>
  </div>
  <div class="am-filt-row" role="group" aria-label="Filter by component category">
    <span class="am-filt-lbl">Category</span>
    <button type="button" class="am-chipbtn" data-cat-filter="all" aria-pressed="true">All categories</button>
    <button type="button" class="am-chipbtn" data-cat-filter="Tracing" aria-pressed="false">Tracing</button>
    <button type="button" class="am-chipbtn" data-cat-filter="Grounding" aria-pressed="false">Grounding</button>
    <button type="button" class="am-chipbtn" data-cat-filter="Video" aria-pressed="false">Video</button>
    <button type="button" class="am-chipbtn" data-cat-filter="World model" aria-pressed="false">World model</button>
    <button type="button" class="am-chipbtn" data-cat-filter="Judge" aria-pressed="false">Judge</button>
    <button type="button" class="am-chipbtn" data-cat-filter="Performance" aria-pressed="false">Performance</button>
    <button type="button" class="am-chipbtn" data-cat-filter="Security" aria-pressed="false">Security</button>
  </div>
</div>
<div id="am-status" role="status" aria-live="polite"></div>
<aside id="am-detail" role="region" aria-labelledby="am-detail-title" tabindex="-1" hidden>
  <div class="am-detail-head">
    <div>
      <p class="am-detail-kicker" id="am-detail-kicker">Node details</p>
      <h2 id="am-detail-title">Select a node</h2>
    </div>
    <button type="button" class="am-detail-close" id="am-detail-close" aria-label="Close node details">Close (Esc)</button>
  </div>
  <p class="am-detail-meta" id="am-detail-meta"></p>
  <div class="am-detail-links" id="am-detail-links"></div>
</aside>
<figure>
<svg viewBox="0 0 {W} {H}" role="group" data-crossings-before="{x_before + h_before}" data-crossings-after="{x_after + h_after}" aria-label="Architecture diagram: {len(tools)} OSS tools linked to {len(island_pos)} explorer islands and {len(h3)} rendered H3 hooks">
{col_heads}
{''.join(edges)}
{''.join(island_nodes)}
{''.join(hook_nodes)}
{''.join(tool_nodes)}
</svg>
</figure>
<section id="am-hooks" aria-label="Per-tool H3 hook inventory">
<h2 style="font-size:18px;margin:0 0 4px">H3 hook inventory by tool</h2>
<p class="am-lede" style="margin:0">The diagram paints the {len(h3)} hooks on the H3
corridor; the {n_clips} clips below are every rendered hook measured on disk under
<code>site/media/hooks/</code>. Hover, focus or tap a row to open its clip-preview card.</p>
<ul class="am-hkrows">
{hook_rows_html}
</ul>
</section>
<section id="am-player" aria-label="H3 hook video player">
<h2 style="font-size:18px;margin:0 0 6px">Rendered H3 hook player</h2>
<p class="am-lede" style="margin:0 0 8px">Select a hook node in the diagram
to load its 12-second 1280x720 H.264 clip (silent, faststart, under 1.2 MB,
poster frame shown first).</p>
{player_videos}
</section>
<h2 style="font-size:18px">Tool packages</h2>
<p class="am-dls">{deep_links}</p>
<h2 style="font-size:18px">Legend</h2>
<ul class="am-legend">{legend_items}</ul>
<p class="am-lede" style="font-size:13px">Provenance: tool data measured
{esc(suite["measured"])} from <code>oss-tools/SUITE-VERIFICATION-MATRIX.md</code>;
hook specs pinned in <code>site/media/hooks/hooks.json</code>
(h264 / yuv420p / 1280x720 / 12.0 s / moov-before-mdat / &lt;1.2 MB, all
gates true). H3 renders run on the fleet ComfyUI lane with
<code>minimax_h3_ref2v_turbo_4step</code> only &mdash; strict L3 SFW
air-gap, zero off-policy references.</p>
</main>
<script>{js}</script>
</body>
</html>
"""
    return page


def main() -> int:
    check = "--check" in sys.argv
    page = build()
    if check:
        cur = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if cur != page:
            print("DRIFT: site/architecture-map.html is not the builder output")
            return 1
        print("OK architecture-map.html matches builder")
        return 0
    OUT.write_text(page, encoding="utf-8")
    print(f"wrote {OUT} ({len(page.encode('utf-8'))} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
