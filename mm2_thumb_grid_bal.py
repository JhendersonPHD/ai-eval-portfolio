#!/usr/bin/env python3
r"""mm2_thumb_grid_bal.py — gallery thumbnail GRID BALANCE auditor.

Answers one question the shipped pages cannot answer about themselves:
when a project/thumbnail gallery renders at DESKTOP width, do its card
counts align evenly across the columns the CSS actually declares, or does
the final row strand a single widow card? Pure stdlib, offline, no clock,
no RNG, deterministic output. Strict L2/L3 air-gap: nothing leaves the
repo, nothing is fetched, nothing is written.

WHY THIS IS NOT A SECOND COPY OF A STANDING LAW
----------------------------------------------
Four incumbents touch grids; none owns this axis:

* ``ft7_card_grid_even.py`` — arithmetic on a *given* card count over hard
  coded breakpoints (2, 3, 4). It never derives the count from the DOM nor
  the columns from the shipped CSS, so it cannot disagree with a page's own
  media queries, inline styles, ``span`` cards, or hidden templates.
* ``tools/grid_card_bal_cli.py`` — same story over a JSON manifest, and
  ``columns`` is whitelisted to 2 or 3 (``_validate_columns``); a real
  4-column desktop gallery is outside its input domain.
* ``tools/img_grid_chk.py`` / ``tools/gallery_thumb_audit_cli.py`` — aspect
  alignment and byte budgets per asset; silent about row occupancy.
* ``mm2_css_var_unused.py`` (W566) / ``mm2_css_var_contrast.py`` (W564) —
  parse the same cascade but only ever about custom properties.

The unowned axis is the **document-derived pair**: the real card list
(direct children of the grid container in the HTML, minus what the CSS
hides, plus what ``grid-column`` spans) crossed with the real column law
per viewport (``grid-template-columns`` resolved through per-document
cascade: linked stylesheets + ``<style>`` blocks + inline ``style``
attributes, every ``@media`` width guard turned into a viewport interval).
The page is the unit of truth: a stylesheet a page never links cannot
paint it.

LAWS
----
ERROR (rc 1)
  G1_desktop_orphan_row      At a desktop sample (>= ``--desktop``,
                             default 1024px) the gallery grid's final row
                             holds exactly one card that does not span the
                             whole track, and the grid has >1 row. The
                             classic widow: the last project sits alone
                             under an otherwise full row.
  G2_span_wider_than_grid    A rendered card's ``grid-column`` span exceeds
                             the resolved explicit column count at a
                             desktop sample. CSS Grid 1 §8.3 then creates
                             IMPLICIT tracks — the grid grows past its
                             declared layout and overflows its container.

WARNING (rc 0 unless --strict)
  W1_orphan_below_desktop    The orphan shape exists, but only at
                             sub-desktop column counts. Intentional at
                             small widths far more often than at desktop.
  W2_desktop_trailing_gap    Final desktop row holds >= 2 cards but fills
                             at most half the track — ragged tail, not a
                             widow.
  W3_interior_row_hole       A wide card did not fit the remainder of its
                             row, so auto-placement (sparse, the CSS Grid
                             1 default) left a hole in an INTERIOR row.

ADVISORY / CENSUS (never gated as errors)
  AU1_auto_fit_columns       ``repeat(auto-fit|auto-fill, …)``: column
                             count is a function of rendered container
                             width. Not derivable from source; counted.
  AU2_hidden_cards           Cards the document hides (``display:none`` at
                             a sampled viewport, ``hidden`` attr,
                             ``<template>`` parent): excluded from the
                             balance math and counted, so the number is
                             never a surprise.
  AU3_ambiguous_cascade      An undecidable media prelude, ``var()`` track
                             list, combinator chain, or ``grid-column:
                             var(…)`` makes the row model unknowable from
                             source. Undecided never guesses.
  AU4_not_a_gallery_grid     Multi-column grid whose children are not
                             card-like (no image majority, no gallery
                             vocabulary): layout grids are counted, not
                             judged. ``--all-grids`` opts them in.

GALLERY-NESS (precision gate)
  A grid is judged only when it has >= 2 rendered card children AND either
  a majority contain an ``<img>`` descendant or the container vocabulary
  names a gallery/card. ``--all-grids`` judges every grid container.

SPEC BASIS (URLs verified live 2027-01-01)
* CSS Grid 1 §8.1 auto-placement flow, sparse by default; a too-wide item
  moves to the next row, leaving a hole:
  <https://www.w3.org/TR/css-grid-1/#auto-placement-algo>
* CSS Grid 1 §8.3 implicit tracks: items spanning more tracks than exist
  grow the explicit grid:
  <https://www.w3.org/TR/css-grid-1/#implicit-tracks>
* MDN grid-auto-flow
  <https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/grid-auto-flow>
  and the auto-placement guide
  <https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Grid_layout/Auto-placement>
* MDN repeat(), auto-fit vs auto-fill
  <https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/repeat>
* Cascade winner (specificity then order) per
  <https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Cascade/Specificity>
* ``rem``/``em`` in media queries resolve against the 16px initial font:
  <https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@media>

CONTRACT
--------
``audit(roots)`` -> :class:`Report`; ``to_json`` / ``to_md`` render it;
``main(argv)`` is the CLI: rc 0 clean, rc 1 errors (warnings+advisories
under ``--strict``), rc 2 bad input. Read-only: never writes.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

SCHEMA = "l3-portfolio/mm2-thumb-grid-bal/v1"
VERSION = "1.0.0"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mm2_css_var_contrast import (  # noqa: E402
    Rule,
    _parse_decls,
    extract_style_blocks,
    parse_css,
)

BANNED_PREFIXES = ("/home/jonathon/ZWork", "/home/jonathon/Probate")
HTML_EXTS = {".html", ".htm"}

SEV_ERROR = "error"
SEV_WARNING = "warning"
SEV_ADVISORY = "advisory"

ERROR_LAWS = ("G1_desktop_orphan_row", "G2_span_wider_than_grid")
WARNING_LAWS = ("W1_orphan_below_desktop", "W2_desktop_trailing_gap",
                "W3_interior_row_hole")
ADVISORY_LAWS = ("AU1_auto_fit_columns", "AU2_hidden_cards",
                 "AU3_ambiguous_cascade", "AU4_not_a_gallery_grid")

DEFAULT_DESKTOP = 1024
DEFAULT_SAMPLES = (320, 375, 480, 600, 768, 900, 1024, 1200, 1280, 1440,
                   1920)
REMA_PX = 16.0

VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input",
             "link", "meta", "param", "source", "track", "wbr"}

GALLERY_TOKEN_RE = re.compile(
    r"(?:^|[-_ ])(?:galler(?:y|ies)|thumbs?(?:ail)?s?|tiles?|cards?|posters?"
    r"|projects?|media|photos?|screenshots?|shots?|masonry|grid)(?:$|[-_ ])",
    re.I)

CANDIDATE_TAGS = {"ul", "ol", "div", "section", "figure", "gallery", "grid",
                  "menu"}
LINK_RE = re.compile(r"<link\b[^>]*>", re.I)
ATTR_RE = re.compile(
    r"([A-Za-z_:][-\w:.]*)\s*=\s*(\"([^\"]*)\"|'([^']*)'|([^\s\"'>]+))")

_REPEAT_N_RE = re.compile(r"^repeat\(\s*(\d+)\s*,", re.I)
_AUTOFIT_RE = re.compile(r"^repeat\(\s*(auto-fit|auto-fill)\b", re.I)
_MINWIDTH_RE = re.compile(r"^min-width\s*:\s*(.+)$", re.I)
_MAXWIDTH_RE = re.compile(r"^max-width\s*:\s*(.+)$", re.I)
_WIDTH_RE = re.compile(r"^width\s*:\s*(.+)$", re.I)
_LEN_RE = re.compile(r"^(\d+(?:\.\d+)?)(px|rem|em)?$", re.I)


class InputError(ValueError):
    """Bad roots/files: rc 2, never a fabricated audit."""


# --------------------------------------------------------------------------
# records
# --------------------------------------------------------------------------

@dataclass
class Interval:
    """A viewport range ``[lo, hi]`` in CSS px; ``hi=None`` is +inf."""
    lo: int
    hi: Optional[int]

    def covers(self, vw: int) -> bool:
        return vw >= self.lo and (self.hi is None or vw <= self.hi)


@dataclass
class ColRule:
    """One ``grid-template-columns`` declaration scoped to a document."""
    columns: Optional[int]
    autofit: bool
    unparseable: bool
    selectors: Tuple[str, ...]
    media: str
    intervals: Optional[List[Interval]]  # None = undecidable prelude
    line: int
    order: int
    spec: Tuple[int, int, int]
    origin: str


@dataclass
class GridModel:
    """A candidate grid container with its direct-element children."""
    file: str
    tag: str
    attrs: Dict[str, str]
    classes: Set[str]
    elem_id: str
    line: int
    ancestors: List[Tuple[str, Set[str], str]]
    style_decls: Dict[str, str]
    children: List["CardModel"] = field(default_factory=list)


@dataclass
class CardModel:
    """A direct child of a grid container (a card candidate)."""
    tag: str
    attrs: Dict[str, str]
    classes: Set[str]
    line: int
    style_decls: Dict[str, str]
    in_template: bool
    hidden_attr: bool
    elem_id: str = ""
    has_img: bool = False


@dataclass
class Finding:
    code: str
    severity: str
    file: str
    line: int
    container: str
    message: str
    detail: Dict = field(default_factory=dict)

    def as_dict(self) -> Dict:
        out = {"code": self.code, "severity": self.severity,
               "file": self.file, "line": self.line,
               "container": self.container, "message": self.message}
        if self.detail:
            out["detail"] = self.detail
        return out


@dataclass
class Report:
    roots: int = 0
    html_files: int = 0
    css_origins: int = 0
    grids: int = 0
    gallery_grids: int = 0
    findings: List[Finding] = field(default_factory=list)
    law_counts: Dict[str, int] = field(default_factory=dict)

    @property
    def errors(self) -> List[Finding]:
        return self._by(SEV_ERROR)

    @property
    def warnings(self) -> List[Finding]:
        return self._by(SEV_WARNING)

    @property
    def advisories(self) -> List[Finding]:
        return self._by(SEV_ADVISORY)

    def _by(self, sev: str) -> List[Finding]:
        return sorted((f for f in self.findings if f.severity == sev),
                      key=lambda f: (f.file, f.line, f.code, f.container))


# --------------------------------------------------------------------------
# selector matching (conservative: a miss only shrinks what is judged)
# --------------------------------------------------------------------------

@dataclass
class Compound:
    tag: str = ""
    elem_id: str = ""
    classes: Tuple[str, ...] = ()
    attrs: Tuple[str, ...] = ()
    unsupported: bool = False


_PSEUDO_CLASS_RE = re.compile(r":[a-zA-Z-]+(?:\(|$)")


def parse_compound(sel: str) -> Compound:
    """Parse one simple selector; exotic shapes mark unsupported."""
    s = sel.strip()
    if not s:
        return Compound(unsupported=True)
    if _PSEUDO_CLASS_RE.search(s) or "::" in s or "$" in s or "*=" in s:
        return Compound(unsupported=True)
    out = Compound()
    i, n = 0, len(s)
    at_head = True
    while i < n:
        ch = s[i]
        if ch in "#.":
            j = i + 1
            while j < n and s[j] not in "#.[:":
                j += 1
            tok = s[i + 1:j]
            if not tok or not re.match(r"^[-_A-Za-z][-\w]*$", tok):
                return Compound(unsupported=True)
            if ch == "#":
                if out.elem_id:
                    return Compound(unsupported=True)
                out.elem_id = tok
            else:
                out.classes = out.classes + (tok,)
            i = j
            at_head = False
        elif ch == "[":
            close = s.find("]", i)
            if close < 0:
                return Compound(unsupported=True)
            m = re.match(
                r"^([A-Za-z_][-\w]*)\s*(?:=\s*(?:\"[^\"]*\"|'[^']*'|"
                r"[-\w]+))?$", s[i + 1:close])
            if not m:
                return Compound(unsupported=True)
            out.attrs = out.attrs + (m.group(1).lower(),)
            i = close + 1
            at_head = False
        elif ch == "*":
            i += 1
            at_head = False
        elif ch.isalpha() or ch in "-_":
            j = i
            while j < n and (s[j].isalnum() or s[j] in "-_"):
                j += 1
            if not at_head:
                return Compound(unsupported=True)
            out.tag = s[i:j].lower()
            i = j
            at_head = False
        else:
            return Compound(unsupported=True)
    if not out.tag and not out.classes and not out.elem_id and not out.attrs:
        return Compound(unsupported=True)
    return out


@dataclass
class ParsedSelector:
    ancestors: List[Compound]
    subject: Compound
    unsupported: bool


def parse_selector(sel: str) -> ParsedSelector:
    """Descendant-only selector -> ancestor compounds + subject compound.

    ``>``, ``+``, ``~`` combinators cannot be honoured from the collected
    ancestor vocabulary with confidence, so such selectors parse as
    unsupported: their rules never fire (precision over recall).
    """
    s = " ".join(sel.split())
    if not s or re.search(r"[>+~]", s):
        return ParsedSelector([], Compound(), True)
    pieces = s.split(" ")
    subject = parse_compound(pieces[-1])
    if subject.unsupported:
        return ParsedSelector([], subject, True)
    anc: List[Compound] = []
    for p in pieces[:-1]:
        c = parse_compound(p)
        if c.unsupported:
            return ParsedSelector([], subject, True)
        anc.append(c)
    return ParsedSelector(anc, subject, False)


def compound_matches(comp: Compound, tag: str, classes: Set[str],
                     elem_id: str, attrs: Dict[str, str]) -> bool:
    if comp.unsupported:
        return False
    if comp.tag and comp.tag != tag:
        return False
    if comp.elem_id and comp.elem_id != elem_id:
        return False
    if not set(comp.classes) <= classes:
        return False
    return all(a in attrs for a in comp.attrs)


def ancestors_match(chain: Sequence[Tuple[str, Set[str], str]],
                    comps: List[Compound]) -> bool:
    """Order-preserving subsequence match (descendant combinator, loose)."""
    idx = 0
    for comp in comps:
        found = False
        while idx < len(chain):
            tag, classes, elem_id = chain[idx]
            idx += 1
            if compound_matches(comp, tag, classes, elem_id, {}):
                found = True
                break
        if not found:
            return False
    return True


# --------------------------------------------------------------------------
# media queries -> viewport intervals
# --------------------------------------------------------------------------

def _width_len(text: str) -> Optional[int]:
    m = _LEN_RE.match(text.strip())
    if not m:
        return None
    val = float(m.group(1))
    unit = (m.group(2) or "px").lower()
    if unit in ("rem", "em"):
        val *= REMA_PX
    return int(round(val))


def _top_commas(text: str) -> List[str]:
    out: List[str] = []
    depth, buf = 0, []
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            out.append("".join(buf))
            buf = []
            continue
        buf.append(ch)
    out.append("".join(buf))
    return [p.strip() for p in out if p.strip()]


def parse_media(prelude: str) -> Optional[List[Interval]]:
    """Media prelude -> viewport intervals, or None when undecidable.

    Decidable: ``(min-width: L)``, ``(max-width: U)``, ``(width: W)`` and
    ``and``-conjunctions of them; comma list = union; ``all``/``screen``
    match every viewport; ``not all`` matches none. Anything else
    (prefers-color-scheme, hover, range syntax, ``or``, unknown media
    types) makes the whole prelude undecidable — undecided never guesses.
    """
    p = (prelude or "").strip()
    if not p:
        return [Interval(0, None)]
    union: List[Interval] = []
    for branch in _top_commas(p):
        iv = _parse_branch(branch)
        if iv is None:
            return None
        union.extend(iv)
    return union


def _parse_branch(branch: str) -> Optional[List[Interval]]:
    b = branch.strip()
    low = b.lower()
    if low == "not all":
        return []
    if low in ("all", "screen"):
        return [Interval(0, None)]
    m = re.match(r"^only\s+(all|screen)\b\s*(?:and\s*(.*))?$", low)
    if m:
        rest = m.group(2) or ""
        if not rest:
            return [Interval(0, None)]
        return _conj_intervals(rest)
    return _conj_intervals(b)


def _conj_intervals(text: str) -> Optional[List[Interval]]:
    parts = [p.strip() for p in re.split(r"\band\b", text, flags=re.I) if p.strip()]
    if not parts:
        return None
    lo, hi = 0, None
    saw_feature = False
    for part in parts:
        pm = re.match(r"^\(\s*(.*?)\s*\)$", part)
        core = pm.group(1) if pm else part
        if re.fullmatch(r"(?:all|screen)", core.strip(), re.I):
            continue  # media type only: no width constraint
        if pm is None and ":" not in core:
            return None  # bare media type / unknown keyword
        val: Optional[int] = None
        kind = ""
        for kind, rx in (("min", _MINWIDTH_RE), ("max", _MAXWIDTH_RE),
                         ("eq", _WIDTH_RE)):
            mm = rx.match(core)
            if mm:
                val = _width_len(mm.group(1))
                break
        if val is None:
            return None
        saw_feature = True
        if kind == "min":
            lo = max(lo, val)
        elif kind == "max":
            hi = val if hi is None else min(hi, val)
        else:
            lo, hi = val, val
    if not saw_feature:
        return None
    if hi is not None and hi < lo:
        return []
    return [Interval(lo, hi)]


# --------------------------------------------------------------------------
# track lists -> column counts
# --------------------------------------------------------------------------

def _split_tracks(value: str) -> List[str]:
    out: List[str] = []
    depth, buf = 0, []
    for ch in value:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        if ch == " " and depth == 0:
            if buf:
                out.append("".join(buf))
                buf = []
            continue
        buf.append(ch)
    if buf:
        out.append("".join(buf))
    return out


_TRACK_KEYWORDS = {"auto", "max-content", "min-content", "dense", "sparse",
                   "span", "start", "end", "flex", "stretch"}


def parse_track_count(value: str) -> Tuple[Optional[int], bool, bool]:
    """Return ``(columns, autofit, unparseable)`` for a track list.

    ``none`` -> (0, False, False): no explicit columns (single implicit
    column); not a balanced multi-column grid. ``repeat(N, …)`` sums N
    tracks; ``minmax(…)``/``auto``/``fr``/lengths count as one track each.
    ``repeat(auto-fit|auto-fill, …)`` -> autofit. var()/calc()/subgrid/
    nested repeat without integer count/named-line-only lists ->
    unparseable (AU3).
    """
    v = " ".join((value or "").split())
    if not v:
        return None, False, False
    low = v.lower()
    if low == "none":
        return 0, False, False
    if "subgrid" in low:
        return None, False, True
    if "var(" in low or "calc(" in low or "attr(" in low:
        return None, False, True
    if _AUTOFIT_RE.match(v):
        return None, True, False
    total = 0
    for track in _split_tracks(v):
        rm = _REPEAT_N_RE.match(track)
        if rm:
            if "repeat(" in track[rm.end():].lower():
                return None, False, True  # nested repeat
            total += int(rm.group(1))
            continue
        t = track.lower()
        if re.match(r"^\[.*\]$", t):
            continue  # pure named-line token: not a track
        if re.match(r"^[+-]?[\d.]", t):
            total += 1  # <number>fr / length / percentage
        elif re.match(r"^[a-z][-\w]*\(", t):
            total += 1  # minmax() / fit-content() / …
        elif t in _TRACK_KEYWORDS:
            total += 1
        else:
            return None, False, True  # bare ident / vendor junk
    if total <= 0:
        return None, False, True
    return total, False, False


# --------------------------------------------------------------------------
# HTML collection: candidate grid containers + direct children
# --------------------------------------------------------------------------
_AUTO_CLOSE = {
    "li": {"li"},
    "p": {"address", "article", "aside", "blockquote", "details", "div",
          "dl", "fieldset", "figcaption", "figure", "footer", "form", "h1",
          "h2", "h3", "h4", "h5", "h6", "header", "hr", "main", "nav", "ol",
          "p", "pre", "section", "table", "ul"},
    "dt": {"dt", "dd"}, "dd": {"dt", "dd"},
    "tr": {"tr"}, "td": {"td", "th"}, "th": {"td", "th"},
    "option": {"option"},
}


def _attrs_map(attrs: Sequence[Tuple[str, Optional[str]]]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for k, v in attrs:
        out[k.lower()] = v if v is not None else ""
    return out


def _class_set(amap: Dict[str, str]) -> Set[str]:
    return set((amap.get("class") or "").split())


class _Collector(HTMLParser):
    """One structural walk: candidate containers + their direct children.

    Containers are recorded on vocabulary (a class/id token matching
    GALLERY_TOKEN_RE), a semantic list/section tag carrying a class or id,
    or an inline ``display:grid`` — a *candidate* filter only; the CSS
    cascade below decides who is actually a grid. Each element attaches as
    a CARD only to the nearest open container frame; deeper descendants
    stay inside that card's subtree. ``<img>`` presence propagates upward
    on frame close, so a card counts as a thumbnail when its subtree
    opens an image. Optional-close tags (``li``, ``p``, ``td``…) are
    honoured so the census survives sloppy HTML.
    """

    def __init__(self, file: str) -> None:
        super().__init__(convert_charrefs=True)
        self.file = file
        self.grids: List[GridModel] = []
        # frame: [tag, amap, role, obj, img_flag, ancestors]; role in
        # {"grid", "card", "other"}; obj = GridModel | CardModel | None
        self.frames: List[List] = []

    def handle_starttag(self, tag: str,
                         attrs: Sequence[Tuple[str, Optional[str]]]) -> None:
        self._auto_close(tag)
        self._enter(tag, _attrs_map(attrs), False)

    def handle_startendtag(self, tag: str,
                           attrs: Sequence[Tuple[str, Optional[str]]]) -> None:
        self._enter(tag, _attrs_map(attrs), True)

    def handle_endtag(self, tag: str) -> None:
        for i in range(len(self.frames) - 1, -1, -1):
            if self.frames[i][0] == tag:
                self._close(i)
                return
        # stray close tag with no opener: ignore

    def finish(self) -> None:
        while self.frames:
            self._close(len(self.frames) - 1)

    def _auto_close(self, tag: str) -> None:
        victims = _AUTO_CLOSE.get(tag)
        if not victims:
            return
        while self.frames and self.frames[-1][0] in victims:
            self._close(len(self.frames) - 1)

    def _close(self, idx: int) -> None:
        inner = self.frames[idx:]
        img = any(fr[4] for fr in inner)
        frame = inner[0]
        del self.frames[idx:]
        if frame[2] == "card" and frame[3] is not None:
            frame[3].has_img = frame[3].has_img or img
        if img and self.frames:
            self.frames[-1][4] = True

    def _is_container(self, tag: str, amap: Dict[str, str]) -> bool:
        if tag in VOID_TAGS:
            return False  # an img/br cannot be a grid container
        if re.search(r"display\s*:\s*(?:inline-)?grid",
                     amap.get("style", ""), re.I):
            return True
        if GALLERY_TOKEN_RE.search(self._vocab(amap)):
            return True
        return tag in CANDIDATE_TAGS and bool(
            (amap.get("class") or "").strip() or (amap.get("id") or "").strip())

    def _vocab(self, amap: Dict[str, str]) -> str:
        return " ".join((amap.get("class") or "").split()
                        + [amap.get("id") or ""])

    def _enter(self, tag: str, amap: Dict[str, str],
               self_closing: bool) -> None:
        line = self.getpos()[0]
        top = self.frames[-1] if self.frames else None
        if top is not None and top[2] == "grid":
            # direct child of a grid container: always a CARD, never a
            # nested grid — even when its own class says "gallery".
            card = CardModel(
                tag=tag, attrs=amap, classes=_class_set(amap),
                elem_id=amap.get("id", ""), line=line,
                style_decls=_parse_decls(amap.get("style", "")),
                in_template=(tag == "template"
                             or any(fr[0] == "template"
                                    for fr in self.frames)),
                hidden_attr="hidden" in amap,
                has_img=(tag == "img"))
            top[3].children.append(card)
            if self_closing or tag in VOID_TAGS:
                return  # leaf card: nothing can nest inside
            anc = [(fr[0], _class_set(fr[1]), fr[1].get("id", ""))
                   for fr in self.frames]
            self.frames.append([tag, amap, "card", card,
                                tag == "img", anc])
            return
        if self_closing or tag in VOID_TAGS:
            if tag == "img" and self.frames:
                self.frames[-1][4] = True
            return  # cannot hold children: never a container frame
        anc = [(fr[0], _class_set(fr[1]), fr[1].get("id", ""))
               for fr in self.frames]
        if self._is_container(tag, amap):
            grid = GridModel(
                file=self.file, tag=tag, attrs=amap,
                classes=_class_set(amap), elem_id=amap.get("id", ""),
                line=line, ancestors=anc,
                style_decls=_parse_decls(amap.get("style", "")))
            self.grids.append(grid)
            self.frames.append([tag, amap, "grid", grid, False, anc])
        else:
            self.frames.append([tag, amap, "other", None, False, anc])


def collect_html(path: Path) -> Tuple[List[GridModel], str]:
    """Parse one HTML file -> (candidate grid containers, raw text)."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise InputError(f"cannot read {path}: {exc}") from exc
    col = _Collector(str(path))
    col.feed(text)
    col.close()
    col.finish()
    return col.grids, text


def _link_attrs(tag: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for m in ATTR_RE.finditer(tag):
        v = m.group(3) if m.group(3) is not None else (
            m.group(4) if m.group(4) is not None else (m.group(5) or ""))
        out[m.group(1).lower()] = v
    return out


@dataclass
class Origin:
    path: str
    rules: List[Rule]


def _gather_origins(html_path: Path, text: str,
                    cache: Dict[str, Optional[List[Rule]]],
                    banned: Sequence[str]) -> List[Origin]:
    """Linked local stylesheets + inline <style> blocks, page-scoped.

    Remote/data URLs are skipped by design (air-gap: never fetched).
    Missing or unreadable files vanish — a stylesheet a page cannot load
    cannot paint it. Linked ``media`` preludes that are undecidable mark
    every rule of that sheet unresolvable (AU3), never a silent guess.
    """
    origins: List[Origin] = []
    seen: Set[str] = set()
    for m in LINK_RE.finditer(text):
        amap = _link_attrs(m.group(0))
        if "stylesheet" not in (amap.get("rel") or "").lower():
            continue
        rel = (amap.get("href") or "").strip()
        if not rel or re.match(r"^(https?:)?//", rel) or rel.startswith("data:"):
            continue
        rel = rel.split("#", 1)[0].split("?", 1)[0]
        if not rel:
            continue
        try:
            target = (html_path.parent / rel).resolve()
        except OSError:
            continue
        disp = str(target)
        if any(disp.startswith(b) for b in banned):
            raise InputError(f"air-gap rule: {html_path} links banned "
                             f"origin {disp}")
        media = amap.get("media", "")
        media_ok = parse_media(media) is not None if media else True
        key = disp + "\x00" + ("m" if media_ok else "u")
        if key in seen:
            continue
        seen.add(key)
        rules = cache.get(key)
        if rules is None:
            if not target.is_file():
                cache[key] = []
                continue
            try:
                css = target.read_text(encoding="utf-8", errors="replace")
            except OSError as exc:
                raise InputError(f"cannot read {target}: {exc}") from exc
            rules = parse_css(css, target.name)
            if not media_ok:
                rules = [Rule(r.selectors, r.theme, r.decls, r.line, r.order,
                              r.specificity, r.origin,
                              (r.media + " && " + media).strip())
                         for r in rules]
            cache[key] = rules
        origins.append(Origin(target.name, rules))
    for css, start_line in extract_style_blocks(text):
        origins.append(
            Origin(f"{html_path.name}<style@{start_line}>",
                   parse_css(css, f"{html_path.name}:<style>")))
    return origins


# --------------------------------------------------------------------------
# column resolution: cascade winner per container per viewport
# --------------------------------------------------------------------------

def _collect_col_rules(origins: Sequence[Origin]) -> List[ColRule]:
    out: List[ColRule] = []
    for origin in origins:
        for rule in origin.rules:
            gtc = rule.decls.get("grid-template-columns")
            if gtc is None:
                continue
            columns, autofit, unp = parse_track_count(gtc)
            out.append(ColRule(columns, autofit, unp, tuple(rule.selectors),
                               rule.media, parse_media(rule.media),
                               rule.line, rule.order, rule.specificity,
                               origin.path))
    return out


@dataclass
class Resolved:
    columns: Optional[int] = None   # explicit fixed column count
    autofit: bool = False
    ambiguous: bool = False
    origin: str = ""
    line: int = 0
    media: str = ""
    inline: bool = False


def resolve_columns(grid: GridModel, col_rules: Sequence[ColRule],
                    vw: int) -> Resolved:
    """Cascade winner for this container at viewport *vw*.

    An inline ``style`` attribute beats every author selector (cascade
    origin), so it short-circuits the stylesheet walk entirely. Otherwise
    the winner is the matching rule with the greatest
    ``(specificity, document order)`` — the same law W564/W566 pinned.
    """
    inline = grid.style_decls.get("grid-template-columns")
    if inline is not None:
        columns, autofit, unp = parse_track_count(inline)
        return Resolved(columns, autofit, unp, "<style attribute>",
                        grid.line, "inline", True)
    best: Optional[ColRule] = None
    best_key: Optional[Tuple] = None
    for cr in col_rules:
        if not _col_rule_applies(cr, grid, vw):
            continue
        key = (cr.spec, cr.order)
        if best_key is None or key > best_key:
            best, best_key = cr, key
    if best is None:
        return Resolved()
    if best.intervals is None or best.unparseable:
        return Resolved(ambiguous=True, origin=best.origin, line=best.line,
                        media=best.media)
    if best.autofit:
        return Resolved(autofit=True, origin=best.origin, line=best.line,
                        media=best.media)
    return Resolved(best.columns, origin=best.origin, line=best.line,
                    media=best.media)


def _col_rule_applies(cr: ColRule, grid: GridModel, vw: int) -> bool:
    if cr.intervals is not None and not any(iv.covers(vw)
                                            for iv in cr.intervals):
        return False
    for sel in cr.selectors:
        ps = parse_selector(sel)
        if ps.unsupported:
            continue
        if not compound_matches(ps.subject, grid.tag, grid.classes,
                                grid.elem_id, grid.attrs):
            continue
        if not ancestors_match(grid.ancestors, ps.ancestors):
            continue
        return True
    return False


# --------------------------------------------------------------------------
# card overlays: spans + hiding, per viewport
# --------------------------------------------------------------------------

@dataclass
class CardState:
    card: CardModel
    span: int = 1
    full_span: bool = False
    hidden: bool = False
    ambiguous: bool = False
    why_ambiguous: str = ""


_SPAN_NUM_RE = re.compile(r"^span\s+(\d+)$", re.I)
_END_LINE_RE = re.compile(r"^(?:span\s+\d+\s+)?(?:auto|-?\d+|start|end)\s+"
                          r"(?:/\s*(?:auto|-?\d+|start|end))?$", re.I)


def _grid_item_rules(origins: Sequence[Origin], prop: str
                     ) -> List[Tuple[Rule, str]]:
    out: List[Tuple[Rule, str]] = []
    for origin in origins:
        for rule in origin.rules:
            val = rule.decls.get(prop)
            if val is not None:
                out.append((rule, val))
    return out


def _overlay_value(elem_tag: str, elem_classes: Set[str], elem_id: str,
                   elem_attrs: Dict[str, str],
                   ancestors: Sequence[Tuple[str, Set[str], str]],
                   style_decls: Dict[str, str],
                   rules: Sequence[Tuple[Rule, str]],
                   vw: int) -> Tuple[Optional[str], bool, str]:
    """Winning declaration value for one grid-item property at *vw*.

    Returns ``(value_or_None, ambiguous, reason)``. Inline style wins;
    otherwise the highest ``(specificity, order)`` selector matching this
    exact element (subject match + loose ancestor chain), restricted to
    rules whose media prelude covers *vw*. An undecidable prelude on the
    potential winner makes the answer ambiguous — never a guess.
    """
    best: Optional[Tuple] = None
    best_key: Optional[Tuple] = None
    ambiguous_hit: Optional[str] = None
    for rule, val in rules:
        matched = False
        for sel in rule.selectors:
            ps = parse_selector(sel)
            if ps.unsupported:
                continue
            if not compound_matches(ps.subject, elem_tag, elem_classes,
                                    elem_id, elem_attrs):
                continue
            if not ancestors_match(ancestors, ps.ancestors):
                continue
            matched = True
            break
        if not matched:
            continue
        ivs = parse_media(rule.media)
        key = (rule.specificity, rule.order)
        if ivs is None:
            if best is None or key > best_key:
                ambiguous_hit = (f"selector `{', '.join(rule.selectors)}` "
                                 f"media `@media {rule.media}` undecidable")
            continue
        if not any(iv.covers(vw) for iv in ivs):
            continue
        if best_key is None or key > best_key:
            best, best_key = (rule, val), key
            ambiguous_hit = None
    if best is not None:
        return best[1], False, ""
    if ambiguous_hit is not None:
        return None, True, ambiguous_hit
    return None, False, ""


def _span_of(value: str) -> Tuple[int, bool, bool]:
    """``grid-column`` value -> (span, full_span, ambiguous)."""
    low = " ".join(value.split()).lower()
    if low in ("auto", "span auto"):
        return 1, False, False
    if re.match(r"^1\s*/\s*-1$", low) or \
            re.match(r"^span\s+\d+\s*/\s*span\s+-1$", low) or \
            re.match(r"^-?\d+\s*/\s*span\s+-1$", low):
        return 1, True, False
    if re.match(r"^(?:auto|-?\d+|start|end|span\s+\d+)\s*/\s*-1$", low):
        return 1, True, False  # ends at last line: full-width row
    m = re.match(r"^(-?\d+|auto|start|end)\s*/\s*span\s+(\d+)$", low)
    if m:
        return int(m.group(2)), False, False
    m2 = re.match(r"^(-?\d+)\s*/\s*(-?\d+)$", low)
    if m2:
        a, b = int(m2.group(1)), int(m2.group(2))
        n = abs(b - a)
        return (n if n > 0 else 1), False, False
    m3 = _SPAN_NUM_RE.match(low)
    if m3:
        return int(m3.group(1)), False, False
    if "var(" in low or "attr(" in low or "min(" in low or "max(" in low \
            or "clamp(" in low:
        return 1, False, True
    if _END_LINE_RE.match(low):
        return 1, False, False
    return 1, False, True


def _card_states(grid: GridModel, origins: Sequence[Origin],
                 vw: int) -> Tuple[List[CardState], bool]:
    """Per-card hidden + span state at viewport *vw*.

    A card is hidden when it carries ``hidden``, sits inside a
    ``<template>``, or wins a ``display:none`` declaration. ``grid-row``
    placement or a column-flow auto axis make the ROW model undecidable
    for that grid (returned flag -> AU3).
    """
    gc_rules = _grid_item_rules(origins, "grid-column")
    gcs_rules = _grid_item_rules(origins, "grid-column-start")
    disp_rules = _grid_item_rules(origins, "display")
    flow_rules = _grid_item_rules(origins, "grid-auto-flow")
    row_rules = _grid_item_rules(origins, "grid-row")
    states: List[CardState] = []
    ambiguous_flow = False
    for card in grid.children:
        st = CardState(card)
        if card.in_template or card.hidden_attr:
            st.hidden = True
            states.append(st)
            continue
        disp, amb, why = _overlay_value(card.tag, card.classes, card.elem_id,
                                        card.attrs,
                                        grid.ancestors + [(grid.tag,
                                                           grid.classes,
                                                           grid.elem_id)],
                                        card.style_decls, disp_rules, vw)
        if amb:
            st.ambiguous = True
            st.why_ambiguous = f"display: {why}"
        elif disp is not None and disp.strip().lower() in ("none", "contents"):
            st.hidden = True
            states.append(st)
            continue
        inline_gc = card.style_decls.get("grid-column")
        inline_gcs = card.style_decls.get("grid-column-start")
        gc_val = inline_gc
        if gc_val is None:
            gc_val, amb, why = _overlay_value(
                card.tag, card.classes, card.elem_id, card.attrs,
                grid.ancestors + [(grid.tag, grid.classes, grid.elem_id)],
                {}, gc_rules, vw)
            if amb:
                st.ambiguous = True
                st.why_ambiguous = f"grid-column: {why}"
        if gc_val is None and inline_gcs is None:
            gcs_val, amb, why = _overlay_value(
                card.tag, card.classes, card.elem_id, card.attrs,
                grid.ancestors + [(grid.tag, grid.classes, grid.elem_id)],
                {}, gcs_rules, vw)
            if amb:
                st.ambiguous = True
                st.why_ambiguous = f"grid-column-start: {why}"
            if gcs_val is not None:
                gc_val = gcs_val
        elif gc_val is None:
            gc_val = inline_gcs
        if gc_val is not None:
            span, full, amb_span = _span_of(gc_val)
            if amb_span:
                st.ambiguous = True
                if not st.why_ambiguous:
                    st.why_ambiguous = f"grid-column `{gc_val}` undecidable"
            st.span, st.full_span = span, full
        row_val = card.style_decls.get("grid-row")
        if row_val is None:
            row_val, _a, _w = _overlay_value(
                card.tag, card.classes, card.elem_id, card.attrs,
                grid.ancestors + [(grid.tag, grid.classes, grid.elem_id)],
                {}, row_rules, vw)
        if row_val is not None and row_val.strip().lower() != "auto":
            st.ambiguous = True
            st.why_ambiguous = "explicit grid-row placement"
        states.append(st)
    flow_val = grid.style_decls.get("grid-auto-flow")
    if flow_val is None:
        flow_val, amb, _w = _overlay_value(
            grid.tag, grid.classes, grid.elem_id, grid.attrs,
            grid.ancestors, {}, flow_rules, vw)
        if amb:
            ambiguous_flow = True
    if flow_val and re.search(r"\bcolumn\b", flow_val, re.I):
        ambiguous_flow = True
    return states, ambiguous_flow


# --------------------------------------------------------------------------
# auto-placement simulation (sparse, the CSS Grid 1 default flow)
# --------------------------------------------------------------------------

@dataclass
class PlacedRow:
    cards: int = 0
    fill: int = 0
    has_full: bool = False


@dataclass
class Placement:
    rows: List[PlacedRow] = field(default_factory=list)
    over_span: List[CardState] = field(default_factory=list)


def simulate_placement(states: Sequence[CardState],
                       cols: int) -> Placement:
    """Lay visible, decided cards into rows of *cols* tracks, sparse flow.

    An item too wide for the declared grid (§8.3) grows IMPLICIT tracks:
    it takes a row of its own and is collected in ``over_span`` for G2.
    A full-span item (``grid-column: 1 / -1``) also takes its own row.
    """
    pl = Placement()
    cur: Optional[PlacedRow] = None
    for st in states:
        if st.hidden:
            continue
        span = st.span
        if st.full_span:
            span = cols
        if span > cols:
            pl.over_span.append(st)
            cur = PlacedRow(cards=1, fill=span, has_full=st.full_span)
            pl.rows.append(cur)
            continue
        if cur is None or cur.fill + span > cols:
            cur = PlacedRow()
            pl.rows.append(cur)
        cur.cards += 1
        cur.fill += span
        if st.full_span:
            cur.has_full = True
    return pl


def interior_holes(pl: Placement, cols: int) -> int:
    """Rows before the last one that auto-placement left partially empty."""
    if len(pl.rows) <= 1:
        return 0
    return sum(1 for r in pl.rows[:-1] if 0 < r.fill < cols)


# --------------------------------------------------------------------------
# gallery-ness gate + judgment
# --------------------------------------------------------------------------

def is_gallery(grid: GridModel, visible: Sequence[CardModel]) -> bool:
    if len(visible) < 2:
        return False
    if GALLERY_TOKEN_RE.search(" ".join(sorted(grid.classes))
                              + " " + grid.elem_id):
        return True
    imgs = sum(1 for c in visible if c.has_img)
    return imgs * 2 >= len(visible)


def _container_label(grid: GridModel) -> str:
    ident = grid.elem_id or (sorted(grid.classes)[0] if grid.classes else "")
    return f"{grid.tag}.{ident}#{grid.line}" if ident else \
        f"{grid.tag}#{grid.line}"


class _GridJudge:
    """One container: dedupes findings across sampled viewports."""

    def __init__(self, grid: GridModel, all_grids: bool) -> None:
        self.grid = grid
        self.all_grids = all_grids
        self.label = _container_label(grid)
        self.seen: Set[Tuple] = set()
        self.findings: List[Finding] = []
        self.judged = False
        self.hidden_census: Set[int] = set()
        self.amb_sources: Set[str] = set()
        self.autofit_seen = False

    def _add(self, code: str, sev: str, message: str, detail: Dict,
             key: Optional[Tuple] = None) -> None:
        k = key if key is not None else code
        if k in self.seen:
            return
        self.seen.add(k)
        self.findings.append(Finding(code, sev, self.grid.file,
                                     self.grid.line, self.label, message,
                                     detail))

    def viewport(self, vw: int, resolved: Resolved,
                 states: Sequence[CardState], flow_ambiguous: bool,
                 desktop_floor: int) -> None:
        if resolved.ambiguous or flow_ambiguous:
            self.amb_sources.add(resolved.origin or "grid-auto-flow")
            return
        if resolved.autofit:
            self.autofit_seen = True
            return
        cols = resolved.columns
        if cols is None or cols < 2:
            return          # single implicit column cannot strand a row
        visible_cards = [st.card for st in states if not st.hidden]
        self.hidden_census.update(
            id(st.card) for st in states if st.hidden)
        if any(st.ambiguous for st in states):
            self.amb_sources.add("card grid-column")
            return
        if not self.all_grids and not is_gallery(self.grid, visible_cards):
            if len(visible_cards) >= 2:
                self._add("AU4_not_a_gallery_grid", SEV_ADVISORY,
                          f"{cols}-col grid with {len(visible_cards)} "
                          "non-card children: counted, not judged",
                          {"viewport": vw, "cards": len(visible_cards)})
            return
        self.judged = True
        pl = simulate_placement(states, cols)
        desktop = vw >= desktop_floor
        if pl.over_span and desktop:
            worst = max(st.span for st in pl.over_span)
            self._add("G2_span_wider_than_grid", SEV_ERROR,
                      f"card spans {worst} columns but the grid declares "
                      f"{cols} at {vw}px: CSS Grid 1 §8.3 grows implicit "
                      "tracks and the gallery overflows its layout",
                      {"viewport": vw, "columns": cols, "span": worst,
                       "rule": f"{resolved.origin}:{resolved.line}"},
                      key=("G2", cols))
        if interior_holes(pl, cols):
            self._add("W3_interior_row_hole", SEV_WARNING,
                      f"a wide card forced sparse auto-placement to leave "
                      f"a hole in an interior row at {vw}px "
                      f"({cols} columns)",
                      {"viewport": vw, "columns": cols,
                       "rows": [r.fill for r in pl.rows]},
                      key=("W3", cols))
        last = pl.rows[-1] if pl.rows else None
        if last is not None and len(pl.rows) > 1:
            if last.cards == 1 and not last.has_full:
                if desktop:
                    self._add("G1_desktop_orphan_row", SEV_ERROR,
                              f"final row strands 1 card under "
                              f"{len(pl.rows) - 1} full rows of {cols} at "
                              f"{vw}px: fix the count, span the card, or "
                              "drop the last card",
                              {"viewport": vw, "columns": cols,
                               "cards": sum(r.cards for r in pl.rows),
                               "rows": len(pl.rows)},
                              key=("G1", cols))
                else:
                    self._add("W1_orphan_below_desktop", SEV_WARNING,
                              f"final row strands 1 card at {vw}px "
                              f"({cols} columns) — sub-desktop only",
                              {"viewport": vw, "columns": cols},
                              key=("W1", cols))
            elif last.cards >= 2 and last.fill * 2 <= cols:
                self._add("W2_desktop_trailing_gap", SEV_WARNING,
                          f"final row fills {last.fill}/{cols} tracks with "
                          f"{last.cards} cards at {vw}px: ragged tail",
                          {"viewport": vw, "columns": cols},
                          key=("W2", cols))

    def finish(self) -> None:
        if self.hidden_census:
            self._add("AU2_hidden_cards", SEV_ADVISORY,
                      f"{len(self.hidden_census)} card(s) hidden by the "
                      "document (display:none / hidden / template): "
                      "excluded from the balance math",
                      {"hidden": len(self.hidden_census),
                       "total_children": len(self.grid.children)})
        if self.amb_sources:
            self._add("AU3_ambiguous_cascade", SEV_ADVISORY,
                      "row model undecidable from source (" +
                      "; ".join(sorted(self.amb_sources)) +
                      "): not judged rather than guessed",
                      {"sources": sorted(self.amb_sources)})
        if self.autofit_seen:
            self._add("AU1_auto_fit_columns", SEV_ADVISORY,
                      "repeat(auto-fit|auto-fill): column count depends on "
                      "rendered container width, unknowable from source",
                      {})


# --------------------------------------------------------------------------
# audit driver
# --------------------------------------------------------------------------

def _iter_html(roots: Sequence[str]) -> List[Path]:
    files: List[Path] = []
    for root in roots:
        p = Path(root)
        try:
            rp0 = str(p.resolve())
        except OSError:
            rp0 = str(p)
        if any(rp0.startswith(b) for b in BANNED_PREFIXES):
            raise InputError(f"air-gap rule: {rp0} is inside a protected "
                             "archive")
        if p.is_file():
            if p.suffix.lower() in HTML_EXTS:
                files.append(p)
            continue
        if not p.is_dir():
            raise InputError(f"root not found: {root}")
        for q in sorted(p.rglob("*")):
            if q.is_symlink() or not q.is_file():
                continue
            if q.suffix.lower() in HTML_EXTS:
                files.append(q)
    uniq: Dict[str, Path] = {}
    for f in files:
        try:
            rp = str(f.resolve())
        except OSError:
            rp = str(f)
        if any(rp.startswith(b) for b in BANNED_PREFIXES):
            raise InputError(f"air-gap rule: {rp} is inside a protected "
                             "archive")
        uniq.setdefault(rp, f)
    if not uniq:
        raise InputError("no .html/.htm files under the given roots")
    return [uniq[k] for k in sorted(uniq)]


def audit(roots: Sequence[str], *, viewports: Sequence[int] = DEFAULT_SAMPLES,
          desktop: int = DEFAULT_DESKTOP, all_grids: bool = False,
          strict: bool = False) -> Report:
    """Audit every HTML page under *roots*. Read-only, deterministic."""
    files = _iter_html(roots)
    samples = sorted(set(int(v) for v in viewports))
    if not samples or samples[0] < 1:
        raise InputError("viewports must be positive widths")
    rep = Report(roots=len(roots), html_files=len(files))
    rule_cache: Dict[str, Optional[List[Rule]]] = {}
    origin_paths: Set[str] = set()
    for path in files:
        grids, text = collect_html(path)
        origins = _gather_origins(path, text, rule_cache, BANNED_PREFIXES)
        for o in origins:
            if "<style@" not in o.path:
                origin_paths.add(o.path)
        col_rules = _collect_col_rules(origins)
        rep.css_origins = len(origin_paths)
        rep.grids += len(grids)
        for grid in grids:
            judge = _GridJudge(grid, all_grids)
            for vw in samples:
                resolved = resolve_columns(grid, col_rules, vw)
                states, flow_amb = _card_states(grid, origins, vw)
                judge.viewport(vw, resolved, states, flow_amb, desktop)
            judge.finish()
            rep.gallery_grids += 1 if judge.judged else 0
            rep.findings.extend(judge.findings)
    for f in rep.findings:
        rep.law_counts[f.code] = rep.law_counts.get(f.code, 0) + 1
    rep.findings.sort(key=lambda f: (f.file, f.line, f.code, f.container))
    return rep


# --------------------------------------------------------------------------
# rendering
# --------------------------------------------------------------------------

def to_json(report: Report) -> str:
    body = {
        "schema": SCHEMA, "version": VERSION,
        "summary": {"roots": report.roots, "html_files": report.html_files,
                    "css_origins": report.css_origins,
                    "grids": report.grids,
                    "gallery_grids": report.gallery_grids,
                    "errors": len(report.errors),
                    "warnings": len(report.warnings),
                    "advisories": len(report.advisories)},
        "law_counts": {k: report.law_counts[k]
                       for k in sorted(report.law_counts)},
        "findings": [f.as_dict() for f in report.findings],
    }
    return json.dumps(body, indent=1, sort_keys=True)


def to_md(report: Report) -> str:
    out = [f"# mm2 gallery grid balance — v{VERSION}", "",
           f"Scanned {report.html_files} HTML file(s) in {report.roots} "
           f"root(s); {report.grids} candidate grid container(s), "
           f"{report.gallery_grids} judged as galleries, "
           f"{report.css_origins} CSS origin(s).", "",
           f"**{len(report.errors)} error / {len(report.warnings)} warning "
           f"/ {len(report.advisories)} advisory**", ""]
    for sev, title in ((SEV_ERROR, "ERRORS"), (SEV_WARNING, "WARNINGS"),
                       (SEV_ADVISORY, "CENSUS / ADVISORIES")):
        items = report._by(sev)
        out.append(f"## {title} ({len(items)})")
        out.append("")
        for f in items:
            out.append(f"- `{f.file}:{f.line}` **{f.code}** "
                       f"[{f.container}] — {f.message}")
        out.append("")
    return "\n".join(out)


def _print_human(report: Report, quiet: bool) -> None:
    if quiet:
        counts = ", ".join(f"{report.law_counts[c]} {c}"
                           for c in sorted(report.law_counts))
        print(f"{report.html_files} file(s), {report.grids} grid(s), "
              f"{report.gallery_grids} judged gallery grid(s): "
              + (counts if counts else "clean"))
        return
    print(to_md(report))


def _parse_viewports(text: str) -> List[int]:
    out: List[int] = []
    for tok in text.split(","):
        tok = tok.strip()
        if not tok:
            continue
        try:
            v = int(tok)
        except ValueError:
            raise InputError(f"viewport not an integer: {tok!r}") from None
        if v < 1:
            raise InputError(f"viewport must be >= 1px: {v}")
        out.append(v)
    if not out:
        raise InputError("--viewports parsed to an empty list")
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="mm2_thumb_grid_bal.py",
        description="Gallery thumbnail grid balance auditor: does the "
                    "final desktop row strand an orphan card, or does a "
                    "span outgrow the declared columns? Pure stdlib, "
                    "offline, read-only.")
    ap.add_argument("roots", nargs="+", help="dirs/files to scan (.html/.htm)")
    ap.add_argument("--json", action="store_true", help="machine-readable report")
    ap.add_argument("--quiet", action="store_true", help="one summary line")
    ap.add_argument("--strict", action="store_true",
                    help="warnings and advisories also gate the exit code")
    ap.add_argument("--desktop", type=int, default=DEFAULT_DESKTOP,
                    help=f"desktop viewport floor px (default {DEFAULT_DESKTOP})")
    ap.add_argument("--viewports", default="",
                    help="comma-separated sample widths px "
                         f"(default {';'.join(map(str, DEFAULT_SAMPLES))})")
    ap.add_argument("--all-grids", action="store_true",
                    help="judge every grid container, not only galleries")
    ap.add_argument("--version", action="version",
                    version=f"%(prog)s {VERSION} (schema {SCHEMA})")
    args = ap.parse_args(argv)
    try:
        samples = _parse_viewports(args.viewports) if args.viewports \
            else list(DEFAULT_SAMPLES)
        if args.desktop < 1:
            raise InputError("--desktop must be >= 1px")
        rep = audit(args.roots, viewports=samples, desktop=args.desktop,
                    all_grids=args.all_grids, strict=args.strict)
    except InputError as exc:
        print(f"input error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(to_json(rep))
    else:
        _print_human(rep, args.quiet)
    if rep.errors:
        return 1
    if args.strict and (rep.warnings or rep.advisories):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
