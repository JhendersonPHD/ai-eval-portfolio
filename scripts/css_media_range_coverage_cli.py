#!/usr/bin/env python3
"""css_media_range_coverage_cli.py — @media viewport INTERVAL algebra auditor.

Read-only stdlib CLI. It parses every width-bearing `@media` condition in
`**/*.css` plus inline `<style>` blocks in `**/*.html`, resolves each one to a
CLOSED-OPTIONALLY-OPEN viewport interval in CSS px, then does real interval
arithmetic on that set: emptiness, containment, duplicates, uncovered interior
bands, hairline bands, and exact-boundary collisions.

WHY THIS EXISTS (the gap it fills)
----------------------------------
`css_breakpoint_summary_cli.py` (W215) is the incumbent on this subject, and
it grades a DIFFERENT axis: it keeps a flat list of ``(kind, value)`` pairs and
compares VALUES to each other (near-duplicate clusters within a tolerance,
px/rem unit mixing, min-vs-max counts, pairwise band overlap). In doing that it
throws away two things this CLI needs:

  * operator STRICTNESS — `(width > 600px)` and `(min-width: 600px)` both
    reduce to `("min-width", 600)` there, so the one-viewport-wide difference
    between them is invisible;
  * per-query INTERSECTION — it never computes the interval a single query
    actually matches, so an unsatisfiable query
    (`(min-width: 900px) and (max-width: 600px)`) scores as two fine values.

W215 also explicitly EXCLUDES `delta == 1` seam complements (1180 / 1179) as
intentional, which is precisely the case where the exact-boundary behaviour of
`min-width` vs `max-width` decides whether a viewport fires twice or never.
No tool in the portfolio owned that. This CLI owns it.

Grounding (search_hub web mode, live 2026-12-28; MDN/W3C canonical):
- https://developer.mozilla.org/en-US/docs/Web/CSS/@media#range_syntax
  Media Queries 4 range syntax: `(600px <= width <= 900px)` chained form, and
  the strict forms `>` / `<` which EXCLUDE the boundary value.
- https://www.w3.org/TR/mediaqueries-4/#range-context — a chained range
  `a <= width <= b` is the AND of `width >= a` and `width <= b`; both bounds
  inclusive.
- https://developer.mozilla.org/en-US/docs/Web/CSS/media_queries — a
  comma-separated media query LIST matches if ANY member matches (union);
  `and` within one member matches only if ALL conditions match (intersection).
  Both operators are implemented here rather than assumed away.
- https://developer.mozilla.org/en-US/docs/Web/CSS/@media#relative_units —
  `rem`/`em` in a media feature resolve against the INITIAL (user-default)
  font size, not the element's; `--root-font-px` (default 16) makes the
  conversion explicit and inspectable instead of hidden in a regex.

LAWS (every finding carries MEASURED px bounds — never boolean-only)
--------------------------------------------------------------------
  E1 unsatisfiable_range      the width conditions of ONE query member
                              intersect to the empty set: lo > hi, or lo == hi
                              where either side is strict. Nothing inside that
                              block can ever render — dead CSS shipped to
                              every client.
  E2 duplicate_range          two members in the SAME file resolve to an
                              IDENTICAL interval. Reuse is normal in a
                              breakpoint ladder, so this is an advisory that
                              names the reuse count, not a defect claim.
  A1 coverage_gap             an uncovered band STRICTLY INSIDE the union's
                              outer span, wider than --min-gap-px (default
                              24). At those viewports no width rule of this
                              corpus applies, so the layout is whatever the
                              un-media-queried base happens to be.
  A2 hairline_band            a resolved interval narrower than
                              --min-band-px (default 8px): it fires on a
                              single device width and silently stops firing
                              after any rounding or future browser change.
  A3 boundary_double_fire     a closed lower bound and a closed upper bound at
                              the SAME px value (from different members): the
                              viewport exactly equal to V matches both, so two
                              branches that were meant to be alternatives are
                              simultaneously active.
  A4 boundary_dead_width      a strict lower bound and a strict upper bound
                              that leave EXACTLY ONE uncovered integer width
                              between two otherwise adjacent bands: that single
                              viewport falls through every rule.
  A5 partial_interval         a media head carrying non-width features
                              (`prefers-reduced-motion`, `hover`,
                              `(orientation: landscape)`) alongside or instead
                              of width. The interval is computed on the width
                              axis ONLY and the finding is a census note, not a
                              defect: the real match set is a subset of it.

UNITS, NOT ASSUMPTIONS
----------------------
Breakpoints are declared in px, rem and em in the same corpora. Every interval
here is normalised to px via one explicit, overridable constant
(`--root-font-px`, default 16.0) and the raw value+unit is preserved on every
row so the reader can re-derive the number under a different assumption. The
CLI never asserts which breakpoint SET is correct, and it never claims a gap is
a bug on its own: A1/A2/A3/A4 are advisories with measured numbers by default,
and `--strict-advisories` is the opt-in that turns them into exit-code-1
findings. Only structural facts (E1 emptiness, E2 byte-identical intervals)
are errors at default settings.

Exit codes: 0 = no errors (advisories allowed), 1 = findings (errors, or
advisories with --strict-advisories), 2 = InputLaw, 3 = SFW boundary, 4 = usage.

Payload schema: l3-portfolio/css-media-range-coverage/v1
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/css-media-range-coverage/v1"
VERSION = "1.0.0"

BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})
_WORD_RE = re.compile(r"[a-z]+")

# (min-width: 600px) / (max-width : 37.5rem) / (width: 800px)
_COND_COLON = re.compile(
    r"\b(min-width|max-width|width)\s*:\s*([+-]?\d+(?:\.\d+)?)(px|rem|em)?\b")
# CSS-4 value-first: (600px <= width)  -> lower bound 600, inclusive
_COND_FIRST = re.compile(
    r"([+-]?\d+(?:\.\d+)?)(px|rem|em)\s*(<=|>=|<|>)\s*(?:width\s*\)|width\b)")
# CSS-4 feature-first: (width > 600px) -> strict lower bound 600
_COND_FIRST_R = re.compile(
    r"\bwidth\s*(<=|>=|<|>)\s*([+-]?\d+(?:\.\d+)?)(px|rem|em)?")
# chained: (600px <= width <= 900px) or (600 <= width <= 900)
_CHAIN = re.compile(
    r"([+-]?\d+(?:\.\d+)?)(px|rem|em)?\s*(<=|<)\s*width\s*(<=|<)\s*"
    r"([+-]?\d+(?:\.\d+)?)(px|rem|em)?", re.I)
# mirrored chained: (900px >= width >= 600px)
_CHAIN_R = re.compile(
    r"([+-]?\d+(?:\.\d+)?)(px|rem|em)?\s*(>=|>)\s*width\s*(>=|>)\s*"
    r"([+-]?\d+(?:\.\d+)?)(px|rem|em)?", re.I)
# any other feature name inside a media head => interval is width-only
_OTHER_FEATURE = re.compile(
    r"\(\s*(prefers-[a-z-]+|hover|pointer|orientation|aspect-ratio|"
    r"[a-z-]*aspect-ratio|min-aspect-ratio|max-aspect-ratio|color|color-gamut|"
    r"update|scan|grid|forced-colors|scripting|inverted-colors|overflow-block|"
    r"dynamic-range|display-mode|any-hover|any-pointer|device-[a-z-]+)", re.I)

_MEDIA_HEAD = re.compile(r"@media\b")
_INF = float("inf")


class InputLaw(Exception):
    """Raised for unusable scan inputs; maps to rc 2."""


class SfwViolation(Exception):
    """Raised before any report when a banned token is present."""


def sfw_scan(text: str) -> Optional[str]:
    for tok in _WORD_RE.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


def sfw_guard(token: str) -> str:
    """Charset-limited echo of an untrusted id, or <untrusted>."""
    if re.fullmatch(r"[A-Za-z0-9._/ -]{1,64}", token or ""):
        return token
    return "<untrusted>"


def strip_comments(text: str) -> str:
    """Blank /* */ runs but KEEP newlines so line numbers survive."""
    out: List[str] = []
    i = 0
    while True:
        j = text.find("/*", i)
        if j < 0:
            out.append(text[i:])
            break
        out.append(text[i:j])
        k = text.find("*/", j + 2)
        seg = text[j:k] if k >= 0 else text[j:]
        out.append("".join("\n" if c == "\n" else " " for c in seg))
        if k < 0:
            break
        i = k + 2
    return "".join(out)


def _num(value: str, unit: Optional[str], root_px: float) -> float:
    v = float(value)
    if unit in ("rem", "em"):
        return v * root_px
    return v


def _fmt(v: float):
    if v == _INF:
        return "inf"
    if v == -_INF:
        return "-inf"
    return int(v) if float(v).is_integer() else round(v, 4)


class Bound:
    """One side of an interval: value + whether the value itself is excluded."""

    __slots__ = ("value", "open", "unit", "raw")

    def __init__(self, value: float, open_: bool, unit: str, raw: str):
        self.value = value
        self.open = open_
        self.unit = unit
        self.raw = raw

    def key(self) -> Tuple[float, bool]:
        return (self.value, self.open)


class Interval:
    """A member of a media query list, resolved on the width axis in px."""

    def __init__(self, source: str, line: int, qid: int, part: int,
                 lo: Optional[Bound], hi: Optional[Bound], head: str,
                 width_only: bool):
        self.source = source
        self.line = line
        self.qid = qid
        self.part = part
        self.lo = lo
        self.hi = hi
        self.head = head
        self.width_only = width_only

    @property
    def empty(self) -> bool:
        if self.lo is None or self.hi is None:
            return False
        if self.lo.value > self.hi.value:
            return True
        if self.lo.value == self.hi.value:
            return self.lo.open or self.hi.open
        return False

    @property
    def width_px(self) -> float:
        lo = self.lo.value if self.lo else -_INF
        hi = self.hi.value if self.hi else _INF
        if self.empty:
            return 0.0
        w = hi - lo
        if w == _INF or w == -_INF:
            return _INF
        # closed-closed spans include both ends
        span = w + 1.0
        if self.lo is not None and self.lo.open:
            span -= 1.0
        if self.hi is not None and self.hi.open:
            span -= 1.0
        return max(0.0, span)

    def at(self) -> str:
        return f"{sfw_guard(self.source)}:{self.line}"

    def as_row(self) -> Dict[str, object]:
        return {
            "at": self.at(),
            "qid": self.qid,
            "part": self.part,
            "lo": None if self.lo is None else {
                "px": _fmt(self.lo.value), "open": self.lo.open,
                "raw": sfw_guard(self.lo.raw), "unit": self.lo.unit},
            "hi": None if self.hi is None else {
                "px": _fmt(self.hi.value), "open": self.hi.open,
                "raw": sfw_guard(self.hi.raw), "unit": self.hi.unit},
            "width_px": _fmt(self.width_px),
            "empty": self.empty,
            "width_only": self.width_only,
            "head": sfw_guard(re.sub(r"\s+", " ", self.head).strip())[:96],
        }


def _split_parts(cond: str) -> List[Tuple[str, int]]:
    """Split a media head into comma-separated members (a LIST is a UNION).

    Returns (text, char_offset_in_head) per member; parens are respected so a
    comma inside `(min-aspect-ratio: 16, 9)`-style constructs cannot split.
    """
    parts: List[Tuple[str, int]] = []
    depth = 0
    start = 0
    for i, ch in enumerate(cond):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif ch == "," and depth == 0:
            parts.append((cond[start:i], start))
            start = i + 1
    parts.append((cond[start:], start))
    return [(t, o) for (t, o) in parts if t.strip()]


def _tighten(cur: Optional[Bound], cand: Bound, lower: bool) -> Optional[Bound]:
    """Keep the tighter of two bounds on the same side."""
    if cur is None:
        return cand
    if lower:
        if cand.key() > cur.key():
            return cand
    else:
        if cand.key() < cur.key():
            return cand
    return cur


def parse_intervals(source: str, text: str, root_px: float) -> List[Interval]:
    """Every media query member in comment-stripped CSS, as an Interval."""
    clean = strip_comments(text)
    out: List[Interval] = []
    for qid, mh in enumerate(_MEDIA_HEAD.finditer(clean)):
        brace = clean.find("{", mh.start())
        if brace < 0:
            continue
        head = clean[mh.end():brace]
        nxt = _MEDIA_HEAD.search(head, 1)
        if nxt:
            head = head[:nxt.start()]
        line = clean.count("\n", 0, mh.start()) + 1
        width_only = not _OTHER_FEATURE.search(head)
        for part, (ptext, poff) in enumerate(_split_parts(head)):
            lo: Optional[Bound] = None
            hi: Optional[Bound] = None
            base = mh.end() + poff
            for m in _COND_COLON.finditer(ptext):
                kind, raw, unit = m.group(1), m.group(2), m.group(3) or "px"
                val = _num(raw, unit, root_px)
                if kind == "min-width":
                    lo = _tighten(lo, Bound(val, False, unit,
                               f"min-width:{raw}{m.group(3) or ''}"), True)
                elif kind == "max-width":
                    hi = _tighten(hi, Bound(val, False, unit,
                               f"max-width:{raw}{m.group(3) or ''}"), False)
                else:  # (width: V) is exact: both bounds closed at V
                    lo = _tighten(lo, Bound(val, False, unit,
                               f"width:{raw}{m.group(3) or ''}"), True)
                    hi = _tighten(hi, Bound(val, False, unit,
                               f"width:{raw}{m.group(3) or ''}"), False)
            for m in _CHAIN.finditer(ptext):
                v1, u1 = _num(m.group(1), m.group(2), root_px), m.group(2) or "px"
                v2, u2 = _num(m.group(5), m.group(6), root_px), m.group(6) or "px"
                left_open = m.group(3) == "<"
                right_open = m.group(4) == "<"
                if v1 <= v2:
                    lo = _tighten(lo, Bound(v1, left_open, u1, m.group(0)), True)
                    hi = _tighten(hi, Bound(v2, right_open, u2, m.group(0)), False)
                else:
                    lo = _tighten(lo, Bound(v2, right_open, u2, m.group(0)), True)
                    hi = _tighten(hi, Bound(v1, left_open, u1, m.group(0)), False)
            for m in _CHAIN_R.finditer(ptext):
                v1, u1 = _num(m.group(1), m.group(2), root_px), m.group(2) or "px"
                v2, u2 = _num(m.group(5), m.group(6), root_px), m.group(6) or "px"
                left_open = m.group(3) == ">"
                right_open = m.group(4) == ">"
                # (b >= width >= a): first value is the upper bound
                lo = _tighten(lo, Bound(v2, right_open, u2, m.group(0)), True)
                hi = _tighten(hi, Bound(v1, left_open, u1, m.group(0)), False)
            for m in _COND_FIRST.finditer(ptext):
                raw, unit, op = m.group(1), m.group(2), m.group(3)
                val = _num(raw, unit, root_px)
                if op in ("<=", "<"):      # V <= width  -> lower bound
                    lo = _tighten(lo, Bound(val, op == "<", unit, m.group(0)), True)
                else:                       # V >= width  -> upper bound
                    hi = _tighten(hi, Bound(val, op == ">", unit, m.group(0)), False)
            for m in _COND_FIRST_R.finditer(ptext):
                op, raw = m.group(1), m.group(2)
                unit = m.group(3) or "px"
                val = _num(raw, unit, root_px)
                if op in (">=", ">"):      # width >= V -> lower bound
                    lo = _tighten(lo, Bound(val, op == ">", unit, m.group(0)), True)
                else:                       # width <= V -> upper bound
                    hi = _tighten(hi, Bound(val, op == "<", unit, m.group(0)), False)
            if lo is None and hi is None:
                continue
            out.append(Interval(source, line, qid, part, lo, hi, head,
                                width_only))
    return out


def _span_key(iv: Interval) -> Tuple:
    return ((-1.0 if iv.lo is None else iv.lo.value),
            (iv.lo.open if iv.lo else False),
            (3e9 if iv.hi is None else iv.hi.value),
            (iv.hi.open if iv.hi else False))


def _sig(iv: Interval) -> Tuple:
    return (None if iv.lo is None else (iv.lo.value, iv.lo.open),
            None if iv.hi is None else (iv.hi.value, iv.hi.open))


def audit(intervals: Sequence[Interval], min_band_px: float,
          min_gap_px: float) -> Tuple[List[Dict[str, object]], Dict[str, object]]:
    """Interval algebra over the resolved set. Returns (findings, stats)."""
    live = [iv for iv in intervals if not iv.empty]
    findings: List[Dict[str, object]] = []

    # E1 unsatisfiable members
    for iv in intervals:
        if iv.empty:
            findings.append({
                "code": "E1", "severity": "error", "law": "unsatisfiable_range",
                "at": iv.at(), "head": sfw_guard(re.sub(r"\s+", " ", iv.head).strip())[:96],
                "lo_px": None if iv.lo is None else _fmt(iv.lo.value),
                "hi_px": None if iv.hi is None else _fmt(iv.hi.value),
                "detail": "query conditions intersect to the empty set; "
                          "the block never matches any viewport"})

    # E2 identical interval, same file, different member (advisory: a reused
    # breakpoint is normal; the finding names the reuse count, not a defect)
    by_sig: Dict[Tuple, List[Interval]] = {}
    for iv in live:
        by_sig.setdefault((_base(iv.source), _sig(iv)), []).append(iv)
    for (_b, sig), group in sorted(by_sig.items(), key=lambda kv: kv[1][0].at()):
        if len(group) < 2:
            continue
        lo, hi = sig
        findings.append({
            "code": "E2", "severity": "advisory", "law": "duplicate_range",
            "at": group[0].at(), "file": sfw_guard(_base(group[0].source)),
            "others": sorted(g.at() for g in group[1:]),
            "lo_px": "none" if lo is None else _fmt(lo[0]),
            "head": sfw_guard(re.sub(r"\s+", " ", group[0].head).strip())[:96],
            "detail": f"{len(group)} media members resolve to the identical "
                      "viewport interval; later blocks add no new state"})

    # A2 hairline bands
    for iv in live:
        w = iv.width_px
        if w != _INF and 0 < w < min_band_px:
            findings.append({
                "code": "A2", "severity": "advisory", "law": "hairline_band",
                "at": iv.at(), "band_px": _fmt(w),
                "lo_px": None if iv.lo is None else _fmt(iv.lo.value),
                "hi_px": None if iv.hi is None else _fmt(iv.hi.value),
                "threshold_px": _fmt(min_band_px),
                "head": sfw_guard(re.sub(r"\s+", " ", iv.head).strip())[:96],
                "detail": f"band is {int(w)}px wide (< {int(min_band_px)}px): "
                          "one device width, lost to any rounding"})

    # A3 / A4 exact-boundary collisions across members
    closed_lo: Dict[float, List[Interval]] = {}
    closed_hi: Dict[float, List[Interval]] = {}
    open_lo: Dict[float, List[Interval]] = {}
    open_hi: Dict[float, List[Interval]] = {}
    for iv in live:
        if iv.lo is not None:
            (open_lo if iv.lo.open else closed_lo).setdefault(
                iv.lo.value, []).append(iv)
        if iv.hi is not None:
            (open_hi if iv.hi.open else closed_hi).setdefault(
                iv.hi.value, []).append(iv)
    for v in sorted(set(closed_lo) & set(closed_hi)):
        los = [x for x in closed_lo[v] if x.hi is None or x.hi.value >= v]
        his = [x for x in closed_hi[v] if x.lo is None or x.lo.value <= v]
        if not los or not his:
            continue
        pair = [(a, b) for a in los for b in his if _same_member(a, b)]
        if not pair:
            continue
        findings.append({
            "code": "A3", "severity": "advisory", "law": "boundary_double_fire",
            "at": sorted(a.at() for a, _ in pair)[0],
            "width_px": _fmt(v),
            "members": sorted({f"{a.at()}|{b.at()}" for a, b in pair}),
            "detail": f"viewport exactly {int(v)}px matches BOTH a min-width "
                      "and a max-width block — the two branches are active "
                      "together"})
    for v in sorted(set(open_lo) & set(open_hi)):
        pair = [(a, b) for a in open_lo[v] for b in open_hi[v]
                if _same_member(a, b)
                and (a.hi is None or a.hi.value > v)
                and (b.lo is None or b.lo.value < v)]
        if not pair:
            continue
        findings.append({
            "code": "A4", "severity": "advisory", "law": "boundary_dead_width",
            "at": sorted(a.at() for a, _ in pair)[0],
            "width_px": _fmt(v),
            "members": sorted({f"{a.at()}|{b.at()}" for a, b in pair}),
            "detail": f"strict bounds leave viewport {int(v)}px matching "
                      "NEITHER block — one dead width in the ladder"})

    # A1 interior coverage gaps over the width-only upper-bounded bands.
    # A band with no lower bound covers from viewport 0; a band with no upper
    # bound covers to infinity and therefore closes the union above it.
    bands = sorted((iv for iv in live if iv.width_only and iv.hi is not None),
                   key=_span_key)
    merged: List[Tuple[float, float]] = []
    for iv in bands:
        lo = 0.0 if iv.lo is None else iv.lo.value
        hi = iv.hi.value
        if merged and lo <= merged[-1][1] + 1.0:
            merged[-1] = (merged[-1][0], max(merged[-1][1], hi))
        else:
            merged.append((lo, hi))
    if len(merged) > 1:
        floor, ceil = merged[0][0], max(h for _, h in merged)
        for (a_lo, a_hi), (b_lo, b_hi) in zip(merged, merged[1:]):
            gap = b_lo - a_hi - 1.0
            if gap >= min_gap_px and a_hi < ceil and b_lo > floor:
                findings.append({
                    "code": "A1", "severity": "advisory", "law": "coverage_gap",
                    "at": _nearest(bands, a_hi), "gap_lo_px": _fmt(a_hi + 1.0),
                    "gap_hi_px": _fmt(b_lo - 1.0), "gap_px": _fmt(gap),
                    "threshold_px": _fmt(min_gap_px),
                    "detail": f"viewports {int(a_hi + 1)}-{int(b_lo - 1)}px "
                              "match no width rule in this corpus"})

    # A5 census: heads carrying non-width features
    partial = [iv for iv in intervals if not iv.width_only]
    stats = {
        "media_members": len(intervals),
        "live_members": len(live),
        "empty_members": len(intervals) - len(live),
        "width_only_members": len(intervals) - len(partial),
        "partial_interval_members": len(partial),
        "finite_bands": len(bands),
        "merged_bands": len(merged),
        "union_span_px": [_fmt(merged[0][0]), _fmt(max(h for _, h in merged))]
        if merged else None,
        "distinct_bounds": len({v for iv in live for v in
                               (iv.lo.value if iv.lo else None,
                                iv.hi.value if iv.hi else None) if v is not None}),
        "open_bounds": sum(1 for iv in live
                           if (iv.lo and iv.lo.open) or (iv.hi and iv.hi.open)),
        "files": len({_base(iv.source) for iv in intervals}),
        "min_band_px": _fmt(min_band_px),
        "min_gap_px": _fmt(min_gap_px),
    }
    if partial:
        findings.append({
            "code": "A5", "severity": "census", "law": "partial_interval",
            "count": len(partial),
            "sample": sorted(iv.at() for iv in partial)[:8],
            "detail": "media heads also test non-width features; intervals are "
                      "width-axis projections, so the real match set is a SUBSET"})
    findings.sort(key=lambda f: (f["severity"] != "error", f["code"],
                                 str(f.get("at", "")), str(f.get("file", ""))))
    return findings, stats


def _base(source: str) -> str:
    return source.split("<style")[0] or source


def _same_member(a: Interval, b: Interval) -> bool:
    return not (a.source == b.source and a.qid == b.qid and a.part == b.part)


def _nearest(bands: Sequence[Interval], hi: float) -> str:
    best = min((iv for iv in bands if iv.hi is not None),
               key=lambda iv: (abs(iv.hi.value - hi), iv.at()), default=None)
    return best.at() if best else "-"


def collect_files(root: Path, css_glob: str, html_glob: str,
                  file_filter: Optional[str]) -> List[Tuple[str, str]]:
    if not root.exists():
        raise InputLaw(f"root not found: {sfw_guard(str(root))}")
    if not root.is_dir():
        raise InputLaw(f"root is not a directory: {sfw_guard(str(root))}")
    pairs: List[Tuple[str, str]] = []
    for pat in ((css_glob, ".css"), (html_glob, ".html")):
        glob, _ext = pat
        for p in sorted(root.glob(glob)):
            if not p.is_file():
                continue
            rel = p.relative_to(root).as_posix()
            if file_filter and file_filter not in rel:
                continue
            try:
                pairs.append((rel, p.read_text(encoding="utf-8",
                                               errors="replace")))
            except OSError as exc:
                raise InputLaw(f"unreadable {sfw_guard(rel)}: {exc.errno}") from exc
    return pairs


def render_markdown(payload: Dict[str, object]) -> str:
    s = payload["stats"]
    f = payload["findings"]
    lines = [
        f"# CSS media range coverage — {payload['root']}",
        "",
        f"schema `{payload['schema']}` v{payload['version']} · "
        f"root-font-px {payload['root_font_px']}",
        "",
        f"- media members: **{s['media_members']}** "
        f"(live {s['live_members']}, unsatisfiable {s['empty_members']})",
        f"- width-only members: {s['width_only_members']} · partial (non-width "
        f"features present): {s['partial_interval_members']}",
        f"- finite bands: {s['finite_bands']} merged into {s['merged_bands']}"
        f" · union span: {s['union_span_px']}",
        f"- distinct bounds: {s['distinct_bounds']} · strict (open) bounds: "
        f"{s['open_bounds']}",
        f"- files scanned: {s['files']} · thresholds: band < {s['min_band_px']}px"
        f", gap >= {s['min_gap_px']}px",
        f"- findings: **{payload['errors']} errors**, "
        f"**{payload['advisories']} advisories**, {payload['census']} census",
        "",
        "|law|code|where|measured|detail|",
        "|---|---|---|---|---|",
    ]
    for row in f:
        meas = next((f"{k}={row[k]}" for k in
                     ("width_px", "band_px", "gap_px", "lo_px", "count")
                     if k in row), "-")
        lines.append(f"|{row['law']}|{row['code']}|{row.get('at') or row.get('file','-')}"
                     f"|{meas}|{row['detail']}|")
    if not f:
        lines.append("|none|-|-|-|no findings at these thresholds|")
    lines += ["", "## Interpretation", ""]
    lines += payload["interpretation"]
    return "\n".join(lines) + "\n"


INTERPRETATION = [
    "E1 is structural: an empty intersection is a fact about the declared conditions, not a "
    "style opinion, so it is an error by default. E2 (identical intervals) is advisory: reuse is normal.",
    "A1/A2/A3/A4 are advisories with measured px numbers. A gap is only a bug if the design "
    "claims continuous coverage; the CLI reports the width of the hole and leaves the call "
    "to the reader. `--strict-advisories` promotes them when a suite wants a hard gate.",
    "Every interval is a projection onto the width axis. Where a head also tests "
    "`prefers-reduced-motion`, `hover`, or `orientation` (A5), the true match set is a "
    "subset of the reported band — never read a wide band as a guarantee of coverage.",
    "rem/em bounds are converted with one explicit constant (default 16px). Real users "
    "zoom text independently of page width, so a rem breakpoint fires at different px per "
    "reader; re-run with the `--root-font-px` you actually target and compare.",
    "This tool deliberately does not name a canonical breakpoint set. There is none; the "
    "defect class it targets is inconsistency that survives generation, not choice of value.",
]


def run(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="css_media_range_coverage_cli.py",
        description="Audit @media viewport intervals: empty, duplicated, "
                    "gapped, hairline and boundary-colliding ranges.")
    ap.add_argument("--root", default="site", help="directory to scan")
    ap.add_argument("--css-glob", default="**/*.css")
    ap.add_argument("--html-glob", default="**/*.html")
    ap.add_argument("--file", default=None, help="substring source filter")
    ap.add_argument("--root-font-px", type=float, default=16.0,
                    help="px value of 1rem/em in media features (default 16)")
    ap.add_argument("--min-band-px", type=float, default=8.0,
                    help="advisory threshold for hairline bands (default 8)")
    ap.add_argument("--min-gap-px", type=float, default=24.0,
                    help="advisory threshold for interior gaps (default 24)")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories also set the exit code")
    ap.add_argument("--show-intervals", action="store_true",
                    help="include every resolved interval in the JSON payload")
    ap.add_argument("--json", action="store_true", dest="json_stdout")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--version", action="store_true")
    args = ap.parse_args(list(argv) if argv is not None else None)

    if args.version:
        print(f"css_media_range_coverage_cli.py {VERSION} schema {SCHEMA}")
        return 0
    if args.root_font_px <= 0:
        print("error: --root-font-px must be > 0", file=sys.stderr)
        return 4
    if args.min_band_px < 0 or args.min_gap_px < 1:
        print("error: thresholds must be >= 0 / >= 1", file=sys.stderr)
        return 4

    root = Path(args.root)
    protected = ("ZWork", "Probate")
    if any((Path.home() / p).resolve() in root.resolve().parents or
           (Path.home() / p).resolve() == root.resolve() for p in protected):
        print("error: refused: protected tree", file=sys.stderr)
        return 3
    try:
        pairs = collect_files(root, args.css_glob, args.html_glob, args.file)
    except InputLaw as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    intervals: List[Interval] = []
    for source, text in pairs:
        hit = sfw_scan(text)
        if hit:
            print(f"error: refused: protected token in {sfw_guard(source)}",
                  file=sys.stderr)
            return 3
        intervals.extend(parse_intervals(source, text, args.root_font_px))

    findings, stats = audit(intervals, args.min_band_px, args.min_gap_px)
    errors = sum(1 for f in findings if f["severity"] == "error")
    advisories = sum(1 for f in findings if f["severity"] == "advisory")
    census = sum(1 for f in findings if f["severity"] == "census")
    payload = {
        "schema": SCHEMA, "version": VERSION, "root": sfw_guard(str(root)),
        "root_font_px": _fmt(args.root_font_px),
        "strict_advisories": bool(args.strict_advisories),
        "files_scanned": len(pairs),
        "stats": stats, "findings": findings, "errors": errors,
        "advisories": advisories, "census": census,
        "intervals": [iv.as_row() for iv in sorted(intervals,
                     key=lambda iv: (iv.at(), iv.qid, iv.part))]
                    if args.show_intervals else [],
        "interpretation": INTERPRETATION,
    }
    text = json.dumps(payload, indent=2, sort_keys=True)
    if args.json_stdout:
        print(text)
    elif not args.quiet:
        lines = render_markdown(payload).splitlines()
        for row in findings:
            print(f"{row['severity'][:4]:>4} {row['code']} "
                  f"{row.get('at') or row.get('file','-')} {row['law']} — "
                  f"{row['detail']}")
        print(f"files={payload['files_scanned']} "
              f"members={stats['media_members']} "
              f"errors={errors} advisories={advisories} census={census}")
        if not findings:
            print("no media-range findings")
        del lines
    if args.json_out:
        try:
            Path(args.json_out).write_text(text + "\n", encoding="utf-8")
        except OSError as exc:
            print(f"error: cannot write --json-out: {exc.errno}", file=sys.stderr)
            return 2
    if args.md_out:
        try:
            Path(args.md_out).write_text(render_markdown(payload),
                                         encoding="utf-8")
        except OSError as exc:
            print(f"error: cannot write --md-out: {exc.errno}", file=sys.stderr)
            return 2
    if errors:
        return 1
    if advisories and args.strict_advisories:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(run())
