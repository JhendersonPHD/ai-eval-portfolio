#!/usr/bin/env python3
"""W211 (mm2, 2026-12-26) — srcset width-descriptor x sizes PAIRING validator.

Read-only, pure-stdlib CLI. Walks HTML under ``--root`` (repeatable, default
``site``), parses every ``<img>`` / ``<source>`` start tag with ``html.parser``
and validates that a width-descriptor ``srcset`` is PAIRED with a ``sizes``
list that is (a) reachable under the first-match-wins cascade and (b) demands
widths the ``srcset`` can actually satisfy.

Divergence: ``check_srcset_width_audit.py`` (W104) owns the INTRA-attribute
laws — X2 descriptor validity/mixing, X3 widths_not_ascending (the
monotonicity rule the mission names, already shipped), X4 srcset_without_sizes,
X5 sizes GRAMMAR; ``image_srcset_coverage_cli.py`` (W117) owns presence
coverage. No sibling evaluates the list once it PARSES: a grammatically valid
``sizes`` whose second breakpoint can never match, or whose default width
demands an asset the srcset never ships, scores PASS everywhere else. This CLI
owns that pairing axis.

Laws (schema ``l3-portfolio/srcset-sizes-pairing/v1``), findings:

F1 sizes_condition_unreachable  source-size list items are evaluated
                             FIRST-MATCH-WINS (html.spec.whatwg.org/multipage/
                             images.html, developer.mozilla.org img sizes); an
                             item that is never the first match at any
                             viewport — a later ``(max-width:600px)`` behind
                             an earlier ``(max-width:1024px)``, or a duplicate
                             condition — is dead authoring.
F2 sizes_no_default_source_size the LAST item carries a media condition while
                             width descriptors are in play. MDN: "a media
                             condition, omitted for the last item in the
                             list"; when nothing matches, the UA falls back to
                             100vw (developer.mozilla.org img sizes attribute),
                             so the widest layouts silently get full-bleed demand.
F3 srcset_below_sizes_demand   the largest ``w`` is below peak demanded
                             layout width x ``--dpr-cap``: every candidate
                             upscales against the size ``sizes`` promises
                             (web.dev responsive-images guide, MDN: the
                             browser evaluates each candidate against the
                             rendered display width from sizes).

Advisories (rc-neutral):

A1 candidate_never_selected  a ``w`` above peak demand x dpr-cap whose smaller
                             neighbour already covers that need — it can
                             never be the smallest sufficient candidate.
A2 sizes_ignored_density_only ``sizes`` present but the srcset is ONLY ``x``
                             descriptors: spec says sizes applies only when
                             srcset uses width descriptors (MDN img attrs), so
                             the declaration is inert. W104 Y1 flags the
                             srcset fluidity and Y2 flags sizes with NO
                             srcset; "sizes + density-only srcset" is neither.
A3 malformed_comma_split_url a candidate URL contains a comma (data: URIs,
                             comma filenames): the srcset parser splits on
                             ASCII commas, cutting the URL
                             (html.spec.whatwg.org/multipage/images.html).

Census (counted, NEVER fires): ``link_sizes`` (``<link rel=icon sizes=any>``
is LEGAL — developer.mozilla.org link sizes — and must not be parsed as an
img source-size list); ``srcset_no_sizes`` (W104 X4's population, counted for
the pairing denominator); ``sizes_without_srcset`` (W104 Y2's);
``bad_descriptors`` (W104 X2's); ``opaque_conditions`` / ``unbounded_values``
(unsupported features, %, auto) — the demand band is unknowable, so
F1/F3/A1 are SKIPPED for that element rather than guessed.

CLI: ``--root`` (repeatable) ``--out`` ``--json-out`` ``--max-examples``
``--dpr-cap`` ``--max-viewport`` ``--quiet``. rc: 0 no findings (advisories
are PASS), 1 >= 1 finding, 2 input law (missing root / no HTML,
``--max-examples`` < 1, ``--dpr-cap`` <= 0, ``--max-viewport`` < 320, output
path inside a scanned root). Deterministic byte output; zero writes under
scanned trees.
"""
import argparse
import json
import os
import re
import sys
from html.parser import HTMLParser

TOOL = "check_img_srcset_descriptor_cli.py"
VERSION = "1.0.0"
SCHEMA = "l3-portfolio/srcset-sizes-pairing/v1"

ANCHOR_VIEWPORTS = (320, 375, 768, 1024, 1440, 1920)
LENGTH_RE = re.compile(r"^(\d+(?:\.\d+)?)(px|vw|rem|em|%)$", re.I)
COND_MAXW = re.compile(r"^\(\s*max-width\s*:\s*(\d+(?:\.\d+)?)(px|rem|em)\s*\)$", re.I)
COND_MINW = re.compile(r"^\(\s*min-width\s*:\s*(\d+(?:\.\d+)?)(px|rem|em)\s*\)$", re.I)
UNIT_PX = {"px": 1.0, "rem": 16.0, "em": 16.0}


class Gather(HTMLParser):
    def __init__(self):
        HTMLParser.__init__(self, convert_charrefs=True)
        self.rows = []

    def handle_starttag(self, tag, attrs):
        if tag not in ("img", "source", "link"):
            return
        a = {str(k).lower(): v for k, v in attrs if v is not None}
        if "srcset" not in a and "sizes" not in a:
            return
        rel = (a.get("rel") or "").lower()
        kind = "link" if tag == "link" else tag
        self.rows.append({"tag": kind, "icon": "icon" in rel,
                          "srcset": a.get("srcset"), "sizes": a.get("sizes"),
                          "line": self.getpos()[0]})


def split_top(text, sep=","):
    out, buf, depth, q = [], [], 0, None
    for ch in text:
        if q:
            buf.append(ch)
            if ch == q:
                q = None
        elif ch in "\"'":
            q = ch
            buf.append(ch)
        elif ch == "(":
            depth += 1
            buf.append(ch)
        elif ch == ")":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif ch == sep and depth == 0:
            out.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    out.append("".join(buf))
    return out


def parse_srcset(value):
    """[(url, kind, w)] kind in w/x/none/bad; comma-URLs flagged kind='comma'."""
    cands = []
    for part in split_top(value or ""):
        body = part.strip()
        if not body:
            continue
        bits = body.split()
        url, desc = bits[0], "".join(bits[1:]).strip()
        if "," in url or url.lower().startswith("data:"):
            cands.append((url, "comma", None))
            continue
        low = desc.lower()
        if not desc:
            cands.append((url, "none", None))
        elif low.endswith("w") and _num(low[:-1]):
            cands.append((url, "w", float(low[:-1])))
        elif low.endswith("x") and _num(low[:-1]):
            cands.append((url, "x", float(low[:-1])))
        else:
            cands.append((url, "bad", None))
    return cands


def _num(text):
    try:
        return float(text) > 0
    except ValueError:
        return False


def parse_sizes(value):
    """[(cond|None, val|None, opaque)] — cond None for a bare default item."""
    items = []
    for raw in split_top(value or ""):
        txt = raw.strip()
        if not txt:
            continue
        if txt.lower() in ("auto", "any"):
            items.append((None, txt.lower(), True))
            continue
        cond, val = None, txt
        if txt.startswith("("):
            depth, i = 0, len(txt) - 1
            for j, ch in enumerate(txt):
                depth += (ch == "(") - (ch == ")")
                if depth == 0:
                    i = j
                    break
            head, val = txt[:i + 1], txt[i + 1:].strip()
            if depth != 0 or not val:
                items.append((None, txt, True))
                continue
            cond = head
        items.append((cond, val, False))
    return items


def cond_opaque(cond):
    """True when a condition carries features this parser cannot evaluate."""
    for t in [x.strip() for x in re.split(r"\band\b", cond or "", flags=re.I)]:
        if not t or t.lower() in ("all", "screen"):
            continue
        if not (COND_MAXW.match(t) or COND_MINW.match(t)):
            return True
    return False


def cond_vpx(cond):
    """Viewport thresholds appearing in a condition, in px."""
    out = []
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(px|rem|em)", cond or ""):
        out.append(int(round(float(m.group(1)) * UNIT_PX[m.group(2)])))
    return out


def match(cond, vp):
    """True/False for a (max|min-width) conjunction; None = opaque."""
    if cond is None:
        return True
    terms = [t.strip() for t in re.split(r"\band\b", cond, flags=re.I)]
    saw = False
    for t in terms:
        if not t or t.lower() in ("all", "screen"):
            continue
        m = COND_MAXW.match(t)
        if m:
            n = float(m.group(1)) * UNIT_PX[m.group(2)]
            saw = True
            if vp > n:
                return False
            continue
        m = COND_MINW.match(t)
        if m:
            n = float(m.group(1)) * UNIT_PX[m.group(2)]
            saw = True
            if vp < n:
                return False
            continue
        return None
    return True if saw else None


def width_px(val, vp):
    """Demand in device-independent px for a source-size value at vp."""
    m = LENGTH_RE.match(val or "")
    if not m:
        return None
    n, unit = float(m.group(1)), m.group(2).lower()
    if unit == "vw":
        return vp * n / 100.0
    if unit == "%":
        return None
    return n * UNIT_PX.get(unit, 1.0)


def sweep(cond_items, max_viewport):
    vps = set(ANCHOR_VIEWPORTS) | {320, max_viewport}
    for it in cond_items:
        for v in cond_vpx(it[0]):
            vps.update({v - 1, v, v + 1})
    return sorted(v for v in vps if 200 <= v <= max_viewport)


def first_match(items, vp):
    for idx, (cond, _val, opaque) in enumerate(items):
        r = True if opaque else match(cond, vp)
        if r:
            return idx
    return None


def scan(roots, dpr_cap=2.0, max_viewport=3840):
    findings, advisories = [], []
    census = {"elements": 0, "srcset_pairs": 0, "link_sizes": 0,
              "srcset_no_sizes": 0, "sizes_without_srcset": 0,
              "bad_descriptors": 0, "density_only": 0,
              "opaque_conditions": 0, "unbounded_values": 0}

    def note(bucket, code, rel, line, detail, stat):
        row = {"code": code, "file": rel, "line": line,
               "detail": detail, "stat": stat[:160]}
        (findings if bucket == "f" else advisories).append(row)

    for root in roots:
        for dirpath, dirnames, names in os.walk(root):
            dirnames.sort()
            for name in sorted(names):
                if not name.lower().endswith((".html", ".htm")):
                    continue
                path = os.path.join(dirpath, name)
                rel = os.path.relpath(path)
                try:
                    html = open(path, encoding="utf-8", errors="replace").read()
                except OSError:
                    continue
                g = Gather()
                g.feed(html)
                for row in g.rows:
                    census["elements"] += 1
                    line = row["line"]
                    if row["tag"] == "link":
                        if row["sizes"] or row["srcset"]:
                            census["link_sizes"] += 1
                        continue
                    ss, sz = row["srcset"], row["sizes"]
                    if ss is not None and sz is None:
                        census["srcset_no_sizes"] += 1
                    if sz is not None and ss is None:
                        census["sizes_without_srcset"] += 1
                        continue
                    if ss is None:
                        continue
                    cands = parse_srcset(ss)
                    widths = sorted(c[2] for c in cands if c[1] == "w")
                    xs = [c for c in cands if c[1] == "x"]
                    census["bad_descriptors"] += sum(1 for c in cands
                                                     if c[1] == "bad")
                    for url, kind, _w in cands:
                        if kind == "comma":
                            note("a", "A3", rel, line,
                                 "candidate URL contains a comma; the srcset "
                                 "parser splits on ASCII commas and cuts it",
                                 url)
                    if not sz:
                        continue
                    census["srcset_pairs"] += 1
                    if not widths and xs:
                        census["density_only"] += 1
                        note("a", "A2", rel, line,
                             "sizes declared but srcset is density-only (x) — "
                             "UA ignores sizes without width descriptors", sz)
                        continue
                    if not widths:
                        continue
                    items = parse_sizes(sz)
                    structural = any(it[2] for it in items) or \
                        any(cond_opaque(it[0]) for it in items if it[0])
                    if structural:
                        census["opaque_conditions"] += 1
                    if items and items[-1][0] is not None:
                        note("f", "F2", rel, line,
                             "last sizes item %r still carries a media "
                             "condition — no unconditional default; unmatched "
                             "viewports fall back to 100vw"
                             % items[-1][0], sz)
                    bounded = all(width_px(it[1], 1000) is not None
                                  for it in items if not it[2])
                    if structural or not bounded or not items:
                        if not bounded:
                            census["unbounded_values"] += 1
                        continue
                    vps = sweep(items, max_viewport)
                    reachable = set()
                    for vp in vps:
                        idx = first_match(items, vp)
                        if idx is not None:
                            reachable.add(idx)
                    for idx, (cond, val, _op) in enumerate(items):
                        if idx not in reachable:
                            note("f", "F1", rel, line,
                                 "sizes item %d %s is never first-match across "
                                 "a %d-viewport sweep (first-match-wins "
                                 "cascade shadows it)"
                                 % (idx + 1, cond or val, len(vps)), sz)
                    demands = []
                    for vp in vps:
                        idx = first_match(items, vp)
                        if idx is None:
                            demands.append(float(vp))  # 100vw fallback
                        else:
                            w = width_px(items[idx][1], vp)
                            if w is None:
                                demands = None
                                break
                            demands.append(w)
                    if not demands:
                        continue
                    peak = max(demands)
                    need = peak * dpr_cap
                    if widths[-1] + 1e-9 < need:
                        note("f", "F3", rel, line,
                             "largest w is %g but sizes demands %.0f CSS px "
                             "x dpr-cap %.1f = %.0f — every candidate "
                             "upscales" % (widths[-1], peak, dpr_cap, need),
                             sz)
                    else:
                        ok = next(k for k, w in enumerate(widths)
                                  if w >= need - 1e-9)
                        for k in range(ok + 1, len(widths)):
                            note("a", "A1", rel, line,
                                 "%gw can never be selected (peak demand "
                                 "%.0f px x %.1f dpr = %.0f is already "
                                 "covered by the smaller-sufficient %gw)"
                                 % (widths[k], peak, dpr_cap, need,
                                    widths[ok]), sz)
    order = lambda r: (r["file"], r["line"], r["code"])
    return sorted(findings, key=order), sorted(advisories, key=order), census


def render_md(findings, advisories, census, totals, rc):
    L = ["# srcset x sizes pairing (W211)", ""]
    L.append("schema `%s` v%s · read-only stdlib · img+source, first-match-wins "
             "cascade + width band" % (SCHEMA, VERSION))
    L.append("")
    L.append("|census|value|")
    L.append("|---|---|")
    for k in sorted(census):
        L.append("|%s|%s|" % (k, census[k]))
    L.append("")
    L.append("**Findings:** %d  |  **Advisories:** %d  |  **rc:** %d"
             % (totals["findings"], totals["advisories"], rc))
    L.append("")
    for r in findings:
        L.append("- (%s) %s:%d %s" % (r["code"], r["file"], r["line"],
                                      r["detail"]))
    for r in advisories:
        L.append("- (%s) %s:%d %s" % (r["code"], r["file"], r["line"],
                                      r["detail"]))
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="W211 srcset x sizes pairing "
                                 "validator (read-only stdlib)")
    ap.add_argument("--root", action="append", default=None)
    ap.add_argument("--out")
    ap.add_argument("--json-out")
    ap.add_argument("--max-examples", type=int, default=20)
    ap.add_argument("--dpr-cap", type=float, default=2.0)
    ap.add_argument("--max-viewport", type=int, default=3840)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    roots = args.root or ["site"]

    def bail(msg):
        sys.stderr.write("%s: error: %s\n" % (TOOL, msg))
        return 2

    if args.max_examples < 1:
        return bail("--max-examples must be >= 1")
    if args.dpr_cap <= 0:
        return bail("--dpr-cap must be > 0")
    if args.max_viewport < 320:
        return bail("--max-viewport must be >= 320")
    for r in roots:
        if not os.path.isdir(r):
            return bail("root not a directory: %s" % r)
    any_html = False
    for r in roots:
        for _d, _n, names in os.walk(r):
            if any(n.lower().endswith((".html", ".htm")) for n in names):
                any_html = True
                break
    if not any_html:
        return bail("no HTML under roots: %s" % ", ".join(roots))
    scanned = [os.path.abspath(r) for r in roots]
    for out in (args.out, args.json_out):
        if out:
            ab = os.path.abspath(out)
            if any(ab == s or ab.startswith(s + os.sep) for s in scanned):
                return bail("output path inside scanned root: %s" % out)

    findings, advisories, census = scan(roots, args.dpr_cap, args.max_viewport)
    totals = {"findings": len(findings), "advisories": len(advisories),
              "F1": sum(1 for f in findings if f["code"] == "F1"),
              "F2": sum(1 for f in findings if f["code"] == "F2"),
              "F3": sum(1 for f in findings if f["code"] == "F3"),
              "A1": sum(1 for a in advisories if a["code"] == "A1"),
              "A2": sum(1 for a in advisories if a["code"] == "A2"),
              "A3": sum(1 for a in advisories if a["code"] == "A3")}
    rc = 1 if findings else 0
    payload = {"tool": TOOL, "version": VERSION, "schema": SCHEMA,
               "roots": roots, "dpr_cap": args.dpr_cap,
               "max_viewport": args.max_viewport, "exit_code": rc,
               "totals": totals, "census": census,
               "findings": findings[:args.max_examples],
               "findings_total": len(findings),
               "advisories": advisories[:args.max_examples],
               "advisories_total": len(advisories)}
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=1, sort_keys=True)
            fh.write("\n")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(render_md(payload["findings"], payload["advisories"],
                               census, totals, rc))
    if not args.quiet:
        print("W211 srcset-sizes pairing: elements=%d pairs=%d findings=%d "
              "(F1=%d F2=%d F3=%d) advisories=%d rc=%d"
              % (census["elements"], census["srcset_pairs"], totals["findings"],
                 totals["F1"], totals["F2"], totals["F3"],
                 totals["advisories"], rc))
    return rc


if __name__ == "__main__":
    sys.exit(main())
