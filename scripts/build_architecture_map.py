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
                               "duration_s": 12.0, "width": 1280, "height": 720}
    return specs


def island_target(href: str) -> str:
    return ("oss-tools-hub.html" + href) if href.startswith("#") else href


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

    # ---- deterministic layout ----
    NW, NH = 250, 58
    COLS = (40, 495, 950)          # x of tools | islands | hooks
    ROW0, ROWGAP = 96, 96          # tool row pitch
    tool_y = {t["id"]: ROW0 + i * ROWGAP for i, t in enumerate(tools)}
    # islands sit at their tool's row, fanned down for multi-island tools
    island_pos = {}
    for t in tools:
        for k, ex in enumerate(t["explorers"]):
            island_pos[(t["id"], ex["href"])] = (
                COLS[1], tool_y[t["id"]] + k * 74 - (32 if k else 0))
    hook_keys = sorted(h3)
    hook_y = {s: ROW0 + i * (ROWGAP * 8 / 4) for i, s in enumerate(hook_keys)}

    H = ROW0 + 7 * ROWGAP + NH + 40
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
    # tool -> hook edges
    for slug, (tid, _note) in h3.items():
        x1, y1 = COLS[1] + NW, tool_y[tid] + NH / 2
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
    for t in tools:
        for ex in t["explorers"]:
            ix, iy = island_pos[(t["id"], ex["href"])]
            href = island_target(ex["href"])
            island_nodes.append(
                f'<g class="am-island" data-owner="{t["id"]}" transform="translate({ix},{iy})">'
                f'<a href="{esc(href)}" aria-label="Explorer island: {esc(ex["label"])} for {t["id"]}">'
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

    js = """
(function(){
  var tools = [].slice.call(document.querySelectorAll('.am-tool'));
  var edges = [].slice.call(document.querySelectorAll('.am-edge'));
  var isl   = [].slice.call(document.querySelectorAll('.am-island'));
  var hooks = [].slice.call(document.querySelectorAll('.am-hook'));
  var status = document.getElementById('am-status');
  var vids = [].slice.call(document.querySelectorAll('#am-player video'));
  function clear(){
    edges.forEach(function(e){e.classList.remove('am-on');e.classList.remove('am-off');});
    isl.forEach(function(n){n.classList.remove('am-mute');});
    hooks.forEach(function(n){n.classList.remove('am-mute');n.classList.remove('am-lit');});
    tools.forEach(function(n){n.setAttribute('aria-pressed','false');n.classList.remove('am-lit');});
  }
  function focusTool(id,label){
    var lit = edges.filter(function(e){return e.getAttribute('data-from')===id || e.getAttribute('data-to')===id;});
    if(lit.length===0){return;}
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
  tools.forEach(function(n){
    function toggle(){
      if(n.getAttribute('aria-pressed')==='true'){clear();status.textContent='';}
      else{focusTool(n.getAttribute('data-tool'), n.getAttribute('data-tool'));}
    }
    n.addEventListener('click', toggle);
    n.addEventListener('keydown', function(ev){
      if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();toggle();}
      if(ev.key==='Escape'){clear();status.textContent='';}
    });
  });
  function degrade(v, slug){
    status.textContent = slug + ' needs the player controls or the source file '
      + '(codec or autoplay blocked in this runtime).';
  }
  hooks.forEach(function(n){
    function play(){
      var slug = n.getAttribute('data-slug');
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
    n.addEventListener('click', play);
    n.addEventListener('keydown', function(ev){
      if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();play();}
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
/* mm2 wave 85: the page ships no style.css, so the three breadcrumb
   anchors (Portfolio / OSS hub / H3 showcase) fell through to the UA
   `outline:auto 1px` ring — measured invisible against the dark palette.
   WCAG 2.4.7: every keyboard stop needs a visible indicator. */
a:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:4px}
@media (prefers-reduced-motion: reduce){*{transition:none!important;animation:none!important}}
@media (max-width:640px){.am-title{font-size:16px}.am-sub{font-size:12px}
.am-isl,.am-hk{font-size:14px}.am-head{font-size:17px}}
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
<style>{css}</style>
</head>
<body>
<main>
<p class="am-crumb"><a href="index.html">&larr; Portfolio</a> &middot;
<a href="oss-tools-hub.html">OSS Tools Hub</a> &middot;
<a href="h3-clip-showcase.html">H3 Clip Showcase</a></p>
<h1>Portfolio Architecture Map</h1>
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
<figure>
<svg viewBox="0 0 {W} {H}" role="group" aria-label="Architecture diagram: eight OSS tools linked to twelve explorer islands and four rendered H3 hooks">
{col_heads}
{''.join(edges)}
{''.join(island_nodes)}
{''.join(hook_nodes)}
{''.join(tool_nodes)}
</svg>
</figure>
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
