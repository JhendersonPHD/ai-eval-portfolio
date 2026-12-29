#!/usr/bin/env python3
"""svg_chart_title_aspect_lint_cli.py — W344 (mm2, 2026-12-28): per-SVG JOIN of
label SEMANTICS and declared GEOMETRY, over standalone ``*.svg`` files AND
inline ``<svg>`` roots, in one pass. Read-only, pure stdlib, offline, no clock
in the law set, byte-deterministic apart from ``generated_at_utc``.

THE GAP THIS CLI OWNS
---------------------
Twenty-two SVG tools exist in this repo and each grades exactly ONE axis, on
ONE substrate:

  * ``check_svg_charts.py`` (et6 W289) — standalone ``.svg`` files, bare
    EXISTENCE of title / desc / viewBox. It never reads the text of a title,
    never asks whether the title is the FIRST child, never compares a box to
    its viewBox, and files ``missing_desc`` on a decorative favicon-sized
    glyph that has no data to describe.
  * ``check_svg_viewbox_aspect_cli.py`` (W213) — INLINE roots only (its own
    docstring hands standalone files to W289), ratio of viewBox vs the
    declared box, F1/F2/F3. It is geometry-blind to labels and label-blind
    to geometry: a squashed chart with a perfect title is F1-reported here
    and invisible to W289, which cannot see ratio at all.
  * ``svg_asset_fixture_gate_cli.py`` (W309) — standalone files, MAGNITUDE of
    the hardcoded box + scalability + name presence. Zero ratio maths (its
    ``A2`` literally files the aspect axis as someone else's).
  * ``check_inline_svg_a11y.py`` (W175), ``svg_role_title_conformance_cli.py``
    (W195), ``check_svg_title_accessibility.py`` (W209),
    ``portfolio_inline_svg_title_cli.py`` (W282), ``svg_name_quality_cli.py``
    (W485), ``check_svg_title_a11y.py`` (W336), ``svg_viewport_box_consistency_cli.py``
    (W339) — all INLINE-HTML substrates (resolved CSS box, runtime-JS roots,
    name agreement, declaration contradictions). ``check_svg_a11y_labels.py``
    is name-existence across a file's two sides (embedded title vs ``<img
    alt>``). None of them reads a standalone ``.svg`` root's LABEL TEXT.

So for the 16 standalone chart files under ``site/`` the lane asks only "does
a title exist" — while for inline roots it asks eight semantic questions, and
the substrates never share one report. Measured on this site (see the W344
dogfood in ``reports/W344-SVG-TITLE-ASPECT.json``): the geometry side is
QUIET by design — matplotlib writes the same fractional value into both the
viewBox and the pt box, so declared drift is 0% and integer-device rounding
drift is <=0.09% on all 16 files, under the 2% default. The label side is not:
``cs14-latency.svg`` names itself with ``aria-label`` only and ships 5
primitives + 3 axis labels with no ``<desc>`` (S5), ``favicon.svg`` is neither
named nor suppressed (A1), and 54 of the 200 inline roots are data-bearing
charts announced as a bare title with no description of the data (S5).

Laws (per SVG ROOT, both substrates):

  S1 root_img_unnamed        an explicit img-family role (img /
                             graphics-document / graphics-symbol) with NO name
                             source — no descendant ``<title>`` text, no
                             ``aria-label``, no resolvable ``aria-labelledby``.
                             ACT rule 7d6734 / axe svg-img-alt.
  S2 title_not_first_child   the root has a ``<title>`` but the title is not
                             the first ELEMENT child. AT announces the first
                             child contents in document order; a title after
                             ``<defs>``/``<rect>`` is skipped by Safari/VO.
  S3 labelledby_unsound      ``aria-labelledby`` references ids that are
                             absent from the document, or that resolve to
                             elements which are not title / desc / text — the
                             computed name is empty or reads as garbage.
  S4 generic_title           root title text is a non-name: blank-ish, fewer
                             than ``--min-title`` chars, in the stopword set
                             (image/chart/graph/svg/untitled/logo/icon/
                             diagram/figure/placeholder), or equal to the
                             filename stem (so the "name" repeats the URL).
  S5 chart_without_desc      a DATA-BEARING root (>= ``--min-shapes`` graphic
                             primitives, or shapes + ``<text>`` labels) has a
                             name but no non-empty ``<desc>``: the screen
                             reader announces "bar chart" and nothing about
                             the data. W289 files this on every svg blindly;
                             here it is conditioned on the root carrying data.
  S6 aspect_mismatch         normalised ``width``/``height`` ratio differs
                             from the ``viewBox`` ratio by more than
                             ``--tol``, with the crop policy named:
                             ``preserveAspectRatio=none`` => the data is
                             STRETCHED non-uniformly; meet/slice (or absent)
                             => letterbox dead space. Either way the chart's
                             geometry no longer matches its own axes.
  S7 aspect_rounding_drift   the ratio AGREES as declared but DISAGREES once
                             each side is rounded to whole device pixels
                             (fractional ``pt``/``mm`` boxes). This is the
                             defect S6 cannot see and W309 does not compute.
  S8 par_none_on_chart       ``preserveAspectRatio="none"`` on a data-bearing
                             root: circles become ellipses, 45-degree series
                             change slope, gridlines leave the plot box.

Advisories (never errors, ``--strict-advisories`` promotes them):

  A1 decorative_undeclared   no role, no aria-*, no title, no desc — the file
                             is neither announced nor suppressed (W175/W282
                             own this axis for INLINE roots; here standalone).
  A2 missing_viewbox         no parseable viewBox — no intrinsic ratio, so S6/
                             S7 cannot run (W289 files it as an error; this
                             CLI stays advisory to avoid double-owning).
  A3 relative_only_box       width or height is a percentage: box ratio is
                             not intrinsic (W309 A1 owns it for files).

rc: 0 clean · 1 >=1 error finding (or advisory with --strict-advisories) ·
2 input/usage law (missing root, nothing scannable, tol out of range,
min-shapes < 1, --out inside a scanned root) · 3 guarded boundary (a scanned
or output path escapes into a protected tree — reported by NAME COUNT ONLY,
never echoed).

Usage:
  python3 scripts/svg_chart_title_aspect_lint_cli.py --root site --json-out \
      reports/W344-SVG-TITLE-ASPECT.json --md-out reports/W344-SVG-TITLE-ASPECT.md
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/svg-chart-title-aspect-lint/v1"

ERROR_LAWS = ("S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8")
ADVISORY_LAWS = ("A1", "A2", "A3")
LAW_TEXT = {
    "S1": "explicit img role with no accessible name",
    "S2": "<title> is not the first element child of the root",
    "S3": "aria-labelledby dangles or targets a non-title/non-desc element",
    "S4": "root <title> text is a generic non-name",
    "S5": "data-bearing root has a name but no non-empty <desc>",
    "S6": "declared box ratio disagrees with the viewBox ratio",
    "S7": "ratio agrees as declared but drifts once rounded to device px",
    "S8": "preserveAspectRatio=none on a data-bearing root stretches the data",
    "A1": "root is neither named nor suppressed (decorative_undeclared)",
    "A2": "no parseable viewBox (no intrinsic ratio to lint)",
    "A3": "box width/height are relative, ratio is not intrinsic",
}

IMG_ROLES = {"img", "graphics-document", "graphics-symbol", "figure"}
GENERIC_TITLES = {
    "image", "img", "chart", "graph", "svg", "untitled", "logo", "icon",
    "diagram", "figure", "placeholder", "graphic", "picture", "drawing",
    "noname", "no name", "title", "test", "vector",
}
PRIMITIVES = {
    "rect", "circle", "ellipse", "line", "polyline", "polygon", "path",
    "image", "use", "text",
}
UNIT_PX = {"": 1.0, "px": 1.0, "pt": 96.0 / 72.0, "pc": 16.0, "mm": 96.0 / 25.4,
           "cm": 96.0 / 2.54, "in": 96.0, "em": 16.0, "rem": 16.0, "q": 96 / 100}

# Comment, CDATA, processing-instruction or tag (open / close / self-closing).
_TOKEN_RE = re.compile(
    r"<!--.*?-->|<!\[CDATA\[.*?\]\]>|<\?.*?\?>|<![^>]*>|"
    r"<(?P<close>/?)(?P<name>[A-Za-z][\w:.-]*)"
    r"(?P<attrs>(?:[^>\"']|\"[^\"]*\"|'[^']*')*)>",
    re.S,
)
_ATTR_RE = re.compile(
    r"(?P<k>[\w:.-]+)\s*=\s*(?:\"(?P<v1>[^\"]*)\"|'(?P<v2>[^']*)'|(?P<v3>[^\s>\"']+))"
    r"|(?P<bare>[\w:.-]+)(?![\w:=]*\s*=)",
)
_VOID = {"br", "hr", "img", "input", "meta", "link", "source", "area", "base",
         "col", "embed", "param", "track", "wbr", "!--"}


def attrs_of(raw: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for m in _ATTR_RE.finditer(raw or ""):
        k = (m.group("k") or m.group("bare") or "").strip()
        if not k:
            continue
        v = m.group("v1")
        if v is None:
            v = m.group("v2")
        if v is None:
            v = m.group("v3")
        if v is None:
            v = ""
        key = k.lower()
        if key not in out:  # first wins on a duplicate attr (deterministic)
            out[key] = v
    return out


def text_of(body: str) -> str:
    """Strip nested markup from an element body and collapse whitespace."""
    t = re.sub(r"<[^>]*>", " ", body or "")
    t = re.sub(r"&(?:#x?[0-9a-fA-F]+|[A-Za-z]+);", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def num_px(value: Optional[str]) -> Tuple[Optional[float], bool]:
    """Return (px, relative). None px = not a computable absolute length."""
    if value is None:
        return None, False
    v = value.strip().lower()
    if not v:
        return None, False
    m = re.fullmatch(r"([-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?)([a-z%]*)", v)
    if not m:
        return None, False
    n, unit = float(m.group(1)), m.group(2)
    if unit == "%":
        return n, True
    if unit == "ex" or unit == "ch":
        return n * 8.0, False
    if unit in UNIT_PX:
        return n * UNIT_PX[unit], False
    return None, False


def viewBox_of(a: Dict[str, str]) -> Optional[Tuple[float, float]]:
    raw = a.get("viewbox") or ""
    parts = [p for p in re.split(r"[\s,]+", raw.strip()) if p]
    if len(parts) != 4:
        return None
    try:
        w, h = float(parts[2]), float(parts[3])
    except ValueError:
        return None
    if not (w > 0 and h > 0):
        return None
    return w, h


class Root:
    """One <svg> root: its attrs, title/desc state, primitive census."""

    def __init__(self, path: str, line: int, substrate: str, attrs: Dict[str, str]):
        self.path = path
        self.line = line
        self.substrate = substrate          # "file" | "inline"
        self.attrs = attrs
        self.title: Optional[str] = None   # text once known (None = not seen)
        self.title_index: Optional[int] = None
        self.first_child: Optional[str] = None
        self.first_child_is_title: bool = False
        self.desc: Optional[str] = None
        self.shapes = 0
        self.texts = 0
        self.depth_at_start = 0
        self.child_seq = 0                 # element children seen at depth+1

    @property
    def has_name(self) -> bool:
        return bool((self.title or "").strip()) or bool(
            (self.attrs.get("aria-label") or "").strip())

    def is_decorative(self) -> bool:
        a = self.attrs
        if (a.get("aria-hidden") or "").strip().lower() == "true":
            return True
        return (a.get("role") or "").strip().lower() in {"presentation", "none"}


def scan_document(text: str, path: str, substrate: str) -> Tuple[List[Root], Dict[str, str]]:
    """One tolerant tag walk: svg roots (attrs, first child, title/desc, census) + ids.

    Deliberately not an HTML/XML parser: a valid standalone ``.svg`` can still
    break ``ElementTree`` on an html entity, and inline roots sit in HTML with
    unclosed pairs. The only facts needed are per-root declared attrs, the
    first element child, the first descendant ``<title>``/``<desc>`` text, the
    primitive census, and a document-wide ``id -> tag`` map to resolve
    ``aria-labelledby``. Self-closing, void and unbalanced tags all walk
    without raising.
    """
    # JS/CSS bodies are not markup: runtime-injected roots are W336's substrate,
    # and a string like "<svg role="img">" inside <script> must not parse here.
    # Blank the INNER content only (tags stay for stack balance, line numbers
    # preserved by keeping newlines).
    def _blank(m: re.Match) -> str:
        inner = m.group(2)
        return m.group(1) + re.sub(r"[^\n]", " ", inner) + m.group(3)
    text = re.sub(r"(<(?:script|style|textarea)\b[^>]*>)(.*?)(</(?:script|style|textarea)>)",
                  _blank, text, flags=re.S | re.I)
    roots: List[Root] = []
    ids: Dict[str, str] = {}
    stack: List[Tuple[str, Optional[Root]]] = []
    pending: List[Tuple[str, Root, int]] = []   # open <title>/<desc>: tag, root, body start
    line_no = 1
    line_start = 0
    for m in _TOKEN_RE.finditer(text):
        seg = text[line_start:m.start()]
        if "\n" in seg:
            line_no += seg.count("\n")
            line_start = m.start()
        name = m.group("name")
        if name is None:            # comment / CDATA / PI / doctype token
            continue
        tag = name.lower()
        raw_attrs = m.group("attrs") or ""
        if m.group("close"):
            for k in range(len(pending) - 1, -1, -1):
                if pending[k][0] == tag:
                    _ptag, proot, pstart = pending.pop(k)
                    body = text_of(text[pstart:m.start()])
                    if _ptag == "title":
                        if proot.title is None:
                            proot.title = body
                    elif proot.desc is None:
                        proot.desc = body
                    break
            for k in range(len(stack) - 1, -1, -1):
                if stack[k][0] == tag:
                    del stack[k:]
                    break
            continue
        a = attrs_of(raw_attrs)
        if a.get("id"):
            ids.setdefault(a["id"], tag)
        owner: Optional[Root] = None
        owner_idx = -1
        for i in range(len(stack) - 1, -1, -1):
            if stack[i][1] is not None:
                owner, owner_idx = stack[i][1], i
                break
        direct = owner is not None and len(stack) == owner_idx + 1
        if tag == "svg":
            r = Root(path, line_no, substrate, a)
            roots.append(r)
            if raw_attrs.rstrip().endswith("/"):
                if direct and owner is not None:
                    _note_child(owner, tag)
                continue
            if direct and owner is not None:
                _note_child(owner, tag)
            stack.append((tag, r))
            continue
        if direct and owner is not None:
            _note_child(owner, tag)
        if owner is not None and tag in PRIMITIVES:
            if tag == "text":
                owner.texts += 1
            else:
                owner.shapes += 1
        if raw_attrs.rstrip().endswith("/") or tag in _VOID:
            continue
        if owner is not None and tag in {"title", "desc"}:
            # first DESCENDANT wins: a title parked inside <defs> still names
            # the root, and its position is what S2 grades.
            if (tag == "title" and owner.title is None) or (tag == "desc" and owner.desc is None):
                pending.append((tag, owner, m.end()))
        stack.append((tag, None))
    for ptag, proot, pstart in pending:            # unclosed: take what followed
        body = text_of(text[pstart:pstart + 400])
        if ptag == "title":
            if proot.title is None:
                proot.title = body
        elif proot.desc is None:
            proot.desc = body
    return roots, ids


def _note_child(root: Root, tag: str) -> None:
    """Record a DIRECT element child of the root for the title-order law."""
    if root.first_child is None:
        root.first_child = tag
        root.first_child_is_title = tag == "title"
    else:
        root.child_seq += 1


def iter_roots(files: List[Tuple[Path, str]], substrate_of) -> Tuple[List[Root], Dict[str, str], List[Dict[str, Any]]]:
    roots: List[Root] = []
    ids: Dict[str, str] = {}
    errors: List[Dict[str, Any]] = []
    for p, rel in files:
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:  # pragma: no cover - unreadable tree
            errors.append({"file": rel, "law": "read_error", "detail": type(exc).__name__})
            continue
        for sub, doc, path in substrate_of(rel, text):
            rs, idm = scan_document(doc, path, sub)
            roots.extend(rs)
            for k, v in idm.items():
                ids.setdefault(k, v)
    return roots, ids, errors


def lint_root(r: Root, ids: Dict[str, str], *, min_shapes: int,
              min_title: int, tol: float) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    a = r.attrs
    role = (a.get("role") or "").strip().lower()
    label = (a.get("aria-label") or "").strip()
    labelledby = (a.get("aria-labelledby") or "").strip()
    title = (r.title or "").strip()
    desc = (r.desc or "").strip()
    data_bearing = (r.shapes >= min_shapes) or (r.shapes >= 2 and r.texts >= 2)
    named_by = None
    if title:
        named_by = "title"
    elif label:
        named_by = "aria-label"
    elif labelledby:
        named_by = "aria-labelledby"

    def add(law: str, detail: str, sev: str = "error") -> None:
        out.append({
            "file": r.path, "substrate": r.substrate, "line": r.line,
            "law": law, "severity": sev, "detail": detail,
            "data_bearing": data_bearing, "shapes": r.shapes, "texts": r.texts,
        })

    if r.is_decorative():
        return out

    # S1 named image role
    if role in IMG_ROLES and not (title or label or labelledby):
        add("S1", f'role="{role}" with no title/aria-label/aria-labelledby')

    # S2 title order
    if title and r.first_child and not r.first_child_is_title:
        add("S2", f"<title> follows first element child <{r.first_child}>")

    # S3 labelledby soundness
    if labelledby:
        refs = [t for t in re.split(r"\s+", labelledby) if t]
        bad: List[str] = []
        for ref in refs:
            tgt = ids.get(ref)
            if tgt is None:
                bad.append(f"{ref}=missing")
            elif tgt not in {"title", "desc", "text", "tspan", "figcaption", "span", "p"}:
                bad.append(f"{ref}=<{tgt}>")
        if bad:
            add("S3", f"aria-labelledby -> {', '.join(bad)}"
                      + (" (no other name source)" if not (title or label) else ""))

    # S4 generic title
    low = re.sub(r"[\W_]+", " ", title.lower()).strip()
    stem = re.sub(r"[\W_]+", " ", Path(r.path).stem.lower()).strip()
    if title:
        if len(low.replace(" ", "")) < min_title or low in GENERIC_TITLES or low == stem:
            why = ("stopword" if low in GENERIC_TITLES else
                   "equals filename stem" if low == stem else f"shorter than {min_title} chars")
            add("S4", f'title "{title[:48]}" is a generic non-name ({why})')

    # S5 desc on data-bearing charts
    if data_bearing and named_by and not desc:
        add("S5", f"named by {named_by}, {r.shapes} primitives + {r.texts} labels, no <desc>")

    # geometry
    vb = viewBox_of(a)
    par = (a.get("preserveaspectratio") or "").strip().lower()
    if vb is None:
        if a.get("viewbox"):
            add("A2", f'viewBox "{a.get("viewbox")}" not parseable as 4 positive numbers', "advisory")
        else:
            add("A2", "no viewBox attribute", "advisory")
    else:
        w, wr = num_px(a.get("width"))
        h, hr = num_px(a.get("height"))
        if wr or hr:
            add("A3", f"relative box width={a.get('width')} height={a.get('height')}", "advisory")
        elif w is None or h is None:
            pass  # no declared box: viewBox governs, nothing to compare
        elif w > 0 and h > 0:
            vb_ratio = vb[0] / vb[1]
            box_ratio = w / h
            drift = abs(box_ratio - vb_ratio) / vb_ratio
            if drift > tol:
                kind = ("stretched (preserveAspectRatio=none)" if par == "none"
                        else f"letterboxed (preserveAspectRatio={par or 'meet (default)'})")
                add("S6", f"box {a.get('width')}x{a.get('height')} ratio {box_ratio:.4f} vs "
                          f"viewBox {vb[0]:g}x{vb[1]:g} ratio {vb_ratio:.4f} "
                          f"drift {drift * 100:.2f}% > {tol * 100:.2f}% -> {kind}")
            else:
                rw, rh = round(w), round(h)
                if (rw > 0 and rh > 0):
                    rdrift = abs(rw / rh - vb_ratio) / vb_ratio
                    if rdrift > tol:
                        add("S7", f"declared ratio ok ({drift * 100:.2f}%) but integer device px "
                                  f"{rw}x{rh} drifts {rdrift * 100:.2f}% from viewBox ratio "
                                  f"{vb_ratio:.4f}; fractional box unit rounds each axis differently")

    if par == "none" and data_bearing:
        add("S8", f'preserveAspectRatio="none" on a root with {r.shapes} primitives '
                  f"+ {r.texts} labels: non-uniform stretch distorts the data")

    if not role and not label and not labelledby and not title and not desc and \
            (a.get("aria-hidden") or "").strip().lower() != "true":
        add("A1", "no role, no aria-*, no title, no desc — neither announced nor suppressed", "advisory")
    return out


# --------------------------------------------------------------------------- io

PROTECTED = ("ZWork", "Probate", "/mnt/backup")
LAN_RE = re.compile(r"(?:^|[^.\d])(?:192\.168|10\.\d|172\.(?:1[6-9]|2\d|3[01])\.)(?:[^.\d]|$)")


def guard(paths: List[Path]) -> List[str]:
    """Protected-tree / raw-LAN guard. Return count only; caller NEVER echoes."""
    hits: List[str] = []
    for p in paths:
        s = str(p)
        norm = "/" + s.strip("/")            # /home/x/ZWork == home/x/ZWork == ZWork
        for seg in PROTECTED:
            lit = seg if seg.startswith("/") else f"/{seg}"
            if lit in norm.rstrip("/") + "/" and (
                    norm == lit.rstrip("/") or f"{lit}/" in norm or norm.endswith(lit)):
                hits.append(s)
                break
        else:
            if LAN_RE.search(s):
                hits.append(s)
    return hits


def collect(root: Path, include_inline: bool) -> Tuple[List[Tuple[Path, str]], List[Tuple[Path, str]]]:
    svg_files: List[Tuple[Path, str]] = []
    html_files: List[Tuple[Path, str]] = []
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        parts = set(p.relative_to(root).parts)
        if parts & {".git", "node_modules", "__pycache__", ".venv", "dist", "build"}:
            continue
        suf = p.suffix.lower()
        rel = p.relative_to(root).as_posix()
        if suf == ".svg":
            svg_files.append((p, rel))
        elif suf in {".html", ".htm"} and include_inline:
            html_files.append((p, rel))
    return svg_files, html_files


def substrate_of(rel: str, text: str):
    if rel.lower().endswith(".svg"):
        yield "file", text, rel
    else:
        yield "inline", text, rel


def render_md(payload: Dict[str, Any]) -> str:
    L: List[str] = []
    L.append("# W344 SVG chart title/desc + aspect lint")
    L.append("")
    L.append(f"- schema: `{payload['schema']}` · generated `{payload['generated_at_utc']}`")
    L.append(f"- roots scanned: **{payload['roots_scanned']}** "
             f"(files {payload['svg_files']}, inline {payload['inline_roots']}) "
             f"across {payload['documents']} documents")
    L.append(f"- errors **{payload['totals']['errors']}** · advisories {payload['totals']['advisories']}"
             f" · compound roots (label defect AND geometry defect) **{payload['totals']['compound']}**")
    L.append(f"- exit code contract: 0 clean · 1 findings · 2 input law · 3 guarded boundary")
    L.append("")
    L.append("## Findings by law")
    L.append("")
    L.append("| law | meaning | count |")
    L.append("|---|---|---|")
    for law in ERROR_LAWS + ADVISORY_LAWS:
        n = payload["by_law"].get(law, 0)
        L.append(f"| {law} | {LAW_TEXT[law]} | {n} |")
    L.append("")
    if payload["compound_roots"]:
        L.append("## Compound roots (name AND geometry both wrong)")
        L.append("")
        for c in payload["compound_roots"]:
            L.append(f"- `{c['file']}`:{c['line']} — label {c['label_laws']} + geometry {c['geometry_laws']}")
        L.append("")
    L.append("## Examples")
    L.append("")
    if not payload["examples"]:
        L.append("_none_")
    for f in payload["examples"]:
        L.append(f"- **{f['law']}** `{f['file']}`:{f['line']} ({f['substrate']}, "
                 f"{f['shapes']} primitives) — {f['detail']}")
    L.append("")
    L.append(f"_read the JSON sidecar for the full list ({payload['totals']['errors'] + payload['totals']['advisories']} findings)._")
    L.append("")
    return "\n".join(L)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", action="append", default=[], help="directory to scan (repeatable; default: site)")
    ap.add_argument("--no-inline", action="store_true", help="standalone .svg files only")
    ap.add_argument("--min-shapes", type=int, default=3, help="primitive count that makes a root data-bearing (default 3)")
    ap.add_argument("--min-title", type=int, default=4, help="title characters below which a name is generic (default 4)")
    ap.add_argument("--tol", type=float, default=0.02, help="accepted ratio drift, fraction (default 0.02)")
    ap.add_argument("--strict-advisories", action="store_true", help="advisories count toward the exit code")
    ap.add_argument("--max-examples", type=int, default=25, help="examples embedded in the Markdown (default 25)")
    ap.add_argument("--json-out", help="write the full payload here (must be outside every scanned root)")
    ap.add_argument("--md-out", help="write the Markdown report here (must be outside every scanned root)")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    roots_arg = args.root or ["site"]
    scan_roots = [Path(r) for r in roots_arg]
    bad = guard(scan_roots + [Path(p) for p in (args.json_out, args.md_out) if p])
    if bad:
        # Never echo the path text: only how many were refused.
        print(f"refused: {len(bad)} path(s) hit a guarded boundary (protected tree or raw LAN address)",
              file=sys.stderr)
        return 3
    for r in scan_roots:
        if not r.is_dir():
            print(f"error: --root is not a directory: {r}", file=sys.stderr)
            return 2
    if not (0.0 <= args.tol < 1.0):
        print("error: --tol must be in [0, 1)", file=sys.stderr)
        return 2
    if args.min_shapes < 1:
        print("error: --min-shapes must be >= 1", file=sys.stderr)
        return 2
    if args.min_title < 1:
        print("error: --min-title must be >= 1", file=sys.stderr)
        return 2
    for out in (args.json_out, args.md_out):
        if out and any(Path(out).resolve().is_relative_to(r.resolve()) for r in scan_roots):
            print(f"error: output path must sit outside the scanned root: {out}", file=sys.stderr)
            return 2

    svg_files, html_files = [], []
    for r in scan_roots:
        s, h = collect(r, include_inline=not args.no_inline)
        svg_files.extend(s)
        html_files.extend(h)
    docs = svg_files + html_files
    if not docs:
        print("error: no .svg files and no .html files under the scanned roots", file=sys.stderr)
        return 2

    roots, ids, read_errors = iter_roots(docs, substrate_of)
    findings: List[Dict[str, Any]] = []
    per_root: Dict[Tuple[str, int], Dict[str, List[str]]] = {}
    for r in roots:
        for f in lint_root(r, ids, min_shapes=args.min_shapes, min_title=args.min_title, tol=args.tol):
            findings.append(f)
            slot = per_root.setdefault((r.path, r.line), {"label": [], "geometry": []})
            if f["law"] in {"S1", "S2", "S3", "S4", "S5", "A1"}:
                slot["label"].append(f["law"])
            elif f["law"] in {"S6", "S7", "S8", "A2", "A3"}:
                slot["geometry"].append(f["law"])

    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    errors = [f for f in findings if f["severity"] == "error"]
    advisories = [f for f in findings if f["severity"] == "advisory"]
    compound = []
    for (path, line), slot in sorted(per_root.items()):
        lab = [l for l in slot["label"] if l.startswith("S")]
        geo = [l for l in slot["geometry"] if l.startswith("S")]
        if lab and geo:
            compound.append({"file": path, "line": line,
                             "label_laws": sorted(set(lab)), "geometry_laws": sorted(set(geo))})
    order = {law: i for i, law in enumerate(ERROR_LAWS + ADVISORY_LAWS)}
    findings.sort(key=lambda f: (order.get(f["law"], 99), f["file"], f["line"]))

    payload: Dict[str, Any] = {
        "schema": SCHEMA,
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "roots": [str(r) for r in scan_roots],
        "documents": len(docs),
        "svg_files": len(svg_files),
        "inline_roots": sum(1 for r in roots if r.substrate == "inline"),
        "roots_scanned": len(roots),
        "params": {"min_shapes": args.min_shapes, "min_title": args.min_title,
                   "tol": args.tol, "strict_advisories": args.strict_advisories,
                   "inline": not args.no_inline},
        "totals": {"errors": len(errors), "advisories": len(advisories),
                   "compound": len(compound), "read_errors": len(read_errors)},
        "by_law": by_law,
        "compound_roots": compound,
        "examples": findings[: max(0, args.max_examples)],
        "findings": findings,
        "read_errors": read_errors,
    }

    if not args.quiet:
        print(f"{payload['roots_scanned']} svg roots in {payload['documents']} documents: "
              f"{len(errors)} errors, {len(advisories)} advisories, {len(compound)} compound")
        for f in findings[: args.max_examples]:
            print(f"  {f['law']} {f['file']}:{f['line']} {f['detail']}")
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n",
                                       encoding="utf-8")
    if args.md_out:
        Path(args.md_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.md_out).write_text(render_md(payload), encoding="utf-8")

    if read_errors:
        return 2
    if not roots:
        print("error: documents matched but no <svg> root parsed (vacuous scan)", file=sys.stderr)
        return 2
    counted = errors + (advisories if args.strict_advisories else [])
    return 1 if counted else 0


if __name__ == "__main__":
    raise SystemExit(main())
