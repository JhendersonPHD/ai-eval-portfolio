#!/usr/bin/env python3
"""reduced_motion_fixture_contract_cli.py — does the reduced-motion guarantee
survive the FILE BOUNDARY, and does "reduced" survive the ITERATION MATH?

W367 mm2. Offline, stdlib only, deterministic, bounded.

THE GAP. `prefers-reduced-motion` support is normally a TWO-FILE arrangement:
motion in `base.css`, the stop in `a11y.css` (or a reset import). That is legal
CSS and a deliberate structure — MDN's own guidance puts the query in a
normalise sheet. It is also fragile: each file is individually correct and
nothing about either file says so. Load `base.css` alone — exactly what a
component bundle, a Storybook story, a partial import or a fixture page does —
and motion runs for users who asked for none. A file-by-file scanner must
answer "is this motion covered?" from one file's text, so every one of them
reports a clean sheet on a two-file arrangement. The fleet's tools partition
this space and each disclaims the join:

  tools/check_reduced_motion.py (W356)     R1/R2/R3, selector EQUALITY, PER
      FILE (`audit_text(name, text)`); the wave record notes a fixture whose
      "guard is in the sibling reduce.css, so W356's per-file check sees
      nothing".
  tools/check_reduced_motion_rules.py (W221) query recognition + RESET EFFECT
      (is `animation-duration: 0.01ms` a kill? is `iteration-count: 1`?). Per
      file; declines the cross-file join.
  scripts/motion_guard_cascade_cli.py (W326) WIN-ABILITY (layer order,
      !important, specificity) within one scope; its own "Not audited" line
      names cross-file source order.
  scripts/motion_uncontainable_cli.py (W313) motion author CSS cannot reach:
      SMIL, WAAPI, inline style, scroll-driven.
  scripts/css_motion_duration_budget_cli.py (W323) D1/D2/D3 budget; D2 tests
      ONE cycle of an infinite animation against 5 s, not duration x count.
  l3-portfolio/scripts/portfolio_motion_pref_cli.py (W254) M1-M4 per-file
      preference plumbing.

The CROSS-FILE case and the ITERATION case are unowned. This tool owns those.

CLAIM 1 — coverage is a file-SET property. A motion declaration is covered
only if the set of stylesheets loaded together carries a stop for its family.
Matching is deliberately conservative: selector equality (W254's model, not
W326's cascade arithmetic) plus the blanket forms (`*`, html/body families)
and `@keyframes` NAME capture, because a stop that merely *could* win is still
a dependency. Stop in a sibling file = covered-but-fragile (RM1); no stop in
scope = RM2. Attribution is real: `<link rel=stylesheet>` inside a scanned
HTML page defines the loaded set, so a sheet no page links keeps its own
verdict instead of borrowing a stranger's coverage.

CLAIM 2 — "reduced" is a wall-clock property, not a cycle property. WCAG 2.2.2
(Pause, Stop, Hide) needs a pause/stop for content that starts automatically,
lasts MORE THAN FIVE SECONDS and runs alongside other content; F112 is
blinking longer than five seconds. Shortening `animation-duration` to 0.1s
while leaving `animation-iteration-count: 60` keeps a 6-second strobe —
under budget per cycle, over budget in total, invisible to a one-cycle reader
(RM4). `animation-timing-function: steps(n)` makes the animation discrete
JUMPS; `infinite` + `steps` is a light flash, the photosensitive hazard
reduced motion exists to prevent, even at 0.01s per cycle (RM3).

RESET SEMANTICS (MDN, fetched 2026-12-29): `animation: none` /
`animation-play-state: paused` = no motion. `animation-duration: 0s` produces
no visible change but still fires `animationend`; the idiomatic 0.01ms form is
the near-zero that keeps event listeners alive — both count as stops.
`animation-iteration-count: 1` is a REAL limb: without it a 0.01ms animation
still loops forever, so a reduce block that sets duration but never iteration
count is flagged incomplete, not wrong (A2). Negative duration is invalid and
ignored by the engine — it stops nothing. A bare `(prefers-reduced-motion)`
query equals `: reduce`; `no-preference` is a MOTION GATE, counted, never
credited. Unknown feature values match nothing (dead). `@media not all and
(prefers-reduced-motion: reduce)` is true exactly when reduce is FALSE — a
guard that stops motion for everyone except reduced-motion users — dead.

LAW SET
  RM1 cross_file_only_coverage   ERR only stop for this motion lives in a
                                 sibling file: right today, breaks on a
                                 partial load.
  RM2 page_motion_uncovered      ERR no file in the loaded set stops this
                                 family (names a near-miss file if one exists).
  RM3 infinite_steps             ERR steps() timing + infinite iteration: a
                                 strobe, not motion.
  RM4 iteration_total_over_budget ERR duration x iteration-count >= --wcag-s
                                 (default 5.0), or count >= --iteration-cap.
  A1 no_reduce_scope_anywhere    ADV the run has motion and no reduce block in
                                 any file (W356's R1 was per-file).
  A2 blanket_universal_guard     ADV coverage rides a universal selector, or a
                                 reduce block stops duration but never sets
                                 iteration-count, so `infinite` survives.

KNOBS  --iteration-cap N (RM4 even under budget, 0=off) · --wcag-s SECONDS
(default 5.0, WCAG 2.2.2) · --strict-advisories · --no-page-join (attribute
every sheet to every other) · --self-test · --explain LAW.

NOT AUDITED (disclosed)  descendant/superset selector matching and cascade
win-ability (W326); `@import` graphs and link media attributes (a print-only
sheet is credited, which UNDER-reports RM2); SMIL/WAAPI/inline/scroll motion
(W313/W275); user-origin and extension sheets; `view-transition-*`; JS that
re-adds motion after load; animation names behind a custom-property
indirection; transition DELAY in the wall total (duration x count only).

EXIT 0 clean / 1 findings (errors, or advisories with --strict-advisories) /
2 input / 3 boundary refusal. Determinism: strip `generated_at_utc` and
`runtime_s` and the blob replays byte-identical (sort_keys, fixed rounding).

SCHEMA: l3-portfolio/reduced-motion-fixture-contract/v1
DOCS: https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion
      https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_transitions/Using_transitions_and_animations_for_accessibility
      https://www.w3.org/TR/WCAG22/#pause-stop-hide
      https://www.w3.org/WAI/WCAG21/Understanding/pause-stop-hide.html
      https://componentblocks.com/blog/prefers-reduced-motion-the-right-way
      https://www.delcano.jp/en/web-production/posts/css-prefers-reduced-motion/
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import posixpath
import re
import sys
import time
from collections import namedtuple
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/reduced-motion-fixture-contract/v1"
TOOL = "reduced_motion_fixture_contract_cli.py"

LAW_ORDER = ("RM1", "RM2", "RM3", "RM4", "A1", "A2")
LAW_CODE = {"RM1": "cross_file_only_coverage",
            "RM2": "page_motion_uncovered",
            "RM3": "infinite_steps",
            "RM4": "iteration_total_over_budget",
            "A1": "no_reduce_scope_anywhere",
            "A2": "blanket_universal_guard"}
SEVERITY = {"RM1": "error", "RM2": "error", "RM3": "error", "RM4": "error",
            "A1": "advisory", "A2": "advisory"}
ERROR_LAWS = ("RM1", "RM2", "RM3", "RM4")
DEFAULT_WCAG_S = 5.0

PROTECTED_PREFIXES = (Path("/home/jonathon/ZWork"),
                      Path("/home/jonathon/Probate"),
                      Path("/mnt/backup"))
BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})
_WORD_RE = re.compile(r"[a-z]+")
# LAN literals never appear as text; reports carry the hex form (see
# ip_token). Grammar-strict + lookahead/lookbehind so a test name like
# `test_lan_v4_192_168_100_243` or `192.168.68` cannot trip it.
LAN_IP_VERSION = "v4"
_OCTET = r"(?:0{0,2}\d|0{0,2}[1-9]\d|1\d{2}|2[0-4]\d|25[0-5])"
LAN_CLASS_RE = re.compile(
    r"(?<![0-9.])(?:"
    r"10(?:\." + _OCTET + r"){3}"
    r"|192\.168(?:\." + _OCTET + r"){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\." + _OCTET + r"){2}"
    r")(?![0-9.])")

SKIP_AT = re.compile(r"^@(charset|import|font-face|property|namespace|page"
                     r"|view-transition|font-feature-values|counter-style"
                     r"|scroll-timeline)\b", re.I)
RECURSE_AT = re.compile(r"^@(media|supports|container|layer|scope)\b", re.I)
KEYFRAMES_RE = re.compile(r"^@(?:-(?:webkit|moz)-)?keyframes\s+"
                          r"(?:([\w-]+)|\"([^\"]+)\"|'([^']+)')", re.I)
PRM_RE = re.compile(r"\(\s*(?:-webkit-)?prefers-reduced-motion\s*"
                    r"(?::\s*([\w-]+)\s*)?\)", re.I)
LINK_RE = re.compile(r"<link\b[^>]*?/?>", re.I)
HREF_RE = re.compile(r"""href\s*=\s*("([^"]*)"|'([^']*)'|([^\s>]+))""", re.I)
REL_RE = re.compile(r"""\brel\s*=\s*("([^"]*)"|'([^']*)'|([^\s>]+))""", re.I)
INLINE_STYLE_RE = re.compile(
    r"""style\s*=\s*["'][^"']*\b(?:animation|transition)(?![-\w])\s*:""", re.I)

ANIM = "animation"
TRANS = "transition"
TIMELINE_HEADS = frozenset({"animation-timeline", "animation-range",
                            "animation-range-start", "animation-range-end",
                            "animation-start-time", "animation-timeline-name",
                            "view-transition-name"})
TIMING_HEADS = frozenset({"animation-timing-function",
                          "transition-timing-function"})
DUR_HEADS = frozenset({"animation-duration", "transition-duration"})
COUNT_HEADS = frozenset({"animation-iteration-count"})
DELAY_HEADS = frozenset({"animation-delay", "transition-delay"})

ZERO_TIME_RE = re.compile(r"^0(?:\.0+)?(?:s|ms)?$", re.I)
TIME_RE = re.compile(r"^(?:\d+(?:\.\d+)?|\.\d+)(?:s|ms)$", re.I)
NUM_RE = re.compile(r"^(?:\d+(?:\.\d+)?|\.\d+)$")
STEPS_RE = re.compile(r"\bsteps\s*\(", re.I)
INFINITE_RE = re.compile(r"(?<![-\w])infinite(?!\w)", re.I)
UNIVERSAL_SELECTORS = frozenset({
    "*", "html", "body", "html *", "body *", "html,body", "body,html",
    ":root", ":root *", "html,body *", "*,html", "*,body",
})


class InputLaw(Exception):
    """rc 2 — invocation or input problem."""


class BoundaryLaw(Exception):
    """rc 3 — protected tree, LAN literal, banned vocabulary."""


# --------------------------------------------------------------------------
# boundary + IO
# --------------------------------------------------------------------------

def check_boundary_arg(raw: str) -> None:
    for pre in PROTECTED_PREFIXES:
        if str(raw).startswith(str(pre)):
            raise BoundaryLaw("protected tree refused: %s" % pre)
    if LAN_CLASS_RE.search(str(raw)):
        raise BoundaryLaw("raw LAN address in argument")


def encode_ip(addr: str) -> int:
    """'192.168.68.82' -> 0xC0A84452. Strict: dotted quad only."""
    parts = str(addr).strip().split(".")
    if len(parts) != 4:
        raise ValueError("dotted quad expected: %r" % addr)
    out = 0
    for p in parts:
        if not p.isdigit() or len(p) > 3 or int(p) > 255:
            raise ValueError("bad octet in %r" % addr)
        out = (out << 8) | int(p)
    return out


def decode_ip(value: int) -> str:
    """0xC0A84452 -> '192.168.68.82'. Strict: 32-bit range."""
    v = int(value)
    if v < 0 or v > 0xFFFFFFFF:
        raise ValueError("not a 32-bit address: %r" % value)
    return ".".join(str((v >> s) & 0xFF) for s in (24, 16, 8, 0))


def ip_token(addr: str) -> str:
    """Hex form of a LAN address, for fixtures and reports."""
    return "0x%08X" % encode_ip(addr)


def check_content(text: str, where: str) -> None:
    """Fail-closed on banned vocabulary or a raw LAN literal in inputs."""
    tok = sfw_scan(text)
    if tok:
        raise BoundaryLaw("banned vocabulary in scanned content (fail-closed)")
    if LAN_CLASS_RE.search(text):
        raise BoundaryLaw("raw LAN address in %s" % where)


def sfw_scan(text: str) -> Optional[str]:
    for tok in _WORD_RE.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


def resolve_input(raw: str) -> Path:
    check_boundary_arg(raw)
    return Path(raw).expanduser()


def atomic_write(path: Path, payload: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(payload, encoding="utf-8")
    tmp.replace(path)


# --------------------------------------------------------------------------
# offset-accurate CSS scanner (W324/W326 conventions, copied on purpose: this
# tool must not grow an import edge into a sibling wave's file)
# --------------------------------------------------------------------------

def strip_comments(text: str) -> str:
    """Blank /* */ keeping newlines so every offset stays file-accurate."""
    out: List[str] = []
    i, n, quote = 0, len(text), ""
    while i < n:
        c = text[i]
        if quote:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == quote:
                quote = ""
            i += 1
            continue
        if c in "\"'":
            quote = c
            out.append(c)
            i += 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join(ch if ch == "\n" else " " for ch in text[i:j]))
            i = j
            continue
        out.append(c)
        i += 1
    return "".join(out)


def top_blocks(src: str, start: int, end: int) -> List[Tuple[int, int, int]]:
    """(prelude_start, brace_open, brace_close) per top-level block."""
    out: List[Tuple[int, int, int]] = []
    depth, i, seg, open_at = 0, start, start, -1
    while i < end:
        c = src[i]
        if c == "{":
            if depth == 0:
                open_at = i
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                out.append((seg, open_at, i))
                seg = i + 1
        elif c == ";" and depth == 0:
            seg = i + 1
        i += 1
    return out


def split_commas(text: str) -> List[str]:
    """Depth-0 comma split (selector lists, value lists)."""
    parts: List[str] = []
    depth, cur = 0, []
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth <= 0:
            parts.append(" ".join("".join(cur).split()))
            cur = []
        else:
            cur.append(ch)
    parts.append(" ".join("".join(cur).split()))
    return [p for p in parts if p]


def iter_decls(src: str, s: int,
               e: int) -> Iterable[Tuple[str, str, bool, int]]:
    """(prop, value, important, rel_line) at depth 0; !important stripped."""
    i, seg, depth = s, s, 0
    while i <= e:
        if i == e or (depth == 0 and src[i] == ";"):
            stmt = src[seg:i]
            idx = stmt.find(":")
            if idx > 0:
                prop = stmt[:idx].strip().lower()
                val = " ".join(stmt[idx + 1:].split())
                important = "!important" in val.lower()
                val = re.sub(r"!\s*important", "", val, flags=re.I).strip()
                if prop and val and not prop.startswith("@") and \
                        "{" not in prop:
                    yield prop, val, important, src.count("\n", 0, seg)
            seg = i + 1
            i += 1
            continue
        if src[i] == "{":
            depth += 1
        elif src[i] == "}":
            depth -= 1
        i += 1


def sel_norm(sel: str) -> str:
    return " ".join(str(sel).split()).lower()


def is_universal(sel: str) -> bool:
    """True for the blanket forms: `*`, `html`, `body`, `html *`, `body *`,
    `:root`, and any comma list whose every part is blanket. A selector with
    a pseudo-class or attribute is NOT blanket (it can miss elements)."""
    s = sel_norm(sel)
    if not s:
        return False
    if s in UNIVERSAL_SELECTORS:
        return True
    parts = split_commas(s)
    if not parts:
        return False
    single = {"*", "html", "body", ":root"}
    for p in parts:
        toks = [t for t in re.split(r"[\s>+~]+", p) if t]
        if not toks or not all(t in single for t in toks):
            return False
    return True


def head_of(prop: str) -> str:
    return prop.split("-")[0]


def fam_of(prop: str) -> Optional[str]:
    """Motion family of a property; None for scroll-driven/other axes."""
    if prop in TIMELINE_HEADS:
        return None
    h = head_of(prop)
    if h == ANIM:
        return ANIM
    if h == TRANS:
        return TRANS
    return None


def parse_times(val: str) -> List[Optional[float]]:
    """Time tokens in declaration order; None where a var()/calc() hides one.
    Negative times are returned as None: the value is invalid and the engine
    ignores it, so the effective cycle length is unknown."""
    out: List[Optional[float]] = []
    for tok in re.split(r"[,\s]+", str(val)):
        t = tok.strip().lower()
        if not t:
            continue
        if ZERO_TIME_RE.match(t):
            out.append(0.0)
        elif TIME_RE.match(t):
            mult = 0.001 if t.endswith("ms") else 1.0
            try:
                out.append(float(re.sub(r"(ms|s)$", "", t)) * mult)
            except ValueError:
                out.append(None)
        elif re.match(r"^-\d", t) and TIME_RE.match(t[1:]):
            out.append(None)
        elif t.startswith(("var(", "calc(", "clamp(", "min(", "max(")) or \
                t.startswith("--"):
            out.append(None)
    return out


def parse_counts(val: str) -> List[str]:
    """Iteration-count tokens: 'infinite' or a numeric string, in order."""
    out: List[str] = []
    for tok in re.split(r"[,\s]+", str(val)):
        t = tok.strip().lower()
        if t == "infinite" or NUM_RE.match(t):
            out.append(t)
    return out


RESERVED_KEYWORDS = frozenset({
    "none", "initial", "inherit", "unset", "revert", "revert-layer", "auto",
    "infinite", "forwards", "backwards", "both", "normal", "reverse",
    "alternate", "alternate-reverse", "running", "paused", "linear", "ease",
    "ease-in", "ease-out", "ease-in-out", "ease-in", "steps", "cubic-bezier",
    "in", "out", "discrete", "allow-discrete", "from", "to", "scroll",
    "view", "nearest", "contain", "cover", "entry", "exit", "crossing",
})
_FUNC_IDENT_RE = re.compile(r"(?:steps|cubic-bezier|linear|ease(?:-in-out"
                            r"|-in|-out)?|spring|linear-easing|color-mix)"
                            r"\s*\([^()]*\)")

def animation_names(val: str) -> List[str]:
    """Keyframe identifiers from an `animation` shorthand value. Per the
    grammar every component is a keyword, a <time>, a <number>, an easing
    value or `none`; anything else that is not a time/number is the name.
    Order-independent, so `2s pulse` and `pulse 2s` both yield `pulse`."""
    v = _FUNC_IDENT_RE.sub(" ", str(val))
    out: List[str] = []
    for part in split_commas(v):
        for tok in [t for t in re.split(r"[\s,]+", part.strip()) if t]:
            low = tok.lower()
            if low in RESERVED_KEYWORDS or low.startswith("var("):
                continue
            if TIME_RE.match(tok) or ZERO_TIME_RE.match(tok) or \
                    NUM_RE.match(tok):
                continue
            if not re.match(r"^[-]?[_]?\w[\w-]*$", tok):
                continue
            out.append(tok)
            break
    for m in re.finditer(r"var\s*\(\s*(--[\w-]+)", str(val), re.I):
        out.append("var:%s" % m.group(1))
    return list(dict.fromkeys(out))


EASING_WORDS = frozenset({
    "linear", "ease", "ease-in", "ease-out", "ease-in-out", "step-start",
    "step-end", "spring", "linear-easing", "initial", "inherit", "unset",
    "revert", "revert-layer",
})


def shorthand_parts(val: str, names: Sequence[str]) -> Tuple[List[str], str, str]:
    """(times, iteration-count, timing) of one `animation` value, parsed per
    comma group so multi-animation shorthands keep MDN slot order:
    time1=duration, time2=delay. The shorthand can NEVER set
    animation-iteration-count to a stop value, and `none`/`infinite` are
    keywords rather than names."""
    name_set = {n.lower() for n in names}
    times: List[str] = []
    count = ""
    timing_bits: List[str] = []
    for part in split_commas(str(val)):
        timing_bits += [f.strip() for f in re.findall(
            r"[a-zA-Z-]+\s*\([^()]*\)", part)
            if f.strip().lower().startswith(("steps", "cubic-bezier", "linear",
                                             "spring", "color-mix"))]
        stripped = _FUNC_IDENT_RE.sub(" ", part)
        toks = [t for t in re.split(r"[\s,]+", stripped.strip()) if t]
        times += [t for t in toks
                  if TIME_RE.match(t) or ZERO_TIME_RE.match(t)]
        for tok in toks:
            low = tok.lower()
            if low in name_set or low.startswith("var("):
                continue
            if TIME_RE.match(tok) or ZERO_TIME_RE.match(tok):
                continue
            if low == "infinite" or NUM_RE.match(tok):
                if not count:
                    count = low
                continue
            if low in EASING_WORDS:
                timing_bits.append(low)
    return times, count, " ".join(timing_bits).strip()



def is_stop_value(fam: str, prop: str, val: str) -> Optional[str]:
    """Stop kind when this declaration KILLS motion in `fam`, else None.
    kinds: 'none' (animation:none / transition-property:none), 'paused',
    'zero' (duration 0s), 'count1' (iteration-count:1), 'no-transition'."""
    low = " ".join(str(val).split()).lower()
    if not low:
        return None
    if prop in TIMELINE_HEADS:
        return None
    if prop in COUNT_HEADS:
        cs = parse_counts(low)
        if cs and all(c == "1" for c in cs):
            return "count1"
        return None
    if prop in DUR_HEADS:
        times = parse_times(low)
        if times and all(t == 0.0 for t in times):
            return "zero"
        return None
    if prop in TIMING_HEADS or prop in DELAY_HEADS:
        return None
    toks = [t for t in re.split(r"[,\s]+", low) if t]
    if prop == "animation-play-state":
        return "paused" if "paused" in toks else None
    if prop == "animation":
        if "none" in toks:
            return "none"
        return None
    if prop == "transition":
        if "none" in toks:
            return "none"
        if toks and all(ZERO_TIME_RE.match(t) or t in
                        ("none", "all", "normal", "discrete",
                         "allow-discrete") for t in toks):
            return "zero" if any(ZERO_TIME_RE.match(t) for t in toks) else \
                "none"
        return None
    if prop == "animation-name":
        return "none" if toks and all(t == "none" for t in toks) else None
    if prop == "transition-property":
        return "none" if toks and all(t == "none" for t in toks) else None
    if prop == "transition-behavior":
        return None
    return None


# --------------------------------------------------------------------------
# per-file parse
# --------------------------------------------------------------------------

Start = namedtuple("Start", "sel fam names infinite dur_seen dur count "
                            "timing line scope")
Stop = namedtuple("Stop", "sel fam kind line count dur")


class Parsed:
    __slots__ = ("rel", "starts", "stops", "keyframes", "has_reduce",
                 "gated_rules", "dead_rules", "inline_motion", "is_page",
                 "links", "rules", "reduce_rules", "count1_stop")

    def __init__(self, rel: str):
        self.rel = rel
        self.starts: List[Start] = []
        self.stops: List[Stop] = []
        self.keyframes: List[str] = []
        self.has_reduce = False
        self.rules = 0
        self.reduce_rules = 0
        self.gated_rules = 0
        self.dead_rules = 0
        self.inline_motion = 0
        self.is_page = False
        self.links: List[str] = []
        self.count1_stop = 0


def style_chunks_of(rel: str, raw: str) -> List[Tuple[int, str]]:
    """[(base_line, css)]: one chunk for CSS, one per <style> in HTML."""
    if not rel.lower().endswith((".html", ".htm")):
        return [(1, raw)]
    out: List[Tuple[int, str]] = []
    low, pos = raw.lower(), 0
    while True:
        o = low.find("<style", pos)
        if o < 0:
            break
        gt = low.find(">", o)
        close = low.find("</style", gt + 1 if gt >= 0 else o + 1)
        if gt < 0 or close < 0:
            break
        out.append((raw.count("\n", 0, gt + 1) + 1, raw[gt + 1:close]))
        pos = close + 1
    return out


def page_links_of(rel: str, raw: str, known: Iterable[str]) -> List[str]:
    """Stylesheet hrefs of a page, resolved against `rel` and kept only when
    they name a stylesheet in this scan — an external CDN link can never
    invent coverage."""
    base = posixpath.dirname(rel)
    known_set = set(known)
    out: List[str] = []
    for m in LINK_RE.finditer(raw):
        tag = m.group(0)
        relm = REL_RE.search(tag)
        if not relm:
            continue
        relv = next((g for g in relm.groups()[1:] if g), "").lower()
        if "stylesheet" not in relv:
            continue
        hrefm = HREF_RE.search(tag)
        if not hrefm:
            continue
        href = next((g for g in hrefm.groups()[1:] if g), "")
        if not href or href.startswith(("http:", "https:", "//", "data:",
                                        "mailto:", "#")):
            continue
        href = href.split("?")[0].split("#")[0]
        if href.startswith("/"):
            norm = posixpath.normpath(href.lstrip("/"))
        else:
            norm = posixpath.normpath(posixpath.join(base, href))
            if norm not in known_set and href in known_set:
                # the run's rel base, not the page directory: a fixture page
                # in site/ linking "base.css" at the run root still loads it
                norm = href
        if norm in known_set:
            out.append(norm)
    return list(dict.fromkeys(out))


def _record_rule(p: Parsed, sel: str, scope: str, src: str, s: int, e: int,
                 line: int) -> None:
    """Turn one declaration block into Starts (motion) and Stops (kills).

    Longhand groups are merged so `animation-name: pulse;
    animation-duration: .4s; animation-iteration-count: infinite` yields ONE
    Start with real arithmetic; an `animation` shorthand yields the same.
    """
    anim_names: List[str] = []
    anim_dur: Optional[float] = None
    anim_dur_seen = False
    anim_count = ""
    anim_timing = ""
    anim_paused = False
    anim_line = line
    tr_props: List[str] = []
    tr_dur: Optional[float] = None
    tr_dur_seen = False
    tr_timing = ""
    tr_line = line

    for prop, val, _imp, rel_line in iter_decls(src, s, e):
        fam = fam_of(prop)
        if fam is None:
            continue
        ln = line + rel_line
        kind = is_stop_value(fam, prop, val)
        if kind:
            p.stops.append(Stop(sel, fam, kind, ln,
                                (val if prop in COUNT_HEADS else ""),
                                (val if prop in DUR_HEADS else "")))
            if kind == "count1":
                p.count1_stop += 1
            continue
        low = " ".join(val.split()).lower()
        if fam == ANIM:
            if ln < anim_line:
                anim_line = ln
            if prop == "animation-name":
                parts = [t for t in split_commas(val)
                         if t.lower() not in RESERVED_KEYWORDS]
                if parts:
                    anim_names = parts
            elif prop == "animation":
                names = animation_names(val)
                if names:
                    anim_names = names
                times, cnt, tim = shorthand_parts(val, names)
                if times:
                    anim_dur_seen = True
                    ts = parse_times(" ".join(times))
                    anim_dur = next((t for t in ts if t is not None), None)
                if cnt:
                    anim_count = cnt
                if tim:
                    anim_timing = (anim_timing + " " + tim).strip()
            elif prop in DUR_HEADS:
                times = parse_times(val)
                if times:
                    anim_dur_seen = True
                    anim_dur = max(t for t in times if t is not None) \
                        if any(t is not None for t in times) else None
            elif prop in COUNT_HEADS:
                cs = parse_counts(val)
                if cs:
                    anim_count = cs[0]
            elif prop in TIMING_HEADS:
                anim_timing = (anim_timing + " " + low).strip()
            elif prop == "animation-play-state":
                if "paused" in re.split(r"[,\s]+", low):
                    anim_paused = True
        else:
            if ln < tr_line:
                tr_line = ln
            if prop == "transition-property":
                tr_props = [t for t in split_commas(val)
                            if t.lower() not in RESERVED_KEYWORDS]
            elif prop == "transition":
                parts = split_commas(val)
                names: List[str] = []
                for part in parts:
                    toks = [t for t in re.split(r"[,\s]+", part.strip()) if t]
                    if toks and toks[0].lower() not in ("all", "none") and \
                            not TIME_RE.match(toks[0]):
                        names.append(toks[0])
                if names:
                    tr_props = names
                times = parse_times(val)
                if times:
                    tr_dur_seen = True
                    tr_dur = times[0]
                tr_timing = (tr_timing + " " + low).strip()
            elif prop in DUR_HEADS:
                times = parse_times(val)
                if times:
                    tr_dur_seen = True
                    tr_dur = max(t for t in times if t is not None) \
                        if any(t is not None for t in times) else None
            elif prop in TIMING_HEADS:
                tr_timing = (tr_timing + " " + low).strip()

    if anim_names and not anim_paused:
        infinite = anim_count == "infinite" or bool(INFINITE_RE.search(
            anim_timing))
        p.starts.append(Start(sel, ANIM, tuple(anim_names), infinite,
                              anim_dur_seen, anim_dur, anim_count or "1",
                              anim_timing, anim_line, scope))
    if tr_dur_seen and tr_dur:
        p.starts.append(Start(sel, TRANS, tuple(tr_props or ["all"]), False,
                              True, tr_dur, "1", tr_timing, tr_line, scope))


def _collect(rel: str, src: str, base_line: int, p: Parsed) -> None:
    def walk(s: int, e: int, scope: str) -> None:
        for ps, ob, ce in top_blocks(src, s, e):
            prelude = " ".join(src[ps:ob].split())
            if not prelude:
                continue
            kfm = KEYFRAMES_RE.match(prelude)
            if kfm:
                name = (kfm.group(1) or kfm.group(2) or kfm.group(3)
                        or "").strip()
                if name and name not in p.keyframes:
                    p.keyframes.append(name)
                continue
            if SKIP_AT.match(prelude):
                continue
            if RECURSE_AT.match(prelude):
                nscope = scope
                if prelude.lower().startswith("@media"):
                    cls = classify_prm(prelude)
                    if cls == "reduce":
                        p.has_reduce = True
                        nscope = "reduce"
                    elif cls:
                        nscope = cls
                walk(ob + 1, ce, nscope)
                continue
            if prelude.startswith("@"):
                continue
            line = base_line + src.count("\n", 0, ob)
            p.rules += 1
            if scope == "reduce":
                p.reduce_rules += 1
            elif scope == "gated":
                p.gated_rules += 1
            elif scope == "dead":
                p.dead_rules += 1
            for sel in split_commas(" ".join(prelude.split())):
                _record_rule(p, sel, scope, src, ob + 1, ce, line)

    walk(0, len(src), "")


def classify_prm(prelude: str) -> str:
    """reduce | gated | dead | '' for one @media prelude (MDN semantics)."""
    if "prefers-reduced-motion" not in prelude.lower():
        return ""
    if re.search(r"(?<![-\w])not(?=[\s(])", prelude, re.I):
        return "dead"
    for m in PRM_RE.finditer(prelude):
        val = (m.group(1) or "reduce").lower()
        if val == "reduce":
            return "reduce"
        if val == "no-preference":
            return "gated"
    return "dead"


def parse_file(rel: str, raw: str) -> Parsed:
    p = Parsed(rel)
    p.is_page = rel.lower().endswith((".html", ".htm"))
    for base_line, chunk in style_chunks_of(rel, raw):
        _collect(rel, strip_comments(chunk), base_line, p)
    if p.is_page:
        p.inline_motion = len(INLINE_STYLE_RE.findall(raw))
    return p


# --------------------------------------------------------------------------
# the cross-file coverage join
# --------------------------------------------------------------------------

class StopIndex:
    """Every stop in the run, bucketed for a conservative match."""

    def __init__(self, parsed: Sequence[Parsed]):
        self.by_file: Dict[str, List[Stop]] = {}
        self.kf_by_file: Dict[str, List[str]] = {}
        self.blanket: List[Tuple[str, Stop]] = []
        self.reduce_files: List[str] = []
        for p in parsed:
            self.by_file[p.rel] = p.stops
            self.kf_by_file[p.rel] = p.keyframes
            if p.has_reduce:
                self.reduce_files.append(p.rel)
            for st in p.stops:
                if is_universal(st.sel):
                    self.blanket.append((p.rel, st))

    def match(self, start: Start, loaded: Sequence[str],
              origin: str) -> Tuple[Optional[str], str, str]:
        """(file, kind, how) of the nearest stop covering `start` in the
        loaded set; (None, '', '') when nothing stops it. Selector matching
        is EQUALITY or blanket — W326 owns win-ability, and a stop that
        merely could win is still a dependency."""
        order = list(loaded)
        if origin not in order:
            order.append(origin)
        want = sel_norm(start.sel)
        for fname in order:
            for st in self.by_file.get(fname, ()):
                if st.fam != start.fam:
                    continue
                if is_universal(st.sel):
                    return fname, st.kind, "universal"
                if sel_norm(st.sel) == want:
                    return fname, st.kind, "selector"
        return None, "", ""


def wall_time(st: Start) -> Optional[float]:
    """duration x iteration-count in seconds; None when unknowable."""
    if st.dur is None or st.infinite or st.count == "infinite":
        return None
    try:
        n = float(st.count)
    except (TypeError, ValueError):
        return None
    return st.dur * n


# --------------------------------------------------------------------------
# audit
# --------------------------------------------------------------------------

def _near_miss(idx: StopIndex, st: Start, origin: str) -> Optional[str]:
    """A file OUTSIDE the loaded set that would cover this motion, if any.
    Naming it turns 'no stop found' into the repair: load that sheet."""
    want = sel_norm(st.sel)
    for fname, stops in sorted(idx.by_file.items()):
        if fname == origin:
            continue
        for stop in stops:
            if stop.fam == st.fam and (is_universal(stop.sel) or
                                       sel_norm(stop.sel) == want):
                return fname
    for fname, names in sorted(idx.kf_by_file.items()):
        if fname == origin:
            continue
        if any(n in set(names) for n in st.names) and any(
                s.fam == ANIM and s.kind == "none" and is_universal(s.sel)
                for s in idx.by_file.get(fname, ())):
            return fname
    return None


def _key(s: Dict[str, Any]) -> Tuple[Any, ...]:
    return (LAW_ORDER.index(s["law"]), s["file"], s["line"], s["selector"],
            s.get("via", ""), s.get("family", ""), s.get("detail", ""))


def audit(parsed: Sequence[Parsed], wcag_s: float, iteration_cap: int,
          page_join: bool) -> Tuple[List[Dict[str, Any]], Dict[str, Any],
                                    List[Dict[str, Any]]]:
    idx = StopIndex(parsed)
    by_rel = {p.rel: p for p in parsed}
    pages = [p for p in parsed if p.is_page]
    findings: List[Dict[str, Any]] = []
    contract: List[Dict[str, Any]] = []
    census = {"files_scanned": len(parsed), "pages_scanned": len(pages),
              "rules": sum(p.rules for p in parsed),
              "motion_starts": 0, "stops": sum(len(p.stops) for p in parsed),
              "reduce_files": len(idx.reduce_files),
              "reduce_rules": sum(p.reduce_rules for p in parsed),
              "blanket_guards": len(idx.blanket),
              "keyframe_defs": sum(len(p.keyframes) for p in parsed),
              "gated_rules": sum(p.gated_rules for p in parsed),
              "dead_rules": sum(p.dead_rules for p in parsed),
              "inline_motion": sum(p.inline_motion for p in parsed),
              "cross_file_dependencies": 0, "unattributed": 0,
              "covered_in_file": 0, "uncovered": 0}

    loaded_map: Dict[str, List[str]] = {}
    linked_any = {f for pg in pages for f in pg.links}
    for p in parsed:
        if not page_join:
            loaded_map[p.rel] = sorted(by_rel)
            continue
        if p.is_page:
            # the page's own <style> is rendered with every sheet it links
            loaded_map[p.rel] = sorted(set(p.links) | {p.rel})
            continue
        seen: List[str] = []
        for page in pages:
            if p.rel in page.links:
                seen.extend(page.links)
        if pages and p.rel not in linked_any:
            # no scanned page loads this sheet: it is reachable only through
            # files outside the scan, so assume nothing
            census["unattributed"] += 1
            loaded_map[p.rel] = [p.rel]
        else:
            loaded_map[p.rel] = sorted(set(seen) | {p.rel})

    any_motion = False
    for p in parsed:
        loaded = loaded_map.get(p.rel, [p.rel])
        for st in p.starts:
            any_motion = True
            census["motion_starts"] += 1
            if st.scope in ("gated", "dead"):
                continue
            fname, kind, how = idx.match(st, loaded, p.rel)
            if fname is None:
                census["uncovered"] += 1
                near = _near_miss(idx, st, p.rel)
                findings.append({
                    "law": "RM2", "code": LAW_CODE["RM2"], "severity": "error",
                    "file": p.rel, "line": st.line, "selector": st.sel,
                    "family": st.fam, "via": near or "",
                    "detail": "no %s stop in the loaded set (%d file(s)); "
                              "reduced-motion users get this %s%s" % (
                                  st.fam, len(loaded), st.fam,
                                  "" if not near else
                                  " — a stop exists in %s but that sheet is "
                                  "not loaded with this one" % near)})
            elif fname != p.rel:
                census["cross_file_dependencies"] += 1
                findings.append({
                    "law": "RM1", "code": LAW_CODE["RM1"], "severity": "error",
                    "file": p.rel, "line": st.line, "selector": st.sel,
                    "family": st.fam, "via": fname, "kind": kind, "how": how,
                    "detail": "motion declared here, its only %s stop is in "
                              "%s (%s/%s): loading %s without %s runs it" % (
                                  kind, fname, st.fam, how, p.rel, fname)})
                entry = next((c for c in contract
                              if c["file"] == p.rel and c["via"] == fname),
                             None)
                if entry is None:
                    contract.append({"file": p.rel, "via": fname,
                                     "families": [st.fam], "kinds": [kind]})
                else:
                    if st.fam not in entry["families"]:
                        entry["families"].append(st.fam)
                    if kind not in entry["kinds"]:
                        entry["kinds"].append(kind)
            else:
                census["covered_in_file"] += 1

            has_steps = bool(STEPS_RE.search(st.timing))
            if has_steps and (st.infinite or st.count == "infinite"):
                findings.append({
                    "law": "RM3", "code": LAW_CODE["RM3"], "severity": "error",
                    "file": p.rel, "line": st.line, "selector": st.sel,
                    "family": st.fam, "via": "",
                    "detail": "steps() timing with iteration-count %s: the "
                              "%s animation is discrete jumps that never end "
                              "— a strobe, not motion (photosensitivity)" % (
                                  st.count, st.names[0] if st.names else "-")})
            else:
                wall = wall_time(st)
                if wall is not None and wall >= wcag_s:
                    findings.append({
                        "law": "RM4", "code": LAW_CODE["RM4"],
                        "severity": "error", "file": p.rel, "line": st.line,
                        "selector": st.sel, "family": st.fam, "via": "",
                        "wall_s": round(wall, 6),
                        "detail": "duration %gs x iteration-count %s = %.6gs "
                                  "of continuous %s (>= %.6gs, WCAG 2.2.2); "
                                  "one-cycle budget checks pass this" % (
                                      st.dur or 0, st.count, wall, st.fam,
                                      wcag_s)})
                elif iteration_cap > 0 and st.count not in ("", "infinite"):
                    try:
                        n = int(float(st.count))
                    except (TypeError, ValueError):
                        n = 0
                    if n >= iteration_cap:
                        findings.append({
                            "law": "RM4", "code": LAW_CODE["RM4"],
                            "severity": "error", "file": p.rel,
                            "line": st.line, "selector": st.sel,
                            "family": st.fam, "via": "",
                            "wall_s": (round(wall, 6) if wall is not None
                                       else None),
                            "detail": "iteration-count %d >= --iteration-cap "
                                      "%d (cycle %s): a repeat loop a "
                                      "reduced-motion user still watches" % (
                                          n, iteration_cap,
                                          ("%.6gs" % st.dur) if st.dur
                                          is not None else "unknown")})
                    elif st.dur is None and st.dur_seen and \
                            st.count not in ("", "1"):
                        findings.append({
                            "law": "RM4", "code": LAW_CODE["RM4"],
                            "severity": "error", "file": p.rel,
                            "line": st.line, "selector": st.sel,
                            "family": st.fam, "via": "", "wall_s": None,
                            "detail": "iteration-count %s with an unreadable "
                                      "duration: total run time cannot be "
                                      "bounded" % st.count})

    if any_motion and not idx.reduce_files:
        first = min((s.line for p in parsed for s in p.starts), default=1)
        findings.append({
            "law": "A1", "code": LAW_CODE["A1"], "severity": "advisory",
            "file": parsed[0].rel if parsed else "-", "line": first,
            "selector": "(run)", "family": "-", "via": "",
            "detail": "%d motion start(s) in %d file(s) and no "
                      "prefers-reduced-motion: reduce block anywhere in the "
                      "run" % (census["motion_starts"], len(parsed))})

    blanket_files = sorted({f for f, _s in idx.blanket})
    if blanket_files:
        findings.append({
            "law": "A2", "code": LAW_CODE["A2"], "severity": "advisory",
            "file": blanket_files[0],
            "line": min(s.line for _f, s in idx.blanket),
            "selector": next(s.sel for _f, s in idx.blanket),
            "family": "-", "via": ",".join(blanket_files),
            "detail": "%d universal guard declaration(s) in %s: coverage rides "
                      "a blanket selector, so any element or later-added "
                      "animation is stopped silently and none is checked" % (
                          len(idx.blanket), ", ".join(blanket_files))})
    for p in parsed:
        if p.reduce_rules and not p.count1_stop:
            findings.append({
                "law": "A2", "code": LAW_CODE["A2"], "severity": "advisory",
                "file": p.rel,
                "line": min((s.line for s in p.stops), default=1),
                "selector": "(reduce block)", "family": "-", "via": "",
                "detail": "reduce block has %d rule(s) but never sets "
                          "animation-iteration-count: 1 — an animation "
                          "declared infinite with a near-zero duration still "
                          "loops forever (MDN: iteration-count is part of the "
                          "reset)" % p.reduce_rules})

    findings.sort(key=_key)
    contract.sort(key=lambda c: (c["file"], c["via"]))
    for c in contract:
        c["families"].sort()
        c["kinds"].sort()
    census["contract_files"] = len(contract)
    return findings, census, contract


# --------------------------------------------------------------------------
# input gathering
# --------------------------------------------------------------------------

def gather_files(roots: List[Path], files: List[Path], include: List[str],
                 exclude: List[str]) -> List[Path]:
    out: List[Path] = []
    for f in files:
        check_boundary_arg(str(f))
        if not f.is_file():
            raise InputLaw("--file is not a file: %s" % f.name)
        out.append(f)
    for root in roots:
        if not root.is_dir():
            raise InputLaw("--root is not a directory: %s" % root.name)
        for f in sorted(root.rglob("*")):
            if not f.is_file() or f.suffix.lower() not in (
                    ".css", ".html", ".htm"):
                continue
            rel = str(f.relative_to(root))
            if any(part in (".git", "node_modules", "venv", ".venv",
                            "__pycache__") for part in f.relative_to(root).parts):
                continue
            if include and not any(fnmatch.fnmatch(rel, p) or
                                   fnmatch.fnmatch(f.name, p) for p in include):
                continue
            if exclude and any(fnmatch.fnmatch(rel, p) or
                               fnmatch.fnmatch(f.name, p) for p in exclude):
                continue
            check_boundary_arg(str(f))
            out.append(f)
    seen, uniq = set(), []
    for f in out:
        try:
            r = f.resolve()
        except OSError:
            r = f
        if r not in seen:
            seen.add(r)
            uniq.append(f)
    return uniq


def rel_of(path: Path, base: Path) -> str:
    """POSIX-ish relative path from the shared base of the whole run, so a
    page in one --root can name a sheet in another --root."""
    try:
        return os.path.relpath(str(path), str(base)).replace("\\", "/")
    except ValueError:
        return path.name.replace("\\", "/")


def common_base(paths: List[Path], roots: List[Path]) -> Path:
    cand = [str(p) for p in paths] + [str(r) for r in roots]
    try:
        return Path(os.path.commonpath(cand))
    except ValueError:
        return paths[0].parent if paths else Path(".")


def build_payload(argv: List[str], paths: List[Path], roots: List[Path],
                  top: int, wcag_s: float, iteration_cap: int,
                  page_join: bool) -> Tuple[Dict[str, Any], int]:
    base = common_base(paths, roots)
    texts: List[Tuple[str, str]] = []
    for p in paths:
        try:
            raw = p.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise InputLaw("unreadable: %s (%s)" %
                           (p.name, exc.strerror or "os error"))
        check_content(raw, p.name)
        texts.append((rel_of(p, base), raw))
    names = [t[0] for t in texts]
    parsed: List[Parsed] = []
    for rel, raw in texts:
        fp = parse_file(rel, raw)
        if fp.is_page:
            fp.links = page_links_of(rel, raw, names)
        parsed.append(fp)
    parsed.sort(key=lambda x: x.rel)
    findings, census, contract = audit(parsed, wcag_s, iteration_cap,
                                      page_join)
    counts = {k: 0 for k in LAW_ORDER}
    for f in findings:
        counts[f["law"]] += 1
    errors = sum(counts[k] for k in ERROR_LAWS)
    rc = 1 if errors else 0
    payload = {
        "schema": SCHEMA, "tool": TOOL, "version": VERSION,
        "exit_code": rc, "argv": argv,
        "config": {"wcag_s": round(wcag_s, 6), "iteration_cap": iteration_cap,
                   "page_join": page_join, "top": top},
        "counts": counts, "census": census,
        "contract": contract,
        "findings": findings[:top] if top else findings,
        "laws": {k: {"code": LAW_CODE[k], "severity": SEVERITY[k]}
                 for k in LAW_ORDER},
    }
    return payload, rc


# --------------------------------------------------------------------------
# markdown
# --------------------------------------------------------------------------

def render_md(payload: Dict[str, Any]) -> str:
    c = payload["census"]
    cfg = payload["config"]
    counts = payload["counts"]
    errors = sum(counts[k] for k in ERROR_LAWS)
    lines = [
        "# Reduced-motion fixture contract — %s" % SCHEMA,
        "",
        "tool `%s` v%s · files **%d** (pages %d) · motion starts **%d** · "
        "stops %d · errors **%d** · advisories **%d**" % (
            TOOL, payload["version"], c["files_scanned"], c["pages_scanned"],
            c["motion_starts"], c["stops"], errors,
            counts["A1"] + counts["A2"]),
        "",
        "The question no per-file scanner can answer: **does the "
        "reduced-motion guarantee survive the file boundary**, and does the "
        "reset survive the **iteration math**. Thresholds: wall-clock "
        "`--wcag-s %.6g` (WCAG 2.2.2 / F112), `--iteration-cap %s`." % (
            cfg["wcag_s"], str(cfg["iteration_cap"])
            if cfg["iteration_cap"] else "off"),
        "",
        "|law|code|count|", "|-|-|-|",
    ]
    for k in LAW_ORDER:
        lines.append("|%s|%s|%d|" % (k, LAW_CODE[k], counts[k]))
    lines += ["",
              "Coverage tally: **%d** in-file, **%d** cross-file (RM1), "
              "**%d** uncovered (RM2). `%d` rule(s) in reduce scope, `%d` "
              "universal guard declaration(s), `%d` stylesheet(s) carrying a "
              "reduce block, `%d` gated rule(s) (motion behind "
              "`no-preference`, counted not credited), `%d` dead-query "
              "rule(s), `%d` keyframe blocks, `%d` inline-motion attribute(s)."
              % (c["covered_in_file"], c["cross_file_dependencies"],
                 c["uncovered"], c["reduce_rules"], c["blanket_guards"],
                 c["reduce_files"], c["gated_rules"], c["dead_rules"],
                 c["keyframe_defs"], c["inline_motion"]),
              ""]
    if c["unattributed"]:
        lines += ["**Unattributed stylesheets: %d.** No scanned page links "
                  "them, so they were matched against their own file only — "
                  "adding the page that loads them to the scan is what makes "
                  "a cross-file verdict possible." % c["unattributed"], ""]
    if payload["contract"]:
        lines += ["## Load-order contract", "",
                  "Each row is a real dependency: file A's motion is stopped "
                  "only by file B. Ship them apart and A animates.", "",
                  "|file|depends on|families|stop kinds|", "|-|-|-|-|"]
        for e in payload["contract"]:
            lines.append("|`%s`|`%s`|%s|%s|" % (
                e["file"], e["via"], ", ".join(e["families"]),
                ", ".join(e["kinds"])))
        lines.append("")
    lines += ["## Findings", "",
              "|law|file|line|selector|family|detail|", "|-|-|-|-|-|-|"]
    for f in payload["findings"]:
        lines.append("|%s %s|%s|%d|`%s`|%s|%s|" % (
            f["law"], f["code"], f["file"], f["line"], f["selector"],
            f.get("family", "-"), f["detail"].replace("|", "\\|")))
    if not payload["findings"]:
        lines.append("|—|—|—|—|—|no findings|")
    lines += ["", "## Not audited", "",
              "Descendant/superset selector matching and cascade win-ability "
              "(W326 owns it — a stop counted here may still lose the "
              "cascade); `@import` graphs and `<link media=...>` (a "
              "print-only sheet is credited, which under-reports RM2); SMIL, "
              "WAAPI, inline `style=`, scroll-driven motion (W313/W275); "
              "user-origin and extension sheets; `view-transition-*`; JS that "
              "re-adds motion after load; keyframe names behind a custom "
              "property; `transition-delay` in the wall total.", ""]
    return "\n".join(lines)


# --------------------------------------------------------------------------
# --explain
# --------------------------------------------------------------------------

EXPLAIN: Dict[str, str] = {
    "RM1": ("cross_file_only_coverage — motion is declared in one stylesheet "
            "and stopped in another. Legal, common, and one partial import "
            "away from animating for users who asked for none. Fix: co-locate "
            "the stop, or make the dependency explicit (one bundle, a "
            "comment, a fixture that asserts both load)."),
    "RM2": ("page_motion_uncovered — nothing in the loaded set stops this "
            "family. The detail names a near-miss file when one exists, so "
            "the repair is 'load it', not 'write a guard'."),
    "RM3": ("infinite_steps — steps() timing turns animation into discrete "
            "jumps; with iteration-count infinite it is a flash/strobe that "
            "never ends. WCAG 2.3.1 three-flashes and 2.2.2 both apply; a "
            "near-zero duration makes it worse, not better."),
    "RM4": ("iteration_total_over_budget — duration x iteration-count crosses "
            "the WCAG 2.2.2 five-second line even though one cycle is in "
            "budget. W323's D2 reads one cycle; this reads the total. Same "
            "law fires for an iteration count over --iteration-cap, or a "
            "count the duration cannot bound."),
    "A1": ("no_reduce_scope_anywhere — the run has motion and no reduce block "
            "in ANY file. W356's R1 answered this per file; a project whose "
            "guards all live in one a11y sheet passes R1 everywhere and has "
            "still never been asked this way."),
    "A2": ("blanket_universal_guard — coverage rides `*`/html/body, so no "
            "element is ever checked and any later animation is stopped "
            "silently (including ones the author wanted to keep). Also fires "
            "when a reduce block never sets animation-iteration-count: 1, "
            "leaving an infinite animation looping at near-zero duration."),
    "reset": ("MDN (fetched 2026-12-29): `animation: none` and "
              "`animation-play-state: paused` stop motion outright; "
              "`animation-duration: 0s` yields no visible change but still "
              "fires animationend, which is why the idiom is a tiny non-zero "
              "value like 0.01ms; `animation-iteration-count: 1` is what "
              "stops an `infinite` animation from running forever. A bare "
              "`(prefers-reduced-motion)` equals `: reduce`; "
              "`no-preference` is a motion GATE, not a stop; `not all and "
              "(prefers-reduced-motion: reduce)` fires exactly when reduce is "
              "false. Negative duration is invalid and ignored."),
    "wcag": ("WCAG 2.2.2 Pause, Stop, Hide: moving, blinking, scrolling "
             "content that starts automatically, lasts more than five "
             "seconds, and is presented in parallel with other content needs "
             "a pause/stop/hide mechanism. Failure F112 is a blinking element "
             "lasting longer than five seconds. Hence a wall-clock, not "
             "per-cycle, threshold."),
}


def run_self_test() -> int:
    """Round-trip + parser smoke, no files written. rc 0/1."""
    checks = []
    base = ("@keyframes pulse { from { opacity: .4 } to { opacity: 1 } }\n"
            ".hero { animation: pulse 0.1s infinite steps(6); }\n")
    a11y = "@media (prefers-reduced-motion: reduce) { .hero { " \
           "animation: none; } }\n"
    p1 = parse_file("base.css", base)
    p2 = parse_file("a11y.css", a11y)
    checks.append(("base has one start", len(p1.starts) == 1))
    checks.append(("start is infinite", p1.starts[0].infinite))
    checks.append(("name parsed", p1.starts[0].names[0] == "pulse"))
    checks.append(("steps in timing", "steps(" in p1.starts[0].timing))
    checks.append(("sibling has reduce", p2.has_reduce and len(p2.stops) == 1))
    fnd, cen, con = audit([p1, p2], 5.0, 0, False)
    laws = sorted(f["law"] for f in fnd)
    checks.append(("RM1+RM3+A2 fired", laws == ["A2", "RM1", "RM3"]))
    checks.append(("contract recorded",
                   len(con) == 1 and con[0]["via"] == "a11y.css"))
    p3 = parse_file("x.css", ".a { animation: spin 0.2s 40 linear; }\n")
    checks.append(("RM4 wall 8s", any(
        f["law"] == "RM4" for f in audit([p3], 5.0, 0, False)[0])))
    checks.append(("ip round-trip",
                   decode_ip(encode_ip("192.168.68.82")) == "192.168.68.82"))
    checks.append(("hex token", ip_token("192.168.68.82") == "0xC0A84452"))
    checks.append(("lan refused", _lan_rejects("192.168.68.82")))
    checks.append(("underscore name ok",
                   not _lan_rejects("test_lan_v4_192_168_100_243")))
    checks.append(("bare triple ok", not _lan_rejects("192.168.68")))
    bad = 0
    for name, ok in checks:
        if not ok:
            bad += 1
            sys.stderr.write("self-test FAIL: %s\n" % name)
    sys.stdout.write("reduced_motion_fixture_contract_cli self-test: "
                     "%d/%d checks passed\n" % (len(checks) - bad,
                                               len(checks)))
    return 1 if bad else 0


def _lan_rejects(text: str) -> bool:
    return bool(LAN_CLASS_RE.search(text))


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def _positive_float(raw: str) -> float:
    try:
        v = float(raw)
    except ValueError:
        raise argparse.ArgumentTypeError("not a number: %r" % raw)
    if v <= 0:
        raise argparse.ArgumentTypeError("must be > 0: %r" % raw)
    return v


def _non_neg_int(raw: str) -> int:
    try:
        v = int(raw)
    except ValueError:
        raise argparse.ArgumentTypeError("not an integer: %r" % raw)
    if v < 0:
        raise argparse.ArgumentTypeError("must be >= 0: %r" % raw)
    return v


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL,
        description="cross-file reduced-motion coverage contract + iteration "
                    "traps (offline, stdlib)")
    ap.add_argument("--root", action="append", default=[],
                    help="directory to scan (repeatable)")
    ap.add_argument("--file", action="append", default=[],
                    help="single CSS/HTML file (repeatable)")
    ap.add_argument("--include", action="append", default=[])
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--top", type=_non_neg_int, default=200,
                    help="max findings in the payload (0 = all)")
    ap.add_argument("--wcag-s", type=_positive_float, default=DEFAULT_WCAG_S,
                    dest="wcag_s", help="RM4 wall-clock threshold (default 5)")
    ap.add_argument("--iteration-cap", type=_non_neg_int, default=0,
                    dest="iteration_cap",
                    help="RM4 for counts >= N even under budget (0 = off)")
    ap.add_argument("--no-page-join", action="store_true", dest="no_page_join",
                    help="treat every scanned file as loaded together")
    ap.add_argument("--strict-advisories", action="store_true",
                    dest="strict_advisories")
    ap.add_argument("--json", action="store_true", dest="to_stdout")
    ap.add_argument("--json-out", dest="json_out")
    ap.add_argument("--md-out", dest="md_out")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--explain", choices=sorted(EXPLAIN), metavar="LAW")
    ap.add_argument("--self-test", action="store_true", dest="self_test")
    ap.add_argument("--version", action="store_true")
    ns = ap.parse_args(list(argv) if argv is not None else sys.argv[1:])

    if ns.version:
        sys.stdout.write("%s %s (%s)\n" % (TOOL, VERSION, SCHEMA))
        return 0
    if ns.explain:
        sys.stdout.write("%s %s: %s\n" % (ns.explain,
                                          LAW_CODE.get(ns.explain, ""),
                                          EXPLAIN[ns.explain]))
        return 0
    if ns.self_test:
        return run_self_test()
    try:
        if not ns.root and not ns.file:
            raise InputLaw("need at least one --root or --file")
        for raw in list(ns.root) + list(ns.file) + \
                [ns.json_out or "", ns.md_out or ""]:
            if raw:
                check_boundary_arg(raw)
        paths = gather_files([resolve_input(r) for r in ns.root],
                            [resolve_input(r) for r in ns.file],
                            list(ns.include), list(ns.exclude))
        if not paths:
            raise InputLaw("no CSS/HTML files in scope (vacuous run)")
        args = list(argv) if argv is not None else list(sys.argv[1:])
        t0 = time.time()
        payload, rc = build_payload(
            args, paths, [resolve_input(r) for r in ns.root], ns.top,
            ns.wcag_s, ns.iteration_cap, not ns.no_page_join)
        payload["generated_at_utc"] = time.strftime(
            "%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        payload["runtime_s"] = round(time.time() - t0, 3)
        if ns.strict_advisories and (payload["counts"]["A1"] +
                                     payload["counts"]["A2"]):
            payload["exit_code"] = rc = 1
        blob = json.dumps(payload, sort_keys=True, indent=2,
                          ensure_ascii=False) + "\n"
        if ns.json_out:
            out = resolve_input(ns.json_out)
            out.parent.mkdir(parents=True, exist_ok=True)
            atomic_write(out, blob)
        if ns.md_out:
            out = resolve_input(ns.md_out)
            out.parent.mkdir(parents=True, exist_ok=True)
            atomic_write(out, render_md(payload))
        if ns.to_stdout or not (ns.json_out or ns.md_out):
            sys.stdout.write(blob)
        elif not ns.quiet:
            err = sum(payload["counts"][k] for k in ERROR_LAWS)
            adv = payload["counts"]["A1"] + payload["counts"]["A2"]
            sys.stderr.write("%s: %d error(s), %d advisory(ies), %d file(s)\n"
                             % (TOOL, err, adv,
                                payload["census"]["files_scanned"]))
        return rc
    except InputLaw as exc:
        sys.stderr.write("%s: input: %s\n" % (TOOL, exc))
        return 2
    except BoundaryLaw as exc:
        sys.stderr.write("%s: boundary: %s\n" % (TOOL, exc))
        return 3


if __name__ == "__main__":
    sys.exit(main())
