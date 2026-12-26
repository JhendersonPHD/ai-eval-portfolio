#!/usr/bin/env python3
"""Eight distinct motion-graphics templates (A1..A8) for the portfolio videos.

Replaces the single obsidian/amber/emerald/cyan stage with one template per
archetype of docs/PORTFOLIO-DIVERSE-H3-VIDEO-UPGRADE-2026-12-26.md section 2.
Each template owns its palette, typography, DOM/layout shell and motion
kernel (not just a recolour):

  A1 daylight lab      architectural cutaway, drawn callout lines, lateral pan
  A2 macro optics      silicon-die macro with rack focus + 15-degree orbit
  A3 terminal capture  typed harness output, scanlines, handheld micro-drift
  A4 split screen      slate | cream halves, red divider hard-wipe
  A5 Swiss typography  12-column rules, giant count-up numeral, grid-snap zoom
  A6 latent physics    fog shafts, vector field, particles, crane rise
  A7 studio B-roll     walnut desk, paper report, brass lens, focus sweep
  A8 kinetic benchmark black void, slamming bar wall, whip-pan, speed ramp

Every template exposes window.__renderAt(t) / window.seek(t) so Playwright
(or any deterministic frame grabber) can sample it. Pure stdlib at import;
Playwright is only imported by the optional --frame CLI. No network, no GPU.

CLI (offline):
  portfolio_archetype_templates.py --emit A5 --slug <slug> --out page.html
  portfolio_archetype_templates.py --frame A5 --slug <slug> --t 2.4 --png f.png
"""
from __future__ import annotations

import argparse
import html as _html
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import portfolio_archetype_registry as REG  # noqa: E402

STAGE_W, STAGE_H = 1280, 720
SITE_URL = "jonathonhendersonphd.com"
MONO = 'ui-monospace,SFMono-Regular,Menlo,"DejaVu Sans Mono",monospace'
SANS = 'system-ui,-apple-system,"Segoe UI","DejaVu Sans",Helvetica,Arial,sans-serif'
SERIF = 'Georgia,"DejaVu Serif","Times New Roman",serif'


def _e(text: object) -> str:
    """Escape text but keep authored <br> line breaks from hook specs."""
    return _html.escape(str(text), quote=True).replace("&lt;br&gt;", "<br>")


def _bars(sc: Dict[str, Any]) -> List[Tuple[str, int]]:
    out: List[Tuple[str, int]] = []
    for b in sc.get("bars", []) or []:
        if len(b) >= 4:  # hook shape: (label, count, pct, kind)
            out.append((str(b[0]), int(b[2])))
        else:
            out.append((str(b[0]), int(b[1])))
    return out


def adapt_scene(sc: Dict[str, Any], spec: Dict[str, Any]) -> Dict[str, Any]:
    """Normalise overview-video and hook scene shapes to one schema."""
    rows = [(str(a), str(b)) for a, b in (sc.get("rows") or [])]
    return {
        "kicker": str(sc.get("kicker", "")),
        "headline": str(sc.get("headline", "")),
        "body": str(sc.get("body", "")),
        "stat": str(sc.get("stat", "")),
        "stat_label": str(sc.get("stat_label", "")),
        "verdict": str(sc.get("verdict", "")),
        "rows": rows,
        "bars": _bars(sc),
    }


_NUM_RE = re.compile(r"^([^0-9]*)([0-9][0-9,]*\.?[0-9]*)(.*)$")


def _split_number(stat: str) -> Optional[Tuple[str, float, int, str]]:
    m = _NUM_RE.match(stat.strip())
    if not m:
        return None
    pre, num, suf = m.groups()
    raw = num.replace(",", "")
    try:
        val = float(raw)
    except ValueError:
        return None
    dec = len(raw.split(".")[1]) if "." in raw else 0
    return pre, val, dec, suf


def _lcg(seed: int):
    state = seed & 0x7FFFFFFF
    while True:
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        yield state / 0x7FFFFFFF


# ---------------------------------------------------------------------------
# shared JS: one clock, per-template motion kernel
# ---------------------------------------------------------------------------
_JS_PRELUDE = """
const TOTAL = %(total)s;
const scenes = Array.from(document.querySelectorAll('.scene'));
const prog = document.getElementById('progress');
const clamp01 = x => Math.max(0, Math.min(1, x));
const easeOut = x => 1 - Math.pow(1 - clamp01(x), 3);
const easeIO = x => { x = clamp01(x); return x < .5 ? 4*x*x*x : 1 - Math.pow(-2*x + 2, 3)/2; };
const lerp = (a, b, k) => a + (b - a) * k;
function renderAt(t){
  if (prog) prog.style.width = (clamp01(t / TOTAL) * 100).toFixed(2) + '%%';
  scenes.forEach((sc, i) => {
    const s = parseFloat(sc.dataset.start), d = parseFloat(sc.dataset.dur);
    const local = t - s;
    const last = i === scenes.length - 1;
    const on = (local >= 0 && local < d) || (last && local >= 0 && local <= d);
    sc.style.display = on ? '' : 'none';
    if (on) motion(sc, i, local, d, t);
  });
}
window.__renderAt = renderAt; window.seek = renderAt;
renderAt(%(poster_t)s);
if (typeof window.__hfDisableAuto === 'undefined') {
  const t0 = performance.now();
  (function tick(now){ renderAt(((now - t0) / 1000) %% TOTAL); requestAnimationFrame(tick); })(t0);
}
"""


def _page(arch: str, css: str, body: str, motion_js: str, total: float,
          poster_t: float, fonts_note: str = "") -> str:
    a = REG.ARCHETYPES[arch]
    js = (motion_js + _JS_PRELUDE % {"total": repr(float(total)), "poster_t": repr(float(poster_t))})
    return (
        "<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">\n"
        f"<meta name=\"archetype\" content=\"{arch}\">"
        f"<meta name=\"palette-id\" content=\"{a['palette_id']}\">\n<style>\n"
        "*{box-sizing:border-box;margin:0;padding:0}\n"
        f"html,body{{width:{STAGE_W}px;height:{STAGE_H}px;overflow:hidden}}\n"
        f"#stage{{position:relative;width:{STAGE_W}px;height:{STAGE_H}px;overflow:hidden}}\n"
        ".scene{position:absolute;inset:0;overflow:hidden}\n"
        f"{css}\n</style></head><body>\n"
        f"<div id=\"stage\" class=\"arch-{arch.lower()}\" data-archetype=\"{arch}\" "
        f"data-palette-id=\"{a['palette_id']}\" data-composition-id=\"main\" "
        f"data-width=\"{STAGE_W}\" data-height=\"{STAGE_H}\" data-duration=\"{total}\">\n"
        f"{body}\n<div id=\"progress\"></div>\n</div>\n<script>\n{js}</script>\n</body></html>"
    )


def _scene_open(i: int, start: float, dur: float, cls: str = "") -> str:
    return (f'<section class="scene {cls}" id="scene-{i}" data-start="{start}" '
            f'data-dur="{dur}">')


# ---------------------------------------------------------------------------
# A1  Daylight architectural lab
# ---------------------------------------------------------------------------
def _a1(spec: Dict[str, Any], scenes: List[Dict[str, Any]], total: float, seed: int) -> str:
    p = REG.ARCHETYPES["A1"]["palette"]
    n = len(scenes)
    dur = total / n
    css = f"""
html,body,#stage{{background:{p['bg']};color:{p['primary']};font-family:{SANS}}}
.arch-a1 .room{{position:absolute;left:-160px;top:0;width:1600px;height:720px}}
.arch-a1 .scene{{background:linear-gradient(180deg,#fbf9f3 0%,{p['bg']} 62%,#e8e2d6 100%)}}
.arch-a1 .eyebrow{{position:absolute;left:56px;top:34px;font-family:{MONO};font-size:13px;
  letter-spacing:.14em;text-transform:uppercase;color:#6a6f76}}
.arch-a1 .kick{{position:absolute;left:56px;top:96px;font-family:{MONO};font-size:15px;
  letter-spacing:.12em;color:{p['accent']};font-weight:700}}
.arch-a1 h1{{position:absolute;left:56px;top:128px;width:600px;font-family:{SERIF};
  font-size:46px;line-height:1.12;font-weight:700;color:{p['primary']}}}
.arch-a1 .body{{position:absolute;left:56px;top:390px;width:560px;font-size:19px;line-height:1.5;color:#3d444d}}
.arch-a1 .plaque{{position:absolute;right:56px;top:96px;width:400px;background:#fffdf8;
  border-top:6px solid {p['accent']};box-shadow:0 18px 40px -22px rgba(29,35,43,.5);
  padding:26px 28px;text-align:right}}
.arch-a1 .stat{{font-family:{SERIF};font-size:64px;font-weight:700;line-height:1;color:{p['primary']}}}
.arch-a1 .slab{{font-size:15px;color:#555c65;margin-top:10px;line-height:1.35}}
.arch-a1 .callouts{{position:absolute;right:56px;top:360px;width:400px}}
.arch-a1 .co{{display:flex;justify-content:space-between;align-items:baseline;border-bottom:1px solid #b9b3a6;
  padding:8px 0;font-size:15px}}
.arch-a1 .co b{{font-family:{MONO};color:{p['accent']}}}
.arch-a1 svg.cut{{position:absolute;left:0;top:0}}
.arch-a1 .ftr{{position:absolute;left:56px;right:56px;bottom:24px;display:flex;justify-content:space-between;
  font-family:{MONO};font-size:12px;color:#7a7f86;border-top:1px solid #c9c3b6;padding-top:10px}}
#progress{{position:absolute;left:0;bottom:0;height:5px;width:0;background:{p['accent']};z-index:9}}
"""
    parts: List[str] = []
    for i, sc in enumerate(scenes):
        lines = ""
        for k, (label, pct) in enumerate(sc["bars"]):
            lines += (f'<path class="drawl" data-k="{k}" d="M{820 + k * 12} {470 + k * 44} '
                      f'L{1010 + k * 40} {470 + k * 44}" stroke="{p["accent"]}" stroke-width="2" fill="none"/>')
        co = "".join(f'<div class="co"><span>{_e(l)}</span><b>{v}%</b></div>' for l, v in sc["bars"])
        parts.append(
            _scene_open(i, round(i * dur, 4), round(dur, 4))
            + f"""
<div class="room"><svg class="cut" width="1600" height="720" viewBox="0 0 1600 720">
 <rect x="0" y="560" width="1600" height="160" fill="#d9d1c2"/>
 <line x1="0" y1="560" x2="1600" y2="560" stroke="#8d8576" stroke-width="2"/>
 <rect x="720" y="120" width="340" height="300" fill="#fffef9" stroke="#8d8576" stroke-width="3"/>
 <line x1="890" y1="120" x2="890" y2="420" stroke="#8d8576" stroke-width="2"/>
 <line x1="720" y1="270" x2="1060" y2="270" stroke="#8d8576" stroke-width="2"/>
 <rect x="1160" y="430" width="260" height="130" fill="#efe9dc" stroke="#8d8576" stroke-width="2"/>
 <rect x="1190" y="380" width="200" height="50" fill="#e4dccb" stroke="#8d8576" stroke-width="2"/>
 <rect x="40" y="470" width="300" height="90" fill="#efe9dc" stroke="#8d8576" stroke-width="2"/>
 <g stroke="#8d8576" stroke-width="1">{''.join(f'<line x1="{x}" y1="552" x2="{x}" y2="568"/>' for x in range(0, 1600, 80))}</g>
 {lines}
</svg></div>
<div class="eyebrow">{_e(spec['eyebrow'])}</div>
<div class="kick">{_e(sc['kicker'])}</div>
<h1>{_e(sc['headline'])}</h1><p class="body">{_e(sc['body'])}</p>
<div class="plaque"><div class="stat">{_e(sc['stat'])}</div><div class="slab">{_e(sc['stat_label'])}</div></div>
<div class="callouts">{co}</div>
<div class="ftr"><span>{_e(spec['title'])}</span><span>{SITE_URL}</span></div>
</section>"""
        )
    motion = """
function motion(sc, i, local, d, t){
  const fi = easeOut(local / .45), fo = local > d - .4 ? clamp01((d - local) / .4) : 1;
  sc.style.opacity = Math.min(fi, fo).toFixed(3);
  const room = sc.querySelector('.room');
  room.style.transform = 'translateX(' + (-local / d * 150).toFixed(1) + 'px)';
  const pl = sc.querySelector('.plaque');
  pl.style.transform = 'translateX(' + ((1 - easeOut((local - .2) / .7)) * 60).toFixed(1) + 'px)';
  sc.querySelectorAll('.drawl').forEach((p, k) => {
    const L = p.getTotalLength(); p.style.strokeDasharray = L;
    p.style.strokeDashoffset = (L * (1 - easeOut((local - .5 - k * .25) / .9))).toFixed(1);
  });
}
"""
    return _page("A1", css, "\n".join(parts), motion, total, 2.4)


# ---------------------------------------------------------------------------
# A2  Macro hardware / GPU optics
# ---------------------------------------------------------------------------
def _a2(spec: Dict[str, Any], scenes: List[Dict[str, Any]], total: float, seed: int) -> str:
    p = REG.ARCHETYPES["A2"]["palette"]
    n = len(scenes)
    dur = total / n
    rnd = _lcg(seed)
    bokeh = "".join(
        f'<i class="bk" style="left:{int(next(rnd) * 1180)}px;top:{int(next(rnd) * 640)}px;'
        f'width:{40 + int(next(rnd) * 110)}px;height:{40 + int(next(rnd) * 110)}px"></i>'
        for _ in range(9))
    css = f"""
html,body,#stage{{background:{p['bg']};color:#d9dde1;font-family:{SANS}}}
.arch-a2 .scene{{background:radial-gradient(900px 620px at 32% 48%,#1d2328 0%,{p['bg']} 70%)}}
.arch-a2 .die{{position:absolute;left:-120px;top:-60px;width:880px;height:880px;border-radius:50%;
  background:repeating-linear-gradient(0deg,rgba(143,154,163,.18) 0 2px,transparent 2px 26px),
  repeating-linear-gradient(90deg,rgba(143,154,163,.18) 0 2px,transparent 2px 26px),
  radial-gradient(circle,#232a30 0%,#14181b 70%);border:3px solid rgba(143,154,163,.35);
  box-shadow:inset 0 0 160px rgba(0,0,0,.85),0 0 0 14px rgba(143,154,163,.05)}}
.arch-a2 .core{{position:absolute;left:290px;top:230px;width:220px;height:200px;border:3px solid {p['accent']};
  background:linear-gradient(135deg,rgba(197,107,58,.45),rgba(197,107,58,.08));
  box-shadow:0 0 60px rgba(197,107,58,.55)}}
.arch-a2 .pipe{{position:absolute;left:560px;height:14px;border-radius:7px;
  background:linear-gradient(180deg,#e0a27c 0%,{p['accent']} 45%,#6e3a1c 100%)}}
.arch-a2 .bk{{position:absolute;border-radius:50%;background:radial-gradient(circle,rgba(197,107,58,.28),rgba(197,107,58,0) 70%)}}
.arch-a2 .flare{{position:absolute;left:0;top:300px;width:1280px;height:3px;
  background:linear-gradient(90deg,transparent,rgba(143,154,163,.7),transparent);opacity:.5}}
.arch-a2 .txt{{position:absolute;right:56px;bottom:52px;width:520px;text-align:right}}
.arch-a2 .kick{{font-family:{MONO};font-size:13px;letter-spacing:.2em;color:{p['accent']};text-transform:uppercase}}
.arch-a2 h1{{font-size:38px;line-height:1.1;font-weight:600;margin:10px 0 12px;color:#eef1f3}}
.arch-a2 .body{{font-size:16px;line-height:1.5;color:{p['primary']}}}
.arch-a2 .stat{{position:absolute;right:56px;top:44px;font-family:{MONO};font-size:72px;font-weight:700;
  color:{p['accent']};text-align:right;line-height:1}}
.arch-a2 .slab{{position:absolute;right:56px;top:128px;width:420px;text-align:right;font-size:14px;color:{p['primary']}}}
.arch-a2 .pipes{{position:absolute;left:0;top:0}}
.arch-a2 .eyebrow{{position:absolute;left:44px;top:30px;font-family:{MONO};font-size:12px;letter-spacing:.16em;
  text-transform:uppercase;color:#6d777f}}
#progress{{position:absolute;left:0;bottom:0;height:4px;width:0;background:{p['accent']};z-index:9}}
"""
    parts = []
    for i, sc in enumerate(scenes):
        pipes = "".join(
            f'<i class="pipe" style="top:{250 + k * 46}px;width:{140 + pct * 4}px"></i>'
            for k, (_, pct) in enumerate(sc["bars"]))
        parts.append(
            _scene_open(i, round(i * dur, 4), round(dur, 4))
            + f"""
{bokeh}<div class="die"><div class="core"></div></div><div class="pipes">{pipes}</div><div class="flare"></div>
<div class="eyebrow">{_e(spec['eyebrow'])}</div>
<div class="stat">{_e(sc['stat'])}</div><div class="slab">{_e(sc['stat_label'])}</div>
<div class="txt"><div class="kick">{_e(sc['kicker'])}</div><h1>{_e(sc['headline'])}</h1>
<p class="body">{_e(sc['body'])}</p></div></section>"""
        )
    motion = """
function motion(sc, i, local, d, t){
  const fi = easeOut(local / .5), fo = local > d - .4 ? clamp01((d - local) / .4) : 1;
  sc.style.opacity = Math.min(fi, fo).toFixed(3);
  const die = sc.querySelector('.die');
  const orbit = Math.min(15, local / d * 15);
  die.style.transform = 'rotate(' + orbit.toFixed(2) + 'deg) scale(' + (1 + local / d * .06).toFixed(4) + ')';
  const focus = easeOut(local / 1.6);
  die.style.filter = 'blur(' + ((1 - focus) * 12).toFixed(2) + 'px)';
  const txt = sc.querySelector('.txt');
  txt.style.filter = 'blur(' + (focus < 1 ? (1 - focus) * 6 : 0).toFixed(2) + 'px)';
  sc.querySelectorAll('.bk').forEach((b, k) => { b.style.transform = 'translate(' + (local * (8 + k * 3)).toFixed(1) + 'px,' + (Math.sin(local + k) * 12).toFixed(1) + 'px)'; });
  sc.querySelectorAll('.pipe').forEach((p, k) => { p.style.opacity = easeOut((local - .6 - k * .2) / .6).toFixed(3); });
}
"""
    return _page("A2", css, "\n".join(parts), motion, total, 2.4)


# ---------------------------------------------------------------------------
# A3  Live terminal / eval-harness capture
# ---------------------------------------------------------------------------
def _a3(spec: Dict[str, Any], scenes: List[Dict[str, Any]], total: float, seed: int) -> str:
    p = REG.ARCHETYPES["A3"]["palette"]
    n = len(scenes)
    dur = total / n
    css = f"""
html,body,#stage{{background:{p['bg']};color:{p['primary']};font-family:{MONO}}}
.arch-a3 .scene{{background:radial-gradient(1000px 560px at 50% 45%,#12201a 0%,{p['bg']} 70%)}}
.arch-a3 .win{{position:absolute;left:60px;top:46px;width:1160px;height:628px;border:1px solid rgba(125,242,164,.35);
  background:rgba(8,14,12,.92);box-shadow:0 0 70px rgba(125,242,164,.12),inset 0 0 90px rgba(0,0,0,.7);padding:0}}
.arch-a3 .bar{{height:30px;border-bottom:1px solid rgba(125,242,164,.25);display:flex;align-items:center;
  padding:0 14px;font-size:12px;color:#5fb783;letter-spacing:.08em}}
.arch-a3 .bar i{{width:10px;height:10px;border-radius:50%;background:#2a3a32;margin-right:8px;display:inline-block}}
.arch-a3 .pane{{padding:22px 30px;font-size:19px;line-height:1.5;white-space:pre-wrap}}
.arch-a3 .tl{{display:block;min-height:1.5em}}
.arch-a3 .cmd{{color:{p['primary']}}} .arch-a3 .hd{{color:#d6ffe4;font-size:28px;font-weight:700;line-height:1.25}}
.arch-a3 .out{{color:#9fd8b4;font-size:17px}} .arch-a3 .pass{{color:{p['primary']}}} .arch-a3 .fail{{color:{p['accent']}}}
.arch-a3 .st{{color:#d6ffe4;font-size:40px;font-weight:700}}
.arch-a3 .cur{{display:inline-block;width:11px;height:20px;background:{p['primary']};vertical-align:-3px;margin-left:2px}}
.arch-a3 .scan{{position:absolute;inset:0;background:repeating-linear-gradient(0deg,rgba(0,0,0,.28) 0 1px,transparent 1px 3px);
  pointer-events:none;z-index:5}}
.arch-a3 .vig{{position:absolute;inset:0;box-shadow:inset 0 0 200px rgba(0,0,0,.75);pointer-events:none;z-index:6}}
#progress{{position:absolute;left:0;bottom:0;height:4px;width:0;background:{p['primary']};z-index:9}}
"""
    parts = []
    for i, sc in enumerate(scenes):
        bar_lines = []
        if sc["bars"]:
            lo = min(v for _, v in sc["bars"])
        for label, pct in sc["bars"]:
            filled = max(0, min(20, round(pct / 5)))
            verdict = "FAIL" if (pct < 50 and pct == lo) else "PASS"
            cls = "fail" if verdict == "FAIL" else "pass"
            bar_lines.append((cls, f"[{'#' * filled}{'.' * (20 - filled)}] {pct:>3}%  {verdict}  {label}"))
        rows = [("out", f"  {a:<14} {b}") for a, b in sc["rows"]]
        lines: List[Tuple[str, str]] = [
            ("cmd", f"$ run-harness --case \"{sc['kicker'].lower()}\""),
            ("hd", f"> {sc['headline']}"),
            ("out", f"  {sc['body']}"),
        ] + bar_lines + rows + [
            ("st", f"  {sc['stat']}"),
            ("out", f"  {sc['stat_label']}"),
        ]
        if sc["verdict"]:
            lines.append(("pass", f"  => {sc['verdict']}"))
        body_lines = "".join(
            f'<span class="tl {cls}" data-full="{_e(txt)}"></span>' for cls, txt in lines)
        parts.append(
            _scene_open(i, round(i * dur, 4), round(dur, 4))
            + f"""
<div class="win"><div class="bar"><i></i><i></i><i></i>{_e(spec['title'])} · harness · {i + 1}/{n}</div>
<div class="pane">{body_lines}<span class="cur"></span></div></div>
<div class="scan"></div><div class="vig"></div></section>"""
        )
    motion = """
const _tl = new Map();
function motion(sc, i, local, d, t){
  sc.style.opacity = Math.min(1, local / .2).toFixed(3);
  if (!_tl.has(i)) _tl.set(i, Array.from(sc.querySelectorAll('.tl')));
  const lines = _tl.get(i);
  const total = lines.reduce((a, l) => a + l.dataset.full.length + 6, 0);
  const cps = Math.max(60, total / (d * .62));
  let cursor = 0, written = 0;
  lines.forEach(l => {
    const full = l.dataset.full;
    const n = Math.max(0, Math.min(full.length, Math.floor((local - .2) * cps - written)));
    l.textContent = full.slice(0, n);
    if (n < full.length) { cursor = Math.max(cursor, 1); }
    written += full.length + 6;
  });
  sc.querySelector('.cur').style.opacity = (Math.floor(t * 2.2) %% 2 === 0 || local < d * .7) ? 1 : 0;
  const win = sc.querySelector('.win');
  win.style.transform = 'translate(' + (Math.sin(t * 1.7) * 1.6).toFixed(2) + 'px,' + (Math.cos(t * 2.3) * 1.2).toFixed(2) + 'px)';
}
""".replace("%%", "%")
    return _page("A3", css, "\n".join(parts), motion, total, 6.0)


# ---------------------------------------------------------------------------
# A4  Split-screen failure-vs-fix
# ---------------------------------------------------------------------------
def _a4(spec: Dict[str, Any], scenes: List[Dict[str, Any]], total: float, seed: int) -> str:
    p = REG.ARCHETYPES["A4"]["palette"]
    n = len(scenes)
    dur = total / n
    css = f"""
html,body,#stage{{background:{p['bg']};font-family:{SANS}}}
.arch-a4 .L,.arch-a4 .R{{position:absolute;top:0;bottom:0;width:1280px}}
.arch-a4 .L{{left:0;background:linear-gradient(180deg,#222d3b,{p['bg']});color:#d6dde6}}
.arch-a4 .R{{left:0;background:linear-gradient(180deg,#fbf6ea,{p['primary']});color:#2b241b;clip-path:inset(0 0 0 100%)}}
.arch-a4 .half{{position:absolute;top:0;width:640px;height:720px;padding:46px 52px}}
.arch-a4 .hl{{left:0}} .arch-a4 .hr{{left:640px}}
.arch-a4 .tag{{display:inline-block;font-family:{MONO};font-size:14px;font-weight:700;letter-spacing:.16em;
  padding:6px 12px;border:2px solid currentColor;margin-bottom:22px}}
.arch-a4 .L .tag{{color:#ff8a78}} .arch-a4 .R .tag{{color:#2f8a4f}}
.arch-a4 h1{{font-size:44px;line-height:1.1;font-weight:800;margin-bottom:18px;letter-spacing:-.02em}}
.arch-a4 .body{{font-size:19px;line-height:1.5;opacity:.88}}
.arch-a4 .stat{{font-family:{MONO};font-size:78px;font-weight:800;line-height:1;margin:6px 0 8px}}
.arch-a4 .slab{{font-size:16px;margin-bottom:22px;opacity:.85}}
.arch-a4 .br{{display:grid;grid-template-columns:150px 1fr 48px;gap:10px;align-items:center;margin:9px 0;font-size:14px;
  font-family:{MONO}}}
.arch-a4 .tr{{height:12px;background:rgba(43,36,27,.13)}} .arch-a4 .tr i{{display:block;height:100%;width:0;background:#2f8a4f}}
.arch-a4 .div{{position:absolute;top:0;bottom:0;width:8px;margin-left:-4px;background:{p['accent']};
  box-shadow:0 0 28px rgba(226,61,40,.7);z-index:4}}
.arch-a4 .cursor{{position:absolute;left:0;width:2px;height:720px;background:rgba(255,255,255,.35);z-index:3}}
.arch-a4 .eb{{position:absolute;left:52px;bottom:26px;font-family:{MONO};font-size:12px;letter-spacing:.14em;
  color:rgba(180,190,205,.8);z-index:5;text-transform:uppercase}}
#progress{{position:absolute;left:0;bottom:0;height:5px;width:0;background:{p['accent']};z-index:9}}
"""
    parts = []
    for i, sc in enumerate(scenes):
        bars = "".join(
            f'<div class="br"><span>{_e(l)}</span><span class="tr"><i data-pct="{v}"></i></span><span>{v}%</span></div>'
            for l, v in sc["bars"])
        parts.append(
            _scene_open(i, round(i * dur, 4), round(dur, 4))
            + f"""
<div class="L"><div class="half hl"><span class="tag">BEFORE · {_e(sc['kicker'])}</span>
<h1>{_e(sc['headline'])}</h1><p class="body">{_e(sc['body'])}</p></div></div>
<div class="R"><div class="half hr"><span class="tag">AFTER · MEASURED</span>
<div class="stat">{_e(sc['stat'])}</div><div class="slab">{_e(sc['stat_label'])}</div>{bars}</div></div>
<div class="div"></div><div class="cursor"></div>
<div class="eb">{_e(spec['eyebrow'])} · {SITE_URL}</div></section>"""
        )
    motion = """
function motion(sc, i, local, d, t){
  const last = i === scenes.length - 1;
  sc.style.opacity = Math.min(1, local / .12).toFixed(3);
  // hard stepped wipe: divider snaps from the right edge to centre, then (last scene) merges left
  let x = 1280;
  const w = clamp01((local - .3) / .5);
  x = Math.round(lerp(1280, 640, Math.round(easeOut(w) * 6) / 6));
  if (last && local > d - 1.0) x = Math.round(lerp(640, 0, Math.round(clamp01((local - (d - 1.0)) / .5) * 5) / 5));
  sc.querySelector('.div').style.left = x + 'px';
  sc.querySelector('.R').style.clipPath = 'inset(0 0 0 ' + x + 'px)';
  sc.querySelector('.cursor').style.left = (80 + (local / d) * 480).toFixed(1) + 'px';
  sc.querySelectorAll('.tr i').forEach(f => { f.style.width = (parseFloat(f.dataset.pct) * easeOut((local - .9) / 1.0)).toFixed(2) + '%'; });
}
"""
    return _page("A4", css, "\n".join(parts), motion, total, 2.4)


# ---------------------------------------------------------------------------
# A5  Clean Swiss typographic motion (pure motion graphics)
# ---------------------------------------------------------------------------
def _a5(spec: Dict[str, Any], scenes: List[Dict[str, Any]], total: float, seed: int) -> str:
    p = REG.ARCHETYPES["A5"]["palette"]
    n = len(scenes)
    dur = total / n
    cols = "".join(f'<i style="left:{64 + k * 96}px"></i>' for k in range(13))
    css = f"""
html,body,#stage{{background:{p['bg']};color:{p['primary']};font-family:Helvetica,Arial,"DejaVu Sans",sans-serif}}
.arch-a5 .scene{{background:{p['bg']}}}
.arch-a5 .grid i{{position:absolute;top:0;bottom:0;width:1px;background:rgba(17,17,17,.1)}}
.arch-a5 .diag{{position:absolute;left:-200px;top:300px;width:1900px;height:28px;background:{p['accent']};
  transform:rotate(-24deg);transform-origin:left center}}
.arch-a5 .num{{position:absolute;left:64px;top:22px;font-size:236px;font-weight:800;letter-spacing:-.06em;line-height:1;
  color:{p['primary']}}}
.arch-a5 .slab{{position:absolute;left:68px;top:268px;width:420px;font-size:17px;font-weight:700;letter-spacing:.02em}}
.arch-a5 .kick{{position:absolute;right:64px;top:36px;font-size:14px;font-weight:700;letter-spacing:.14em;
  text-transform:uppercase;color:{p['accent']};text-align:right;width:380px}}
.arch-a5 h1{{position:absolute;left:64px;bottom:64px;width:700px;font-size:44px;line-height:1.05;font-weight:800;
  letter-spacing:-.03em;color:{p['primary']}}}
.arch-a5 .body{{position:absolute;right:64px;bottom:64px;width:400px;font-size:15px;line-height:1.5;color:#3a3a3a}}
.arch-a5 .bars{{position:absolute;right:64px;top:110px;width:400px}}
.arch-a5 .bb{{display:grid;grid-template-columns:150px 1fr 44px;gap:10px;align-items:center;margin:10px 0;font-size:13px;font-weight:700}}
.arch-a5 .tr{{height:4px;background:rgba(17,17,17,.14)}} .arch-a5 .tr i{{display:block;height:100%;width:0;background:{p['primary']}}}
.arch-a5 .ftr{{position:absolute;left:64px;right:64px;bottom:22px;display:flex;justify-content:space-between;font-size:11px;
  letter-spacing:.14em;text-transform:uppercase;color:#6a6a6a;border-top:2px solid {p['primary']};padding-top:8px}}
#progress{{position:absolute;left:0;top:0;height:6px;width:0;background:{p['accent']};z-index:9}}
"""
    parts = []
    for i, sc in enumerate(scenes):
        split = _split_number(sc["stat"])
        if split:
            pre, val, dec, suf = split
            num_html = (f'<span class="cu" data-pre="{_e(pre)}" data-val="{val}" data-dec="{dec}" '
                        f'data-suf="{_e(suf)}">{_e(sc["stat"])}</span>')
        else:
            num_html = f'<span class="cu" data-static="1">{_e(sc["stat"])}</span>'
        bars = "".join(
            f'<div class="bb"><span>{_e(l)}</span><span class="tr"><i data-pct="{v}"></i></span><span>{v}%</span></div>'
            for l, v in sc["bars"])
        size = 236 if len(sc["stat"]) <= 6 else (150 if len(sc["stat"]) <= 10 else 92)
        parts.append(
            _scene_open(i, round(i * dur, 4), round(dur, 4))
            + f"""
<div class="grid">{cols}</div><div class="diag"></div>
<div class="num" style="font-size:{size}px">{num_html}</div><div class="slab">{_e(sc['stat_label'])}</div>
<div class="kick">{_e(sc['kicker'])}</div><div class="bars">{bars}</div>
<h1>{_e(sc['headline'])}</h1><p class="body">{_e(sc['body'])}</p>
<div class="ftr"><span>{_e(spec['title'])}</span><span>{i + 1:02d} / {n:02d}</span><span>{SITE_URL}</span></div></section>"""
        )
    motion = """
function motion(sc, i, local, d, t){
  const fi = Math.min(1, local / .12), fo = local > d - .25 ? clamp01((d - local) / .25) : 1;
  sc.style.opacity = Math.min(fi, fo).toFixed(3);
  // grid-snapped zoom: scale quantised to 4 discrete steps, never smooth
  const step = Math.min(4, Math.floor(local / .15));
  const sc_ = 1.06 - (step / 4) * .06;
  sc.style.transform = 'scale(' + sc_.toFixed(3) + ')';
  sc.querySelector('.diag').style.transform = 'rotate(-24deg) translateX(' + ((1 - easeOut(local / .9)) * -900).toFixed(0) + 'px)';
  const cu = sc.querySelector('.cu');
  if (!cu.dataset.static) {
    const v = parseFloat(cu.dataset.val), dec = parseInt(cu.dataset.dec, 10);
    const cur = v * easeOut((local - .1) / 1.2);
    cu.textContent = cu.dataset.pre + cur.toLocaleString('en-US', {minimumFractionDigits: dec, maximumFractionDigits: dec}) + cu.dataset.suf;
  }
  sc.querySelectorAll('.tr i').forEach(f => { f.style.width = (parseFloat(f.dataset.pct) * easeOut((local - .5) / 1.0)).toFixed(2) + '%'; });
}
"""
    return _page("A5", css, "\n".join(parts), motion, total, 2.4)


# ---------------------------------------------------------------------------
# A6  Volumetric latent-space physics
# ---------------------------------------------------------------------------
def _a6(spec: Dict[str, Any], scenes: List[Dict[str, Any]], total: float, seed: int) -> str:
    p = REG.ARCHETYPES["A6"]["palette"]
    n = len(scenes)
    dur = total / n
    rnd = _lcg(seed)
    dots = "".join(
        f'<i class="pt" data-v="{0.4 + next(rnd) * 1.6:.3f}" style="left:{int(next(rnd) * 1260)}px;'
        f'top:{int(next(rnd) * 700)}px;width:{2 + int(next(rnd) * 4)}px;height:{2 + int(next(rnd) * 4)}px"></i>'
        for _ in range(46))
    field = "".join(
        f'<line class="vf" data-k="{r * 9 + c}" x1="{80 + c * 130}" y1="{70 + r * 120}" x2="{80 + c * 130 + 26}" y2="{70 + r * 120}" '
        f'stroke="{p["primary"]}" stroke-opacity=".5" stroke-width="2"/>'
        for r in range(6) for c in range(9))
    css = f"""
html,body,#stage{{background:{p['bg']};color:{p['accent']};font-family:"Avenir Next",{SANS}}}
.arch-a6 .scene{{background:radial-gradient(1100px 700px at 70% 30%,#1a1f4a 0%,{p['bg']} 65%)}}
.arch-a6 .fog{{position:absolute;left:-300px;top:-200px;width:1900px;height:1200px;
  background:conic-gradient(from 200deg at 62% 18%,rgba(124,92,255,.0),rgba(124,92,255,.34) 8%,rgba(124,92,255,0) 16%,
  rgba(232,236,255,.12) 30%,rgba(124,92,255,0) 40%,rgba(124,92,255,.22) 60%,rgba(124,92,255,0) 72%);filter:blur(18px)}}
.arch-a6 .curtain{{position:absolute;top:0;width:240px;height:720px;
  background:linear-gradient(90deg,transparent,rgba(232,236,255,.12),transparent)}}
.arch-a6 .sphere{{position:absolute;width:150px;height:150px;border-radius:50%;
  background:radial-gradient(circle at 35% 30%,#f3f5ff,{p['primary']} 55%,#2a1b82 100%);box-shadow:0 0 90px rgba(124,92,255,.8)}}
.arch-a6 .pt{{position:absolute;border-radius:50%;background:{p['accent']};box-shadow:0 0 10px {p['accent']}}}
.arch-a6 svg{{position:absolute;left:0;top:0}}
.arch-a6 .eyebrow{{position:absolute;left:56px;top:34px;font-size:12px;letter-spacing:.3em;text-transform:uppercase;color:#8a8fd0}}
.arch-a6 .kick{{position:absolute;left:56px;top:150px;font-size:14px;letter-spacing:.24em;color:{p['primary']};text-transform:uppercase}}
.arch-a6 h1{{position:absolute;left:56px;top:182px;width:640px;font-size:50px;line-height:1.1;font-weight:300;letter-spacing:-.01em;color:{p['accent']}}}
.arch-a6 .body{{position:absolute;left:56px;top:430px;width:560px;font-size:18px;line-height:1.55;color:#b6bbe6}}
.arch-a6 .stat{{position:absolute;right:64px;top:70px;font-size:76px;font-weight:200;text-align:right;color:{p['accent']};
  text-shadow:0 0 40px rgba(124,92,255,.9)}}
.arch-a6 .slab{{position:absolute;right:64px;top:166px;width:380px;text-align:right;font-size:14px;color:#9aa0dd}}
.arch-a6 .cols{{position:absolute;right:64px;bottom:70px;display:flex;gap:18px;align-items:flex-end;height:230px}}
.arch-a6 .col{{width:62px;height:230px;position:relative;border:1px solid rgba(124,92,255,.5);
  background:rgba(124,92,255,.08);border-radius:10px 10px 4px 4px}}
.arch-a6 .col i{{position:absolute;left:0;right:0;bottom:0;border-radius:inherit;height:0;
  background:linear-gradient(180deg,#a893ff,{p['primary']});box-shadow:0 0 22px rgba(124,92,255,.8)}}
.arch-a6 .col span{{position:absolute;left:-10px;right:-10px;bottom:-26px;text-align:center;font-size:11px;color:#9aa0dd}}
#progress{{position:absolute;left:0;bottom:0;height:3px;width:0;background:linear-gradient(90deg,{p['primary']},{p['accent']});z-index:9}}
"""
    parts = []
    for i, sc in enumerate(scenes):
        cols = "".join(
            f'<div class="col"><i data-pct="{v}"></i><span>{_e(l[:12])}</span></div>' for l, v in sc["bars"])
        parts.append(
            _scene_open(i, round(i * dur, 4), round(dur, 4))
            + f"""
<div class="fog"></div><svg width="1280" height="720">{field}</svg>{dots}
<div class="curtain"></div><div class="sphere"></div>
<div class="eyebrow">{_e(spec['eyebrow'])}</div><div class="kick">{_e(sc['kicker'])}</div>
<h1>{_e(sc['headline'])}</h1><p class="body">{_e(sc['body'])}</p>
<div class="stat">{_e(sc['stat'])}</div><div class="slab">{_e(sc['stat_label'])}</div><div class="cols">{cols}</div></section>"""
        )
    motion = """
function motion(sc, i, local, d, t){
  const fi = easeOut(local / .8), fo = local > d - .6 ? clamp01((d - local) / .6) : 1;
  sc.style.opacity = Math.min(fi, fo).toFixed(3);
  // crane rise: the whole fog volume drifts up slowly while rotating
  sc.querySelector('.fog').style.transform = 'translateY(' + (-local * 14).toFixed(1) + 'px) rotate(' + (local * .8).toFixed(2) + 'deg)';
  sc.querySelector('.curtain').style.left = (-240 + (local / d) * 1600).toFixed(1) + 'px';
  const sp = sc.querySelector('.sphere');
  const sx = 760 + Math.sin(local * .9) * 190, sy = 360 + Math.cos(local * 1.3) * 90;
  sp.style.left = sx.toFixed(1) + 'px'; sp.style.top = sy.toFixed(1) + 'px';
  sp.style.opacity = (1 - Math.max(0, 1 - Math.abs(sx - (-240 + (local / d) * 1600 + 120)) / 150) * .75).toFixed(2);
  sc.querySelectorAll('.pt').forEach(pt => {
    const v = parseFloat(pt.dataset.v);
    pt.style.transform = 'translate(' + (Math.sin(local * v + v * 9) * 26).toFixed(1) + 'px,' + (-local * 18 * v).toFixed(1) + 'px)';
  });
  sc.querySelectorAll('.vf').forEach(l => {
    const k = parseInt(l.dataset.k, 10), ang = Math.sin(local * .8 + k * .45) * 60 + k * 9;
    const cx = parseFloat(l.getAttribute('x1')), cy = parseFloat(l.getAttribute('y1'));
    l.setAttribute('transform', 'rotate(' + ang.toFixed(1) + ' ' + cx + ' ' + cy + ')');
  });
  sc.querySelectorAll('.col i').forEach(f => { f.style.height = (parseFloat(f.dataset.pct) * easeOut((local - .6) / 1.2)).toFixed(2) + '%'; });
}
"""
    return _page("A6", css, "\n".join(parts), motion, total, 2.4)


# ---------------------------------------------------------------------------
# A7  Documentary studio B-roll
# ---------------------------------------------------------------------------
def _a7(spec: Dict[str, Any], scenes: List[Dict[str, Any]], total: float, seed: int) -> str:
    p = REG.ARCHETYPES["A7"]["palette"]
    n = len(scenes)
    dur = total / n
    css = f"""
html,body,#stage{{background:{p['bg']};color:#2e2419;font-family:{SERIF}}}
.arch-a7 .scene{{background:linear-gradient(180deg,#e3ded6 0%,{p['bg']} 58%,#cfc9bf 100%)}}
.arch-a7 .world{{position:absolute;inset:-40px;transform-origin:50% 60%}}
.arch-a7 .desk{{position:absolute;left:0;right:0;bottom:0;height:300px;
  background:repeating-linear-gradient(90deg,rgba(0,0,0,.06) 0 2px,transparent 2px 9px),
  linear-gradient(180deg,#7b563a,{p['primary']} 55%,#4a3321);border-top:5px solid #8a6446;
  box-shadow:0 -22px 50px rgba(0,0,0,.28)}}
.arch-a7 .paper{{position:absolute;left:150px;top:112px;width:620px;height:480px;background:#f4efe4;
  transform:rotate(-1.4deg);box-shadow:0 26px 60px -22px rgba(30,18,6,.65);padding:44px 52px}}
.arch-a7 .paper .eb{{font-family:{MONO};font-size:11px;letter-spacing:.18em;text-transform:uppercase;color:#8a7a62}}
.arch-a7 .paper .kick{{font-family:{MONO};font-size:13px;letter-spacing:.12em;color:{p['accent']};margin:16px 0 10px;font-weight:700}}
.arch-a7 .paper h1{{font-size:36px;line-height:1.15;font-weight:700;color:#2a2016;margin-bottom:16px}}
.arch-a7 .paper .body{{font-size:16px;line-height:1.55;color:#4a3d2d}}
.arch-a7 .lens{{position:absolute;right:150px;top:150px;width:330px;height:330px;border-radius:50%;
  border:16px solid {p['accent']};background:radial-gradient(circle at 35% 30%,rgba(255,255,255,.65),rgba(244,239,228,.88) 60%);
  box-shadow:0 22px 50px -14px rgba(30,18,6,.6),inset 0 0 40px rgba(176,141,87,.5);display:flex;flex-direction:column;
  justify-content:center;align-items:center;text-align:center;padding:30px}}
.arch-a7 .lens .stat{{font-family:{SERIF};font-size:54px;font-weight:700;color:#2a2016;line-height:1}}
.arch-a7 .lens .slab{{font-size:13px;color:#5a4a36;margin-top:10px;line-height:1.3}}
.arch-a7 .handle{{position:absolute;right:104px;top:440px;width:200px;height:26px;background:linear-gradient(180deg,#d0ab6c,{p['accent']},#7a5f35);
  transform:rotate(-38deg);border-radius:13px}}
.arch-a7 .book{{position:absolute;left:760px;top:470px;width:250px;height:150px;background:#2a1d12;transform:rotate(5deg);
  box-shadow:0 18px 34px -14px rgba(0,0,0,.7);border-left:12px solid #1a120a}}
.arch-a7 .book b{{position:absolute;left:24px;right:24px;font-family:{MONO};font-size:11px;color:{p['accent']}}}
.arch-a7 .ftr{{position:absolute;left:56px;bottom:20px;font-family:{MONO};font-size:12px;color:#e8dcc9;opacity:.85}}
#progress{{position:absolute;left:0;bottom:0;height:5px;width:0;background:{p['accent']};z-index:9}}
"""
    parts = []
    for i, sc in enumerate(scenes):
        notes = "".join(f'<b style="top:{18 + k * 28}px">{_e(l)} {v}%</b>' for k, (l, v) in enumerate(sc["bars"][:4]))
        parts.append(
            _scene_open(i, round(i * dur, 4), round(dur, 4))
            + f"""
<div class="world"><div class="desk"></div>
<div class="paper fx"><div class="eb">{_e(spec['eyebrow'])}</div><div class="kick">{_e(sc['kicker'])}</div>
<h1>{_e(sc['headline'])}</h1><p class="body">{_e(sc['body'])}</p></div>
<div class="book fx">{notes}</div>
<div class="handle"></div><div class="lens fx"><div class="stat">{_e(sc['stat'])}</div><div class="slab">{_e(sc['stat_label'])}</div></div></div>
<div class="ftr">{_e(spec['title'])} · {SITE_URL}</div></section>"""
        )
    motion = """
function motion(sc, i, local, d, t){
  const fi = easeOut(local / .7), fo = local > d - .5 ? clamp01((d - local) / .5) : 1;
  sc.style.opacity = Math.min(fi, fo).toFixed(3);
  const w = sc.querySelector('.world');
  const push = 1 + (local / d) * .05;
  w.style.transform = 'translate(' + (Math.sin(t * 1.1) * 5).toFixed(2) + 'px,' + (Math.cos(t * 1.7) * 3).toFixed(2) + 'px) rotate(' + (Math.sin(t * .8) * .4).toFixed(3) + 'deg) scale(' + push.toFixed(4) + ')';
  // focus sweep: paper, lens, notebook take turns being sharp
  const fx = sc.querySelectorAll('.fx'), phase = Math.min(2, Math.floor(local / d * 3));
  const order = [0, 2, 1];  // paper, lens, book
  fx.forEach((el, k) => { el.style.filter = 'blur(' + (order[phase] === k ? 0 : 3.2) + 'px)'; });
}
"""
    return _page("A7", css, "\n".join(parts), motion, total, 2.4)


# ---------------------------------------------------------------------------
# A8  High-contrast kinetic benchmarks
# ---------------------------------------------------------------------------
def _a8(spec: Dict[str, Any], scenes: List[Dict[str, Any]], total: float, seed: int) -> str:
    p = REG.ARCHETYPES["A8"]["palette"]
    n = len(scenes)
    dur = total / n
    css = f"""
html,body,#stage{{background:{p['bg']};color:#fff;font-family:Impact,"Arial Black","DejaVu Sans",sans-serif}}
.arch-a8 .scene{{background:{p['bg']}}}
.arch-a8 .flash{{position:absolute;inset:0;background:#fff;opacity:0;z-index:7}}
.arch-a8 .hd{{position:absolute;left:48px;right:48px;top:28px}}
.arch-a8 .kick{{font-family:{MONO};font-size:14px;letter-spacing:.22em;color:{p['accent']}}}
.arch-a8 h1{{font-size:62px;line-height:.98;text-transform:uppercase;letter-spacing:-.01em;color:{p['primary']};
  font-weight:900;margin-top:8px;max-width:1100px}}
.arch-a8 .wall{{position:absolute;left:48px;right:48px;bottom:70px;height:340px;display:flex;gap:26px;align-items:flex-end;
  border-bottom:4px solid {p['accent']}}}
.arch-a8 .c{{flex:1;position:relative;height:340px;display:flex;align-items:flex-end}}
.arch-a8 .c i{{display:block;width:100%;height:0;background:{p['primary']};box-shadow:0 0 0 3px {p['bg']},0 0 30px rgba(255,230,0,.35)}}
.arch-a8 .c.win i{{background:{p['accent']}}}
.arch-a8 .c em{{position:absolute;left:0;right:0;top:-46px;text-align:center;font-style:normal;font-size:38px;color:#fff}}
.arch-a8 .c u{{position:absolute;left:0;right:0;bottom:-34px;text-align:center;text-decoration:none;font-family:{MONO};font-size:13px;
  color:{p['accent']};letter-spacing:.06em}}
.arch-a8 .big{{position:absolute;right:48px;top:150px;text-align:right}}
.arch-a8 .big b{{font-size:84px;color:{p['accent']};font-weight:900;line-height:1}}
.arch-a8 .big span{{display:block;font-family:{MONO};font-size:14px;color:#cfd8dc;max-width:360px;margin-left:auto;margin-top:6px;line-height:1.3}}
.arch-a8 .ft{{position:absolute;left:48px;bottom:16px;font-family:{MONO};font-size:12px;color:#7a8a90}}
#progress{{position:absolute;left:0;top:0;height:6px;width:0;background:{p['accent']};z-index:9}}
"""
    parts = []
    for i, sc in enumerate(scenes):
        bars = sc["bars"] or [("score", 100)]
        top = max(v for _, v in bars)
        cols = "".join(
            f'<div class="c {"win" if v == top else ""}"><em data-v="{v}">0</em><i data-pct="{v}"></i><u>{_e(l[:16])}</u></div>'
            for l, v in bars)
        parts.append(
            _scene_open(i, round(i * dur, 4), round(dur, 4))
            + f"""
<div class="hd"><div class="kick">{_e(sc['kicker'])}</div><h1>{_e(sc['headline'])}</h1></div>
<div class="big"><b>{_e(sc['stat'])}</b><span>{_e(sc['stat_label'])}</span></div>
<div class="wall">{cols}</div><div class="ft">{_e(spec['title'])} · {SITE_URL}</div><div class="flash"></div></section>"""
        )
    motion = """
function motion(sc, i, local, d, t){
  // whip-pan in/out with motion blur
  let x = 0, blur = 0;
  if (local < .28) { const k = 1 - easeOut(local / .28); x = k * 1280; blur = k * 16; }
  else if (local > d - .28) { const k = easeOut((local - (d - .28)) / .28); x = -k * 1280; blur = k * 16; }
  sc.style.transform = 'translateX(' + x.toFixed(1) + 'px)'; sc.style.filter = blur ? 'blur(' + blur.toFixed(1) + 'px)' : 'none';
  sc.style.opacity = 1;
  // speed ramp: fast, hold, then slam
  const rt = local < .6 ? local * .5 : .3 + (local - .6) * 1.7;
  const g = easeOut((rt - .15) / .9);
  sc.querySelectorAll('.c i').forEach(f => { f.style.height = (parseFloat(f.dataset.pct) * g).toFixed(2) + '%'; });
  sc.querySelectorAll('.c em').forEach(e => { e.textContent = Math.round(parseFloat(e.dataset.v) * g) + '%'; });
  const win = sc.querySelector('.c.win i');
  if (win && g > .98) win.style.background = (Math.floor(t * 8) % 2 === 0) ? '@@A@@' : '@@B@@';
  const fl = sc.querySelector('.flash'); fl.style.opacity = (local > .3 && local < .38) ? .55 : 0;
}
""".replace("@@A@@", p["accent"]).replace("@@B@@", p["primary"])
    return _page("A8", css, "\n".join(parts), motion, total, 2.4)


_BUILDERS = {"A1": _a1, "A2": _a2, "A3": _a3, "A4": _a4, "A5": _a5, "A6": _a6, "A7": _a7, "A8": _a8}
TEMPLATES: Dict[str, Any] = dict(_BUILDERS)


def build_archetype_html(spec: Dict[str, Any], archetype: str, total_s: float = 30.0,
                         seed: int = 0) -> str:
    """Render one spec (overview video or hook) with the archetype's template."""
    if archetype not in _BUILDERS:
        raise ValueError(f"unknown archetype {archetype!r}; expected one of {sorted(_BUILDERS)}")
    scenes = [adapt_scene(sc, spec) for sc in spec["scenes"]]
    if not scenes:
        raise ValueError("spec has no scenes")
    out = _BUILDERS[archetype](spec, scenes, float(total_s), int(seed))
    return out


def template_fingerprint(archetype: str, spec: Dict[str, Any]) -> Dict[str, Any]:
    """Structural facts used by tests to prove templates diverge."""
    html = build_archetype_html(spec, archetype, 30.0, 1)
    classes = set(re.findall(r'class="([^"]+)"', html))
    flat = {c for group in classes for c in group.split()}
    return {
        "classes": sorted(flat),
        "bg": REG.ARCHETYPES[archetype]["palette"]["bg"],
        "has_bg": REG.ARCHETYPES[archetype]["palette"]["bg"] in html,
        "length": len(html),
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Offline archetype template emitter / frame sampler.")
    ap.add_argument("--emit", metavar="A1..A8")
    ap.add_argument("--frame", metavar="A1..A8")
    ap.add_argument("--slug", default="hero-project-overview-30s")
    ap.add_argument("--t", type=float, default=2.4)
    ap.add_argument("--out", default="")
    ap.add_argument("--png", default="")
    args = ap.parse_args(argv)
    arch = args.emit or args.frame
    if not arch:
        ap.error("pass --emit or --frame")
    import generate_project_overview_videos as gen  # local import keeps module import light
    spec = next((v for v in gen.VIDEOS_SPEC if v["slug"] == args.slug), None)
    if spec is None:
        print(f"unknown slug {args.slug!r}", file=sys.stderr)
        return 2
    html = build_archetype_html(spec, arch, 30.0, 1)
    if args.emit:
        Path(args.out or f"{args.slug}-{arch}.html").write_text(html, encoding="utf-8")
        return 0
    from playwright.sync_api import sync_playwright
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        page_file = Path(tmp) / "t.html"
        page_file.write_text(html, encoding="utf-8")
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": STAGE_W, "height": STAGE_H})
            page.add_init_script("window.__hfDisableAuto = true;")
            page.goto(page_file.as_uri(), wait_until="load")
            page.evaluate(f"window.__renderAt({args.t})")
            page.screenshot(path=args.png or f"{arch}.png")
            browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
