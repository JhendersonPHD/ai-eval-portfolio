#!/usr/bin/env python3
"""motion_uncontainable_cli.py — Wave 313 (mm2): motion a reduce query cannot reach.

Pure stdlib, fully offline. Scans LOCAL CSS / HTML / standalone SVG for animation
that starts automatically, repeats forever, moves geometry, and — the point —
**cannot be stopped by a `@media (prefers-reduced-motion: reduce)` block**, which
is the technique every other tool in this lane assumes is sufficient.

WHY THIS IS NOT ANOTHER COPY OF AN EXISTING LAW
-----------------------------------------------
The lane already owns the CSS selector axis:
`sibling-repo l3-portfolio/scripts/portfolio_motion_pref_cli.py` (W254, 935 lines)
audits M1 motion_uncovered / M2 dead_query / M3 clamp_without_stop / M4
dead_reduce_block. Read it before scoping this file: it matches a motion rule
against a reduce rule **on the same selector text**, over a run corpus, and its
own header (lines 81-82) declares

    JS-driven motion (WAAPI), SMIL, and ``scroll-timeline`` are out of scope

and its scanner (line 767) accepts only `.css`, `.html`, `.htm` — a standalone
`.svg` asset, which is where SMIL actually ships, is never opened. Four other
contrast/motion tools were checked and none reads these constructs either.
So three real motion classes are invisible to every incumbent auditor, and all
three are the classes that keep moving for a reduce user anyway:

  1. **SMIL** (`<animate>` / `<animateTransform>` / `<animateMotion>` / `<set>`).
     SMIL lives in the SVG animation sandwich, not the CSS cascade, so
     `animation: none !important` does not stop it. Confirmed live 2026-12-28:
     MDN `repeatCount` — value domain `<number>|indefinite`, and `indefinite`
     means "repeated indefinitely (i.e., until the document ends)"; MDN
     `<animate>` accessibility note recommends a pause/disable mechanism
     *because the query alone is not one*; the accepted answer on
     stackoverflow.com/q/78736461 fixes it with `svg.pauseAnimations()` from
     script, not with CSS. W3C technique C39 (w3.org/WAI/WCAG22/Techniques/css/
     C39.html) is a *CSS* technique — it does not cover SMIL.
  2. **Inline `style="animation: …"` attributes.** No selector exists, so a
     selector-equality auditor can neither cover nor convict them. They also
     beat every reduce rule: a declaration in a `style` attribute has author-
     origin !important-adjacent specificity, higher than any `@media` rule
     short of `!important`.
  3. **Script-driven motion** (WAAPI `el.animate(…)`, `new Animation(…)`,
     `setInterval`, `requestAnimationFrame` writing `style.transform`). Only
     `matchMedia('(prefers-reduced-motion…)').matches` can gate it. A standalone
     `.js`/`.mjs`/`.cjs` asset is scanned whole as a script surface: the loop in
     `<script src="app.js">` is invisible to an HTML-only audit.

E2 (CSS keyframe motion) overlaps W254 deliberately but never double-convicts:
per-selector coverage is W254's M1, so this tool only fires when the file carries
NO reduce query at all, and a run-wide gate (a rescue sheet passed in the same
invocation) suppresses E2 and records it as `e2_covered_cross_file` census.

THE LAWS
--------
Errors (move rc to 1):
  E1 smil_motion_uncontainable  a SMIL animation element animates a MOTION
      attribute (transform, translate/scale/rotate/skew type, a motion path, or
      geometry that displaces: x y cx cy r rx ry width height d points
      pattern x/y) and the document offers no mechanism that can actually stop
      it. `mitigation` names what was found:
        none           nothing reduce-related at all  -> error
        css_only       a reduce block exists but only touches CSS
                       animation/transition properties; SMIL keeps running
                       (the incident class: a passing audit and a moving page)
        script_gated   pauseAnimations()/setCurrentTime()/beginElement removal
                       guarded by matchMedia -> clean, demoted to census
        begin_control  begin="indefinite" / no auto-start trigger -> clean,
                       demoted to census (animation waits for an event)
        static_export  the element sits inside a <defs>/<symbol> template block,
                       which never renders on load -> census
      A finite-but-effectively-endless repeatCount (>= --max-finite-repeat,
      default 100; `1e9` sentinels are common) counts as indefinite, disclosed
      on the row.
  E2 infinite_transform_uncovered  a CSS animation whose iteration count is
      `infinite` (shorthand or longhand) and whose @keyframes steps animate a
      NON-TRIVIAL transform or displacement (see TRIVIAL below), with no
      prefers-reduced-motion gate anywhere in the run. `animation-iteration-
      count: 12` with a huge duration is NOT flagged; a 0.2s `infinite` spinner
      is.
Advisories (never move rc unless --strict-advisories):
  A1 inline_style_motion  a `style="…"` attribute starts CSS motion. Coverage
      cannot be judged from the attribute alone (the reduce rule that would
      override it needs `!important`); reported with the file:line so a human
      decides. `--ignore-inline-style` suppresses.
  A2 script_motion_ungated  WAAPI / setInterval / rAF transform writes in an
      inline <script>, an event handler, or a standalone .js asset, with no
      matchMedia reduce gate in the same file. Static analysis cannot prove the
      animation is decorative, so advisory. `--ignore-script` suppresses.
Census (never a finding): per file `reduce_gate`, `dead_queries` (a reduce
  prelude no engine can match — the value domain is `reduce | no-preference`),
  `smil_total`, `smil_motion`, `finite_repeat`, `infinite_named`,
  `trivial_infinite` (infinite loops that only flash a colour or opacity —
  reduced-motion law concerns *movement*, so counted, not convicted),
  `style_attr_motion`, `script_motion`, `e2_covered_cross_file`.

TRIVIAL — what does NOT count as motion (vestibular, not decorative)
--------------------------------------------------------------------
`none`; `translate`/`translate[XYZ]`/`perspective` whose numeric args are all 0;
`rotate[XYZ3D]`/`skew[X|Y]` all 0; `scale[XYZ3D]` all 1;
`matrix(1,0,0,1,0,0)`; `matrix3d` with 1 on the diagonal and 0 elsewhere.
Anything containing `calc(`, a var(), a percentage translate, or an unparseable
function is treated as NON-trivial (motion assumed) and the row says
`assumed: true`. Colour/opacity/filter/content/z-index steps are never motion.

EXIT CODES
----------
  0 clean (advisories pass unless --strict-advisories)
  1 any E1/E2 error, or any advisory under --strict-advisories
  2 usage: no input, unreadable file, bad floors/limits
  3 protected-tree input or output refused (path never echoed)

Output is byte-deterministic: no timestamps, sorted rows, stable separators.
Reports: `reports/motion-uncontainable-audit.md` / `.json`
Grounds (fetched live 2026-12-28):
  MDN SVG element/animate (accessibility note) · MDN SVG attribute/repeatCount
  · MDN CSS at-rule/@media prefers-reduced-motion (reduce | no-preference)
  · W3C WCAG22 technique C39 (CSS-only scope) · W3C SC 2.2.2 pause-stop-hide
  · stackoverflow.com/questions/78736461 (pauseAnimations is the working fix)
  · sibling W254 scripts/portfolio_motion_pref_cli.py (scope exclusion, line 81)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

VERSION = "1.1.0"
SCHEMA = "l3-portfolio/motion-uncontainable/v1"

PROTECTED_PREFIXES = ("/home/jonathon/ZWork", "/home/jonathon/Probate")

# SMIL elements that can move pixels.
SMIL_TAGS = ("animate", "animatetransform", "animatemotion", "animatecolor", "set")

# attributeName values that are motion (vs fill/stroke/opacity/d).
MOTION_ATTRS = {
    "transform", "x", "y", "cx", "cy", "r", "rx", "ry", "width", "height",
    "points", "patternx", "patterny", "dx", "dy", "fx", "fy", "x1", "x2",
    "y1", "y2", "cx ", "d",  # 'd' is shape morph; still displacement
}
MOTION_TYPES = {"translate", "scale", "rotate", "skewx", "skewy"}

# CSS properties that move geometry (SC2 / non-trivial test).
MOTION_PROPS = {
    "transform", "translate", "rotate", "scale", "offset-path", "offset-distance",
    "top", "left", "right", "bottom", "margin", "margin-top", "margin-left",
    "margin-right", "margin-bottom", "background-position", "background-position-x",
    "background-position-y", "scroll-margin-top", "inset",
}
NON_MOTION_PROPS = {
    "color", "background-color", "background", "opacity", "fill", "stroke",
    "filter", "box-shadow", "visibility", "display", "content", "z-index",
    "border-color", "outline-color", "cursor", "font-weight", "letter-spacing",
}

# declarations inside a reduce block that would stop CSS motion
STOP_RE = re.compile(r"(animation|transition)(-name|-duration|-property|-timing-function|-iteration-count)?\s*:\s*(none|0|\d*\.?\d+m?s)", re.I)
MOTION_START_RE = re.compile(r"(animation|transition)(-name)?\s*:", re.I)
ITER_INFINITE_RE = re.compile(r"animation-iteration-count\s*:\s*[^;{}]*infinite", re.I)
REDUCE_RE = re.compile(r"prefers[-_]reduced[-_]motion", re.I)
PAUSE_JS_RE = re.compile(r"pauseAnimations\s*\(|setCurrentTime\s*\(|unpauseAnimations\s*\(|suspendRedraw\s*\(", re.I)
MATCHMEDIA_RE = re.compile(r"matchMedia\s*\(\s*[\"'`][^\"'`]*prefers[-_]reduced[-_]motion", re.I)
WAAPI_RE = re.compile(r"\.animate\s*\(|new\s+Animation\s*\(|setInterval\s*\(", re.I)
RAF_TRANSFORM_RE = re.compile(r"requestAnimationFrame", re.I)
STYLE_TRANSFORM_WRITE_RE = re.compile(r"style\s*\.\s*(transform|animation|translate|rotate|scale)\b|style\.setProperty\s*\(\s*[\"'](?:transform|animation)", re.I)

KEYFRAMES_RE = re.compile(r"@(?:-\w+-)?keyframes\s+([A-Za-z0-9_-]+)\s*\{")
MEDIA_RE = re.compile(r"@media\b")

TF_FUNC_RE = re.compile(
    r"(?P<fn>translate3d|translateZ|translateX|translateY|translate|scale3d|scaleZ|scaleX|scaleY|scale|rotate3d|rotateZ|rotateX|rotateY|rotate|skewX|skewY|skew|matrix3d|matrix|perspective)\s*\((?P<args>[^()]*)\)",
    re.I,
)
NUM_RE = re.compile(r"-?\d*\.?\d+(?:e[-+]?\d+)?", re.I)


class CliError(Exception):
    """Usage problem -> exit 2."""


class ProtectedPath(Exception):
    """Protected tree touched -> exit 3, never echoes the path."""


# ------------------------------------------------------------------- guards

def guard(path: Path) -> None:
    s = str(path.resolve() if path.exists() else path)
    for pre in PROTECTED_PREFIXES:
        if s == pre or s.startswith(pre + "/"):
            raise ProtectedPath("input")


# ------------------------------------------------------- document harvesting

def regions(raw: str) -> tuple[str, list[tuple[int, str]], list[tuple[int, str]], list[tuple[int, str]]]:
    """Split a document into (markup, css_blocks, script_blocks, style_attrs).

    ``markup`` is the source with <style>/<script> BODIES blanked (newlines kept
    so every line number survives) and HTML comments blanked; that is what SMIL
    tags and style="" attributes are searched in. Bodies are returned with their
    start offsets so findings can still report the true document line.
    """
    css: list[tuple[int, str]] = []
    scripts: list[tuple[int, str]] = []
    out = list(raw)

    def blank(a: int, b: int) -> None:
        for i in range(a, b):
            if out[i] != "\n":
                out[i] = " "

    for m in re.finditer(r"(?is)<style\b[^>]*>(.*?)</style>", raw):
        css.append((m.start(1), m.group(1)))
        blank(m.start(1), m.end(1))
    for m in re.finditer(r"(?is)<script\b[^>]*>(.*?)</script>", raw):
        scripts.append((m.start(1), m.group(1)))
        blank(m.start(1), m.end(1))
    for m in re.finditer(r"(?s)<!--.*?-->", raw):
        blank(m.start(), m.end())

    markup = "".join(out)
    attrs = [(m.start(1), m.group(1)) for m in re.finditer(r'style\s*=\s*"([^"]*)"', markup)]
    attrs += [(m.start(1), m.group(1)) for m in re.finditer(r"style\s*=\s*'([^']*)'", markup)]
    return markup, css, scripts, attrs


def line_of(raw: str, offset: int) -> int:
    return raw.count("\n", 0, max(0, offset)) + 1


def template_spans(markup: str) -> list[tuple[int, int]]:
    """Byte ranges inside <defs>/<symbol>: content there never renders on load."""
    spans: list[tuple[int, int]] = []
    for tag in ("defs", "symbol"):
        for m in re.finditer(rf"(?is)<{tag}\b[^>]*>.*?(?:</{tag}>|\Z)", markup):
            spans.append((m.start(), m.end()))
    return spans


def in_spans(off: int, spans: list[tuple[int, int]]) -> bool:
    return any(a <= off < b for a, b in spans)


def is_css_surface(path: Path) -> bool:
    # the --root default globs include .scss; a preprocessor sheet is still
    # scanned as CSS text (its nesting is handled by walk_blocks).
    return path.suffix.lower() in (".css", ".scss", ".less")


def is_script_surface(path: Path) -> bool:
    # a standalone .js is the usual home of WAAPI/rAF motion: the page's inline
    # <script> is empty and `<script src=app.js>` hides the loop from an
    # HTML-only audit.
    return path.suffix.lower() in (".js", ".mjs", ".cjs")


# ------------------------------------------------------------- triviality

def trivial_transform(value: str) -> bool:
    """True when a transform declaration provably moves nothing."""
    v = value.strip()
    if not v or v.lower() == "none":
        return True
    funcs = list(TF_FUNC_RE.finditer(v))
    if not funcs:
        return False  # unknown shape: assume motion
    consumed = "".join(m.group(0) for m in funcs)
    residue = re.sub(r"\s+", "", v.replace(consumed, ""))
    if residue and residue not in (",", ";"):
        return False  # an unmapped function -> assume motion
    for m in funcs:
        fn = m.group("fn").lower()
        args = m.group("args")
        if "calc(" in args.lower() or "var(" in args.lower():
            return False
        nums = [float(n) for n in NUM_RE.findall(args)]
        if not nums:
            return False
        if fn.startswith("scale") or fn == "matrix3d" or fn == "matrix":
            if fn == "matrix":
                want = [1, 0, 0, 1, 0, 0]
                if len(nums) != 6 or any(abs(a - b) > 1e-9 for a, b in zip(nums, want)):
                    return False
                continue
            if fn == "matrix3d":
                if len(nums) != 16:
                    return False
                for i, n in enumerate(nums):
                    want = 1.0 if i % 5 == 0 else 0.0
                    if abs(n - want) > 1e-9:
                        return False
                continue
            if any(abs(n - 1.0) > 1e-9 for n in nums):
                return False
        else:  # translate / rotate / skew / perspective
            if any(abs(n) > 1e-9 for n in nums):
                return False
    return True


def value_is_nontrivial_motion(prop: str, value: str) -> bool:
    p = prop.strip().lower()
    if p in ("transform",):
        return not trivial_transform(value)
    if p in ("translate", "rotate", "scale"):
        v = value.strip().lower()
        if v in ("none", ""):
            return False
        nums = [float(n) for n in NUM_RE.findall(v)]
        if p == "rotate":
            return bool(nums) and any(abs(n) > 1e-9 for n in nums)
        want = 1.0 if p == "scale" else 0.0
        return bool(nums) and any(abs(n - want) > 1e-9 for n in nums)
    if p in NON_MOTION_PROPS:
        return False
    if p in MOTION_PROPS or p.startswith("margin") or p.startswith("inset"):
        nums = [float(n) for n in NUM_RE.findall(value)]
        if not nums:
            return value.strip().lower() not in ("", "none", "auto", "initial", "inherit", "unset")
        if p in ("background-position", "background-position-x", "background-position-y"):
            return any(abs(n) > 1e-9 for n in nums) or "%" in value
        return any(abs(n) > 1e-9 for n in nums)
    return False


# ------------------------------------------------------------ CSS parsing

_DECL_RE = re.compile(r"([-A-Za-z]+)\s*:\s*([^;{}]+)")


def split_blocks(css: str) -> list[tuple[str, str, str]]:
    """Yield (prelude, body, rest) for top-level blocks, string/brace safe.

    Returns a flat list of (selector-or-atrule-prelude, raw body incl nesting,
    the body's leading offset marker as text) — implemented as a manual scanner
    so nested braces (@media > rule > font-face) keep their parents.
    """
    out: list[tuple[str, str, int]] = []
    i, n = 0, len(css)
    while i < n:
        while i < n and css[i] in " \t\r\n;}":
            i += 1
        if i >= n:
            break
        depth = 0
        start_body = -1
        j = i
        prelude_end = -1
        while j < n:
            ch = css[j]
            if ch == "{":
                if depth == 0:
                    prelude_end = j
                    start_body = j + 1
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    out.append((css[i:prelude_end], css[start_body:j], i))
                    i = j + 1
                    break
            elif ch in "\"'":
                q = ch
                j += 1
                while j < n and css[j] != q:
                    j += 1
            j += 1
        else:
            out.append((css[i:], css[start_body + 1:] if start_body >= 0 else "", i))
            break
    return out


def direct_decls(body: str) -> list[tuple[str, str, int]]:
    """Declarations that belong to this block itself (not to a nested block)."""
    out = []
    i, n = 0, len(body)
    while i < n:
        while i < n and body[i] in " \t\r\n;":
            i += 1
        if i >= n:
            break
        if body[i] == "{":  # nested block: skip to its match
            d = 0
            while i < n:
                if body[i] == "{":
                    d += 1
                elif body[i] == "}":
                    d -= 1
                    if d == 0:
                        i += 1
                        break
                i += 1
            continue
        j = i
        d = 0
        while j < n:
            if body[j] == "{":
                d += 1
            elif body[j] == "}":
                d -= 1
            elif body[j] == ";" and d == 0:
                break
            elif body[j] in "\"'":
                q = body[j]
                j += 1
                while j < n and body[j] != q:
                    j += 1
            j += 1
        chunk = body[i:j]
        m = re.match(r"\s*([-A-Za-z]+)\s*:\s*(.*)$", chunk, re.S)
        if m:
            out.append((m.group(1), m.group(2).strip(), i))
        i = j + 1
    return out


def walk_blocks(css: str, offset: int = 0) -> list[tuple[str, str, int, list[str]]]:
    """Flatten to (prelude, own_decls_text, abs_offset, ancestor_preludes)."""
    out: list[tuple[str, str, int, list[str]]] = []

    def rec(text: str, base: int, ancestors: list[str]) -> None:
        for prelude, body, local in split_blocks(text):
            abs_off = base + local
            prem = prelude.strip()
            if re.match(r"@(-\w+-)?keyframes\b", prem, re.I) or prem.startswith("@font-face") or prem.startswith("@supports"):
                out.append((prem, "", abs_off, list(ancestors)))
                continue
            if MEDIA_RE.match(prem):
                rec(body, base + 0 if local == 0 else abs_off, ancestors + [prem])
                continue
            decls = ";".join(f"{p}:{v}" for p, v, _ in direct_decls(body))
            out.append((prem, decls, abs_off, list(ancestors)))

    rec(css, offset, [])
    return out


def in_reduce(ancestors: list[str]) -> bool:
    return any(REDUCE_RE.search(a or "") for a in ancestors)


def dead_query(ancestors: list[str]) -> bool:
    """A reduce prelude no engine can ever match (values are reduce|no-preference)."""
    for a in ancestors:
        if not a or not REDUCE_RE.search(a):
            continue
        for m in re.finditer(r"prefers[-_]reduced[-_]motion\s*(?:\(\s*([^)]*)\)|:\s*([A-Za-z0-9_-]+))", a, re.I):
            val = (m.group(1) or m.group(2) or "").strip().lower()
            if ":" in val:
                val = val.split(":", 1)[1].strip()
            if val and not re.fullmatch(r"reduce|no-preference|none", val):
                return True
    return False


# --------------------------------------------------------------- SMIL scan

TAG_RE = re.compile(r"<(" + "|".join(SMIL_TAGS) + r")\b([^>]*)>", re.I)
ATTR_RE = re.compile(r"([A-Za-z][-A-Za-z0-9_:]*)\s*=\s*(\"([^\"]*)\"|'([^']*)')")


def smil_attrs(blob: str) -> dict[str, str]:
    out = {}
    for m in ATTR_RE.finditer(blob):
        out[m.group(1).lower()] = (m.group(3) if m.group(3) is not None else m.group(4) or "")
    return out


def smil_is_motion(tag: str, a: dict[str, str]) -> tuple[bool, str]:
    if tag == "animatetransform":
        t = (a.get("type") or "translate").strip().lower()
        return (t in MOTION_TYPES or t == ""), f"animateTransform type={t or 'translate'}"
    if tag == "animatemotion":
        return True, "animateMotion (path travel)"
    if tag == "animatecolor":
        return False, "animateColor (paint only)"
    if tag == "set":
        at = (a.get("attributename") or "").strip().lower()
        return (at in MOTION_ATTRS, f"set {at or '?'} (discrete jump)")
    at = (a.get("attributename") or "").strip().lower()
    tp = (a.get("typename") or "").strip().lower() if "typename" in a else ""
    if at in MOTION_ATTRS:
        return True, f"animate {at}"
    if tp and tp != "CSS":
        return True, f"animate attributeType={tp} {at or '?'}"
    return (at in MOTION_ATTRS, f"animate {at or '(unnamed)'}")


def indefinite(a: dict[str, str], max_finite: float) -> tuple[bool, str]:
    rc = (a.get("repeatcount") or "").strip().lower()
    if rc in ("indefinite", ""):
        return (rc == "indefinite", "indefinite" if rc == "indefinite" else "unset (single run)")
    try:
        v = float(rc)
    except ValueError:
        return (False, f"finite {rc}")
    if v >= max_finite:
        return (True, f"finite {rc} (>= --max-finite-repeat {max_finite:g})")
    return (False, f"finite {rc}")


# --------------------------------------------------------------------- main

def scan_file(path: Path, opts) -> tuple[dict, list[dict], dict]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    stdin_payload = str(path) == "/dev/stdin"
    # A piped payload has no extension to route on, and guessing from content
    # mis-kinds plain CSS (no at-rule) as JS. --stdin-as states it explicitly.
    is_css = False if stdin_payload else is_css_surface(path)
    is_js = False if stdin_payload else (is_script_surface(path) and not is_css)
    if stdin_payload:
        is_css = opts.stdin_as == "css"
        is_js = opts.stdin_as == "js"
    if is_css:
        # a bare stylesheet has no markup, no SMIL, no style="" attributes
        markup, blocks, scripts, style_attrs = "", [(0, raw)], [], []
    elif is_js:
        # a bare script: the whole file IS the script body, no DOM to read
        markup, blocks, scripts, style_attrs = "", [], [(0, raw)], []
    else:
        markup, blocks, scripts, style_attrs = regions(raw)
    findings: list[dict] = []
    census = {
        "reduce_gate": bool(REDUCE_RE.search(raw)),
        "dead_queries": 0,
        "smil_total": 0,
        "smil_motion": 0,
        "finite_repeat": 0,
        "trivial_infinite": 0,
        "infinite_named": 0,
        "script_motion": 0,
        "style_attr_motion": 0,
    }

    # ---- SMIL (E1) ------------------------------------------------------
    pause_js = bool(PAUSE_JS_RE.search(raw))
    gated = bool(MATCHMEDIA_RE.search(raw))
    tmpl = template_spans(markup)
    for m in TAG_RE.finditer(markup):
        tag = m.group(1).lower()
        a = smil_attrs(m.group(2))
        census["smil_total"] += 1
        motion, why = smil_is_motion(tag, a)
        if not motion:
            continue
        census["smil_motion"] += 1
        inf, inf_note = indefinite(a, opts.max_finite_repeat)
        if not inf:
            # a bounded run ends on its own; the reduce complaint is endless
            # motion, so finite shots are counted, never convicted.
            census["finite_repeat"] += 1
            continue
        mitigation = "none"
        if in_spans(m.start(), tmpl):
            mitigation = "static_export"    # <defs>/<symbol> never renders on load
        elif pause_js and gated:
            mitigation = "script_gated"     # JS can actually stop the SMIL clock
        elif (a.get("begin") or "").strip().lower() == "indefinite":
            mitigation = "begin_control"    # waits for an event; never auto-plays
        clean = mitigation != "none"
        if clean and not opts.report_clean:
            continue
        if clean:
            severity, detail = "census", (
                f"repeatCount={inf_note}; document offers a real stop mechanism "
                f"({mitigation}).")
        elif census["reduce_gate"]:
            severity, detail = "error", (
                f"repeatCount={inf_note}; this document DOES have a "
                "prefers-reduced-motion block, but it can only touch CSS "
                "animation/transition properties — the SMIL clock keeps running. "
                "A green CSS-motion audit does not mean this stopped moving. "
                "Mitigate with svg.pauseAnimations()/setCurrentTime() gated on "
                "matchMedia, or begin=\"indefinite\".")
            mitigation = "css_only"
        else:
            severity, detail = "error", (
                f"repeatCount={inf_note}; a `prefers-reduced-motion` CSS block "
                "cannot stop SMIL (it lives in the SVG animation sandwich, not "
                "the CSS cascade) — stop it with svg.pauseAnimations()/"
                "setCurrentTime() gated on matchMedia, or begin=\"indefinite\".")
        findings.append({
            "law": "E1", "code": "smil_motion_uncontainable",
            "file": str(path), "line": line_of(raw, m.start()),
            "subject": f"<{tag}> {why}", "detail": detail,
            "mitigation": mitigation, "severity": severity,
            "reduce_gate_in_doc": census["reduce_gate"],
        })

    # ---- CSS motion (E2 / A1) -------------------------------------------
    # collect @keyframes: name -> does it move geometry, and how many steps
    kf_motion: dict[str, bool] = {}
    kf_steps: dict[str, int] = {}
    def collect_kf(text: str) -> None:
        """@keyframes may sit at top level or inside @media; walk both."""
        for prelude, body, _local in split_blocks(text):
            km = re.match(r"\s*@(-\w+-)?keyframes\s+([A-Za-z0-9_-]+)", prelude, re.I)
            if km:
                name = km.group(2)
                motion = False
                steps = 0
                for step_pre, step_decls, _o, _a in walk_blocks(body, 0):
                    if step_pre.strip():
                        steps += 1
                    for p, v in _DECL_RE.findall(step_decls):
                        if value_is_nontrivial_motion(p, v):
                            motion = True
                kf_motion[name] = kf_motion.get(name, False) or motion
                kf_steps[name] = max(kf_steps.get(name, 0), steps)
            elif re.match(r"\s*@media\b", prelude, re.I):
                collect_kf(body)

    for off, css in blocks:
        collect_kf(css)

    # E2 is the "no gate exists at all" law: if this file carries no
    # prefers-reduced-motion query anywhere, every infinite motion rule in it is
    # uncontained. Selector-level coverage (gate exists but misses a selector)
    # is W254's M1 and is deliberately NOT duplicated here — that needs the
    # whole run corpus to avoid cross-file false positives.
    dead_queries = 0
    for off, css in blocks:
        for prelude, decls, abs_off, ancestors in walk_blocks(css, off):
            if in_reduce(ancestors):
                if dead_query(ancestors):
                    dead_queries += 1
                continue
            if not decls:
                continue
            if not (ITER_INFINITE_RE.search(decls) or "infinite" in decls.lower()):
                continue
            # name the animation(s) this block starts
            names = set()
            for m in re.finditer(r"animation(?:-name)?\s*:\s*([^;{}]+)", decls, re.I):
                for tok in re.split(r"[,\s]+", m.group(1)):
                    t = tok.strip()
                    if t and re.fullmatch(r"[A-Za-z_][-A-Za-z0-9_]*", t) and t.lower() not in (
                            "none", "infinite", "alternate", "alternate-reverse", "reverse",
                            "normal", "running", "paused", "forwards", "backwards", "both",
                            "linear", "ease", "ease-in", "ease-out", "ease-in-out", "steps",
                            "cubic-bezier", "initial", "inherit", "unset"):
                        names.add(t)
            if not names and re.search(r"animation\s*:", decls, re.I):
                names.add("?")
            # unresolvable name (keyframes in a sheet not passed, or `?`) -> motion
            # is ASSUMED, and the row says so rather than silently convicting.
            assumed = bool(names) and all(nm not in kf_motion for nm in names)
            moved = any(kf_motion.get(nm) for nm in names)
            if not moved:
                for p, v in _DECL_RE.findall(decls):
                    if value_is_nontrivial_motion(p, v):
                        moved = True
                        break
            if not moved and assumed:
                moved = True
            if not moved:
                # infinite loop that only repaints colour/opacity: vestibular
                # law is about movement, so count it, do not convict it.
                census["trivial_infinite"] += 1
                continue
            census["infinite_named"] += 1
            if census["reduce_gate"]:
                continue  # this file gates motion; W254's M1 owns per-selector
            first = sorted(names)[0] if names else ""
            step_note = f" ({kf_steps[first]} step(s))" if first in kf_steps else ""
            findings.append({
                "law": "E2",
                "code": "infinite_transform_uncovered",
                "file": str(path),
                "line": line_of(raw, abs_off),
                "subject": f"{prelude.strip()[:70]} → animation {','.join(sorted(names)) or '?'}",
                "detail": (
                    f"infinite iteration on animation {sorted(names) or ['(self)']}"
                    f"{step_note} whose keyframes move geometry (non-trivial "
                    "transform / offset / positional property)"
                    + (", inferred because the @keyframes block was not in this "
                       "run" if assumed else "")
                    + ", and this file carries no prefers-reduced-motion query "
                    "at all."
                ),
                "severity": "error",
                "assumed": assumed,
                "reduce_gate_in_doc": False,
            })
    census["dead_queries"] = dead_queries

    # ---- inline style attributes (A1) -----------------------------------
    if not is_css and not opts.ignore_inline_style:
        for off, val in style_attrs:
            if not MOTION_START_RE.search(val):
                continue
            census["style_attr_motion"] += 1
            findings.append({
                "law": "A1",
                "code": "inline_style_motion",
                "file": str(path),
                "line": line_of(raw, off),
                "subject": 'style="' + " ".join(val.split())[:60] + '"',
                "detail": (
                    "CSS motion declared in a style attribute has no selector, so a "
                    "selector-equality reduce audit (W254) can neither cover nor "
                    "convict it, and it outranks a reduce rule unless that rule uses "
                    "!important. Human call: move it to a class."
                ),
                "severity": "advisory",
            })

    # ---- script-driven motion (A2) --------------------------------------
    if not is_css and not opts.ignore_script:
        for off, body in scripts:
            has_waapi = WAAPI_RE.search(body)
            has_raf = (RAF_TRANSFORM_RE.search(body)
                       and STYLE_TRANSFORM_WRITE_RE.search(body))
            if not (has_waapi or has_raf):
                continue
            census["script_motion"] += 1
            if gated:
                continue
            hit = has_waapi or has_raf
            findings.append({
                "law": "A2",
                "code": "script_motion_ungated",
                "file": str(path),
                "line": line_of(raw, off + hit.start()),
                "subject": ("WAAPI/setInterval motion in script" if has_waapi
                            else "rAF transform loop"),
                "detail": (
                    "script starts motion without matchMedia('(prefers-reduced-motion: "
                    "reduce)') in this file; no CSS reduce block can reach it."
                ),
                "severity": "advisory",
            })

    doc = {
        "file": str(path),
        "kind": ("css" if is_css else "js" if is_js else
                 ("svg" if (stdin_payload and opts.stdin_as == "svg")
                  or path.suffix.lower() in (".svg", ".svgz") else "html")),
        "census": census,
    }
    return doc, findings, census


def load_inputs(args) -> tuple[list[Path], list[str]]:
    paths: list[Path] = []
    skipped: list[str] = []
    if args.stdin:
        tmp = Path("/dev/stdin")
        paths.append(tmp)
    for s in args.files:
        p = Path(s)
        guard(p)
        if not p.exists():
            raise CliError(f"no such file: {s}")
        if p.is_dir():
            raise CliError(f"pass a directory to --root, not {s}")
        paths.append(p)
    if args.root:
        root = Path(args.root)
        guard(root)
        if not root.is_dir():
            raise CliError(f"--root is not a directory: {args.root}")
        pats = [g.strip() for g in args.glob.split(",") if g.strip()] or ["*"]
        SKIP = {"node_modules", ".git", "dist", "build", "__pycache__", ".venv", "venv", ".cache"}
        seen = set()
        for pat in pats:
            for p in sorted(root.rglob(pat)):
                if any(part in SKIP for part in p.parts):
                    continue
                if p.is_file() and str(p) not in seen:
                    seen.add(str(p))
                    try:
                        guard(p)
                    except ProtectedPath:
                        skipped.append(str(p))
                        continue
                    paths.append(p)
    return paths, skipped


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="motion_uncontainable_cli.py",
        description="Find animation a prefers-reduced-motion block cannot stop "
                    "(SMIL, inline style=, WAAPI/rAF) plus infinite non-trivial "
                    "CSS transforms with no reduce gate. Stdlib, offline.",
    )
    ap.add_argument("files", nargs="*", help="local .html/.htm/.svg/.css files")
    ap.add_argument("--root", help="directory to sweep")
    ap.add_argument("--glob",
                    default="*.html,*.htm,*.svg,*.css,*.scss,*.js,*.mjs,*.cjs",
                    help="comma patterns for --root (default %(default)s)")
    ap.add_argument("--stdin", action="store_true",
                    help="read one document from stdin")
    ap.add_argument("--stdin-as", choices=("html", "css", "js", "svg"),
                    default="html", dest="stdin_as",
                    help="treat the piped payload as this surface (default %(default)s)")
    ap.add_argument("--max-finite-repeat", type=float, default=100.0, dest="max_finite_repeat",
                    help="repeatCount at or above this is treated as endless (default %(default)g)")
    ap.add_argument("--report-clean", action="store_true", dest="report_clean",
                    help="include SMIL rows the document does mitigate")
    ap.add_argument("--ignore-inline-style", action="store_true", dest="ignore_inline_style")
    ap.add_argument("--ignore-script", action="store_true", dest="ignore_script")
    ap.add_argument("--strict-advisories", action="store_true", dest="strict_advisories",
                    help="advisories move rc to 1")
    ap.add_argument("--json-out", dest="json_out", help="write the machine report here")
    ap.add_argument("--version", action="version", version=f"{SCHEMA} v{VERSION}")
    opts = ap.parse_args(argv)

    try:
        paths, skipped = load_inputs(opts)
    except ProtectedPath:
        sys.stderr.write("motion_uncontainable_cli.py: protected-tree path refused\n")
        return 3
    except CliError as e:
        sys.stderr.write(f"motion_uncontainable_cli.py: {e}\n")
        return 2
    if opts.json_out:
        try:
            guard(Path(opts.json_out).parent)
        except ProtectedPath:
            sys.stderr.write("motion_uncontainable_cli.py: protected-tree path refused\n")
            return 3
    if not paths and not opts.stdin:
        sys.stderr.write("motion_uncontainable_cli.py: no input (pass files, --root, or --stdin)\n")
        return 2
    if opts.max_finite_repeat < 1:
        sys.stderr.write("motion_uncontainable_cli.py: bad --max-finite-repeat\n")
        return 2

    docs: list[dict] = []
    all_findings: list[dict] = []
    for p in paths:
        try:
            doc, fnd, cen = scan_file(p, opts)
        except OSError:
            sys.stderr.write("motion_uncontainable_cli.py: cannot read input\n")
            return 2
        docs.append(doc)
        all_findings.extend(fnd)

    # Run-wide gate (disclosed in Limits): a stylesheet's infinite transform is
    # treated as covered when ANY file in this run carries a reduce query — the
    # sheet and the gate ship together, and the per-selector model (W254 M1)
    # cannot see a site-wide `* { animation: none !important }` rescue sheet.
    if any(d["census"]["reduce_gate"] for d in docs):
        kept: list[dict] = []
        for f in all_findings:
            if f["law"] == "E2":
                for d in docs:
                    if d["file"] == f["file"]:
                        d["census"]["e2_suppressed_cross_file"] = (
                            d["census"].get("e2_suppressed_cross_file", 0) + 1)
                        if not d["census"]["reduce_gate"]:
                            d["census"]["e2_covered_cross_file"] = True
                continue
            kept.append(f)
        all_findings = kept

    errors = [f for f in all_findings if f["severity"] == "error"]
    advisories = [f for f in all_findings if f["severity"] == "advisory"]
    by_law: dict[str, int] = {}
    for f in all_findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1

    rank = {"E1": 0, "E2": 1, "A1": 2, "A2": 3}
    all_findings.sort(key=lambda f: (rank.get(f["law"], 9), f["file"], f.get("line", 0), f["subject"]))

    n_files = len(paths)  # load_inputs already appended the /dev/stdin pseudo-file
    out: list[str] = []
    out.append(f"# Motion a reduce query cannot stop ({n_files} file(s))\n")
    out.append(f"Schema `{SCHEMA}` · v{VERSION} · rc **{1 if errors or (advisories and opts.strict_advisories) else 0}**\n")
    out.append("- laws: **E1** SMIL motion outside the CSS cascade · **E2** infinite non-trivial CSS transform with no reduce gate · "
               "**A1** `style=` motion (no selector to audit) · **A2** script motion, ungated\n")
    out.append(f"- errors: **{len(errors)}** | advisories: **{len(advisories)}** | "
               f"SMIL elements: {sum(d['census']['smil_total'] for d in docs)} "
               f"(motion {sum(d['census']['smil_motion'] for d in docs)}, "
               f"finite/one-shot {sum(d['census']['finite_repeat'] for d in docs)}) | "
               f"trivial infinite loops counted not convicted: {sum(d['census']['trivial_infinite'] for d in docs)} | "
               f"files carrying a reduce gate: {sum(1 for d in docs if d['census']['reduce_gate'])}"
               + (f" | skipped protected: {len(skipped)}" if skipped else "") + "\n")
    out.append("| law | count |")
    out.append("|---|---:|")
    for k in ("E1", "E2", "A1", "A2"):
        out.append(f"| `{k}` | {by_law.get(k, 0)} |")
    out.append("")
    if all_findings:
        out.append("### findings (E1 → E2 → A1 → A2, then file:line)\n")
        out.append("| law | file:line | subject | mitigation | severity |")
        out.append("|---|---|---|---|---|")
        for f in all_findings:
            rel = f["file"]
            subj = f["subject"].replace("|", "\\|")
            out.append(f"| `{f['law']}` | {rel}:{f.get('line', 0)} | {subj} | `{f.get('mitigation', '—')}` | {f['severity']} |")
        out.append("")
        out.append("### detail\n")
        for f in all_findings:
            out.append(f"- `{f['law']}` **{f['file']}:{f.get('line', 0)}** — {f['detail']}")
        out.append("")

    out.append("### grounds\n")
    out.append("MDN `SVG/element/animate` accessibility note + `SVG/attribute/repeatCount` "
               "(`<number>|indefinite`; indefinite = \"until the document ends\") · MDN "
               "`@media/prefers-reduced-motion` (`reduce | no-preference`) · W3C WCAG22 "
               "technique C39 (CSS-only objective) · SC 2.2.2 pause, stop, hide · "
               "stackoverflow.com/q/78736461 (`svg.pauseAnimations()` is the working SMIL fix) · "
               "sibling auditor `l3-portfolio/scripts/portfolio_motion_pref_cli.py` W254 "
               "(declares SMIL/WAAPI out of scope, line 81; scans .css/.html/.htm only, line 767). "
               "Verified live 2026-12-28.\n")
    out.append("**Limits:** static analysis — no rendering, no timeline. A reduce gate in "
               "another file is treated as covering CSS motion (disclosed in the census line); "
               "unknown keyframe names and `calc()`/`var()` arguments are assumed to move "
               "(`assumed: true`); SMIL inside an `<img src=...svg>` reference is invisible "
               "to the host page's script — the referenced file must be scanned directly.")
    sys.stdout.write("\n".join(out) + "\n")

    if opts.json_out:
        rep = {
            "schema": SCHEMA,
            "version": VERSION,
            "inputs": [str(p) for p in paths],
            "skipped_protected": len(skipped),
            "options": {"max_finite_repeat": opts.max_finite_repeat,
                        "strict_advisories": opts.strict_advisories,
                        "report_clean": opts.report_clean,
                        "ignore_inline_style": opts.ignore_inline_style,
                        "ignore_script": opts.ignore_script},
            "counts": {"errors": len(errors), "advisories": len(advisories),
                       "by_law": by_law,
                       "smil_total": sum(d["census"]["smil_total"] for d in docs),
                       "smil_motion": sum(d["census"]["smil_motion"] for d in docs),
                       "trivial_infinite": sum(d["census"]["trivial_infinite"] for d in docs),
                       "reduce_gate_files": sum(1 for d in docs if d["census"]["reduce_gate"])},
            "documents": docs,
            "findings": all_findings,
        }
        dest = Path(opts.json_out)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    rc = 1 if (errors or (advisories and opts.strict_advisories)) else 0
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
