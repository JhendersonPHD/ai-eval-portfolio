#!/usr/bin/env python3
"""Failure-tag co-occurrence matrix: per-item eval JSONL -> accessible SVG heatmap.

Pure stdlib. No network. Deterministic for fixed input and seed. Exit codes:
0 success, 1 gate or self-audit failure, 2 contract/usage error, 3 empty input.

THE TEN LAWS

L1  INPUT CONTRACT IS STRICT. Accepted shapes: JSONL, JSON array, or a
    {"items"|"rows"|"data"|"records": [...]} doc. Each item needs a tag LIST
    under --tags-field or the first alias hit (tags, failure_tags, error_tags,
    categories, error_types, labels). Tags must be a list of strings; a bare
    string, number, or bool REJECTS with exit 2 (a single tag goes in a
    one-element list). Rows missing the tag field are counted in
    items_no_tags, never silently dropped from the total.
L2  FAILURE SEMANTICS ARE EXPLICIT. If any row carries a pass alias (passed,
    pass, ok, correct, success — bool or "true"/"false"-style strings), only
    rows where it is falsy enter the matrix (mode: failed-only); otherwise
    every row is treated as a failure record (mode: all-rows). Mode, both
    totals and items_no_tags are reported everywhere, never inferred.
L3  A TAG COUNTS ONCE PER ITEM. Duplicate tags within one item collapse (set
    semantics) and the number of affected items is reported. C[i][j] = items
    failing BOTH tag i and tag j; the diagonal C[i][i] = items carrying i.
    The matrix is symmetric; only the upper triangle carries new facts.
L4  MATRIX SIZE IS CAPPED, AND THE CAP IS LOUD. --top K keeps the K most
    frequent tags (ties by name ascending), K <= 20 hard cap; dropped tags
    are listed in "truncated" and named in the SVG <desc>. The matrix is
    never silently shrunk.
L5  EVERY CELL CARRIES NUMBERS, NOT JUST COLOUR (docs/chart-palette-a11y.md
    rule 1). Each cell prints its co-failure count plus the shade statistic
    (--shade count|lift|jaccard|phi). Off-diagonal cells with count below
    --min-pair-count get a hatch pattern + dark fill ("thin air", visibly).
    Fills come from a five-step sequential blue ramp (CARD..#58a6ff, the
    family svg_confusion_matrix.py uses) — never a red/green or §3-banned
    hue pair.
L6  TEXT OVER EVERY FILL MUST CLEAR 4.5:1 BY MEASUREMENT. Each cell's label
    colour is chosen per fill between #e6edf3 and #0d1117 by WCAG relative
    luminance, computed in this file; the self-audit re-measures every drawn
    pair.
L7  ASSOCIATION MEASURES ARE PINNED AND HONEST. Per pair: observed count,
    expected under independence (n_i*n_j/N), lift, Jaccard, phi coefficient
    (Pearson correlation of the two binary indicators), chi-square df=1
    p-value = erfc(sqrt(x/2)), optional exact two-sided Fisher p (minlike;
    skipped with a note when the support exceeds --fisher-max-n). Raw p is
    corrected across thick pairs by --correction holm|bonferroni|none;
    gates and significance use ADJUSTED p.
L8  ORDER IS A CHOICE AND IS STATED. --sort freq (tag totals descending),
    alpha (names ascending), or cluster (greedy nearest-neighbour by Jaccard
    seeded at the most frequent tag; deterministic tie-breaks). Mode is in
    the model and the <desc>.
L9  ACCESSIBLE STRUCTURE IS WIRED, NOT DECORATED. Root <svg role="img">
    with <title> and <desc> as the FIRST two children and aria-labelledby
    wired to their ids; every cell group carries a <title>
    ("A x B: 7 co-failures, lift 2.3, phi 0.41, adj p 0.002"); <desc>
    enumerates mode, totals, kept/dropped tags, sort, shade, the thin-cell
    rule and the ranked top pairs with numbers; all text XML-escaped whole;
    every id matches ID_RE and is unique.
L10 THE MODEL AND THE SVG AUDIT THEMSELVES. --check (a) rebuilds every
    count from the raw item tag-sets by an INDEPENDENT per-item
    pair-enumeration pass (the shipped matrix is built by posting-list
    merge-intersection) and requires exact equality, (b) re-verifies
    diagonal identities, symmetry, bounds (0<=J<=1, |phi|<=1, p in [0,1],
    adjusted p >= raw p), and (c) re-parses the emitted SVG: k*k cell
    groups each with a <title>, all labels present, ids unique/valid, no
    nan/inf in any attribute, aria wiring intact, contrast >= 4.5:1 for
    every drawn text/fill pair. Any failure -> exit 1.

USAGE
    python3 tools/error_cooccurrence_svg.py results.jsonl --top 12 --sort cluster
        [--shade lift] [--min-pair-count 3] [--fisher] [--correction holm]
        [--alert-lift 3] [--require-pair "hallucination|truncation"]
        [--svg] [--out map.svg] [--json|--markdown] [--check]
    python3 tools/error_cooccurrence_svg.py --generate 400 --seed 7 --emit-jsonl \
        | python3 tools/error_cooccurrence_svg.py - --check --svg

PROVENANCE. Phi = (ad-bc)/sqrt((a+b)(c+d)(a+c)(b+d)), the 2x2 definition at
en.wikipedia.org/wiki/Phi (Pearson 1904); chi-square df=1 survival follows
from chi2_1 = z^2, giving p = erfc(sqrt(x/2)). Jaccard J = |A n B|/|A u B|,
en.wikipedia.org/wiki/Jaccard_index. Fisher exact (minlike) sums
hypergeometric probabilities <= the observed over the fixed-margin support,
en.wikipedia.org/wiki/Fisher%27s_exact_test. Holm step-down
p_adj(i) = max over j<=i of (m-j+1)*p_(j) (Holm 1979). Dark panel tokens and
ramp family per docs/chart-palette-a11y.md §2/§5, matching
tools/svg_confusion_matrix.py, which owns GOLD x PREDICTED matrices — this
tool owns per-item TAG co-occurrence. All formulas live-verified against
the cited pages during wave 492 (search_hub.py web fetch).
"""
from __future__ import annotations

import itertools
import argparse
import json
import math
import random
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Optional, Sequence

VERSION = "1.0.0"
TOOL = "error_cooccurrence_svg"
TOP_N_DESC = 12          # pairs enumerated inside <desc>

ID_RE = re.compile(r"[A-Za-z][A-Za-z0-9_-]*$")
PROTECTED_ROOTS = ("/home/jonathon/ZWork", "/home/jonathon/Probate")

TAG_KEYS = ("tags", "failure_tags", "error_tags", "categories", "error_types",
            "labels")
PASS_KEYS = ("passed", "pass", "ok", "correct", "success")
TRUE_WORDS = {"true", "yes", "1", "pass", "passed"}
FALSE_WORDS = {"false", "no", "0", "fail", "failed"}

PAGE = "#0d1117"
CARD = "#161b22"
GRID = "#30363d"
TEXT = "#e6edf3"           # 16.0:1 vs PAGE
TICK = "#9fb0c6"
ACCENT = "#58a6ff"
HATCH = "#4d5866"

# Five-step sequential ramp CARD..ACCENT. Fractions bracket the luminance
# band (0.142..0.194) where NEITHER TEXT nor PAGE clears 4.5:1 on the
# CARD->ACCENT line, so every stop admits one of them (L6).
RAMP_FRACTIONS = (0.0, 0.30, 0.55, 0.80, 1.0)

MAX_TAGS = 20


class ContractError(Exception):
    """Bad input or usage -> exit 2."""


class EmptyInput(Exception):
    """Well-formed but empty -> exit 3."""


class GateFailure(Exception):
    """Model built, a requested gate failed -> exit 1."""


# --------------------------------------------------------------------------
# colour helpers (L5, L6)
# --------------------------------------------------------------------------

def hex_to_rgb(h: str) -> tuple[int, int, int]:
    return (int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16))


def rgb_to_hex(rgb: Sequence[float]) -> str:
    return "#{:02x}{:02x}{:02x}".format(*(max(0, min(255, int(v)))
                                          for v in rgb))


def mix_hex(a: str, b: str, t: float) -> str:
    ra, ga, ba = hex_to_rgb(a)
    rb, gb, bb = hex_to_rgb(b)
    return rgb_to_hex((ra + (rb - ra) * t, ga + (gb - ga) * t,
                       ba + (bb - ba) * t))


def rel_lum(h: str) -> float:
    def chan(c: int) -> float:
        v = c / 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = hex_to_rgb(h)
    return 0.2126 * chan(r) + 0.7152 * chan(g) + 0.0722 * chan(b)


def contrast(h1: str, h2: str) -> float:
    l1, l2 = rel_lum(h1), rel_lum(h2)
    if l1 < l2:
        l1, l2 = l2, l1
    return (l1 + 0.05) / (l2 + 0.05)


def ramp_colors() -> list[str]:
    return [mix_hex(CARD, ACCENT, t) for t in RAMP_FRACTIONS]


def pick_text_color(fill: str) -> tuple[str, float]:
    """Better of TEXT/PAGE on `fill` (L6): (colour, measured ratio)."""
    ct, cp = contrast(TEXT, fill), contrast(PAGE, fill)
    return (TEXT, ct) if ct >= cp else (PAGE, cp)


def bucket_of(value: float, vmax: float) -> int:
    """Quantise value/vmax into len(RAMP)-1 buckets, 1e-9 tolerance."""
    if vmax <= 0:
        return 0
    kk = len(RAMP_FRACTIONS) - 1
    idx = int(value / vmax * kk + 1e-9)
    return max(0, min(kk, idx))


def esc_xml(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;")
             .replace(">", "&gt;").replace('"', "&quot;")
             .replace("'", "&apos;"))


def fmt(v: Optional[float], nd: int = 3) -> str:
    """Finite-only number formatting; None -> en dash."""
    if v is None:
        return "–"
    if isinstance(v, int) or float(v).is_integer():
        return str(int(v))
    return f"{v:.{nd}f}".rstrip("0").rstrip(".")


def _numish(v: str) -> bool:
    """True for a plain number with an optional CSS/SVG unit suffix."""
    s = str(v).strip()
    for suf in ("rem", "px", "pt", "em", "%"):
        if s.endswith(suf):
            s = s[: -len(suf)]
            break
    try:
        return math.isfinite(float(s))
    except ValueError:
        return False

# --------------------------------------------------------------------------
# input loading (L1, L2)
# --------------------------------------------------------------------------

def parse_boolish(v) -> Optional[bool]:
    if isinstance(v, bool):
        return v
    if isinstance(v, str):
        low = v.strip().lower()
        if low in TRUE_WORDS:
            return True
        if low in FALSE_WORDS:
            return False
        return None
    if isinstance(v, (int, float)) and not isinstance(v, bool) and v in (0, 1):
        return bool(v)
    return None


def generate_items(n: int, seed: int, strength: float) -> list[dict]:
    """Deterministic fixture: BASE_TAGS with `strength` extra pairwise
    co-failures injected so the map has structure (used by --generate)."""
    base = ("truncation", "hallucination", "refusal", "format-error",
            "tool-miss", "citation-miss", "timeout", "pii-leak")
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        tags: list[str] = []
        for t in base:
            if rng.random() < 0.30:
                tags.append(t)
        if strength > 0 and len(base) >= 2:
            pairs = list(zip(base, base[1:]))
            extra = int(round(strength * len(pairs)))
            for a, b in pairs[:extra]:
                if rng.random() < 0.5:
                    if a not in tags:
                        tags.append(a)
                    if b not in tags:
                        tags.append(b)
        if not tags:
            tags = [rng.choice(base)]
        rows.append({"id": f"item-{i:04d}", "passed": rng.random() < 0.45,
                     "tags": sorted(tags)})
    return rows


def load_rows(args) -> list[dict]:
    if args.generate is not None:
        if args.input != "-":
            raise ContractError("--generate is exclusive with an input path")
        if args.generate <= 0:
            raise ContractError("--generate needs N >= 1")
        if not 0.0 <= args.strength <= 1.0:
            raise ContractError("--strength must be within 0..1")
        return generate_items(args.generate, args.seed, args.strength)
    src = args.input
    if src == "-":
        text = sys.stdin.read()
    else:
        p = Path(src)
        if not p.exists():
            raise ContractError(f"input not found: {src}")
        text = p.read_text(encoding="utf-8")
    text = text.strip()
    if not text:
        raise EmptyInput("input is empty")
    if text[0] in "[{":
        doc = None
        try:
            doc = json.loads(text)
        except json.JSONDecodeError:
            doc = None          # probably JSONL starting with {
        if isinstance(doc, dict):
            for key in ("items", "rows", "data", "records"):
                if isinstance(doc.get(key), list):
                    return doc[key]
            if "matrix" in doc or "counts" in doc:
                raise ContractError(
                    "pre-computed matrix input is owned by "
                    "tools/svg_confusion_matrix.py; this tool needs per-item "
                    "rows")
            if any(k in doc for k in TAG_KEYS) or \
                    any(k in doc for k in PASS_KEYS):
                return [doc]    # single bare record
            raise ContractError("JSON object has no items/rows/data list")
        if isinstance(doc, list):
            return doc
    rows = []
    for ln, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as e:
            raise ContractError(f"line {ln}: not JSON ({e.msg})")
        if not isinstance(obj, dict):
            raise ContractError(f"line {ln}: record must be an object")
        rows.append(obj)
    if not rows:
        raise EmptyInput("no JSONL records")
    return rows


def normalize_rows(rows: list[dict], args) -> dict:
    """Apply L1/L2/L3. Returns fail_items + bookkeeping totals."""
    if not rows:
        raise EmptyInput("no items")
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            raise ContractError(f"item {i}: record must be an object")
    n_total = len(rows)
    tag_key = args.tags_field
    if tag_key and not any(tag_key in r for r in rows):
        raise ContractError(f"--tags-field {tag_key!r} not present on any item")
    pass_key = args.passed_field
    if pass_key and not any(pass_key in r for r in rows):
        raise ContractError(f"--passed-field {pass_key!r} not present")
    fail_items: list[frozenset] = []
    n_no_tags = 0
    n_dup = 0
    saw_pass = False
    has_tag_field = False
    for i, r in enumerate(rows):
        if not has_tag_field:
            if tag_key is not None:
                has_tag_field = tag_key in r
            else:
                for a in TAG_KEYS:
                    if a in r:
                        tag_key = a
                        has_tag_field = True
                        break
        is_fail = True
        if pass_key is not None or any(k in r for k in PASS_KEYS):
            pk = pass_key
            if pk is None:
                for a in PASS_KEYS:
                    if a in r:
                        pk = a
                        break
            pv = r.get(pk)
            if pv is not None:
                b = parse_boolish(pv)
                if b is None:
                    raise ContractError(
                        f"item {i}: pass field {pk!r} is not boolean-ish "
                        f"({pv!r})")
                saw_pass = True
                is_fail = not b
        tv = r.get(tag_key) if tag_key else None
        if tv is None:
            n_no_tags += 1
            continue
        if isinstance(tv, str):
            raise ContractError(
                f"item {i}: tags must be a list of strings, not the bare "
                f"string {tv!r}")
        if not isinstance(tv, list):
            raise ContractError(
                f"item {i}: tags must be a list, got {type(tv).__name__}")
        vals = []
        for t in tv:
            if not isinstance(t, str) or not t.strip():
                raise ContractError(
                    f"item {i}: tag entries must be non-empty strings, got "
                    f"{t!r}")
            vals.append(t.strip())
        if not vals:
            n_no_tags += 1
            continue
        if len(set(vals)) != len(vals):
            n_dup += 1
        if is_fail:
            fail_items.append(frozenset(vals))
    if tag_key is None or not has_tag_field:
        raise ContractError("no item carries a tag list; looked for "
                            + ", ".join(TAG_KEYS))
    mode = "failed-only" if saw_pass else "all-rows"
    if not fail_items:
        raise EmptyInput("no failure items (all rows passed, or none tagged)")
    return {"fail_items": fail_items, "n_total": n_total, "mode": mode,
            "tag_key": tag_key, "pass_key": pass_key if saw_pass else None,
            "n_no_tags": n_no_tags, "n_dup_rows": n_dup}


# --------------------------------------------------------------------------
# statistics (L7)
# --------------------------------------------------------------------------

def log_choose(n: int, k: int) -> float:
    if k < 0 or k > n:
        return -math.inf
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)


def fisher_two_sided(a: int, b: int, c: int, d: int,
                     cap: int) -> Optional[float]:
    """Exact two-sided (minlike) Fisher p; None if the support exceeds cap."""
    r1, r2 = a + b, c + d
    col1 = a + c
    lo, hi = max(0, col1 - r2), min(r1, col1)
    if hi - lo + 1 > cap:
        return None
    n = r1 + r2
    total = 0.0
    try:
        logs = [log_choose(r1, k) + log_choose(r2, col1 - k)
                - log_choose(n, col1) for k in range(lo, hi + 1)]
    except OverflowError:
        return None
    mx = max(logs)
    ps = [math.exp(v - mx) for v in logs]
    p_obs = ps[a - lo]
    for v in ps:
        if v <= p_obs * (1.0 + 1e-9):
            total += v
    scale = sum(ps)
    return min(1.0, total / scale) if scale > 0 else None


def chi2_p_df1(x: Optional[float]) -> Optional[float]:
    """Survival of chi-square df=1: erfc(sqrt(x/2))."""
    if x is None:
        return None
    if x <= 0:
        return 1.0
    return math.erfc(math.sqrt(x / 2.0))


def pair_stats(ni: int, nj: int, c: int, n: int, fisher_cap: int,
               do_fisher: bool) -> dict:
    """All L7 measures for one off-diagonal pair from marginals (ni, nj, c, n)."""
    b = ni - c              # i only
    dcol = nj - c           # j only
    e = n - ni - nj + c     # neither
    expected = (ni * nj / n) if n else 0.0
    lift = (c / expected) if expected > 0 else None
    union = ni + nj - c
    jaccard = (c / union) if union > 0 else None
    phi = None
    if n > 0 and 0 < ni < n and 0 < nj < n:
        den = math.sqrt(float(ni) * nj * (n - ni) * (n - nj))
        if den > 0:
            phi = (c * e - b * dcol) / den
    chi2 = float(n) * phi * phi if phi is not None else None
    out = {"count": c,
           "expected": round(expected, 4),
           "lift": round(lift, 4) if lift is not None else None,
           "jaccard": round(jaccard, 4) if jaccard is not None else None,
           "phi": round(phi, 4) if phi is not None else None,
           "chi2": round(chi2, 4) if chi2 is not None else None,
           "p": round(p, 6) if (p := chi2_p_df1(chi2)) is not None else None}
    if do_fisher:
        fp = fisher_two_sided(c, b, dcol, e, fisher_cap)
        if fp is None:
            out["fisher_note"] = (f"support exceeds --fisher-max-n="
                                  f"{fisher_cap}")
        else:
            out["fisher_p"] = round(fp, 6)
    return out


def holm_adjust(raw: list[Optional[float]]) -> list[Optional[float]]:
    """Holm step-down across the non-None entries; order preserved (L7)."""
    idxs = [i for i, p in enumerate(raw) if p is not None]
    m = len(idxs)
    adj: list[Optional[float]] = [None] * len(raw)
    ordered = sorted(((raw[i], i) for i in idxs))
    running = 0.0
    for rank, (p, i) in enumerate(ordered):
        running = max(running, min(1.0, (m - rank) * p))
        adj[i] = running
    return adj


def bonferroni_adjust(raw: list[Optional[float]],
                      m: Optional[int] = None) -> list[Optional[float]]:
    k = m if m is not None else sum(1 for p in raw if p is not None)
    return [None if p is None else min(1.0, k * p) for p in raw]


# --------------------------------------------------------------------------
# model (L3, L4, L7, L8)
# --------------------------------------------------------------------------

def build_postings(fail_items: list[frozenset]) -> dict[str, list[int]]:
    postings: dict[str, list[int]] = {}
    for idx, tags in enumerate(fail_items):
        for t in sorted(tags):
            postings.setdefault(t, []).append(idx)
    return postings


def intersect_len(a: list[int], b: list[int]) -> int:
    """|intersection| of two sorted index lists, via merge walk."""
    i = j = n = 0
    la, lb = len(a), len(b)
    while i < la and j < lb:
        if a[i] == b[j]:
            n += 1
            i += 1
            j += 1
        elif a[i] < b[j]:
            i += 1
        else:
            j += 1
    return n


def select_tags(postings: dict[str, list[int]],
                top: Optional[int]) -> tuple[list[str], list[str]]:
    """L4: keep the `top` most frequent tags (ties: name asc)."""
    if top is not None:
        if top < 2:
            raise ContractError("--top must be >= 2")
        if top > MAX_TAGS:
            raise ContractError(f"--top exceeds the hard cap of {MAX_TAGS}")
    order = sorted(postings, key=lambda t: (-len(postings[t]), t))
    if top is None or len(order) <= top:
        return order, []
    return order[:top], sorted(order[top:])


def reorder_matrix(labels: list[str], base: list[str],
                   counts: list[list[int]]) -> list[list[int]]:
    oi = [base.index(t) for t in labels]
    return [[counts[oi[r]][oi[c]] for c in range(len(labels))]
            for r in range(len(labels))]


def cluster_order(tags: list[str], counts: list[list[int]],
                  postings: dict[str, list[int]]) -> list[str]:
    """L8: greedy nearest-neighbour by Jaccard, seeded by frequency."""
    k = len(tags)
    if k <= 2:
        return list(tags)

    def jac(i: int, j: int) -> float:
        inter = counts[i][j]
        union = len(postings[tags[i]]) + len(postings[tags[j]]) - inter
        return inter / union if union > 0 else 0.0

    first = max(range(k), key=lambda i: (len(postings[tags[i]]), [-ord(c) for c in tags[i]]))
    used = [False] * k
    seq = [first]
    used[first] = True
    while len(seq) < k:
        last = seq[-1]
        best = None
        for j in range(k):
            if used[j]:
                continue
            key = (-jac(last, j), tags[j])
            if best is None or key < best[0]:
                best = (key, j)
        seq.append(best[1])
        used[best[1]] = True
    return [tags[i] for i in seq]


def shade_value(c_ij: int, c_ii: int, c_jj: int, n: int,
                mode: str) -> Optional[float]:
    """The scalar a cell's FILL encodes, per --shade (L5)."""
    if mode == "count":
        return float(c_ij)
    if n <= 0 or c_ii == 0 or c_jj == 0:
        return None
    if mode == "lift":
        e = c_ii * c_jj / n
        return c_ij / e if e > 0 else None
    if mode == "jaccard":
        u = c_ii + c_jj - c_ij
        return c_ij / u if u > 0 else None
    if mode == "phi":
        if not (0 < c_ii < n and 0 < c_jj < n):
            return None
        b = c_ii - c_ij
        dcol = c_jj - c_ij
        e = n - c_ii - c_jj + c_ij
        den = math.sqrt(float(c_ii) * c_jj * (n - c_ii) * (n - c_jj))
        return (c_ij * e - b * dcol) / den if den > 0 else None
    return float(c_ij)


def pair_cell(pairs: list[dict], a: str, b: str) -> Optional[dict]:
    for pr in pairs:
        if (pr["a"] == a and pr["b"] == b) or (pr["a"] == b and pr["b"] == a):
            return pr
    return None


def build_model(rows: list[dict], args) -> dict:
    norm = normalize_rows(rows, args)
    fail_items = norm["fail_items"]
    n = len(fail_items)
    postings = build_postings(fail_items)
    kept, dropped = select_tags(postings, args.top)
    if len(kept) < 2:
        raise ContractError(
            f"need at least 2 distinct tagged failure items to form a matrix "
            f"(found {len(kept)})")
    base = list(kept)
    k = len(base)
    counts = [[0] * k for _ in range(k)]
    for i, a in enumerate(base):
        counts[i][i] = len(postings[a])
        for j in range(i + 1, k):
            cij = intersect_len(postings[a], postings[base[j]])
            counts[i][j] = cij
            counts[j][i] = cij
    raw_pairs: list[dict] = []
    raw_p: list[Optional[float]] = []
    for i in range(k):
        for j in range(i + 1, k):
            st = pair_stats(counts[i][i], counts[j][j], counts[i][j], n,
                            args.fisher_max_n, args.fisher)
            st["a"], st["b"] = base[i], base[j]
            raw_pairs.append(st)
            raw_p.append(st["p"] if counts[i][j] >= args.min_pair_count
                         else None)
    if args.correction == "holm":
        adj = holm_adjust(raw_p)
    elif args.correction == "bonferroni":
        adj = bonferroni_adjust(raw_p)
    else:
        adj = list(raw_p)
    m_thick = sum(1 for p in raw_p if p is not None)
    pairs: list[dict] = []
    for pr, pa, pb in zip(raw_pairs, raw_p, adj):
        row = {"a": pr["a"], "b": pr["b"], "count": pr["count"],
               "expected": pr["expected"], "lift": pr["lift"],
               "jaccard": pr["jaccard"], "phi": pr["phi"], "chi2": pr["chi2"],
               "p": pr["p"],
               "p_adjusted": round(pb, 6) if pb is not None else None,
               "corrected": bool(pr["count"] >= args.min_pair_count
                                 and args.correction != "none")}
        if "fisher_p" in pr:
            row["fisher_p"] = pr["fisher_p"]
            row["fisher_p_adjusted"] = None
        if "fisher_note" in pr:
            row["fisher_note"] = pr["fisher_note"]
        row["significant"] = (row["p_adjusted"] is not None
                              and row["p_adjusted"] <= args.alpha)
        pairs.append(row)
    if args.fisher:
        f_idx = [i for i, pr in enumerate(pairs)
                 if pr.get("fisher_p") is not None]
        fraw = [pairs[i]["fisher_p"] for i in f_idx]
        if args.correction == "holm":
            fadj = holm_adjust(fraw)
        elif args.correction == "bonferroni":
            fadj = bonferroni_adjust(fraw)
        else:
            fadj = list(fraw)
        for slot, i in enumerate(f_idx):
            pairs[i]["fisher_p_adjusted"] = (round(fadj[slot], 6)
                                             if fadj[slot] is not None
                                             else None)
    if args.sort == "alpha":
        labels = sorted(base)
    elif args.sort == "cluster":
        labels = cluster_order(base, counts, postings)
    else:
        labels = base                       # freq order from select_tags
    matrix = reorder_matrix(labels, base, counts)
    shade_max = 0.0
    for r in range(k):
        for c in range(k):
            v = shade_value(matrix[r][c], matrix[r][r], matrix[c][c], n,
                            args.shade)
            if v is not None:
                shade_max = max(shade_max, v)
    thick = [pr for pr in pairs if pr["count"] >= args.min_pair_count]
    ranked = sorted(thick, key=lambda pr: (-(pr["lift"] or 0.0),
                                           -pr["count"], pr["a"], pr["b"]))
    notes: list[str] = []
    if norm["mode"] == "all-rows":
        notes.append("no pass/fail field found: every item treated as a "
                     "failure record (mode=all-rows)")
    if dropped:
        notes.append(f"--top {args.top}: {len(dropped)} tag(s) dropped; "
                     "their co-occurrences are absent from the map")
    if norm["n_no_tags"]:
        notes.append(f"{norm['n_no_tags']} item(s) carry no tags: counted in "
                     "N, never inside a cell")
    if norm["n_dup_rows"]:
        notes.append(f"{norm['n_dup_rows']} item(s) had duplicate tags "
                     "(collapsed per L3)")
    if m_thick < len(pairs):
        notes.append(f"{len(pairs) - m_thick} pair(s) below "
                     f"--min-pair-count={args.min_pair_count}: hatched, "
                     "excluded from correction and from top-pair ranking")
    if args.fisher:
        skipped = sum(1 for pr in pairs if "fisher_note" in pr)
        if skipped:
            notes.append(f"{skipped} pair(s) skipped Fisher exact "
                         f"(support > --fisher-max-n={args.fisher_max_n})")
    return {
        "tool": TOOL, "version": VERSION,
        "mode": norm["mode"], "tags_field": norm["tag_key"],
        "passed_field": norm["pass_key"],
        "items_total": norm["n_total"], "items_fail": n,
        "items_no_tags": norm["n_no_tags"],
        "items_with_duplicate_tags": norm["n_dup_rows"],
        "sort": args.sort, "shade": args.shade, "shade_max":
            round(shade_max, 4),
        "min_pair_count": args.min_pair_count, "alpha": args.alpha,
        "correction": args.correction, "fisher": bool(args.fisher),
        "tags": [{"tag": t, "n": len(postings[t]),
                  "share": round(len(postings[t]) / n, 4)}
                 for t in sorted(base, key=lambda t: (-len(postings[t]), t))],
        "truncated": {"kept": k, "dropped": dropped} if dropped else None,
        "labels": labels, "matrix": matrix, "pairs": pairs,
        "top_pairs": [{"pair": pr["a"] + " x " + pr["b"],
                       "count": pr["count"], "lift": pr["lift"],
                       "p_adjusted": pr["p_adjusted"]}
                      for pr in ranked[:args.report_top]],
        "notes": notes,
    }


def audit_model(model: dict, fail_items: list[frozenset]) -> list[str]:
    """L10a/b: rebuild every count from raw items independently, re-check
    identities and bounds."""
    problems: list[str] = []
    labels = model["labels"]
    mat = model["matrix"]
    k = len(labels)
    n = model["items_fail"]
    if len(mat) != k or any(len(r) != k for r in mat):
        return ["matrix is not square at len(labels)"]
    if k < 2:
        problems.append("fewer than 2 labels in the matrix")
    # (a) INDEPENDENT rebuild: enumerate pairs per item (O(items * t^2)),
    # a different code path from the posting-list merge intersection.
    raw_counts: dict[str, int] = {t: 0 for t in labels}
    raw_pairs: dict[tuple[str, str], int] = {}
    for tags in fail_items:
        inside = sorted(t for t in tags if t in raw_counts)
        for t in inside:
            raw_counts[t] += 1
        for a, b in itertools.combinations(inside, 2):
            raw_pairs[(a, b)] = raw_pairs.get((a, b), 0) + 1
    pos = {t: i for i, t in enumerate(labels)}
    for t in labels:
        i = pos[t]
        if mat[i][i] != raw_counts[t]:
            problems.append(f"diagonal {t}: matrix {mat[i][i]} != "
                            f"recount {raw_counts[t]}")
    for i in range(k):
        for j in range(i + 1, k):
            a, b = labels[i], labels[j]
            key = (a, b) if a <= b else (b, a)
            want = raw_pairs.get(key, 0)
            if mat[i][j] != mat[j][i]:
                problems.append(f"matrix not symmetric at {a} x {b}")
            if mat[i][j] != want:
                problems.append(f"count {a} x {b}: matrix {mat[i][j]} != "
                                f"recount {want}")
            if not (0 <= mat[i][j] <= min(mat[i][i], mat[j][j])):
                problems.append(f"count {a} x {b} violates marginal bounds")
    # (b) pair-stat identities
    for pr in model["pairs"]:
        a, b = pr["a"], pr["b"]
        ia, ib = pos[a], pos[b]
        c = mat[ia][ib]
        if pr["count"] != c:
            problems.append(f"pair {a} x {b}: stats count {pr['count']} != "
                            f"matrix {c}")
        ni, nj = mat[ia][ia], mat[ib][ib]
        if n > 0 and pr["expected"] is not None:
            exp = ni * nj / n
            if abs(exp - pr["expected"]) > 5e-4:
                problems.append(f"pair {a} x {b}: expected {pr['expected']} "
                                f"!= recomputed {exp:.4f}")
            if pr["lift"] is not None and exp > 0:
                if abs(c / exp - pr["lift"]) > 5e-4:
                    problems.append(f"pair {a} x {b}: lift inconsistent")
        if pr["jaccard"] is not None:
            u = ni + nj - c
            if u <= 0 or not (0.0 <= pr["jaccard"] <= 1.0):
                problems.append(f"pair {a} x {b}: jaccard out of range")
            elif abs(c / u - pr["jaccard"]) > 5e-4:
                problems.append(f"pair {a} x {b}: jaccard inconsistent")
        if pr["phi"] is not None:
            if not (-1.0 - 1e-9 <= pr["phi"] <= 1.0 + 1e-9):
                problems.append(f"pair {a} x {b}: phi out of [-1,1]")
        if pr["p"] is not None and not (0.0 <= pr["p"] <= 1.0):
            problems.append(f"pair {a} x {b}: p out of [0,1]")
        pa = pr["p_adjusted"]
        if pa is not None:
            if not (0.0 <= pa <= 1.0):
                problems.append(f"pair {a} x {b}: adjusted p out of [0,1]")
            if pr["p"] is not None and pa < pr["p"] - 1e-9:
                problems.append(f"pair {a} x {b}: adjusted p below raw p")
        if pr["significant"] and pa is None:
            problems.append(f"pair {a} x {b}: significant without adjusted p")
    # every label pair must appear exactly once in pairs
    seen = set()
    for pr in model["pairs"]:
        key = tuple(sorted((pr["a"], pr["b"])))
        if key in seen:
            problems.append(f"duplicate pair row {key}")
        seen.add(key)
    if len(seen) != k * (k - 1) // 2:
        problems.append(f"pair rows {len(seen)} != k(k-1)/2 "
                        f"{k * (k - 1) // 2}")
    return problems


# --------------------------------------------------------------------------
# geometry (pure) + SVG rendering (L5, L6, L9)
# --------------------------------------------------------------------------

GEOM = {"label_w": 150.0, "head_h": 92.0, "legend_h": 86.0, "note_h": 15.0,
        "pad": 14.0, "title_h": 34.0, "cell_min": 30.0, "cell_max": 72.0,
        "cell_def": 48.0}


def compute_geometry(k: int, cell: float, notes: int) -> dict:
    cell = max(GEOM["cell_min"], min(GEOM["cell_max"], cell))
    left = GEOM["label_w"]
    top = GEOM["title_h"] + GEOM["head_h"]
    width = left + k * cell + GEOM["pad"] + 24.0
    height = top + k * cell + GEOM["legend_h"] + notes * GEOM["note_h"] + \
        GEOM["pad"]
    return {"k": k, "cell": cell, "left": left, "top": top,
            "plot": k * cell, "width": width, "height": height,
            "legend_y": top + k * cell + 26.0,
            "notes_y": top + k * cell + GEOM["legend_h"] + 4.0}


def desc_text(model: dict, args) -> str:
    """The full text alternative (L9): totals, mode, order, shade, thin rule,
    top pairs with numbers, truncation."""
    parts = [
        f"Pairwise failure-tag co-occurrence heatmap. {model['mode']} over "
        f"{model['items_fail']} of {model['items_total']} items "
        f"({model['items_no_tags']} tagless).",
        f"{len(model['labels'])} tags, order: sort={model['sort']}, "
        f"cell shading encodes {model['shade']} "
        f"(max {fmt(model['shade_max'])}).",
        f"Diagonal cells show each tag's total; off-diagonal cells show the "
        f"number of items carrying both tags plus {model['shade']} where "
        "defined.",
        f"Cells with co-failure count below {model['min_pair_count']} are "
        "hatched as thin.",
    ]
    if model["truncated"]:
        parts.append(f"Truncated to top {model['truncated']['kept']} tags; "
                     f"dropped: {', '.join(model['truncated']['dropped'])}.")
    if model["top_pairs"]:
        enumer = "; ".join(
            f"{tp['pair']}: {tp['count']} items, lift {fmt(tp['lift'])}, "
            f"adjusted p {fmt(tp['p_adjusted'], 4)}"
            for tp in model["top_pairs"])
        parts.append("Strongest pairs: " + enumer + ".")
    if model["notes"]:
        parts.append("Notes: " + " ".join(model["notes"]))
    return " ".join(parts)


def _text(x: float, y: float, s: str, size: float, fill: str,
          anchor: str = "start", weight: str = "") -> str:
    at = f' font-weight="{weight}"' if weight else ""
    fam = "ui-monospace,SFMono-Regular,Menlo,monospace"
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size:g}" '
            f'fill="{fill}" text-anchor="{anchor}" '
            f'font-family="{fam}"{at}>{esc_xml(s)}</text>')


def render_svg(model: dict, args) -> str:
    """Deterministic accessible SVG heatmap (L5-L9)."""
    labels = model["labels"]
    mat = model["matrix"]
    k = len(labels)
    g = compute_geometry(k, args.cell, len(model["notes"]))
    cell = g["cell"]
    ramp = ramp_colors()
    svg_id = args.svg_id
    title = args.title
    out: list[str] = []
    out.append(f'<svg xmlns="http://www.w3.org/2000/svg" role="img" '
               f'width="{g["width"]:.0f}" height="{g["height"]:.0f}" '
               f'viewBox="0 0 {g["width"]:.0f} {g["height"]:.0f}" '
               f'aria-labelledby="{svg_id}-title" '
               f'aria-describedby="{svg_id}-desc">')
    out.append(f'<title id="{svg_id}-title">{esc_xml(title)}</title>')
    out.append(f'<desc id="{svg_id}-desc">{esc_xml(desc_text(model, args))}'
               f'</desc>')
    out.append(f'<defs><pattern id="{svg_id}-thin" '
               f'patternUnits="userSpaceOnUse" width="6" height="6">'
               f'<rect width="6" height="6" fill="{CARD}"/>'
               f'<path d="M0 6 L6 0" stroke="{HATCH}" stroke-width="1.2"/>'
               f'</pattern></defs>')
    bg = PAGE if not args.transparent else "none"
    out.append(f'<rect width="100%" height="100%" fill="{bg}"/>')
    out.append(f'<rect x="{g["left"]:.0f}" y="{g["top"]:.0f}" '
               f'width="{g["plot"]:.0f}" height="{g["plot"]:.0f}" '
               f'fill="{CARD}" stroke="{GRID}"/>')
    out.append(_text(g["left"], GEOM["title_h"] - 12.0, title, 15.0, TEXT))
    out.append(_text(g["left"], GEOM["title_h"] + 4.0,
                     f"{model['mode']} over {model['items_fail']} failed "
                     f"items of {model['items_total']} total - shade: "
                     f"{model['shade']}, sort: {model['sort']}",
                     10.5, TICK))
    # column headers (rotated)
    for j, lab in enumerate(labels):
        x = g["left"] + j * cell + cell / 2
        y = g["top"] - 8.0
        out.append(f'<g transform="translate({x:.1f} {y:.1f}) rotate(-45)">'
                   + _text(0, 0, lab, 10.5, TEXT, "start") + "</g>")
    # row labels + cells
    drawn: list[str] = []
    for i, rowlab in enumerate(labels):
        y = g["top"] + i * cell + cell / 2
        out.append(_text(g["left"] - 10.0, y + 3.5, rowlab, 10.5, TEXT,
                         "end"))
        for j, collab in enumerate(labels):
            x = g["left"] + j * cell
            cy = g["top"] + i * cell
            c = mat[i][j]
            pr = None if i == j else pair_cell(model["pairs"], rowlab,
                                               collab)
            sv = shade_value(c, mat[i][i], mat[j][j], model["items_fail"],
                             model["shade"]) if i != j else None
            thin = (i != j and c < model["min_pair_count"])
            if i == j:
                fill = CARD
                tcol, _r = pick_text_color(fill)
                lines = [str(c), "total"]
                cell_title = (f"{rowlab} total: {c} items "
                              f"({100.0 * c / model['items_fail']:.1f}% of "
                              "failed items)")
            elif thin:
                fill = f"url(#{svg_id}-thin)"
                lines = [str(c), "thin"]
                tcol, _r = pick_text_color(CARD)
                cell_title = (f"{rowlab} x {collab}: {c} co-failures, below "
                              f"min-pair-count {model['min_pair_count']} "
                              "(thin)")
            else:
                bucket = bucket_of(sv or 0.0, max(model["shade_max"], 1e-9))
                fill = ramp[bucket]
                tcol, _r = pick_text_color(fill)
                lines = [str(c), fmt(sv)]
                extra = ""
                if pr is not None:
                    extra = (f", lift {fmt(pr['lift'])}, phi "
                             f"{fmt(pr['phi'])}, adj p "
                             f"{fmt(pr['p_adjusted'], 4)}")
                cell_title = (f"{rowlab} x {collab}: {c} co-failures, "
                              f"{model['shade']} {fmt(sv)}{extra}")
            drawn.append(f'<g class="cell" data-r="{i}" data-c="{j}">'
                         f'<title>{esc_xml(cell_title)}</title>')
            if i != j and not thin:
                drawn.append(f'<rect x="{x:.1f}" y="{cy:.1f}" '
                             f'width="{cell:.1f}" height="{cell:.1f}" '
                             f'fill="{fill}" stroke="{CARD}"/>')
            elif thin:
                drawn.append(f'<rect x="{x:.1f}" y="{cy:.1f}" '
                             f'width="{cell:.1f}" height="{cell:.1f}" '
                             f'fill="{fill}" stroke="{CARD}"/>')
            else:
                drawn.append(f'<rect x="{x:.1f}" y="{cy:.1f}" '
                             f'width="{cell:.1f}" height="{cell:.1f}" '
                             f'fill="{fill}" stroke="{ACCENT}" '
                             f'stroke-width="1.4"/>')
            drawn.append(_text(x + cell / 2, cy + cell / 2, lines[0],
                               max(11.0, cell * 0.26), tcol, "middle"))
            drawn.append(_text(x + cell / 2, cy + cell / 2 + cell * 0.30,
                               lines[1], max(8.5, cell * 0.17), tcol,
                               "middle"))
            drawn.append("</g>")
    out.extend(drawn)
    # legend (L5/L6): swatch + bucket label, contrast-checked against CARD
    lx = g["left"]
    ly = g["legend_y"]
    out.append(_text(lx, ly - 6.0,
                     f"shade ({model['shade']}) - bucket ranges:", 11.0,
                     TICK))
    kk = len(ramp) - 1
    vmax = model["shade_max"]
    for b, col in enumerate(ramp):
        x = lx + b * (cell + 6.0)
        out.append(f'<rect x="{x:.1f}" y="{ly:.1f}" width="{cell * 0.8:.1f}" '
                   f'height="16" fill="{col}" stroke="{GRID}"/>')
        lo = "0" if b == 0 else f"{vmax * (b - 0.5) / kk:.3g}" if kk else "0"
        hi = f"{vmax:.3g}" if b == kk else f"{vmax * (b + 0.5) / kk:.3g}"
        lab = "0" if b == 0 else (f"{lo}–{hi}" if b != kk else f">={lo}")
        tcol, _r = pick_text_color(CARD)
        out.append(f'<g><rect x="{x - 2.0:.1f}" y="{ly + 18.0:.1f}" '
                   f'width="{cell * 0.8 + 4.0:.1f}" height="15" '
                   f'fill="{CARD}"/>'
                   + _text(x + cell * 0.4, ly + 30.0, lab, 9.5, tcol,
                           "middle") + "</g>")
    # notes
    for idx, note in enumerate(model["notes"]):
        out.append(_text(g["left"], g["notes_y"] + idx * GEOM["note_h"] + 4.0,
                         "• " + note, 10.5, TICK))
    out.append("</svg>")
    return "\n".join(out)


# --------------------------------------------------------------------------
# SVG structural audit (L10c)
# --------------------------------------------------------------------------

def audit_svg(svg_text: str, model: dict, args) -> list[str]:
    problems: list[str] = []
    try:
        root = ET.fromstring(svg_text)
    except ET.ParseError as e:
        return [f"SVG does not parse: {e}"]
    def lname(el) -> str:
        return str(el.tag).rsplit("}", 1)[-1]
    if lname(root) != "svg":
        return [f"root is {root.tag}, not svg"]
    kids = list(root)
    if len(kids) < 2 or lname(kids[0]) != "title" or \
            lname(kids[1]) != "desc":
        problems.append("<title> and <desc> are not the first two children")
    if root.get("role") != "img":
        problems.append("root missing role=img")
    if root.get("aria-labelledby") != f"{args.svg_id}-title":
        problems.append("aria-labelledby does not wire the title id")
    if root.get("aria-describedby") != f"{args.svg_id}-desc":
        problems.append("aria-describedby does not wire the desc id")
    all_ids = [el.get("id") for el in root.iter() if el.get("id")]
    if len(all_ids) != len(set(all_ids)):
        problems.append("duplicate ids in SVG")
    for i in all_ids:
        if not ID_RE.match(i):
            problems.append(f"invalid id: {i!r}")
    for el in root.iter():
        for key, val in el.attrib.items():
            low = val.lower()
            if "nan" in low or "infinity" in low:
                problems.append(f"non-finite in {lname(el)}@{key}")
            elif key in ("x", "y", "width", "height", "font-size") and \
                    "e" not in low and not _numish(val):
                problems.append(f"non-numeric geometry {key}={val!r}")
    k = len(model["labels"])
    cells = [el for el in root.iter() if "cell" in (el.get("class") or "")]
    if len(cells) != k * k:
        problems.append(f"{len(cells)} cell groups, expected {k * k}")
    for c in cells:
        if not any(lname(t) == "title" for t in c):
            problems.append("cell group without <title>")
    # every label must appear as text somewhere
    texts = "".join((t.text or "") for t in root.iter()
                    if lname(t) == "text")
    for lab in model["labels"]:
        if lab not in texts:
            problems.append(f"label {lab!r} missing from drawn text")
    # contrast (WCAG 1.4.3): each text is measured against ITS OWN
    # background — the sibling rect of its group, the pattern colours when
    # that fill is a hatch url (worst case wins), else the page colour.
    parents = {ch: el for el in root.iter() for ch in el}
    pat_cols: dict[str, list[str]] = {}
    for pat in root.iter():
        if lname(pat) != "pattern":
            continue
        cols = [r.get("fill") for r in pat
                if lname(r) == "rect" and (r.get("fill") or "").startswith("#")]
        cols += [r.get("stroke") for r in pat
                 if lname(r) == "path" and (r.get("stroke") or "").startswith("#")]
        pat_cols[pat.get("id") or ""] = cols

    root_w = float(root.get("width") or "1200")
    root_h = float(root.get("height") or "800")
    def _dim(v, full):
        if v is None:
            return None
        v = str(v)
        if v.endswith("%"):
            try:
                return float(v[:-1]) / 100.0 * full
            except ValueError:
                return None
        try:
            return float(v)
        except ValueError:
            return None

    def backgrounds(el) -> list[str]:
        """GEOMETRIC containment: only rects that actually sit under this
        text point count as its background — sibling rects of the text's
        own group, or root-level rects for root-level text. A later
        sibling rect covers rather than backs the text, so only earlier
        siblings qualify. Pattern fills contribute both colours (the
        worse must clear WCAG); nothing found falls back to PAGE."""
        g = parents.get(el, root)
        try:
            px = float(el.get("x") or "0")
            py = float(el.get("y") or "0") \
                - float(el.get("font-size") or "12") * 0.4
        except ValueError:
            return [PAGE]
        got: list[str] = []
        for sib in g:
            if sib is el:
                break
            if lname(sib) != "rect":
                continue
            rx = _dim(sib.get("x"), root_w) or 0.0
            ry = _dim(sib.get("y"), root_h) or 0.0
            rw = _dim(sib.get("width"), root_w)
            rh = _dim(sib.get("height"), root_h)
            if rw is None or rh is None:
                continue
            if not (rx <= px <= rx + rw and ry <= py <= ry + rh):
                continue
            fl = sib.get("fill") or ""
            if fl.startswith("#"):
                got.append(fl)
            elif fl.startswith("url(#"):
                key = fl[5:-1].split("?")[0].strip()
                got += [c for c in pat_cols.get(key, [CARD, HATCH])
                        if c.startswith("#")]
        return got or [PAGE]

    for el in root.iter():
        if lname(el) != "text":
            continue
        f = el.get("fill", "")
        if not f.startswith("#"):
            continue
        size = float(el.get("font-size") or "12")
        bold = (el.get("font-weight") or "") in ("bold", "700", "800")
        need = 3.0 if (size >= 24.0 or (size >= 18.66 and bold)) else 4.5
        worst = min(contrast(f, bg) for bg in backgrounds(el))
        if worst < need:
            problems.append(
                f"text {el.text!r:.30} {f} vs {worst:.2f}:1 < {need}:1")
    # L6: cell label colour must be the *better* choice for its own fill
    for c in cells:
        rect = next((r for r in c if lname(r) == "rect"), None)
        txt = next((t for t in c if lname(t) == "text"), None)
        if rect is None or txt is None:
            continue
        rf = rect.get("fill", "")
        if not rf.startswith("#"):
            continue
        want, _r = pick_text_color(rf)
        if txt.get("fill") != want:
            problems.append("cell label colour is not the contrast-max pick")
    return problems


# --------------------------------------------------------------------------
# text + markdown reports
# --------------------------------------------------------------------------

def render_text(model: dict, args) -> str:
    ln = []
    ln.append(f"Failure-tag co-occurrence - {model['mode']}, "
              f"{model['items_fail']}/{model['items_total']} items, "
              f"tags-field {model['tags_field']!r}")
    ln.append("tags (n, share of failed items):")
    for t in model["tags"]:
        ln.append(f"  {t['tag']:<28} {t['n']:>4}  {t['share'] * 100:5.1f}%")
    if model["truncated"]:
        ln.append(f"  dropped by --top: "
                  f"{', '.join(model['truncated']['dropped'])}")
    ln.append(f"top pairs (shade={model['shade']}, "
              f"correction={model['correction']}):")
    ln.append(f"  {'pair':<44} {'obs':>4} {'exp':>7} {'lift':>6} "
              f"{'J':>6} {'phi':>7} {'p':>9} {'adj p':>9}")
    for tp in model["top_pairs"]:
        pr = pair_cell(model["pairs"], tp["pair"].split(" x ")[0],
                       tp["pair"].split(" x ")[1]) or {}
        ln.append(f"  {tp['pair']:<44} {tp['count']:>4} "
                  f"{fmt(pr.get('expected'), 2):>7} {fmt(tp['lift']):>6} "
                  f"{fmt(pr.get('jaccard'), 3):>6} {fmt(pr.get('phi'), 3):>7} "
                  f"{fmt(pr.get('p'), 5):>9} {fmt(tp['p_adjusted'], 5):>9}")
    if model["notes"]:
        ln.append("notes:")
        for note in model["notes"]:
            ln.append("  • " + note)
    return "\n".join(ln)


def render_markdown(model: dict, args) -> str:
    ln = [f"# {args.title}", "",
          f"Mode **{model['mode']}** · {model['items_fail']} failed items of "
          f"{model['items_total']} · tags field `{model['tags_field']}` · "
          f"sort `{model['sort']}` · shade `{model['shade']}` · "
          f"correction `{model['correction']}`", "",
          "| pair | obs | exp | lift | Jaccard | phi | p | adj p | sig |",
          "|---|---:|---:|---:|---:|---:|---:|---:|:-:|"]
    for tp in model["top_pairs"]:
        a, b = tp["pair"].split(" x ")
        pr = pair_cell(model["pairs"], a, b) or {}
        ln.append(f"| {a} × {b} | {tp['count']} | {fmt(pr.get('expected'), 2)}"
                  f" | {fmt(tp['lift'])} | {fmt(pr.get('jaccard'), 3)}"
                  f" | {fmt(pr.get('phi'), 3)} | {fmt(pr.get('p'), 5)}"
                  f" | {fmt(tp['p_adjusted'], 5)}"
                  f" | {'✔' if pr.get('significant') else '—'} |")
    for note in model["notes"]:
        ln.append(f"\n> {note}")
    return "\n".join(ln)


# --------------------------------------------------------------------------
# gates (exit 1)
# --------------------------------------------------------------------------

def apply_gates(model: dict, args) -> list[str]:
    failures: list[str] = []
    for spec in args.require_pair:
        if "|" not in spec:
            raise ContractError(f"--require-pair needs a|b, got {spec!r}")
        a, b = (s.strip() for s in spec.split("|", 1))
        pr = pair_cell(model["pairs"], a, b)
        if pr is None:
            failures.append(f"--require-pair {a}|{b}: pair not in matrix "
                            "(tag dropped by --top or absent)")
        elif pr["count"] < args.min_pair_count:
            failures.append(f"--require-pair {a}|{b}: count {pr['count']} "
                            f"below min-pair-count {args.min_pair_count}")
    if args.alert_lift is not None:
        hits = [pr for pr in model["pairs"]
                if pr["count"] >= args.min_pair_count
                and pr["lift"] is not None and pr["lift"] >= args.alert_lift]
        if hits:
            worst = max(hits, key=lambda pr: pr["lift"])
            failures.append(f"--alert-lift {args.alert_lift}: "
                            f"{worst['a']} x {worst['b']} lift "
                            f"{worst['lift']}")
    if args.max_adj_p is not None:
        over = [pr for pr in model["pairs"] if pr["p_adjusted"] is not None
                and pr["p_adjusted"] > args.max_adj_p
                and pr["count"] >= args.min_pair_count]
        need = [pr for pr in over if pr["lift"] is not None
                and pr["lift"] >= 1.0]
        if need:
            failures.append(f"--max-adj-p {args.max_adj_p}: "
                            f"{len(need)} thick pair(s) exceed it")
    if args.require_significant is not None:
        got = sum(1 for pr in model["pairs"] if pr["significant"])
        if got < args.require_significant:
            failures.append(f"--require-significant {args.require_significant}"
                            f": only {got} adjusted-significant pair(s)")
    return failures


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog=TOOL, description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", nargs="?", default="-",
                    help="per-item eval JSONL/JSON ('-' = stdin)")
    ap.add_argument("--tags-field", default=None,
                    help="override the tag-list key (default: alias hunt)")
    ap.add_argument("--passed-field", default=None,
                    help="override the pass/fail key")
    ap.add_argument("--top", type=int, default=14, metavar="K",
                    help=f"keep K most frequent tags (2..{MAX_TAGS})")
    ap.add_argument("--sort", choices=("freq", "alpha", "cluster"),
                    default="freq")
    ap.add_argument("--shade", choices=("count", "lift", "jaccard", "phi"),
                    default="count")
    ap.add_argument("--min-pair-count", type=int, default=3, metavar="C",
                    help="cells below this co-failure count are thin (>=1)")
    ap.add_argument("--fisher", action="store_true",
                    help="also compute exact two-sided Fisher p")
    ap.add_argument("--fisher-max-n", type=int, default=4000, metavar="S",
                    help="skip Fisher when the hypergeometric support is "
                       "larger than S")
    ap.add_argument("--correction", choices=("holm", "bonferroni", "none"),
                    default="holm")
    ap.add_argument("--alpha", type=float, default=0.05)
    ap.add_argument("--report-top", type=int, default=12, metavar="R",
                    help="pairs listed in reports and <desc> (>=1)")
    g = ap.add_argument_group("gates (exit 1 when unmet)")
    g.add_argument("--require-pair", action="append", default=[],
                   metavar="A|B", help="this pair must exist and be thick")
    g.add_argument("--alert-lift", type=float, default=None, metavar="L",
                   help="fail if any thick pair lifts >= L")
    g.add_argument("--max-adj-p", type=float, default=None, metavar="P",
                   help="fail if any thick pair's adjusted p exceeds P")
    g.add_argument("--require-significant", type=int, default=None,
                   metavar="N", help="fail unless >=N pairs are "
                                     "adjusted-significant")
    r = ap.add_argument_group("output")
    r.add_argument("--json", action="store_true", dest="as_json")
    r.add_argument("--markdown", action="store_true")
    r.add_argument("--svg", action="store_true")
    r.add_argument("--out", default=None, help="write the SVG here")
    r.add_argument("--svg-id", default="ecs")
    r.add_argument("--title", default="Failure-tag co-occurrence map")
    r.add_argument("--cell", type=float, default=GEOM["cell_def"],
                   metavar="PX")
    r.add_argument("--transparent", action="store_true")
    r.add_argument("--quiet", action="store_true")
    r.add_argument("--check", action="store_true",
                   help="self-audit model + SVG (exit 1 on any problem)")
    x = ap.add_argument_group("fixture")
    x.add_argument("--generate", type=int, metavar="N", default=None)
    x.add_argument("--seed", type=int, default=7)
    x.add_argument("--strength", type=float, default=0.6)
    x.add_argument("--emit-jsonl", action="store_true",
                   help="print the generated fixture instead of analysing it")
    ap.add_argument("--version", action="version", version=VERSION)
    return ap


def write_out(path: str, text: str) -> None:
    p = Path(path)
    resolved = str(p.resolve()) if p.exists() or p.parent.exists() else str(p)
    for rootp in PROTECTED_ROOTS:
        if resolved.startswith(rootp + "/") or resolved == rootp:
            raise ContractError(f"refusing to write into protected path "
                                f"{rootp}")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = build_arg_parser()
    args = ap.parse_args(list(argv) if argv is not None else None)
    try:
        if args.min_pair_count < 1:
            raise ContractError("--min-pair-count must be >= 1")
        if args.report_top < 1:
            raise ContractError("--report-top must be >= 1")
        if not ID_RE.match(args.svg_id):
            raise ContractError(f"--svg-id {args.svg_id!r} does not match "
                                "ID_RE")
        if not 0.0 < args.alpha <= 1.0:
            raise ContractError("--alpha must be in (0, 1]")
        if args.emit_jsonl:
            if args.generate is None:
                raise ContractError("--emit-jsonl needs --generate")
            if args.generate <= 0:
                raise ContractError("--generate needs N >= 1")
            if not 0.0 <= args.strength <= 1.0:
                raise ContractError("--strength must be within 0..1")
            rows = generate_items(args.generate, args.seed, args.strength)
            sys.stdout.write("\n".join(json.dumps(r, sort_keys=True)
                                       for r in rows) + "\n")
            return 0
        rows = load_rows(args)
        model = build_model(rows, args)
        problems = audit_model(model, normalize_rows(rows, args)["fail_items"])
        svg_text = None
        if args.svg or args.out or args.check:
            svg_text = render_svg(model, args)
        if args.check:
            problems.extend(audit_svg(svg_text, model, args))
        gate_fails = apply_gates(model, args)
        if problems:
            for pr in problems:
                print(f"AUDIT: {pr}", file=sys.stderr)
            return 1
        if gate_fails:
            for gf in gate_fails:
                print(f"GATE: {gf}", file=sys.stderr)
            if not (args.as_json or args.markdown or args.svg or args.out):
                return 1
        if args.out:
            write_out(args.out, svg_text)
            if not args.quiet:
                print(f"wrote {args.out}", file=sys.stderr)
        if args.as_json:
            model["audit_problems"] = problems
            model["gate_failures"] = gate_fails
            print(json.dumps(model, sort_keys=True))
        elif args.markdown:
            print(render_markdown(model, args))
        elif args.svg and not args.out:
            print(svg_text)
        elif not args.quiet:
            print(render_text(model, args))
        return 1 if gate_fails else 0
    except EmptyInput as e:
        print(f"EMPTY: {e}", file=sys.stderr)
        return 3
    except ContractError as e:
        print(f"CONTRACT: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
