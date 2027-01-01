"""font_weight_pair_chk — heading/body font-WEIGHT steps keep hierarchy.

Pure stdlib, offline, deterministic, no I/O in the check path, no CLI
wrapper. Sibling of ``font_scale_ratio_chk.py`` (sizes) and
``css_font_decl_scan.py`` (declaration extraction): a page can pass every
size law and still read flat because every role renders at the same
weight — or pass on *declared* weights the loaded family does not
contain, so the browser silently substitutes a face and the intended
contrast evaporates (``h1{font-weight:600}`` on faces {300,700} renders
700; the spec defines exactly which face is picked). Self-contained by
design (portfolio artifact); the selector/cascade/media laws mirror
``css_font_decl_scan.py`` deliberately.

Laws graded per breakpoint on EFFECTIVE numeric weights (after relative
keywords, face matching, UA defaults):

  * FW001_no_contrast — heading shares body's effective weight. ERROR
    when the size ratio is known and < ``min_size_ratio`` (nothing
    distinguishes the roles). With no size evidence (sizes absent, or
    the role's size undeclared so the ratio is unknown) the tie is
    SILENT by default: browsers pair 400/700 with a 2em/1.5em size
    ladder (CSS 2.1 §19.5), so equal weights usually still read as a
    hierarchy. ``flag_size_unknown=True`` turns those ties into the
    "relies on size alone" WARNING.
  * FW002_lighter_than_body — heading lighter than body: ladder reads
    upside down. ERROR.
  * FW003_flat_ladder — adjacent HEADING pairs (h1/h2, h2/h3, ...) share
    one effective weight with no size step to cover it. WARNING.
  * FW004_indistinct_step — neighboring weights differ by <=
    ``min_delta`` (default 100): 400 next to 500 is the classic
    "regular vs medium" mush most families render identically. WARNING.
  * FW005_out_of_range — declared numeric weight outside [1, 1000]: the
    browser drops the declaration and the UA default applies; grading
    continues with the UA value. ERROR.

Non-obvious laws encoded (each cited in TESTS):
  * UA defaults: undeclared h1..h6 render bold (700), body 400 — a page
    with NO font-weight declarations passes weight laws by construction;
    grade what the browser renders, not what the sheet repeats.
  * Only bare element selectors count (``.h1`` / ``h1 .x`` are layout
    hooks); cascade is source order, last wins inside the media
    envelope — same scanner law as css_font_decl_scan.
  * ``bolder``/``lighter`` resolve via the CSS Fonts 4 §2.2.1 table
    against the inherited (body) weight, not ±300 hand-waving.
  * Face matching (CSS Fonts 4 font-matching): desired in [400,500]
    checks >= desired ascending up to 500, then < desired descending,
    then > 500 ascending; desired < 400 searches down first; desired
    > 500 searches up first. When ``available`` (the family's real face
    weights) is given, laws grade the SUBSTITUTED weight — declared-only
    hides FW001.
  * Unparseable declared values never guess: role falls back to its UA
    default and lands in ``unresolved[]`` (fail-closed).

This is NOT WCAG (1.4.x is color contrast). It is typographic-hierarchy
guidance: MDN font-weight (range 1-1000, keyword table),
w3.org/TR/css-fonts-4 (relative weights §2.2.1, font matching), and
design guidance (simplewoody font-weight-hierarchy guide, Toptal) that
adjacent 100-steps read as identical in most families.
"""

from __future__ import annotations

import re

__all__ = [
    "SCHEMA",
    "FW_NO_CONTRAST",
    "FW_LIGHTER",
    "FW_FLAT",
    "FW_INDISTINCT",
    "FW_OUT_OF_RANGE",
    "ScanError",
    "DEFAULT_BREAKPOINTS",
    "DEFAULT_LADDER",
    "UA_WEIGHTS",
    "parse_weight",
    "relative_weight",
    "match_face",
    "effective_weight",
    "scan_css_weights",
    "resolve_weight_scale",
    "check_weights",
    "check_css",
    "format_findings",
]

SCHEMA = "fwpc-1"
DEFAULT_BREAKPOINTS = (360, 768, 1440)
DEFAULT_LADDER = ("h1", "h2", "h3", "h4")
INF = float("inf")

FW_NO_CONTRAST = "FW001_no_contrast"
FW_LIGHTER = "FW002_lighter_than_body"
FW_FLAT = "FW003_flat_ladder"
FW_INDISTINCT = "FW004_indistinct_step"
FW_OUT_OF_RANGE = "FW005_out_of_range"

# Browser UA defaults (CSS 2.1 §19.5; h1-h6 bold, body/normal 400).
UA_WEIGHTS = {"body": 400.0, "h1": 700.0, "h2": 700.0, "h3": 700.0,
              "h4": 700.0, "h5": 700.0, "h6": 700.0}

_KEYWORD = {
    "normal": 400.0,
    "bold": 700.0,
    "thin": 100.0,
    "hairline": 100.0,
    "extralight": 200.0,
    "ultralight": 200.0,
    "light": 300.0,
    "medium": 500.0,
    "semibold": 600.0,
    "demibold": 600.0,
    "extrabold": 800.0,
    "ultrabold": 800.0,
    "black": 900.0,
    "heavy": 900.0,
}

_RELATIVE = ("bolder", "lighter")

_MEDIA_PRELUDE_RE = re.compile(r"@media\b\s*([^{}]*)\{", re.I)
_ROLE_SELECTOR_RE = re.compile(r"^(?:body|h[1-6])$", re.I)
_NUM_RE = re.compile(r"^(-?(?:\d+(?:\.\d*)?|\.\d+))(?:\s*!important\s*)?$")


class ScanError(ValueError):
    """Input is not a usable CSS/weights document."""


# ---------------------------------------------------------------------------
# value parsing and resolution
# ---------------------------------------------------------------------------


def parse_weight(value):
    """Return (number_or_None, kind) for one font-weight declaration.

    kind: 'numeric' | 'bolder' | 'lighter' | 'keyword'; number is None
    only for the relative keywords. Out-of-range numerics (CSS allows
    1-1000, MDN) are returned as-is for the caller to flag before
    fallback. Raises ScanError on bool/non-str-num or unparseable text
    (fail-closed, never guesses).
    """
    if isinstance(value, bool):
        raise ScanError("weight: bool is not a font-weight")
    if isinstance(value, (int, float)):
        return float(value), "numeric"
    if not isinstance(value, str):
        raise ScanError(
            f"weight: must be str/number, got {type(value).__name__}")
    text = value.strip()
    m = _NUM_RE.match(text)
    if m:
        return float(m.group(1)), "numeric"
    token = re.sub(r"\s*!important\s*$", "", text, flags=re.I).strip().lower()
    if token in _RELATIVE:
        return None, token
    if token in _KEYWORD:
        return _KEYWORD[token], "keyword"
    raise ScanError(f"weight: cannot parse {value!r}")


def relative_weight(parent, direction):
    """CSS Fonts 4 §2.2.1 'Relative Weights' table, verbatim bands.

    parent = inherited numeric weight w; direction 'bolder'|'lighter'.
      w < 100:        bolder 400 / lighter no change
      100 <= w < 350: bolder 400 / lighter 100
      350 <= w < 550: bolder 700 / lighter 100
      550 <= w < 750: bolder 900 / lighter 400
      750 <= w < 900: bolder 900 / lighter 700
      900 <= w:       bolder no change / lighter 800
    """
    w = float(parent)
    if direction == "bolder":
        if w < 350:
            return 400.0
        if w < 550:
            return 700.0
        if w < 900:
            return 900.0
        return w  # no change
    if direction == "lighter":
        if w < 100:
            return w  # no change
        if w < 550:
            return 100.0
        if w < 750:
            return 400.0
        if w < 900:
            return 700.0
        return 800.0
    raise ScanError(f"direction: must be bolder/lighter, got {direction!r}")


def match_face(desired, available):
    """CSS Fonts 4 font-matching weight search; returns chosen face.

    available: iterable of the family's real numeric face weights.
    Exact match wins; else the spec's search order per band
    (see module docstring). Raises ScanError on empty available.
    """
    faces = sorted({float(f) for f in available})
    if not faces:
        raise ScanError("available: need at least one face weight")
    d = float(desired)
    if d in faces:
        return d
    if 400 <= d <= 500:
        # >= d ascending up to 500, then < d descending, then > 500 asc
        for bucket in ([f for f in faces if d <= f <= 500],
                       [f for f in faces if f < d][::-1],
                       [f for f in faces if f > 500]):
            if bucket:
                return bucket[0]
    elif d < 400:
        # <= d descending, then > d ascending
        for bucket in ([f for f in faces if f <= d][::-1],
                       [f for f in faces if f > d]):
            if bucket:
                return bucket[0]
    else:  # d > 500
        # >= d ascending, then < d descending
        for bucket in ([f for f in faces if f >= d],
                       [f for f in faces if f < d][::-1]):
            if bucket:
                return bucket[0]
    raise ScanError(f"match_face: no face for {d}")  # unreachable


def effective_weight(value, *, parent=400.0, available=None):
    """Fold one declared value: parse -> range -> relative -> face match.

    Returns (weight_or_None, notes). Out-of-range numeric returns
    (None, [{'reason':'out_of_range','value':v}]) — the browser DROPS
    the declaration, so the caller must fall back to the UA default, not
    clamp. Unparseable returns (None, [{'reason':'unparsable',...}]).
    'bolder'/'lighter' resolve against `parent` (the body weight). When
    `available` faces are given the numeric result passes through
    match_face (substitution).
    """
    try:
        number, kind = parse_weight(value)
    except ScanError:
        return None, [{"reason": "unparsable", "value": value}]
    if kind in _RELATIVE:
        w = relative_weight(parent, kind)
    else:
        if number is None:  # defensive: only relative kinds return None
            return None, [{"reason": "unparsable", "value": value}]
        if number < 1 or number > 1000:
            return None, [{"reason": "out_of_range", "value": number}]
        w = float(number)
    if available:
        w = match_face(w, available)
    return w, []


# ---------------------------------------------------------------------------
# CSS scanning
# ---------------------------------------------------------------------------


def _blank_comments(css):
    return re.sub(r"/\*.*?\*/", lambda m: " " * len(m.group(0)), css,
                  flags=re.S)


def _split_rules(block_text):
    """Top-level (selector, body) pairs; @-rules and their bodies skipped."""
    out = []
    i, n = 0, len(block_text)
    while i < n:
        k = block_text.find("{", i)
        if k == -1:
            break
        semi = block_text.find(";", i)
        if semi != -1 and semi < k:
            i = semi + 1  # @import / stray declaration statement
            continue
        selector = block_text[i:k]
        depth, m = 1, k + 1
        while m < n and depth:
            if block_text[m] == "{":
                depth += 1
            elif block_text[m] == "}":
                depth -= 1
            m += 1
        if not selector.lstrip().startswith("@"):
            out.append((selector, block_text[k + 1:m - 1]))
        i = m
    return out


def _parse_width_condition(prelude):
    """(min_width, max_width) viewport envelope for one @media prelude.

    Same law as css_font_decl_scan: min/max-width inclusive, range
    syntax accepted, em/rem at 16px, non-width features keep the full
    (0, inf) envelope, print is dropped, unparseable-but-widthless is
    kept — returns None only for print.
    """
    p = prelude.lower()
    if "print" in p and "screen" not in p and "all" not in p:
        return None
    lo, hi = 0.0, INF
    for m in re.finditer(
            r"(min-width|max-width)\s*:\s*(\d+(?:\.\d+)?)(px|em|rem)?", p):
        val = float(m.group(2)) * (16.0 if m.group(3) in ("em", "rem") else 1.0)
        if m.group(1) == "min-width":
            lo = max(lo, val)
        else:
            hi = min(hi, val)
    for m in re.finditer(
            r"(?:and\s+|where\s*\(\s*|\(\s*)width\s*(>=|<=|<|>)\s*"
            r"(\d+(?:\.\d+)?)(px|em|rem)?", p):
        val = float(m.group(3)) * (16.0 if m.group(4) in ("em", "rem") else 1.0)
        if m.group(2) in (">=", ">"):
            lo = max(lo, val)
        else:
            hi = min(hi, val)
    return (lo, hi)


def _role_of(selector_text):
    for part in selector_text.split(","):
        if _ROLE_SELECTOR_RE.match(part.strip()):
            return part.strip().lower()
    return None


def _decl_font_weight(body):
    m = re.search(r"(?<![-\w])font-weight\s*:\s*([^;{}]+)", body, re.I)
    return m.group(1).strip() if m else None


def scan_css_weights(css):
    """Parse one CSS text into font-weight decls for bare role selectors.

    Entries: {role, value, min_width, max_width, order} in source order.
    Nested @media inside @media is skipped with the at-rule walk
    (documented limitation). Raises ScanError on non-string input.
    """
    if not isinstance(css, str):
        raise ScanError(f"css: must be str, got {type(css).__name__}")
    text = _blank_comments(css)
    decls = []
    order = 0

    def consume(selector, body, min_w, max_w):
        nonlocal order
        role = _role_of(selector)
        if role is None:
            return
        fw = _decl_font_weight(body)
        if fw is None:
            return
        order += 1
        decls.append({"role": role, "value": fw, "min_width": min_w,
                      "max_width": max_w, "order": order})

    pos = 0
    for m in _MEDIA_PRELUDE_RE.finditer(text):
        if m.start() < pos:
            continue
        for selector, body in _split_rules(text[pos:m.start(1)]):
            consume(selector, body, 0.0, INF)
        depth, j = 1, m.end()
        while j < len(text) and depth:
            if text[j] == "{":
                depth += 1
            elif text[j] == "}":
                depth -= 1
            j += 1
        env = _parse_width_condition(m.group(1))
        if env is not None:
            for selector, body in _split_rules(text[m.end():j - 1]):
                consume(selector, body, env[0], env[1])
        pos = j
    for selector, body in _split_rules(text[pos:]):
        consume(selector, body, 0.0, INF)
    return decls


def resolve_weight_scale(decls, breakpoints):
    """Fold decls into (weights, unresolved): {bp: {role: raw_value}}.

    Cascade last-wins inside each breakpoint's media envelope (the size
    scanner's law). Values stay RAW (string/number); keyword/relative/
    out-of-range resolution happens in check_weights so FW005 can flag
    before the UA fallback. Values parse_weight rejects go to
    ``unresolved[{breakpoint, role, value, reason}]`` and are dropped
    from the fold, so their roles fall back to UA defaults.
    """
    if isinstance(breakpoints, (str, bytes)) or not breakpoints:
        raise ScanError("breakpoints: need a non-empty sequence")
    bps = list(breakpoints)
    unresolved = []
    weights = {}
    for bp in bps:
        fold = {}
        for d in sorted(decls, key=lambda x: x["order"]):
            if d["min_width"] <= bp <= d["max_width"]:
                try:
                    parse_weight(d["value"])
                except ScanError as exc:
                    unresolved.append({"breakpoint": bp, "role": d["role"],
                                       "value": d["value"],
                                       "reason": str(exc)})
                    continue
                fold[d["role"]] = d["value"]
        weights[bp] = fold
    return weights, unresolved


# ---------------------------------------------------------------------------
# grading
# ---------------------------------------------------------------------------


def _resolve(raw, parent, available, role):
    """(effective_weight, notes) with the drop-declaration fallback."""
    if raw is None:
        return float(UA_WEIGHTS.get(role, 400.0)), []
    w, notes = effective_weight(raw, parent=parent, available=available)
    if w is None:  # browser drops it -> UA default
        return float(UA_WEIGHTS.get(role, 400.0)), notes
    return w, notes


def _is_nested(mapping):
    return bool(mapping) and all(isinstance(v, dict)
                                 for v in mapping.values())


def check_weights(weights, breakpoints=None, *, sizes=None, available=None,
                  body_role="body", ladder=DEFAULT_LADDER, min_delta=100,
                  min_size_ratio=1.10, unresolved=None,
                  flag_size_unknown=False):
    """Grade {role: weight} (per breakpoint) on effective visual weight.

    weights: {role: value} or {breakpoint: {role: value}}.
    sizes: optional same-shaped {role: px} map; gates FW001/FW003
    severity (size can legitimately carry the hierarchy).
    available: real face weights of the loaded family (enables CSS
    Fonts 4 substitution grading). flag_size_unknown: warn on equal
    weights when the size step is unverifiable. Returns the standard
    report dict: schema/ok/breakpoints/rungs/matrix/findings/counts/
    unresolved.
    """
    if not isinstance(weights, dict) or not weights:
        raise ScanError("weights: need a non-empty mapping")
    bps = list(breakpoints if breakpoints is not None
               else DEFAULT_BREAKPOINTS)
    per_bp = weights if _is_nested(weights) else {bp: weights for bp in bps}
    if sizes is not None and not _is_nested(sizes):
        sizes = {bp: sizes for bp in bps}
    sizes = sizes or {}

    rungs = [body_role] + [r for r in ladder if r != body_role]
    findings = []
    unresolved_out = list(unresolved or [])

    def finding(code, role, bp, severity, message, **extra):
        f = {"code": code, "severity": severity, "role": role,
             "breakpoint": bp, "message": message}
        f.update(extra)
        findings.append(f)

    matrix = {}
    for bp in bps:
        fold = per_bp.get(bp)
        if fold is None:
            fold = per_bp.get(str(bp)) or {}
        if not isinstance(fold, dict):
            raise ScanError(f"weights[{bp!r}]: must be a mapping")
        size_fold = sizes.get(bp) or sizes.get(str(bp)) or {}

        # body first: its own declared value resolves against UA 400
        b_w, b_notes = _resolve(fold.get(body_role), 400.0, available,
                                body_role)
        row = {body_role: b_w}
        for role in rungs:
            raw = fold.get(role)
            if role == body_role:
                for n in b_notes:
                    if n["reason"] == "out_of_range":
                        finding(FW_OUT_OF_RANGE, role, bp, "error",
                                f"{role} declares weight {n['value']:g}, "
                                "outside 1-1000: browser drops it; UA "
                                f"default {b_w:g} applies")
                    else:
                        unresolved_out.append({"breakpoint": bp,
                                               "role": role,
                                               "value": n["value"],
                                               "reason": "unparsable"})
                continue
            w, notes = _resolve(raw, b_w, available, role)
            row[role] = w
            for n in notes:
                if n["reason"] == "out_of_range":
                    finding(FW_OUT_OF_RANGE, role, bp, "error",
                            f"{role} declares weight {n['value']:g}, "
                            "outside 1-1000: browser drops it; UA "
                            f"default {w:g} applies")
                else:
                    unresolved_out.append({"breakpoint": bp, "role": role,
                                           "value": n["value"],
                                           "reason": "unparsable"})
            s_body = size_fold.get(body_role)
            s_role = size_fold.get(role)
            ratio = None
            if (isinstance(s_body, (int, float))
                    and isinstance(s_role, (int, float)) and s_body > 0):
                ratio = float(s_role) / float(s_body)
            if w == b_w:
                if ratio is None:
                    if flag_size_unknown:
                        finding(FW_NO_CONTRAST, role, bp, "warning",
                                f"{role} renders at body weight {w:g}: "
                                "hierarchy relies on size alone")
                elif ratio < min_size_ratio:
                    finding(FW_NO_CONTRAST, role, bp, "error",
                            f"{role} renders at body weight {w:g} and is "
                            f"only {ratio:.2f}x body size (<"
                            f"{min_size_ratio:g}): no visual distinction")
            elif w < b_w:
                finding(FW_LIGHTER, role, bp, "error",
                        f"{role} renders at {w:g} < body {b_w:g}: ladder "
                        "reads upside down")
            elif w - b_w <= min_delta:
                finding(FW_INDISTINCT, role, bp, "warning",
                        f"body→{role} weight delta {w - b_w:g} <= "
                        f"{min_delta:g} ({b_w:g} vs {w:g}): most "
                        "families render this identically",
                        from_weight=b_w, to_weight=w)
        # adjacent HEADING pairs only (body→h1 covered above)
        for a, b in zip(rungs[1:], rungs[2:]):
            wa, wb = row.get(a), row.get(b)
            if wa is None or wb is None:
                continue
            delta = wb - wa
            sa, sb = size_fold.get(a), size_fold.get(b)
            r = None
            if (isinstance(sa, (int, float))
                    and isinstance(sb, (int, float)) and sa > 0):
                r = float(sb) / float(sa)
            if delta == 0:
                if r is None:
                    if flag_size_unknown:
                        finding(FW_FLAT, b, bp, "warning",
                                f"{a}/{b} share weight {wb:g}; size step "
                                "unknown — adjacency unverified")
                elif r < min_size_ratio:
                    finding(FW_FLAT, b, bp, "warning",
                            f"{a}/{b} share weight {wb:g} with only "
                            f"{r:.2f}x size step: adjacent levels "
                            "indistinguishable")
            elif abs(delta) <= min_delta:
                finding(FW_INDISTINCT, b, bp, "warning",
                        f"{a}→{b} weight delta {abs(delta):g} <= "
                        f"{min_delta:g}: visually too close",
                        from_weight=wa, to_weight=wb)
        matrix[bp] = row

    errors = [f for f in findings if f["severity"] == "error"]
    return {
        "schema": SCHEMA,
        "ok": not errors,
        "breakpoints": bps,
        "rungs": rungs,
        "matrix": {bp: dict(m) for bp, m in matrix.items()},
        "findings": sorted(findings, key=lambda f: (f["breakpoint"],
                                                    f["role"], f["code"])),
        "counts": {"breakpoints": len(bps), "roles": len(rungs),
                   "errors": len(errors),
                   "warnings": len(findings) - len(errors)},
        "unresolved": unresolved_out,
    }


def check_css(css_texts, breakpoints=None, *, sizes=None, available=None,
              **kw):
    """Scan CSS texts, fold per breakpoint, grade. Standard report."""
    if isinstance(css_texts, str):
        css_texts = [css_texts]
    if not css_texts:
        raise ScanError("css_texts: need at least one stylesheet")
    bps = list(breakpoints if breakpoints is not None
               else DEFAULT_BREAKPOINTS)
    decls = []
    for css in css_texts:
        decls.extend(scan_css_weights(css))
    per_bp, unresolved = resolve_weight_scale(decls, bps)
    return check_weights(per_bp, bps, sizes=sizes, available=available,
                         unresolved=unresolved, **kw)


def format_findings(report):
    """One stable line per finding: ``@<bp>px ROLE CODE [sev] message``."""
    lines = []
    for f in report["findings"]:
        lines.append(f"@{f['breakpoint']:g}px {f['role']} {f['code']} "
                     f"[{f['severity']}] {f['message']}")
    return lines
