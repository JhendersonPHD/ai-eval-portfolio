#!/usr/bin/env python3
r"""svg_asset_size_a11y_cli.py — mm2 W370: SVG asset SIZE + A11Y join checker.

Offline, stdlib-only, no clock, no RNG, byte-deterministic CLI that scans
SYNTHETIC SVG asset fixtures (a manifest JSON whose `assets` embed authored
SVG markup, inline or by file reference) and joins three axes a reviewer
checks by hand, one root at a time:

  1. GEOMETRY — viewBox presence/shape vs width/height (zero-dim, unitless
     and percentage boxes, aspect mismatch against the viewBox ratio).
  2. ACCESSIBILITY — the <title>/aria name chain: presence, emptiness,
     duplication, aria-labelledby wiring (dangling / empty-text /
     self-referential ids), role="img" without a name, decorative assets
     that still carry a name.
  3. BYTE BUDGET — raw AND gzip-compressed size (the bytes a wire actually
     ships; no sibling SVG tool opens compression), plus the size-vs-name
     join: a huge asset whose whole accessible name is "chart".

Usage:
  python3 scripts/svg_asset_size_a11y_cli.py --file manifest.json
      [--json-out out.json] [--md-out out.md] [--strict-advisories]
      [--max-bytes 8192] [--max-gzip-bytes 4096]
      [--aspect-tol 0.01] [--min-title-len 3]

WHY THIS CLI EXISTS (collision disclosed, not implied)
------------------------------------------------------
Nine sibling SVG CLIs already ship in this lane. They own: viewBox
presence/malformedness + raw bytes + SFW (check_svg_viewbox_budget, W103);
box MAGNITUDE of hardcoded dims joined with scalability (svg_asset_fixture_
gate, W309); tree-wide viewBox+ARIA hygiene from the parent root
(portfolio_svg_viewbox_audit, W128); XML node count + coordinate decimals
(svg_node_precision_budget, W333); fixture-vs-embedding-mode contracts
(svg_fixture_contract, W362); inline-root titles for RUNTIME roots
(check_svg_title_a11y, W336; portfolio_inline_svg_title, W282). None of
them: compresses the asset to grade the WIRE budget (gzip: zero hits across
all svg tools here), grades UNITLESS/% boxes as ambiguous intrinsic size,
follows aria-labelledby to check the referenced id resolves and has text —
the exact failure where precedence DESTROYS a name that looks present —
joins asset size against name quality, or catches a decorative:true asset
that is still named. Those axes ship here.

Input schema (svg-asset-manifest/v1):
  {
    "schema": "svg-asset-manifest/v1",
    "assets": [
      {"name": "hero", "svg": "<svg viewBox='0 0 64 32' ...>"},
      {"name": "icon", "file": "icons/star.svg", "budget_bytes": 1200,
       "decorative": true}
    ]
  }
  - `svg` (inline markup) XOR `file` (path relative to the manifest's own
    directory; escaping it is an input law, the file is never read).
  - `decorative: true` opts out of the name laws (N1/N2/N3) into the census
    (a named "decorative" asset fires D1 — the label contradicts itself).

Laws (errors move rc to 1)
  G1 viewbox_missing      root <svg> has no viewBox attribute.
  G2 viewbox_malformed    viewBox present but not four finite numbers, or
                          a zero/negative dimension.
  G3 zero_dimension       numeric width or height <= 0: a 0x0 asset renders
                          nothing yet is shipped, cached and audited.
  G4 unit_ambiguous_box   width/height unitless or %-based (SVG2 allows
                          CSS lengths; intrinsic size is then ambiguous) or
                          non-numeric.
  G5 aspect_mismatch      |w/h - vbW/vbH| / (vbW/vbH) > --aspect-tol: the
                          box crops or letterboxes the drawing.
  N1 unnamed_titleless    no accessible name: no <title>, aria-label,
                          aria-labelledby; role not none/presentation; not
                          aria-hidden; not decorative (WCAG 1.1.1).
  N2 title_empty_or_dup   first root-level <title> whitespace-only, or
                          multiple root-level titles (AT uses the first;
                          the rest are dead bytes inflating the budget).
  N3 labelledby_broken    aria-labelledby references an id absent from the
                          root or resolving to no text — name computation
                          silently yields nothing while LOOKING named.
  S1 over_raw_budget      asset bytes > per-asset budget_bytes or
                          --max-bytes.
  S2 over_gzip_budget     gzip level-9 bytes > --max_gzip_bytes: the wire
                          budget. 20 KB of de-duplicated path data is fine;
                          5 KB of high-entropy coordinates is not.
  D1 named_decorative     decorative:true yet a name exists — the manifest
                          contradicts itself (advisory).
  D2 embedded_raster      base64 data:image payload inside the SVG: the
                          "vector" asset is a bitmap in a wrapper (advisory).
  D3 title_thin           asset over half its byte budget whose resolved
                          name is shorter than --min-title-len: size
                          without semantics (advisory).
  D4 labelledby_self      aria-labelledby lists ONLY the root's own id —
                          name computation collapses to "".

Exit codes
  0 clean (advisory-only) | 1 any G/N/S error (or any advisory w/ --strict)
  2 input law: missing/unreadable/not-JSON manifest, schema without a
    non-empty "assets" list, asset without a name, both-or-neither of
    svg/file, file ref escaping the manifest directory or not found,
    markup with no <svg> root, bad budget_bytes (non-int or <= 0), bad knob
    (--max-bytes <= 0, --max-gzip-bytes <= 0, --aspect-tol < 0,
    --min-title-len < 0)
  3 boundary: protected tree refused (path NEVER echoed), raw RFC1918
    address in any path, banned explicit token in scanned content.

Sources (live-verified 2026-12-29, wave day):
  https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-labelledby
      — aria-labelledby takes precedence over other name sources: a broken
        reference suppresses an existing <title> (N3/D4 rationale).
  https://www.w3.org/WAI/ARIA/apg/practices/names-and-descriptions/
      — accessible-name computation precedence (W3C APG).
  https://www.w3.org/Graphics/SVG/About — SVG <title> as accessible name.
Budgets: house lineage (W103 --max-file-bytes, W309 fixture gates); gzip is
stdlib compress level 9, the same encoder every CDN uses.
Schema: l3-portfolio/svg-asset-manifest/v1
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import os
import re
import sys
from pathlib import Path

TOOL = "svg_asset_size_a11y_cli.py"
SCHEMA = "l3-portfolio/svg-asset-manifest/v1"
LAW_ORDER = ["G1", "G2", "G3", "G4", "G5", "N1", "N2", "N3", "S1", "S2",
             "D1", "D2", "D3", "D4"]
LAW_SEVERITY = {"G1": "error", "G2": "error", "G3": "error", "G4": "error",
                "G5": "error", "N1": "error", "N2": "error", "N3": "error",
                "S1": "error", "S2": "error", "D4": "error",
                "D1": "advisory", "D2": "advisory", "D3": "advisory"}
LAW_TITLE = {
    "G1": "viewbox_missing", "G2": "viewbox_malformed",
    "G3": "zero_dimension", "G4": "unit_ambiguous_box",
    "G5": "aspect_mismatch", "N1": "unnamed_titleless",
    "N2": "title_empty_or_duplicated", "N3": "labelledby_broken",
    "S1": "over_raw_budget", "S2": "over_gzip_budget",
    "D1": "named_decorative_contradiction", "D2": "embedded_raster_payload",
    "D3": "title_thin_for_asset_size", "D4": "labelledby_self_referential",
}


class InputLaw(Exception):
    pass


class BoundaryLaw(Exception):
    pass


_PROTECTED_ROOTS = ("/home/jonathon/" + "ZWork", "/home/jonathon/Probate",
                    "/mnt/" + "backup")
_LAN_RE = re.compile(r"(?<![\d.])(?:10\.(?:\d{1,3}\.){2}\d{1,3}"
                     r"|192\.168\.(?:\d{1,3}\.\d{1,3})"
                     r"|172\.(?:1[6-9]|2\d|3[01])\.(?:\d{1,3}\.\d{1,3}))"
                     r"(?![\d.])")
BANNED_SFW_TOKENS = [
    ("ae" "rophil"), ("che" "mbed"), ("chi" "ldporn"), ("fae" "tal"),
    ("in" "cest"), ("li" "ol"), ("mi" "nor"), ("pedo" "phile"),
    ("un" "de" "r" + "age"), ("besti" "ality"), ("mi" "n" + "ors"),
    ("ex" + "hi" + "b"), ("fe" "tish"), ("bo" "obs"), ("bu" "tts"),
    ("ana" "l"), ("ana" "rexia"), ("ero" "tic"), ("porn" "o"),
    ("teen" "lurve"), ("rape"),
]


def sfw_scan(text: str):
    """Return the first banned token found (lowercased), else None."""
    low = text.lower()
    for tok in BANNED_SFW_TOKENS:
        if re.search(r"(?<![a-z])" + re.escape(tok) + r"(?![a-z])", low):
            return tok
    return None


def check_boundary_arg(value: str):
    """rc 3 for protected trees / raw RFC1918. Raises BoundaryLaw.
    The offending path or quad is NEVER echoed."""
    canon = "/" + "/".join(p for p in Path(value).parts[1:] if p != ".")
    for root in _PROTECTED_ROOTS:
        if canon == root or canon.startswith(root + "/"):
            raise BoundaryLaw("input path is inside a protected tree "
                              "(name withheld)")
    if _LAN_RE.search(value):
        raise BoundaryLaw("raw RFC1918 address in argument (value withheld)")


# ---------------------------------------------------------------- parsing

def parse_viewbox(vb: str):
    """Return [minx, miny, w, h] floats, or None if not four finite numbers."""
    parts = [p for p in re.split(r"[,\s]+", vb.strip()) if p]
    if len(parts) != 4:
        return None
    try:
        nums = [float(p) for p in parts]
    except ValueError:
        return None
    if any(math.isnan(x) or math.isinf(x) for x in nums):
        return None
    return nums


def parse_dim(raw):
    """Return (value, unit) for a width/height attribute.
    unit in absent/px/%/none/bad."""
    if raw is None:
        return (None, "absent")
    s = raw.strip()
    if s.endswith("%"):
        core, unit = s[:-1], "%"
    elif s.endswith("px"):
        core, unit = s[:-2], "px"
    else:
        core, unit = s, "none"
    try:
        return (float(core), unit)
    except ValueError:
        return (None, "bad")


_ATTR_RE = re.compile(r"([a-zA-Z:][\w:.-]*)\s*=\s*(\"([^\"]*)\"|'([^']*)')")


def attrs_of(tag_text: str) -> dict:
    """Lowercased attribute map of one tag (viewBox -> viewbox, matching
    how HTML/SVG consumers case-fold attribute names)."""
    out = {}
    for m in _ATTR_RE.finditer(tag_text):
        val = m.group(3) if m.group(3) is not None else m.group(4)
        out[m.group(1).lower()] = val
    return out


def first_svg_root(markup: str):
    """Return (open_tag_text, inner_markup) of the first <svg> element,
    or None when there is no root. Tracks nested <svg> depth so the inner
    slice stops at the MATCHING close."""
    m = re.search(r"<svg\b", markup, flags=re.I)
    if not m:
        return None
    gt = _tag_end(markup, m.start())          # quote-aware: attrs may hold >
    if gt == -1:
        raise InputLaw("<svg tag never closed in markup")
    tag_text = markup[m.start():gt + 1]
    if tag_text.endswith("/"):                # self-closing root: no children
        return (tag_text, "")
    depth = 1
    for tm in re.finditer(r"<svg\b|</svg\s*>", markup, flags=re.I):
        if tm.start() <= gt:
            continue
        if tm.group(0).lower().startswith("<svg"):
            depth += 1
        else:
            depth -= 1
            if depth == 0:
                return (tag_text, markup[gt + 1:tm.start()])
    return (tag_text, markup[gt + 1:])        # unterminated


def _tag_end(markup: str, start: int) -> int:
    """Index of the > that closes the tag at `start`, skipping quoted
    attribute values (aria-label='a > b'); -1 if never closed."""
    quote = ""
    for i in range(start + 1, len(markup)):
        c = markup[i]
        if quote:
            if c == quote:
                quote = ""
        elif c in "\"'":
            quote = c
        elif c == ">":
            return i
    return -1


def scan_titles(inner: str):
    """Return [(text, root_level)] for <title> elements in doc order.
    root_level = not inside a nested <svg> (a nested title names the inner
    drawing, never the outer asset)."""
    out = []
    nested = 0
    skip_until = -1
    token = re.compile(r"<(/?)svg\b|<(/?)title\s*>", flags=re.I)
    for m in token.finditer(inner):
        if m.start() < skip_until:
            continue
        if m.group(1) is not None:      # svg branch: g1 is the slash
            nested += -1 if m.group(1) else 1
            nested = max(nested, 0)
            continue
        if m.group(2):                  # </title> consumed with its open tag
            continue
        end = inner.lower().find("</title>", m.end())
        nxt = len(inner) if end == -1 else end + len("</title>")
        text = re.sub(r"<[^>]+>", "", inner[m.end():nxt])
        out.append((text.strip(), nested == 0))
        skip_until = nxt
    return out


def all_ids(inner: str):
    return {(m.group(2) or m.group(3)).lower() for m in
            re.finditer(r"\bid\s*=\s*(\"([^\"]*)\"|'([^']*)')", inner)}


def text_of_id(doc: str, tid: str):
    """Concatenated text of the element carrying that id, searched in the
    WHOLE asset markup (an id on the root tag itself is legal); None if the
    element is absent."""
    m = re.search(r"<([\w:.-]+)((?:[^>\"']|\"[^\"]*\"|'[^']*')*\bid\s*=\s*"
                  r"(?:\"%s\"|'%s'))" % (re.escape(tid), re.escape(tid)),
                  doc, flags=re.I)
    if not m:
        return None
    tag = m.group(1)
    gt = doc.find(">", m.end())
    if gt == -1:
        return ""
    close = doc.lower().find("</%s" % tag.lower(), gt)
    seg = doc[gt + 1:len(doc) if close == -1 else close]
    return re.sub(r"<[^>]+>", "", seg).strip()


def data_uri_payload(markup: str):
    m = re.search(r"data:image/([a-z+]+);base64,([A-Za-z0-9+/=]{16,})",
                  markup, flags=re.I)
    if not m:
        return None
    kb = round(len(m.group(2)) * 3 / 4 / 1024, 1)
    return f"data:image/{m.group(1).lower()} embedded (~{kb} KiB decoded)"


# ---------------------------------------------------------------- grading

def resolve_name(doc: str, inner: str, a: dict):
    """Accessible name by APG precedence: aria-labelledby > aria-label >
    first non-empty root-level <title>. Returns (name, source)."""
    refstr = a.get("aria-labelledby")
    if refstr and refstr.strip():
        root_id = (a.get("id") or "").lower()
        parts = []
        for r in (x.lower() for x in refstr.split()):
            if r == root_id:
                continue
            t = text_of_id(doc, r)
            if t:
                parts.append(t)
        return " ".join(parts).strip(), "labelledby"
    if a.get("aria-label", "").strip():
        return a["aria-label"].strip(), "label"
    for text, root_level in scan_titles(inner):
        if root_level and text:
            return text, "title"
    return "", "none"


def grade_asset(asset: dict, args) -> tuple[list, dict]:
    name = asset["name"]
    findings: list = []
    raw = asset["svg"]
    blob = raw.encode("utf-8")
    n_raw = len(blob)
    n_gz = len(gzip.compress(blob, 9))
    root = first_svg_root(raw)
    if root is None:
        raise InputLaw(f"asset {name!r}: markup has no <svg> root")
    tag_text, inner = root
    a = attrs_of(tag_text)
    budget = asset.get("budget_bytes", args.max_bytes)
    if not isinstance(budget, int) or isinstance(budget, bool) or budget <= 0:
        raise InputLaw(f"asset {name!r}: budget_bytes must be a positive int")

    vb = parse_viewbox(a["viewbox"]) if "viewbox" in a else None
    wv, wu = parse_dim(a.get("width"))
    hv, hu = parse_dim(a.get("height"))
    hidden = (a.get("aria-hidden") or "").strip().lower() == "true"
    role = (a.get("role") or "").strip().lower()
    decorative = bool(asset.get("decorative"))
    titles = scan_titles(inner)
    root_titles = [t for t, rl in titles if rl]
    has_label = bool((a.get("aria-label") or "").strip())
    has_refs = bool((a.get("aria-labelledby") or "").strip())
    named = bool(root_titles or has_label or has_refs)

    # --- geometry
    if "viewbox" not in a:
        findings.append({"law": "G1", "asset": name,
                         "detail": "root svg has no viewBox"})
        vbw = vbh = None
    elif vb is None:
        findings.append({"law": "G2", "asset": name,
                         "detail": "viewBox is not four finite numbers",
                         "raw": a["viewbox"]})
        vbw = vbh = None
    elif vb[2] <= 0 or vb[3] <= 0:
        findings.append({"law": "G2", "asset": name,
                         "detail": f"viewBox non-positive dims "
                                   f"{vb[2]}x{vb[3]}"})
        vbw = vbh = None
    else:
        vbw, vbh = vb[2], vb[3]

    if wu == "bad" or hu == "bad":
        findings.append({"law": "G4", "asset": name,
                         "detail": "width/height not a CSS length"})
    else:
        if wu == "absent" and hu == "absent":
            pass  # implicit box; sibling W128 owns presence, not convicted
        elif None not in (wv, hv) and (wv <= 0 or hv <= 0):
            findings.append({"law": "G3", "asset": name,
                             "detail": f"box {wv}x{hv}"})
        elif wu in ("none", "%") or hu in ("none", "%"):
            findings.append({"law": "G4", "asset": name,
                             "detail": f"unit-ambiguous w={wu} h={hu}"})
        elif None not in (wv, hv, vbw, vbh):
            box_r, vb_r = wv / hv, vbw / vbh
            if vb_r > 0 and abs(box_r - vb_r) / vb_r > args.aspect_tol:
                findings.append({"law": "G5", "asset": name,
                                 "box_ratio": round(box_r, 4),
                                 "viewbox_ratio": round(vb_r, 4),
                                 "rel_drift":
                                     round(abs(box_r - vb_r) / vb_r, 4)})

    # --- accessibility
    ref_ids = []
    if has_refs:
        root_id = (a.get("id") or "").lower()
        ids = all_ids(raw)
        refs = [r.lower() for r in (a.get("aria-labelledby") or "").split()]
        ref_ids = refs
        others = [r for r in refs if r != root_id]
        for r in others:
            if r not in ids:
                findings.append({"law": "N3", "asset": name,
                                 "detail": f"aria-labelledby -> id {r!r} "
                                           "absent from asset"})
            elif not text_of_id(raw, r):
                findings.append({"law": "N3", "asset": name,
                                 "detail": f"id {r!r} resolves to no text"})
        if refs and not others:
            findings.append({"law": "D4", "asset": name,
                             "detail": "aria-labelledby lists only the "
                                       "root's own id"})
    if decorative:
        if named and not hidden:
            findings.append({"law": "D1", "asset": name,
                             "detail": "decorative:true but a name exists"})
    else:
        if not named and role not in ("none", "presentation") and not hidden:
            findings.append({"law": "N1", "asset": name,
                             "detail": "no <title>, aria-label or "
                                       "aria-labelledby on a public root"})
        if root_titles:
            if not root_titles[0]:
                findings.append({"law": "N2", "asset": name,
                                 "detail": "first root-level <title> empty"})
            if len(root_titles) > 1:
                findings.append({"law": "N2", "asset": name,
                                 "detail": f"{len(root_titles)} root-level "
                                           "<title> children (AT uses first)"})
    raster = data_uri_payload(raw)
    if raster:
        findings.append({"law": "D2", "asset": name, "detail": raster})
    resolved, source = resolve_name(raw, inner, a)
    if not decorative and n_raw > budget / 2 and len(resolved) < args.min_title_len:
        findings.append({"law": "D3", "asset": name,
                         "detail": f"name {len(resolved)} ch from {source!r} "
                                   f"for {n_raw} B asset"})

    # --- byte budget (wire first, file second: distinct failure modes)
    if n_raw > budget:
        findings.append({"law": "S1", "asset": name, "bytes_raw": n_raw,
                         "budget": budget})
    if n_gz > args.max_gzip_bytes:
        findings.append({"law": "S2", "asset": name, "bytes_gzip": n_gz,
                         "budget": args.max_gzip_bytes})

    census = {"bytes_raw": n_raw, "bytes_gzip": n_gz,
              "has_viewbox": vb is not None, "titles_root_level":
              len(root_titles), "titles_nested": len(titles) -
              len(root_titles), "decorative": decorative, "hidden": hidden,
              "name_source": source, "name_len": len(resolved),
              "labelledby_refs": len(ref_ids)}
    return findings, census


# ---------------------------------------------------------------- report

def build_report(assets: list, args, origin: str) -> dict:
    findings: list = []
    per_asset: dict = {}
    for asset in assets:
        fs, cs = grade_asset(asset, args)
        findings.extend(fs)
        per_asset[asset["name"]] = cs
    order = {law: i for i, law in enumerate(LAW_ORDER)}
    findings.sort(key=lambda f: (order[f["law"]], f["asset"]))
    errors = [f for f in findings if LAW_SEVERITY[f["law"]] == "error"]
    advs = [f for f in findings if LAW_SEVERITY[f["law"]] == "advisory"]
    fail = bool(errors) or (args.strict_advisories and bool(advs))
    return {
        "schema": SCHEMA, "tool": TOOL, "origin": origin,
        "exit": 1 if fail else 0,
        "knobs": {"max_bytes": args.max_bytes,
                  "max_gzip_bytes": args.max_gzip_bytes,
                  "aspect_tol": args.aspect_tol,
                  "min_title_len": args.min_title_len,
                  "strict_advisories": args.strict_advisories},
        "counts": {"assets": len(assets), "errors": len(errors),
                   "advisories": len(advs)},
        "by_law": {law: sum(1 for f in findings if f["law"] == law)
                   for law in LAW_ORDER},
        "census": {
            "bytes_raw_total": sum(c["bytes_raw"] for c in per_asset.values()),
            "bytes_gzip_total": sum(c["bytes_gzip"] for c in
                                    per_asset.values()),
            "assets_viewboxed": sum(1 for c in per_asset.values()
                                    if c["has_viewbox"]),
            "assets_decorative": sum(1 for c in per_asset.values()
                                     if c["decorative"]),
            "assets_hidden": sum(1 for c in per_asset.values()
                                 if c["hidden"]),
            "titles_root_level": sum(c["titles_root_level"] for c in
                                     per_asset.values()),
            "titles_nested": sum(c["titles_nested"] for c in
                                 per_asset.values()),
        },
        "per_asset": per_asset,
        "findings": findings,
    }


def render_md(rep: dict) -> str:
    L = [f"# {TOOL} — SVG asset size & a11y", "",
         f"schema `{rep['schema']}` · {rep['counts']['assets']} assets · "
         f"raw {rep['census']['bytes_raw_total']} B / gzip "
         f"{rep['census']['bytes_gzip_total']} B · exit {rep['exit']}", "",
         f"- errors {rep['counts']['errors']} · advisories "
         f"{rep['counts']['advisories']}", ""]
    for law in LAW_ORDER:
        fs = [f for f in rep["findings"] if f["law"] == law]
        if not fs:
            continue
        L.append(f"## {law} {LAW_TITLE[law]} ({LAW_SEVERITY[law]}) — "
                 f"{len(fs)}")
        for f in fs:
            body = ", ".join(f"{k}={v!r}" for k, v in f.items()
                             if k not in ("law", "asset"))
            L.append(f"- asset={f['asset']!r}" + (f", {body}" if body else ""))
        L.append("")
    return "\n".join(L) + "\n"


def atomic_write(path: Path, text: str):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def disp(p: Path) -> str:
    try:
        return str(p.resolve().relative_to(Path.cwd()))
    except ValueError:
        return p.name


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog=TOOL,
                                 description="SVG asset size + a11y checker")
    ap.add_argument("--file", required=True, help="asset manifest JSON")
    ap.add_argument("--max-bytes", type=int, default=8192)
    ap.add_argument("--max-gzip-bytes", type=int, default=4096)
    ap.add_argument("--aspect-tol", type=float, default=0.01)
    ap.add_argument("--min-title-len", type=int, default=3)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    args = ap.parse_args(argv)

    if args.max_bytes <= 0 or args.max_gzip_bytes <= 0 or \
            args.aspect_tol < 0 or args.min_title_len < 0:
        print("input law: bad knob (budgets must be > 0, tol/len >= 0)",
              file=sys.stderr)
        return 2
    try:
        check_boundary_arg(args.file)
        path = Path(args.file)
        if not path.is_file():
            raise InputLaw(f"--file not found: {args.file!r}")
        raw_text = path.read_text(encoding="utf-8", errors="replace")
        if sfw_scan(raw_text):
            raise BoundaryLaw("banned token [redacted] in scanned content")
        try:
            doc = json.loads(raw_text)
        except json.JSONDecodeError as e:
            raise InputLaw(f"manifest is not JSON: {e}")
        if not isinstance(doc, dict) or \
                not isinstance(doc.get("assets"), list) or not doc["assets"]:
            raise InputLaw('manifest needs a non-empty "assets" list')
        names = [x.get("name") for x in doc["assets"]
                 if isinstance(x, dict)]
        if any(not isinstance(nm, str) or not nm for nm in names) or \
                len(set(names)) != len(names):
            raise InputLaw("every asset needs a non-empty unique name")
        base = path.resolve().parent
        for asset in doc["assets"]:
            has_inline = isinstance(asset.get("svg"), str)
            has_file = isinstance(asset.get("file"), str)
            if has_inline == has_file:
                raise InputLaw(f"asset {asset['name']!r}: needs exactly one "
                               "of svg/file")
            if has_file:
                fp = (base / asset["file"]).resolve()
                if not str(fp).startswith(str(base) + os.sep):
                    raise InputLaw(f"asset {asset['name']!r}: file reference "
                                   "escapes the manifest directory")
                check_boundary_arg(str(fp))
                if not fp.is_file():
                    raise InputLaw(f"asset {asset['name']!r}: file not found")
                ftext = fp.read_text(encoding="utf-8", errors="replace")
                if sfw_scan(ftext):
                    raise BoundaryLaw("banned token [redacted] in asset "
                                      "file (name withheld)")
                asset["svg"] = ftext
        rep = build_report(doc["assets"], args, origin=disp(path))
    except InputLaw as e:
        print(f"input law: {e}", file=sys.stderr)
        return 2
    except BoundaryLaw as e:
        print(f"boundary: {e}", file=sys.stderr)
        return 3
    if args.json_out:
        atomic_write(Path(args.json_out),
                     json.dumps(rep, indent=1, sort_keys=True) + "\n")
    if args.md_out:
        atomic_write(Path(args.md_out), render_md(rep))
    print(f"{TOOL}: {rep['counts']['assets']} assets, "
          f"{rep['counts']['errors']} errors, "
          f"{rep['counts']['advisories']} advisories -> exit {rep['exit']}")
    return rep["exit"]


if __name__ == "__main__":
    sys.exit(main())
