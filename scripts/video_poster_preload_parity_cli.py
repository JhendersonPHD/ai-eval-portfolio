#!/usr/bin/env python3
"""video_poster_preload_parity_cli.py — cross-page video asset parity.

Schema: ``l3-portfolio/video-poster-preload-parity/v1``

Read-only, pure stdlib (html.parser only — no Pillow, no ffprobe, no
network), deterministic (no clock, no mtime; every list sorted; JSON with
``sort_keys=True`` so two runs are byte-identical).

WHAT IT ANSWERS
  For every ``<video>`` element on every local HTML page under ``--root``:
  which video ASSET does it point at, and does that asset carry the SAME
  poster, the SAME ``preload`` intent and the SAME declared box on every
  page that references it? Plus two contradictions inside one element/page
  pair that no incumbent joins: ``autoplay`` against ``preload="none"``,
  and a ``<link rel=preload as=video>`` hint against an element that says
  ``preload="none"``.

WHY THIS TOOL EXISTS — incumbency census (docstrings read 2026-12-29; all
stay in force, this CLI re-checks NONE of their axes):
  * ``video_poster_dims_cli.py`` (W405) decodes the poster's INTRINSIC ratio
    and compares it with the declared box. Per element, per page; it never
    compares two pages and skips elements with no poster at all.
  * ``media_poster_paths_cli.py`` (W474) resolves poster/media PATHS, hashes
    them and judges reference FORM. It never reads ``preload`` and never
    compares two elements that point at one asset.
  * ``poster_ratio_src_cli.py`` (W490) joins poster / declared box / MP4
    ``tkhd`` ratio. All three are per element; nothing is grouped by asset.
  * ``check_video_poster_caption_parity.py`` (W179), ``check_poster_budgets.py``
    (W324), ``audit_video_manifest_faststart.py`` (W318) are manifest-driven
    and never read HTML.
  * ``port_video_tag_gate_cli.py`` (W457) and ``check_flagship_explainer_coverage.py``
    own single-element attribute presence (poster / preload="none" / dims).
  * ``check_hero_media_preload_hint_cli.py`` (W214) joins a hero image to a
    preload hint; ``port_preload_usage_parity_cli.py`` (W497) judges a hint
    against ANY consumer. Neither asks whether the hint contradicts the
    element's own ``preload`` attribute.

So the failure this tool is named for is invisible to all of them: one MP4
that is ``preload="none"`` with poster A on the case-study page and
``preload="metadata"`` with poster B on the architecture map, or the same
clip declared 16:9 in one card and 4:3 in another. Every page passes its own
audit; the site ships two different promises about one file.

LAWS
  V1 poster_drift        (ERROR)    one asset, >=2 distinct poster values
  V2 preload_drift       (ERROR)    one asset, >=2 distinct EXPLICIT preload
                                      values (none / metadata / auto)
  V3 box_ratio_drift     (ERROR)    one asset, >=2 distinct declared aspect
                                      ratios beyond --tolerance (relative,
                                      default 1%); ratio, not pixels, so
                                      640x360 and 1280x720 agree
  V4 hint_contradiction  (ERROR)    page carries <link rel=preload as=video>
                                      for an asset whose <video> on the same
                                      page declares preload="none"
  V5 autoplay_preload_none (ERROR)  autoplay with preload="none" — autoplay
                                      needs the data the attribute forbids
  A1 poster_absent       (ADVISORY) element declares no poster at all
  A2 box_undeclared      (ADVISORY) neither width/height nor style
                                      aspect-ratio: the box is unreserved
  A3 preload_implicit    (ADVISORY) one asset mixes an explicit preload value
                                      with elements that omit the attribute

Census-only (never a finding): external / data: / blob: assets, elements
with no declarative src at all (W490 P4 owns that), JS-only ``data-*src``
attributes.

rc  0 clean (advisories allowed) / 1 any ERROR (or any advisory under
--strict-advisories) / 2 input law (root missing, not a directory, zero HTML
pages).

Stdlib only, offline, clockless.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from html.parser import HTMLParser

SCHEMA = "l3-portfolio/video-poster-preload-parity/v1"

ASPECT_RE = re.compile(r"aspect-ratio\s*:\s*([0-9]*\.?[0-9]+)\s*(?:/\s*([0-9]*\.?[0-9]+))?",
                       re.I)
PRELOAD_VALUES = ("none", "metadata", "auto")

LAWS = {
    "V1": "poster_drift - one asset carries >=2 distinct poster values across pages",
    "V2": "preload_drift - one asset carries >=2 distinct explicit preload values",
    "V3": "box_ratio_drift - one asset is declared with >=2 distinct aspect ratios",
    "V4": "hint_contradiction - <link rel=preload as=video> for an asset whose "
          "<video> on the same page declares preload=\"none\"",
    "V5": "autoplay_preload_none - autoplay together with preload=\"none\"",
    "A1": "poster_absent - element declares no poster attribute",
    "A2": "box_undeclared - neither width/height nor style aspect-ratio",
    "A3": "preload_implicit - one asset mixes explicit and omitted preload",
}


class InputLaw(Exception):
    """rc 2."""


def asset_key(raw, page_dir, root):
    """Lexical root-relative POSIX key, or None for external/opaque refs."""
    s = (raw or "").strip()
    if not s:
        return None
    low = s.lower()
    if low.startswith(("http://", "https://", "//", "data:", "blob:", "about:",
                       "javascript:", "mailto:")):
        return None
    s = s.split("#", 1)[0].split("?", 1)[0]
    if not s:
        return None
    if s.startswith("/"):
        joined = os.path.normpath(s.lstrip("/"))
    else:
        rel = os.path.relpath(page_dir, root)
        base = "" if rel == "." else rel
        joined = os.path.normpath(os.path.join(base, s))
    joined = joined.replace(os.sep, "/")
    if joined.startswith("../") or joined == "..":
        return None
    return joined


class Collector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.videos = []
        self.links = []
        self._cur = None

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v if v is not None else "") for k, v in attrs}
        line, _ = self.getpos()
        if tag == "video":
            self._cur = {
                "line": line,
                "poster": a.get("poster", "").strip(),
                "preload": (a.get("preload") or "").strip().lower(),
                "width": a.get("width", "").strip(),
                "height": a.get("height", "").strip(),
                "style": a.get("style", ""),
                "src": a.get("src", "").strip(),
                "sources": [],
                "autoplay": "autoplay" in a,
                "muted": "muted" in a,
                "controls": "controls" in a,
                "playsinline": "playsinline" in a,
                "id": a.get("id", ""),
                "class": a.get("class", ""),
                "js_src_attrs": sorted(k for k in a if k.startswith("data-")
                                       and k.endswith("src")),
            }
            self.videos.append(self._cur)
        elif tag == "source" and self._cur is not None:
            src = a.get("src", "").strip()
            if src:
                self._cur["sources"].append((line, src))
        elif tag == "link":
            rel = (a.get("rel") or "").lower().split()
            if "preload" in rel:
                self.links.append({
                    "line": line,
                    "as": (a.get("as") or "").strip().lower(),
                    "href": a.get("href", "").strip(),
                })

    def handle_endtag(self, tag):
        if tag == "video":
            self._cur = None


def declared_ratio(v):
    """Return ``(ratio, source)`` or ``(None, None)``."""
    w, h = v["width"], v["height"]
    try:
        wi, hi = int(w), int(h)
    except (TypeError, ValueError):
        wi = hi = 0
    if wi > 0 and hi > 0:
        return wi / hi, "width/height"
    m = ASPECT_RE.search(v["style"] or "")
    if m:
        try:
            a = float(m.group(1))
            b = float(m.group(2)) if m.group(2) else 1.0
        except ValueError:
            return None, None
        if a > 0 and b > 0:
            return a / b, "style"
    return None, None


def read_page(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError as exc:
        raise InputLaw("cannot read %s: %s" % (path, exc.strerror or exc))
    c = Collector()
    try:
        c.feed(text)
        c.close()
    except Exception as exc:  # html.parser is lenient; a hard failure is input
        raise InputLaw("cannot parse %s: %s" % (path, exc))
    return c


def build(root, tolerance=0.01, strict_advisories=False):
    root = os.path.abspath(root)
    if not os.path.isdir(root):
        raise InputLaw("root is not a directory: %s" % root)
    pages = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in (".git", "node_modules"))
        for name in sorted(filenames):
            if name.lower().endswith((".html", ".htm")):
                pages.append(os.path.join(dirpath, name))
    if not pages:
        raise InputLaw("zero HTML pages under %s" % root)

    findings = []
    census = {
        "pages": len(pages),
        "videos": 0,
        "videos_with_declarative_src": 0,
        "videos_no_declarative_src": 0,
        "videos_js_src_only": 0,
        "assets": 0,
        "assets_external_or_opaque": 0,
        "preload_hints_video": 0,
        "preload_hints_other": 0,
        "elements_missing_poster": 0,
        "elements_box_undeclared": 0,
    }
    by_asset = {}
    per_page = []

    for page in pages:
        rel_page = os.path.relpath(page, root).replace(os.sep, "/")
        page_dir = os.path.dirname(page)
        col = read_page(page)
        assets_here = []
        for v in col.videos:
            census["videos"] += 1
            ratio, ratio_src = declared_ratio(v)
            if not v["poster"]:
                census["elements_missing_poster"] += 1
            if ratio is None:
                census["elements_box_undeclared"] += 1
            raw_refs = ([v["src"]] if v["src"] else []) + [s for _, s in v["sources"]]
            keys = []
            for raw in raw_refs:
                k = asset_key(raw, page_dir, root)
                if k is None:
                    census["assets_external_or_opaque"] += 1
                elif k not in keys:
                    keys.append(k)
            if not keys:
                census["videos_no_declarative_src"] += 1
                if v["js_src_attrs"]:
                    census["videos_js_src_only"] += 1
            else:
                census["videos_with_declarative_src"] += 1
            rec = {
                "page": rel_page,
                "line": v["line"],
                "id": v["id"],
                "class": v["class"],
                "poster": v["poster"],
                "poster_key": asset_key(v["poster"], page_dir, root) if v["poster"] else None,
                "preload": v["preload"] or None,
                "width": v["width"] or None,
                "height": v["height"] or None,
                "ratio": round(ratio, 6) if ratio else None,
                "ratio_source": ratio_src,
                "autoplay": v["autoplay"],
                "muted": v["muted"],
                "controls": v["controls"],
                "playsinline": v["playsinline"],
                "assets": keys,
                "js_src_attrs": v["js_src_attrs"],
            }
            per_page.append(rec)
            for k in keys:
                by_asset.setdefault(k, []).append(rec)
                assets_here.append((k, rec))
            # An element with NO declarative src is a JS/placeholder container
            # (W490 P4 owns it) — census only, never a finding.
            if not keys:
                continue
            if v["autoplay"] and v["preload"] == "none":
                findings.append({
                    "law": "V5", "grade": "ERROR", "page": rel_page,
                    "line": v["line"],
                    "detail": "autoplay with preload=\"none\" — the attribute "
                              "forbids the data autoplay needs",
                })
            if not v["poster"]:
                findings.append({
                    "law": "A1", "grade": "ADVISORY", "page": rel_page,
                    "line": v["line"],
                    "detail": "no poster attribute (first frame is the only "
                              "pre-play paint)",
                })
            if ratio is None:
                findings.append({
                    "law": "A2", "grade": "ADVISORY", "page": rel_page,
                    "line": v["line"],
                    "detail": "no width/height and no style aspect-ratio — "
                              "box unreserved",
                })
        # V4: preload hint vs element preload="none" on the same page
        for link in col.links:
            if link["as"] == "video":
                census["preload_hints_video"] += 1
            else:
                census["preload_hints_other"] += 1
                continue
            hk = asset_key(link["href"], page_dir, root)
            if hk is None:
                continue
            for k, rec in assets_here:
                if k == hk and rec["preload"] == "none":
                    findings.append({
                        "law": "V4", "grade": "ERROR", "page": rel_page,
                        "line": link["line"],
                        "detail": "<link rel=preload as=video href=%s> at line "
                                  "%d contradicts <video> at line %d with "
                                  "preload=\"none\"" % (link["href"], link["line"],
                                                        rec["line"]),
                    })
                    break

    census["assets"] = len(by_asset)

    for asset in sorted(by_asset):
        recs = sorted(by_asset[asset], key=lambda r: (r["page"], r["line"]))
        where = ", ".join("%s:%d" % (r["page"], r["line"]) for r in recs)

        # compare RESOLVED poster keys, not raw strings: "../media/x.webp" from
        # case-studies/ and "media/x.webp" from the root are one file
        posters = sorted({r["poster_key"] or ("raw:" + r["poster"])
                          for r in recs if r["poster"]})
        if len(posters) > 1:
            shown = sorted({r["poster"] for r in recs if r["poster"]})
            findings.append({
                "law": "V1", "grade": "ERROR", "page": recs[0]["page"],
                "line": recs[0]["line"],
                "detail": "%s has %d distinct poster FILES (%s) at %s"
                          % (asset, len(posters), " | ".join(shown), where),
            })

        explicit = sorted({r["preload"] for r in recs if r["preload"]})
        if len(explicit) > 1:
            findings.append({
                "law": "V2", "grade": "ERROR", "page": recs[0]["page"],
                "line": recs[0]["line"],
                "detail": "%s has %d distinct preload values (%s) at %s"
                          % (asset, len(explicit), " | ".join(explicit), where),
            })
        elif explicit and any(r["preload"] is None for r in recs):
            findings.append({
                "law": "A3", "grade": "ADVISORY", "page": recs[0]["page"],
                "line": recs[0]["line"],
                "detail": "%s mixes preload=%s with elements that omit the "
                          "attribute (UA default) at %s"
                          % (asset, explicit[0], where),
            })

        ratios = [(r["ratio"], r["ratio_source"], r) for r in recs if r["ratio"]]
        if len(ratios) > 1:
            base = ratios[0][0]
            drifted = [x for x in ratios[1:]
                       if abs(x[0] - base) / base > tolerance]
            if drifted:
                detail = "; ".join(
                    "%s:%d %s=%.4f" % (x[2]["page"], x[2]["line"], x[1], x[0])
                    for x in ratios)
                findings.append({
                    "law": "V3", "grade": "ERROR", "page": recs[0]["page"],
                    "line": recs[0]["line"],
                    "detail": "%s declared with %d distinct aspect ratios "
                              "(tolerance %.4f): %s"
                              % (asset, 1 + len(drifted), tolerance, detail),
                })

    findings.sort(key=lambda f: (f["page"], f["line"], f["law"], f["detail"]))
    errors = sum(1 for f in findings if f["grade"] == "ERROR")
    advisories = sum(1 for f in findings if f["grade"] == "ADVISORY")
    rc = 1 if (errors or (strict_advisories and advisories)) else 0
    return {
        "schema": SCHEMA,
        "root": root,
        "tolerance": tolerance,
        "strict_advisories": strict_advisories,
        "rc": rc,
        "census": census,
        "elements": sorted(per_page, key=lambda r: (r["page"], r["line"])),
        "assets": {
            a: [{"page": r["page"], "line": r["line"], "poster": r["poster"],
                 "preload": r["preload"], "ratio": r["ratio"]}
                for r in sorted(by_asset[a], key=lambda x: (x["page"], x["line"]))]
            for a in sorted(by_asset)},
        "findings": findings,
        "laws": LAWS,
    }


def render_md(d):
    out = []
    out.append("# Video poster / preload / aspect parity — `%s` (%s)"
               % (d["root"], SCHEMA))
    out.append("")
    out.append("rc: %d · tolerance: %.4f relative · strict advisories: %s"
               % (d["rc"], d["tolerance"], d["strict_advisories"]))
    out.append("")
    out.append("|census|value|")
    out.append("|---|---:|")
    for k in sorted(d["census"]):
        out.append("| %s | %d |" % (k, d["census"][k]))
    out.append("")
    errs = [f for f in d["findings"] if f["grade"] == "ERROR"]
    advs = [f for f in d["findings"] if f["grade"] == "ADVISORY"]
    out.append("## Errors (%d)" % len(errs))
    out.append("")
    out.append("|page:line|law|detail|")
    out.append("|---|---|---|")
    if errs:
        for f in errs:
            out.append("| %s:%d | %s | %s |" % (f["page"], f["line"], f["law"],
                                                f["detail"]))
    else:
        out.append("| — | — | none |")
    out.append("")
    out.append("## Advisories (%d)" % len(advs))
    out.append("")
    out.append("|page:line|law|detail|")
    out.append("|---|---|---|")
    if advs:
        for f in advs:
            out.append("| %s:%d | %s | %s |" % (f["page"], f["line"], f["law"],
                                                f["detail"]))
    else:
        out.append("| — | — | none |")
    out.append("")
    out.append("Laws: " + " · ".join("%s %s" % (k, v.split(" - ")[0])
                                     for k, v in sorted(LAWS.items())) + ".")
    return "\n".join(out) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(
        prog="video_poster_preload_parity_cli.py",
        description="Cross-page parity of poster / preload / declared aspect "
                    "for every video asset referenced by local HTML.")
    p.add_argument("--root", default="site")
    p.add_argument("--tolerance", type=float, default=0.01)
    p.add_argument("--json-out", default=None)
    p.add_argument("--md-out", default=None)
    p.add_argument("--strict-advisories", action="store_true")
    p.add_argument("--quiet", action="store_true")
    args = p.parse_args(argv)

    if args.tolerance < 0:
        print("video_poster_preload_parity_cli: --tolerance must be >= 0",
              file=sys.stderr)
        return 2
    try:
        d = build(args.root, args.tolerance, args.strict_advisories)
    except InputLaw as exc:
        print("video_poster_preload_parity_cli: %s" % exc, file=sys.stderr)
        return 2

    md = render_md(d)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(d, fh, indent=2, sort_keys=True)
            fh.write("\n")
    if args.md_out:
        with open(args.md_out, "w", encoding="utf-8") as fh:
            fh.write(md)
    if not args.quiet:
        sys.stdout.write(md)
    return d["rc"]


if __name__ == "__main__":
    sys.exit(main())
