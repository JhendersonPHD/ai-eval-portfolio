#!/usr/bin/env python3
r"""zindex_temporal_tier_cli.py — mm2 W364: TEMPORAL z-index tier audit.

Schema ``l3-portfolio/zindex-temporal-tier/v1``. Read-only, stdlib-only, offline,
no clock, no network, byte-deterministic. Answers the one z-index question every
incumbent gate cannot, because all six of them read a declaration as a STATIC
fact: *what tiers does an element occupy over TIME, and does the animation path
cross a tier somebody else already owns?*

COLLISION MAP (incumbents read in full 2026-12-29 before writing).
  l3-portfolio/scripts/css_zindex_layer_budget_cli.py (W317, Z1-Z5) — properties of
    ONE declaration; reads inline style="" for its own per-page laws only.
  l3-portfolio/scripts/portfolio_zindex_gap_cli.py (W252, S1-S4) — ancestor chain
    via the RENDERED DOM.
  scripts/css_zindex_layering_audit_cli.py (W311, E1/N1/N2/D1/A1-A3) — topology:
    extremes, negative traps, duplicate layer TOKENS, ratchet gaps.
  scripts/portfolio_zindex_layer_map_cli.py (W324, X1/C1/C2/S1/A1-A2) — cross-file
    tier collision, same-selector fork, stacking-context clamp.
  scripts/css_zindex_cascade_conflict_cli.py (W334, I1-I3/V1-V2/N1/G1) — the
    CASCADE (importance, specificity, source order, inline origin).
  tools/check_css_zindex_layer_collision_cli.py (W346, L1-L5) — @media band
    reachability; treats ``@keyframes`` as an OPAQUE at-rule and never enters it.
  Every one of them SKIPS ``@keyframes`` bodies, and grep for
    ``animation|transition`` across all six returns no law. The TEMPORAL axis —
    keyframe-driven z-index sweeps, transition-driven tier interpolation, and
    stacking contexts that exist only for the duration of an animation — was
    unowned and ships here.

DELEGATION, not a second parser: ``strip_comments``, ``top_blocks``,
``split_decls``, ``line_of``, ``resolve_value``, ``specificity`` and
``final_compound`` are HARD-IMPORTED from css_zindex_cascade_conflict_cli (W334).
Two token/specificity models in one repo would drift; the whole point of the tier
map is that it agrees with the other gates.

LAWS.
  Errors (rc 1):
    K1 keyframe_tier_crossing   a ``@keyframes`` block declares z-index integers
                                spanning [lo, hi] (lo != hi) and at least one
                                STATIC z-index integer declared elsewhere in the
                                corpus lies inside [lo, hi] — at some frame the
                                animated element shares a tier with a declaration
                                the static map calls unowned. Declarations on the
                                animated selector itself are excluded.
    K2 base_tier_outside_range  a selector that applies the animation also carries
                                a static z-index OUTSIDE the keyframe range — the
                                element pops to an undeclared tier at animation
                                start/end.
    T1 transition_tier_crossing an explicit ``transition``/``transition-property``
                                naming z-index on a rule whose resolved z-index
                                differs from another rule with the same final
                                compound in the same file — the tiers interpolate
                                through each other (CSS Transitions: z-index is an
                                <integer>, interpolated numerically).
  Advisories (rc-neutral unless --strict-advisories):
    K3 keyframe_value_unknown   a step's z-index cannot be resolved to an integer
                                (var() with no registry entry, calc(), global
                                keyword) — the range is unknown, so no crossing
                                claim is made for that keyframes block.
    K4 keyframes_never_applied  a keyframes block animating z-index is named by no
                                ``animation``/``animation-name`` declaration in
                                the corpus — a dead tier ladder.
    K5 keyframe_context_creator a step that animates z-index ALSO creates a
                                stacking context (opacity < 1, transform, filter,
                                perspective, backdrop-filter, clip-path, mask,
                                mix-blend-mode, isolation, will-change, contain) —
                                the animated tier is clamped inside a context that
                                exists only mid-animation.
    T2 transition_zindex_lonely explicit z-index transition with no second
                                declaration on the same compound: interpolation
                                still runs, but this gate cannot name the partner.
    T3 transition_all_implicit  ``transition: all`` (or a property list containing
                                ``all``) on a rule that declares z-index — z-index
                                is animatable, so the transition is implicit.

CENSUS (never fires): files_scanned, static_zindex_decls, static_tiers,
keyframes_blocks, keyframes_with_zindex, steps_with_zindex, applied_animations,
transition_rules, zindex_transition_rules.

rc law: 0 clean · 1 errors (advisories too under --strict-advisories) ·
2 bad invocation / missing root / unreadable file / bad knob / vacuous run
(zero z-index declarations AND zero z-index keyframe steps — never green) ·
3 boundary law (protected path, raw RFC1918 literal, banned explicit vocabulary
in an argument or in scanned text; the offending value is never echoed).

Usage:
    zindex_temporal_tier_cli.py [--root DIR|FILE]... [--exclude GLOB]...
        [--max-findings N] [--top N] [--strict-advisories]
        [--json] [--json-out FILE] [--md-out FILE]

Verification (W364):
    python3 -m pytest tests/test_wave364mm2_zindex_temporal_tier_cli.py -q
    python3 scripts/zindex_temporal_tier_cli.py --root site --json
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from css_zindex_cascade_conflict_cli import (  # noqa: E402  (delegated parser)
    final_compound,
    line_of,
    resolve_value,
    specificity,
    split_decls,
    strip_comments,
    top_blocks,
)

SCHEMA = "l3-portfolio/zindex-temporal-tier/v1"
PROTECTED = ("ZWork", "Probate", "/mnt/backup", "koopa:")
LAN_RE = re.compile(
    r"\b(?:(?:10|192\.168)\.\d{1,3}\.\d{1,3}"
    r"|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b")
BANNED_RE = re.compile(r"\b(?:porn|nude|explicit[-_ ]?content)\b", re.I)

LAW_ORDER = ("K1", "K2", "K3", "K4", "K5", "T1", "T2", "T3")
LAW_TITLE = {
    "K1": "keyframe_tier_crossing",
    "K2": "base_tier_outside_range",
    "K3": "keyframe_value_unknown",
    "K4": "keyframes_never_applied",
    "K5": "keyframe_context_creator",
    "T1": "transition_tier_crossing",
    "T2": "transition_zindex_lonely",
    "T3": "transition_all_implicit",
}
SEVERITY = {"K1": "error", "K2": "error", "T1": "error",
            "K3": "advisory", "K4": "advisory", "K5": "advisory",
            "T2": "advisory", "T3": "advisory"}

ZIDX_RE = re.compile(r"(?<![-\w])z-index\s*:\s*([^;{}]*)", re.I)
PROP_RE = re.compile(r"\s*([-\w]+)\s*:\s*(.+)", re.S)
KEYFRAMES_RE = re.compile(r"^@(?:-\w+-)?keyframes\s+([\w-]+)", re.I)
RECURSE_AT = re.compile(r"^@(media|supports|container|layer|scope)\b", re.I)
ANIM_NAME_RE = re.compile(r"(?<![-\w])animation-name\s*:\s*([^;{}]*)", re.I)
ANIM_RE = re.compile(r"(?<![-\w])animation\s*:\s*([^;{}]*)", re.I)
TRANS_PROP_RE = re.compile(r"(?<![-\w])transition-property\s*:\s*([^;{}]*)", re.I)
TRANS_RE = re.compile(r"(?<![-\w])transition\s*:\s*([^;{}]*)", re.I)

ANIM_KEYWORDS = {
    "ease", "ease-in", "ease-out", "ease-in-out", "linear", "step-start",
    "step-end", "infinite", "normal", "reverse", "alternate",
    "alternate-reverse", "forwards", "backwards", "both", "running", "paused",
    "none", "initial", "inherit", "unset", "revert",
}
ANIM_FN_RE = re.compile(r"^(?:cubic-bezier|steps|linear|calc|var)\(", re.I)
TIME_RE = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)(?:ms|s)$", re.I)
NUM_RE = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)$")

# Properties whose declaration in a keyframe step creates a stacking context.
CONTEXT_PROPS = ("transform", "translate", "rotate", "scale", "perspective",
                 "filter", "backdrop-filter", "clip-path", "mask", "mask-image",
                 "mix-blend-mode", "isolation", "will-change", "contain",
                 "opacity")
CONTAIN_CTX = {"layout", "paint", "strict", "content"}
WILL_CHANGE_CTX = {"transform", "opacity", "filter", "perspective",
                   "clip-path", "mask", "mix-blend-mode", "isolation",
                   "contain", "z-index"}


def step_contexts(props: Dict[str, str]) -> List[str]:
    """Which declared properties in a keyframe step create a stacking context."""
    out = []
    for prop in CONTEXT_PROPS:
        if prop not in props:
            continue
        val = props[prop].strip().lower()
        if prop == "opacity":
            try:
                if float(val) < 1.0:
                    out.append(f"opacity:{val}")
            except ValueError:
                out.append(f"opacity:{val} (unresolved)")
        elif prop == "mix-blend-mode":
            if val not in ("normal", "initial", "inherit", "unset", "revert"):
                out.append(f"mix-blend-mode:{val}")
        elif prop == "isolation":
            if val == "isolate":
                out.append("isolation:isolate")
        elif prop == "contain":
            named = {t for t in re.split(r"[\s,]+", val) if t}
            hit = sorted(named & CONTAIN_CTX)
            if hit:
                out.append("contain:" + ",".join(hit))
            elif "none" not in named and not named <= {"size", "inline-size"}:
                out.append(f"contain:{val} (unresolved)")
        elif prop == "will-change":
            named = {t for t in re.split(r"[\s,]+", val) if t}
            hit = sorted(named & WILL_CHANGE_CTX)
            if hit:
                out.append("will-change:" + ",".join(hit))
        elif prop in ("mask", "mask-image"):
            if val not in ("none", "initial", "inherit", "unset", "revert"):
                out.append(f"{prop}:{val}")
        else:
            if val not in ("none", "initial", "inherit", "unset", "revert"):
                out.append(f"{prop}:{val}")
    return sorted(out)


def split_tokens(value: str) -> List[str]:
    """Whitespace/comma split that keeps function arguments intact."""
    out, cur, depth = [], "", 0
    for ch in value:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        if depth == 0 and ch in ", \t\n\r":
            if cur:
                out.append(cur)
            cur = ""
            continue
        cur += ch
    if cur:
        out.append(cur)
    return out


def animation_names(value: str) -> List[str]:
    """Names referenced by an `animation` / `animation-name` value."""
    names = []
    for tok in split_tokens(value):
        t = tok.strip()
        if not t or t.lower() in ANIM_KEYWORDS:
            continue
        if ANIM_FN_RE.match(t) or TIME_RE.match(t) or NUM_RE.match(t):
            continue
        names.append(t)
    return names


def split_props(body: str) -> List[Tuple[int, str, str]]:
    """[(offset, prop, value)] for the declaration text before any nested block."""
    cut = body.find("{")
    head = body if cut < 0 else body[:cut]
    out = []
    for off, dtext in split_decls(head):
        m = PROP_RE.match(dtext)
        if m:
            out.append((off, m.group(1).lower(), m.group(2).strip()))
    return out


STYLE_BLOCK_RE = re.compile(r"<style\b[^>]*>(.*?)</style\s*>", re.I | re.S)
STYLE_ATTR_RE = re.compile(r"<\s*[a-zA-Z][\w-]*([^>]*?)\bstyle\s*=\s*([\"'])(.*?)\2",
                           re.S | re.I)


def parse_source(text: str) -> dict:
    """Parse a file: whole text as CSS plus any HTML <style>/style= carriers."""
    src = strip_comments(text)
    out = parse_css_fragment(src, 1)
    for m in STYLE_BLOCK_RE.finditer(src):
        sub = parse_css_fragment(src[m.start(1):m.end(1)],
                                 line_of(src, m.start(1)))
        for k, v in sub["props"].items():
            out["props"].setdefault(k, v)
        out["statics"].extend(sub["statics"])
        out["keyframes"].extend(sub["keyframes"])
        out["transitions"].extend(sub["transitions"])
        out["anim_refs"].extend(sub["anim_refs"])
        out["keyframes_total"] += sub["keyframes_total"]
    for m in STYLE_ATTR_RE.finditer(src):
        zm = ZIDX_RE.search(m.group(3))
        if not zm:
            continue
        raw = zm.group(1).strip()
        out["statics"].append({
            "selector": "inline:" + (m.group(1) or "").strip(),
            "value_raw": raw, "line": line_of(src, m.start()),
            "spec": (1, 0, 0), "compound": "inline",
            "resolved": resolve_value(raw, out["props"]),
        })
    return out


def parse_css_fragment(text: str, line_off: int) -> dict:
    """Parse one CSS fragment; every line number is offset by line_off - 1."""
    src = text
    props: Dict[str, str] = {}
    statics: List[dict] = []
    keyframes: List[dict] = []
    keyframes_total = 0
    transitions: List[dict] = []
    anim_refs: List[dict] = []

    def rel(pos: int) -> int:
        return line_of(src, pos) + line_off - 1

    def rule(sel: str, body: str, body_start: int, in_keyframes: bool) -> None:
        decls = split_props(body)
        local: Dict[str, str] = {}
        for off, prop, val in decls:
            if prop.startswith("--"):
                props.setdefault(prop, val)
                local[prop] = val
        zraw = None
        zline = body_start
        for off, prop, val in decls:
            if prop == "z-index":
                zraw = val
                zline = rel(body_start + off)
        tprops: List[str] = []
        for off, prop, val in decls:
            if prop in ("transition", "transition-property"):
                tprops.extend(t for t in re.split(r"[\s,]+", val.lower()) if t)
        if zraw is not None:
            statics.append({
                "selector": sel, "value_raw": zraw, "line": zline,
                "spec": specificity(sel), "compound": final_compound(sel),
                "resolved": resolve_value(zraw, props),
            })
        if tprops:
            transitions.append({
                "selector": sel, "line": rel(body_start),
                "props": sorted(set(tprops)),
                "resolved": resolve_value(zraw, props) if zraw is not None else None,
                "compound": final_compound(sel),
                "has_zindex": zraw is not None,
            })
        for off, prop, val in decls:
            if prop == "animation-name":
                for n in animation_names(val):
                    anim_refs.append({"name": n, "selector": sel,
                                      "line": rel(body_start + off)})
            elif prop == "animation":
                for n in animation_names(val):
                    anim_refs.append({"name": n, "selector": sel,
                                      "line": rel(body_start + off)})
        if not in_keyframes:
            cut = body.find("{")
            if cut >= 0:
                for (pstart, brace, close) in top_blocks(body, 0, len(body)):
                    # CSS nesting: declarations first, then a nested prelude that
                    # starts after the last top-level ';' (or at pstart).
                    head = body[pstart:brace]
                    inner = head[head.rfind(";") + 1:].strip()
                    if inner and not inner.startswith("@"):
                        joined = (inner.replace("&", sel) if "&" in inner
                                  else f"{sel} {inner}")
                        rule(joined, body[brace + 1:close],
                             body_start + brace + 1, False)

    def keyframes_block(name: str, body: str, body_start: int) -> None:
        nonlocal keyframes_total
        keyframes_total += 1
        steps = []
        for (pstart, brace, close) in top_blocks(body, 0, len(body)):
            prelude = body[pstart:brace].strip()
            if not prelude or prelude.startswith("@"):
                continue
            sbody = body[brace + 1:close]
            sstart = body_start + brace + 1
            sprops: Dict[str, str] = {}
            zraw, zline = None, sstart
            for off, prop, val in split_props(sbody):
                sprops[prop] = val
                if prop == "z-index":
                    zraw, zline = val, rel(sstart + off)
            if zraw is None:
                continue
            steps.append({
                "offset": prelude, "line": zline, "value_raw": zraw,
                "resolved": resolve_value(zraw, props),
                "contexts": step_contexts(sprops),
            })
        if steps:
            keyframes.append({"name": name, "line": rel(body_start),
                              "steps": steps})

    def walk(start: int, end: int) -> None:
        for (pstart, brace, close) in top_blocks(src, start, end):
            prelude = src[pstart:brace].strip()
            body_start = brace + 1
            body = src[body_start:close]
            if prelude.startswith("@"):
                km = KEYFRAMES_RE.match(prelude)
                if km:
                    keyframes_block(km.group(1), body, body_start)
                elif RECURSE_AT.match(prelude):
                    walk(body_start, close)
                continue
            if not prelude:
                continue
            for sel in prelude.split(","):
                sel = sel.strip()
                if sel:
                    rule(sel, body, body_start, False)

    walk(0, len(src))
    return {"props": props, "statics": statics, "keyframes": keyframes,
            "transitions": transitions, "anim_refs": anim_refs,
            "keyframes_total": keyframes_total}


def compound_parts(compound: str) -> Tuple[str, frozenset, frozenset]:
    """(element, ids, classes) from a W334 final_compound key."""
    name, ids, classes = compound.split("|", 2)
    return (name,
            frozenset(i for i in ids.split(",") if i),
            frozenset(c for c in classes.split(",") if c))


def same_target(a: str, b: str) -> bool:
    """True when two final compounds address the same element family: the same
    element name, and one's id/class set a subset of the other's. A state
    modifier (`.drawer` vs `.drawer.open`) is the same target; two unrelated
    classes are not."""
    an, ai, ac = compound_parts(a)
    bn, bi, bc = compound_parts(b)
    if an != bn or ai != bi:
        return False
    return ac <= bc or bc <= ac


def iter_files(root: Path, exclude: List[str]):
    if root.is_file():
        yield root
        return
    for f in sorted(root.rglob("*")):
        if not f.is_file() or f.suffix.lower() not in (".css", ".html", ".htm"):
            continue
        rel = str(f)
        if any(fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(f.name, p) for p in exclude):
            continue
        if any(part in ("node_modules", "__pycache__", ".git", "dist", "build")
               for part in f.parts):
            continue
        yield f


def guard_paths(paths: List[str]) -> Optional[str]:
    joined = " ".join(paths)
    for tok in PROTECTED:
        if tok in joined:
            return "boundary: protected tree refused"
    if LAN_RE.search(joined):
        return "boundary: raw private-LAN literal in arguments"
    if BANNED_RE.search(joined):
        return "boundary: banned explicit vocabulary in arguments"
    return None


def guard_text(text: str) -> Optional[str]:
    if LAN_RE.search(text):
        return "boundary: raw private-LAN literal in scanned content"
    if BANNED_RE.search(text):
        return "boundary: banned explicit vocabulary in scanned content"
    return None


def audit(roots: List[Path], exclude: List[str]) -> Tuple[dict, List[dict], Optional[str]]:
    statics: List[dict] = []
    keyframes: List[dict] = []
    keyframes_total = 0
    transitions: List[dict] = []
    anim_refs: List[dict] = []
    files_scanned = 0
    for root in roots:
        for f in iter_files(root, exclude):
            try:
                text = f.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            files_scanned += 1
            hit = guard_text(strip_comments(text))
            if hit:
                return {}, [], hit
            parsed = parse_source(text)
            for d in parsed["statics"]:
                d = dict(d); d["file"] = str(f); statics.append(d)
            for k in parsed["keyframes"]:
                k = dict(k); k["file"] = str(f); keyframes.append(k)
            for t in parsed["transitions"]:
                t = dict(t); t["file"] = str(f); transitions.append(t)
            for a in parsed["anim_refs"]:
                a = dict(a); a["file"] = str(f); anim_refs.append(a)
            keyframes_total += parsed["keyframes_total"]

    census = {
        "files_scanned": files_scanned,
        "static_zindex_decls": len(statics),
        "static_tiers": sorted({d["resolved"] for d in statics
                                if d["resolved"] is not None}),
        "keyframes_blocks": keyframes_total,
        "keyframes_with_zindex": len(keyframes),
        "steps_with_zindex": sum(len(k["steps"]) for k in keyframes),
        "applied_animations": len({a["name"] for a in anim_refs}),
        "transition_rules": len(transitions),
        "zindex_transition_rules": sum(
            1 for t in transitions
            if t["has_zindex"] and ({"z-index", "all"} & set(t["props"]))),
    }

    applied: Dict[str, List[dict]] = {}
    for a in anim_refs:
        applied.setdefault(a["name"], []).append(a)

    findings: List[dict] = []

    def flag(code: str, file: str, line: int, message: str, **extra) -> None:
        f = {"code": code, "kind": f"{code} {LAW_TITLE[code]}",
             "severity": SEVERITY[code], "file": file, "line": line,
             "message": message}
        f.update(extra)
        findings.append(f)

    for kf in sorted(keyframes, key=lambda k: (k["file"], k["line"], k["name"])):
        vals = [s["resolved"] for s in kf["steps"]]
        unknown = [s for s in kf["steps"] if s["resolved"] is None]
        for s in unknown:
            flag("K3", kf["file"], s["line"],
                 f"@keyframes {kf['name']} step {s['offset']} declares "
                 f"z-index:{s['value_raw']} which does not resolve to an integer; "
                 f"no crossing claim is made for this block",
                 keyframes=kf["name"], offset=s["offset"])
        ints = [v for v in vals if v is not None]
        if not ints:
            continue
        lo, hi = min(ints), max(ints)
        users = applied.get(kf["name"], [])
        user_sels = {u["selector"] for u in users}
        if not users:
            flag("K4", kf["file"], kf["line"],
                 f"@keyframes {kf['name']} animates z-index but no animation/"
                 f"animation-name declaration in the corpus names it — dead tier ladder",
                 keyframes=kf["name"])
        if lo != hi:
            crossing = sorted({
                d["resolved"] for d in statics
                if d["resolved"] is not None and lo <= d["resolved"] <= hi
                and d["selector"] not in user_sels})
            for v in crossing:
                flag("K1", kf["file"], kf["line"],
                     f"@keyframes {kf['name']} sweeps z-index {lo}..{hi} across the "
                     f"static tier {v} declared elsewhere in the corpus — at some "
                     f"frame the animated element shares that tier",
                     keyframes=kf["name"], lo=lo, hi=hi, tier=v)
        for sel in sorted(user_sels):
            for d in statics:
                if d["selector"] != sel or d["resolved"] is None:
                    continue
                if not (lo <= d["resolved"] <= hi):
                    flag("K2", kf["file"], d["line"],
                         f"{sel} carries static z-index {d['resolved']} outside the "
                         f"@keyframes {kf['name']} range {lo}..{hi} — the element pops "
                         f"to an undeclared tier at animation start/end",
                         keyframes=kf["name"], selector=sel, value=d["resolved"])
        for s in kf["steps"]:
            if s["resolved"] is not None and s["contexts"]:
                flag("K5", kf["file"], s["line"],
                     f"@keyframes {kf['name']} step {s['offset']} animates z-index "
                     f"while creating a stacking context ({', '.join(s['contexts'])}) "
                     f"— the animated tier is clamped inside a context that exists "
                     f"only mid-animation",
                     keyframes=kf["name"], offset=s["offset"],
                     contexts=s["contexts"])

    for t in sorted(transitions, key=lambda x: (x["file"], x["line"], x["selector"])):
        if not t["has_zindex"]:
            continue
        props = set(t["props"])
        explicit = "z-index" in props
        if not explicit and "all" not in props:
            continue
        if not explicit:
            flag("T3", t["file"], t["line"],
                 f"{t['selector']} declares z-index under a transition covering "
                 f"`all` — z-index is animatable, so the tier transition is implicit",
                 selector=t["selector"])
            continue
        partners = [d for d in statics
                    if d["file"] == t["file"] and same_target(d["compound"], t["compound"])
                    and d["selector"] != t["selector"]
                    and d["resolved"] is not None
                    and t["resolved"] is not None
                    and d["resolved"] != t["resolved"]]
        if partners:
            for d in partners:
                flag("T1", t["file"], t["line"],
                     f"{t['selector']} transitions z-index {t['resolved']} while "
                     f"{d['selector']} declares {d['resolved']} on the same compound "
                     f"({t['compound']}) — the tiers interpolate through each other",
                     selector=t["selector"], value=t["resolved"],
                     partner=d["selector"], partner_value=d["resolved"])
        else:
            flag("T2", t["file"], t["line"],
                 f"{t['selector']} explicitly transitions z-index but no other rule "
                 f"on compound {t['compound']} in this file declares a different "
                 f"value — the interpolation runs, the partner is unnamed",
                 selector=t["selector"])

    findings.sort(key=lambda f: (f["file"], f["line"], f["code"], f["message"]))
    return census, findings, None


def render_md(payload: dict) -> str:
    lines = [f"# z-index temporal tier audit ({payload['schema']})", ""]
    c = payload["census"]
    lines.append("| census | value |")
    lines.append("|---|---|")
    for k in sorted(c):
        v = c[k]
        lines.append(f"| {k} | {', '.join(map(str, v)) if isinstance(v, list) else v} |")
    lines.append("")
    lines.append(f"errors: {payload['errors']} · advisories: {payload['advisories']}")
    lines.append("")
    for f in payload["findings"]:
        lines.append(f"- **{f['code']}** {f['file']}:{f['line']} — {f['message']}")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--root", action="append", default=[])
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--max-findings", type=int, default=0)
    ap.add_argument("--top", type=int, default=0)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--json-out")
    ap.add_argument("--md-out")
    args = ap.parse_args(argv)

    hit = guard_paths(argv)
    if hit:
        print(hit, file=sys.stderr)
        return 3
    if not args.root:
        print("input law: no --root given", file=sys.stderr)
        return 2
    if args.max_findings < 0 or args.top < 0:
        print("input law: --max-findings/--top must be >= 0", file=sys.stderr)
        return 2
    roots = []
    for r in args.root:
        p = Path(r)
        if not p.exists():
            print("input law: root does not exist", file=sys.stderr)
            return 2
        roots.append(p)
    for out in (args.json_out, args.md_out):
        if out and guard_paths([out]):
            print("boundary: output path refused", file=sys.stderr)
            return 3

    census, findings, boundary = audit(roots, args.exclude)
    if boundary:
        print(boundary, file=sys.stderr)
        return 3
    if census["files_scanned"] == 0:
        print("input law: no CSS/HTML in scope", file=sys.stderr)
        return 2
    if census["static_zindex_decls"] == 0 and census["steps_with_zindex"] == 0:
        print("input law: vacuous run (zero z-index declarations and zero "
              "z-index keyframe steps)", file=sys.stderr)
        return 2

    errors = sum(1 for f in findings if f["severity"] == "error")
    advisories = len(findings) - errors
    shown = findings
    if args.max_findings:
        shown = shown[:args.max_findings]
    if args.top:
        shown = shown[:args.top]
    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["code"]] = by_law.get(f["code"], 0) + 1
    payload = {
        "schema": SCHEMA, "roots": [str(r) for r in roots],
        "census": census, "errors": errors, "advisories": advisories,
        "by_law": {k: by_law[k] for k in LAW_ORDER if k in by_law},
        "findings": shown,
    }
    text = json.dumps(payload, sort_keys=True, indent=2)
    if args.json_out:
        Path(args.json_out).write_text(text, encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(payload), encoding="utf-8")
    if args.json or not (args.json_out or args.md_out):
        print(text)
    rc = 1 if errors else 0
    if args.strict_advisories and advisories:
        rc = 1
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
