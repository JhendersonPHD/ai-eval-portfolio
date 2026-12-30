#!/usr/bin/env python3
"""Playwright visual & contrast QA harness for the portfolio site.

Drives headless Chromium over ``site/index.html`` plus every
``site/case-studies/*.html`` at a desktop (1440x900) and a mobile
(390x844) viewport and reports, per page and viewport:

* ``page_overflow``   - ``documentElement.scrollWidth > clientWidth``
  (the page itself scrolls sideways: a real defect).
* ``uncontained``     - elements extending past the viewport with NO
  ``overflow-x: auto|scroll|hidden|clip`` ancestor (real clipping
  defect).  Elements inside a scroll container are listed as
  ``scrollable`` INFORMATION: a horizontally scrollable figure is a
  layout choice, not a defect.
* ``contrast``        - text nodes whose effective foreground/background
  ratio is below the WCAG 2.1 AA threshold (4.5 normal, 3.0 large).
  Backgrounds resolve through ``linear-gradient``/``radial-gradient``
  stops (worst stop wins) and then through ancestor background colours;
  a button whose text is dark-on-gradient is therefore NOT a false
  positive.
* ``media``           - images/videos that fail to decode AFTER forcing
  every ``loading="lazy"`` image to eager.  Lazy images that are simply
  off-screen at load time are NOT defects; this harness forces them and
  then measures ``naturalWidth``.  A video ``error 3`` on an engine with
  NO H.264 decoder (Playwright's bundled Chromium ships without the
  proprietary codec — playwright#7942) is recorded as a
  ``media_advisories`` INFORMATION entry, never a defect.
  W393: the DEFAULT engine auto-resolves to a codec-capable vendor
  Chromium (snap/system build) when one exists on the host, so the
  committed audit decodes H.264 for real; ``--browser-executable``
  still forces a specific engine; ``report["engine"]`` records
  requested/resolved/reason.
* ``console_errors`` / ``request_failures`` - browser console errors,
  uncaught page errors and failed subresource requests.  ``net::ERR_ABORTED``
  on a media URL is NOT a failure: a forced ``load()`` leaves mp4 range
  fetches pending when the cell closes (W381: 19 bundled / 16 system).

CLI::

    python3 tools/visual_qa_playwright.py --out runs/visual-qa-playwright
    python3 tools/visual_qa_playwright.py --check runs/visual-qa-playwright/results.json
    python3 tools/visual_qa_playwright.py --out DIR --shots-dir DIR --json

Exit codes: ``0`` clean (or ``--check`` match), ``1`` defects found (or
``--check`` mismatch), ``2`` usage/environment error.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SITE = REPO / "site"

VIEWPORTS = {"desktop": (1440, 900), "mobile": (390, 844)}

# Media range fetches still pending at cell close arrive as
# net::ERR_ABORTED — normal for forced video load(), never a defect.
MEDIA_EXTS = (".mp4", ".webm", ".mov", ".m4v", ".webp", ".png", ".jpg",
              ".jpeg", ".svg")


def _media_abort(req) -> bool:
    """True for an ERR_ABORTED whose URL is a media extension."""
    return (str(req.failure) == "net::ERR_ABORTED"
            and req.url.lower().endswith(MEDIA_EXTS))

# Executed in the page.  Returns raw measurements only; classification
# (defect vs information) happens in Python so the law is testable.
PROBE_JS = r"""
() => {
  const vw = document.documentElement.clientWidth;
  const out = {vw: vw, docW: document.documentElement.scrollWidth,
               elements: [], text: [], unresolved: [], media: []};

  // An <svg> root clips its own descendants to the viewBox by spec; that
  // is viewport geometry, not a layout defect, so it never counts as a
  // clipping ancestor.  Keep walking to the nearest HTML scroll context.
  const overflowCtx = el => {
    let n = el.parentElement;
    while (n) {
      if (n.tagName.toLowerCase() !== 'svg') {
        const o = getComputedStyle(n).overflowX;
        if (o === 'auto' || o === 'scroll' || o === 'hidden' || o === 'clip')
          return {mode: o, sel: n.tagName + '.' + String(n.className || '').slice(0, 40)};
      }
      n = n.parentElement;
    }
    return null;
  };

  for (const el of document.querySelectorAll('body *')) {
    const r = el.getBoundingClientRect();
    if (!r.width && !r.height) continue;
    if (r.right <= vw + 1) continue;
    const ctx = overflowCtx(el);
    out.elements.push({
      tag: el.tagName,
      cls: String(el.className && el.className.baseVal !== undefined
                  ? el.className.baseVal : el.className || '').slice(0, 50),
      right: Math.round(r.right),
      ctx: ctx ? ctx.mode : 'none',
      ctxSel: ctx ? ctx.sel : ''
    });
  }

  const chan = s => (s.match(/[\d.]+/g) || []).map(Number);
  const lum = c => {
    const s = c.slice(0, 3).map(v => {
      v /= 255;
      return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * s[0] + 0.7152 * s[1] + 0.0722 * s[2];
  };
  const ratio = (a, b) => {
    const L1 = lum(a), L2 = lum(b);
    return (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05);
  };
  // Source-over compositing of a possibly translucent colour onto an
  // opaque backdrop, the way the browser paints it.
  const over = (fg, bg) => {
    const a = fg.length > 3 ? fg[3] : 1;
    if (a >= 1) return fg.slice(0, 3);
    return [0, 1, 2].map(i => Math.round(fg[i] * a + bg[i] * (1 - a)));
  };
  const solidBg = el => {
    let n = el;
    while (n) {
      const c = chan(getComputedStyle(n).backgroundColor);
      if (c.length >= 3 && (c.length < 4 || c[3] > 0.9)) return c.slice(0, 3);
      n = n.parentElement;
    }
    return [255, 255, 255];
  };

  for (const el of document.querySelectorAll(
        'p,span,a,h1,h2,h3,h4,h5,h6,li,td,th,button,label,div,code,pre')) {
    const txt = Array.from(el.childNodes)
      .filter(n => n.nodeType === 3).map(n => n.textContent.trim()).join('');
    if (txt.length < 3) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none') continue;
    if (parseFloat(cs.opacity) < 0.5) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) continue;
    const fgRaw = chan(cs.color);
    if (fgRaw.length < 3 || (fgRaw.length > 3 && fgRaw[3] < 0.5)) continue;

    let candidates;
    // Walk UP for the first layer that actually paints something: the
    // text sits on the nearest painted ancestor, not on the element's
    // own (possibly transparent) box.  An ancestor `url()` image is the
    // case a self-only check silently mis-measures against white.
    let painted = null, paintedNode = null, imageAncestor = null;
    for (let n = el; n && !painted; n = n.parentElement) {
      const ns = getComputedStyle(n);
      const img = ns.backgroundImage && ns.backgroundImage !== 'none'
        ? ns.backgroundImage : '';
      if (/url\(/.test(img)) { imageAncestor = img; break; }
      if (/gradient\(/.test(img)) {
        painted = {kind: 'gradient', value: img}; paintedNode = n; break;
      }
      const bgc = chan(ns.backgroundColor);
      if (bgc.length >= 3 && (bgc.length < 4 || bgc[3] > 0.9)) {
        painted = {kind: 'solid', rgb: bgc.slice(0, 3)}; paintedNode = n; break;
      }
    }
    if (imageAncestor) {
      out.unresolved.push({text: txt.slice(0, 60),
        why: 'text over a background image', bgImage: imageAncestor.slice(0, 120)});
      continue;
    }
    // What a translucent stop composites over: the first opaque colour
    // BELOW the painted layer.
    const backdrop = paintedNode ? solidBg(paintedNode.parentElement)
                                 : [255, 255, 255];
    if (painted && painted.kind === 'gradient') {
      // The FIRST layer paints on top, so its stops are what the text
      // actually sits on.
      const layer = painted.value.slice(painted.value.indexOf('gradient('));
      const stops = (layer.match(/rgba?\([^)]+\)/g) || []).map(chan)
        .filter(c => c.length >= 3);
      if (!stops.length) { out.unresolved.push({text: txt.slice(0, 60),
        why: 'gradient stops not parseable', bgImage: painted.value.slice(0, 120)}); continue; }
      // Sample along every stretch: browsers blend the STORED sRGB
      // channels, and the blend can be darker than either stop, so
      // measuring the stops alone can pass text that fails mid-gradient.
      candidates = [];
      for (let i = 0; i < stops.length; i++) {
        candidates.push(stops[i]);
        if (i === stops.length - 1) break;
        const a = stops[i], b = stops[i + 1];
        for (let s = 1; s < 48; s++) {
          const t = s / 48;
          candidates.push([0, 1, 2].map(k => a[k] + (b[k] - a[k]) * t)
            .concat([(a.length > 3 ? a[3] : 1)
              + ((b.length > 3 ? b[3] : 1) - (a.length > 3 ? a[3] : 1)) * t]));
        }
      }
      candidates = candidates.map(c => over(c, backdrop));
    } else {
      candidates = [painted ? painted.rgb : [255, 255, 255]];
    }

    let worst = null;
    for (const bg of candidates) {
      const rt = ratio(over(fgRaw, bg), bg);
      if (worst === null || rt < worst.ratio)
        worst = {ratio: Math.round(rt * 100) / 100, bg: 'rgb(' + bg.join(',') + ')'};
    }
    const px = parseFloat(cs.fontSize);
    const bold = parseInt(cs.fontWeight, 10) >= 700;
    const need = (px >= 24 || (px >= 18.66 && bold)) ? 3.0 : 4.5;
    if (worst && worst.ratio < need) {
      out.text.push({text: txt.slice(0, 60), fg: cs.color, bg: worst.bg,
                     ratio: worst.ratio, need: need,
                     px: Math.round(px * 10) / 10,
                     cls: String(el.className || '').slice(0, 50)});
    }
  }

  // NB: JS arrays have no negative indexing — index by length - 1, never [-1].
  const tail = (s, sep) => { const p = String(s || '').split(sep); return p[p.length - 1]; };
  for (const img of document.querySelectorAll('img')) {
    out.media.push({
      kind: 'img',
      src: tail(img.getAttribute('src') || img.currentSrc, '/site/'),
      complete: img.complete, nw: img.naturalWidth
    });
  }
  for (const v of document.querySelectorAll('video')) {
    const err = v.error ? v.error.code : (v.networkState === 3 ? 3 : null);
    out.media.push({kind: 'video',
                    src: tail(v.getAttribute('src') || v.currentSrc, '/site/'),
                    error: err});
  }
  // Codec capability matrix of THIS engine (W387): avc1 (H.264 in mp4),
  // vp9 (webm), av01 (AV1). The bundled Playwright Chromium has no
  // proprietary codec (playwright#7942), so every H.264 mp4 that
  // attempts decode reports error 3 there no matter how healthy the file
  // is; classify() uses out.h264 to demote those to advisories.
  // canPlayType vocabulary per HTML spec: "" | "maybe" | "probably".
  const _cv = document.createElement('video');
  out.codecs = {
    avc1: _cv.canPlayType('video/mp4; codecs="avc1.42E01E"'),
    vp9: _cv.canPlayType('video/webm; codecs="vp9"'),
    av01: _cv.canPlayType('video/mp4; codecs="av01.0.05M.08"')
  };
  out.h264 = out.codecs.avc1; // back-compat key read by classify()
  return out;
}
"""

# Runs before PROBE_JS: force lazy images eager + every video to load(),
# and wait for decode/settle.
FORCE_EAGER_JS = r"""
async () => {
  const imgs = Array.from(document.querySelectorAll('img[loading="lazy"]'));
  imgs.forEach(i => { i.loading = 'eager'; });
  // Determinism: preload="none" videos may never start a decode
  // attempt at all — with a <source> child, load() alone is a NO-OP
  // (resource selection fetches nothing while preload="none"), so
  // the error/loaded events below never fired and the H.264
  // advisories went dark in the bundled browser. Force
  // preload="auto" BEFORE load(): selection + fetch then run, every
  // video reaches a deterministic terminal state (error -> advisory
  // in the bundled H.264-less browser; loadeddata in snap chromium),
  // and we AWAIT each one's error/loaded event (bounded 8s) instead
  // of polling against a fixed deadline — the old poll raced the
  // slowest video's error event and flipped advisories 14 vs 15
  // between runs (W381: rdna4 mobile cell).
  const vids = Array.from(document.querySelectorAll('video'));
  vids.forEach(v => { try { v.preload = 'auto'; v.load(); } catch (e) { /* no source */ } });
  const settled = v => v.error !== null || v.readyState >= 1
    || v.networkState === 3;
  await Promise.all(vids.map(v => new Promise(r => {
    if (settled(v)) return r();
    const done = () => r();
    v.addEventListener('error', done, {once: true});
    v.addEventListener('loadeddata', done, {once: true});
    v.addEventListener('loadedmetadata', done, {once: true});
    setTimeout(done, 8000);
  })));
  const deadline = Date.now() + 2000;
  while (Date.now() < deadline && !imgs.every(i => i.complete)) {
    await new Promise(r => setTimeout(r, 100));
  }
  return {imgs: imgs.length, vids: vids.length};
}
"""


def page_list(site: Path) -> list[str]:
    pages = ["index.html"]
    cs = site / "case-studies"
    if cs.is_dir():
        pages += sorted(str(p.relative_to(site)) for p in cs.glob("*.html"))
    # W395 (W393-QA-PAGESET-HUB lead): the OSS hub and every zero-CDN
    # walkthrough page join the QA set; roster grows with the site, not
    # with a pinned count.
    hub = "oss-tools-hub.html"
    if (site / hub).exists():
        pages.append(hub)
    # W399 (W395-KVSL-EXPLORER-CELL lead): the kv-slo cliff explorer's
    # chart JS ran outside the audited set; the page joins the roster
    # (existence-checked, same pattern as the hub).
    kvsl = "kv-slo-cliff-explorer.html"
    if (site / kvsl).exists():
        pages.append(kvsl)
    pages += sorted(p.name for p in site.glob("*-walkthrough.html"))
    return pages


def classify(raw: dict) -> dict:
    """Split raw probe output into defects and information."""
    uncontained, scrollable = [], []
    seen = set()
    for e in raw["elements"]:
        key = (e["tag"], e["cls"], e["ctx"])
        if key in seen:
            continue
        seen.add(key)
        (scrollable if e["ctx"] in ("auto", "scroll") else uncontained).append(e)

    media, advisories = [], []
    h264 = raw.get("h264", "probably")
    for m in raw["media"]:
        if m["kind"] == "img" and (not m["complete"] or m["nw"] == 0):
            media.append(m)
        elif m["kind"] == "video" and m["error"] is not None:
            if h264 == "":
                # The engine has no H.264 decoder AT ALL: every mp4
                # "fails". Record the reason, not a defect.
                a = dict(m)
                a["reason"] = "engine-no-h264-codec"
                advisories.append(a)
            else:
                media.append(m)

    return {
        "viewport_width": raw["vw"],
        "document_width": raw["docW"],
        "page_overflow": raw["docW"] > raw["vw"] + 1,
        "uncontained": uncontained,
        "scrollable": scrollable,
        "contrast": raw["text"],
        "unresolved_contrast": raw.get("unresolved", []),
        "media": media,
        "media_advisories": advisories,
        "codecs": raw.get("codecs", {}),
    }


VENDOR_CHROMIUM_CANDIDATES = (
    "/snap/bin/chromium",
    "/usr/bin/chromium-browser",
    "/usr/bin/google-chrome-stable",
    "/usr/bin/google-chrome",
)


def vendor_chromium() -> str | None:
    """First codec-capable vendor Chromium on this host, else None.

    The bundled Playwright Chromium ships without proprietary codecs
    (playwright#7942), so every H.264 mp4 on the site errors there.
    Vendor builds (snap/system Chromium, Chrome) carry them; resolving
    by existence keeps the default engine host-deterministic.
    """
    for cand in VENDOR_CHROMIUM_CANDIDATES:
        if Path(cand).exists():
            return cand
    return None


def audit(site: Path = SITE, shots_dir: Path | None = None,
          executable: str | None = None) -> dict:
    from playwright.sync_api import sync_playwright

    # W393: snap-constrained vendor Chromium cannot read file:// under
    # /dev/shm (pytest basetemp lives there: its private /tmp view gives
    # ERR_FILE_NOT_FOUND, /dev/shm itself ERR_ACCESS_DENIED). A /dev/shm
    # site therefore audits on the BUNDLED engine — the documented
    # media_advisories H.264 path — while every other site gets the
    # codec-capable vendor engine when present.
    shm_site = site.is_relative_to("/dev/shm")
    resolved = executable or (None if shm_site else vendor_chromium())
    engine = {
        "requested": executable,
        "resolved": resolved,
        "reason": (
            "explicit --browser-executable" if executable else
            ("bundled engine: snap vendor Chromium cannot read /dev/shm "
             "file:// URLs" if shm_site else
             ("default: bundled Playwright Chromium lacks H.264 "
              "(playwright#7942); vendor build carries proprietary codecs"
              if resolved else
              "no codec-capable vendor browser on this host; bundled engine "
              "-> H.264 decode errors demoted to media_advisories"))),
    }
    pages = page_list(site)
    results: dict[str, dict] = {}
    # Fresh persistent-context profile PER VIEWPORT: playwright's
    # default /dev/shm profile name can carry a stale SingletonLock
    # (recycled pid) and abort the launch with ProcessSingleton;
    # launch() accepts neither user_data_dir nor --user-data-dir in
    # args, so persistent context — the API the playwright error names
    # — is the deterministic path.
    with sync_playwright() as p:
        for vp_name, (w, h) in VIEWPORTS.items():
            # dir=/tmp ALWAYS: some shells export TMPDIR=/dev/shm, and
            # snap chromium gets EACCES (13) creating SingletonLock in a
            # /dev/shm profile dir (repro'd both ways); /tmp never does.
            profile = tempfile.mkdtemp(prefix="vqa-profile-", dir="/tmp")
            try:
                ctx = p.chromium.launch_persistent_context(
                    profile, executable_path=resolved, headless=True,
                    args=["--allow-file-access-from-files"],
                    viewport={"width": w, "height": h})
                for rel in pages:
                    pg = ctx.new_page()
                    console_errors: list[str] = []
                    request_failures: list[dict] = []
                    pg.on("console", lambda m, sink=console_errors:
                          sink.append(m.text) if m.type == "error" else None)
                    pg.on("pageerror", lambda ex, sink=console_errors:
                          sink.append(str(ex)))
                    pg.on("requestfailed", lambda r, sink=request_failures:
                          sink.append({"url": r.url.split("/site/")[-1],
                                       "error": str(r.failure)})
                          if not _media_abort(r) else None)
                    pg.goto((site / rel).as_uri(), wait_until="load")
                    pg.wait_for_timeout(400)
                    pg.evaluate(FORCE_EAGER_JS)
                    rec = classify(pg.evaluate(PROBE_JS))
                    rec["console_errors"] = console_errors
                    rec["request_failures"] = request_failures
                    if shots_dir is not None:
                        shots_dir.mkdir(parents=True, exist_ok=True)
                        shot = shots_dir / f"{vp_name}-{rel.replace('/', '_')}.png"
                        pg.screenshot(path=str(shot), full_page=False)
                        rec["screenshot"] = shot.name
                    results[f"{vp_name}:{rel}"] = rec
                    pg.close()
                ctx.close()
            finally:
                shutil.rmtree(profile, ignore_errors=True)
    return {
        "schema": "mm2.visual_qa/1",
        "site": "site",
        "viewports": {k: list(v) for k, v in VIEWPORTS.items()},
        "pages": pages,
        "engine": engine,
        "results": results,
    }


def summarize(report: dict) -> dict:
    per = {}
    for key, rec in report["results"].items():
        per[key] = {
            "page_overflow": rec["page_overflow"],
            "uncontained": len(rec["uncontained"]),
            "contrast": len(rec["contrast"]),
            "unresolved_contrast": len(rec.get("unresolved_contrast") or []),
            "media": len(rec["media"]),
            "media_advisories": len(rec.get("media_advisories") or []),
            "console_errors": len(rec["console_errors"]),
            "request_failures": len(rec["request_failures"]),
            "scrollable_info": len(rec["scrollable"]),
        }
    totals = {k: sum(v[k] for v in per.values())
              for k in ("uncontained", "contrast", "unresolved_contrast",
                        "media", "media_advisories", "console_errors",
                        "request_failures")}
    totals["page_overflow"] = sum(1 for v in per.values() if v["page_overflow"])
    # `unresolved_contrast` and `media_advisories` are INFORMATION, never
    # defects: they do not gate `clean`. An advisory is a video decode
    # error the engine cannot be expected to fix (no H.264 decoder —
    # playwright#7942); the page and the file are correct.
    defect_keys = ("page_overflow", "uncontained", "contrast", "media",
                   "console_errors", "request_failures")
    engine_codecs = next(
        (rec.get("codecs") for rec in report["results"].values()
         if rec.get("codecs")), None)
    return {"per_page": per, "totals": totals,
            "engine_codecs": engine_codecs,
            "engine": report.get("engine"),
            "clean": not any(totals[k] for k in defect_keys)}


def chart_svg(summary: dict) -> str:
    """Deterministic pass/fail matrix, one cell per page x viewport."""
    keys = sorted(summary["per_page"])
    cols = 2
    rows = (len(keys) + cols - 1) // cols
    cw, ch, pad, top = 300, 34, 16, 46
    width = pad * 2 + cols * cw
    height = top + rows * ch + pad
    cells = []
    for i, key in enumerate(keys):
        v = summary["per_page"][key]
        defects = (int(v["page_overflow"]) + v["uncontained"] + v["contrast"]
                   + v["media"] + v["console_errors"] + v["request_failures"])
        x = pad + (i % cols) * cw
        y = top + (i // cols) * ch
        fill = "#1f9d6b" if defects == 0 else "#c2410c"
        cells.append(
            f'<rect x="{x}" y="{y}" width="{cw - 8}" height="{ch - 8}" rx="4" fill="{fill}"/>'
            f'<text x="{x + 8}" y="{y + 15}" font-size="11" fill="#fff">'
            f'{key.replace("&", "&amp;").replace("<", "&lt;")}</text>'
            f'<text x="{x + 8}" y="{y + 27}" font-size="10" fill="#fff">'
            f'defects={defects} scrollable={v["scrollable_info"]} '
            f'unresolved={v["unresolved_contrast"]}</text>')
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img" '
        f'aria-label="Visual QA pass/fail matrix">'
        f'<rect width="{width}" height="{height}" fill="#0b0f17"/>'
        f'<text x="{pad}" y="26" font-size="14" fill="#e6edf3">'
        f'Visual QA — {len(keys)} page x viewport cells</text>'
        + "".join(cells) + "</svg>\n")

def measured_line(summary: dict) -> str:
    """Canonical one-line measured summary.

    The CLI stdout line and the README "Measured result" block both
    derive from this formatter, so a pin law can compare the README
    against a FRESH live audit and fail when the README drifts
    (W397 README-refresh law; the block used to age as prose).
    """
    t = summary["totals"]
    return (f"cells={len(summary['per_page'])} clean={summary['clean']} "
            f"overflow={t['page_overflow']} uncontained={t['uncontained']} "
            f"contrast={t['contrast']} unresolved={t['unresolved_contrast']} "
            f"media={t['media']} advisories={t['media_advisories']} "
            f"console={t['console_errors']} reqfail={t['request_failures']}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--out", help="directory to write results.json + chart")
    ap.add_argument("--check", metavar="RESULTS_JSON",
                    help="re-derive and compare against a committed results.json")
    ap.add_argument("--shots-dir", help="also write per-cell PNG screenshots here")
    ap.add_argument("--json", action="store_true", help="print the full report")
    ap.add_argument("--site", default=str(SITE),
                    help="site root to audit (default: repo site/)")
    ap.add_argument("--browser-executable", default=None,
                    help="chromium executable WITH proprietary codecs "
                         "(e.g. /snap/bin/chromium); default: the Playwright "
                         "bundled Chromium, which has no H.264 decoder")
    args = ap.parse_args(argv)

    try:
        report = audit(Path(args.site).resolve(),
                       Path(args.shots_dir) if args.shots_dir else None,
                       executable=args.browser_executable)
    except ImportError as exc:  # pragma: no cover - environment guard
        print(f"ERROR: playwright unavailable: {exc}", file=sys.stderr)
        return 2

    summary = summarize(report)
    if args.json:
        print(json.dumps({"report": report, "summary": summary}, indent=1))

    payload = {"report": report, "summary": summary, "seed": SEED,
               "seed_policy": SEED_POLICY, "config": benchmark_config(),
               "config_sha256": config_sha256()}

    if args.check:
        want = json.loads(Path(args.check).read_text())
        # the comparison must cover EVERY field --out writes: a 2-key dict
        # against the 6-key artefact can never match, so --check was red on
        # every run no matter how faithful the reproduction was
        ok = want == payload
        print("results.json match" if ok else "results.json MISMATCH")
        return 0 if ok else 1

    if args.out:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "results.json").write_text(
            json.dumps(payload, indent=1, sort_keys=True) + "\n")
        (out / "visual_qa_matrix.svg").write_text(chart_svg(summary))

    print(measured_line(summary))
    return 0 if summary["clean"] else 1


# --- prompt-cache gate provenance API (verify_prompt_cache_repro.py) -----
# HARNESS_API: SEED, SEED_POLICY, ARTIFACT_METADATA_FIELDS,
# benchmark_config(), config_sha256().

SEED = None  # unseeded deterministic tool - no RNG

SEED_POLICY = (
    "unseeded deterministic QA - fixed page list and contrast/tap thresholds rendered by Playwright; no RNG; timestamp-free results.json"
)

ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")


def _canonical_order(value):
    if isinstance(value, dict):
        ordered = sorted(value.items(), key=lambda kv: kv[0].encode("utf-16-be"))
        return {k: _canonical_order(v) for k, v in ordered}
    if isinstance(value, list):
        return [_canonical_order(item) for item in value]
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def _canonical_json(value):
    return json.dumps(_canonical_order(value), sort_keys=False,
                      separators=(",", ":"), ensure_ascii=False)


def benchmark_config() -> dict:
    """Public module constants are this tool's benchmark configuration.

    Presentation-only constants (CSS/JS/palette) are excluded: the config
    is the provenance of the numbers, not of the rendering.
    """
    raw = {k: v for k, v in sorted(globals().items())
           if k.isupper() and not k.startswith("_")
           and k not in ("HTML_CSS", "HTML_JS", "PAL")
           and isinstance(v, (str, int, float, bool, type(None), list, tuple, dict))}
    return json.loads(json.dumps(raw, sort_keys=True))


def config_sha256() -> str:
    import hashlib
    return hashlib.sha256(
        _canonical_json(benchmark_config()).encode("utf-8")).hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
