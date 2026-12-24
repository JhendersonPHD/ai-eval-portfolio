#!/usr/bin/env python3
"""Build the zero-CDN h3-video-eval seam-flicker & lip-sync phase explorer
card + hub island (sub4 wave 258).

Both artifacts are rendered from the REAL package detectors over the five
fixture clips whose series ``scripts/build_h3t_data.py`` already emits (clip
synthesis is NOT duplicated; the builder is loaded by unique importlib spec),
and are fully self-contained (inline CSS + data + JS, zero external asset
requests). ``--check`` re-runs and compares byte-for-byte with the committed
artifacts so the demo cannot drift from the tool.

Laws pinned here (derived from oss-tools/h3-video-eval core.py, fail-closed):

  S1  package truth: canonical-demo analyses to lag=2 frames (250 ms @ 8 fps),
      xcorr peak 0.61003579..., flicker/seam spike lists empty at sigma=3.0.
  S2  drift table: for canonical-demo and lag-zero, shifting the mouth-motion
      series by d frames (shifted[i] = m[i+d], zero-padded) and re-running the
      REAL core.best_lag(..., max_lag=4) reproduces the recorded
      (lag, score) for every d in -4..4. Removing the demo's 2-frame lag
      (d=+2) lands lag=0 at the same peak 0.6261 the lag-zero clip has.
  S3  tie law: equal xcorr peaks resolve to the smaller |k| (canon d=2 and
      d=3 share the peak 0.6261 and both resolve to lag 0).
  S4  clamp law: for every max_lag 0..12 the reported |lag| <= max_lag,
      scores has exactly 2*max_lag+1 candidates, and max_lag=0 forces lag 0.
  S5  sigma nesting + strict boundary: spike sets at sigma=6 are a subset of
      sigma=3, subset of sigma=1 (spikes are strictly > mu+sigma*sd over the
      series body; frame 0 excluded). Canonical mouth: [] at 3.0, exactly
      [5,8,12,16] at 1.0. Seam-jump mouth: [20,21] at 3.0.
  S6  silent-audio law: the seam-jump clip has zero audio energy, so every
      candidate scores 0 and best_lag reports (0, 0.0) at max_lag=12.
  S7  zero-CDN + air-gap contract: no <script src, no stylesheet link, no
      <img, no RFC1918 literals, no absolute /home paths in either artifact.

Sync-offset vocabulary and the xcorr sign convention follow the package's own
docstrings (positive k = mouth LAGS audio; see also
https://www.mathworks.com/help/matlab/ref/xcorr.html — the sign depends on
the definition, so the page states the package definition explicitly).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "site" / "h3-seam-lipsync-explorer.html"
HUB = ROOT / "site" / "oss-tools-hub.html"
PKG_SRC = ROOT.parent / "oss-tools" / "h3-video-eval" / "src"
sys.path.insert(0, str(PKG_SRC))
from h3_video_eval import core  # noqa: E402

BEGIN = "<!-- HSL-ISLAND:BEGIN -->"
END = "<!-- HSL-ISLAND:END -->"
# W390 rewrote the hub card line to carry hook:/walk: fields; anchor on the
# still-stable prefix so wiring stays idempotent across sibling edits.
FIELD_ANCHOR = ' {id:"h3-video-eval",featured:false,study:"",'
FIELD_LINE = '  seamlips:"h3-seam-lipsync-explorer.html",\n'
PUSH_ANCHOR = ("    if (tool.collapse) parts.push('<a href=\"' + tool.collapse "
               "+ '\">latent-collapse curve demo</a>');")
PUSH_LINE = ("    if (tool.seamlips) parts.push('<a href=\"' + tool.seamlips "
             "+ '\">seam &amp; lip-sync phase explorer</a>');")
DRIFT_CLIP_IDS = ("canonical-demo", "lag-zero")
DRIFT_SHIFTS = range(-4, 5)
DRIFT_MAX_LAG = 4


class LawError(RuntimeError):
    """A pinned law failed; the emitted card would lie about the tool."""


def _load_sibling():
    path = ROOT / "scripts" / "build_h3t_data.py"
    spec = importlib.util.spec_from_file_location("w258_h3t_builder", path)
    if spec is None or spec.loader is None:
        raise LawError("sibling_builder_missing")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def shift_series(vals, d):
    """shifted[i] = vals[i+d], zero-padded at both edges."""
    n = len(vals)
    return [vals[i + d] if 0 <= i + d < n else 0.0 for i in range(n)]


def spikes(series, sigma):
    """Mirror of core._outlier_spikes (frame 0 excluded from the stats)."""
    vals = list(series)
    if len(vals) < 3:
        return []
    body = vals[1:]
    mu = sum(body) / len(body)
    sd = math.sqrt(sum((v - mu) ** 2 for v in body) / len(body))
    if sd <= 0.0:
        return []
    return [i for i in range(1, len(vals)) if vals[i] > mu + sigma * sd]


def _close(a, b, eps=1e-9):
    return abs(a - b) <= eps




def best_lag_js_mirror(energy, motion, max_lag):
    """Port of the in-page bestLag(): bs seeded -inf so an all-negative score
    list still picks its least-negative k (core uses max over the full list);
    strict >, tie -> smaller |k|. Pinned against core.best_lag in build_model.
    """
    n = min(len(energy), len(motion))
    bk, bs = 0, float("-inf")
    scores = []
    for k in range(-max_lag, max_lag + 1):
        lo, hi = max(0, -k), min(n, n - k)
        if hi - lo < 2:
            s = 0.0
        else:
            ea, ma = energy[lo:hi], motion[lo + k:hi + k]
            me, mm = sum(ea) / len(ea), sum(ma) / len(ma)
            num = sum((a - me) * (b - mm) for a, b in zip(ea, ma))
            den = math.sqrt(sum((a - me) ** 2 for a in ea)
                            * sum((b - mm) ** 2 for b in ma))
            s = num / den if den > 0 else 0.0
        scores.append((k, s))
        if s > bs or (s == bs and abs(k) < abs(bk)):
            bk, bs = k, s
    return {"lag": bk, "score": bs, "scores": scores}


def build_model() -> dict:
    sib = _load_sibling()
    data = sib.build()
    clips = []
    for c in data["clips"]:
        clips.append({
            "id": c["id"], "label": c["label"], "fps": c["fps"],
            "n_frames": c["n_frames"], "mouth_box": c["mouth_box"],
            "energy": c["energy"], "motion": c["motion"],
            "diffs": c["diffs"], "mouth": c["mouth"],
            "package_defaults": c["package_defaults"],
        })
    by_id = {c["id"]: c for c in clips}

    # S1 package truth (real analyze, embedded via the sibling builder)
    canon = by_id["canonical-demo"]["package_defaults"]
    if (canon["lag_frames"] != 2 or not _close(canon["score"], 0.61003579383065)
            or canon["flicker"] or canon["seam"]):
        raise LawError("S1 canonical package defaults drifted: %r" % canon)

    # S2/S3 drift tables from the REAL core, not a hand-typed table
    drift = {}
    for cid in DRIFT_CLIP_IDS:
        c = by_id[cid]
        rows = []
        for d in DRIFT_SHIFTS:
            r = core.best_lag(c["energy"], shift_series(c["motion"], d),
                              DRIFT_MAX_LAG)
            rows.append({"d": d, "lag": r.lag_frames, "score": r.score})
        drift[cid] = rows
    dr = {r["d"]: r for r in drift["canonical-demo"]}
    if not (_close(dr[2]["score"], dr[3]["score"]) and dr[2]["lag"] == 0
            and dr[3]["lag"] == 0 and dr[0]["lag"] == 2 and dr[1]["lag"] == 1):
        raise LawError("S3 tie/phase law broken: %r" % [dr[0], dr[1], dr[2], dr[3]])

    # S4 clamp law over every candidate window
    for c in clips:
        for ml in range(0, 13):
            r = core.best_lag(c["energy"], c["motion"], ml)
            if abs(r.lag_frames) > ml or len(r.scores) != 2 * ml + 1:
                raise LawError("S4 clamp broken %s ml=%d" % (c["id"], ml))
            if ml == 0 and r.lag_frames != 0:
                raise LawError("S4 max_lag=0 law broken %s" % c["id"])
    # S5 sigma nesting + pinned spike sets
    for c in clips:
        for key in ("mouth", "diffs"):
            s1, s3, s6 = spikes(c[key], 1.0), spikes(c[key], 3.0), spikes(c[key], 6.0)
            if not (set(s6) <= set(s3) <= set(s1)):
                raise LawError("S5 nesting broken %s %s" % (c["id"], key))
    for c in clips:
        for key in ("mouth", "diffs"):
            for s in (0.5, 1.0, 2.5, 3.0, 4.5, 6.0):
                if spikes(c[key], s) != core._outlier_spikes(c[key], s):
                    raise LawError("spike mirror drifted %s %s @%s"
                                   % (c["id"], key, s))
        r = core.best_lag(c["energy"], c["motion"], 12)
        m = best_lag_js_mirror(c["energy"], c["motion"], 12)
        if (m["lag"], round(m["score"], 9)) != (r.lag_frames, round(r.score, 9)):
            raise LawError("best_lag mirror drifted %s" % c["id"])
    if spikes(canon_m := by_id["canonical-demo"]["mouth"], 1.0) != [5, 8, 12, 16]:
        raise LawError("S5 canonical mouth@1 drifted: %r" % canon_m)
    if spikes(by_id["seam-jump"]["mouth"], 3.0) != [20, 21]:
        raise LawError("S5 seam-jump mouth@3 drifted")

    # S6 silent audio: zero energy -> zero correlation everywhere
    sj = by_id["seam-jump"]
    if any(v != 0.0 for v in sj["energy"]):
        raise LawError("S6 seam-jump energy not silent")
    r = core.best_lag(sj["energy"], sj["motion"], 12)
    if r.score != 0.0 or r.lag_frames != 0:
        raise LawError("S6 silent-audio law broken: %r" % (r.lag_frames, r.score))

    return {
        "schema": "l3-portfolio/h3-seam-lipsync-explorer/1",
        "package": "l3-portfolio/oss-tools/h3-video-eval (stdlib-only MIT)",
        "source": "scripts/build_h3t_data.py series + REAL core.best_lag runs",
        "defaults": {"sigma": 3.0, "max_lag": 12, "shift": 0},
        "frame_ms": 125,
        "drift_max_lag": DRIFT_MAX_LAG,
        "clips": clips,
        "drift": drift,
        "laws": {
            "lag_sign": "positive lag = the mouth LAGS the audio (package "
                        "core.best_lag convention; the xcorr sign is "
                        "definition-dependent, see MathWorks xcorr docs).",
            "tie": "equal peak scores resolve to the smaller |lag|.",
            "clamp": "|lag| <= max_lag always; max_lag=0 forces lag 0.",
            "spike": "a frame is a seam/flicker spike when its series value "
                     "is STRICTLY above mean + sigma*std of the series body "
                     "(frame 0 is the 0.0 convention, excluded).",
            "silent": "zero audio energy -> every candidate scores 0 -> lag 0.",
            "grade": "display grade only (not a package verdict): 0 frames "
                     "in phase, 1 within tolerance, 2-3 noticeable drift, "
                     ">=4 severe.",
        },
        "provenance": [
            {"url": "https://arxiv.org/abs/2008.10010",
             "why": "SyncNet LSE-D/LSE-C: lip-sync offset is measured in "
                    "frames of AV shift over a cross-correlation window"},
            {"url": "https://arxiv.org/abs/2202.06198",
             "why": "data standardization for robust lip-sync evaluation"},
            {"url": "https://www.mathworks.com/help/matlab/ref/xcorr.html",
             "why": "xcorr lag sign is definition-dependent; the card states "
                    "the package definition explicitly"},
            {"url": "https://aiunderstanding.org/learn/temporal-consistency-and-flicker-in-ai-video",
             "why": "temporal flicker = frame-to-frame change outliers, the "
                    "same shape as the package seam/flicker detectors"},
        ],
    }


CSS = """
.h3sl-wrap{--bg:#0b1020;--fg:#dbe4ff;--mut:#8fa1c9;--ac:#7aa2ff;--ok:#39d98a;
 --warn:#f5c74d;--bad:#ff6b81;font:14px/1.45 system-ui,Segoe UI,Roboto,sans-serif;
 color:var(--fg);background:var(--bg);padding:14px;box-sizing:border-box}
.h3sl-wrap *{box-sizing:border-box}
.h3sl-h{margin:0 0 4px;font-size:17px}
.h3sl-sub{margin:0 0 10px;color:var(--mut);font-size:12.5px}
.h3sl-grid{display:grid;grid-template-columns:250px minmax(0,1fr);gap:12px}
.h3sl-ctl{background:#111a33;border:1px solid #26345c;border-radius:10px;padding:10px}
.h3sl-grp{margin:0 0 12px}
.h3sl-grp legend{font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:var(--mut);padding:0}
.h3sl-radios label,.h3sl-cliplabel{display:flex;align-items:center;gap:8px;min-height:44px;font-size:12.5px;cursor:pointer}
.h3sl-range{width:100%;height:44px;touch-action:pan-y;accent-color:var(--ac)}
.h3sl-range:focus,.h3sl-cliplabel input:focus{outline:2px solid #7dd3fc;outline-offset:2px}
.h3sl-out{background:#111a33;border:1px solid #26345c;border-radius:10px;padding:10px;min-width:0}
.h3sl-stats{list-style:none;display:flex;flex-wrap:wrap;gap:6px;margin:0 0 10px;padding:0}
.h3sl-stats li{background:#182448;border-radius:8px;padding:4px 8px;font-size:12px}
.h3sl-verdict{font-weight:700;border-radius:8px;padding:6px 10px;display:inline-block;font-size:13px}
.h3sl-ok{color:var(--ok)} .h3sl-warn{color:var(--warn)} .h3sl-bad{color:var(--bad)}
.h3sl-strip{display:flex;gap:2px;margin:10px 0;flex-wrap:wrap}
.h3sl-cell{width:14px;height:34px;background:#182448;border-radius:3px;position:relative;overflow:hidden}
.h3sl-cell .h3sl-bar{position:absolute;bottom:0;left:0;right:0;background:#33508f}
.h3sl-cell.h3sl-seam{outline:2px solid var(--bad)}
.h3sl-cell.h3sl-spk .h3sl-bar{background:var(--bad)}
.h3sl-cell .h3sl-num{position:absolute;top:0;left:1px;font-size:10px;line-height:1;color:var(--mut)}
.h3sl-curve{margin:8px 0 0}
.h3sl-row{display:flex;align-items:center;gap:6px;font-size:11px}
.h3sl-k{width:26px;color:var(--mut);text-align:right}
.h3sl-v{height:12px;border-radius:3px;background:var(--ac)}
.h3sl-vneg{background:#44598c}
.h3sl-win{box-shadow:0 0 0 2px var(--warn)}
.h3sl-drift{border-collapse:collapse;font-size:11.5px;margin-top:8px}
.h3sl-drift th,.h3sl-drift td{border:1px solid #26345c;padding:2px 7px;text-align:right}
.h3sl-drift th{color:var(--mut);font-weight:600}
.h3sl-here{background:#22335f}
.h3sl-prov{font-size:11px;color:var(--mut);margin-top:10px}
.h3sl-prov code{font-size:11px}
.h3sl-prov a{color:var(--ac)}
.h3sl-prov a:focus-visible{outline:2px solid #7dd3fc;outline-offset:2px}
@media (max-width:640px){.h3sl-grid{grid-template-columns:1fr}}
"""


def markup(model: dict, p: str, scheme_free: bool = False) -> str:
    # scheme_free: hub-island mode. The wave374 hub zero-CDN law forbids the
    # substring "http" anywhere in the hub body (except relative href="*.html"),
    # so provenance renders as visible scheme-free citations and the embedded
    # JSON carries descheme'd urls (the JS never reads them). Full clickable
    # anchor hrefs live on the standalone demo page instead.
    if scheme_free:
        model = {**model, "provenance": [
            {**u, "url": re.sub(r"^https?://", "", u["url"])}
            for u in model["provenance"]]}
    body = json.dumps(model, ensure_ascii=False).replace("</", "<\\/")
    rows = "".join(
        f'<tr data-{p}-drift="{d}"><td>{d:+d}</td><td>{r["lag"]:+d}</td>'
        f"<td>{r['score']:.4f}</td></tr>"
        for d, r in ((r["d"], r) for r in model["drift"]["canonical-demo"]))
    return f'''<div class="h3sl-wrap" id="{p}-h3sl-card" data-{p}-card="1">
<h3 class="h3sl-h">Seam flicker &amp; lip-sync phase explorer</h3>
<p class="h3sl-sub">Drag the mouth-motion timeline against the audio envelope and
watch <code>h3_video_eval.core.best_lag</code> re-solve the shift; the same series
feed the mouth-seam spike detector (strict <code>&gt; mean + sigma&middot;std</code>).</p>
<div class="h3sl-grid">
<div class="h3sl-ctl">
<div class="h3sl-grp"><legend>clip</legend>{"".join(
        f'<label class="h3sl-cliplabel"><input type="radio" name="{p}-h3sl-clip" value="{c["id"]}"'
        f'{" checked" if i == 0 else ""} data-{p}-clip="{c["id"]}"> {c["label"].split(":")[0]}</label>'
        for i, c in enumerate(model["clips"]))}</div>
<div class="h3sl-grp"><legend>mouth shift d (frames)</legend>
<input class="h3sl-range" type="range" min="-4" max="4" step="1" value="0" id="{p}-h3sl-shift"
 data-{p}-shift="0" aria-label="mouth motion shift in frames"></div>
<div class="h3sl-grp"><legend>xcorr window max_lag</legend>
<input class="h3sl-range" type="range" min="0" max="12" step="1" value="12" id="{p}-h3sl-maxlag"
 data-{p}-maxlag="12" aria-label="max lag search window"></div>
<div class="h3sl-grp"><legend>seam sigma</legend>
<input class="h3sl-range" type="range" min="0.5" max="6" step="0.5" value="3" id="{p}-h3sl-sigma"
 data-{p}-sigma="3" aria-label="seam spike sigma"></div>
<table class="h3sl-drift" aria-label="drift table for the canonical demo clip at max_lag 4">
<tr><th>d</th><th>lag</th><th>score</th></tr>{rows}</table>
</div>
<div class="h3sl-out">
<ul class="h3sl-stats">
<li data-{p}-lag>+2 f</li><li data-{p}-ms>250 ms</li><li data-{p}-score>0.6100</li>
<li data-{p}-spikes>0 seam spikes</li><li><span class="h3sl-verdict h3sl-warn"
 data-{p}-verdict>noticeable drift</span></li></ul>
<div class="h3sl-strip" data-{p}-strip aria-label="mouth-motion frame strip"></div>
<div class="h3sl-curve" data-{p}-curve aria-label="cross-correlation score per candidate lag"></div>
<p class="h3sl-prov">Package: <code>{model["package"]}</code> &middot; laws:
 lag sign &amp; tie-break per core.best_lag docstrings &middot;{" ".join(
    (f'<span class="h3sl-cite" title="cite, see the standalone explorer: '
     f'{u["url"]}"><b>{t}</b> {u["url"]}</span>' if scheme_free else
     f'<a href="{u["url"]}">{t}</a>') for u, t in zip(
        model["provenance"], ("SyncNet", "lip-sync data", "xcorr sign", "flicker")))}</p>
</div>
</div>
<script type="application/json" class="h3sl-data">{body}</script>
{JS.replace("__P__", p)}
</div>'''


JS = """
<script>
(function(){
  var root = document.getElementById("__P__-h3sl-card");
  var M = JSON.parse(root.querySelector(".h3sl-data").textContent);
  var st = {clip: M.clips[0].id, shift: 0, maxLag: M.defaults.max_lag, sigma: M.defaults.sigma};
  function el(t, c) { var n = document.createElement(t); if (c) n.className = c; return n; }
  function clamp(v, lo, hi) { return v < lo ? lo : (v > hi ? hi : v); }
  function shiftS(vals, d) {
    var n = vals.length;
    return vals.map(function(_, i) { var j = i + d; return (j >= 0 && j < n) ? vals[j] : 0; });
  }
  function spikes(series, sigma) {
    var n = series.length; if (n < 3) return [];
    var mu = 0, i; for (i = 1; i < n; i++) mu += series[i]; mu /= (n - 1);
    var acc = 0; for (i = 1; i < n; i++) acc += (series[i] - mu) * (series[i] - mu);
    var sd = Math.sqrt(acc / (n - 1)); if (sd <= 0) return [];
    var out = []; for (i = 1; i < n; i++) if (series[i] > mu + sigma * sd) out.push(i);
    return out;
  }
  function scoreAt(e, m, k) {
    var n = Math.min(e.length, m.length);
    var lo = Math.max(0, -k), hi = Math.min(n, n - k);
    if (hi - lo < 2) return 0;
    var ea = e.slice(lo, hi), ma = m.slice(lo + k, hi + k);
    var me = 0, mm = 0, i;
    for (i = 0; i < ea.length; i++) { me += ea[i]; mm += ma[i]; }
    me /= ea.length; mm /= ma.length;
    var num = 0, a2 = 0, b2 = 0;
    for (i = 0; i < ea.length; i++) {
      var a = ea[i] - me, b = ma[i] - mm; num += a * b; a2 += a * a; b2 += b * b;
    }
    var den = Math.sqrt(a2 * b2); return den > 0 ? num / den : 0;
  }
  function bestLag(e, m, ml) {
    var bk = 0, bs = -Infinity, sc = [];
    for (var k = -ml; k <= ml; k++) {
      var s = scoreAt(e, m, k); sc.push([k, s]);
      if (s > bs || (s === bs && Math.abs(k) < Math.abs(bk))) { bk = k; bs = s; }
    }
    return {lag: bk, score: bs, scores: sc};
  }
  function grade(absLag) {
    if (absLag === 0) return ["in phase", "h3sl-ok"];
    if (absLag === 1) return ["within tolerance", "h3sl-ok"];
    if (absLag <= 3) return ["noticeable drift", "h3sl-warn"];
    return ["severe", "h3sl-bad"];
  }
  function q(sel) { return root.querySelector("[data-__P__-" + sel + "]"); }
  function clip() { for (var i = 0; i < M.clips.length; i++) if (M.clips[i].id === st.clip) return M.clips[i]; return M.clips[0]; }
  function render() {
    var c = clip();
    var mS = shiftS(c.motion, st.shift);
    var mouthS = shiftS(c.mouth, st.shift);
    var r = bestLag(c.energy, mS, st.maxLag);
    var sp = spikes(mouthS, st.sigma);
    var lagMs = Math.round(r.lag / c.fps * 1000);
    q("lag").textContent = (r.lag >= 0 ? "+" : "") + r.lag + " f";
    q("ms").textContent = lagMs + " ms";
    q("score").textContent = r.score.toFixed(4);
    q("spikes").textContent = sp.length + " seam spike" + (sp.length === 1 ? "" : "s");
    var g = grade(Math.abs(r.lag));
    var v = q("verdict"); v.textContent = g[0]; v.className = "h3sl-verdict " + g[1];
    root.querySelector("[data-__P__-shift]").setAttribute("data-__P__-shift", String(st.shift));
    var strip = q("strip"); strip.textContent = "";
    var mx = Math.max.apply(null, c.mouth.concat([0.001]));
    for (var i = 0; i < c.n_frames; i++) {
      var cell = el("div", "h3sl-cell" + (sp.indexOf(i) >= 0 ? " h3sl-seam h3sl-spk" : ""));
      cell.setAttribute("data-__P__-frame", String(i));
      var bar = el("div", "h3sl-bar");
      bar.style.height = Math.round(clamp(mouthS[i] / mx, 0, 1) * 100) + "%";
      cell.appendChild(bar);
      var num = el("span", "h3sl-num"); num.textContent = String(i);
      cell.appendChild(num);
      strip.appendChild(cell);
    }
    var curve = q("curve"); curve.textContent = "";
    var smax = Math.max.apply(null, r.scores.map(function(t){ return Math.abs(t[1]); }).concat([0.001]));
    r.scores.forEach(function(t) {
      var row = el("div", "h3sl-row" + (t[0] === r.lag ? " h3sl-win" : ""));
      row.setAttribute("data-__P__-cand", String(t[0]));
      var k = el("span", "h3sl-k"); k.textContent = (t[0] >= 0 ? "+" : "") + t[0];
      var b = el("span", "h3sl-v" + (t[1] < 0 ? " h3sl-vneg" : ""));
      b.style.width = Math.round(Math.abs(t[1]) / smax * 100) + "%";
      var s = el("span", "h3sl-k"); s.textContent = t[1].toFixed(3);
      row.appendChild(k); row.appendChild(b); row.appendChild(s);
      curve.appendChild(row);
    });
    root.querySelectorAll("[data-__P__-here]").forEach(function (tr) {
      tr.classList.remove("h3sl-here"); tr.removeAttribute("data-__P__-here");
    });
    if (st.clip === "canonical-demo") {
      var tr = root.querySelector("[data-__P__-drift='" + st.shift + "']");
      if (tr) { tr.classList.add("h3sl-here"); tr.setAttribute("data-__P__-here", "1"); }
    }
  }
  root.querySelectorAll("input[name='__P__-h3sl-clip']").forEach(function(inp) {
    inp.addEventListener("change", function(){ st.clip = inp.value; render(); });
  });
  [["shift", function(v){ st.shift = clamp(Math.round(v), -4, 4); }],
   ["maxlag", function(v){ st.maxLag = clamp(Math.round(v), 0, 12); }],
   ["sigma", function(v){ st.sigma = clamp(v, 0.5, 6); }]].forEach(function(pair) {
    var inp = root.querySelector("[data-__P__-" + pair[0] + "]");
    inp.addEventListener("input", function(){ pair[1](parseFloat(inp.value)); render(); });
  });
  render();
})();
</script>
"""


def render_demo(model: dict) -> str:
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>h3-video-eval seam flicker &amp; lip-sync phase explorer</title>
<meta name="description" content="Interactive zero-CDN explorer for the h3-video-eval
mouth-seam spike detector and the lip-sync xcorr phase solve, rendered from the real
package detectors over the fixture clips.">
<style>{CSS}
a:focus-visible{{outline:2px solid #7dd3fc;outline-offset:2px}}
</style>
</head>
<body style="margin:0;background:#0b1020">
{markup(model, "d")}
<p style="max-width:980px;margin:0 auto;padding:0 18px 24px;color:#8fa1c9">Back to
<a style="color:#7aa2ff" href="oss-tools-hub.html">the OSS tools hub</a>.</p>
</body>
</html>
'''


def render_island(model: dict) -> str:
    return (f'{BEGIN}\n'
            '<!-- h3-video-eval seam-flicker & lip-sync phase explorer hub island '
            '(sub4 wave 258) — rendered by scripts/build_h3_seam_lipsync_card.py; '
            'inlined between HSL-ISLAND markers in site/oss-tools-hub.html -->\n'
            f'<style id="h3sl-card-css">{CSS}</style>\n'
            '<section id="h3-seam-lipsync" class="sl-island" '
            'aria-label="h3-video-eval seam flicker and lip-sync phase explorer">\n'
            f'{markup(model, "i", scheme_free=True)}\n'
            '<p class="h3sl-prov" style="max-width:980px"><a '
            'href="h3-seam-lipsync-explorer.html">standalone seam &amp; lip-sync '
            'phase explorer</a></p>\n'
            '</section>\n'
            f'{END}')


def wire_hub(text: str) -> str:
    """Idempotent: seamlips field on the h3-video-eval OSS card + renderer link."""
    assert FIELD_ANCHOR in text, "h3-video-eval OSS_TOOLS entry anchor missing"
    if FIELD_LINE not in text:
        text = text.replace(FIELD_ANCHOR, FIELD_ANCHOR + FIELD_LINE, 1)
    assert PUSH_ANCHOR in text, "renderer collapse anchor missing"
    if PUSH_LINE not in text:
        i = text.index(PUSH_ANCHOR) + len(PUSH_ANCHOR)
        text = text[:i] + "\n" + PUSH_LINE + text[i:]
    return text


def replace_island(text: str, island: str) -> str:
    if BEGIN in text and END in text:
        a = text.index(BEGIN)
        b = text.index(END) + len(END)
        return text[:a] + island + text[b:]
    marker = "<!-- JDT-ISLAND:END -->"
    assert marker in text, "JDT island end anchor missing"
    return text.replace(marker, marker + "\n" + island, 1)


ALLOWED_HOSTS = ("jonathonhendersonphd.com", "arxiv.org", "mathworks.com",
                 "aiunderstanding.org")


def sanitize_check(name: str, text: str) -> None:
    """Zero-CDN + air-gap contract for the demo / island segment: no external
    asset requests (<script src / stylesheet link / img), no /home paths, no
    RFC1918 literals; absolute URLs only the canonical domain and the
    provenance references (anchor hrefs, never fetched)."""
    for bad in ('<script src', '<link rel="stylesheet"', "<img", "/home/"):
        if bad in text:
            raise LawError(f"S7 {name} contains {bad!r}")
    if re.search(r"\b192\.168\.|\b10\.\d+\.\d+\.\d+|\b172\.(1[6-9]|2\d|3[01])\.", text):
        raise LawError(f"S7 {name} contains an RFC1918 literal")
    for url in re.findall(r"https?://[^\s\"'<>]+", text):
        host = re.sub(r"^https?://", "", url).split("/")[0]
        if not any(host == h or host.endswith("." + h) for h in ALLOWED_HOSTS):
            raise LawError(f"S7 {name} external URL {url!r}")




def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    model = build_model()
    demo = render_demo(model)
    island = render_island(model)
    hub = replace_island(wire_hub(HUB.read_text(encoding="utf-8")), island)
    sanitize_check("demo", demo)
    sanitize_check("island", island)
    if a.check:
        if not DEMO.is_file() or DEMO.read_text(encoding="utf-8") != demo:
            print("DRIFT: demo", file=sys.stderr)
            return 1
        if HUB.read_text(encoding="utf-8") != hub:
            print("DRIFT: hub", file=sys.stderr)
            return 1
        print(f"ok: h3-seam-lipsync-explorer.html ({len(demo.encode())} B) "
              f"+ oss-tools-hub.html island in sync "
              f"(canon lag={model['clips'][0]['package_defaults']['lag_frames']})")
        return 0
    DEMO.write_text(demo, encoding="utf-8")
    HUB.write_text(hub, encoding="utf-8")
    print(f"wrote demo {len(demo.encode())} B; island wired")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
