#!/usr/bin/env python3
"""Wave 403 (ft5, 2026-12-24) — build site/h3-social-gallery.html + copy assets.

Scans the H3 ref2v render lane (``../h3-clips/output``) for the canonical
rendered social-hook clip set: one ``<slug>.mp4`` + ``<slug>_poster.webp``
pair per render (``<slug>_social*`` variants are re-encodes, not separate
renders). For every render it

  * copies the WebP poster into ``site/media/social/<slug>.webp``;
  * picks the playable MP4 under the 3.00 MiB social gate —
    ``<slug>_social.mp4`` when it exists and is under the gate (the
    w766/w767 social re-encode law), else the plain ``<slug>.mp4`` when
    under the gate, else the card is poster-only;
  * copies the picked MP4 to ``site/media/social/<slug>.mp4``;
  * reads duration from ``<slug>_qa_summary.json`` (never ffprobe here)
    and byte sizes FROM DISK (w77 law: a stale manifest cannot inflate a
    badge).

Then writes a zero-CDN responsive gallery page with duration/size/gate
badges, a roving-tabindex keyboard grid (arrows/Home/End, Enter plays —
WAI-ARIA grid keyboard pattern), SEO meta (check_seo_meta R1-R3), one
VideoObject JSON-LD node per playable clip (PORTFOLIO-VIDEO-OVERHAUL
parity law), and a W409 print-safe @media print layout: poster cards,
captions and absolute URLs on paper (print-color-adjust exact,
break-inside + page-break-inside avoid, one-column grid), while the
dark screen palette stays untouched. Idempotent: re-running rewrites
identical bytes.

Usage:
  python3 scripts/build_h3_social_gallery.py           # build + copy
  python3 scripts/build_h3_social_gallery.py --check   # drift check only
"""
from __future__ import annotations

import argparse
import html
import json
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parent.parent
OUT_DIR = REPO.parent / "h3-clips" / "output"
SITE = REPO / "site"
MEDIA = SITE / "media" / "social"
PAGE = "h3-social-gallery.html"
BASE = "https://jonathonhendersonphd.com"
GATE_BYTES = 3 * 1024 * 1024  # 3.00 MiB social gate (w767 law)
POSTER_SUFFIX = "_poster.webp"
# W243: Google requires uploadDate on every VideoObject (check_videoobject_jsonld V2
# BLOCK). Pinned ISO 8601 offsets — same law as build_architecture_map.HOOK_UPLOAD_DATES:
# never read mtimes at build time (non-deterministic output), raise on an unknown slug.
UPLOAD_DATES = {
    "agent_zombie_trace_looping_corridor_hook": "2026-12-23T17:20:31-08:00",
    "cua_ruler_coord_grounding_hook": "2026-12-23T18:00:22-08:00",
    "h3_promo_w351": "2026-12-23T18:36:16-08:00",
    "h3ve_lipsync_seam_flicker_hud": "2026-12-23T18:46:29-08:00",
    "hallucination_claim_red_highlight_hook": "2026-12-23T17:54:06-08:00",
    "jepa_occlusion_probe_fog_curtain_trajectory_hook_captions": "2026-12-23T19:34:15-08:00",
    "jepa_occlusion_probe_fog_curtain_trajectory_hook": "2026-12-23T17:12:41-08:00",
    "kv_slo_latency_cliff_hook": "2026-12-23T08:02:31-08:00",
    "mcp_firewall_scan_hook": "2026-12-23T17:20:23-08:00",
    "rag_injection_fuzz_amber_chunk_hook": "2026-12-23T17:20:28-08:00",
}


def _duration_of(slug: str) -> Optional[float]:
    for name in (f"{slug}_qa_summary.json", f"{slug}_social_qa_summary.json"):
        qs = OUT_DIR / name
        if qs.is_file():
            try:
                d = json.loads(qs.read_text(encoding="utf-8"))
                v = d.get("duration_s")
                if isinstance(v, (int, float)) and v > 0:
                    return float(v)
            except (ValueError, KeyError, TypeError):
                continue
    return None


def discover() -> List[Dict[str, Any]]:
    """Canonical render set: <slug>.mp4 + <slug>_poster.webp pairs."""
    renders: List[Dict[str, Any]] = []
    for poster in sorted(OUT_DIR.glob(f"*{POSTER_SUFFIX}")):
        slug = poster.name[: -len(POSTER_SUFFIX)]
        if slug.endswith("_social"):
            continue  # re-encode variant, not a canonical render
        mp4 = OUT_DIR / f"{slug}.mp4"
        if not mp4.is_file():
            continue
        social = OUT_DIR / f"{slug}_social.mp4"
        pick: Optional[Path] = None
        pick_kind = "poster-only"
        if social.is_file() and social.stat().st_size < GATE_BYTES:
            pick, pick_kind = social, "social-reencode"
        elif mp4.stat().st_size < GATE_BYTES:
            pick, pick_kind = mp4, "plain"
        renders.append(
            {
                "slug": slug,
                "title": slug.replace("_", " ").title(),
                "poster_src": poster,
                "poster_bytes": poster.stat().st_size,
                "mp4_src": pick,
                "mp4_kind": pick_kind,
                "mp4_bytes": pick.stat().st_size if pick else mp4.stat().st_size,
                "plain_bytes": mp4.stat().st_size,
                "duration_s": _duration_of(slug),
            }
        )
    return renders


def _mib(b: int) -> str:
    return f"{b / 1048576:.2f} MiB"


def _dur_badge(d: Optional[float]) -> str:
    return f"{d:g}s" if d else "dur n/a"


def _video_object(r: Dict[str, Any]) -> Dict[str, Any]:
    slug = r["slug"]
    if slug not in UPLOAD_DATES:
        raise AssertionError(f"no pinned uploadDate for playable clip {slug}")
    node: Dict[str, Any] = {
        "@type": "VideoObject",
        "name": f"{r['title']} — 12s SFW social hook",
        "description": (
            f"{r['title']}: a 12-second SFW social hook rendered by the "
            "MiniMax-H3 ref2v corridor lane (l3-portfolio/h3-clips), strict "
            "air-gap, under the 3 MiB social gate."
        ),
        "thumbnailUrl": f"{BASE}/media/social/{slug}.webp",
        "contentUrl": f"{BASE}/media/social/{slug}.mp4",
        "embedUrl": f"{BASE}/{PAGE}#{slug}",
        "encodingFormat": "video/mp4",
        "uploadDate": UPLOAD_DATES[slug],
        "isFamilyFriendly": True,
    }
    if r["duration_s"]:
        node["duration"] = f"PT{r['duration_s']:g}S"
    return node


def build_html(renders: List[Dict[str, Any]]) -> str:
    n = len(renders)
    playable = [r for r in renders if r["mp4_src"]]
    poster_only = n - len(playable)
    esc = html.escape
    ld_graph = [_video_object(r) for r in playable]
    head_ld = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "WebPage",
            "name": "H3 Social Hook Clip Gallery — AI Eval Portfolio",
            "description": (
                f"Zero-CDN responsive gallery of {n} rendered MiniMax-H3 social "
                f"hook clips: {len(playable)} playable under the 3 MiB gate with "
                f"duration/size badges, {poster_only} poster-only cards, roving "
                "tabindex keyboard grid."
            ),
            "url": f"{BASE}/{PAGE}",
        },
        ensure_ascii=False,
    )
    graph_ld = json.dumps(
        {"@context": "https://schema.org", "@graph": ld_graph}, ensure_ascii=False
    )
    cards: List[str] = []
    for i, r in enumerate(renders):
        tab = "0" if i == 0 else "-1"
        mib = _mib(r["mp4_bytes"])
        dur = _dur_badge(r["duration_s"])
        url = f'{BASE}/media/social/{r["slug"]}' + (
            ".mp4" if r["mp4_src"] else ".webp"
        )
        url_p = f'<p class="sg-print-url">{esc(url)}</p>'
        if r["mp4_src"]:
            law = "social gate ✓ &lt; 3 MiB"
            poster = (
                f'<a class="sg-poster" href="media/social/{r["slug"]}.mp4" '
                f'aria-label="Play {esc(r["title"])} MP4 clip">'
                f'<img src="media/social/{r["slug"]}.webp" '
                f'alt="Poster frame: {esc(r["title"])}" width="1280" height="704" '
                f'loading="lazy" decoding="async"></a>'
            )
            play = (
                f'<a class="sg-play" href="media/social/{r["slug"]}.mp4">'
                f"▶ Play {dur} clip ({mib})</a>"
            )
            aria = (
                f"{r['title']}, {dur} social hook, {mib}, playable under the "
                "3 MiB social gate"
            )
        else:
            law = f"poster-only · {mib} &gt; 3 MiB gate"
            poster = (
                f'<span class="sg-poster sg-poster-static">'
                f'<img src="media/social/{r["slug"]}.webp" '
                f'alt="Poster frame: {esc(r["title"])}" width="1280" height="704" '
                f'loading="lazy" decoding="async"></span>'
            )
            play = ""
            aria = (
                f"{r['title']}, {dur} social hook, {mib}, poster-only above the "
                "3 MiB social gate"
            )
        cards.append(
            f'<li role="listitem"><article class="sg-card" id="{esc(r["slug"])}" '
            f'data-slug="{esc(r["slug"])}" data-playable="{'1' if r["mp4_src"] else "0"}" '
            f'data-mib="{mib.split()[0]}" data-duration="{r["duration_s"] or ""}" '
            f'tabindex="{tab}" aria-label="{esc(aria)}">'
            f"{poster}"
            f'<div class="sg-meta"><p class="sg-title">{esc(r["title"])}</p>'
            f'<p class="sg-badges"><span class="sg-badge sg-dur">{dur}</span>'
            f'<span class="sg-badge sg-size">{mib}</span>'
            f'<span class="sg-badge sg-law">{law}</span></p>'
            f"{play}{url_p}</div></article></li>"
        )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>H3 Social Hook Clip Gallery — AI Eval Portfolio</title>
<meta name="description" content="Zero-CDN responsive gallery of {n} rendered MiniMax-H3 social hook clips: {len(playable)} playable under the 3 MiB gate with duration/size badges, {poster_only} poster-only cards, roving tabindex keyboard grid. Strict SFW air-gap.">
<link rel="canonical" href="{BASE}/{PAGE}">
<meta property="og:title" content="H3 Social Hook Clip Gallery — AI Eval Portfolio">
<meta property="og:description" content="Zero-CDN responsive gallery of {n} rendered MiniMax-H3 social hook clips: {len(playable)} playable under the 3 MiB gate with duration/size badges, {poster_only} poster-only cards, roving tabindex keyboard grid. Strict SFW air-gap.">
<meta property="og:type" content="article">
<meta property="og:url" content="{BASE}/{PAGE}">
<meta property="og:image" content="{BASE}/media/social/{esc(playable[0]["slug"] if playable else renders[0]["slug"])}.webp">
<meta name="twitter:card" content="summary_large_image">
<script type="application/ld+json">{head_ld}</script>
<script type="application/ld+json">{graph_ld}</script>
<style>
:root {{ color-scheme: dark; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: #0b1120; color: #e2e8f0;
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }}
.sg-shell {{ max-width: 1100px; margin: 0 auto; padding: 24px 16px 48px; }}
.sg-skip {{ position: absolute; left: -9999px; top: 0; background: #1d4ed8;
  color: #fff; padding: 10px 14px; border-radius: 6px; z-index: 2; }}
.sg-skip:focus {{ left: 16px; }}
.sg-eyebrow {{ text-transform: uppercase; letter-spacing: .08em; font-size: .75rem;
  color: #7dd3fc; margin: 0 0 6px; }}
h1 {{ font-size: 1.6rem; margin: 0 0 10px; line-height: 1.25; }}
.sg-lede {{ color: #94a3b8; margin: 0 0 14px; max-width: 70ch; }}
.sg-badges {{ list-style: none; display: flex; flex-wrap: wrap; gap: 8px;
  padding: 0; margin: 0 0 18px; }}
.sg-badges li {{ background: #111c33; border: 1px solid #24365c; border-radius: 999px;
  padding: 6px 12px; font-size: .8rem; color: #cbd5e1; }}
.sg-kbd-hint {{ font-size: .8rem; color: #7c8db5; margin: 0 0 14px; }}
.sg-grid {{ list-style: none; display: grid; gap: 18px; padding: 0; margin: 0;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); }}
.sg-card {{ background: #0f1a30; border: 1px solid #24365c; border-radius: 12px;
  overflow: hidden; display: flex; flex-direction: column; }}
.sg-card:focus-visible {{ outline: 3px solid #38bdf8; outline-offset: 2px; }}
.sg-poster img {{ display: block; width: 100%; height: auto; aspect-ratio: 1280/704;
  object-fit: cover; background: #020617; }}
.sg-meta {{ padding: 12px 14px 14px; display: flex; flex-direction: column; gap: 8px; }}
.sg-title {{ font-size: .98rem; font-weight: 600; margin: 0; line-height: 1.3; }}
.sg-badges-card {{ display: flex; flex-wrap: wrap; gap: 6px; margin: 0; }}
.sg-badge {{ font-size: .72rem; border-radius: 999px; padding: 4px 9px;
  border: 1px solid #2c4270; color: #a5c0e8; background: #101d38; }}
.sg-dur {{ border-color: #1d4ed8; color: #93c5fd; }}
.sg-law {{ border-color: #14532d; color: #86efac; }}
.sg-card[data-playable="0"] .sg-law {{ border-color: #713f12; color: #fcd34d; }}
.sg-play {{ align-self: flex-start; display: inline-block; min-height: 44px;
  background: #1d4ed8; color: #fff; text-decoration: none; border-radius: 8px;
  padding: 10px 14px; font-size: .85rem; font-weight: 600; }}
.sg-play:hover, .sg-play:focus-visible {{ background: #2563eb; }}
.sg-print-url {{ display: none; }}
.sg-foot {{ margin-top: 28px; color: #64748b; font-size: .78rem; }}
@media (prefers-reduced-motion: reduce) {{ * {{ transition: none !important; }} }}
@media print {{
  @page {{ margin: 14mm; }}
  :root {{ color-scheme: light; }}
  * {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
  body {{ background: #fff; color: #111827; }}
  .sg-shell {{ max-width: none; padding: 0; }}
  .sg-skip, .sg-kbd-hint, .sg-play {{ display: none; }}
  .sg-eyebrow {{ color: #0369a1; }}
  .sg-lede {{ color: #374151; }}
  .sg-badges li {{ background: #fff; border-color: #d1d5db; color: #374151; }}
  .sg-grid {{ grid-template-columns: 1fr; gap: 14px; }}
  .sg-card {{ background: #fff; border: 1px solid #9ca3af;
    break-inside: avoid; page-break-inside: avoid; }}
  .sg-poster img {{ background: #fff; }}
  .sg-title {{ color: #111827; }}
  .sg-badge {{ background: #fff; border-color: #9ca3af; color: #374151; }}
  .sg-dur {{ border-color: #1d4ed8; color: #1e40af; }}
  .sg-law {{ border-color: #15803d; color: #166534; }}
  .sg-card[data-playable="0"] .sg-law {{ border-color: #a16207; color: #854d0e; }}
  .sg-print-url {{ display: block; margin: 0; font-size: .72rem;
    color: #374151; word-break: break-all; }}
  .sg-foot {{ color: #4b5563; }}
  .sg-foot a {{ color: #1d4ed8; }}
  .sg-foot a::after {{ content: " (" attr(href) ")"; }}
}}
</style>
</head>
<body>
<a class="sg-skip" href="#sg-main">Skip to gallery</a>
<main id="sg-main" class="sg-shell">
  <header>
    <p class="sg-eyebrow">Portfolio · MiniMax-H3 ref2v corridor · zero-CDN</p>
    <h1>H3 Social Hook Clip Gallery</h1>
    <p class="sg-lede">{n} rendered SFW social-hook clips from the H3 ref2v corridor
    lane (<code>l3-portfolio/h3-clips</code>). {len(playable)} are playable under the
    3.00 MiB social gate (the <code>_social</code> re-encode wins when present);
    {poster_only} ship poster-only until a sub-gate re-encode exists. Every badge
    (duration, MiB, gate verdict) is read from disk at build time — never from a
    manifest.</p>
    <ul class="sg-badges" aria-label="Grounded facts">
      <li><b id="sg-count-clips">{n}</b> rendered clips</li>
      <li><b id="sg-count-play">{len(playable)}</b> playable &lt; 3 MiB</li>
      <li><b id="sg-count-poster">{poster_only}</b> poster-only</li>
      <li>base + <code>minimax_h3_ref2v_turbo_4step</code> only</li>
    </ul>
    <p class="sg-kbd-hint" id="sg-kbd">Keyboard: <b>←/→/↑/↓</b> move between cards,
    <b>Home/End</b> jump to first/last, <b>Enter</b> plays the focused clip.</p>
  </header>
  <ul class="sg-grid" id="sg-grid" role="list" aria-label="H3 social hook clips">
{chr(10).join(cards)}
  </ul>
  <footer class="sg-foot">
    <p>Strict L3 SFW air-gap: abstract technology visuals only, zero off-policy
    references, zero credentials, zero LAN hostnames. Every asset is local — zero
    CDN, zero network calls. Generated by
    <code>scripts/build_h3_social_gallery.py</code>; sizes and durations read from
    disk at build time. <a href="h3-clip-showcase.html">H3 Clip Showcase</a> ·
    <a href="oss-tools-hub.html">OSS Tools Hub</a></p>
  </footer>
</main>
<script>
(function () {{
  "use strict";
  var grid = document.getElementById("sg-grid");
  if (!grid) return;
  var cards = grid.querySelectorAll(".sg-card");
  if (!cards.length) return;
  function setTab(i) {{
    for (var k = 0; k < cards.length; k++) {{
      cards[k].setAttribute("tabindex", k === i ? "0" : "-1");
    }}
  }}
  function focusCard(i) {{
    i = (i + cards.length) % cards.length;
    setTab(i);
    cards[i].focus();
  }}
  grid.addEventListener("keydown", function (ev) {{
    var idx = -1;
    for (var k = 0; k < cards.length; k++) {{
      if (cards[k] === document.activeElement) idx = k;
    }}
    if (idx < 0) return;
    var key = ev.key;
    if (key === "ArrowRight" || key === "ArrowDown") {{ focusCard(idx + 1); ev.preventDefault(); }}
    else if (key === "ArrowLeft" || key === "ArrowUp") {{ focusCard(idx - 1); ev.preventDefault(); }}
    else if (key === "Home") {{ focusCard(0); ev.preventDefault(); }}
    else if (key === "End") {{ focusCard(cards.length - 1); ev.preventDefault(); }}
    else if (key === "Enter" || key === " ") {{
      var play = cards[idx].querySelector(".sg-play");
      if (play) {{ play.click(); ev.preventDefault(); }}
    }}
  }});
  for (var c = 0; c < cards.length; c++) {{
    (function (el, i) {{
      el.addEventListener("focus", function () {{ setTab(i); }});
    }})(cards[c], c);
  }}
}})();
</script>
</body>
</html>
"""


def copy_assets(renders: List[Dict[str, Any]], check: bool) -> List[str]:
    MEDIA.mkdir(parents=True, exist_ok=True)
    problems: List[str] = []
    for r in renders:
        pairs = [(r["poster_src"], MEDIA / f"{r['slug']}.webp")]
        if r["mp4_src"]:
            pairs.append((r["mp4_src"], MEDIA / f"{r['slug']}.mp4"))
        for src, dst in pairs:
            if check:
                if not dst.is_file() or dst.stat().st_size != src.stat().st_size:
                    problems.append(f"{dst.name}: stale or missing (src {src.stat().st_size} B)")
                continue
            if not dst.is_file() or dst.stat().st_size != src.stat().st_size:
                shutil.copyfile(src, dst)
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="drift check, no writes")
    args = ap.parse_args()
    if not OUT_DIR.is_dir():
        print(f"FATAL: render lane missing: {OUT_DIR}", file=sys.stderr)
        return 1
    renders = discover()
    if not renders:
        print("FATAL: no <slug>.mp4 + <slug>_poster.webp pairs found", file=sys.stderr)
        return 1
    page = SITE / PAGE
    html_text = build_html(renders)
    problems = copy_assets(renders, args.check)
    if not args.check:
        page.write_text(html_text, encoding="utf-8")
    elif not page.is_file() or page.read_text(encoding="utf-8") != html_text:
        problems.append(f"{PAGE}: stale (rebuild required)")
    n_play = sum(1 for r in renders if r["mp4_src"])
    summary = {
        "renders": len(renders),
        "playable": n_play,
        "poster_only": len(renders) - n_play,
        "gate_mib": GATE_BYTES / 1048576,
        "check": args.check,
        "problems": problems,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if not problems else 2


if __name__ == "__main__":
    raise SystemExit(main())
