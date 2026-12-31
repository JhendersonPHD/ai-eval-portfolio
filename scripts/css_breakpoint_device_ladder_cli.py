#!/usr/bin/env python3
r"""css_breakpoint_device_ladder_cli.py — mm2 W341: grade the @media ladder
against REAL device widths, not against itself.

Schema: l3-portfolio/css-breakpoint-device-ladder/v1

THE GAP (collision map read 2026-12-28 before writing a line)
-------------------------------------------------------------
Two incumbents own adjacent axes and neither probes devices:
  scripts/css_breakpoint_summary_cli.py (W215) — value-level drift: near
      duplicate breakpoint numbers across files, px/rem mixing, min-vs-max
      posture ratio, pairwise band overlap VALUES. It never asks whether any
      real device sits inside a band.
  scripts/css_media_range_coverage_cli.py (W320) — interval algebra on the
      width axis: unsatisfiable intersections, identical ranges, uncovered
      interior bands, hairline bands, exact-boundary collisions. Coverage is
      measured in abstract interval space; a 24-px uncovered band is advisory
      (its A1) regardless of whether any shipping device is that width, and a
      covered band can still miss EVERY phone.
Shipped here: the device axis. A site whose media ladder covers every integer
px and whose breakpoints are byte-distinct can still fall through on
iPhone 14 (390px) and double-fire on Galaxy S8 (360px), because the ladder was
authored against round numbers instead of the devices people hold. The probe
ladder (320/360/375/390/414/440 phones, 768/834/1024 tablets, 1280/1440
desktops) comes from the live 2026-12-28 sources cited below.

LAWS (every row names the DEVICE, measured px, and the queries that fire)
-------------------------------------------------------------------------
  M1 error(phone)/advisory device_fallthrough — a ladder width W matches NO
      query of the file, while some query matches a ladder width below W and
      some matches a width above W: the file is responsive AROUND the device
      and blind AT it. Error inside the phone band (W <= --phone-max-px)
      because phone users get the unstyled base layout; advisory on
      tablet/desktop widths where the desktop layout is a sane default.
  M2 error device_double_fire_mixed_posture — at a phone-band ladder width,
      one pure min-style query and one pure max-style query of the same file
      both fire: the device is simultaneously "big enough" and "small
      enough", so which block wins is a source-order accident. A single band
      query `(min-width:320px) and (max-width:480px)` is NOT double-fire —
      two distinct queries are required.
  M3 advisory phantom_phone_band — a pure max-width query with hi <=
      --phone-max-px (clearly authored as a phone rule) that matches NO phone
      ladder width: a band aimed at a device class that no longer probes in.
  A1 advisory breakpoint_off_ladder — a declared bound further than
      --off-ladder-px (default 32) from EVERY ladder width: an invented
      breakpoint (500, 650, 950…) no shipping device sits at, so the layout
      switch happens only by resize, never by purchase. Once per (file, value).

CENSUS (never findings): files, files_with_queries, queries, skipped_nonwidth,
unsatisfiable (W320 E1's turf: counted here, not convicted), rem_bounds,
posture per file (mobile-first / desktop-first / mixed / static), and the
site-level histogram: per ladder width, how many files fire >=1 query — the
mobile-width gap as one row per device.

GROUNDING (retrieved live 2026-12-28, cited per fleet rule)
-----------------------------------------------------------
- https://responsivetool.com/devices/mobile-viewport-sizes — "the 8 CSS
  viewport widths worth testing on mobile — from Galaxy S24 at 360px to
  iPhone 18 Pro Max at 440px".
- https://www.screensize.io/screen-sizes.html — design mobile-first at 375px,
  breakpoints at 768 tablet / 1024 small laptop / 1280-1440 desktop.
- https://www.browserstack.com/guide/responsive-design-breakpoints — common
  values 320/360/375/390/414/768/1024/1280/1440.
- https://developer.mozilla.org/en-US/docs/Web/CSS/@media — comma list =
  union; `and` = intersection; MQ4 range syntax inclusive/exclusive bounds;
  rem/em media features resolve against the INITIAL font size.
- https://www.w3.org/TR/mediaqueries-4/#range-context — chained ranges are
  ANDs of both comparisons.

SCOPE: **/*.css plus inline <style> blocks in **/*.html/.htm. Comments blanked
in place (line numbers stay true). Brace-depth matched so nested at-rules stay
inside their own query. Stdlib only, fully offline, read-only except
--json-out/--md-out, deterministic (sorted files; rows by severity, law,
file, line, width).

EXIT CODES: 0 clean (advisory-only passes unless --strict-advisories) |
1 any error, or any advisory under --strict-advisories | 2 input law: no
--root/--file, --root not a directory, unsupported --file extension, no
.css/.html in scope (vacuous never green), zero width queries scanned,
unreadable file, --max-examples < 1, bad/empty --ladder, --json-out/--md-out
inside a scanned root | 3 boundary: path under a protected tree (never
echoed) or raw RFC1918 literal in an argument.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/css-breakpoint-device-ladder/v1"
TOOL = "css_breakpoint_device_ladder_cli.py"

PROTECTED_PREFIXES = (Path("/home/jonathon/ZWork"), Path("/home/jonathon/Probate"),
                      Path("/mnt/backup"))
LAN_RE = re.compile(
    r"(?<![\d.])(?:10(?:\.\d{1,3}){3}|192\.168(?:\.\d{1,3}){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2})(?![\d.])")

CSS_EXT = (".css",)
HTML_EXT = (".html", ".htm")
SUPPORTED_EXT = CSS_EXT + HTML_EXT

# (name, width) — band assigned by phone_max_px / 1024 thresholds at runtime
DEFAULT_LADDER: Tuple[Tuple[str, int], ...] = (
    ("iPhone SE 1", 320),
    ("Galaxy S8/S24", 360),
    ("iPhone X/12mini", 375),
    ("iPhone 14/15/16", 390),
    ("iPhone 11ProMax/XSMax", 414),
    ("iPhone 16 Pro Max", 440),
    ("iPad mini portrait", 768),
    ("iPad Pro 11 portrait", 834),
    ("iPad landscape", 1024),
    ("Laptop", 1280),
    ("Desktop", 1440),
)

BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
STYLE_BLOCK_RE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.S | re.I)

# (min-width: 600px) / (max-width : 37.5rem) / (width: 800px)
COLON_COND = re.compile(
    r"\((min-width|max-width|width)\s*:\s*([+-]?\d+(?:\.\d+)?)(px|rem|em)?\s*\)",
    re.I)
# feature-first range: (width > 600px)
FEAT_RANGE = re.compile(
    r"\(\s*width\s*(<=|>=|<|>)\s*([+-]?\d+(?:\.\d+)?)(px|rem|em)?\s*\)", re.I)
# value-first: (600px <= width)
VAL_RANGE = re.compile(
    r"\(\s*([+-]?\d+(?:\.\d+)?)(px|rem|em)\s*(<=|>=|<|>)\s*width\s*\)", re.I)
# chained: (600px <= width <= 900px)
CHAIN_RANGE = re.compile(
    r"\(\s*([+-]?\d+(?:\.\d+)?)(px|rem|em)?\s*(<=|<)\s*width\s*(<=|<)\s*"
    r"([+-]?\d+(?:\.\d+)?)(px|rem|em)?\s*\)", re.I)

MEDIA_RE = re.compile(r"@media\b", re.I)

Interval = Dict[str, Any]  # lo, hi, lo_strict, hi_strict


class InputLaw(Exception):
    """rc 2 — invocation or input problem."""


class BoundaryLaw(Exception):
    """rc 3 — protected tree or LAN literal."""


def check_boundary(raw: str) -> None:
    for pre in PROTECTED_PREFIXES:
        if str(raw).startswith(str(pre)):
            raise BoundaryLaw("protected tree refused")
    if LAN_RE.search(raw):
        raise BoundaryLaw("raw LAN address in argument")


def blank_keep_lines(text: str, pattern: re.Pattern) -> str:
    out: List[str] = []
    last = 0
    for m in pattern.finditer(text):
        out.append(text[last:m.start()])
        out.append("".join("\n" if ch == "\n" else " " for ch in m.group(0)))
        last = m.end()
    out.append(text[last:])
    return "".join(out)


def to_px(value: str, unit: Optional[str], root_px: float) -> Optional[float]:
    v = float(value)
    u = (unit or "px").lower()
    if u == "px":
        return v
    if u in ("rem", "em"):
        return v * root_px
    return None  # vh/vw/%: not a device-px bound, never guessed

REM_UNIT_RE = re.compile(r"\d*\.?\d+\s*(?:rem|em)\b", re.I)


def matches(iv: Interval, w: float) -> bool:
    lo, hi = iv["lo"], iv["hi"]
    if lo is not None:
        if iv["lo_strict"] and not w > lo:
            return False
        if not iv["lo_strict"] and w < lo:
            return False
    if hi is not None:
        if iv["hi_strict"] and not w < hi:
            return False
        if not iv["hi_strict"] and w > hi:
            return False
    return True


def conditions_of_member(member: str, root_px: float
                         ) -> Tuple[List[Interval], int]:
    """Width intervals from one member + skipped-condition count. Chained
    ranges are consumed first so their two bounds are not double-read."""
    intervals: List[Interval] = []
    skipped = 0
    rest = member
    for m in CHAIN_RANGE.finditer(member):
        lo = to_px(m.group(1), m.group(2), root_px)
        hi = to_px(m.group(5), m.group(6), root_px)
        if lo is None or hi is None:
            skipped += 1
            continue
        intervals.append({"lo": lo, "lo_strict": m.group(3) == "<",
                          "hi": hi, "hi_strict": m.group(4) == "<"})
        rest = rest.replace(m.group(0), " ")
    for m in COLON_COND.finditer(rest):
        px = to_px(m.group(2), m.group(3), root_px)
        if px is None:
            skipped += 1
            continue
        kind = m.group(1).lower()
        if kind == "min-width":
            intervals.append({"lo": px, "lo_strict": False,
                              "hi": None, "hi_strict": False})
        elif kind == "max-width":
            intervals.append({"lo": None, "lo_strict": False,
                              "hi": px, "hi_strict": False})
        else:  # (width: N) — exact width, closed both sides
            intervals.append({"lo": px, "lo_strict": False,
                              "hi": px, "hi_strict": False})
        rest = rest.replace(m.group(0), " ")
    for pat in (FEAT_RANGE, VAL_RANGE):
        for m in pat.finditer(rest):
            if pat is FEAT_RANGE:
                op, px = m.group(1), to_px(m.group(2), m.group(3), root_px)
            else:
                px, op = to_px(m.group(1), m.group(2), root_px), m.group(3)
            if px is None:
                skipped += 1
                continue
            if op in (">=", ">"):
                intervals.append({"lo": px, "lo_strict": op == ">",
                                  "hi": None, "hi_strict": False})
            else:
                intervals.append({"lo": None, "lo_strict": False,
                                  "hi": px, "hi_strict": op == "<"})
            rest = rest.replace(m.group(0), " ")
    # leftover fragments that mention width but never parsed: counted, never
    # guessed.
    for frag in re.split(r"\band\b", rest, flags=re.I):
        if "(" in frag and re.search(r"\bwidth\b", frag, re.I):
            skipped += 1
    return intervals, skipped


def intersect(ivals: Sequence[Interval]) -> Optional[Interval]:
    """AND of a member's conditions; None when the intersection is empty."""
    lo: Optional[float] = None
    hi: Optional[float] = None
    lo_s = hi_s = False
    for iv in ivals:
        if iv["lo"] is not None:
            if (lo is None or iv["lo"] > lo
                    or (iv["lo"] == lo and not iv["lo_strict"])):
                lo, lo_s = iv["lo"], iv["lo_strict"]
        if iv["hi"] is not None:
            if (hi is None or iv["hi"] < hi
                    or (iv["hi"] == hi and not iv["hi_strict"])):
                hi, hi_s = iv["hi"], iv["hi_strict"]
    if lo is not None and hi is not None:
        if lo > hi:
            return None
        if lo == hi and (lo_s or hi_s):
            return None
    return {"lo": lo, "lo_strict": lo_s, "hi": hi, "hi_strict": hi_s}


def match_brace(text: str, open_idx: int) -> Optional[int]:
    depth = 0
    for i in range(open_idx, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return i
    return None


class Query:
    __slots__ = ("posture", "iv", "line", "raw")

    def __init__(self, posture: str, iv: Interval, line: int, raw: str):
        self.posture = posture  # min / max / band / exact
        self.iv = iv
        self.line = line
        self.raw = raw


def posture_of(iv: Interval) -> str:
    if iv["lo"] is not None and iv["hi"] is not None:
        return "band"
    if iv["lo"] is not None:
        return "min"
    if iv["hi"] is not None:
        return "max"
    return "exact"  # unbounded after width parse cannot happen here


def split_top(text: str, sep: str) -> List[str]:
    out: List[str] = []
    depth = 0
    buf: List[str] = []
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == sep and depth == 0:
            out.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    out.append("".join(buf))
    return out


def split_and_conditions(member: str) -> List[str]:
    """Split one member on top-level ` and ` (word-boundary safe)."""
    chunks: List[str] = []
    depth = 0
    buf: List[str] = []
    i = 0
    low = member.lower()
    while i < len(member):
        ch = member[i]
        if ch == "(":
            depth += 1
            buf.append(ch)
        elif ch == ")":
            depth -= 1
            buf.append(ch)
        elif (depth == 0 and low.startswith("and", i)
              and (i == 0 or not (member[i - 1].isalnum() or member[i - 1] == "-"))
              and (i + 3 >= len(member)
                   or not (member[i + 3].isalnum() or member[i + 3] == "-"))):
            chunks.append("".join(buf))
            buf = []
            i += 3
            continue
        else:
            buf.append(ch)
        i += 1
    chunks.append("".join(buf))
    return [c for c in chunks if c.strip()]


def parse_queries(text: str, line_base: int, root_px: float
                  ) -> Tuple[List[Query], Dict[str, int]]:
    """Every @media block in a stylesheet -> per-MEMBER interval queries
    (comma list = union, each member graded separately per MDN)."""
    stats = {"queries": 0, "skipped_nonwidth": 0, "unsatisfiable": 0}
    queries: List[Query] = []
    pos = 0
    while True:
        m = MEDIA_RE.search(text, pos)
        if not m:
            return queries, stats
        brace = text.find("{", m.end())
        if brace < 0:
            return queries, stats
        close = match_brace(text, brace)
        if close is None:
            return queries, stats
        head = text[m.end():brace]
        line = line_base + text.count("\n", 0, m.start())
        for member in split_top(head, ","):
            member = member.strip()
            if not member:
                continue
            width_conds: List[Interval] = []
            local_skip = 0
            for cond in split_and_conditions(member):
                ivals, sk = conditions_of_member(cond, root_px)
                local_skip += sk
                width_conds.extend(ivals)
            stats["skipped_nonwidth"] += local_skip
            if not width_conds:
                continue  # purely non-width member: outside this axis
            stats["queries"] += 1
            iv = intersect(width_conds)
            if iv is None:
                stats["unsatisfiable"] += 1
                continue
            queries.append(Query(posture_of(iv), iv, line, member[:120]))
        pos = close + 1


def scan_css_text(text: str, line_base: int, root_px: float
                  ) -> Tuple[List[Query], Dict[str, int]]:
    cleaned = blank_keep_lines(text, BLOCK_COMMENT_RE)
    return parse_queries(cleaned, line_base, root_px)


def scan_html_text(text: str, root_px: float) -> Tuple[List[Query], Dict[str, int]]:
    cleaned = blank_keep_lines(text, HTML_COMMENT_RE)
    queries: List[Query] = []
    stats = {"queries": 0, "skipped_nonwidth": 0, "unsatisfiable": 0}
    for m in STYLE_BLOCK_RE.finditer(cleaned):
        inner = m.group(1)
        base = 1 + cleaned[:m.start(1)].count("\n")
        q, st = scan_css_text(inner, base, root_px)
        queries.extend(q)
        for k in stats:
            stats[k] += st[k]
    return queries, stats


def collect_files(roots: Sequence[Path], files: Sequence[Path]) -> List[Path]:
    out: List[Path] = []
    for r in roots:
        for p in sorted(r.rglob("*")):
            if p.is_file() and p.suffix.lower() in SUPPORTED_EXT:
                out.append(p)
    for f in files:
        if f.suffix.lower() not in SUPPORTED_EXT:
            raise InputLaw("unsupported --file extension")
        out.append(f)
    seen: Dict[str, Path] = {}
    for p in out:
        seen[str(p.resolve())] = p
    return [seen[k] for k in sorted(seen)]


def load_queries(path: Path, root_px: float) -> Tuple[List[Query], Dict[str, int]]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        raise InputLaw("unreadable file")
    if path.suffix.lower() in CSS_EXT:
        return scan_css_text(text, 1, root_px)
    return scan_html_text(text, root_px)


def fmt(px: float) -> str:
    return str(int(px)) if float(px).is_integer() else f"{px:.2f}"


def band_of(w: float, phone_max_px: float) -> str:
    if w <= phone_max_px:
        return "phone"
    if w <= 1024:
        return "tablet"
    return "desktop"


def row(law: str, file: str, width: float, device: str, *, line: Optional[int],
        detail: str, fire: Sequence[str], severity: str) -> Dict[str, Any]:
    return {"law": law, "severity": severity, "file": file, "line": line,
            "width_px": width, "device": device, "detail": detail,
            "firing_queries": list(fire)}


def analyze(roots: Sequence[Path], files: Sequence[Path],
            opts: argparse.Namespace) -> Dict[str, Any]:
    ladder: List[Tuple[str, float, str]] = []
    for item in opts.ladder:
        name, _sep, w = item.rpartition("=")
        try:
            width = float(w)
        except ValueError:
            raise InputLaw(f"bad --ladder entry: {item!r}")
        if width <= 0:
            raise InputLaw(f"bad --ladder entry: {item!r}")
        ladder.append((name or f"{w}px", width, band_of(width, opts.phone_max_px)))
    if not ladder:
        raise InputLaw("empty --ladder")

    per_file: Dict[str, List[Query]] = {}
    stats = {"files": 0, "files_with_queries": 0, "queries": 0,
             "skipped_nonwidth": 0, "unsatisfiable": 0, "rem_bounds": 0,
             "postures": {"mobile-first": 0, "desktop-first": 0,
                          "mixed": 0, "static": 0}}
    for path in collect_files(roots, files):
        qs, st = load_queries(path, opts.root_font_px)
        stats["files"] += 1
        stats["queries"] += st["queries"]
        stats["skipped_nonwidth"] += st["skipped_nonwidth"]
        stats["unsatisfiable"] += st["unsatisfiable"]
        key = str(path)
        per_file[key] = qs
        if qs:
            stats["files_with_queries"] += 1
        kinds = {q.posture for q in qs}
        if ("min" in kinds or "band" in kinds) and "max" in kinds:
            stats["postures"]["mixed"] += 1
        elif "min" in kinds or "band" in kinds:
            stats["postures"]["mobile-first"] += 1
        elif "max" in kinds:
            stats["postures"]["desktop-first"] += 1
        else:
            stats["postures"]["static"] += 1
        # bounds AUTHORED in rem/em (unit visible in raw member text);
        # post-conversion integrality proves nothing: 23.4375rem == 375px.
        stats["rem_bounds"] += sum(len(REM_UNIT_RE.findall(q.raw)) for q in qs)
    if stats["queries"] == 0:
        raise InputLaw("zero width media queries scanned")

    findings: List[Dict[str, Any]] = []
    histogram: Dict[str, Dict[str, Any]] = {}
    for _name, w, b in ladder:
        histogram[fmt(w)] = {"band": b, "files_firing": 0}

    for key in sorted(per_file):
        qs = per_file[key]
        if not qs:
            continue
        fired_at: Dict[float, List[Query]] = {
            w: [q for q in qs if matches(q.iv, w)] for _n, w, _b in ladder}
        # M2: phone width with BOTH a pure-min and a pure-max query firing
        for name, w, b in ladder:
            if b != "phone":
                continue
            f = fired_at[w]
            if not f:
                continue
            mins = [q for q in f if q.posture == "min"]
            maxs = [q for q in f if q.posture == "max"]
            if mins and maxs:
                findings.append(row(
                    "M2", key, w, name, line=mins[0].line,
                    detail="both fire at this phone width: min "
                           + mins[0].raw + " | max " + maxs[0].raw,
                    fire=[q.raw for q in f[:opts.max_examples]],
                    severity="error"))
        # M1: width fires nothing while lower AND higher ladder widths fire
        for name, w, b in ladder:
            if fired_at[w]:
                continue
            lower = any(fired_at[wl] for _n2, wl, _b2 in ladder if wl < w)
            higher = any(fired_at[wh] for _n3, wh, _b3 in ladder if wh > w)
            if lower and higher:
                findings.append(row(
                    "M1", key, w, name, line=None,
                    detail="no query fires at this width although lower and "
                           "higher ladder widths both do",
                    fire=[], severity="error" if b == "phone" else "advisory"))
        # M3: phone-class max query matching no phone ladder width
        for q in qs:
            if q.posture != "max" or q.iv["hi"] is None:
                continue
            if q.iv["hi"] > opts.phone_max_px:
                continue
            hit = [w for _n, w, b in ladder if b == "phone" and matches(q.iv, w)]
            if not hit:
                findings.append(row(
                    "M3", key, q.iv["hi"], "no phone ladder width", line=q.line,
                    detail="phone-class band matches none of the phone ladder",
                    fire=[q.raw], severity="advisory"))
        # A1: declared bound far from every ladder width (once per file+value)
        seen_off: set = set()
        for q in qs:
            for bound in (q.iv["lo"], q.iv["hi"]):
                if bound is None or (key, round(bound, 2)) in seen_off:
                    continue
                seen_off.add((key, round(bound, 2)))
                if all(abs(bound - w) > opts.off_ladder_px
                       for _n, w, _b in ladder):
                    near = min(ladder, key=lambda lw: abs(lw[1] - bound))
                    findings.append(row(
                        "A1", key, bound, near[0], line=q.line,
                        detail=f"bound {fmt(bound)}px is >{opts.off_ladder_px}px "
                               f"from every ladder width (nearest {near[0]})",
                        fire=[], severity="advisory"))
        for _name, w, _b in ladder:
            if fired_at[w]:
                histogram[fmt(w)]["files_firing"] += 1

    sev_order = {"error": 0, "advisory": 1}
    law_order = {"M1": 0, "M2": 1, "M3": 2, "A1": 3}
    findings.sort(key=lambda r: (sev_order[r["severity"]], law_order[r["law"]],
                                 r["file"], r.get("line") or 0, r["width_px"]))
    counts = {
        "errors": sum(1 for r in findings if r["severity"] == "error"),
        "advisories": sum(1 for r in findings if r["severity"] == "advisory"),
        "by_law": {law: sum(1 for r in findings if r["law"] == law)
                   for law in ("M1", "M2", "M3", "A1")},
    }
    return {
        "schema": SCHEMA, "version": VERSION, "tool": TOOL,
        "options": {"root_font_px": opts.root_font_px,
                    "phone_max_px": opts.phone_max_px,
                    "off_ladder_px": opts.off_ladder_px,
                    "ladder": [f"{n}={fmt(w)}" for n, w, _b in ladder]},
        "counts": counts, "census": stats, "ladder_histogram": histogram,
        "findings": findings[:opts.max_examples],
        "findings_truncated": len(findings) > opts.max_examples,
    }


def render_md(rep: Dict[str, Any]) -> str:
    c = rep["counts"]
    lines = [
        "# css_breakpoint_device_ladder_cli — report",
        "",
        f"Schema `{SCHEMA}` v{VERSION}. Findings: **{c['errors']} errors, "
        f"{c['advisories']} advisories** (by law {c['by_law']}).",
        "",
        "## Device ladder histogram (files firing >= 1 query)",
        "",
        "|width|band|files firing|",
        "|---|---|---|",
    ]
    for w, cell in rep["ladder_histogram"].items():
        lines.append(f"|{w}px|{cell['band']}|{cell['files_firing']}|")
    lines += ["", "## Census", ""]
    for k, v in rep["census"].items():
        lines.append(f"- `{k}`: {v}")
    lines += ["", "## Findings", "",
              "|law|severity|file|line|width|device|detail|",
              "|---|---|---|---|---|---|---|"]
    for r in rep["findings"]:
        f = r["file"].split("/")[-1]
        det = r["detail"].replace("|", "/")[:110]
        lines.append(f"|{r['law']}|{r['severity']}|{f}|{r['line'] or '-'}|"
                     f"{fmt(r['width_px'])}px|{r['device']}|{det}|")
    if rep["findings_truncated"]:
        lines += ["", "_truncated at --max-examples_"]
    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog=TOOL,
                                 description="device-ladder @media auditor")
    ap.add_argument("--root", action="append", type=str, default=[],
                    help="directory to scan (**/*.css + <style> in *.html)")
    ap.add_argument("--file", action="append", type=str, default=[])
    ap.add_argument("--ladder", action="append", type=str, default=None,
                    help="Name=px, repeatable; overrides the default ladder")
    ap.add_argument("--phone-max-px", type=float, default=440.0)
    ap.add_argument("--off-ladder-px", type=float, default=32.0)
    ap.add_argument("--root-font-px", type=float, default=16.0)
    ap.add_argument("--max-examples", type=int, default=100)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json-out", type=str)
    ap.add_argument("--md-out", type=str)
    return ap


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = build_parser()
    opts = ap.parse_args(argv)
    if opts.ladder is None:
        opts.ladder = [f"{n}={w}" for n, w in DEFAULT_LADDER]
    if not opts.root and not opts.file:
        print(f"{TOOL}: need --root or --file", file=sys.stderr)
        return 2
    if opts.max_examples < 1:
        print(f"{TOOL}: --max-examples must be >= 1", file=sys.stderr)
        return 2
    try:
        for raw in list(opts.root) + list(opts.file):
            check_boundary(raw)
        roots: List[Path] = []
        for raw in opts.root:
            p = Path(raw)
            if not p.is_dir():
                print(f"{TOOL}: --root not a directory: {raw}", file=sys.stderr)
                return 2
            roots.append(p)
        files: List[Path] = []
        for raw in opts.file:
            p = Path(raw)
            if not p.is_file():
                print(f"{TOOL}: --file missing: {raw}", file=sys.stderr)
                return 2
            files.append(p)
        scanned = collect_files(roots, files)
        if not scanned:
            print(f"{TOOL}: no .css/.html files in scope (vacuous is never 0)",
                  file=sys.stderr)
            return 2
        for out in (opts.json_out, opts.md_out):
            if out:
                po = Path(out).resolve()
                for r in roots:
                    if str(po).startswith(str(r.resolve())):
                        print(f"{TOOL}: --json-out/--md-out inside scanned root",
                              file=sys.stderr)
                        return 2
        rep = analyze(roots, files, opts)
    except BoundaryLaw as e:
        print(f"{TOOL}: {e}", file=sys.stderr)
        return 3
    except InputLaw as e:
        print(f"{TOOL}: {e}", file=sys.stderr)
        return 2

    if opts.json_out:
        Path(opts.json_out).write_text(
            json.dumps(rep, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if opts.md_out:
        Path(opts.md_out).write_text(render_md(rep), encoding="utf-8")

    c = rep["counts"]
    print(f"{TOOL}: {c['errors']} error(s), {c['advisories']} advisories, "
          f"{rep['census']['files']} files, {rep['census']['queries']} queries")
    shown = 0
    for r in rep["findings"]:
        if opts.strict_advisories or r["severity"] == "error":
            print(f"  {r['law']} {r['file']}:{r['line'] or '?'} "
                  f"{fmt(r['width_px'])}px[{r['device'][:22]}] "
                  f"{r['detail'][:70]}")
            shown += 1
            if shown >= opts.max_examples:
                break
    hard = c["errors"] > 0 or (opts.strict_advisories and c["advisories"] > 0)
    return 1 if hard else 0


if __name__ == "__main__":
    sys.exit(main())
