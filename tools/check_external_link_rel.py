#!/usr/bin/env python3
"""check_external_link_rel.py — JS-side external-link rel auditor (W223, 2026-12-26).

Read-only, stdlib-only, offline, deterministic (no clock, no mtime; findings
sorted by file -> line -> law; JSON with ``sort_keys=True``). Walks ``*.html``
plus ``*.js`` under the root and judges every link a script INJECTS or CREATES
at runtime for the safe-rel tokens: an ``<a target=_blank>`` written inside a
JS string/template literal, and a browsing context opened inside an INLINE
``<script>`` body of an HTML page (``window.open`` / ``.target = "_blank"``).

WHY THIS TOOL EXISTS (incumbents read before writing, all stay in force).
Four rel tools already judge STATIC markup, none sees this axis:
  * scripts/check_anchor_rel_noopener.py (W107, 463L, schema
    l3-portfolio/anchor-rel-noopener/v1) — html.parser over a/area/form/base;
    its JS half (J1/J2) walks ONLY standalone ``*.js`` files with a raw-line
    window heuristic; ``<script>`` bodies inside HTML are never parsed, and a
    ``<a`` inside a JS string is raw text to html.parser.
  * scripts/check_ext_link_rel.py (W337) / scripts/link_target_rel_audit_cli.py
    / tools/external_link_lint.py — html.parser, static anchors only.
The live population is real (measured 2026-12-26): 28 ``<a`` literals inside
site/*.js strings, window.open + target=_blank assignments inside inline
<script> bodies of several site/*.html pages — zero of it visible to any
rel-checker in the suite.

The law is the same one MDN documents for the static case, reached through a
script instead of markup (developer.mozilla.org/en-US/docs/Web/HTML/Reference/
Attributes/rel/noopener + /rel/noreferrer, fetched via web_search 2026-12-26):
a link that opens a new browsing context hands the opened document a live
``window.opener`` back — reverse tabnabbing (OWASP
owasp.org/www-community/attacks/Reverse_Tabnabbing) — ``noopener`` nulls it,
``noreferrer`` implies it plus suppressing the Referer header, ``opener``
EXPLICITLY re-attaches it and wins over a co-declared ``noopener``. Chrome 88+
applies an implicit noopener to ``target=_blank`` only — not named windows,
never ``window.open`` — so an unguarded injected link still carries the vector
for every other engine and feature string.

Detection model (offline, lexical — mirrors W222's masking discipline):
  * CODE REGIONS ONLY. HTML comments and <script type="text/template"> /
    application/json / ld+json bodies are blanked; within JS, comment and
    string CONTENTS are masked for structural matching while literal values
    stay readable — so a guard written only inside a comment can never fake
    compliance, and markup inside a literal is judged as the string it is.
  * INJECTION: every ``<a`` inside a string/template literal is judged by the
    tag's attribute list (quote-aware): a target that creates a context
    (``_blank`` or any named window; ``_self``/``_top``/``_parent``/empty are
    inert) with no ``noopener``/``noreferrer`` token in rel -> L1; a rel that
    carries ``opener`` -> L2 (intent conflict / explicit reattach).
  * CREATION (inline <script> only — .js creation shapes belong to W107 J1/J2
    and this tool stays silent there, proven by pin 5): ``window.open(`` whose
    nearby literals never name ``noopener``/``noreferrer`` -> L3; a member
    ``.target = "_blank"`` (or named) whose ``rel`` assignment in the +-3-line
    MASKED window is absent or carries no safe token in a real string literal
    -> L3.

Laws (schema ``l3-portfolio/external-link-rel/v1``):
 L1  injected_blank_unsafe      injected <a> opens a context, rel missing or
                                without noopener/noreferrer (blank or named)
 L2  injected_opener_reattach   injected <a> rel carries `opener`
 L3  inline_context_unguarded   window.open / .target=_blank in an INLINE
                                script with no safe-token rel guard
 A1  noopener_only_referrer     injected blank guarded by noopener but not
                                noreferrer (Referer still names this origin)
 A2  interpolated_target_or_rel target/rel token is data (${expr}) —
                                statically unverifiable, reported not hidden
 A3  rel_token_case             safe token not equal to its own lowercase
                                (spec-valid; house style is lowercase)

Input/output laws (W201/W222-parity): root missing/not a directory -> rc 2, no
traceback; --top < 1 -> rc 2. SFW law: shared BANNED_SFW_TOKENS from
scripts/check_srcset_width_audit.py (single list, never a copy), word-boundary;
a hit exits rc 3 naming only the offending PATH, never the matched text.
site/page.html NEVER READ (hard-excluded at walk time; owner directive).
Unreadable file counted in errors_read. Deterministic: rerun byte-identical.

exit codes: 0 clean · 1 findings (or advisories with --strict-advisories)
· 2 input law · 3 SFW refusal.

Usage: check_external_link_rel.py [ROOT] [--json] [--quiet] [--summary-only]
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
for _p in (str(HERE), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from check_srcset_width_audit import BANNED_SFW_TOKENS  # noqa: E402
from check_button_type_js import (  # noqa: E402  (W222 sibling: shared lexer)
    HTML_COMMENT_RE, JS_TYPES, SCRIPT_NOT_JS_RE, SCRIPT_TAG_RE, TEMPLATE_TAG_RE,
    _get_attr, _line_offsets, _offset_to_line, _tag_end, mask_js)

SCHEMA = "l3-portfolio/external-link-rel/v1"
DEFAULT_ROOT = "site"
EXCLUDED_NAME = "page.html"  # owner directive: never read

RESERVED_INERT = ("_self", "_top", "_parent", "")
SAFE_TOKENS = ("noopener", "noreferrer")
A_IN_LIT_RE = re.compile(r"<a\b", re.I)
WO_RE = re.compile(r"\bwindow\s*\.\s*open\s*\(")
TGT_ASSIGN_RE = re.compile(r"""\.\s*target\s*=\s*""")
REL_SHAPE_RE = re.compile(r"""\.\s*rel\s*=\s*|(?:^|[{,]\s)rel\s*:""")
JSWIN = 3  # lines around a target assignment searched for a rel guard (W107 parity)

ERROR_LAWS = ("L1", "L2", "L3")
ADVISORY_LAWS = ("A1", "A2", "A3")
ALL_LAWS = ERROR_LAWS + ADVISORY_LAWS
LAW_WEIGHT = {"L2": 6, "L3": 5, "L1": 4, "A1": 2, "A2": 2, "A3": 1}

_SFW_TOKENS = {t.lower() for t in BANNED_SFW_TOKENS}


def sfw_hit(text: str) -> bool:
    return any(w in _SFW_TOKENS for w in re.findall(r"[a-zA-Z]+", text.lower()))


def rel_tokens(rel_val: Optional[str]) -> Tuple[List[str], List[str]]:
    """(raw tokens, lowercased tokens) of a rel attribute value."""
    raw = (rel_val or "").split()
    return raw, [t.lower() for t in raw]


def judge_anchor_attrs(attrs: str) -> Dict[str, Any]:
    """Extract the target/rel/href facts of one injected <a> tag."""
    tv, has_t, _ = _get_attr(attrs, "target")
    rv, has_r, dup_r = _get_attr(attrs, "rel")
    hv, has_h, _ = _get_attr(attrs, "href")
    return {"has_target": has_t, "target": tv, "has_rel": has_r, "rel": rv,
            "rel_dup": dup_r, "has_href": has_h, "href": hv}


def iter_files(root: Path) -> Iterable[Tuple[Path, bool]]:
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.name == EXCLUDED_NAME:
            continue
        suf = p.suffix.lower()
        if suf in (".html", ".htm"):
            yield p, True
        elif suf == ".js":
            yield p, False


def script_spans(text: str, is_html: bool) -> List[Tuple[int, str]]:
    """JS regions of a file: whole .js body, or inline <script> bodies of HTML
    with comments/template/non-JS types blanked first (length-preserving)."""
    if not is_html:
        return [(0, text)]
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
    return spans


def _lit_has_safe(literals, lo: int, hi: int) -> bool:
    for (ls, _le, _k, val, _u) in literals:
        if ls < hi and ls >= lo and re.search(r"\b(?:noopener|noreferrer)\b", val, re.I):
            return True
    return False


def scan_target(rel: str, text: str, is_html: bool) -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    counters = {k: 0 for k in ("script_spans", "literals_scanned", "anchors_seen",
                               "context_anchors", "safe_injected", "named_target",
                               "rel_duplicate_tokens", "window_open_calls",
                               "target_assigns", "assigns_guarded")}
    truncated = False
    offsets = _line_offsets(text)
    spans = script_spans(text, is_html)
    for base, body in spans:
        if not body.strip():
            continue
        counters["script_spans"] += 1
        masked, literals = mask_js(body)
        # ---- injected <a> markup literals
        for (ls, le, _kind, val, unter) in literals:
            if unter:
                truncated = True
            if not A_IN_LIT_RE.search(val):
                continue
            counters["literals_scanned"] += 1
            for am in A_IN_LIT_RE.finditer(val):
                counters["anchors_seen"] += 1
                abs_pos = base + ls + am.start()
                seg = val[am.end():]
                facts = judge_anchor_attrs(seg[: _tag_end(seg)])
                tv = facts["target"]
                if not facts["has_target"]:
                    continue  # no target: opens no new context; static half is W337's
                raw_rel, toks = rel_tokens(facts["rel"])
                counters["rel_duplicate_tokens"] += facts["rel_dup"]
                dynamic = bool(tv and "${" in tv) or bool(facts["rel"] and "${" in facts["rel"])
                tk = html.unescape(tv or "").strip().lower()
                named = bool(tk) and tk not in RESERVED_INERT and tk != "_blank"
                if named:
                    counters["named_target"] += 1
                if tk == "_blank" or named:
                    counters["context_anchors"] += 1
                    if dynamic:
                        advisories.append({"law": "A2", "pos": abs_pos, "detail":
                                           "injected anchor target/rel token is interpolated"})
                    elif "opener" in toks:
                        findings.append({"law": "L2", "pos": abs_pos, "detail":
                                         "rel carries 'opener', re-attaching window.opener "
                                         "(it wins over a co-declared noopener)"})
                    elif not (set(toks) & set(SAFE_TOKENS)):
                        findings.append({"law": "L1", "pos": abs_pos, "detail":
                                         "injected <a target=%r> opens a context with no "
                                         "noopener/noreferrer in rel" % (tv or "")})
                    else:
                        counters["safe_injected"] += 1
                        if not any(t in SAFE_TOKENS for t in raw_rel):
                            advisories.append({"law": "A3", "pos": abs_pos, "detail":
                                               "safe rel token is not lowercase (%s)" %
                                               ", ".join(raw_rel)})
                        if "noreferrer" not in toks and tk == "_blank":
                            advisories.append({"law": "A1", "pos": abs_pos, "detail":
                                               "noopener severs opener but the Referer "
                                               "header still names this origin"})
        # ---- creation shapes: INLINE scripts only (standalone .js = W107 J1/J2)
        if not is_html:
            continue
        lines = body.splitlines()
        line_start = []
        pos = 0
        for ln in lines:
            line_start.append(pos)
            pos += len(ln) + 1
        for m in WO_RE.finditer(masked):
            counters["window_open_calls"] += 1
            # W107 J2 verbatim parity: the only guard is a quoted 'noopener'
            # token on the SAME line at/after the call (the feature string);
            # a rel assignment elsewhere in scope does not guard window.open.
            li = bisect_line(line_start, m.start())
            stmt = body[m.start(): line_start[li] + len(lines[li])][:240]
            if not re.search(r"""['"][^'"]*\bnoopener\b""", stmt):
                findings.append({"law": "L3", "pos": base + m.start(), "detail":
                                 "inline window.open() feature string omits "
                                 "noopener/noreferrer"})
        for m in TGT_ASSIGN_RE.finditer(masked):
            tail = body[m.end(): m.end() + 60].lstrip()
            lit = re.match(r"""['"]([^'"]*)['"]""", tail)
            if not lit:
                continue  # dynamic assignment: unverifiable, W107 J1 territory
            v = lit.group(1).strip().lower()
            if v in RESERVED_INERT:
                continue
            counters["target_assigns"] += 1
            # locate line, build +-JSWIN window in both masked (shape) and raw
            # (literal values); a guard only inside a comment cannot count.
            idx = bisect_line(line_start, m.start())
            lo = line_start[max(0, idx - JSWIN)]
            hi = (line_start[min(len(line_start) - 1, idx + JSWIN)]
                  + len(lines[min(len(lines) - 1, idx + JSWIN)])) if lines else len(body)
            win_m = masked[lo:hi]
            guard = bool(REL_SHAPE_RE.search(win_m)) and _lit_has_safe(literals, lo, hi)
            if guard:
                counters["assigns_guarded"] += 1
            else:
                findings.append({"law": "L3", "pos": base + m.start(), "detail":
                                 "runtime link opens %r with no rel="
                                 "noopener/noreferrer guard within %d lines"
                                 % (lit.group(1), JSWIN)})
    for f in findings + advisories:
        f["line"] = _offset_to_line(offsets, f.pop("pos"))
    findings.sort(key=lambda f: (f["line"], f["law"]))
    advisories.sort(key=lambda f: (f["line"], f["law"]))
    return {"file": rel, "counters": counters, "truncated_template": truncated,
            "findings": [{"law": f["law"], "line": f["line"], "detail": f["detail"]} for f in findings],
            "advisories": [{"law": a["law"], "line": a["line"], "detail": a["detail"]} for a in advisories]}


def bisect_line(line_start: List[int], pos: int) -> int:
    lo, hi = 0, len(line_start) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if line_start[mid] <= pos:
            lo = mid
        else:
            hi = mid - 1
    return lo


def run(root: Path, strict: bool, top: Optional[int]) -> Dict[str, Any]:
    reports: List[Dict[str, Any]] = []
    nfiles = 0
    errors_read = 0
    merged: List[Dict[str, Any]] = []
    total_c = {k: 0 for k in reports_counter_keys()}
    for p, is_html in iter_files(root):
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            errors_read += 1
            continue
        rel = p.relative_to(root).as_posix()
        if sfw_hit(text):
            return {"schema": SCHEMA, "sfw_page": rel}
        nfiles += 1
        rep = scan_target(rel, text, is_html)
        reports.append(rep)
        for k, v in rep["counters"].items():
            total_c[k] = total_c.get(k, 0) + v
        for f in rep["findings"]:
            merged.append({"law": f["law"], "file": rel, "line": f["line"], "detail": f["detail"]})
        for a in rep["advisories"]:
            merged.append({"law": a["law"], "file": rel, "line": a["line"], "detail": a["detail"]})
    merged.sort(key=lambda f: (f["file"], f["line"], f["law"]))
    by_law = {law: sum(1 for f in merged if f["law"] == law) for law in ALL_LAWS}
    out: Dict[str, Any] = {
        "schema": SCHEMA, "root": str(root), "files": nfiles,
        "findings": sum(1 for f in merged if f["law"] in ERROR_LAWS),
        "advisories": sum(1 for f in merged if f["law"] in ADVISORY_LAWS),
        "errors_read": errors_read, "by_law": by_law, "counters": total_c,
        "strict_advisories": strict, "reports": reports}
    if top is not None:
        ranked = sorted((f for f in merged if f["law"] in ERROR_LAWS or strict),
                        key=lambda f: (-LAW_WEIGHT[f["law"]], f["file"], f["line"]))
        out["top"] = ranked[:top]
    return out


def reports_counter_keys() -> Tuple[str, ...]:
    return ("script_spans", "literals_scanned", "anchors_seen", "context_anchors",
            "safe_injected", "named_target", "rel_duplicate_tokens",
            "window_open_calls", "target_assigns", "assigns_guarded")


def render_md(res: Dict[str, Any]) -> str:
    c = res["counters"]
    lines = [
        "# external-link rel audit (JS-injected / inline) — `%s`" % res["root"], "",
        "- files: %d · errors_read: %d" % (res["files"], res["errors_read"]),
        "- injected anchors in JS literals: %d (context-creating %d, safe %d, named-target %d, rel token dupes %d)" % (
            c["anchors_seen"], c["context_anchors"], c["safe_injected"],
            c["named_target"], c["rel_duplicate_tokens"]),
        "- inline creation sites: window.open %d · .target assigns %d (guarded %d)" % (
            c["window_open_calls"], c["target_assigns"], c["assigns_guarded"]),
        "- **findings: %d** (L1 %d · L2 %d · L3 %d) · advisories: %d (A1 %d · A2 %d · A3 %d)" % (
            res["findings"], res["by_law"]["L1"], res["by_law"]["L2"], res["by_law"]["L3"],
            res["advisories"], res["by_law"]["A1"], res["by_law"]["A2"], res["by_law"]["A3"]),
        ""]
    if res["findings"] or res["advisories"]:
        lines.append("| law | file | line | detail |")
        lines.append("|---|---|---:|---|")
        for rep in res["reports"]:
            for f in rep["findings"]:
                lines.append("| %s | `%s` | %d | %s |" % (f["law"], rep["file"], f["line"], f["detail"]))
            for a in rep["advisories"]:
                lines.append("| %s | `%s` | %d | %s |" % (a["law"], rep["file"], a["line"], a["detail"]))
        lines.append("")
    lines.append("Laws: L1 injected <a target> with no noopener/noreferrer · L2 rel carries"
                 " opener · L3 inline window.open/.target=_blank unguarded (standalone .js is"
                 " W107 J1/J2 territory, intentionally not duplicated). A1 noopener without"
                 " noreferrer (Referer leak) · A2 interpolated token · A3 non-lowercase token.")
    return "\n".join(lines) + "\n"


def main(argv: List[str]) -> int:
    ap = argparse.ArgumentParser(prog="check_external_link_rel.py")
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
