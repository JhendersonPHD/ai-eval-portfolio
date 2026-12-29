#!/usr/bin/env python3
"""typography_measure_audit_cli — line-length (measure) auditor.

Answers: for every prose container rule in a CSS/HTML file set, how many
characters per line does its declared width cap actually allow, and does that
land inside the readable band?

Schema: l3-portfolio/typography-measure-audit/v1. Pure stdlib, offline,
read-only except --json-out/--md-out, no clock, byte-deterministic.

WHY THIS IS NOT ANOTHER COPY (census measured 2026-12-29 before writing)
----------------------------------------------------------------------
  typography_scale_lineheight_sc_cli.py (W343) grades the font-size LADDER
      against a modular ratio and leading against SC 1.4.12. It reads
      `max-width` nowhere: grep for `max-width` in that file = 0 hits.
  css_font_step_ratio_cli.py (W349) grades consecutive font-size steps.
      Size axis, not width axis.
  spacing_scale_audit_cli.py (W354) grades margin/padding/gap against a px
      grid. `max-width` is not in its SPACING_PROP set.
  check_readability.py / check_case_study_readability.py (W76/W177) score
      WORDS (Flesch-Kincaid, sentence length). Neither reads a width.
  mobile_card_clamp_budget_cli.py (W228) budgets -webkit-line-clamp lines.
No committed CLI computes characters-per-line, so nothing on this tree can
say whether a prose column is 40ch or 140ch, nor whether a px cap stops
tracking the user's font size.

MEASURE MODEL (disclosed, no layout engine)
-------------------------------------------
`ch` is the advance of the "0" glyph, NOT the average character width
(https://meyerweb.com/eric/thoughts/2018/06/28/what-is-the-css-ch-unit/).
This tool therefore reports an ESTIMATE in `ch`-equivalent units:
    measure = width_px / (font_px * ch_ratio)
with --ch-ratio default 0.5 (the "0" advance of a typical proportional text
face at 1em; monospace faces sit near 0.6). A `65ch` cap is taken at face
value (measure 65) because the author declared it in that unit; a px/rem/em
cap is converted. Because proportional text averages narrower than "0", a
real line usually fits MORE characters than the estimate — the ceiling law
is therefore conservative in the safe direction for px caps.

LAWS
  E1 measure_over_ceiling   (error)    resolved measure > --max-ch (80).
       WCAG 2.2 SC 1.4.8 Visual Presentation (AAA): blocks of text are no
       wider than 80 characters (40 for CJK).
  E2 measure_under_floor    (error)    resolved measure < --min-ch (45) on a
       paragraph-level selector at body scale (font >= --body-px). The
       readable band is 45-75 (50-75 with 66 as the optimum).
  E3 measure_scope_inversion (error)   same selector: a `@media (max-width: X)`
       scope resolves to a WIDER measure than the base scope — narrowing the
       viewport must not widen the line.
  A1 measure_under_floor_soft (advisory) under --min-ch on a hint-only
       candidate (container class, not a paragraph selector).
  A2 measure_px_locked     (advisory)  max-width in px while the font-size
       in force is rem/em/inherited — 200% user resize (SC 1.4.4) grows the
       type but not the column, so the measure shrinks as the user scales.
  A3 measure_unresolved    (advisory)  width in %/vw/vh/calc()/clamp()/min()/
       max() or an unresolvable var() chain — no measure claimed.
  A4 no_measure_cap        (advisory)  the file set types paragraph-level
       prose but declares no width cap in ch/em anywhere.
  A5 measure_jump          (advisory)  same selector, base vs @media scope
       measures differ by more than --jump-ch (25).
  A6 measure_over_ceiling_soft (advisory)  over --max-ch on a HINT-ONLY
       candidate (container class, not a paragraph selector). A page wrapper
       at 1240px is not a line length: prose inside it may carry its own cap,
       which this static pass cannot see. Never an error.

CENSUS (counted, never convicted): max-width declarations total, candidate
rules, non-candidate width rules, ch/em/px/rem cap counts, unresolved
values, root font-size source (declared vs --root-px default), distinct
selectors carrying a cap.

Exit codes: 0 clean, 1 >=1 error (or any finding with --strict), 2 input law
(bad knob, unreadable file, zero candidate rules = vacuous, never green),
3 boundary law (protected tree; the path is never echoed).

Grounding (retrieved 2026-12-29):
  https://www.w3.org/WAI/WCAG22/Understanding/visual-presentation.html
  https://www.uxpin.com/studio/blog/optimal-line-length-for-readability/
  https://anticode.dev/designs/line-length-for-web
  https://meyerweb.com/eric/thoughts/2018/06/28/what-is-the-css-ch-unit/
  https://developer.mozilla.org/en-US/docs/Web/CSS/length#ch
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

TOOL = "typography_measure_audit_cli"
VERSION = "1.0.0"
SCHEMA = "l3-portfolio/typography-measure-audit/v1"
SOURCES = [
    "https://www.w3.org/WAI/WCAG22/Understanding/visual-presentation.html",
    "https://www.uxpin.com/studio/blog/optimal-line-length-for-readability/",
    "https://anticode.dev/designs/line-length-for-web",
    "https://meyerweb.com/eric/thoughts/2018/06/28/what-is-the-css-ch-unit/",
    "https://developer.mozilla.org/en-US/docs/Web/CSS/length#ch",
]

ERROR_LAWS = ("E1", "E2", "E3")
ADVISORY_LAWS = ("A1", "A2", "A3", "A4", "A5", "A6")

LAW_TEXT = {
    "E1": "measure_over_ceiling — resolved characters-per-line exceeds --max-ch (SC 1.4.8: 80)",
    "E2": "measure_under_floor — paragraph-level prose narrower than --min-ch",
    "E3": "measure_scope_inversion — a narrower @media scope widens the measure",
    "A1": "measure_under_floor_soft — hint-only container narrower than --min-ch",
    "A2": "measure_px_locked — px cap does not track a rem/em/inherited font-size",
    "A3": "measure_unresolved — width in %/vw/calc()/clamp()/unresolvable var(); no claim",
    "A4": "no_measure_cap — prose typed with no ch/em width cap anywhere in scope",
    "A5": "measure_jump — base vs @media scope differ by more than --jump-ch",
    "A6": "measure_over_ceiling_soft — hint-only container (a page/grid wrapper, not a "
          "paragraph selector) wider than --max-ch; prose inside may be capped further",
}

PROTECTED = ("/home/jonathon/ZWork", "/home/jonathon/Probate", "/mnt/backup")
RFC1918 = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
    r"|192\.168\.\d{1,3}\.\d{1,3}"
    r"|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b"
)

PARA_TAGS = {"p", "li", "dd", "blockquote", "figcaption", "td", "th"}
PROSE_CLASS = re.compile(
    r"(?:^|[-_])(?:prose|lede|leda|para|paragraph|blurb|summary|bodycopy|"
    r"copy|measure|text)(?:$|[-_])",
    re.I,
)
MEASURE_HINT = re.compile(
    r"measure|prose|lede|leda|para|blurb|copy|column|wrap|container|content|"
    r"text|desc|note|summary|article|body",
    re.I,
)
SKIP_ATRULES = {"font-face", "keyframes", "-webkit-keyframes", "page", "counter-style"}
LENGTH = re.compile(r"^([+-]?(?:\d+\.?\d*|\.\d+))(px|rem|em|ch)$", re.I)
VAR = re.compile(r"^var\(\s*(--[\w-]+)\s*(?:,(.*))?\)$", re.S)
IMPORTANT = re.compile(r"\s*!\s*important\s*$", re.I)
MAXWIDTH_MEDIA = re.compile(r"max-width\s*:\s*(\d+(?:\.\d+)?)px", re.I)


class Boundary(Exception):
    """Protected tree or raw LAN literal in an argument (rc 3)."""


class InputLaw(Exception):
    """Bad knob / unreadable input / vacuous scope (rc 2)."""


# ---------------------------------------------------------------- css parsing
def blank_comments(src: str) -> str:
    out = []
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        if c == "/" and src.startswith("/*", i):
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join("\n" if ch == "\n" else " " for ch in src[i:j]))
            i = j
        elif c in "\"'":
            j = i + 1
            while j < n and src[j] != c:
                j += 2 if src[j] == "\\" else 1
            j = min(j + 1, n)
            out.append(src[i:j])
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def split_decls(body: str):
    """Yield (prop, value) with paren/quote-aware ';' splitting."""
    depth, in_val = 0, False
    prop, val = "", ""
    for ch in body:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch == ":" and depth == 0 and not in_val:
            in_val = True
            continue
        if ch == ";" and depth == 0:
            if prop.strip():
                yield prop.strip().lower(), val.strip()
            prop, val, in_val = "", "", False
            continue
        if in_val:
            val += ch
        else:
            prop += ch
    if prop.strip():
        yield prop.strip().lower(), val.strip()


class Rule:
    __slots__ = ("selector", "decls", "scope", "line", "path")

    def __init__(self, selector, decls, scope, line, path):
        self.selector = selector
        self.decls = decls
        self.scope = scope
        self.line = line
        self.path = path

    def get(self, prop):
        val = None
        for p, v in self.decls:
            if p == prop:
                val = v
        return val


def parse_css(src: str, path: str):
    """Return (rules, tokens). Offset-accurate: comments blanked, strings kept."""
    text = blank_comments(src)
    rules, tokens = [], {}
    stack = []  # (kind, prelude)
    i, n, start = 0, len(text), 0
    while i < n:
        c = text[i]
        if c == "{":
            head = text[start:i].strip()
            if head.startswith("@"):
                name = head[1:].split(None, 1)[0].lower() if len(head) > 1 else ""
                stack.append((name, head))
            else:
                scope = " ".join(p for k, p in stack
                                 if k in ("media", "supports", "layer")) or None
                skipped = any(k in SKIP_ATRULES for k, _ in stack)
                body_start = i + 1
                depth, j = 1, i + 1
                while j < n and depth:
                    if text[j] == "{":
                        depth += 1
                    elif text[j] == "}":
                        depth -= 1
                    j += 1
                body = text[body_start:j - 1]
                if not skipped:
                    decls = list(split_decls(body))
                    lead = len(text[start:i]) - len(text[start:i].lstrip())
                    line = text.count("\n", 0, start + lead) + 1
                    rules.append(Rule(head, decls, scope, line, path))
                    for p, v in decls:
                        if p.startswith("--"):
                            tokens[p] = v
                i = j
                start = j
                continue
            i += 1
            start = i
            continue
        if c == "}":
            if stack:
                stack.pop()
            i += 1
            start = i
            continue
        if c == ";" and not stack:
            start = i + 1
        i += 1
    return rules, tokens


def extract_style_blocks(html: str):
    for m in re.finditer(r"<style\b[^>]*>(.*?)</style>", html, re.S | re.I):
        yield m.group(1)


# ------------------------------------------------------------- classification
def selector_parts(selector: str):
    return [s.strip() for s in selector.split(",") if s.strip()]


def rightmost_compound(part: str) -> str:
    return re.split(r"[\s>+~]+", part.strip())[-1]


def classes_of(compound: str) -> str:
    return " ".join(re.findall(r"\.([\w-]+)", compound))


def tags_of(compound: str) -> str:
    return " ".join(re.findall(r"(?:^|[\s>+~])([a-zA-Z][\w-]*)", compound)).lower()


def is_para_selector(selector: str) -> bool:
    for part in selector_parts(selector):
        comp = rightmost_compound(part)
        tags = tags_of(comp).split()
        if any(t in PARA_TAGS for t in tags):
            return True
        for cls in classes_of(comp).split():
            if PROSE_CLASS.search(cls):
                return True
    return False


def is_hint_selector(selector: str) -> bool:
    return bool(MEASURE_HINT.search(selector))


def norm_selector(selector: str) -> str:
    return " ".join(selector.split()).lower()


# ------------------------------------------------------------------ resolving
def resolve_var(value: str, tokens: dict, depth: int = 0):
    if depth > 4:
        return None
    m = VAR.match(value.strip())
    if not m:
        return value.strip()
    name, fallback = m.group(1), m.group(2)
    raw = tokens.get(name)
    if raw is None:
        raw = fallback
    if raw is None:
        return None
    return resolve_var(raw, tokens, depth + 1)


def parse_length(value: str, tokens: dict):
    """Return (number, unit) for a plain px/rem/em/ch length, else None."""
    if value is None:
        return None
    v = resolve_var(value, tokens)
    if v is None:
        return None
    v = IMPORTANT.sub("", v).strip()
    m = LENGTH.match(v)
    if not m:
        return None
    return float(m.group(1)), m.group(2).lower()


def measure_ch(length, font_px: float, root_px: float, ch_ratio: float):
    """ch-equivalent characters per line, or None when unmeasurable."""
    num, unit = length
    if unit == "ch":
        return num
    em_px = font_px * ch_ratio
    if em_px <= 0:
        return None
    if unit == "px":
        return num / em_px
    if unit == "rem":
        return num * root_px / em_px
    if unit == "em":
        return num * font_px / em_px
    return None


def media_max_px(scope):
    if not scope:
        return None
    m = MAXWIDTH_MEDIA.search(scope)
    return float(m.group(1)) if m else None


# --------------------------------------------------------------------- audit
def load_files(paths):
    files = []
    for raw in paths:
        p = Path(raw)
        try:
            rp = p.resolve()
        except OSError:
            raise InputLaw("unresolvable path")
        for prot in PROTECTED:
            if str(rp).startswith(prot):
                raise Boundary("protected tree")
        if RFC1918.search(raw):
            raise Boundary("raw LAN literal in an argument")
        if not p.is_file():
            raise InputLaw("not a file")
        if p.suffix.lower() not in (".css", ".html", ".htm"):
            raise InputLaw("bad extension")
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            raise InputLaw("unreadable file")
        if p.suffix.lower() == ".css":
            chunks = [(text, str(p))]
        else:
            chunks = [(b, str(p)) for b in extract_style_blocks(text)]
        for chunk, label in chunks:
            rules, tokens = parse_css(chunk, label)
            files.append((label, rules, tokens))
    if not files:
        raise InputLaw("no files in scope")
    return files


def audit(paths, opts):
    files = load_files(paths)
    root_px = opts["root_px"]
    findings, census = [], {
        "files": len(files), "rules": 0, "max_width_decls": 0,
        "candidate_rules": 0, "non_candidate_width_rules": 0,
        "cap_units": {"ch": 0, "em": 0, "rem": 0, "px": 0},
        "unresolved": 0, "para_selectors_typed": 0, "para_width_caps": 0,
        "distinct_capped_selectors": 0, "root_px_source": "default",
    }
    per_selector = {}  # norm selector -> list of (scope, measure, para, font_px, path, line, unit)
    for label, rules, tokens in files:
        for rule in rules:
            census["rules"] += 1
            is_root = rule.selector.strip() in (":root", "html")
            fs_own = parse_length(rule.get("font-size"), tokens)
            if is_root and fs_own and fs_own[1] in ("px", "rem"):
                root_px = fs_own[0] if fs_own[1] == "px" else fs_own[0] * opts["root_px"]
                census["root_px_source"] = "declared"
            width = rule.get("max-width")
            prop = "max-width"
            if width is None:
                bare = rule.get("width")
                if bare is not None:
                    width, prop = bare, "width"
            para = is_para_selector(rule.selector) and prop == "max-width"
            if para and fs_own is not None:
                census["para_selectors_typed"] += 1
            if width is None:
                continue
            if para:
                census["para_width_caps"] += 1
            census["max_width_decls"] += 1
            if not (para or is_hint_selector(rule.selector)):
                census["non_candidate_width_rules"] += 1
                continue
            census["candidate_rules"] += 1
            font_unit = fs_own[1] if fs_own else "inherited"
            if fs_own and fs_own[1] == "px":
                font_px = fs_own[0]
            elif fs_own and fs_own[1] == "rem":
                font_px = fs_own[0] * root_px
            elif fs_own and fs_own[1] == "em":
                font_px = fs_own[0] * root_px
            elif fs_own and fs_own[1] == "ch":
                font_px = fs_own[0] * root_px * opts["ch_ratio"]
            else:
                font_px = root_px
            length = parse_length(width, tokens)
            measure = None
            if length is not None:
                census["cap_units"][length[1]] += 1
                measure = measure_ch(length, font_px, root_px, opts["ch_ratio"])
            if measure is None:
                census["unresolved"] += 1
                findings.append({
                    "law": "A3", "severity": "advisory", "file": label,
                    "line": rule.line, "selector": rule.selector, "prop": prop,
                    "value": width, "measure_ch": None,
                    "detail": "width not measurable as a plain length",
                })
            else:
                key = norm_selector(rule.selector)
                per_selector.setdefault(key, []).append(
                    (rule.scope, measure, para, font_px, label, rule.line,
                     length[1], rule.selector))
                if measure > opts["max_ch"] and not para:
                    findings.append({
                        "law": "A6", "severity": "advisory", "file": label,
                        "line": rule.line, "selector": rule.selector,
                        "prop": prop, "value": width,
                        "measure_ch": round(measure, 2),
                        "detail": "hint-only container measures %.1fch > ceiling %gch; "
                                  "prose inside may be capped further"
                                  % (measure, opts["max_ch"]),
                    })
                elif measure > opts["max_ch"]:
                    findings.append({
                        "law": "E1", "severity": "error", "file": label,
                        "line": rule.line, "selector": rule.selector,
                        "prop": prop, "value": width,
                        "measure_ch": round(measure, 2),
                        "detail": "measure %.1fch > ceiling %gch" % (measure, opts["max_ch"]),
                    })
                elif measure < opts["min_ch"]:
                    body = font_px >= opts["body_px"]
                    law = "E2" if (para and body) else "A1"
                    findings.append({
                        "law": law, "severity": "error" if law == "E2" else "advisory",
                        "file": label, "line": rule.line, "selector": rule.selector,
                        "prop": prop, "value": width,
                        "measure_ch": round(measure, 2),
                        "detail": "measure %.1fch < floor %gch" % (measure, opts["min_ch"]),
                    })
                if length[1] == "px" and font_unit != "px":
                    findings.append({
                        "law": "A2", "severity": "advisory", "file": label,
                        "line": rule.line, "selector": rule.selector,
                        "prop": prop, "value": width,
                        "measure_ch": round(measure, 2),
                        "detail": "px cap with %s font-size: column does not track user scaling"
                                  % font_unit,
                    })
    census["distinct_capped_selectors"] = len(per_selector)
    for key, rows in sorted(per_selector.items()):
        base = [r for r in rows if r[0] is None]
        if not base:
            continue
        base_measure = base[-1][1]
        for scope, measure, _para, _fp, label, line, _unit, sel in rows:
            if scope is None:
                continue
            mx = media_max_px(scope)
            if mx is None:
                continue
            if measure > base_measure + 1e-9:
                findings.append({
                    "law": "E3", "severity": "error", "file": label, "line": line,
                    "selector": sel, "prop": "max-width", "value": scope,
                    "measure_ch": round(measure, 2),
                    "detail": "scope %s measures %.1fch vs base %.1fch (narrower viewport, wider line)"
                              % (scope, measure, base_measure),
                })
            elif abs(measure - base_measure) > opts["jump_ch"]:
                findings.append({
                    "law": "A5", "severity": "advisory", "file": label, "line": line,
                    "selector": sel, "prop": "max-width", "value": scope,
                    "measure_ch": round(measure, 2),
                    "detail": "scope %s measures %.1fch vs base %.1fch (jump > %gch)"
                              % (scope, measure, base_measure, opts["jump_ch"]),
                })
    if census["para_selectors_typed"] and census["para_width_caps"] == 0:
        findings.append({
            "law": "A4", "severity": "advisory", "file": files[0][0], "line": 0,
            "selector": "", "prop": "max-width", "value": None, "measure_ch": None,
            "detail": "%d paragraph-level rules typed with font-size; no max-width on any "
                      "paragraph-level selector in scope" % census["para_selectors_typed"],
        })
    if census["candidate_rules"] == 0 and census["para_selectors_typed"] == 0:
        raise InputLaw("vacuous scope: zero candidate width rules, no typed prose")
    findings.sort(key=lambda f: (f["file"], f["line"], f["law"], f["selector"]))
    totals = {"errors": 0, "advisories": 0, "by_law": {}}
    for f in findings:
        if f["severity"] == "error":
            totals["errors"] += 1
        else:
            totals["advisories"] += 1
        totals["by_law"][f["law"]] = totals["by_law"].get(f["law"], 0) + 1
    return {"findings": findings, "totals": totals, "census": census}


def render_md(doc, opts, limit):
    lines = ["# Typography measure audit (W355)", "",
             "schema `%s` · max-ch %g · min-ch %g · ch-ratio %g · root-px %g"
             % (SCHEMA, opts["max_ch"], opts["min_ch"], opts["ch_ratio"], opts["root_px"]),
             "", "## Totals", ""]
    t = doc["totals"]
    lines.append("errors %d · advisories %d · by law %s"
                 % (t["errors"], t["advisories"], json.dumps(t["by_law"], sort_keys=True)))
    lines += ["", "## Census", "", "```json",
              json.dumps(doc["census"], indent=2, sort_keys=True), "```", "",
              "## Findings", "", "| law | file:line | selector | value | measure (ch) |",
              "|---|---|---|---|---|"]
    for f in doc["findings"][:limit]:
        lines.append("| %s | %s:%d | `%s` | `%s` | %s |" % (
            f["law"], f["file"], f["line"], f["selector"], f["value"],
            "—" if f["measure_ch"] is None else f["measure_ch"]))
    if len(doc["findings"]) > limit:
        lines.append("")
        lines.append("… %d more (totals unchanged)" % (len(doc["findings"]) - limit))
    lines += ["", "## Laws", ""]
    for law in ERROR_LAWS + ADVISORY_LAWS:
        lines.append("- **%s** %s" % (law, LAW_TEXT[law]))
    lines += ["", "## Sources", ""]
    lines += ["- %s" % s for s in SOURCES]
    return "\n".join(lines) + "\n"


def build_parser():
    ap = argparse.ArgumentParser(prog=TOOL, description=__doc__.split("\n")[0])
    ap.add_argument("paths", nargs="+", help=".css / .html files")
    ap.add_argument("--max-ch", type=float, default=80.0)
    ap.add_argument("--min-ch", type=float, default=45.0)
    ap.add_argument("--ch-ratio", type=float, default=0.5)
    ap.add_argument("--root-px", type=float, default=16.0)
    ap.add_argument("--body-px", type=float, default=14.0)
    ap.add_argument("--jump-ch", type=float, default=25.0)
    ap.add_argument("--max-findings", type=int, default=200)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--json-out")
    ap.add_argument("--md-out")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.max_ch <= 0 or args.min_ch < 0 or args.min_ch >= args.max_ch:
        print("input law: need 0 <= --min-ch < --max-ch", file=sys.stderr)
        return 2
    if args.ch_ratio <= 0 or args.root_px <= 0 or args.body_px <= 0:
        print("input law: --ch-ratio/--root-px/--body-px must be > 0", file=sys.stderr)
        return 2
    if args.jump_ch < 0 or args.max_findings < 1:
        print("input law: --jump-ch >= 0 and --max-findings >= 1", file=sys.stderr)
        return 2
    opts = {
        "max_ch": args.max_ch, "min_ch": args.min_ch, "ch_ratio": args.ch_ratio,
        "root_px": args.root_px, "body_px": args.body_px, "jump_ch": args.jump_ch,
    }
    try:
        doc = audit(args.paths, opts)
    except Boundary as exc:
        print("boundary law: %s" % exc, file=sys.stderr)
        return 3
    except InputLaw as exc:
        print("input law: %s" % exc, file=sys.stderr)
        return 2
    doc = {
        "tool": TOOL, "version": VERSION, "schema": SCHEMA, "sources": SOURCES,
        "options": opts, "findings": doc["findings"], "totals": doc["totals"],
        "census": doc["census"], "law_text": LAW_TEXT,
    }
    shown = doc["findings"][:args.max_findings]
    payload = dict(doc, findings=shown)
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(doc, opts, args.max_findings),
                                     encoding="utf-8")
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        t = doc["totals"]
        print("%s: %d errors, %d advisories over %d candidate rules"
              % (TOOL, t["errors"], t["advisories"], doc["census"]["candidate_rules"]))
        for f in shown[:20]:
            print("  %s %s:%d %s -> %s" % (f["law"], f["file"], f["line"],
                                           f["selector"], f["detail"]))
    if doc["totals"]["errors"]:
        return 1
    if args.strict and doc["totals"]["advisories"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
