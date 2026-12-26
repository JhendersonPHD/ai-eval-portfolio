#!/usr/bin/env python3
"""check_button_type_js.py — JS-side button `type` guard auditor (W222, 2026-12-26).

Read-only, stdlib-only, offline, deterministic (no clock, no mtime; findings
sorted by file -> line -> law; JSON with ``sort_keys=True``). Walks ``*.js``
under the root plus inline ``<script>`` bodies inside ``*.html`` and judges
every button that JavaScript CREATES or INJECTS at runtime against the HTML
spec's implicit-submit default.

WHY THIS TOOL EXISTS (incumbents read before writing, all stay in force).
scripts/check_button_type_attr.py (W201, 504L, schema
``l3-portfolio/button-type/v1``) audits STATIC markup: it parses ``*.html``
with html.parser, so every ``<button`` inside a JS string literal is raw text
it never sees, and ``document.createElement('button')`` produces no markup at
all (grep of W201 for script/innerHTML: zero hits). The JS side is unowned
and the live population is real (measured 2026-12-26): 6 createElement
sites + 2 in inline scripts across site/, 54 ``<button`` literals inside JS
strings of which only 24 carry any ``type`` token (e.g.
site/svg-picture-zindex-a11y-lab-data.js: 7 literals, 0 typed;
table-wrap-grid-lazy-button-type-lab-data.js: 7 literals, 2 typed).

The footgun is the same SPEC default W201 cites, reached through a different
medium: MDN's button reference
(https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button,
re-fetched via web_search 2026-12-26) — submit "is the default if the
attribute is not specified ... or if the attribute is an empty or invalid
value". A button a script injects into a live <form> (filters, toolbars,
modal footers) silently joins the implicit-submission path.

Detection model (offline, lexical):
  * CODE REGIONS ONLY. HTML comments and <script type="text/template"> bodies
    are blanked from html files first (length-preserving); inside JS, line
    comments, block comments and string/template CONTENTS are masked to spaces
    for the createElement law, so a tutorial comment mentioning
    createElement('button') cannot fire. The injection law conversely READS
    string literals — that is where injected markup lives.
  * CREATION: ``(document|window).createElement('button')`` bound to a name.
    GUARDED iff any statement touching that name sets a type: name.type = X,
    name.setAttribute('type', X), name.attr('type', X) (jQuery idiom) or
    Object.assign(name, {type: ...}). X a quoted valid token -> guarded clean;
    X a non-literal expression -> guarded with advisory A2 (value unverifiable
    statically); no guard -> J3.
  * INJECTION: every ``<button`` inside a string/template literal is judged by
    the tag's attribute list: no type attribute -> J1 (J1F when the enclosing
    function name, or the file name, mentions form/submit/search/login);
    type token empty or not button/submit/reset after HTML-entity decode ->
    J2; type="${expr}" -> A3 (token is data, not markup).

Laws (schema ``l3-portfolio/button-type-js/v1``):
 J1  injected_button_missing_type
 J1F same, form-shaped scope (upgrade: likely live submission)
 J2  injected_invalid_type_token
 J3  unguarded_created_button
 A1  created button interpolated into a <form literal
 A2  dynamic_type_assignment (created button typed from a variable)
 A3  interpolated_type_token in an injected literal

Input/output laws (W201-parity): root missing/not a directory -> rc 2, no
traceback; --top < 1 -> rc 2. SFW law: shared BANNED_SFW_TOKENS from
scripts/check_srcset_width_audit.py (single list, never a copy), word-boundary;
a hit exits rc 3 naming only the offending PATH, never the matched text.
site/page.html NEVER READ (hard-excluded at walk time; owner directive).
Unreadable file counted in errors_read. Deterministic: rerun byte-identical.

exit codes: 0 clean · 1 findings (or advisories with --strict-advisories)
· 2 input law · 3 SFW refusal.

Usage: check_button_type_js.py [ROOT] [--json] [--quiet] [--summary-only]
                               [--top N] [--strict-advisories]
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from check_srcset_width_audit import BANNED_SFW_TOKENS  # noqa: E402

SCHEMA = "l3-portfolio/button-type-js/v1"
DEFAULT_ROOT = "site"
EXCLUDED_NAME = "page.html"  # owner directive: never read
VALID_TYPES = ("button", "submit", "reset")
FORMISH = re.compile(r"form|submit|search|login", re.I)

CE_SHAPE_RE = re.compile(
    r"(?:(?:const|let|var)\s+|(?<![.\w$]))([A-Za-z_$][\w$]*)\s*=\s*"
    r"(?:document|window)\s*\.\s*createElement\s*\(\s*")
CE_ARG_RE = re.compile(r"['\"`]button['\"`]\s*\)", re.I)
NAMED_FUNC_RE = re.compile(
    r"function\s+([A-Za-z_$][\w$]*)\s*\(|"
    r"(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:function\b|\([^()]*\)\s*=>|[A-Za-z_$][\w$]*\s*=>)")
ATTR_RE = re.compile(
    r"([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*(\"([^\"]*)\"|'([^']*)'|([^\s\"'>`]+))")
BUTTON_IN_LIT_RE = re.compile(r"<button\b", re.I)
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
TEMPLATE_TAG_RE = re.compile(
    r"<(script|textarea)\b[^>]*\btype\s*=\s*[\"']?[^\"'>]*(template|handlebars)[^>]*>(.*?)</\1>",
    re.S | re.I)
SCRIPT_TAG_RE = re.compile(r"<script\b([^>]*)>(.*?)</script>", re.S | re.I)
SCRIPT_NOT_JS_RE = re.compile(r"type\s*=\s*(?:\"([^\"]+)\"|'([^']+)')", re.I)
JS_TYPES = ("text/javascript", "module", "text/babel", "application/javascript")

ERROR_LAWS = ("J1", "J1F", "J2", "J3")
ADVISORY_LAWS = ("A1", "A2", "A3")
ALL_LAWS = ERROR_LAWS + ADVISORY_LAWS
LAW_WEIGHT = {"J1F": 6, "J3": 5, "J2": 4, "J1": 3, "A1": 2, "A2": 2, "A3": 1}


# ---------------------------------------------------------------- lexing
def mask_js(src: str) -> Tuple[str, List[Tuple[int, int, str, str, bool]]]:
    """Blank comments and string/template contents; report literal spans.

    Returns (masked_text_same_length, literals) with literals entries
    (start, end, kind, raw_value, unterminated). Newlines are preserved so
    positions and line counts survive.
    """
    out = list(src)
    literals: List[Tuple[int, int, str, str, bool]] = []
    n = len(src)
    i = 0

    def blank(a: int, b: int) -> None:
        for k in range(a, b):
            if out[k] != "\n":
                out[k] = " "

    while i < n:
        c = src[i]
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            j = src.find("\n", i)
            j = n if j < 0 else j
            blank(i, j)
            i = j
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "*":
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            blank(i, j)
            i = j
            continue
        if c in "\"'":
            j = i + 1
            closed = False
            while j < n:
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == c:
                    closed = True
                    j += 1
                    break
                if src[j] == "\n":
                    break
                j += 1
            value = src[i + 1 : j - 1] if closed else src[i + 1 : j]
            literals.append((i, j, "str", value, not closed))
            blank(i + 1, j - 1 if closed else j)
            i = j
            continue
        if c == "`":
            j = i + 1
            closed = False
            while j < n:
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == "`":
                    closed = True
                    j += 1
                    break
                j += 1
            value = src[i + 1 : j - 1] if closed else src[i + 1 : j]
            literals.append((i, j, "tpl", value, not closed))
            blank(i + 1, j - 1 if closed else j)
            i = j
            continue
        i += 1
    return "".join(out), literals


def _tag_end(seg: str) -> int:
    i = 0
    q: Optional[str] = None
    while i < len(seg):
        c = seg[i]
        if q:
            if c == q:
                q = None
        elif c in "\"'":
            q = c
        elif c == ">":
            return i
        i += 1
    return len(seg)


def _get_attr(attrs: str, name: str) -> Tuple[Optional[str], bool, int]:
    vals: List[Optional[str]] = []
    for m in ATTR_RE.finditer(attrs):
        if m.group(1).lower() == name:
            v = m.group(3) if m.group(3) is not None else (
                m.group(4) if m.group(4) is not None else m.group(5))
            vals.append(v)
    return (vals[0] if vals else None), bool(vals), (len(vals) - 1 if len(vals) > 1 else 0)


def _enclosing_function(src: str, pos: int) -> Optional[str]:
    name: Optional[str] = None
    for m in NAMED_FUNC_RE.finditer(src[:pos]):
        name = m.group(1) or m.group(2) or name
    return name


# ---------------------------------------------------------------- scan
def _guard_state(masked: str, raw: str, name: str) -> Tuple[bool, bool]:
    """Return (guarded, dynamic). Patterns match on masked code so a comment
    or unrelated string cannot fake a guard; the right-hand side is read from
    the RAW text at the same offset (masking blanks string contents)."""
    pats = (rf"{re.escape(name)}\s*\.\s*type\s*=",
            rf"{re.escape(name)}\s*\.\s*setAttribute\s*\(\s*['\"]type['\"]\s*,",
            rf"{re.escape(name)}\s*\.\s*attr\s*\(\s*['\"]type['\"]\s*,",
            rf"Object\s*\.\s*assign\s*\(\s*{re.escape(name)}\s*,\s*\{{[^}}]*\btype\s*:")
    for pat in pats:
        for m in re.finditer(pat, masked):
            tail = raw[m.end(): m.end() + 100].lstrip()
            lit = re.match(r"['\"]([^'\"]*)['\"]", tail)
            if lit:
                if lit.group(1).strip().lower() in VALID_TYPES:
                    return True, False
                return True, True  # static but empty/odd literal
            if tail and tail[0] not in ";,)}":
                return True, True  # dynamic expression
    return False, False


def scan_target(rel: str, text: str, is_html: bool) -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    counters = {k: 0 for k in ("script_spans", "literals_scanned", "buttons_seen",
                               "clean_typed", "created_buttons", "guarded",
                               "duplicate_type_attrs")}
    truncated = False
    if is_html:
        scrubbed = HTML_COMMENT_RE.sub(lambda m: " " * len(m.group(0)), text)
        scrubbed = TEMPLATE_TAG_RE.sub(lambda m: " " * len(m.group(0)), scrubbed)
        spans: List[Tuple[int, str]] = []
        for m in SCRIPT_TAG_RE.finditer(scrubbed):
            tm = SCRIPT_NOT_JS_RE.search(m.group(1) or "")
            if tm:
                tv = (tm.group(1) or tm.group(2) or "").strip().lower()
                if tv and not any(tv.startswith(j) for j in JS_TYPES):
                    continue
            spans.append((m.start(2), m.group(2)))
    else:
        spans = [(0, text)]
    created_names: List[Tuple[int, str, bool, bool]] = []  # (abs_pos, name, guarded, dynamic)
    offsets = _line_offsets(text)
    for base, body in spans:
        counters["script_spans"] += 1
        masked, literals = mask_js(body)
        for (ls, le, kind, val, unter) in literals:
            if unter:
                truncated = True
            if not BUTTON_IN_LIT_RE.search(val):
                continue
            counters["literals_scanned"] += 1
            fn = _enclosing_function(body, ls)
            scope_hint = fn or Path(rel).stem
            for bm in BUTTON_IN_LIT_RE.finditer(val):
                counters["buttons_seen"] += 1
                abs_pos = base + ls + bm.start()
                seg = val[bm.end():]
                attrs = seg[: _tag_end(seg)]
                type_val, has_type, dup = _get_attr(attrs, "type")
                counters["duplicate_type_attrs"] += dup
                if not has_type:
                    law = "J1F" if FORMISH.search(scope_hint) else "J1"
                    findings.append({"law": law, "pos": abs_pos,
                                     "detail": "injected <button> without a type attribute"})
                else:
                    tv = type_val or ""
                    if "${" in tv:
                        advisories.append({"law": "A3", "pos": abs_pos,
                                           "detail": f"injected type token is interpolated ({tv!r})"})
                    else:
                        tok = html.unescape(tv).strip().lower()
                        if tok in VALID_TYPES:
                            counters["clean_typed"] += 1
                        else:
                            findings.append({"law": "J2", "pos": abs_pos,
                                             "detail": f"injected type token {tv!r} not in button/submit/reset"})
        for m in CE_SHAPE_RE.finditer(masked):
            name = m.group(1)
            if not name or not CE_ARG_RE.match(body[m.end(): m.end() + 20].lstrip()):
                continue
            counters["created_buttons"] += 1
            guarded, dynamic = _guard_state(masked, body, name)
            created_names.append((base + m.start(), name, guarded, dynamic))
            if guarded:
                counters["guarded"] += 1
                if dynamic:
                    advisories.append({"law": "A2", "pos": base + m.start(),
                                       "detail": f"created button '{name}' typed from a dynamic expression"})
            else:
                findings.append({"law": "J3", "pos": base + m.start(),
                                 "detail": f"createElement('button') bound to '{name}' never assigns a static type"})
    # A1: created button interpolated into a <form literal
    if created_names:
        for base, body in spans:
            _m, literals = mask_js(body)
            for (ls, le, kind, val, _u) in literals:
                if "<form" not in val.lower():
                    continue
                for (_p, name, _g, _d) in created_names:
                    if ("${" + name + "}") in val or re.search(
                            r"[+]\s*" + re.escape(name) + r"\b|\b" + re.escape(name) + r"\s*[+]", val):
                        advisories.append({"law": "A1", "pos": base + ls + 1,
                                           "detail": f"created button '{name}' interpolated into a <form literal"})
    for f in findings + advisories:
        f["line"] = _offset_to_line(offsets, f.pop("pos"))
    findings.sort(key=lambda f: (f["line"], f["law"]))
    advisories.sort(key=lambda f: (f["line"], f["law"]))
    return {"file": rel, "counters": counters, "truncated_template": truncated,
            "findings": [{"law": f["law"], "line": f["line"], "detail": f["detail"]} for f in findings],
            "advisories": [{"law": a["law"], "line": a["line"], "detail": a["detail"]} for a in advisories]}


def _line_offsets(text: str) -> List[int]:
    offs = [0]
    for i, c in enumerate(text):
        if c == "\n":
            offs.append(i + 1)
    return offs


def _offset_to_line(offs: List[int], pos: int) -> int:
    lo, hi = 0, len(offs) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if offs[mid] <= pos:
            lo = mid
        else:
            hi = mid - 1
    return lo + 1


# ---------------------------------------------------------------- walk/run
def iter_files(root: Path) -> Iterable[Tuple[Path, bool]]:
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.name == EXCLUDED_NAME:
            continue
        suf = p.suffix.lower()
        if suf == ".html":
            yield p, True
        elif suf == ".js":
            yield p, False


_SFW_TOKENS = {t.lower() for t in BANNED_SFW_TOKENS}


def sfw_hit(text: str) -> bool:
    return any(w in _SFW_TOKENS for w in re.findall(r"[a-zA-Z]+", text.lower()))


def run(root: Path, strict: bool, top: Optional[int]) -> Dict[str, Any]:
    reports: List[Dict[str, Any]] = []
    law_counts = {k: 0 for k in ALL_LAWS}
    agg = {k: 0 for k in ("script_spans", "literals_scanned", "buttons_seen",
                          "clean_typed", "created_buttons", "guarded",
                          "duplicate_type_attrs")}
    files = errors = 0
    for p, is_html in iter_files(root):
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            errors += 1
            continue
        files += 1
        if sfw_hit(text):
            return {"sfw_page": p.as_posix()}
        rep = scan_target(p.as_posix(), text, is_html)
        reports.append(rep)
        for f in rep["findings"]:
            law_counts[f["law"]] += 1
        for a in rep["advisories"]:
            law_counts[a["law"]] += 1
        for k, v in rep["counters"].items():
            agg[k] += v
    n_find = sum(len(r["findings"]) for r in reports)
    n_adv = sum(len(r["advisories"]) for r in reports)
    if top is not None:
        ranked = sorted((dict(f, file=r["file"]) for r in reports for f in r["findings"]),
                        key=lambda f: (-LAW_WEIGHT.get(f["law"], 0), f["file"], f["line"]))[:top]
        return {"schema": SCHEMA, "top": ranked, "files": files}
    return {"schema": SCHEMA, "root": root.as_posix(), "files": files,
            "findings": n_find, "advisories": n_adv, "errors_read": errors,
            "by_law": law_counts, "counters": agg,
            "strict_advisories": strict, "reports": reports}


def render_md(res: Dict[str, Any]) -> str:
    c = res["counters"]
    lines = [f"# JS-injected button type guard audit ({res['schema']})", "",
             f"- root: `{res['root']}` · files scanned: {res['files']}",
             f"- created buttons: {c['created_buttons']} (guarded {c['guarded']})",
             f"- injected <button in literals: {c['buttons_seen']} (clean typed {c['clean_typed']}; "
             f"duplicate type attrs {c['duplicate_type_attrs']})",
             f"- **findings: {res['findings']}** · advisories: {res['advisories']}", "",
             "| law | count |", "|---|---|"]
    lines += [f"| {k} | {res['by_law'][k]} |" for k in ALL_LAWS]
    lines.append("")
    for rep in res["reports"]:
        if rep["findings"] or rep["advisories"]:
            lines.append(f"## `{rep['file']}`")
            for f in rep["findings"]:
                lines.append(f"- **{f['law']}** line {f['line']}: {f['detail']}")
            for a in rep["advisories"]:
                lines.append(f"- _{a['law']}_ line {a['line']}: {a['detail']}")
            lines.append("")
    if res["findings"] == 0:
        lines.append("No JS-injected button type findings.")
    return "\n".join(lines) + "\n"


def main(argv: List[str]) -> int:
    ap = argparse.ArgumentParser(prog="check_button_type_js.py")
    ap.add_argument("root", nargs="?", default=DEFAULT_ROOT)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--summary-only", action="store_true")
    ap.add_argument("--top", type=int, default=None)
    ap.add_argument("--strict-advisories", action="store_true")
    a = ap.parse_args(argv)
    if a.top is not None and a.top < 1:
        print("--top must be >= 1", file=sys.stderr)
        return 2
    root = Path(a.root)
    if not root.is_dir():
        print(f"root not found: {a.root}", file=sys.stderr)
        return 2
    res = run(root, a.strict_advisories, a.top)
    if "sfw_page" in res:
        print(f"SFW refusal: {res['sfw_page']}", file=sys.stderr)
        return 3
    if a.top is not None:
        if a.json:
            print(json.dumps(res, sort_keys=True, indent=1))
        else:
            for f in res["top"]:
                print(f"{f['law']}\t{f['file']}:{f['line']}\t{f['detail']}")
        return 1 if res["top"] else 0
    rc = 1 if res["findings"] or (a.strict_advisories and res["advisories"]) else 0
    if a.json:
        print(json.dumps(res, sort_keys=True, indent=1))
    elif a.summary_only:
        print(f"files={res['files']} findings={res['findings']} advisories={res['advisories']}")
    elif a.quiet:
        pass
    else:
        print(render_md(res), end="")
    return rc


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
