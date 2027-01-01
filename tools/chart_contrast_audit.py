#!/usr/bin/env python3
"""chart_contrast_audit.py — hex palette PAIR contrast auditor for chart series
(stdlib only, offline, no browser, no image decoding).

Reads one or more JSON chart palettes and judges every hex PAIR that the chart
actually renders — series mark against the background, series against series,
and explicitly declared extra pairs — against the WCAG 2.2 contrast thresholds
for the role each pair plays.

Divergence from the repo's sibling contrast tools (none of which this replaces):
  * ``tools/check_chart_palette_contrast.py`` audits a palette OBJECT with an
    adjacent-series advisory, refuses to judge any translucent colour (finding
    X2), offers no remediation, and states in its own A6 that a low-luminance
    pair must be verified "against a CVD simulation rather than trusting the
    ratio" — a gap it leaves open.
  * ``tools/check_color_contrast.py`` / ``check_css_contrast_pairs.py`` audit
    stylesheet rule blocks and markdown-declared pairs, not chart palettes.
This tool closes those gaps: it judges ALL unordered pairs (not just adjacent),
COMPOSITES a translucent foreground onto the declared background before judging
(CSS compositing in sRGB, colour-interpolation default), emits a nearest-passing
replacement colour for every failing pair, and reports a colour-vision-deficiency
advisory per pair.

Scope honesty: SC 1.4.11 requires each graphical object to reach 3:1 against its
ADJACENT colours. Understanding 1.4.11 (Figure 20) states that chart lines with
little overlap "do not need to contrast with each other", so a series-vs-series
C1 finding is STRICTER than WCAG requires — it flags an indistinguishable
adjacent pair (e.g. a pie slice, a stacked bar segment, or crossing lines),
which the criterion covers only when the marks are adjacent. Series-vs-background
findings are the ones the criterion requires outright.

Input: one or more JSON palette files (``--file``) and/or ad-hoc pairs
(``--pair FG,BG``), or ``-`` for stdin. A palette is an object:

    {
      "background": "#0b0f14",
      "series": [
        {"name": "baseline", "color": "#4c8dff"},
        {"name": "ours",     "color": "#4c8dffa0", "role": "mark"},
        {"name": "axis",     "color": "#8b949e", "role": "text"}
      ],
      "pairs": [
        {"fg": "#4c8dff", "bg": "#161b22", "role": "mark", "name": "gridline"}
      ]
    }

Colour model
  ``#rgb``, ``#rgba``, ``#rrggbb``, ``#rrggbbaa`` only. Alpha is composited
  onto the pair's own background (out = fg*a + bg*(1-a) per channel in sRGB,
  quantised half-up to 8 bits) and the composited colour is what gets judged.
  A composited pair is still surfaced as advisory A4, because the judgement
  assumes the declared background really is what sits behind the mark.
  A translucent BACKGROUND is refused (exit code 1) rather than judged: it has
  no defined effective colour without a canvas beneath it, and measuring it as
  opaque would report ratios for a colour that is never drawn.
  A series-vs-series pair is judged with both sides already composited onto the
  background, so no colour is composited twice.

Roles and thresholds (WCAG 2.2)
  mark        3:1   SC 1.4.11 Non-text Contrast (series marks, rules, glyphs)
  large_text  3:1   SC 1.4.3 large-scale text allowance
  text        4.5:1 SC 1.4.3 Contrast (Minimum)
  text_aaa    7:1   SC 1.4.6 Contrast (Enhanced)
  Threshold note: per SC 1.4.11 the computed value must NOT be rounded — a
  2.999:1 does not meet 3:1. Every comparison here uses the unrounded ratio;
  printed values are rounded to 2 decimals for reading only.

Laws (findings; exit code 2)
  P1 palette_malformed      — file is not an object, ``series`` is not an array
                              of objects, or a declared pair lacks fg/bg.
                              Surfaced as exit code 1, because nothing can be
                              judged until the shape is fixed.
  X1 colour_unparseable     — a declared colour is not a hex string (exit 1).
  X3 background_missing     — no ``background``, so no mark/text pair can be
                              judged (explicit ``pairs`` are still judged).
  C1 pair_below_threshold   — a judged pair is below its role threshold.
  C2 duplicate_series_colour — two differently named series resolve (after
                              compositing) to the SAME colour, so the pair
                              between them carries no information at any ratio.

Advisories (never change the exit code)
  A1 ratio_near_threshold   — a judged ratio is within 0.25 of its threshold.
  A2 text_below_aaa         — a text-role pair passes AA but is below 7:1.
  A3 cvd_below_threshold    — the pair PASSES normally but falls below its
                              threshold under protanopia or deuteranopia
                              simulation. Advisory only: the simulation is an
                              approximation and WCAG does not require it.
  A4 alpha_composited       — a foreground carried alpha < 1, so the judged
                              colour is a composite, not the declared one.
  A5 no_pairs               — nothing to judge.
  A6 suggestion_unavailable — a failing pair has no passing replacement even at
                              pure black / pure white.

CVD simulation. Protanopia and deuteranopia are simulated with the Viénot,
Brettel & Mollon (1999) dichromat matrices applied in LINEAR RGB, then encoded
back to sRGB. Those coefficients are an approximation for display dichromacy,
not a per-viewer model; that is why A3 is advisory.

Exit codes: 0 = no findings, 2 = findings, 1 = usage / IO / parse error,
            3 = ``--check`` self-audit disagreement.

CLI:
    --file PATH     palette JSON to audit (repeatable; "-" reads stdin)
    --pair FG,BG    ad-hoc pair (repeatable); role via --pair-role
    --pair-role R   role for --pair entries (default mark)
    --json          print the JSON payload
    --md            print the Markdown report
    --out PATH      also write the report (.json writes payload, else Markdown)
    --no-suggest    skip nearest-passing remediation
    --fail-on-cvd   promote advisory A3 to a finding (exit code 2)
    --check         re-derive every ratio by an independent path and by the
                    monotonicity/identity invariants; exit 3 on disagreement
    --quiet         suppress stdout (exit code only)

Importable API: ``parse_hex``, ``relative_luminance``, ``contrast_ratio``,
``composite``, ``threshold_for``, ``nearest_passing``, ``simulate_cvd``,
``audit_palette``, ``audit_pairs``, ``self_check``.
"""
import json
import math
import sys

EXIT_OK = 0
EXIT_USAGE = 1
EXIT_FINDINGS = 2
EXIT_CHECK = 3

ROLES = {
    "mark": (3.0, "1.4.11", "Non-text Contrast"),
    "large_text": (3.0, "1.4.3", "Contrast (Minimum), large-scale text"),
    "text": (4.5, "1.4.3", "Contrast (Minimum)"),
    "text_aaa": (7.0, "1.4.6", "Contrast (Enhanced)"),
}
DEFAULT_ROLE = "mark"
NEAR_BAND = 0.25
SUGGEST_STEPS = 1024

# Viénot, Brettel & Mollon (1999), "Digital video colourmaps for checking the
# legibility of displays by dichromats", Color Research & Application 24(4).
# Rows sum to 1.0, so any neutral (r == g == b) maps to itself.
CVD_MATRICES = {
    "protan": ((0.11238, 0.88762, 0.00000),
               (0.11238, 0.88762, 0.00000),
               (0.00401, -0.00401, 1.00000)),
    "deutan": ((0.29275, 0.70725, 0.00000),
               (0.29275, 0.70725, 0.00000),
               (-0.02234, 0.02234, 1.00000)),
}


class InputError(Exception):
    """Malformed palette or colour (maps to exit code 1)."""


def parse_hex(value):
    """``#rgb`` / ``#rgba`` / ``#rrggbb`` / ``#rrggbbaa`` -> (r, g, b, a).

    ``a`` is a float in [0, 1]. Raises InputError on anything else.
    """
    if not isinstance(value, str):
        raise InputError("colour %r is not a string" % (value,))
    text = value.strip()
    if not text.startswith("#"):
        raise InputError("colour %r is not a hex string" % (value,))
    body = text[1:]
    if len(body) in (3, 4) and all(c in "0123456789abcdefABCDEF" for c in body):
        body = "".join(c * 2 for c in body)
    elif len(body) not in (6, 8) or not all(
            c in "0123456789abcdefABCDEF" for c in body):
        raise InputError("colour %r is not #rgb/#rgba/#rrggbb/#rrggbbaa"
                         % (value,))
    r, g, b = int(body[0:2], 16), int(body[2:4], 16), int(body[4:6], 16)
    a = int(body[6:8], 16) / 255.0 if len(body) == 8 else 1.0
    return r, g, b, a


def _lin(channel):
    """sRGB 8-bit channel -> linear light (WCAG 2.2 relative luminance)."""
    c = channel / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _enc(linear):
    """Linear light -> sRGB 8-bit channel (round half up, clamped)."""
    if linear <= 0:
        return 0
    if linear >= 1:
        return 255
    c = 12.92 * linear if linear <= 0.0031308 else (
        1.055 * linear ** (1 / 2.4) - 0.055)
    return int(math.floor(c * 255.0 + 0.5))


def relative_luminance(rgb):
    """WCAG 2.2 relative luminance of an (r, g, b) 8-bit triple."""
    r, g, b = rgb[0], rgb[1], rgb[2]
    return (0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b))


def contrast_ratio(c1, c2):
    """Unrounded WCAG contrast ratio, always >= 1.0."""
    l1, l2 = relative_luminance(c1), relative_luminance(c2)
    if l1 < l2:
        l1, l2 = l2, l1
    return (l1 + 0.05) / (l2 + 0.05)


def composite(fg, bg):
    """Composite an (r, g, b, a) foreground onto an (r, g, b) background.

    sRGB-space alpha compositing (CSS colour-interpolation default),
    quantised half-up to 8 bits. Returns an (r, g, b) triple.
    """
    a = fg[3]
    if a >= 1.0:
        return (fg[0], fg[1], fg[2])
    out = []
    for i in range(3):
        value = fg[i] * a + bg[i] * (1.0 - a)
        out.append(int(math.floor(value + 0.5)))
    return tuple(out)


def to_hex(rgb):
    return "#%02x%02x%02x" % (rgb[0], rgb[1], rgb[2])


def threshold_for(role):
    """Role name -> (threshold, sc_id, sc_title). Unknown roles raise."""
    if role not in ROLES:
        raise InputError("unknown role %r (known: %s)"
                         % (role, ", ".join(sorted(ROLES))))
    return ROLES[role]


def simulate_cvd(rgb, kind):
    """Simulate dichromacy; returns an (r, g, b) 8-bit triple."""
    if kind not in CVD_MATRICES:
        raise InputError("unknown cvd kind %r" % (kind,))
    matrix = CVD_MATRICES[kind]
    lin = [_lin(rgb[0]), _lin(rgb[1]), _lin(rgb[2])]
    out = []
    for row in matrix:
        value = row[0] * lin[0] + row[1] * lin[1] + row[2] * lin[2]
        out.append(_enc(value))
    return tuple(out)


def nearest_passing(fg, bg, threshold, steps=SUGGEST_STEPS):
    """Smallest step toward black or white that makes fg pass against bg.

    ``fg``/``bg`` are (r, g, b) triples. Interpolates in sRGB space
    (out = fg + t*(target - fg)), quantises half-up, and returns the first
    passing colour on a ``steps``-point grid. Both directions move the
    foreground away from the background, so each is monotone in t and the
    scan is exact for that grid. Returns ``{"hex", "direction", "t",
    "ratio"}`` or None when neither pure black nor pure white passes.
    """
    if contrast_ratio(fg, bg) >= threshold:
        return {"hex": to_hex(fg), "direction": "none", "t": 0.0,
                "ratio": contrast_ratio(fg, bg)}
    lf, lb = relative_luminance(fg), relative_luminance(bg)
    directions = ("white", "black") if lf >= lb else ("black", "white")
    best = None
    for direction in directions:
        target = 255 if direction == "white" else 0
        for step in range(1, steps + 1):
            t = step / float(steps)
            cand = tuple(int(math.floor(fg[i] + t * (target - fg[i]) + 0.5))
                         for i in range(3))
            ratio = contrast_ratio(cand, bg)
            if ratio >= threshold:
                if best is None or t < best["t"]:
                    best = {"hex": to_hex(cand), "direction": direction,
                            "t": t, "ratio": ratio}
                break
    return best


def _judge(name, fg_raw, bg_rgb, role, findings, advisories, suggest,
           precomposited=False):
    threshold, sc_id, sc_title = threshold_for(role)
    composited = ((fg_raw[0], fg_raw[1], fg_raw[2]) if precomposited
                  else composite(fg_raw, bg_rgb))
    if not precomposited and fg_raw[3] < 1.0:
        advisories.append({
            "code": "A4", "pair": name,
            "detail": "foreground alpha %.3f composited onto background -> %s"
                      % (fg_raw[3], to_hex(composited))})
    ratio = contrast_ratio(composited, bg_rgb)
    entry = {
        "name": name, "fg": to_hex(fg_raw[:3]), "bg": to_hex(bg_rgb),
        "fg_effective": to_hex(composited), "role": role,
        "threshold": threshold, "sc": sc_id, "sc_title": sc_title,
        "ratio": ratio, "passes": ratio >= threshold,
    }
    cvd = {}
    for kind in ("protan", "deutan"):
        sim_fg = simulate_cvd(composited, kind)
        sim_bg = simulate_cvd(bg_rgb, kind)
        cvd_ratio = contrast_ratio(sim_fg, sim_bg)
        cvd[kind] = {"ratio": cvd_ratio, "fg": to_hex(sim_fg),
                     "bg": to_hex(sim_bg)}
        if entry["passes"] and cvd_ratio < threshold:
            advisories.append({
                "code": "A3", "pair": name,
                "detail": "passes at %.2f:1 but %s simulation gives %.2f:1 "
                          "(below %.1f:1)" % (ratio, kind, cvd_ratio,
                                              threshold)})
    entry["cvd"] = cvd
    if not entry["passes"]:
        detail = ("%.3f:1 is below the %.1f:1 %s threshold (SC %s)"
                  % (ratio, threshold, role, sc_id))
        finding = {"code": "C1", "pair": name, "detail": detail}
        if suggest:
            fix = nearest_passing(composited, bg_rgb, threshold)
            if fix is None:
                advisories.append({
                    "code": "A6", "pair": name,
                    "detail": "neither pure black nor pure white reaches "
                              "%.1f:1 against %s" % (threshold, to_hex(bg_rgb))})
            else:
                finding["suggestion"] = fix
        findings.append(finding)
    elif abs(ratio - threshold) <= NEAR_BAND:
        advisories.append({
            "code": "A1", "pair": name,
            "detail": "%.3f:1 is within %.2f of the %.1f:1 threshold"
                      % (ratio, NEAR_BAND, threshold)})
    if role in ("text", "large_text") and entry["passes"] and ratio < 7.0:
        advisories.append({
            "code": "A2", "pair": name,
            "detail": "%.2f:1 passes AA but is below 7:1 (SC 1.4.6)" % ratio})
    return entry


def audit_pairs(pairs, suggest=True):
    """Audit explicit ``{"fg","bg","role","name"}`` dicts (hex strings)."""
    findings, advisories, entries = [], [], []
    for idx, pair in enumerate(pairs):
        if not isinstance(pair, dict) or "fg" not in pair or "bg" not in pair:
            raise InputError("pair %d needs both fg and bg" % (idx + 1,))
        name = str(pair.get("name") or "pair%d" % (idx + 1))
        role = pair.get("role") or DEFAULT_ROLE
        fg = parse_hex(pair["fg"])
        bg = _opaque_bg(pair["bg"], name)
        entries.append(_judge(name, fg, bg, role, findings, advisories,
                              suggest))
    if not entries:
        advisories.append({"code": "A5", "pair": None,
                           "detail": "no pairs to judge"})
    return {"pairs": entries, "findings": findings, "advisories": advisories}


def _opaque_bg(value, where):
    """Parse a background colour; refuse translucent ones.

    A background with alpha needs a canvas beneath it, which the palette
    does not declare, so its effective colour — and every ratio against it
    — is undefined. Judging it as opaque would silently report ratios for a
    colour that is never drawn.
    """
    parsed = parse_hex(value)
    if parsed[3] < 1.0:
        raise InputError("%s: background %s has alpha %.3f; declare an opaque "
                         "background (composite it yourself first)"
                         % (where, value, parsed[3]))
    return parsed[:3]


def audit_palette(obj, name="palette", suggest=True):
    """Audit a palette object: series-vs-background, all series pairs, extras."""
    if not isinstance(obj, dict):
        raise InputError("%s: palette is not an object" % name)
    series = obj.get("series", [])
    if not isinstance(series, list) or not all(isinstance(s, dict)
                                               for s in series):
        raise InputError("%s: series is not an array of objects" % name)
    findings, advisories, entries = [], [], []
    bg_raw = obj.get("background")
    if bg_raw is None:
        findings.append({"code": "X3", "pair": None,
                         "detail": "%s: no background declared" % name})
        bg_rgb = None
    else:
        bg_rgb = _opaque_bg(bg_raw, name)

    parsed = []
    for idx, item in enumerate(series):
        label = str(item.get("name") or "series%d" % (idx + 1))
        colour = item.get("color")
        if colour is None:
            raise InputError("%s: series %r has no color" % (name, label))
        parsed.append((label, parse_hex(colour), item.get("role")
                       or DEFAULT_ROLE))
    if bg_rgb is not None:
        for label, fg, role in parsed:
            entries.append(_judge("%s/%s vs background" % (name, label), fg,
                                  bg_rgb, role, findings, advisories, suggest))
    for i in range(len(parsed)):
        for j in range(i + 1, len(parsed)):
            li, fi, _ = parsed[i]
            lj, fj, _ = parsed[j]
            pair_name = "%s/%s vs %s" % (name, li, lj)
            if bg_rgb is not None:
                fi_eff = composite(fi, bg_rgb)
                fj_eff = composite(fj, bg_rgb)
            else:
                fi_eff = (fi[0], fi[1], fi[2])
                fj_eff = (fj[0], fj[1], fj[2])
            if fi_eff == fj_eff and li != lj:
                findings.append({
                    "code": "C2", "pair": pair_name,
                    "detail": "both resolve to %s, so the categorical "
                              "encoding carries no information"
                              % to_hex(fi_eff)})
            entries.append(_judge(pair_name, (fi_eff[0], fi_eff[1], fi_eff[2],
                                              1.0),
                                  fj_eff, "mark", findings, advisories,
                                  suggest, precomposited=True))
    extra = obj.get("pairs", [])
    if not isinstance(extra, list):
        raise InputError("%s: pairs is not an array" % name)
    for idx, pair in enumerate(extra):
        if not isinstance(pair, dict) or "fg" not in pair or "bg" not in pair:
            raise InputError("%s: pair %d needs both fg and bg"
                             % (name, idx + 1))
        label = str(pair.get("name") or "pair%d" % (idx + 1))
        entries.append(_judge("%s/%s" % (name, label), parse_hex(pair["fg"]),
                              _opaque_bg(pair["bg"], "%s/%s" % (name, label)),
                              pair.get("role") or DEFAULT_ROLE,
                              findings, advisories, suggest))
    if not entries:
        advisories.append({"code": "A5", "pair": None,
                           "detail": "%s: no pairs to judge" % name})
    return {"palette": name, "pairs": entries, "findings": findings,
            "advisories": advisories}


def self_check(report):
    """Re-derive every ratio independently; return a list of problems.

    Independent path: per-channel luminance built from a plain ``**`` power
    (no ``_lin`` call), ratio recomputed from the recomputed luminances, plus
    the identity/monotonicity invariants (self-ratio 1.0, order invariance,
    pushing the foreground away from the background raises the ratio).
    """
    problems = []
    for entry in report["pairs"]:
        fg = parse_hex(entry["fg_effective"])[:3]
        bg = parse_hex(entry["bg"])[:3]
        lum = []
        for rgb in (fg, bg):
            total = 0.0
            for i, weight in enumerate((0.2126, 0.7152, 0.0722)):
                c = rgb[i] / 255.0
                lin = c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
                total += weight * lin
            lum.append(total)
        hi, lo = max(lum), min(lum)
        ratio = (hi + 0.05) / (lo + 0.05)
        if abs(ratio - entry["ratio"]) > 1e-12:
            problems.append("%s: ratio %.15f != recomputed %.15f"
                            % (entry["name"], entry["ratio"], ratio))
        if abs(contrast_ratio(fg, fg) - 1.0) > 1e-12:
            problems.append("%s: self-ratio is not 1.0" % entry["name"])
        if abs(contrast_ratio(fg, bg) - contrast_ratio(bg, fg)) > 1e-12:
            problems.append("%s: ratio is not order-invariant" % entry["name"])
        if entry["passes"] != (entry["ratio"] >= entry["threshold"]):
            problems.append("%s: passes flag disagrees with unrounded ratio"
                            % entry["name"])
        lf, lb = lum
        if lf != lb:
            step = -32 if lf < lb else 32
            pushed = tuple(min(255, max(0, v + step)) for v in fg)
            if pushed != fg and contrast_ratio(pushed, bg) <= entry["ratio"]:
                problems.append("%s: pushing the foreground away from the "
                                "background did not raise the ratio"
                                % entry["name"])
    return problems


def _fmt(ratio):
    return "%.2f:1" % ratio


def render_text(report):
    lines = ["palette: %s" % report.get("palette", "-"),
             "%-34s %-9s %-9s %-8s %-9s %s"
             % ("pair", "fg", "bg", "role", "ratio", "verdict")]
    for e in report["pairs"]:
        lines.append("%-34s %-9s %-9s %-8s %-9s %s"
                     % (e["name"][:34], e["fg_effective"], e["bg"], e["role"],
                        _fmt(e["ratio"]),
                        "pass" if e["passes"] else "FAIL < %.1f" % e["threshold"]))
    for f in report["findings"]:
        lines.append("FINDING %s %s: %s" % (f["code"], f.get("pair") or "-",
                                            f["detail"]))
        fix = f.get("suggestion")
        if fix:
            lines.append("  suggest %s (toward %s, t=%.3f) -> %s"
                         % (fix["hex"], fix["direction"], fix["t"],
                            _fmt(fix["ratio"])))
    for a in report["advisories"]:
        lines.append("advisory %s %s: %s" % (a["code"], a.get("pair") or "-",
                                             a["detail"]))
    return "\n".join(lines)


def render_md(report):
    lines = ["## Chart palette contrast — %s" % report.get("palette", "-"), "",
             "| pair | fg (effective) | bg | role | ratio | threshold | verdict |",
             "|---|---|---|---|---|---|---|"]
    for e in report["pairs"]:
        lines.append("| %s | `%s` | `%s` | %s | %s | %.1f:1 | %s |"
                     % (e["name"], e["fg_effective"], e["bg"], e["role"],
                        _fmt(e["ratio"]), e["threshold"],
                        "pass" if e["passes"] else "**FAIL**"))
    if report["findings"]:
        lines += ["", "### Findings", ""]
        for f in report["findings"]:
            lines.append("- **%s** `%s` — %s" % (f["code"],
                                                 f.get("pair") or "-",
                                                 f["detail"]))
            fix = f.get("suggestion")
            if fix:
                lines.append("  - nearest passing: `%s` (toward %s) -> %s"
                             % (fix["hex"], fix["direction"], _fmt(fix["ratio"])))
    if report["advisories"]:
        lines += ["", "### Advisories", ""]
        for a in report["advisories"]:
            lines.append("- %s `%s` — %s" % (a["code"], a.get("pair") or "-",
                                             a["detail"]))
    return "\n".join(lines) + "\n"


def _load(path):
    try:
        if path == "-":
            text = sys.stdin.read()
        else:
            with open(path, "r", encoding="utf-8") as handle:
                text = handle.read()
    except OSError as exc:
        raise InputError("cannot read %s: %s" % (path, exc))
    try:
        return json.loads(text)
    except ValueError as exc:
        raise InputError("%s is not JSON: %s" % (path, exc))


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    files, pairs, pair_role = [], [], DEFAULT_ROLE
    want_json = want_md = False
    want_check = want_suggest = True
    fail_on_cvd, quiet, out_path = False, False, None
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--file":
            i += 1
            if i >= len(argv):
                sys.stderr.write("--file needs a path\n")
                return EXIT_USAGE
            files.append(argv[i])
        elif arg == "--pair":
            i += 1
            if i >= len(argv) or argv[i].count(",") != 1:
                sys.stderr.write("--pair needs FG,BG\n")
                return EXIT_USAGE
            fg, bg = argv[i].split(",")
            pairs.append({"fg": fg, "bg": bg})
        elif arg == "--pair-role":
            i += 1
            if i >= len(argv):
                sys.stderr.write("--pair-role needs a role\n")
                return EXIT_USAGE
            pair_role = argv[i]
        elif arg == "--json":
            want_json = True
        elif arg == "--md":
            want_md = True
        elif arg == "--no-suggest":
            want_suggest = False
        elif arg == "--fail-on-cvd":
            fail_on_cvd = True
        elif arg == "--check":
            want_check = True
        elif arg == "--quiet":
            quiet = True
        elif arg == "--out":
            i += 1
            if i >= len(argv):
                sys.stderr.write("--out needs a path\n")
                return EXIT_USAGE
            out_path = argv[i]
        else:
            sys.stderr.write("unknown argument %r\n" % arg)
            return EXIT_USAGE
        i += 1

    if not files and not pairs:
        sys.stderr.write("nothing to audit: pass --file and/or --pair\n")
        return EXIT_USAGE

    reports = []
    try:
        threshold_for(pair_role)
        for path in files:
            obj = _load(path)
            name = path if path != "-" else "stdin"
            reports.append(audit_palette(obj, name, want_suggest))
        if pairs:
            for pair in pairs:
                pair["role"] = pair_role
            reports.append(audit_pairs(pairs, want_suggest))
    except InputError as exc:
        sys.stderr.write("error: %s\n" % exc)
        return EXIT_USAGE

    findings, advisories, entries = [], [], []
    for report in reports:
        findings += report["findings"]
        advisories += report["advisories"]
        entries += report["pairs"]
    if fail_on_cvd:
        for adv in list(advisories):
            if adv["code"] == "A3":
                findings.append({"code": "A3", "pair": adv.get("pair"),
                                 "detail": adv["detail"] + " (--fail-on-cvd)"})
                advisories.remove(adv)
    merged = {"palette": ", ".join(r.get("palette", "pairs")
                                   for r in reports),
              "pairs": entries, "findings": findings, "advisories": advisories}

    if want_check:
        problems = self_check(merged)
        if problems:
            for problem in problems:
                sys.stderr.write("check: %s\n" % problem)
            return EXIT_CHECK

    if not quiet:
        if want_json:
            print(json.dumps(merged, indent=2, sort_keys=True))
        elif want_md:
            sys.stdout.write(render_md(merged))
        else:
            print(render_text(merged))
    if out_path:
        try:
            with open(out_path, "w", encoding="utf-8") as handle:
                if out_path.endswith(".json"):
                    json.dump(merged, handle, indent=2, sort_keys=True)
                    handle.write("\n")
                else:
                    handle.write(render_md(merged))
        except OSError as exc:
            sys.stderr.write("error: cannot write %s: %s\n" % (out_path, exc))
            return EXIT_USAGE
    return EXIT_FINDINGS if findings else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
