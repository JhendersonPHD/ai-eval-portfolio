#!/usr/bin/env python3
"""motion_spec_reduced_motion_cli.py — W376 (mm2): does a JSON MOTION SPEC keep
its durations inside the cap for its own semantic role, and does its reduced
fallback actually STOP without destroying the end state?

Schema ``l3-portfolio/motion-spec-reduced-motion/v1``. Pure stdlib, offline,
read-only except ``--json-out`` / ``--md-out``, no clock, no randomness,
byte-deterministic.

WHAT IT ANSWERS
---------------
A design system ships motion as a DECLARATIVE token file, not as CSS: one entry
per interaction with ``role``, ``duration_ms``, ``delay_ms``, ``easing``,
``iteration`` and a ``reduced`` sub-block. A generator fans those entries out into
stylesheets and component props. Each entry looks reasonable alone; the failures
are (a) an entrance on an ACCELERATE curve — the shape is backwards for the role,
(b) a duration legal in the abstract and illegal for its role, (c) a reduced block
that "handles" reduced motion while leaving an infinite loop running, and (d) a
reduced block that stops the animation by leaving the element in its hidden base
style. (c) and (d) are the two ways a compliant-looking fallback ships a
non-equivalent alternative.

WHY THIS IS NOT ANOTHER COPY (collision map measured 2026-12-29 by reading the
incumbents' parsers and law sets, not their names)
-------------------------------------------------
  scripts/css_motion_duration_budget_cli.py (W323, D1/D2/D3/W1/A1-A3, 801 ln) —
      ONE global ms budget over every scope: ``--max-duration 1500``,
      ``--max-delay 1000``, ``--max-total 2500``. It has no concept of a role, so
      a 450 ms entrance and a 450 ms micro-interaction get the same verdict, and
      ``grep -n 'role'`` over that file = **0 hits**.
  scripts/motion_guard_cascade_cli.py (W326, P1-P3/A1) — cascade WIN-ABILITY of a
      stop declaration; its header discloses "NOT AUDITED: descendant/superset
      selector matching, cross-file source order". A token file has no cascade.
  scripts/motion_pipeline_cost_cli.py (W356) — which PROPERTIES move
      (will-change budget, reflow under reduce). Never opens a spec.
  scripts/motion_uncontainable_cli.py (W313) — SMIL/WAAPI/inline/scroll-driven
      motion a media query cannot reach.
  scripts/reduced_motion_fixture_contract_cli.py (W367, RM1-RM4/A1-A2) — the CSS
      cross-file join and duration x iteration WALL-CLOCK math. Its nearest law
      (A2: a reduce block "stops duration but never sets iteration-count") is an
      advisory about one stylesheet. Here the same shape is an ERROR about a
      TOKEN the generator fans out to every consumer, and a spec can state
      ``"reduced": {"iteration": "infinite"}`` explicitly — a thing no reduce
      block in a stylesheet ever says in words.
  ../scripts/portfolio_motion_pref_cli.py (W254, M1-M4) — M1 is *selector
      existence* inside ``@media (prefers-reduced-motion: reduce)``. Existence is
      precisely what S3/S5 refuse to credit: a present, matched, semantically
      wrong fallback.
  tools/check_reduced_motion.py / check_reduced_motion_rules.py (W221/W356) —
      per-file text regex, selector equality.
Easing SHAPE is the other genuinely ungraded axis: no tool anywhere in
``scripts/`` or ``tools/`` evaluates a bezier, so nothing can tell an accelerate
curve from a decelerate one (``grep -c easing`` = 1 in W323, 0 in W326/W356/W313,
3 in W367 where all three are keyword sets used to EXCLUDE easing from keyframe
name parsing). And no incumbent takes JSON motion input: their ``--root`` walkers
filter to CSS/HTML/SVG extensions, so the whole declarative layer is ungraded by
construction.

IS THIS WCAG? PARTLY, AND ONLY WHERE SAID SO.
  WCAG 2.2 SC 2.3.3 Animation from Interactions (AAA) exempts animations that are
  essential; SC 2.2.2 Pause, Stop, Hide covers moving content lasting more than
  5 s. Neither sets a per-role millisecond cap or grades a curve shape, so every
  law is named S*/A*/U*, never an SC number.

LIVE-GROUNDED CONSTANTS (fetched 2026-12-29, URLs in the wave report)
--------------------------------------------------------------------
Material 3 shipped tokens ``tokens/versions/v0_192/_md-sys-motion.scss``
  durations  short 50/100/150/200 · medium 250/300/350/400 · long 450/500/550/600
             extra-long 700/800/900/1000 ms
  easings    emphasized (0.2,0,0,1) · emphasized-decelerate (0.05,0.7,0.1,1)
             emphasized-accelerate (0.3,0,0.8,0.15) · standard-decelerate
             (0,0,0,1) · standard-accelerate (0.3,0,1,1) · linear (0,0,1,1)
css-easing-1 §2.2
  ease = (0.25,0.1,0.25,1) · ease-in = (0.42,0,1,1) · ease-out = (0,0,0.58,1)
  ease-in-out = (0.42,0,0.58,1); x1/x2 are restricted to [0,1], y1/y2 are NOT —
  which is exactly how overshoot curves exist.
NN/g "Response Times: 3 Important Limits" (Miller 1968; Card et al. 1991)
  0.1 s = felt as instantaneous · 1.0 s = limit for keeping the user's flow of
  thought uninterrupted · 10 s = attention limit.
So the default role caps are published token values, not invented numbers:
entrance 500 (long2), exit 400 (medium4), micro/interactive 200 (short4),
expressive 1000 (extra-long4). ``--responsive-ms 1000`` IS NN/g's 1.0 s and
``--sub-responsive-ms 100`` IS NN/g's 0.1 s instantaneous window on onset lag.
Loop/ambient are per-cycle UNCAPPED by default (that is what they are for)
and graded by S3.

INPUT MODEL
-----------
Top level ``{"easings": [{"name","curve"}], "animations": [...]}``; findings are
scoped by file. Per animation: ``name`` (required), ``role``, ``duration_ms``/
``delay_ms``/``delay``, ``easing`` (a curve, or a name resolved against that
file's ``easings``), ``iteration`` (positive number or ``"infinite"``),
``properties`` (list), ``reduced`` (object | null | absent). Bare numbers are ms;
``"400ms"``/``"0.4s"`` are accepted; a DTCG box ``{"$value": ..}`` /
``{"value": ..}`` is unwrapped, so a real Tokens Studio export is gradeable and
not only this synthetic shape.
``--root`` walks ``*.json`` and grades files that parse to a dict with an
``animations`` list, skipping others silently (counted in
``skipped_not_motion``); ``--file`` grades exactly what it names and returns rc 2
if that file is not a motion spec.

LAWS
  errors (exit 1)
    S1 easing_shape_role_mismatch  an entrance whose curve is BACK-loaded at the
        midpoint (progress at 50% of time < 50% - eps) or an exit whose curve is
        FRONT-loaded (> 50% + eps): entrances arrive fast and settle, exits leave
        slowly and accelerate away. Shape comes from numeric sampling of the
        curve, so a token name and a raw cubic-bezier get the same verdict. A
        symmetric curve (linear, ease-in-out) is exempt — it is neutral, not
        backwards.
    S2 duration_role_over_cap      duration_ms > the cap for its role, from
        --cap-entrance/--cap-exit/--cap-micro/--cap-interactive/--cap-expressive
        (and --cap-loop/--cap-ambient, off by default).
    S3 loop_survives_reduce        the entry loops (``iteration: "infinite"`` or
        role loop/ambient) and has NO reduced block, or one that leaves it
        looping: ``reduced.iteration`` still ``"infinite"``, or no iteration
        override and no stop form, so ``infinite`` survives the fallback.
        Present-but-ineffective is convicted; absence is convicted too, because
        the looping class is what reduce exists for.
    S4 interactive_latency_over_budget  role in {entrance, exit, micro,
        interactive} with delay_ms + duration_ms > --responsive-ms: the user
        acted and the response is still not finished.
    S5 reduced_state_loss          a fallback that stops motion (duration 0,
        iteration 0, ``animation: "none"``, ``stop: true``) while declaring no
        end state for an entry whose ``properties`` move ``opacity``/``transform``
        — the element keeps its BASE style, which for an entrance is the hidden
        pre-animation state. Or a fallback whose declared end state keeps
        ``opacity: 0``. Stopping motion by removing content is not an equivalent
        alternative.
    S6 role_missing_or_unknown     ``role`` absent or outside the seven graded
        roles. Every role-scoped law is ungradeable without it, so it is never a
        silent pass.
    U1 unresolvable_field          an easing name with no ``easings`` entry, a
        malformed ``cubic-bezier``/``steps`` value, an x control point outside
        [0,1], a non-numeric or missing duration/delay, a zero duration for a
        role that must move, an iteration that is neither a positive number nor
        ``"infinite"``, a non-object ``reduced``, or a missing ``easing`` (the
        generator's default curve is unknown here). Never a silent pass.
  advisories
    A1 duplicate_animation_name    two entries share a name: a generator keyed by
        name emits one and drops the other.
    A2 easing_curve_aliased        two distinct easing token names in one file
        resolve to the identical curve — vocabulary drift.
    A3 overshoot_on_short_motion   the curve leaves [0,1] in output on an entry
        shorter than --overshoot-ms (200): the bounce cannot be perceived.
    A4 sub_responsive              role in {entrance, exit, micro, interactive}
        with delay ALONE > --sub-responsive-ms: nothing moves inside the
        instantaneous window, so the UI reads as lag before it reads as motion.
        Independent of S4, which bounds delay+duration against --responsive-ms.
    A5 no_reduced_fallback         a non-looping entry declares no ``reduced``
        block: reduced-motion users get the full animation. Advisory, not error —
        WCAG does not require every transition to be reduced.
  ``steps(n)``/``jump-*`` easings are SHAPE-EXEMPT for S1 (a discrete jump has no
  meaningful midpoint progress) and counted in ``stepped_easing_exempt`` rather
  than silently passed.

Exit codes: 0 clean or advisory-only | 1 >=1 error, or any advisory under
--strict-advisories | 2 input law (no files, unreadable/invalid JSON, named file
not a motion spec, unnamed entry, bad knob) | 3 boundary law (protected tree, raw
RFC1918 literal, banned explicit vocabulary; the offending value is never echoed).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

TOOL = "motion_spec_reduced_motion_cli.py"
SCHEMA = "l3-portfolio/motion-spec-reduced-motion/v1"

PROTECTED_MARKERS = ("zwork", "probate", "mnt/backup", "mediafactory")
LAN = re.compile(
    r"(?<![0-9])(?:"
    r"10(?:\.(?:25[0-5]|2[0-4][0-9]|1?[0-9]?[0-9])){3}"
    r"|(?:192\.168|\b172\.(?:[12][0-9]|3[01]))"
    r"(?:\.(?:25[0-5]|2[0-4][0-9]|1?[0-9]?[0-9])){2}"
    r")(?![0-9])"
)
BANNED = re.compile(
    r"(?<![a-z])(?:n[s|f]\s*w?|porn(?:ographic)?|nsfw|explicit(?:ly)?|"
    r"adult\b|er(?:o|o)t(?:ic|ica)|x rated|x-rated|xxx)(?![a-z])",
    re.I,
)

ROLES = ("entrance", "exit", "micro", "interactive", "loop", "ambient",
         "expressive")
SHAPE_ROLES = ("entrance", "exit")
RESPONSIVE_ROLES = ("entrance", "exit", "micro", "interactive")
STATE_ROLES = ("entrance", "exit")

LAW_NAMES = {
    "S1": "easing_shape_role_mismatch",
    "S2": "duration_role_over_cap",
    "S3": "loop_survives_reduce",
    "S4": "interactive_latency_over_budget",
    "S5": "reduced_state_loss",
    "S6": "role_missing_or_unknown",
    "U1": "unresolvable_field",
    "A1": "duplicate_animation_name",
    "A2": "easing_curve_aliased",
    "A3": "overshoot_on_short_motion",
    "A4": "sub_responsive",
    "A5": "no_reduced_fallback",
}
ERROR_LAWS = ("S1", "S2", "S3", "S4", "S5", "S6", "U1")
ADVISORY_LAWS = ("A1", "A2", "A3", "A4", "A5")

EXPLAIN = {
    "S1": "entrances decelerate (front-loaded), exits accelerate (back-loaded); "
          "output progress at 50% of elapsed time is the discriminator, so a "
          "named token and a raw cubic-bezier are graded identically",
    "S2": "a duration legal in general is illegal for its role; Material 3 "
          "publishes short<=200ms, medium<=400ms, long<=600ms, <=1000ms",
    "S3": "a reduce block that leaves iteration infinite still loops; WCAG 2.2.2 "
          "addresses moving content lasting more than 5 seconds",
    "S4": "NN/g: 1.0s is the limit for keeping the user's flow of thought "
          "uninterrupted, and delay counts toward it",
    "S5": "animation:none leaves the element at its BASE style; if that base is "
          "opacity 0, the fallback hid the content",
    "S6": "without a role no per-role cap applies, and an ungradeable entry must "
          "not read as a pass",
    "U1": "unresolved input must never read as clean",
    "A5": "WCAG requires no per-transition reduction, so absence for a non-loop "
          "is a gap, not a violation",
}

NUM_RE = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)$")
TIME_RE = re.compile(r"^([+-]?(?:\d+\.?\d*|\.\d+))\s*(ms|s)?$", re.I)
BEZIER_RE = re.compile(
    r"^cubic-bezier\(\s*([^,()]*?)\s*,\s*([^,()]*?)\s*,\s*([^,()]*?)\s*,"
    r"\s*([^()]*?)\s*\)$", re.I)
STEPS_RE = re.compile(r"^(steps|jump-start|jump-end|jump-none|jump-both)\b",
                      re.I)
KEYWORD_CURVES = {
    "linear": (0.0, 0.0, 1.0, 1.0),
    "ease": (0.25, 0.1, 0.25, 1.0),
    "ease-in": (0.42, 0.0, 1.0, 1.0),
    "ease-out": (0.0, 0.0, 0.58, 1.0),
    "ease-in-out": (0.42, 0.0, 0.58, 1.0),
}
STOP_WORDS = ("none", "off", "disabled", "stop")
STATE_KEYS = ("end_state", "endState", "final", "sets", "static")


class Boundary(Exception):
    """rc-3 refusal; the message never echoes the offending value."""


class InputError(Exception):
    """rc-2 input law."""


# ---------------------------------------------------------------- boundary

def guard_text(label: str, value: str) -> None:
    if LAN.search(value):
        raise Boundary(f"{label} contains a raw RFC1918 address")
    if BANNED.search(value):
        raise Boundary(f"{label} matches banned explicit vocabulary [redacted]")


def guard_path(label: str, raw: str) -> Path:
    p = Path(str(raw).strip())
    joined = "/".join(x.lower() for x in p.parts)
    for marker in PROTECTED_MARKERS:
        if marker in joined:
            raise Boundary(f"{label} points into a protected tree")
    if LAN.search(p.name.lower()):
        raise Boundary(f"{label} path segment is a raw RFC1918 address")
    return p


# -------------------------------------------------------------- value model

def unwrap(raw):
    """A bare value, a DTCG {"$value": ...} box or a {"value": ...} box. A dict
    with neither key (a reduced block, an end-state map) passes through as-is:
    collapsing it to None would read every declared fallback as absent."""
    if isinstance(raw, dict):
        for key in ("$value", "value"):
            if key in raw:
                return unwrap(raw[key])
        return raw
    return raw


def as_ms(raw) -> Tuple[Optional[float], str]:
    """Milliseconds, or (None, reason). Never guesses a unit."""
    v = unwrap(raw)
    if v is None:
        return (None, "absent or not a value")
    if isinstance(v, bool):
        return (None, "is a boolean")
    if isinstance(v, (int, float)):
        return (float(v), "")
    if not isinstance(v, str):
        return (None, f"is a {type(v).__name__}")
    m = TIME_RE.match(v.strip())
    if not m:
        return (None, f"{v!r} is not a time")
    n = float(m.group(1))
    return (n * 1000.0 if (m.group(2) or "").lower() == "s" else n, "")


def as_iteration(raw) -> Tuple[Optional[object], str]:
    """``int``/``float``, ``"infinite"``, or (None, reason)."""
    v = unwrap(raw)
    if v is None:
        return (None, "absent")
    if isinstance(v, bool):
        return (None, "is a boolean")
    if isinstance(v, str):
        low = v.strip().lower()
        if low in ("infinite", "loop", "forever"):
            return ("infinite", "")
        if NUM_RE.match(low):
            v = float(low)
        else:
            return (None, f"{v!r} is neither a count nor infinite")
    if isinstance(v, (int, float)):
        if float(v) <= 0:
            return (None, f"{v} is not a positive count")
        return (int(v) if float(v).is_integer() else float(v), "")
    return (None, f"is a {type(v).__name__}")


# ------------------------------------------------------------- easing model

def bezier_x(curve: Tuple[float, ...], t: float) -> float:
    x1, _, x2, _ = curve
    u = 1.0 - t
    return 3.0 * u * u * t * x1 + 3.0 * u * t * t * x2 + t * t * t


def bezier_y(curve: Tuple[float, ...], t: float) -> float:
    _, y1, _, y2 = curve
    u = 1.0 - t
    return 3.0 * u * u * t * y1 + 3.0 * u * t * t * y2 + t * t * t


def bezier_progress(curve: Tuple[float, ...]) -> float:
    """Output progress at 50% of elapsed time.

    x(t) is monotone on [0,1] whenever x1,x2 are in [0,1] (enforced before this
    is called), so bisection converges. Sampling a fixed t is WRONG: at t=0.5 the
    curve (0,0,0,1) and (0.42,0,0.58,1) sit at unrelated outputs, and the
    generator's own midpoint is time, not parameter. 60 halvings is exact to 1e-9
    and fully deterministic (no clock, no RNG).
    """
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2.0
        if bezier_x(curve, mid) < 0.5:
            lo = mid
        else:
            hi = mid
    return bezier_y(curve, (lo + hi) / 2.0)


def bezier_overshoot(curve: Tuple[float, ...], steps: int = 200) -> bool:
    """True when the curve leaves [0,1] in output. Only x1/x2 are restricted, so
    y can exceed 1 (css-easing-1 2.2) — that is how overshoot exists."""
    for i in range(steps + 1):
        y = bezier_y(curve, i / float(steps))
        if y < -1e-9 or y > 1.0 + 1e-9:
            return True
    return False


def shape_of(progress: Optional[float], eps: float) -> str:
    if progress is None:
        return "unknown"
    if progress > 0.5 + eps:
        return "front-loaded"
    if progress < 0.5 - eps:
        return "back-loaded"
    return "symmetric"


def resolve_easing(raw, easings: Dict[str, str]
                   ) -> Tuple[Optional[dict], str]:
    """{kind, source, curve, progress, overshoot} or (None, reason)."""
    v = unwrap(raw)
    if v is None:
        return (None, "absent or not a value")
    if not isinstance(v, str):
        return (None, f"is a {type(v).__name__}")
    text = v.strip()
    low = text.lower()
    tokenized = False
    if not low.startswith("cubic-bezier(") and low not in KEYWORD_CURVES \
            and not STEPS_RE.match(low):
        target = easings.get(low)
        if target is None:
            return (None, f"token {low!r} is not declared in this file's "
                          f"easings[]")
        text, low, tokenized = target.strip(), target.strip().lower(), True
    if STEPS_RE.match(low):
        return ({"kind": "stepped", "source": text, "curve": None,
                 "progress": None, "overshoot": False, "tokenized": tokenized},
                "")
    if low in KEYWORD_CURVES:
        curve = KEYWORD_CURVES[low]
        return ({"kind": "keyword", "source": text, "curve": curve,
                 "progress": bezier_progress(curve),
                 "overshoot": bezier_overshoot(curve),
                 "tokenized": tokenized}, "")
    m = BEZIER_RE.match(low)
    if not m:
        return (None, f"{v!r} is not cubic-bezier(), steps() or a keyword")
    nums: List[float] = []
    for g in m.groups():
        if not NUM_RE.match(g.strip()):
            return (None, f"{v!r} has a non-numeric control point {g!r}")
        nums.append(float(g))
    x1, y1, x2, y2 = nums
    if not (0.0 <= x1 <= 1.0 and 0.0 <= x2 <= 1.0):
        return (None, f"{v!r} has an x control point outside [0,1], which "
                      f"css-easing-1 forbids")
    curve = (x1, y1, x2, y2)
    return ({"kind": "bezier", "source": text, "curve": curve,
             "progress": bezier_progress(curve),
             "overshoot": bezier_overshoot(curve),
             "tokenized": tokenized}, "")


# ------------------------------------------------------------ fallback model

def looping_role(role: Optional[str], iteration) -> bool:
    return iteration == "infinite" or role in ("loop", "ambient")


def reduced_declares_stop(red: dict) -> bool:
    dur, _ = as_ms(red.get("duration_ms", red.get("duration")))
    if dur is not None and dur <= 0.0:
        return True
    raw = unwrap(red.get("iteration", red.get("iteration_count")))
    if isinstance(raw, (int, float)) and not isinstance(raw, bool) and raw <= 0:
        return True
    for key in ("animation", "transition", "motion", "effect", "animation_name"):
        if str(unwrap(red.get(key)) or "").strip().lower() in STOP_WORDS:
            return True
    for key in ("stop", "disabled", "no_motion"):
        if unwrap(red.get(key)) is True:
            return True
    return False


def reduced_state(red: dict) -> Optional[dict]:
    for key in STATE_KEYS:
        box = unwrap(red.get(key))
        if isinstance(box, dict) and box:
            return box
    if unwrap(red.get("visible")) is True:
        return {"__visible__": True}
    return None


def moving_props(spec) -> List[str]:
    props = unwrap(spec.get("properties", spec.get("property"))) or []
    if isinstance(props, str):
        props = [props]
    if not isinstance(props, list):
        return []
    out = []
    for p in props:
        low = str(p).strip().lower()
        if low.startswith("opacity") or low.startswith("transform"):
            out.append(low)
    return out


# ------------------------------------------------------------------- grading

def grade_one(spec: dict, index: int, file_name: str, table: Dict[str, str],
              args) -> Tuple[List[dict], dict, dict]:
    findings: List[dict] = []
    name = str(unwrap(spec.get("name")) or "").strip()
    group = file_name
    if not name:
        raise InputError(f"{group}: animations[{index}] declares no name")

    def add(law: str, message: str, severity: str) -> None:
        findings.append({"law": law, "name": LAW_NAMES[law],
                         "severity": severity, "group": group, "token": name,
                         "message": message})

    row = {"file": file_name, "index": index, "name": name, "role": "MISSING",
           "duration_ms": None, "delay_ms": 0.0, "iteration": None,
           "easing": None, "easing_kind": None, "shape": "\u2014",
           "progress": None, "overshoot": False, "reduced": "absent",
           "resolvable": True}

    role_raw = unwrap(spec.get("role"))
    role = str(role_raw).strip().lower() if isinstance(role_raw, str) else None
    row["role"] = role or ("MISSING" if role_raw is None else "INVALID")
    if role is None:
        add("S6", "no role declared, so no per-role duration cap applies",
            "error")
    elif role not in ROLES:
        add("S6", f"role {role!r} is outside the graded vocabulary "
                  f"{list(ROLES)}", "error")
        role = None

    dur, why = as_ms(spec.get("duration_ms", spec.get("duration")))
    if dur is None:
        add("U1", f"duration unresolvable: {why}", "error")
        row["resolvable"] = False
    else:
        row["duration_ms"] = dur
        if dur <= 0 and not looping_role(role, 1):
            add("U1", f"duration_ms {dur:g} moves nothing for role "
                      f"{role or 'ungraded'}", "error")

    delay_raw = spec.get("delay_ms", spec.get("delay"))
    delay, why = as_ms(delay_raw)
    if delay is None:
        if delay_raw is not None:
            add("U1", f"delay unresolvable: {why}", "error")
            row["resolvable"] = False
        delay = 0.0
    row["delay_ms"] = delay

    it_raw = spec.get("iteration", spec.get("iteration_count"))
    it, itwhy = as_iteration(it_raw)
    if it is None:
        if it_raw is not None:
            add("U1", f"iteration unresolvable: {itwhy}", "error")
            row["resolvable"] = False
        it = 1
    row["iteration"] = it

    if spec.get("easing") is None:
        add("U1", "no easing declared; the curve the generator will emit is "
                  "unknown to this audit", "error")
        row["resolvable"] = False
    else:
        eas, why = resolve_easing(spec.get("easing"), table)
        if eas is None:
            add("U1", f"easing unresolvable: {why}", "error")
            row["resolvable"] = False
        else:
            row["easing"] = eas["source"]
            row["easing_kind"] = ("token" if eas["tokenized"] else eas["kind"])
            row["overshoot"] = bool(eas["overshoot"])
            if eas["kind"] == "stepped":
                row["shape"] = "stepped-exempt"
            else:
                row["progress"] = round(float(eas["progress"]), 6)
                row["shape"] = shape_of(eas["progress"], args.shape_eps)
            if eas["kind"] != "stepped":
                row["curve"] = ",".join(f"{c:g}" for c in (eas["curve"] or ()))

    # S1 — curve shape vs semantic role
    if role in SHAPE_ROLES and row["shape"] not in ("—", "stepped-exempt"):
        want = "front-loaded" if role == "entrance" else "back-loaded"
        if row["shape"] not in (want, "symmetric"):
            add("S1", f"role {role} wants a {want} curve; {row['easing']} is "
                      f"{row['shape']} (output progress at 50% time = "
                      f"{row['progress']:.4f})", "error")

    # S2 — per-role duration cap
    if role is not None and dur is not None:
        cap = getattr(args, "cap_" + role, None)
        if cap is not None and dur > cap + 1e-9:
            add("S2", f"{dur:g}ms for role {role} exceeds its cap of "
                      f"{cap:g}ms", "error")

    # S4 / A4 — post-input wall clock
    if role in RESPONSIVE_ROLES and dur is not None:
        total = delay + dur
        if total > args.responsive_ms + 1e-9:
            add("S4", f"delay {delay:g}ms + duration {dur:g}ms = {total:g}ms of "
                      f"wall clock after the user acted, over "
                      f"--responsive-ms {args.responsive_ms:g}", "error")
        if delay > args.sub_responsive_ms + 1e-9:
            add("A4", f"nothing moves for {delay:g}ms after the user acted "
                      f"(past the ~{args.sub_responsive_ms:g}ms instantaneous "
                      f"window): the response reads as lag, not as motion",
                "advisory")

    # A3 — overshoot nobody can see
    if row["overshoot"] and dur is not None and dur < args.overshoot_ms:
        add("A3", f"{row['easing']} overshoots [0,1] on a {dur:g}ms entry: the "
                  f"bounce is not perceivable under {args.overshoot_ms:g}ms",
            "advisory")

    # S3 / S5 / A5 — the fallback
    looping = looping_role(role, it)
    red_present = "reduced" in spec
    red_raw = unwrap(spec.get("reduced"))
    if not red_present or red_raw is None:
        row["reduced"] = "absent"
        if looping:
            add("S3", f"loops ({'iteration infinite' if it == 'infinite' else 'role ' + str(role)}) "
                      "with no reduced fallback declared", "error")
        else:
            add("A5", "no reduced fallback declared: reduced-motion users see "
                      "the full animation", "advisory")
    elif not isinstance(red_raw, dict):
        row["reduced"] = "invalid"
        add("U1", "reduced is present but is not an object of overrides",
            "error")
        row["resolvable"] = False
    else:
        row["reduced"] = "declared"
        stop = reduced_declares_stop(red_raw)
        rit, _ = as_iteration(red_raw.get("iteration",
                                         red_raw.get("iteration_count")))
        rdur, _ = as_ms(red_raw.get("duration_ms", red_raw.get("duration")))
        if looping:
            if rit == "infinite":
                add("S3", "the reduced fallback sets iteration to \"infinite\": "
                          "the loop the fallback exists to stop still loops",
                    "error")
            elif rit is None and not stop and (rdur is None or rdur > 0.0):
                add("S3", "the reduced fallback overrides no iteration count and "
                          "declares no stop form, so \"infinite\" survives "
                          "(the near-zero-duration trap: a 0.01ms animation that "
                          "still repeats forever)", "error")
        props = moving_props(spec)
        state = reduced_state(red_raw)
        if stop and props and state is None:
            add("S5", "the fallback stops the motion but declares no end state, "
                      f"so the element keeps its base style ({', '.join(props[:3])}) "
                      "— for an entrance that is the hidden pre-animation state",
                "error")
        if isinstance(state, dict) and "__visible__" not in state:
            vis = unwrap(state.get("opacity"))
            if vis is not None and str(vis).strip().lower() in (
                    "0", "0.0", "0.00", "0%", "0s"):
                add("S5", "the fallback's declared end state keeps opacity 0: "
                          "reduced-motion users are shown nothing", "error")

    return findings, row, {"looping": looping,
                           "stepped": row["shape"] == "stepped-exempt"}


# -------------------------------------------------------------------- input

def parse_file(path: Path, strict: bool) -> Tuple[List[dict], dict]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise InputError(f"cannot read {path.name}: {exc.strerror}")
    guard_text(f"{path.name} content", text)
    try:
        doc = json.loads(text)
    except ValueError:
        if strict:
            raise InputError(f"{path.name} is not valid JSON")
        return [], {"skipped": 1}
    if not isinstance(doc, dict) or not isinstance(doc.get("animations"), list):
        if strict:
            raise InputError(f"{path.name} has no top-level animations list")
        return [], {"skipped": 1}
    table: Dict[str, str] = {}
    for tok in doc.get("easings") or []:
        if not isinstance(tok, dict):
            continue
        tname = unwrap(tok.get("name"))
        curve = unwrap(tok.get("curve", tok.get("value", tok.get("$value"))))
        if isinstance(tname, str) and isinstance(curve, str):
            table[tname.strip().lower()] = curve.strip()
    items = []
    for i, spec in enumerate(doc["animations"]):
        if not isinstance(spec, dict):
            raise InputError(f"{path.name}: animations[{i}] is not an object")
        items.append({"spec": spec, "index": i, "file": path.name,
                      "table": table})
    return items, {"skipped": 0, "tokens": len(table),
                   "name": path.name, "table": table}


def collect_and_load(args) -> Tuple[List[dict], dict]:
    named: List[Path] = []
    for raw in args.file:
        p = guard_path("--file", raw)
        if not p.is_file():
            raise InputError(f"--file {p.name} is not a readable file")
        named.append(p)
    walked: List[Path] = []
    for raw in args.root:
        root = guard_path("--root", raw)
        if not root.is_dir():
            raise InputError(f"--root {root.name} is not a directory")
        walked.extend(p for p in sorted(root.rglob("*.json"))
                      if p.is_file() and "__pycache__" not in p.parts)
    paths: List[Path] = []
    for p in named + walked:
        if p not in paths:
            paths.append(p)
    if not paths:
        raise InputError("no spec files selected (pass --file and/or --root)")
    entries: List[dict] = []
    census = {"files": 0, "skipped_not_motion": 0, "easing_tokens": 0}
    tables: Dict[str, Dict[str, str]] = {}
    for p in paths:
        strict = p in named
        items, info = parse_file(p, strict)
        if not items:
            census["skipped_not_motion"] += 1
            continue
        census["files"] += 1
        census["easing_tokens"] += info.get("tokens", 0)
        tables[p.name] = info.get("table", {})
        entries.extend(items)
    if not entries:
        raise InputError("no file selected declared a non-empty animations list")
    args._tables = tables
    args._census = census
    return entries, census


# -------------------------------------------------------------------- report

def build_report(entries: List[dict], args) -> dict:
    findings: List[dict] = []
    rows: List[dict] = []
    looping = stepped = 0
    for item in entries:
        f, row, flags = grade_one(item["spec"], item["index"], item["file"],
                                  item["table"], args)
        findings.extend(f)
        rows.append(row)
        looping += 1 if flags["looping"] else 0
        stepped += 1 if flags["stepped"] else 0

    per_name: Dict[str, int] = {}
    for r in rows:
        per_name[r["name"]] = per_name.get(r["name"], 0) + 1
    for n in sorted(per_name):
        if per_name[n] > 1:
            findings.append({
                "law": "A1", "name": LAW_NAMES["A1"], "severity": "advisory",
                "group": "spec entries", "token": n,
                "message": f"{per_name[n]} entries share the name {n!r}; a "
                           f"generator keyed by name emits one and drops the "
                           f"rest"})

    for fname in sorted(args._tables):
        by_value: Dict[str, List[str]] = {}
        for tname, curve in sorted(args._tables[fname].items()):
            by_value.setdefault(curve.lower().replace(" ", ""), []).append(tname)
        for norm in sorted(by_value):
            owners = sorted(by_value[norm])
            if len(owners) < 2:
                continue
            findings.append({
                "law": "A2", "name": LAW_NAMES["A2"], "severity": "advisory",
                "group": fname, "token": owners[0],
                "message": f"easing tokens {', '.join(owners)} all resolve to "
                           f"{norm}: the vocabulary has drifted, the motion has "
                           f"not"})

    findings.sort(key=lambda f: (f["law"], f["group"], f["token"],
                                 f["message"]))
    by_law = {law: sum(1 for f in findings if f["law"] == law)
              for law in ERROR_LAWS + ADVISORY_LAWS}
    errors = sum(1 for f in findings if f["severity"] == "error")
    advisories = len(findings) - errors
    return {
        "schema": SCHEMA,
        "tool": TOOL,
        "knobs": {**{f"cap_{r}": getattr(args, f"cap_{r}") for r in ROLES},
                  "responsive_ms": args.responsive_ms,
                  "sub_responsive_ms": args.sub_responsive_ms,
                  "overshoot_ms": args.overshoot_ms,
                  "shape_eps": args.shape_eps,
                  "strict_advisories": bool(args.strict_advisories)},
        "entries": rows,
        "findings": findings,
        "counts": {
            **args._census,
            "animations": len(rows),
            "looping": looping,
            "stepped_easing_exempt": stepped,
            "reduced_declared": sum(1 for r in rows
                                    if r["reduced"] == "declared"),
            "errors": errors,
            "advisories": advisories,
            "by_law": by_law,
        },
        "ok": errors == 0 and not (args.strict_advisories and advisories),
    }


def render_md(rep: dict) -> str:
    c, k = rep["counts"], rep["knobs"]
    lines = [
        "# Motion spec — per-role duration caps and reduced-motion equivalence",
        "",
        f"Schema `{rep['schema']}` · tool `{rep['tool']}`",
        "",
        f"- files: **{c['files']}** (non-motion JSON skipped "
        f"{c['skipped_not_motion']}) · easing tokens: "
        f"{c['easing_tokens']} · entries: **{c['animations']}**",
        f"- looping: {c['looping']} · stepped-easing exempt: "
        f"{c['stepped_easing_exempt']} · reduced declared: "
        f"{c['reduced_declared']}",
        f"- errors: **{c['errors']}** · advisories: **{c['advisories']}**",
        f"- caps ms: entrance={k['cap_entrance']} exit={k['cap_exit']} "
        f"micro={k['cap_micro']} interactive={k['cap_interactive']} "
        f"expressive={k['cap_expressive']} loop={k['cap_loop']} "
        f"ambient={k['cap_ambient']}",
        f"- responsiveness: hard {k['responsive_ms']}ms (S4), advisory at "
        f"{k['sub_responsive_ms']}ms (A4), overshoot window "
        f"{k['overshoot_ms']}ms (A3), shape eps {k['shape_eps']}",
        "",
        "## Entries",
        "",
        "| file | entry | role | ms | delay ms | easing | kind | shape "
        "| progress@50% | iteration | reduced |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rep["entries"]:
        dur = "—" if r["duration_ms"] is None else f"{r['duration_ms']:g}"
        prog = "—" if r["progress"] is None else f"{r['progress']:.4f}"
        lines.append(
            f"| {r['file']} | {r['name']} | {r['role']} | {dur} "
            f"| {r['delay_ms']:g} | {r['easing'] or '—'} "
            f"| {r['easing_kind'] or '—'} | {r['shape']} | {prog} "
            f"| {r['iteration']} | {r['reduced']} |")
    lines += ["", "## Findings", ""]
    if not rep["findings"]:
        lines.append("No findings.")
    else:
        lines.append("| law | severity | scope | entry | message |")
        lines.append("|---|---|---|---|---|")
        for f in rep["findings"]:
            lines.append(f"| {f['law']} {f['name']} | {f['severity']} "
                         f"| {f['group']} | {f['token']} | {f['message']} |")
    lines += ["", "## Law census", "", "| law | hits |", "|---|---|"]
    for law in ERROR_LAWS + ADVISORY_LAWS:
        lines.append(f"| {law} {LAW_NAMES[law]} | {c['by_law'][law]} |")
    lines += ["", "## Not audited (disclosed)", "",
              "- **Cascade.** Which of two competing rules wins is W326's axis; "
              "a token file has no cascade to resolve.",
              "- **Which properties reflow.** W356 owns pipeline cost; here "
              "`properties` is read only to decide whether a hidden base style "
              "exists (S5).",
              "- **The generated CSS.** Nothing here proves the emitter honoured "
              "the fallback; this grades the declaration. Run W323/W367 on the "
              "output for the stylesheet-side contract.",
              "- **Stepped easing shape.** `steps(n)` has no midpoint progress, "
              "so S1 exempts it and the exemption is counted, not hidden.",
              "- **The essential-animation exemption** (WCAG 2.2 SC 2.3.3) is a "
              "human judgement; no law here claims an SC number.",
              "- **Per-cycle loop budget.** loop/ambient are uncapped by default "
              "(`--cap-loop`, `--cap-ambient` open it); total wall-clock loop "
              "arithmetic is W367 RM4's axis.",
              ""]
    return "\n".join(lines)


def atomic_write(path: Path, text: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog=TOOL,
        description="Audit a JSON motion spec for per-role duration caps, "
                    "easing-curve shape and reduced-fallback equivalence "
                    "(offline, stdlib).")
    ap.add_argument("--file", action="append", default=[],
                    help="a spec to grade; not being a motion spec is rc 2")
    ap.add_argument("--root", action="append", default=[],
                    help="tree to walk for *.json motion specs")
    ap.add_argument("--cap-entrance", type=float, default=500.0,
                    help="S2 entrance cap (default 500 = M3 long2)")
    ap.add_argument("--cap-exit", type=float, default=400.0,
                    help="S2 exit cap (default 400 = M3 medium4)")
    ap.add_argument("--cap-micro", type=float, default=200.0,
                    help="S2 micro cap (default 200 = M3 short4)")
    ap.add_argument("--cap-interactive", type=float, default=200.0,
                    help="S2 interactive cap (default 200 = M3 short4)")
    ap.add_argument("--cap-expressive", type=float, default=1000.0,
                    help="S2 expressive cap (default 1000 = M3 extra-long4)")
    ap.add_argument("--cap-loop", type=float, default=None,
                    help="optional per-cycle cap for role loop (default off)")
    ap.add_argument("--cap-ambient", type=float, default=None,
                    help="optional per-cycle cap for role ambient (off)")
    ap.add_argument("--responsive-ms", type=float, default=1000.0,
                    help="S4 hard bound on delay+duration after input "
                         "(default 1000 = NN/g 1.0s)")
    ap.add_argument("--sub-responsive-ms", type=float, default=100.0,
                    help="A4 advisory bound on onset lag (delay alone, "
                         "default 100 = NN/g 0.1s)")
    ap.add_argument("--overshoot-ms", type=float, default=200.0,
                    help="A3: below this duration an overshoot is wasted "
                         "(default 200)")
    ap.add_argument("--shape-eps", type=float, default=0.02,
                    help="S1 midpoint tolerance for front/back-loaded "
                         "(default 0.02)")
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--explain", choices=sorted(LAW_NAMES), metavar="LAW",
                    help="print one law's rationale and exit 0")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--quiet", action="store_true")
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.explain:
        print(f"{args.explain} {LAW_NAMES[args.explain]}")
        print(EXPLAIN.get(args.explain, "rationale recorded in the header only"))
        return 0
    try:
        for knob in ("cap_entrance", "cap_exit", "cap_micro",
                     "cap_interactive", "cap_expressive", "cap_loop",
                     "cap_ambient", "responsive_ms", "sub_responsive_ms",
                     "overshoot_ms"):
            val = getattr(args, knob)
            if val is not None and val <= 0:
                raise InputError(f"--{knob.replace('_', '-')} must be positive")
        if not 0.0 <= args.shape_eps < 0.5:
            raise InputError("--shape-eps must be in [0, 0.5)")
        # Output paths are boundary-checked first: a protected destination
        # refuses the run before any file is read or graded.
        json_out = guard_path("--json-out", args.json_out) if args.json_out else None
        md_out = guard_path("--md-out", args.md_out) if args.md_out else None
        entries, _ = collect_and_load(args)
        rep = build_report(entries, args)
    except Boundary as exc:
        print(f"{TOOL}: boundary law: {exc}", file=sys.stderr)
        return 3
    except InputError as exc:
        print(f"{TOOL}: input law: {exc}", file=sys.stderr)
        return 2

    if json_out is not None:
        atomic_write(json_out, json.dumps(rep, indent=2, sort_keys=True) + "\n")
    if md_out is not None:
        atomic_write(md_out, render_md(rep))
    if not args.quiet:
        print(render_md(rep))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
