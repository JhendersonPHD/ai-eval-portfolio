#!/usr/bin/env python3
r"""css_zindex_layering_audit_cli.py — mm2 W311: z-index LAYER TOPOLOGY audit.

WHAT IT DOES (stdlib-only, offline, read-only except --json-out):
  Walks a tree of local *.css / *.html (<style> blocks) fixtures, resolves every
  z-index declaration to an integer through the custom-property registry
  (--z-modal: 1000; var(--z-modal, 999)), and reports the tree's layer
  TOPOLOGY: a ranked tier ladder (distinct levels, declarations per level,
  order-of-magnitude ratchet gaps) plus four laws — extreme layer values, two
  kinds of negative trap, and duplicate/aliased layer constants.

COLLISION MAP (both incumbents read in full 2026-12-28 before writing).
  l3-portfolio/scripts/css_zindex_layer_budget_cli.py (W317, Z1-Z5) judges
  PROPERTIES OF A SINGLE DECLARATION per page: Z1 > --ceiling (1000), Z2 two
  selectors ONE page same integer, Z3 static no-effect, Z4 bad value, Z5
  outside a rule. It never joins two rules, never reads a custom-property
  registry, never ranks the tree.
  l3-portfolio/scripts/portfolio_zindex_gap_cli.py (W252, S1-S4) owns the
  ANCESTOR-CHAIN axis, but only through the rendered HTML tree — its own
  docstring: "a stylesheet cannot say that .modal is a descendant of .card".
  Unowned, shipped here: the pure-CSS joins —
    N1  ancestor in the SAME STYLESHEET: `.hero .deco { z-index:-1 }` with
        `.hero { transform }` — the negative is trapped inside .hero's
        stacking context and can never sink below the page (child combinator
        `>` still traps — a direct child is a descendant; sibling `+`/`~`
        chains do NOT prove containment, so they are not ancestors). W317
        sees a clean declaration; W252 never parses a bare .css selector graph.
    N2  positioned negative hidden by the ROOT PAINT PAIR: a positioned
        negative-z element paints at Appendix-E step 3 (negative stacking
        contexts) — BEFORE in-flow block backgrounds (step 4). body's own
        background box (step 4) therefore covers it whenever body's
        background does NOT propagate to the canvas, i.e. when html/:root
        also paints a background in the same stylesheet (MDN z-index:
        negative values "lower the priority"; CSS21 Appendix E).
    D1  duplicate layer CONSTANTS: distinct --z*/--layer*/--stack*/--tier*
        tokens resolving to the same integer across files, or one token
        resolving to two integers (registry divergence). W317 Z2 is
        same-integer ONE page; the token registry is cross-file by nature.
  E1 intentionally CO-FILES W317 Z1 at a higher threshold (default 9999 vs
  1000): Z1 flags the first tier above the ceiling; E1 flags the RUNAWAY END —
  values only an escalation war writes — ranked tree-wide, both signs.
  Disclosed, not hidden.

Laws (schema l3-portfolio/css-zindex-layering-audit/v1):
  E1 extreme_layer_value         error    |resolved int| >= --extreme (9999)
  N1 negative_trapped_in_context error    positioned negative whose provable
                                           ancestor chunk (space/> chain) has a
                                           same-file rule creating a stacking
                                           context (transform/filter/isolation/
                                           opacity<1/fixed/will-change/contain/
                                           mix-blend)
  N2 negative_behind_root_paint  error    positioned negative + this file paints
                                           html/:root AND body backgrounds (N1
                                           wins first; unpositioned = W317 Z3)
  D1 duplicate_layer_constant    error    same int on 2 distinct layer tokens, or
                                           1 token on 2 distinct ints
  A1 ratchet_gap                 advisory >= --ratchet (10x) jump between adjacent
                                           ranked positive tiers
  A2 var_unresolved              advisory z-index var(--x): no token, no fallback
  A3 auto_or_global              advisory auto/inherit/initial/revert/unset census
Exit codes: 0 clean | 1 errors (or advisories with --strict-advisories)
           | 2 usage | 3 protected tree refused (path never echoed)

Deterministic: findings sorted by (law order, file, line, selector, detail);
no clock, no RNG, no network; writes only when --json-out is given.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/css-zindex-layering-audit/v1"
TOOL = "css_zindex_layering_audit_cli.py"
PROTECTED = (Path("/home/jonathon/ZWork"), Path("/home/jonathon/Probate"))
CSS_EXT = {".css", ".html", ".htm"}
POSITIONED = frozenset({"absolute", "fixed", "relative", "sticky"})

BLOCK_SKIP = frozenset({  # at-rules whose bodies are not style rules
    "keyframes", "-webkit-keyframes", "-moz-keyframes", "font-face",
    "font-feature-values", "property", "viewport", "counter-style",
})


def _num(v: str):
    try:
        return float(v)
    except ValueError:
        return None


def _creates(prop: str, val: str) -> bool:
    if prop in ("transform", "perspective", "filter", "backdrop-filter"):
        return val != "none"
    if prop == "opacity":
        n = _num(val)
        return n is not None and n < 1.0
    if prop == "isolation":
        return val == "isolate"
    if prop == "mix-blend-mode":
        return val != "normal"
    if prop == "position":
        return val == "fixed"
    if prop == "will-change":
        return bool({"transform", "opacity", "filter"}
                    & {p.strip() for p in val.split(",")})
    if prop == "contain":
        return bool({"paint", "layout", "strict", "content"} & set(val.split()))
    return False


GLOBAL_RE = re.compile(r"^(auto|inherit|initial|revert-layer|revert|unset)$")
VAR_RE = re.compile(r"var\(\s*(--[\w-]+)\s*(?:,(.*))?\)")
LAW_ORDER = ("E1", "N1", "N2", "D1", "A1", "A2", "A3")


def strip_comments(text: str) -> str:
    return re.sub(r"/\*.*?\*/", " ", text, flags=re.S)


def iter_rules(text: str):
    """Yield (selector, decls, line) per style rule; skip @keyframes-style
    bodies; @media/@supports/@layer preludes nest into the selector so
    reports show the condition."""
    stack: list[tuple[str, int, int]] = []  # (selector, decl_start, decl_line)
    i, n, line, buf = 0, len(text), 1, 0
    while i < n:
        c = text[i]
        if c in "\"'":
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == "\\" else 1
            line += text.count("\n", i, min(j + 1, n))
            i, buf = j + 1, j + 1
        elif c == "{":
            head = re.sub(r"\s+", " ", text[buf:i]).strip().lstrip("}").strip()
            at = re.match(r"@([\w-]+)", head)
            if at and at.group(1).lower() in BLOCK_SKIP:
                depth, j = 1, i + 1
                while j < n and depth:
                    depth += (text[j] == "{") - (text[j] == "}")
                    j += 1
                line += text.count("\n", i, j)
                i, buf = j, j
            else:
                stack.append((head, i + 1, line))
                i, buf = i + 1, i + 1
        elif c == "}":
            if stack:
                sel, start, ln = stack.pop()
                decls = re.sub(r"\s+", " ", text[start:i]).strip()
                if decls and sel:
                    yield sel, decls, ln
            line += 1
            i, buf = i + 1, i + 1
        elif c == "\n":
            line += 1
            i += 1
        else:
            i += 1


def parse_decls(decls: str):
    for part in decls.split(";"):
        if ":" not in part:
            continue
        prop, _, val = part.partition(":")
        prop = prop.strip().lower()
        val = re.sub(r"\s+", " ", val.split("!")[0].strip()).lower()
        if prop and not prop.startswith("@"):
            yield prop, val


def creates_context(decls: str) -> bool:
    return any(_creates(p, v) for p, v in parse_decls(decls))


def parse_chunks(sel: str) -> tuple[list[str], list[str]]:
    """Selector -> (chunks in order, combinator before each chunk).
    combos[0] is ' '. `.a>.b` and `.a > .b` parse identically."""
    parts = re.sub(r"\s*([>+~])\s*", r" \1 ", sel.strip()).split()
    chunks: list[str] = []
    combos: list[str] = []
    pending = " "
    for p in parts:
        if p in (">", "+", "~"):
            pending = p
        else:
            chunks.append(p)
            combos.append(pending)
            pending = " "
    return chunks, combos


def ancestor_chunks(sel: str) -> list[str]:
    """Provable ancestors of the subject (last chunk), nearest first: walk
    back while every combinator crossed is descendant/child (' ' or '>'); a
    sibling combinator (+/~) breaks the containment chain."""
    chunks, combos = parse_chunks(sel)
    out: list[str] = []
    i = len(chunks) - 1
    while i > 0 and combos[i] in (" ", ">"):
        i -= 1
        out.append(chunks[i])
    return out


def base_compound(chunk: str) -> str:
    """Normalized compound for identity matching: drop pseudos and attribute
    filters; sorted tag/#id/.class tokens."""
    c = re.sub(r"::?[\w-]+(\([^)]*\))?", "", chunk)
    c = re.sub(r"\[[^\]]*\]", "", c)
    return "".join(sorted(re.findall(r"[.#]?[A-Za-z_][\w-]*", c)))


def root_party(chunk: str) -> str:
    """Which root party a compound names: 'html' (html/:root), 'body', or ''."""
    c = re.sub(r"\[[^\]]*\]", "", chunk)
    c = re.sub(r"::?[\w-]+(\([^)]*\))?", "", c).strip().lower()
    if c in ("html", ":root"):
        return "html"
    if c == "body":
        return "body"
    return ""


def style_blocks(rel: str, raw: str) -> str:
    if rel.endswith((".html", ".htm")):
        return "\n".join(m.group(1) for m in re.finditer(
            r"<style[^>]*>(.*?)</style>", raw, re.S | re.I))
    return raw


class Audit:
    def __init__(self, root: Path, include: list[str], exclude: list[str]):
        self.root, self.include, self.exclude = root, include, exclude
        self.pages: list[tuple[str, str]] = []   # (rel, css text)
        self.skipped: list[str] = []
        self.decls: list[dict] = []
        self.raw_vars: list[tuple[str, int, str, str]] = []  # file,line,prop,val
        self.context: set[tuple[str, str]] = set()           # (file, compound)
        self.paints: dict[str, set] = {}                     # file -> {html,body}
        self.pos_of: dict[tuple[str, str], str] = {}         # (file, sel) -> pos
        self.resolved: dict[str, list[int]] = {}             # token -> ints
        self.files_css = self.files_html = 0

    def walk(self):
        for p in sorted(self.root.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in CSS_EXT:
                continue
            relp = p.relative_to(self.root)
            if any(part.startswith(".") for part in relp.parts[:-1]):
                continue
            rel = relp.as_posix()
            names = (rel, f"*/{rel}")
            if self.include and not any(fnmatch.fnmatch(x, g)
                                        for g in self.include for x in names):
                continue
            if any(fnmatch.fnmatch(x, g) for g in self.exclude for x in names):
                continue
            try:
                raw = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                self.skipped.append(rel)
                continue
            css = style_blocks(rel, strip_comments(raw))
            self.pages.append((rel, css))
            if rel.endswith(".css"):
                self.files_css += 1
            else:
                self.files_html += 1

    def collect(self):
        for rel, css in self.pages:
            for sel, decls, line in iter_rules(css):
                sels = [re.sub(r"\s+", " ", s).strip().lower()
                        for s in sel.split(",") if s.strip()]
                ctx = creates_context(decls)
                pos_val = next((v for p, v in parse_decls(decls)
                                if p == "position"), "")
                for s in sels:
                    chunks, _ = parse_chunks(s)
                    if not chunks:
                        continue
                    if ctx:
                        self.context.add((rel, base_compound(chunks[-1])))
                    if pos_val:
                        self.pos_of[(rel, s)] = pos_val
                    party = root_party(chunks[-1]) if len(chunks) == 1 else ""
                    if party:
                        for prop, val in parse_decls(decls):
                            if prop in ("background", "background-color",
                                        "background-image") and \
                                    val not in ("none", "transparent"):
                                self.paints.setdefault(rel, set()).add(party)
                for prop, val in parse_decls(decls):
                    if prop.startswith("--"):
                        self.raw_vars.append((rel, line, prop, val))
                    elif prop == "z-index":
                        for s in sels:
                            self.decls.append({"file": rel, "sel": s,
                                               "line": line, "raw": val,
                                               "int": None})

    def resolve_vars(self):
        pending = list(self.raw_vars)
        for _ in range(3):
            nxt = []
            for item in pending:
                _, _, prop, val = item
                v = self._resolve(val)
                if v is not None:
                    seen = self.resolved.setdefault(prop, [])
                    if v not in seen:
                        seen.append(v)
                else:
                    nxt.append(item)
            if not nxt:
                break
            pending = nxt

    def _resolve(self, val: str):
        m = VAR_RE.search(val)
        if not m:
            n = _num(val)
            return int(n) if n is not None and n.is_integer() else None
        tok, fb = m.group(1), m.group(2)
        vals = self.resolved.get(tok)
        if vals:
            return vals[-1]
        if fb is not None:
            return self._resolve(fb.strip())
        return None

    def resolve_decls(self):
        for d in self.decls:
            if not GLOBAL_RE.match(d["raw"]):
                d["int"] = self._resolve(d["raw"])

    # ---- laws -------------------------------------------------------------
    def judge(self, extreme: int, ratchet: float):
        findings: list[dict] = []
        ints = sorted({d["int"] for d in self.decls if d["int"] is not None})
        ranked = []
        for rank, val in enumerate(reversed(ints), start=1):
            hits = [d for d in self.decls if d["int"] == val]
            lower = ints[len(ints) - rank - 1] if rank < len(ints) else None
            raw = (val / lower if lower is not None and val > 0 and lower > 0
                   else None)
            ranked.append({"rank": rank, "value": val,
                           "declarations": len(hits),
                           "selectors": sorted({h["sel"] for h in hits})[:8],
                           "files": sorted({h["file"] for h in hits})[:8],
                           "ratio_to_next_lower": None if raw is None
                           else round(raw, 4)})
            if raw is not None and raw >= ratchet:
                h = hits[0]
                findings.append(_f("A1", "advisory", h,
                                   f"tier {val} sits {round(raw, 2)}x above next "
                                   f"tier {lower}: arms-race ratchet, dead budget "
                                   "between (ranked ladder in tier_ladder)"))

        for d in self.decls:
            if d["int"] is not None and abs(d["int"]) >= extreme:
                findings.append(_f("E1", "error", d,
                                   f"|z-index {d['int']}| >= {extreme}: runaway "
                                   "layer value, only an escalation war writes "
                                   "this"))

        for d in self.decls:
            if d["int"] is None or d["int"] >= 0:
                continue
            pos = self.pos_of.get((d["file"], d["sel"]), "")
            if pos not in POSITIONED:
                continue  # unpositioned negative: W317 Z3 axis, not ours
            trapped = False
            for anc in ancestor_chunks(d["sel"]):
                if (d["file"], base_compound(anc)) in self.context:
                    findings.append(_f("N1", "error", d,
                                       f"ancestor '{anc}' creates a stacking "
                                       "context in this same stylesheet: z-index "
                                       f"{d['int']} sinks INSIDE it, never "
                                       "below the page"))
                    trapped = True
                    break
            if not trapped and {"html", "body"} <= self.paints.get(d["file"],
                                                                   set()):
                findings.append(_f("N2", "error", d,
                                   f"positioned ({pos}) negative z-index "
                                   f"({d['int']}) while this file paints BOTH "
                                   "html/:root AND body backgrounds: body's own "
                                   "box paints above negative stacking levels "
                                   "(CSS21 App. E), element invisible"))

        tok_files: dict[str, list[str]] = {}
        for rel, _, prop, _ in self.raw_vars:
            if rel not in tok_files.setdefault(prop, []):
                tok_files[prop].append(rel)
        tok_ints: dict[int, set] = {}
        for tok, vals in self.resolved.items():
            if not _is_layer_token(tok):
                continue
            if len(vals) >= 2:
                files = ";".join(tok_files.get(tok, [])[:4])
                findings.append({"law": "D1", "severity": "error", "file": files,
                                 "line": 0, "selector": tok, "value": None,
                                 "detail": f"layer constant {tok} resolves to "
                                           f"{sorted(vals)} across the tree: "
                                           "registry divergence, one name two "
                                           "tiers"})
            for v in vals:
                tok_ints.setdefault(v, set()).add(tok)
        for val, toks in sorted(tok_ints.items()):
            if len(toks) >= 2:
                files = sorted({f for t in toks for f in tok_files.get(t, [])})
                findings.append({"law": "D1", "severity": "error",
                                 "file": ";".join(files[:4]), "line": 0,
                                 "selector": "+".join(sorted(toks)), "value": val,
                                 "detail": f"distinct layer constants "
                                           f"{'+'.join(sorted(toks))} resolve to "
                                           "the same integer: tiers collide by "
                                           "name, not by number (W317 Z2 is "
                                           "per-page only)"})

        seen_a2: set = set()
        for d in self.decls:
            m = VAR_RE.search(d["raw"])
            if d["int"] is None and m and not GLOBAL_RE.match(d["raw"]):
                key = (d["file"], d["line"], m.group(1))
                if key not in seen_a2:
                    seen_a2.add(key)
                    findings.append(_f("A2", "advisory", d,
                                       f"z-index var({m.group(1)}) has no "
                                       "declaration and no resolvable fallback: "
                                       "value unknown, excluded from ranking"))
        for d in self.decls:
            if GLOBAL_RE.match(d["raw"]):
                findings.append(_f("A3", "advisory", d,
                                   f"z-index: {d['raw']} — stack level comes "
                                   "from DOM order / parent context, census "
                                   "only"))

        findings.sort(key=lambda f: (LAW_ORDER.index(f["law"]), f["file"],
                                     f["line"], f["selector"], f["detail"]))
        return findings, ranked


def _is_layer_token(tok: str) -> bool:
    t = tok.lower()
    return (t.startswith("--z") or t.startswith("--layer")
            or t.startswith("--stack") or t.startswith("--tier")
            or "z-index" in t or "zindex" in t or "layer" in t or "tier" in t)


def _f(law, sev, rec, detail):
    return {"law": law, "severity": sev, "file": rec["file"],
            "line": rec.get("line", 0), "selector": rec.get("sel", ""),
            "value": rec.get("int"), "detail": detail}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=TOOL)
    ap.add_argument("--root", default=".", help="tree to scan (default: cwd)")
    ap.add_argument("--include", action="append", default=[])
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--extreme", type=int, default=9999)
    ap.add_argument("--ratchet", type=float, default=10.0)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--json-out", type=Path)
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    if any(root == p or p in root.parents for p in PROTECTED):
        print(f"{TOOL}: refused protected tree", file=sys.stderr)
        return 3
    if not root.is_dir():
        print(f"{TOOL}: no such directory", file=sys.stderr)
        return 2

    a = Audit(root, args.include, args.exclude)
    a.walk()
    a.collect()
    a.resolve_vars()
    a.resolve_decls()
    findings, ranked = a.judge(args.extreme, args.ratchet)

    errors = [f for f in findings if f["severity"] == "error"]
    advisories = [f for f in findings if f["severity"] == "advisory"]
    pos_vals = [r["value"] for r in ranked if r["value"] > 0]
    rep = {
        "schema": SCHEMA, "tool": TOOL,
        "summary": {
            "files_scanned": len(a.pages), "css_files": a.files_css,
            "html_files": a.files_html, "skipped_unreadable": a.skipped,
            "z_index_declarations": len(a.decls),
            "resolved": sum(1 for d in a.decls if d["int"] is not None),
            "distinct_tiers": len(ranked),
            "min_tier": ranked[-1]["value"] if ranked else None,
            "max_tier": ranked[0]["value"] if ranked else None,
            "spread_ratio": (round(pos_vals[0] / pos_vals[-1], 2)
                             if len(pos_vals) > 1 and pos_vals[-1] > 0 else None),
            "errors": len(errors), "advisories": len(advisories),
            "by_law": {law: sum(1 for f in findings if f["law"] == law)
                       for law in LAW_ORDER},
        },
        "tier_ladder": ranked, "findings": findings,
    }
    out = json.dumps(rep, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        tmp = args.json_out.with_name(args.json_out.name + ".w311.tmp")
        tmp.write_text(out, encoding="utf-8")
        tmp.replace(args.json_out)
    if args.json:
        print(out, end="")
    elif not args.quiet:
        s = rep["summary"]
        print(f"{s['files_scanned']} files, {s['z_index_declarations']} z-index "
              f"decls ({s['resolved']} resolved), {s['distinct_tiers']} tiers, "
              f"{s['errors']} errors, {s['advisories']} advisories")
        for r in ranked:
            print(f"  #{r['rank']:>2} z={r['value']:>7} x{r['declarations']:<3}"
                  f"  {' | '.join(r['selectors'][:3])}")
        for f in findings:
            print(f"  {f['severity'][0].upper()} {f['law']} {f['file']}:{f['line']} "
                  f"{f['selector']} — {f['detail']}")
    if errors or (advisories and args.strict_advisories):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
