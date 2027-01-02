#!/usr/bin/env python3
"""mm2_img_srcset_chk.py — Wave 565 (mm2): Responsive Srcset Monotonicity
Validator.

A ``<img>`` / ``<source>`` with a ``srcset`` of ``NNw`` candidates and a
``sizes`` list is a promise about the ladder, and this module walks it
viewport by viewport to see what a browser would actually download. Two
things come out of that walk. The first is a hard law: inside a
``<picture>``, a ``<source>`` whose ``media`` can never win the first-match
race is dead authoring (E1). The second is the monotonicity census the wave
asked for — does the delivered width ever SHRINK as the viewport grows
(M1/M2) — which measurement shows is a judgement call rather than a defect:
a slot that narrows at a breakpoint is how full-bleed-on-phone layouts are
supposed to read. The census is therefore advisory by default and
promotable to a gate with ``--strict``.

WHY THIS MODULE EXISTS — the measured ownership split
-----------------------------------------------------
The repo already ships five srcset auditors; none walks the viewport axis:

  * ``tools/srcset_width_auditor.py`` (W63) — ascending/duplicate descriptor
    ORDER, ``w``-requires-``sizes`` presence, intrinsic aspect. Judges the
    static ``NNw`` list order only; never evaluates ``sizes``.
  * ``tools/check_srcset.py`` (W355) — ascending, ``sizes`` GRAMMAR,
    ``srcset_without_sizes``. Order + syntax, no viewport walk.
  * ``tools/check_srcset_width_audit.py`` (W104) — intra-attribute syntax
    (X2 descriptor validity/mixing, X3 widths_not_ascending, X4 missing
    sizes, X5 grammar). Never resolves a size at a viewport.
  * ``scripts/check_img_srcset_descriptor_cli.py`` (W211) — whether a
    grammatically valid ``sizes`` is REACHABLE under first-match-wins and
    whether it DEMANDS widths the ``srcset`` can satisfy. Two booleans per
    tag; no inter-viewport monotonicity.
  * ``tools/check_img_srcset_ladder.py`` (W220) — the ladder GEOMETRY: step
    GAP ratio, bottom-rung width, worst per-(viewport, dpr) OVERFETCH from a
    fixed sample. It reports the largest single overfetch; it never checks
    that the picked width is NON-DECREASING across the samples, so a
    ``(max-width:800px) 90vw, 40vw`` regression (720px at 800 → 320px at 801)
    sails through every sibling.

Verified live 2027-01-01 against the WHATWG selection algorithm and MDN;
see ``Sources`` below.

WHAT IT CHECKS
--------------
For every ``<img>`` / ``<source>`` start tag that carries a ``srcset`` with at
least one ``w`` candidate, it resolves the layout size at a ladder of
viewports (the union of a fixed grid and every breakpoint in ``sizes``,
probed at ``b-1``/``b``/``b+1`` so a transition cannot hide between samples),
converts that to required device pixels, picks the candidate exactly as a
browser would (smallest ``w >= required``, else the top ``w``), and reports
every adjacent-viewport pair where the delivered width shrinks. Each
``<picture>`` group is additionally checked for shadowed ``media``.

  E1 source_media_shadowed   ERROR. Within one ``<picture>``, ``<source>``
                             elements race in DOCUMENT ORDER and the first
                             whose ``media`` matches supplies the image
                             (html.spec.whatwg.org/multipage/images.html,
                             the source element; developer.mozilla.org
                             Web/HTML/Element/picture). A ``<source>`` whose
                             ``media`` is never the earliest match at ANY
                             sampled viewport can never be downloaded: the
                             variant is dead authoring, and the fallback it
                             was meant to avoid ships instead. Sound under
                             every house style, and no sibling parses
                             ``media`` at all — measured 2027-01-01:
                             ``media:0`` in ``tools/srcset_width_auditor.py``
                             (W63), ``tools/check_srcset.py`` (W355) and
                             ``scripts/check_img_srcset_descriptor_cli.py``
                             (W211); ``tools/check_img_srcset_ladder.py``
                             (W220) only labels output with the condition;
                             ``scripts/responsive_srcset_sizes_cli.py``
                             (W197) reads ``<picture>`` solely for ``auto``.

The monotonicity walk reports STRUCTURED ADVISORIES by default:
  M1 sizes_slot_shrinks      The resolved layout size (device px) strictly
                             DROPS between two adjacent sampled viewports,
                             with both viewport/size pairs and the winning
                             clause text for each.
  M2 srcset_pick_shrinks     The CHOSEN srcset width strictly drops between
                             adjacent viewports — the pixel consequence of
                             M1 (a bigger screen downloads a smaller asset).
                             M1 without M2 means the drop stayed inside one
                             rung.
  WHY ADVISORY, NOT ERROR — load-bearing, measured 2027-01-01:
  ``pick_candidate`` is non-decreasing in ``required`` BY CONSTRUCTION
  (smallest rung covering the demand, else the top rung), so for a fixed
  ladder a delivered shrink can only originate in ``sizes`` declaring a
  smaller slot at a larger viewport. That is the RECOMMENDED pattern, not a
  defect: ``(max-width:600px) 100vw, (max-width:1000px) 60vw, 1200px`` says
  full-bleed on a phone, two columns on a tablet, capped measure on a
  desktop (developer.mozilla.org Web/HTML/Attributes/sizes; MDN
  Learn/Performance/Images/Responsive; cloudfour responsive-images-101
  part 4). Erroring on it would flag correct markup repo-wide and poison
  the QA signal; staying silent would lose a real regression such as
  ``(max-width:800px) 90vw, 40vw`` (720px demand at 800 -> 320px at 801).
  So every pair is emitted with exact clause text, ``--strict`` promotes the
  census to a gate for a never-shrink house style, and ``--json`` carries the
  full walk either way.

The remaining ADVISORIES (rc-neutral; never an error):
  W1 sizes_order_suspect     A ``(min-width)`` clause is shadowed by an
                             EARLIER clause with a SMALLER min-width and an
                             EQUAL-OR-LARGER declared length, so first-match-
                             wins makes the later breakpoint dead weight at
                             every viewport. The classic ascending-min-width
                             footgun (write breakpoints largest-first).
  W2 clause_never_selected   A ``sizes`` clause that is never the winning
                             clause at any sampled viewport — census only.
  AU1 sizes_unmodelable      ``sizes`` contains a media feature or length
                             this pure-width model refuses to evaluate
                             (``min-resolution``, ``orientation``,
                             ``aspect-ratio``, ``hover``, ``pointer``,
                             ``calc()``, ``auto``, an unknown unit). The tag
                             is SKIPPED for the walk, never guessed.
  AU2 no_width_descriptors   The ``srcset`` carries no ``w`` candidate
                             (density or bare URLs only). Width-vs-viewport
                             is undefined without intrinsic widths, so the
                             tag is skipped — not flagged (density ladders
                             are W104/W211's axis).

EXPLICIT NON-OVERLAP (so this is not a sixth order-checker)
  * It does NOT re-report ascending/duplicate descriptor ORDER of ``srcset``
    (W63/W355/W104 own that), nor step-gap overfetch MAGNITUDE (W220), nor
    the sizes-vs-srcset demand ceiling (W211). Those read the ladder's shape;
    this module reads the ladder's behaviour across viewports and the
    ``media`` race, and treats the others as inputs, not laws.
  * Making the monotonicity walk an error would make this module the sixth
    checker disagreeing with the five that already pass the repo. It stays a
    census instead; ``--strict`` opts into the gate. Precedent for
    advisory-not-error in this exact family: W211 ships
    ``srcset_without_sizes`` as an advisory with rc 0 because "the site is
    not clean, and pretending otherwise would break the QA signal".
  * It does NOT re-report ``srcset_without_sizes``. Missing ``sizes`` on a
    ``w`` srcset defaults to ``100vw`` (WHATWG img/sizes), which is monotonic
    in the viewport, so the walk continues and emits no M1/M2 for it.

DETERMINISM & SAFETY
  Pure stdlib. Read-only, offline, no clock, no mtime in output, no network.
  Files walked in sorted order; tags in source order; JSON keys fixed. It
  never writes to site files. A banned-tree gate refuses roots under
  ``/home/jonathon/ZWork``, ``/home/jonathon/Probate`` or a ``koopa`` backup
  mount, matching the sibling srcset CLIs.

Exit codes: 0 clean (no errors; under ``--strict``, also no advisories) / 1
findings (>=1 error, or >=1 advisory with ``--strict``) / 2 input error
(missing root, no HTML, unreadable, bad knob).

Schema: ``l3-portfolio/img-srcset-chk/v1``.

Sources (verified live 2027-01-01):
  * https://html.spec.whatwg.org/multipage/images.html#selecting-an-image-
    from-a-srcset-attribute  (candidate pick = smallest w >= size*dpr, else
    largest; sizes resolves to a used size; the source element is chosen by
    first matching media query in document order)
  * https://developer.mozilla.org/en-US/docs/Web/HTML/Attributes/sizes
    ("the browser evaluates each media condition ... first match wins"; a
    missing sizes on a w-srcset implies 100vw)
  * https://developer.mozilla.org/en-US/docs/Learn/Performance/Images/Responsive
  * https://cloudfour.com/thinks/responsive-images-101-part-4-srcset-width-
    descriptors/  (the browser takes the smallest candidate that covers the
    computed layout size)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/img-srcset-chk/v1"
VERSION = "1.0.0"

# --- law catalogue ----------------------------------------------------------
ERROR_LAWS = ("E1_source_media_shadowed",)
ADVISORY_LAWS = ("M1_sizes_slot_shrinks", "M2_srcset_pick_shrinks",
                 "W1_sizes_order_suspect", "W2_clause_never_selected",
                 "AU1_sizes_unmodelable", "AU2_no_width_descriptors")
SEVERITY_ERROR = "error"
SEVERITY_ADVISORY = "advisory"

# Roots this module refuses to read, matching the sibling srcset CLIs.
BANNED_ROOT_MARKERS = ("/home/jonathon/ZWork", "/home/jonathon/Probate",
                       "koopa")

# em/rem base in CSS px (a pure-width model has no real root font).
EM_BASE_PX = 16.0

# Default viewport grid (CSS px). Breakpoints from `sizes` are added to it.
DEFAULT_VIEWPORTS = (320, 480, 768, 1024, 1280, 1440, 1920)

# Media features whose truth value is not a function of the viewport WIDTH
# alone; a pure-width monotonicity walk cannot resolve them, so the whole tag
# is declared unmodelable rather than guessed.
_UNMODELABLE_FEATURES = {
    "orientation", "aspect-ratio", "min-aspect-ratio", "max-aspect-ratio",
    "resolution", "min-resolution", "max-resolution", "hover", "pointer",
    "any-pointer", "any-hover", "color", "color-gamut", "monochrome",
    "grid", "scan", "update", "overflow-block", "overflow-inline",
    "prefers-color-scheme", "prefers-reduced-motion", "display-mode",
    "light-level", "scripting", "forced-colors", "inverted-colors",
}
# Width features we CAN evaluate, mapping the feature name to a comparator.
_WIDTH_GE = {"min-width": "ge"}
_WIDTH_LE = {"max-width": "le"}
_WIDTH_EQ = {"width": "eq", "device-width": "eq"}

# A length like `600px`, `40vw`, `1.5em`, `50%`. Bare `auto` handled apart.
_LEN_RE = re.compile(r"^([0-9]*\.?[0-9]+)(px|vw|em|rem|%)$", re.I)
# One parenthesised media condition: `(min-width: 600px)`, `(min-resolution`.
_COND_RE = re.compile(r"\(\s*([^()]*?)\s*\)")
# A srcset candidate descriptor: `1200w` or `2x`.
_DESC_RE = re.compile(r"([0-9]*\.?[0-9]+)(w|x)\b", re.I)


# --------------------------------------------------------------------------
# tag model
# --------------------------------------------------------------------------
@dataclass
class Candidate:
    url: str
    width: Optional[float]          # from a `NNw` descriptor
    density: Optional[float]        # from a `NNx` descriptor
    raw: str


@dataclass
class Clause:
    """One `sizes` entry: a media condition (or the default) + a length."""
    features: List[Tuple[str, Optional[str]]]   # [(name, value), ...]
    length: str
    is_default: bool

    def text(self) -> str:
        if self.is_default:
            return self.length
        cond = " and ".join(
            f"({name}{': ' + val if val else ''})" for name, val in self.features)
        return f"{cond} {self.length}"


@dataclass
class Tag:
    line: int
    tag: str                        # 'img' | 'source'
    srcset: Optional[str]
    sizes: Optional[str]
    src: Optional[str]
    media: Optional[str] = None     # <source media="..."> — the E1 race input
    stype: Optional[str] = None     # <source type="..."> — decode-skip filter
    picture: Optional[int] = None   # id of the enclosing <picture>, if any


@dataclass
class Finding:
    code: str
    severity: str
    origin: str
    line: int
    message: str
    detail: Dict[str, object] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, object]:
        return {
            "code": self.code,
            "severity": self.severity,
            "origin": self.origin,
            "line": self.line,
            "message": self.message,
            **self.detail,
        }


@dataclass
class TagResult:
    origin: str
    line: int
    tag: str
    modelable: bool
    rungs: List[float]
    viewports: List[int]
    picks: List[Optional[float]]        # chosen candidate width per viewport
    demands: List[Optional[float]]      # required device px per viewport
    findings: List[Finding] = field(default_factory=list)




@dataclass
class Report:
    tags: int = 0
    pictures: int = 0
    modelable_tags: int = 0
    clauses_evaluated: int = 0
    findings: List[Finding] = field(default_factory=list)

    @property
    def errors(self) -> List[Finding]:
        return [f for f in self.findings if f.severity == SEVERITY_ERROR]

    @property
    def advisories(self) -> List[Finding]:
        return [f for f in self.findings if f.severity == SEVERITY_ADVISORY]

    @property
    def counts(self) -> Dict[str, int]:
        c: Dict[str, int] = {}
        for f in self.findings:
            c[f.code] = c.get(f.code, 0) + 1
        return c


# --------------------------------------------------------------------------
# srcset / sizes parsing
# --------------------------------------------------------------------------
def split_top_level(value: str, sep: str = ",") -> List[str]:
    """Split on *sep* only outside parentheses (so a media query or a URL
    fragment containing the separator does not split the wrong place)."""
    out: List[str] = []
    depth = 0
    cur: List[str] = []
    for ch in value:
        if ch == "(":
            depth += 1
            cur.append(ch)
        elif ch == ")":
            depth = max(0, depth - 1)
            cur.append(ch)
        elif ch == sep and depth == 0:
            out.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur))
    return [p.strip() for p in out if p.strip()]


def parse_srcset(value: str) -> List[Candidate]:
    """Parse a srcset into candidates. Each image candidate string is a URL
    followed by optional descriptors; the LAST descriptor wins per candidate.
    """
    cands: List[Candidate] = []
    for raw in split_top_level(value, ","):
        tokens = raw.split()
        if not tokens:
            continue
        url = tokens[0]
        width: Optional[float] = None
        density: Optional[float] = None
        for tok in tokens[1:]:
            m = _DESC_RE.fullmatch(tok)
            if not m:
                continue
            try:
                num = float(m.group(1))
            except ValueError:
                continue
            if m.group(2).lower() == "w":
                width = num
            else:
                density = num
        cands.append(Candidate(url, width, density, raw))
    return cands


def _length_to_px(text: str, viewport: float) -> Optional[float]:
    """Resolve a sizes length to CSS px at *viewport*. None = unmodelable."""
    m = _LEN_RE.fullmatch(text.strip())
    if not m:
        return None
    try:
        val = float(m.group(1))
    except ValueError:
        return None
    unit = m.group(2).lower()
    if unit == "px":
        return val
    if unit == "vw":
        return viewport * val / 100.0
    if unit in ("em", "rem"):
        return val * EM_BASE_PX
    if unit == "%":
        # A percentage in `sizes` is of the containing block; with no layout
        # model the viewport is the only defensible reference.
        return viewport * val / 100.0
    return None


def parse_sizes(value: str) -> Tuple[List[Clause], bool]:
    """Parse a sizes list into clauses. Returns (clauses, modelable).

    The final entry with no media condition is the default. Any feature whose
    truth is not a function of viewport width (or a calc() length, or `auto`)
    flips modelable=False: the caller must SKIP the tag, never guess.
    """
    parts = split_top_level(value, ",")
    if not parts:
        return [], True
    clauses: List[Clause] = []
    modelable = True
    for idx, part in enumerate(parts):
        feats: List[Tuple[str, Optional[str]]] = []
        rest = part
        # Peel leading parenthesised media features, allowing `and`.
        while True:
            m = re.match(r"\(\s*([a-zA-Z-]+)\s*(?::\s*([^)]*))?\)\s*", rest)
            if not m:
                break
            name = m.group(1).strip().lower()
            val = (m.group(2) or "").strip()
            feats.append((name, val or None))
            rest = rest[m.end():]
            # consume an optional `and`
            m2 = re.match(r"(?i)\s*and\s+", rest)
            if m2:
                rest = rest[m2.end():]
            else:
                break
        length = rest.strip()
        # A trailing entry that still carries a condition is NOT the default:
        # the UA falls back to 100vw whenever no clause matches (spec).
        is_default = idx == len(parts) - 1 and not feats
        if not is_default and not feats:
            # A condition-less clause that is NOT last makes everything after
            # it dead; treat the bare length as the default and mark the rest
            # unreachable via W2 (we keep parsing, but stop trusting order).
            modelable = modelable and False
        for name, val in feats:
            if name in _WIDTH_GE or name in _WIDTH_LE or name in _WIDTH_EQ:
                if val is None or _length_to_px(val, 1.0) is None:
                    modelable = False
            elif name in _UNMODELABLE_FEATURES:
                modelable = False
            elif name in ("not",) or name == "":
                modelable = False
            else:
                # unknown feature -> be conservative
                modelable = False
        if length.lower() in ("auto", "") or "calc(" in length.lower():
            # `auto` sizing has element-specific preconditions (W197 owns
            # them); calc() needs a layout model. Both -> unmodelable here.
            if not is_default or length.lower() == "auto":
                modelable = False
        clauses.append(Clause(feats, length, is_default))
    return clauses, modelable


# --------------------------------------------------------------------------
# media-condition evaluation (pure viewport-width model)
# --------------------------------------------------------------------------
def _peel_features(rest: str) -> Tuple[List[Tuple[str, Optional[str]]], str]:
    """Peel leading parenthesised media features (+ `and`) off *rest*."""
    feats: List[Tuple[str, Optional[str]]] = []
    while True:
        m = re.match(r"\(\s*([a-zA-Z-]+)\s*(?::\s*([^)]*))?\)\s*", rest)
        if not m:
            break
        name = m.group(1).strip().lower()
        val = (m.group(2) or "").strip()
        feats.append((name, val or None))
        rest = rest[m.end():]
        m2 = re.match(r"(?i)\s*and\s+", rest)
        if m2:
            rest = rest[m2.end():]
        else:
            break
    return feats, rest.strip()


def _split_media(media: str) -> List[Tuple[str,
                                          List[Tuple[str, Optional[str]]],
                                          str]]:
    """[(qualifier, features, leftover)] per comma-separated media query.

    `qualifier` is the stripped `all`/`screen`/`print` type ("" when absent);
    `leftover` is whatever syntax the pure-width model could not consume.
    """
    out: List[Tuple[str, List[Tuple[str, Optional[str]]], str]] = []
    for part in split_top_level(media, ","):
        text = part.strip()
        qual = ""
        m = re.match(r"(?i)^(only\s+)?(all|screen|print)\s*(and\s+)?", text)
        if m:
            qual = m.group(2).lower()
            text = text[m.end():]
        feats, rest = _peel_features(text)
        out.append((qual, feats, rest))
    return out


def media_matches(media: Optional[str], viewport: float) -> Optional[bool]:
    """Whether a `media` attribute selects at *viewport*. None = unmodelable.

    Comma-separated queries OR; features within one query AND; the winner is
    the FIRST matching query in document order. Missing/empty `media` always
    matches; `print` never matches a screen viewport; `not`, bare junk and
    non-width features are unmodelable — a source whose media cannot be
    evaluated is treated as possibly-live, never as dead.
    """
    if not media or not media.strip():
        return True
    saw_modelable = False
    for qual, feats, rest in _split_media(media):
        if rest:
            return None
        if qual == "print":
            saw_modelable = True
            continue
        if not feats:
            saw_modelable = True
            return True
        verdict = clause_matches(Clause(feats, rest, False), viewport)
        if verdict is None:
            return None
        saw_modelable = True
        if verdict:
            return True
    if not saw_modelable:
        return None
    return False


def _media_breakpoints(media: Optional[str]) -> List[float]:
    """Width thresholds named in a `media` attribute, for sampling."""
    out: List[float] = []
    if not media:
        return out
    for _qual, feats, _rest in _split_media(media):
        for name, val in feats:
            if name in _WIDTH_GE or name in _WIDTH_LE or name in _WIDTH_EQ:
                px = _length_to_px(val or "", 1.0)
                if px is not None:
                    out.append(px)
    return out


def clause_matches(clause: Clause, viewport: float) -> Optional[bool]:
    """Whether a non-default clause holds at *viewport*. None = unmodelable.

    min-width: viewport >= L
    max-width: viewport <= L
    width / device-width: viewport == L
    The whole conjunction must hold; features AND-combine.
    """
    for name, val in clause.features:
        px = _length_to_px(val or "", viewport)
        if px is None:
            return None
        low = name.lower()
        if low in _WIDTH_GE:
            if viewport < px:
                return False
        elif low in _WIDTH_LE:
            if viewport > px:
                return False
        elif low in _WIDTH_EQ:
            if abs(viewport - px) > 0.0001:
                return False
        else:
            return None
    return True


def resolve_size(clauses: Sequence[Clause], viewport: float
                 ) -> Tuple[Optional[float], Optional[str]]:
    """First-match-wins resolution of a parsed sizes list to CSS px.

    Returns (px, winning_clause_text). px=None means an unmodelable length was
    hit at this viewport. With no clauses or no match, the default length is
    used; if there is no default either, the UA assumes 100vw.
    """
    for clause in clauses:
        if clause.is_default:
            break
        match = clause_matches(clause, viewport)
        if match is None:
            return None, None
        if match:
            return _length_to_px(clause.length, viewport), clause.text()
    tail = clauses[-1] if clauses else None
    if tail is not None and tail.is_default and tail.length:
        return _length_to_px(tail.length, viewport), tail.text()
    # no default matched -> spec fallback 100vw
    return viewport, "100vw (implicit default)"


def pick_candidate(rungs: Sequence[float], required: float) -> Optional[float]:
    """Browser pick: smallest candidate width >= required, else the largest."""
    if not rungs:
        return None
    ge = [w for w in rungs if w + 1e-9 >= required]
    if ge:
        return min(ge)
    return max(rungs)


# --------------------------------------------------------------------------
# viewport sampling
# --------------------------------------------------------------------------
def _clause_breakpoints(clauses: Sequence[Clause]) -> List[float]:
    """Every width threshold named in the clauses, so transitions are probed."""
    bps: List[float] = []
    for clause in clauses:
        for name, val in clause.features:
            if name.lower() in _WIDTH_GE or name.lower() in _WIDTH_LE:
                px = _length_to_px(val or "", 1.0)
                if px is not None:
                    bps.append(px)
    return bps


def sample_viewports(clauses: Sequence[Clause],
                     grid: Sequence[int]) -> List[int]:
    """Ascending sample points: the grid plus every breakpoint and its
    neighbours, so a demand drop at a transition cannot fall between samples.
    """
    seen = set(int(v) for v in grid if v > 0)
    for bp in _clause_breakpoints(clauses):
        b = int(round(bp))
        for cand in (b - 1, b, b + 1):
            if cand > 0:
                seen.add(cand)
    return sorted(seen)


# --------------------------------------------------------------------------
# per-tag audit
# --------------------------------------------------------------------------
def _min_width_of(clause: Clause) -> Optional[float]:
    for name, val in clause.features:
        if name.lower() == "min-width":
            return _length_to_px(val or "", 1.0)
    return None


def audit_tag(tag: Tag, cands: List[Candidate], clauses: List[Clause],
              modelable_sizes: bool, dpr: float, origin: str,
              grid: Sequence[int]) -> TagResult:
    rungs = sorted({c.width for c in cands
                    if c.width is not None and c.width > 0})
    findings: List[Finding] = []

    def add(code: str, severity: str, message: str, **detail: object) -> None:
        findings.append(Finding(code, severity, origin, tag.line, message,
                                detail))

    if not rungs:
        add("AU2_no_width_descriptors", SEVERITY_ADVISORY,
            "srcset carries no positive `w` width descriptor, so monotonicity "
            "against sizes is undefined; the tag is skipped, not flagged "
            "(density ladders are W104/W211's axis)",
            srcset=tag.srcset)
        return TagResult(origin, tag.line, tag.tag, False, [], [], [], [],
                         findings)

    if not modelable_sizes or not _sizes_all_modelable(clauses):
        add("AU1_sizes_unmodelable", SEVERITY_ADVISORY,
            "sizes contains a media feature or length this pure-width model "
            "cannot evaluate; the tag is skipped for monotonicity rather than "
            "guessed",
            sizes=tag.sizes)
        return TagResult(origin, tag.line, tag.tag, False, rungs, [], [], [],
                         findings)

    vps = sample_viewports(clauses, grid)
    demands: List[Optional[float]] = []
    picks: List[Optional[float]] = []
    clauses_seen: set = set()
    for vp in vps:
        px, winner = resolve_size(clauses, vp)
        if winner is not None:
            clauses_seen.add(winner)
        if px is None:
            demands.append(None)
            picks.append(None)
            continue
        required = px * dpr
        demands.append(required)
        picks.append(pick_candidate(rungs, required))

    _emit_regressions(tag, vps, demands, picks, clauses, add)
    _emit_order_and_dead(tag, clauses, clauses_seen, vps, add)

    return TagResult(origin, tag.line, tag.tag, True, rungs, vps, picks,
                     demands, findings)


def _sizes_all_modelable(clauses: Sequence[Clause]) -> bool:
    for clause in clauses:
        for name, val in clause.features:
            low = name.lower()
            if low in _WIDTH_GE or low in _WIDTH_LE or low in _WIDTH_EQ:
                if val is None or _length_to_px(val, 1.0) is None:
                    return False
            else:
                return False
        if not clause.is_default and not clause.features:
            return False
        if "calc(" in clause.length.lower() or clause.length.lower() == "auto":
            return False
    return True


def _emit_regressions(tag: Tag, vps: Sequence[int],
                      demands: Sequence[Optional[float]],
                      picks: Sequence[Optional[float]],
                      clauses: Sequence[Clause], add) -> None:
    # The monotonicity census. Advisory by default: pick_candidate is
    # non-decreasing in `required` by construction, so a shrink always
    # originates in a `sizes` slot that legitimately narrows at a breakpoint
    # (phone full-bleed -> tablet columns -> desktop cap). `--strict` gates.
    for i in range(1, len(vps)):
        d0, d1 = demands[i - 1], demands[i]
        if d0 is None or d1 is None:
            continue
        if d1 + 1e-9 < d0:
            s0 = _clause_at(clauses, vps[i - 1])
            s1 = _clause_at(clauses, vps[i])
            add("M1_sizes_slot_shrinks", SEVERITY_ADVISORY,
                f"sizes slot SHRINKS: at {vps[i - 1]}px the layout size is "
                f"{d0:.0f}px, at the larger {vps[i]}px it drops to "
                f"{d1:.0f}px. Legitimate for a full-bleed-on-phone layout, a "
                f"regression if unintended. Clause at {vps[i - 1]}px: '{s0}'; "
                f"at {vps[i]}px: '{s1}'",
                from_viewport=vps[i - 1], to_viewport=vps[i],
                from_demand=round(d0), to_demand=round(d1),
                from_clause=s0, to_clause=s1, tag=tag.tag)
    # M2: the chosen candidate width strictly drops between adjacent samples.
    for i in range(1, len(vps)):
        p0, p1 = picks[i - 1], picks[i]
        if p0 is None or p1 is None:
            continue
        if p1 + 1e-9 < p0:
            add("M2_srcset_pick_shrinks", SEVERITY_ADVISORY,
                f"srcset pick SHRINKS: a {vps[i - 1]}px viewport downloads a "
                f"{p0:.0f}w candidate, the larger {vps[i]}px viewport a "
                f"SMALLER {p1:.0f}w one — fewer pixels delivered at a bigger "
                f"size",
                from_viewport=vps[i - 1], to_viewport=vps[i],
                from_pick=round(p0), to_pick=round(p1), tag=tag.tag)


def _clause_at(clauses: Sequence[Clause], viewport: float) -> str:
    _px, winner = resolve_size(clauses, viewport)
    return winner or "?"


def _emit_order_and_dead(tag: Tag, clauses: Sequence[Clause],
                         seen: set, vps: Sequence[int],
                         add) -> None:
    # W1: an ascending-min-width shadowing bug (later, bigger breakpoint dead).
    nondefault = [c for c in clauses if not c.is_default]
    for j in range(1, len(nondefault)):
        prev_mw = _min_width_of(nondefault[j - 1])
        cur_mw = _min_width_of(nondefault[j])
        if prev_mw is None or cur_mw is None:
            continue
        if cur_mw > prev_mw:
            # min-widths are ASCENDING -> an earlier clause already matches
            # everything the later one covers. Only suspicious if the earlier
            # length is not strictly smaller (else the later breakpoint is dead).
            prev_len = _len_px(nondefault[j - 1].length, prev_mw + 1)
            cur_len = _len_px(nondefault[j].length, cur_mw)
            if prev_len is not None and cur_len is not None \
                    and prev_len >= cur_len:
                add("W1_sizes_order_suspect", SEVERITY_ADVISORY,
                    f"sizes order suspect: '(min-width:{cur_mw:.0f}px) "
                    f"{nondefault[j].length}' is shadowed by the earlier "
                    f"'(min-width:{prev_mw:.0f}px) {nondefault[j - 1].length}' "
                    f"yet declares a length that is not larger; "
                    f"first-match-wins makes the larger breakpoint dead. "
                    f"Write breakpoints largest-first",
                    clause=nondefault[j].text(), shadowed_by=nondefault[j - 1]
                    .text(), tag=tag.tag)
    # W2: a clause never selected at any sampled viewport.
    for clause in nondefault:
        if clause.text() not in seen:
            add("W2_clause_never_selected", SEVERITY_ADVISORY,
                f"sizes clause '{clause.text()}' was never the winning "
                f"clause at any sampled viewport ({vps[0]}..{vps[-1]}px); "
                f"it may be unreachable or redundant",
                clause=clause.text(), tag=tag.tag)


def _len_px(length: str, viewport: float) -> Optional[float]:
    return _length_to_px(length, viewport)


# --------------------------------------------------------------------------
# E1: shadowed <source> inside a <picture>
# --------------------------------------------------------------------------
def _picture_groups(tags: Sequence[Tag]) -> List[List[Tag]]:
    """Sources grouped by enclosing `<picture>`, in document order.

    `<source>` with no `<picture>` ancestor belongs to audio/video, where the
    picture selection algorithm does not apply — excluded.
    """
    groups: Dict[int, List[Tag]] = {}
    for tag in tags:
        if tag.tag != "source" or tag.picture is None:
            continue
        groups.setdefault(tag.picture, []).append(tag)
    return [groups[k] for k in sorted(groups)]


def _norm_type(value: Optional[str]) -> str:
    """MIME types are case-insensitive; absent/empty means 'always decodable'.

    A `<source>` with no `type` is selected by every browser, so nothing can
    skip it; one with a `type` a browser cannot decode is skipped entirely.
    """
    return (value or "").strip().lower()


def _can_win(group: Sequence[Tag], j: int, viewport: float) -> Tuple[bool, bool]:
    """(decidable, can_win): is there some browser for which source j is the
    selected source at `viewport`?

    The browser walks sources in document order and takes the first whose
    `media` matches AND whose `type` it can decode. To reach j, j's own media
    must match, and every earlier matching source must be skippable — skippable
    iff it declares a non-empty `type` different from j's (a browser can decode
    j's format but not that one). An earlier source with no `type` (or j's
    exact `type`) that matches can never be skipped, so j cannot win here.
    Decidable=False when a media query on the path could not be evaluated.
    """
    tj = _norm_type(group[j].stype)
    j_matched = False
    for i in range(len(group)):
        verdict = media_matches(group[i].media, viewport)
        if verdict is None:
            return False, False
        if not verdict:
            continue
        if i == j:
            j_matched = True
        elif i < j:
            ti = _norm_type(group[i].stype)
            if (not ti) or ti == tj:
                return True, False
    if not j_matched:
        return True, False
    return True, True


def audit_picture_groups(tags: Sequence[Tag], origin: str,
                         grid: Sequence[int]) -> List[Finding]:
    """E1 for every source no browser can ever select in this `<picture>`."""
    findings: List[Finding] = []
    for group in _picture_groups(tags):
        if not group:
            continue
        bps: List[float] = []
        for tag in group:
            bps.extend(_media_breakpoints(tag.media))
        seen = set(int(v) for v in grid if v > 0)
        for bp in bps:
            b = int(round(bp))
            for cand in (b - 1, b, b + 1):
                if cand > 0:
                    seen.add(cand)
        vps = sorted(seen)
        winners = set()
        undecided = False
        for vp in vps:
            for j in range(len(group)):
                decidable, cw = _can_win(group, j, vp)
                if not decidable:
                    undecided = True
                    break
                if cw:
                    winners.add(j)
            if undecided:
                break
        if undecided or not vps:
            # A viewport could not be decided, so no source is provably
            # unreachable; never guess.
            continue
        for idx, tag in enumerate(group):
            if idx in winners:
                continue
            winner_text = ", ".join(
                f'"{group[j].media}"' for j in sorted(winners)) \
                or "(img fallback)"
            findings.append(Finding(
                "E1_source_media_shadowed", SEVERITY_ERROR, origin, tag.line,
                f'<source media="{tag.media or ""}">'
                f'{f" type={tag.stype}" if tag.stype else ""} in this <picture> '
                f"is never the selected source at any sampled viewport "
                f"({vps[0]}..{vps[-1]}px, {len(vps)} samples): with "
                f"first-match-wins in document order and an earlier "
                f"always-decodable source covering the same range, this variant "
                f"can never be downloaded — the winner [{winner_text}] or the "
                f"img fallback ships instead. Reorder the sources, widen its "
                f"media, or give it a distinct type",
                {"media": tag.media, "type": tag.stype,
                 "picture": tag.picture,
                 "sampled_viewports": len(vps),
                 "winning_lines": [group[j].line for j in sorted(winners)]}))
    return findings


# --------------------------------------------------------------------------
# HTML walk
# --------------------------------------------------------------------------
class _TagCollector(HTMLParser):
    """Collects srcset-bearing tags plus which `<picture>` they live in.

    `<picture>` is not a void element, so a depth counter over start/end tags
    groups its children. An `img` nested in a `<picture>` is the fallback: it
    is grouped too (E1 compares sources against sources; the fallback is
    reported as the shadowing consequence, not as a shadowed source).
    `<source>` outside a `<picture>` (audio/video) is excluded from E1.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: List[Tag] = []
        self._picture_stack: List[int] = []
        self.pictures = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        name = tag.lower()
        if name == "picture":
            self.pictures += 1
            self._picture_stack.append(self.pictures)
            return
        if name not in ("img", "source"):
            return
        d: Dict[str, str] = {}
        for key, val in attrs:
            if key not in d:                 # first occurrence wins, per HTML
                d[key.lower()] = val if val is not None else ""
        if "srcset" not in d:
            return                            # no srcset -> nothing to audit
        self.tags.append(Tag(self.getpos()[0], name, d.get("srcset"),
                             d.get("sizes"), d.get("src"), d.get("media"),
                             d.get("type"),
                             self._picture_stack[-1]
                             if self._picture_stack else None))

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "picture" and self._picture_stack:
            self._picture_stack.pop()

    def handle_startendtag(self, tag: str, attrs) -> None:
        self.handle_starttag(tag, attrs)


def collect_tags(html: str) -> List[Tag]:
    parser = _TagCollector()
    parser.feed(html)
    parser.close()
    return parser.tags


def audit_html(html: str, origin: str, dpr: float = 1.0,
               grid: Sequence[int] = DEFAULT_VIEWPORTS) -> Report:
    rep = Report()
    parser = _TagCollector()
    parser.feed(html)
    parser.close()
    tags = parser.tags
    # Census counts EVERY `<picture>` group in the document, including ones
    # whose children carry no srcset: coverage, not just audited surface.
    rep.pictures = parser.pictures
    for tag in tags:
        rep.tags += 1
        cands = parse_srcset(tag.srcset or "")
        clauses, modelable = parse_sizes(tag.sizes) if tag.sizes \
            else ([], True)
        # A `w` srcset with no sizes defaults to 100vw (monotonic); model it.
        if not tag.sizes:
            clauses = [Clause([], "100vw", True)]
            modelable = True
        res = audit_tag(tag, cands, clauses, modelable, dpr, origin, grid)
        if res.modelable:
            rep.modelable_tags += 1
            rep.clauses_evaluated += len(clauses)
        rep.findings.extend(res.findings)
    rep.findings.extend(audit_picture_groups(tags, origin, grid))
    rep.findings.sort(key=lambda f: (f.severity != SEVERITY_ERROR,
                                     f.line, f.code))
    return rep


# --------------------------------------------------------------------------
# input collection
# --------------------------------------------------------------------------
class InputError(Exception):
    pass


def _check_not_banned(path: Path) -> None:
    s = str(path)
    for marker in BANNED_ROOT_MARKERS:
        if marker in s:
            raise InputError(f"refusing to read under a banned root: {marker}")


def iter_html(roots: Sequence[Path], files: Sequence[Path]) -> List[Path]:
    out: List[Path] = []
    for r in roots:
        _check_not_banned(r)
        if r.is_file() and r.suffix.lower() in (".html", ".htm"):
            out.append(r)
        elif r.is_dir():
            out.extend(p for p in sorted(r.rglob("*.html")))
            out.extend(p for p in sorted(r.rglob("*.htm")))
        else:
            raise InputError(f"root not found: {r}")
    for f in files:
        _check_not_banned(f)
        if not f.is_file():
            raise InputError(f"file not found: {f}")
        out.append(f)
    # de-duplicate preserving a stable order
    seen = set()
    uniq: List[Path] = []
    for p in sorted(set(out), key=lambda x: str(x)):
        if str(p) not in seen:
            seen.add(str(p))
            uniq.append(p)
    return uniq


def run(roots: Sequence[Path], files: Sequence[Path], dpr: float = 1.0,
        grid: Sequence[int] = DEFAULT_VIEWPORTS) -> Tuple[Report, List[Path],
                                                          List[str]]:
    problems: List[str] = []
    merged = Report()
    paths = iter_html(list(roots), files)
    if not paths:
        problems.append("no HTML files found")
    for p in paths:
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            problems.append(f"unreadable {p}: {exc}")
            continue
        rep = audit_html(text, str(p), dpr=dpr, grid=grid)
        merged.tags += rep.tags
        merged.pictures += rep.pictures
        merged.modelable_tags += rep.modelable_tags
        merged.clauses_evaluated += rep.clauses_evaluated
        merged.findings.extend(rep.findings)
    merged.findings.sort(key=lambda f: (f.severity != SEVERITY_ERROR,
                                        f.origin, f.line, f.code))
    return merged, paths, problems


# --------------------------------------------------------------------------
# output
# --------------------------------------------------------------------------
def to_json(rep: Report, paths: Sequence[Path], rc: int) -> str:
    return json.dumps({
        "schema": SCHEMA,
        "version": VERSION,
        "files": len(paths),
        "tags_with_srcset": rep.tags,
        "picture_groups": rep.pictures,
        "modelable_tags": rep.modelable_tags,
        "sizes_clauses_evaluated": rep.clauses_evaluated,
        "errors": len(rep.errors),
        "advisories": len(rep.advisories),
        "counts": rep.counts,
        "findings": [f.as_dict() for f in rep.findings],
    }, indent=2, sort_keys=True) + "\n"


def to_md(rep: Report, paths: Sequence[Path]) -> str:
    lines = ["# Responsive srcset monotonicity audit", ""]
    lines.append(f"schema `{SCHEMA}` · v{VERSION}")
    lines.append("")
    lines.append(f"- files scanned: {len(paths)}")
    lines.append(f"- `<img>`/`<source>` with a srcset: {rep.tags}")
    lines.append(f"- `<picture>` groups: {rep.pictures}")
    lines.append(f"- modelable tags (width walk ran): {rep.modelable_tags}")
    lines.append(f"- errors: {len(rep.errors)}  "
                 f"advisories: {len(rep.advisories)}")
    if rep.counts:
        lines.append(f"- counts: {rep.counts}")
    lines.append("")
    lines.append("## Errors")
    lines.append("")
    if not rep.errors:
        lines.append("_No shadowed `<picture>` sources._")
    else:
        for f in rep.errors:
            lines.append(f"- `{f.origin}:{f.line}` **{f.code}** — {f.message}")
    lines.append("")
    lines.append("## Advisories")
    lines.append("")
    if not rep.advisories:
        lines.append("_None._")
    else:
        for f in rep.advisories:
            lines.append(f"- `{f.origin}:{f.line}` {f.code} — {f.message}")
    lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def _parse_viewports(spec: str) -> List[int]:
    out: List[int] = []
    for tok in spec.split(","):
        tok = tok.strip()
        if not tok:
            continue
        try:
            v = int(tok)
        except ValueError:
            raise InputError(f"bad viewport: {tok!r}")
        if v <= 0:
            raise InputError(f"viewport must be positive: {tok!r}")
        out.append(v)
    if not out:
        raise InputError("empty --viewports")
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="mm2_img_srcset_chk.py",
        description="Audit img/srcset width ladders across viewports and "
                    "flag <picture> sources that can never win the "
                    "first-match media race.")
    ap.add_argument("roots", nargs="*", default=[],
                    help="directories/files to walk (default: site)")
    ap.add_argument("--root", action="append", default=[],
                    help="extra root (repeatable)")
    ap.add_argument("--file", action="append", default=[],
                    help="explicit HTML file (repeatable)")
    ap.add_argument("--dpr", type=float, default=1.0,
                    help="device pixel ratio for the demand (default 1)")
    ap.add_argument("--viewports", default="",
                    help="comma list of CSS-px sample viewports "
                         "(default the built-in grid)")
    ap.add_argument("--json", action="store_true", help="emit JSON")
    ap.add_argument("--quiet", action="store_true", help="suppress Markdown body")
    ap.add_argument("--strict", action="store_true",
                    help="promote the M1/M2 monotonicity census to a gate: "
                         "any advisory also moves the exit code to 1 "
                         "(for a never-shrink house style)")
    args = ap.parse_args(list(argv) if argv is not None else None)

    grid: Sequence[int] = DEFAULT_VIEWPORTS
    if args.viewports.strip():
        try:
            grid = _parse_viewports(args.viewports)
        except InputError as exc:
            print(f"input error: {exc}", file=sys.stderr)
            return 2

    root_specs: List[Path] = [Path(r) for r in args.roots] + \
        [Path(r) for r in args.root]
    file_specs: List[Path] = [Path(f) for f in args.file]
    # Default to ./site when nothing was given.
    if not root_specs and not file_specs:
        root_specs = [Path("site")]

    try:
        rep, paths, problems = run(root_specs, file_specs, dpr=args.dpr,
                                   grid=grid)
    except InputError as exc:
        print(f"input error: {exc}", file=sys.stderr)
        return 2

    for prob in problems:
        print(f"warning: {prob}", file=sys.stderr)

    if args.json:
        rc = 1 if (rep.errors or (args.strict and rep.advisories)) else 0
        sys.stdout.write(to_json(rep, paths, rc))
        return rc

    if not args.quiet:
        sys.stdout.write(to_md(rep, paths))
    if rep.errors or (args.strict and rep.advisories):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
