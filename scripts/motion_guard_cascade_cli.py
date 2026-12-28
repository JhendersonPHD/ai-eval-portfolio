#!/usr/bin/env python3
r"""motion_guard_cascade_cli.py — mm2 W326: does the reduce guard actually WIN?

Pure stdlib, offline, read-only except --json-out/--md-out. Audits `.css` sheets
and `<style>` blocks in `.html`/`.htm` for the prefers-reduced-motion story on
the ANIMATION/TRANSITION families — on the ONE axis every incumbent declines:
whether an EXISTING, matched guard can win the cascade. W254 states its own
blind spot in its header (read 2026-12-28): "Cascade/specificity/!important:
NOT AUDITED ... coverage is selector-EQUALITY". W275 owns that axis for
scroll-behavior only. No shipped law asks it of animation/transition stops.

COLLISION MAP (incumbents read first):
  l3-portfolio/scripts/portfolio_motion_pref_cli.py (W254): M1 per-selector
    guard EXISTENCE, M2 dead query, M3 clamp-without-stop, M4 dead block.
  l3-portfolio/scripts/portfolio_reduced_motion_cli.py (W275): scroll only.
  scripts/motion_uncontainable_cli.py (W313): SMIL/WAAPI/inline motion nothing
    can reach; its A1 reports inline motion, never the guard-vs-inline gap.
  tools/check_reduced_motion_rules.py (W221): query recognition + reset effect.
  Unowned, shipped here: WIN-ABILITY. A matched stop that loses the cascade
  still lets motion paint, and every equality-based audit scores it covered.

LAWS (coverage join = selector equality + blanket stop set, W254's model, so a
finding here reads "the guard you wrote cannot paint", never "no guard"):
  P1 no_guard_in_run        ERROR   run has ZERO reduce scopes while >=1
        non-gated motion start is visible to reduce users. One row per file;
        co-files W254 M1 at RUN granularity on purpose (W324 X1 precedent).
  P2 stop_outranked_important ERROR base start carries !important and every
        matched same-family stop lacks it (importance beats layers AND
        specificity — MDN Cascade, fetched live 2026-12-28).
  P3 stop_cannot_win_cascade ERROR  matched stop loses the cascade: normal vs
        normal — layerless base outranks an in-layer stop (layerless normal =
        the LAST layer), later-declared layer outranks earlier, regardless of
        specificity; equal layer+specificity in one file -> later line wins.
        important vs important — layer precedence INVERTS (first layer wins,
        in-layer beats layerless). Cross-file order is unknown: censused
        `order_unknown`, never convicted.
  A1 inline_motion_unguarded ADVISORY style="animation/transition:..." while
        the run HAS reduce scopes but NO !important stop for that family — an
        inline author declaration beats every plain rule (W313 A1 reports the
        declaration exists; this judges the gap to the author's own guard).

NOT AUDITED (disclosed): descendant/superset selector matching (equality +
blanket only); cross-file source order within a layer; reset EFFECT semantics
(0.01ms idiom = W221); SMIL/WAAPI/scroll (W313/W275); !important on the BASE
is only judged by P2's importance gap, user-origin sheets are out of scope.

EXIT CODES: 0 clean (advisory-only) | 1 any P-law error (A1 too under
--strict-advisories) | 2 input law: no --root/--file, --root not a directory,
no CSS/HTML in scope (vacuous run never exits green), unreadable file, bad knob
| 3 protected tree refused (path NEVER echoed), raw RFC1918 in an argument, or
banned explicit token in scanned content (fail-closed BEFORE any output write).

SCHEMA: l3-portfolio/motion-guard-cascade/v1
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/motion-guard-cascade/v1"
TOOL = "motion_guard_cascade_cli.py"
LAW_ORDER = ("P1", "P2", "P3", "A1")
LAW_CODE = {"P1": "no_guard_in_run", "P2": "stop_outranked_important",
            "P3": "stop_cannot_win_cascade", "A1": "inline_motion_unguarded"}
SEVERITY = {"P1": "error", "P2": "error", "P3": "error", "A1": "advisory"}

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
_LAN_RE = re.compile(
    r"(?<![\d.])(?:"
    r"10(?:\.\d{1,3}){3}"
    r"|192\.168(?:\.\d{1,3}){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}"
    r")(?![\d.])")

SKIP_AT = re.compile(r"^@(charset|import|font-face|keyframes|-webkit-keyframes"
                     r"|namespace|property|view-transition|font-feature-values"
                     r"|page)\b", re.I)
RECURSE_AT = re.compile(r"^@(media|supports|container|scope|layer)\b", re.I)
PRM_RE = re.compile(r"\(\s*(?:-webkit-)?prefers-reduced-motion\s*"
                    r"(?::\s*([\w-]+)\s*)?\)", re.I)
LAYER_BLOCK_RE = re.compile(r"^@layer\s+([\w.\- ]+?)\s*$", re.I)
INLINE_STYLE_RE = re.compile(r"""style\s*=\s*("([^"]*)"|'([^']*)')""", re.I)
MOTION_INLINE_RE = re.compile(r"\b(animation|transition)(?!-)\s*:\s*([^;}]*)", re.I)

START_HEADS = frozenset({"none", "initial", "inherit", "revert",
                         "revert-layer", "auto"})
BLANKET_STOPS = frozenset({"*", "html", "body", "html *", "body *",
                           "html,body", "body,html"})
ZERO_TOKEN_RE = re.compile(r"^0(\.0+)?(s|ms)?$", re.I)


class InputLaw(Exception):
    """rc 2 — invocation or input problem."""


class BoundaryLaw(Exception):
    """rc 3 — protected tree / LAN literal / banned vocabulary."""


def check_boundary_arg(raw: str) -> None:
    for pre in PROTECTED_PREFIXES:
        if str(raw).startswith(str(pre)):
            raise BoundaryLaw("protected tree refused")
    if _LAN_RE.search(raw):
        raise BoundaryLaw("raw LAN address in argument")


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
# offset-accurate CSS scanner (W324 conventions)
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
            seg = i + 1  # statement-form @layer/@import: never part of a prelude
        i += 1
    return out


def split_selectors(prelude: str) -> List[str]:
    parts: List[str] = []
    depth, cur = 0, []
    for ch in prelude:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(" ".join("".join(cur).split()))
            cur = []
        else:
            cur.append(ch)
    parts.append(" ".join("".join(cur).split()))
    return [p for p in parts if p]


def iter_decls(src: str, s: int, e: int) -> Iterable[Tuple[str, str, bool, int]]:
    """(prop, value, important, rel_line); !important stripped from value."""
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
                if prop and val and not prop.startswith("@") and "{" not in prop:
                    yield prop, val, important, src.count("\n", 0, seg)
            seg = i + 1
            i += 1
            continue
        if src[i] == "{":
            depth += 1
        elif src[i] == "}":
            depth -= 1
        i += 1


class Rule:
    __slots__ = ("selector", "scope", "layer", "decls", "line")

    def __init__(self, selector: str, scope: str, layer: Optional[str],
                 decls: List[Tuple[str, str, bool, int]], line: int):
        self.selector, self.scope, self.layer = selector, scope, layer
        self.decls, self.line = decls, line


def classify_prm(prelude: str) -> str:
    """reduce | gated | dead | '' for one @media prelude."""
    if "prefers-reduced-motion" not in prelude.lower():
        return ""
    if re.search(r"\bnot\s*[( ]", prelude, re.I):
        return "dead"  # conservative: any 'not' query judged dead (disclosed)
    for m in PRM_RE.finditer(prelude):
        val = (m.group(1) or "reduce").lower()  # bare == reduce (MDN)
        if val == "reduce":
            return "reduce"
        if val == "no-preference":
            return "gated"
    return "dead"  # other value: no engine matches (W254 M2 class)


def layer_order_of(src: str) -> List[str]:
    order: List[str] = []

    def add(name: str) -> None:
        name = name.strip().split(".")[0]
        if name and name not in order:
            order.append(name)

    for m in re.finditer(r"@layer\s+([^{};]*);", src):
        for part in m.group(1).split(","):
            add(part)
    for m in re.finditer(r"@layer\s+([\w.\-]+)\s*\{", src):
        add(m.group(1))
    return order


def parse_rules(src: str, base_line: int) -> List[Rule]:
    """Every declaration rule with (scope, layer) context. scope: '' base,
    'reduce', 'gated', 'dead' — innermost reduce/gated/dead wins."""
    out: List[Rule] = []

    def walk(s: int, e: int, scope: str, layer: Optional[str]) -> None:
        for ps, ob, ce in top_blocks(src, s, e):
            prelude = " ".join(src[ps:ob].split())
            if not prelude or SKIP_AT.match(prelude):
                continue
            if RECURSE_AT.match(prelude):
                nscope, nlayer = scope, layer
                if prelude.lower().startswith("@media"):
                    cls = classify_prm(prelude)
                    if cls:
                        nscope = cls
                elif prelude.lower().startswith("@layer"):
                    m = LAYER_BLOCK_RE.match(prelude)
                    if m and layer is None:
                        nlayer = m.group(1).strip().split(".")[0]
                walk(ob + 1, ce, nscope, nlayer)
                continue
            if prelude.startswith("@"):
                continue
            line = base_line + src.count("\n", 0, ob)
            for sel in split_selectors(prelude):
                out.append(Rule(sel, scope, layer,
                                list(iter_decls(src, ob + 1, ce)), line))

    walk(0, len(src), "", None)
    return out


# --------------------------------------------------------------------------
# specificity + families + cascade win/lose (MDN Cascade, fetched 2026-12-28)
# --------------------------------------------------------------------------

_PSEUDO_CLS = re.compile(r"::?[\w-]+(?:\([^()]*\))?")


def spec_of(selector: str) -> Tuple[int, int, int]:
    """(ids, classes/attrs/pseudo-cls, types). :where() drops out entirely."""
    s = re.sub(r":where\([^()]*\)", " ", selector)
    a = len(re.findall(r"#[\w-]+", s))
    s = re.sub(r"#[\w-]+", " ", s)
    b = len(re.findall(r"\.[\w-]+|\[[^\]]*\]", s))
    s = re.sub(r"\.[\w-]+|\[[^\]]*\]", " ", s)
    s = _PSEUDO_CLS.sub(" ", s)
    c = len(re.findall(r"(?:^|[\s>+~,(])(?![.#:])\w[\w-]*(?=\s*(?:[>+~,\s]|$))", s))
    return (a, b, c)


def fam_of_prop(prop: str) -> Optional[str]:
    """animation-timeline/-range = scroll-driven (W313/W254 M3 axis): None."""
    if prop in ("animation-timeline", "animation-range",
                "animation-range-start", "animation-range-end"):
        return None
    if prop == "animation" or prop.startswith("animation-"):
        return "animation"
    if prop == "transition" or prop.startswith("transition-"):
        return "transition"
    return None


def is_start(prop: str, val: str) -> bool:
    fam = fam_of_prop(prop)
    if fam is None:
        return False
    if prop == f"{fam}-duration":
        return any(t and not ZERO_TOKEN_RE.match(t) for t in val.split(","))
    if prop in (fam, f"{fam}-name", f"{fam}-property"):
        toks = val.split()
        head = toks[0].lower() if toks else ""
        if head in START_HEADS:
            return False
        if fam == "transition" and len(toks) >= 2 and ZERO_TOKEN_RE.match(toks[1]):
            return False
        return True
    return False


def is_stop(prop: str, val: str) -> bool:
    fam = fam_of_prop(prop)
    if fam is None:
        return False
    if prop in (fam, f"{fam}-name", f"{fam}-property"):
        toks = [t.strip() for t in val.split(",") if t.strip()]
        return bool(toks) and all(t.lower() == "none" for t in toks)
    if prop == f"{fam}-duration":
        toks = [t.strip() for t in val.split(",") if t.strip()]
        return bool(toks) and all(ZERO_TOKEN_RE.match(t) for t in toks)
    return False


class Decl:
    __slots__ = ("fam", "kind", "important", "line", "selector", "scope",
                 "layer", "spec", "val", "file")

    def __init__(self, fam: str, kind: str, important: bool, line: int,
                 selector: str, scope: str, layer: Optional[str], val: str,
                 file: str):
        self.fam, self.kind, self.important = fam, kind, important
        self.line, self.selector, self.scope = line, selector, scope
        self.layer = layer
        self.spec = (0, 0, 0) if selector in BLANKET_STOPS else spec_of(selector)
        self.val, self.file = val, file


def layer_rank(name: Optional[str], lorder: List[str]) -> int:
    """Normal cascade: layerless sorts AFTER all layers (highest)."""
    return len(lorder) if name is None else lorder.index(name)


def beats(stop: Decl, base: Decl, lorder: List[str],
          same_file: bool) -> Tuple[Optional[bool], str]:
    """Can the stop paint over the base? True win, False loss, None unknown.
    Sort: importance -> layer (INVERTED when important) -> specificity ->
    source order (cross-file = order_unknown). MDN Cascade: normal layerless
    sorts after ALL layers (highest); important layerless sorts BEFORE them."""
    if stop.important != base.important:
        return (True, "importance") if stop.important else (False, "base_important")
    sl, bl = stop.layer, base.layer
    if stop.important:  # imp vs imp: any layer beats layerless; earlier wins
        if sl is not None and bl is None:
            return True, "layered_important_wins"
        if sl is None and bl is not None:
            return False, "layerless_important_loses"
        if sl is not None and bl is not None and sl != bl:
            return lorder.index(sl) < lorder.index(bl), "layer_order_inverted"
    else:               # normal vs normal: later layer (or layerless) wins
        rs, rb = layer_rank(sl, lorder), layer_rank(bl, lorder)
        if rs != rb:
            return rs > rb, "layer_order"
    if stop.spec != base.spec:
        return stop.spec > base.spec, "specificity"
    if not same_file:
        return None, "order_unknown"
    if stop.line != base.line:
        return stop.line > base.line, "source_order"
    return None, "identical"


def matched_stops_for(base: Decl, stops: List[Decl]) -> List[Decl]:
    """W254 selector-equality model + blanket stop set, same family."""
    return [s for s in stops if s.fam == base.fam and
            (s.selector == base.selector or s.selector in BLANKET_STOPS)]



# --------------------------------------------------------------------------
# per-file audit
# --------------------------------------------------------------------------

def audit_file(rel: str, raw: str) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """One file = one run. Cross-file layer precedence is unknowable to a
    static scanner (link order), so the layer list is derived per file.
    Declaration lines are file-absolute (chunk line_off + chunk-relative)."""
    lorder = layer_order_of(raw)
    starts: List[Decl] = []
    stops: List[Decl] = []
    tally = {"declarations": 0, "gated_no_pref": 0, "dead_query_starts": 0,
             "reduce_scope_decls": 0, "blanket_stops": 0}
    has_reduce = False
    for line_off, chunk in style_chunks_of(Path(rel), raw):
        src = strip_comments(chunk)
        for rule in parse_rules(src, line_off):
            if rule.scope == "reduce":
                has_reduce = True
            for prop, val, imp, dline in rule.decls:
                tally["declarations"] += 1
                fam = fam_of_prop(prop)
                if fam is None:
                    continue
                line = line_off + dline
                if rule.scope == "reduce":
                    tally["reduce_scope_decls"] += 1
                if is_start(prop, val):
                    d = Decl(fam, "start", imp, line, rule.selector, rule.scope,
                             rule.layer, val, rel)
                    if rule.scope == "gated":
                        tally["gated_no_pref"] += 1
                    elif rule.scope == "dead":
                        tally["dead_query_starts"] += 1
                    starts.append(d)
                elif is_stop(prop, val):
                    if rule.scope != "reduce":
                        continue  # none outside reduce stops ALL users
                    stops.append(Decl(fam, "stop", imp, line, rule.selector,
                                      rule.scope, rule.layer, val, rel))
                    if rule.selector in BLANKET_STOPS:
                        tally["blanket_stops"] += 1
    findings: List[Dict[str, Any]] = []
    ungated = [d for d in starts if d.scope == ""]
    if ungated and not has_reduce:
        d = ungated[0]
        findings.append({
            "law": "P1", "code": LAW_CODE["P1"], "severity": "error",
            "file": rel, "line": d.line, "selector": d.selector,
            "family": d.fam, "detail":
                "%d non-gated motion start(s) in a file with no "
                "prefers-reduced-motion scope anywhere" % len(ungated),
            "fix": "add @media (prefers-reduced-motion: reduce){%s{%s: none}}"
                   % (d.selector, d.fam)})
    order_unknown = 0
    selector_uncovered = 0
    for base in ungated:
        cands = matched_stops_for(base, stops)
        if not cands:
            selector_uncovered += 1
            continue
        if base.important and all(not s.important for s in cands):
            findings.append({
                "law": "P2", "code": LAW_CODE["P2"], "severity": "error",
                "file": base.file, "line": base.line, "selector": base.selector,
                "family": base.fam, "detail":
                    "base carries !important; every matched %s stop (%s) lacks it"
                    % (base.fam, ", ".join(sorted({s.selector for s in cands}))),
                "fix": "mark the reduce stop !important or drop !important here"})
            continue
        verdicts = [beats(s, base, lorder, True) for s in cands]
        if any(v[0] is True for v in verdicts):
            continue
        if all(v[0] is None for v in verdicts):
            order_unknown += 1
            continue
        loser_idx = next(i for i, v in enumerate(verdicts) if v[0] is False)
        loser = cands[loser_idx]
        findings.append({
            "law": "P3", "code": LAW_CODE["P3"], "severity": "error",
            "file": base.file, "line": base.line, "selector": base.selector,
            "family": base.fam, "reason": verdicts[loser_idx][1],
            "stop_line": loser.line, "stop_selector": loser.selector,
            "detail": "matched reduce stop %s:%d loses the cascade to the base (%s)"
                      % (loser.file, loser.line, verdicts[loser_idx][1]),
            "fix": "raise the guard: stronger layer position, higher "
                   "specificity, later line, or !important"})
    inline_motion = 0
    imp_stop_fams = {s.fam for s in stops if s.important}
    for m in INLINE_STYLE_RE.finditer(raw):
        body = m.group(2) or m.group(3) or ""
        for im in MOTION_INLINE_RE.finditer(body):
            fam = im.group(1).lower()
            val = im.group(2).strip()
            toks = [t.strip().lower() for t in val.split(",") if t.strip()]
            if not toks or all(t.split()[0] in START_HEADS for t in toks):
                continue
            inline_motion += 1
            if fam not in imp_stop_fams:
                findings.append({
                    "law": "A1", "code": LAW_CODE["A1"], "severity": "advisory",
                    "file": rel, "line": raw.count("\n", 0, m.start()) + 1,
                    "selector": "(inline)", "family": fam,
                    "detail": "inline style animates; no !important %s stop in "
                              "this file, so the inline always wins" % fam,
                    "fix": "move the animation into CSS, or guard it with "
                           "!important (MDN: inline author styles beat plain rules)"})
    tally.update(order_unknown=order_unknown,
                 selector_uncovered=selector_uncovered,
                 inline_motion=inline_motion, motion_starts=len(ungated))
    return findings, tally


def gather_files(roots: List[Path], files: List[Path],
                 include: List[str], exclude: List[str]) -> List[Path]:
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
            if not f.is_file() or f.suffix.lower() not in (".css", ".html", ".htm"):
                continue
            rel = str(f.relative_to(root))
            if any(part in (".git", "node_modules", "venv", ".venv")
                   for part in f.relative_to(root).parts):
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
        r = f.resolve()
        if r not in seen:
            seen.add(r)
            uniq.append(f)
    return uniq


def build_payload(argv: List[str], paths: List[Path], top: int) -> \
        Tuple[Dict[str, Any], int]:
    findings: List[Dict[str, Any]] = []
    census = {k: 0 for k in ("files_scanned", "declarations", "motion_starts",
                             "gated_no_pref", "dead_query_starts",
                             "reduce_scope_decls", "blanket_stops",
                             "matched_order_unknown", "selector_uncovered",
                             "inline_motion")}
    layer_names: List[str] = []
    texts: List[Tuple[str, str]] = []
    for p in paths:
        try:
            raw = p.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise InputLaw("unreadable: %s (%s)" % (p.name, exc.strerror or "?"))
        tok = sfw_scan(raw)
        if tok:
            raise BoundaryLaw("banned vocabulary in scanned content (fail-closed)")
        texts.append((str(p), raw))
        for m in re.finditer(r"@layer\s+([^{};]*);", strip_comments(raw)):
            for part in m.group(1).split(","):
                name = part.strip().split(".")[0]
                if name and name not in layer_names:
                    layer_names.append(name)
        for m in re.finditer(r"@layer\s+([\w.\-]+)\s*\{", strip_comments(raw)):
            if m.group(1) not in layer_names:
                layer_names.append(m.group(1))
    for path, raw in texts:
        census["files_scanned"] += 1
        fnd, tally = audit_file(str(path), raw)
        findings.extend(fnd)
        for k in ("declarations", "gated_no_pref", "dead_query_starts",
                  "reduce_scope_decls", "blanket_stops", "order_unknown",
                  "selector_uncovered", "inline_motion", "motion_starts"):
            census[{"order_unknown": "matched_order_unknown"}.get(k, k)] += \
                tally.get(k, 0)
    census["layer_order"] = layer_names
    counts = {"P1": 0, "P2": 0, "P3": 0, "A1": 0}
    for f in findings:
        counts[f["law"]] += 1
    findings.sort(key=lambda f: (LAW_ORDER.index(f["law"]), f["file"],
                                 f["line"], f["selector"]))
    errors = counts["P1"] + counts["P2"] + counts["P3"]
    rc = 1 if errors else 0
    payload = {"schema": SCHEMA, "tool": TOOL, "version": VERSION,
               "exit_code": rc, "argv": argv, "counts": counts,
               "census": census, "findings": findings[:top] if top else findings}
    return payload, rc


def style_chunks_of(path: Path, raw: str) -> List[Tuple[int, str]]:
    if path.suffix.lower() not in (".html", ".htm"):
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


def render_md(payload: Dict[str, Any]) -> str:
    lines = ["# Motion guard cascade — %s" % SCHEMA, "",
             "tool `%s` v%s · files scanned **%d** · motion starts **%d** · "
             "errors **%d** · advisories **%d**" % (
                 TOOL, VERSION, payload["census"]["files_scanned"],
                 payload["census"]["motion_starts"],
                 payload["counts"]["P1"] + payload["counts"]["P2"] +
                 payload["counts"]["P3"], payload["counts"]["A1"]), "",
             "A guard that CANNOT win the cascade still lets motion paint: "
             "layer order, !importance and specificity decide, not selector "
             "equality. Layer order resolved as declared: `%s`." %
             (", ".join(payload["census"]["layer_order"]) or "(none declared)"),
             "", "|law|file|line|selector|family|detail|", "|-|-|-|-|-|-|"]
    for f in payload["findings"]:
        lines.append("|%s %s|%s|%d|`%s`|%s|%s|" % (
            f["law"], f["code"], f["file"], f["line"], f["selector"],
            f.get("family", "-"), f["detail"].replace("|", "\\|")))
    c = payload["census"]
    lines += ["", "Census: %d declarations, %d gated(no-preference) starts, "
              "%d dead-query starts, %d reduce-scope decls, %d blanket stops, "
              "%d selector-uncovered (W254 M1 axis, counted not convicted), "
              "%d cross-file order unknown, %d inline motion." % (
                  c["declarations"], c["gated_no_pref"], c["dead_query_starts"],
                  c["reduce_scope_decls"], c["blanket_stops"],
                  c["selector_uncovered"], c["matched_order_unknown"],
                  c["inline_motion"]),
              "", "Not audited: descendant/superset matching, cross-file "
              "source order within a layer, reset-effect semantics (W221), "
              "SMIL/WAAPI/scroll (W313/W275), user-origin sheets."]
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog=TOOL, description=__doc__.splitlines()[0])
    ap.add_argument("--root", action="append", default=[])
    ap.add_argument("--file", action="append", default=[])
    ap.add_argument("--include", action="append", default=[])
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--top", type=int, default=200)
    ap.add_argument("--json", action="store_true", dest="to_stdout")
    ap.add_argument("--json-out")
    ap.add_argument("--md-out")
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    ns = ap.parse_args(argv)
    args = list(argv if argv is not None else sys.argv[1:])
    try:
        if ns.top < 1:
            raise InputLaw("--top must be >= 1")
        if not ns.root and not ns.file:
            raise InputLaw("need at least one --root or --file")
        for raw in ns.root + ns.file:
            check_boundary_arg(raw)
        paths = gather_files([resolve_input(r) for r in ns.root],
                             [resolve_input(r) for r in ns.file],
                             ns.include, ns.exclude)
        if not paths:
            raise InputLaw("no CSS/HTML files in scope (vacuous run)")
        payload, rc = build_payload(args, paths, ns.top)
        if ns.strict_advisories and payload["counts"]["A1"]:
            payload["exit_code"] = rc = 1
        blob = json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
        if ns.json_out:
            atomic_write(resolve_input(ns.json_out), blob)
        if ns.md_out:
            atomic_write(resolve_input(ns.md_out), render_md(payload))
        if ns.to_stdout or not (ns.json_out or ns.md_out):
            sys.stdout.write(blob)
        elif not ns.quiet:
            sys.stderr.write("%s: %d error(s), %d advisory(ies), %d file(s)\n" % (
                TOOL, payload["counts"]["P1"] + payload["counts"]["P2"] +
                payload["counts"]["P3"], payload["counts"]["A1"],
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
