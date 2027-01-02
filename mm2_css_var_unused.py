#!/usr/bin/env python3
r"""mm2_css_var_unused.py — root custom-property LIVENESS auditor.

Pure stdlib, offline, no clock, no RNG, byte-deterministic. Spot CSS variables
declared on the document root (``:root`` / ``html``) that no live ``var()``
consumer ever references — plus the value-level deadness the name-level
incumbents structurally cannot see.

WHY THIS IS NOT A SECOND COPY OF THE STANDING LAW
-------------------------------------------------
``scripts/css_unused_custom_prop_cli.py`` (W269, schema
``l3-portfolio/css-unused-custom-prop/v1``) owns the corpus-wide name-level
fixed point: ``L1 unused_declared`` over EVERY scope, ``L2`` dangling refs,
``L3`` dead chains, ``L4`` case-mismatch refs, advisories A1/A2/A4/A5/A6.
Four root-scoped axes it cannot express are this module's, and each is
design-token hygiene:

1. **Root focus.** L1 buries the class of unused token that costs real
   design-system weight: tokens declared on the BARE root — the palette, the
   spacing scale, the radii — with zero live consumers anywhere. A bare root
   block is hand-authored, so a root-unused token is always authorship drift,
   never a framework leak. This auditor JUDGES only bare-root declarations.
2. **Value-level deadness.** Two bare-root declarations of one token in the
   same document (no media guard, no qualifier — e.g. a ``:root{}`` block and
   an ``html{}`` block, which are the same element): the earlier VALUE is
   overridden at identical scope and specificity, dead bytes that look like a
   live palette entry. L1's name-level view sees one declared token and cannot
   see the shadowed duplicate. ``W3_root_value_shadowed`` here.
3. **Chain honesty at judgment time.** A ``var(--x)`` that appears only inside
   the value of ANOTHER unreferenced token does not keep ``--x`` alive,
   because that value is never substituted. W269 computes this corpus-wide as
   L3; this module re-computes it because its verdict is per-root-token, and
   surfaces the near-miss as ``W2_dead_reference_chain``.
4. **Case-sensitivity as a first-class warning.** Custom property names are
   case-sensitive idents (CSS Variables L1 §2): a root ``--accent`` whose only
   consumers say ``var(--Accent)`` is a broken reference AND an unused root
   declaration at once. L4 owns the reference side; this reports the
   declaration-side twin, ``W1_case_variant_only``.

GUIDANCE (cited; URLs curl-verified 2027-01-01)
-----------------------------------------------
* CSS Variables L1 <https://www.w3.org/TR/css-variables-1/> (200): §2 names
  are case-sensitive; §3 substitution never runs inside quoted strings
  (``content: "var(--x)"`` consumes nothing), and a var() inside a value that
  is itself never substituted is never evaluated — dead values keep nothing
  alive.
* MDN var() <https://developer.mozilla.org/en-US/docs/Web/CSS/var()> (200):
  fallbacks participate in liveness (``var(--x, red)`` references ``--x``).
* MDN setProperty <https://developer.mozilla.org/en-US/docs/Web/API/CSSStyleDeclaration/setProperty>
  (200): ``setProperty('--x', v)`` WRITES a property; a token only ever
  written, never read, is dead weight (AU2 census).
* MDN getPropertyValue <https://developer.mozilla.org/en-US/docs/Web/API/CSSStyleDeclaration/getPropertyValue>
  (200): reads the declared value — an explicit live consumer.

LAWS
----
ERROR (rc 1)
  U1_root_declared_unused   token declared on a BARE root selector
                            (``:root`` / ``html``; no media guard, no
                            attribute/class/id/descendant qualifier) in a
                            scanned stylesheet or inline ``<style>`` block,
                            referenced NOWHERE in the corpus (no exact var(),
                            no JS getPropertyValue). Deletion candidate.

WARNING (rc-neutral; --strict gates)
  W1_case_variant_only      exact name referenced nowhere, but a case-variant
                            IS referenced anywhere (declaration twin of L4).
  W2_dead_reference_chain   referenced, yet only from values of tokens that
                            are themselves unreferenced: looks used, is not.
  W3_root_value_shadowed    same token declared on bare root more than once
                            in ONE document; every earlier value never
                            computes.

ADVISORY (rc-neutral census)
  AU1_print_only_consumer   token is live, but every CSS consumer declaration
                            sits inside ``@media print``: dead on screen.
  AU2_dynamic_write_only    declared on root, never read, but JS
                            ``setProperty`` targets it: writes into the void.

DOCUMENTED LIMITS (conservative; never false-flags, may under-flag)
-------------------------------------------------------------------
* ``@property``/``@keyframes``/``@font-face``/``@counter-style`` blocks are
  skipped wholesale (reused parser); a registered initial-value reference is
  not counted.
* Two declarations of one token inside a SINGLE block collapse in the reused
  parser's declaration map, so only CROSS-rule shadowing is judged for W3
  (measured: 0 same-block duplicate custom-prop declarations in this corpus's
  live CSS, site/ + tools/, probed 2027-01-01).
* JS: only quoted-string occurrences count, with ``//``/``/* */`` comments and
  ``${…}`` template substitutions blanked — the two realistic runtime paths
  (inline-style strings, setProperty/getPropertyValue arguments).
* Theme-qualified roots (``html[data-theme]``, ``:root.dark``) and
  media-guarded root declarations are CENSUSED (counts in the report) but
  never judged: guarding is deliberate, scope-contrast is W564's law.
* Cross-DOCUMENT bare-root override order (two stylesheets) is not judged:
  cascade order between ``<link>``s needs the DOM, which this auditor does not
  model. Same-document shadow only.
* A reference from a rule whose selector never matches (typo'd class) still
  counts as live: matching is the browser's business, not this auditor's.

DETERMINISM: findings sorted (severity rank, file, line, code, token);
root-relative POSIX sources; reruns byte-identical.
rc: 0 clean / 1 errors (any finding under --strict) / 2 usage or banned root.
Schema: l3-portfolio/mm2-css-var-unused/v1
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

SCHEMA = "l3-portfolio/mm2-css-var-unused/v1"
VERSION = "1.0.0"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mm2_css_var_contrast import (  # noqa: E402
    extract_style_blocks,
    parse_css,
    specificity,
    strip_comments,
)

NAME = r"--[A-Za-z0-9_-]+"
VAR_RE = re.compile(r"(?<![-\w])var\(\s*(" + NAME + r")\s*[,)]")
SET_PROP_RE = re.compile(r"setProperty\(\s*[\"'](" + NAME + r")[\"']")
GET_PROP_RE = re.compile(r"getPropertyValue\(\s*[\"'](" + NAME + r")[\"']")
STYLE_ATTR_RE = re.compile(r"\s*style\s*=\s*(\"[^\"]*\"|'[^']*')", re.I)
STRING_RE = re.compile(r"\"(?:[^\"\\\n]|\\.)*\"|'(?:[^'\\\n]|\\.)*'")
TEMPLATE_SUB_RE = re.compile(r"\$\{[^{}]*\}")
LINE_COMMENT_RE = re.compile(r"//[^\n]*")
BLOCK_COMMENT_RE = re.compile(r"/\*[\s\S]*?\*/")

CSS_EXTS = {".css"}
HTML_EXTS = {".html", ".htm"}
JS_EXTS = {".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx"}
SCAN_EXTS = CSS_EXTS | HTML_EXTS | JS_EXTS

SEV_ERROR = "error"
SEV_WARNING = "warning"
SEV_ADVISORY = "advisory"
_SEV_RANK = {SEV_ERROR: 0, SEV_WARNING: 1, SEV_ADVISORY: 2}
LAW_ORDER = ("U1_root_declared_unused",
             "W1_case_variant_only", "W2_dead_reference_chain",
             "W3_root_value_shadowed",
             "AU1_print_only_consumer", "AU2_dynamic_write_only")
LAW_NOTES = {
    "U1_root_declared_unused": "root token referenced nowhere in the corpus",
    "W1_case_variant_only": "only a case-variant is referenced; custom "
                            "property names are case-sensitive",
    "W2_dead_reference_chain": "referenced only from values of tokens that "
                               "are themselves unreferenced",
    "W3_root_value_shadowed": "a later bare-root declaration of the same "
                              "token overrides this value in this document",
    "AU1_print_only_consumer": "live consumers sit only inside @media print",
    "AU2_dynamic_write_only": "setProperty only, never read",
}

BANNED_PREFIXES = ("/home/jonathon/ZWork", "/home/jonathon/Probate")


class InputError(ValueError):
    """Bad roots/files: rc 2, never a fabricated audit."""


# --------------------------------------------------------------------------
# records
# --------------------------------------------------------------------------

@dataclass
class Decl:
    token: str
    value: str
    file: str             # root-relative POSIX
    line: int
    bare_root: bool       # judged scope
    root_qualified: bool  # :root/html-anchored but qualified (census only)
    media: str
    rule_order: int       # document order
    spec: Tuple[int, int, int] = (0, 0, 0)  # bare-root selector specificity


@dataclass
class Ref:
    token: str            # the referenced token
    file: str
    line: int
    consumer: bool        # referenced from a non-custom decl / style attr / JS
    media: str
    js: bool
    declaring: str = ""   # custom token whose VALUE holds it ("" if consumer)


@dataclass
class Finding:
    code: str
    severity: str
    file: str
    line: int
    token: str
    message: str

    def as_dict(self) -> Dict[str, object]:
        return {"code": self.code, "severity": self.severity,
                "file": self.file, "line": self.line, "token": self.token,
                "message": self.message, "note": LAW_NOTES[self.code]}


class Report:
    def __init__(self) -> None:
        self.roots: List[str] = []
        self.css_files = 0
        self.html_files = 0
        self.js_files = 0
        self.rules = 0
        self.declarations = 0
        self.root_declarations = 0
        self.distinct_root_tokens = 0
        self.media_root_declarations = 0
        self.theme_root_declarations = 0
        self.references = 0
        self.style_attributes = 0
        self.set_property_names = 0
        self.get_property_names = 0
        self.findings: List[Finding] = []

    def _by(self, sev: str) -> List[Finding]:
        return [f for f in self.findings if f.severity == sev]

    @property
    def errors(self) -> List[Finding]:
        return self._by(SEV_ERROR)

    @property
    def warnings(self) -> List[Finding]:
        return self._by(SEV_WARNING)

    @property
    def advisories(self) -> List[Finding]:
        return self._by(SEV_ADVISORY)

    @property
    def law_counts(self) -> Dict[str, int]:
        out = {law: 0 for law in LAW_ORDER}
        for f in self.findings:
            out[f.code] += 1
        return out


# --------------------------------------------------------------------------
# corpus walking
# --------------------------------------------------------------------------

def _check_banned(resolved: str) -> None:
    for pref in BANNED_PREFIXES:
        if resolved == pref or resolved.startswith(pref + "/"):
            raise InputError(f"banned root (historical record): {pref}")


def _iter_files(roots: Sequence[Path]) -> List[Tuple[Path, str]]:
    """Deterministic ``[(abs path, root-relative posix)]`` scan list.

    Deduped on the resolved path, so overlapping roots scan each file exactly
    once and the first root that claims it keeps the relative label. Symlinks
    are skipped (never follow out of the root).
    """
    seen: Dict[str, Tuple[Path, str]] = {}
    order: List[str] = []
    for root in roots:
        if not root.exists():
            raise InputError(f"root does not exist: {root.resolve()}")
        if root.is_file():
            _check_banned(str(root.resolve()))
            if root.suffix.lower() in SCAN_EXTS:
                key = str(root.resolve())
                if key not in seen:
                    seen[key] = (root, root.name)
                    order.append(key)
            continue
        resolved_root = str(root.resolve())
        _check_banned(resolved_root)
        for path in sorted(root.rglob("*")):
            if path.is_symlink() or not path.is_file():
                continue
            if path.suffix.lower() not in SCAN_EXTS:
                continue
            resolved = str(path)
            _check_banned(resolved)
            if resolved in seen:
                continue
            seen[resolved] = (path, path.relative_to(root).as_posix())
            order.append(resolved)
    return [seen[k] for k in order]


# --------------------------------------------------------------------------
# scanning helpers
# --------------------------------------------------------------------------

def _blank_newlines(m: re.Match) -> str:
    return "".join("\n" if c == "\n" else " " for c in m.group(0))


def _blank_css_strings(css: str) -> str:
    """Blank quoted runs (newlines kept): substitution never runs there, so
    ``content: "var(--x)"`` must not register as a reference."""
    return STRING_RE.sub(_blank_newlines, css)


def _decl_line(stripped_text: str, token: str, rule_line: int) -> int:
    """First line >= ``rule_line`` where ``token:`` occurs.

    ``parse_css`` reports the RULE line; a finding must point at the
    declaration. ``strip_comments`` preserves newlines, so counting on the
    stripped text stays exact. Falls back to the rule line when the token text
    was re-cased or otherwise not locatable.
    """
    pat = re.compile(r"(?<![-\w])" + re.escape(token) + r"\s*:")
    for m in pat.finditer(stripped_text):
        ln = stripped_text.count("\n", 0, m.start()) + 1
        if ln >= rule_line:
            return ln
    return rule_line


def _bare_root_spec(rule) -> Optional[Tuple[int, int, int]]:
    """Specificity of the rule's bare-root selectors, or None when the rule is
    not unconditional bare root.

    ``:root`` scores (0,1,0) and ``html`` scores (0,0,1): the same element
    written two ways, where the pseudo-class form wins the cascade regardless
    of order. A selector list mixes bare and qualified forms (``:root, .x``);
    the bare members carry the root declaration's cascade weight.
    """
    if rule.media or rule.theme != "base":
        return None
    specs = [specificity(sel) for sel in rule.selectors
             if " ".join(sel.lower().split()) in (":root", "html")]
    return max(specs) if specs else None


def _root_qualified(rule) -> bool:
    """Anchored on ``:root``/``html`` but qualified or guarded (census)."""
    for sel in rule.selectors:
        s = " ".join(sel.lower().split())
        if s.startswith(":root") or s.startswith("html"):
            return True
    return False


def _print_media(media: str) -> bool:
    return "print" in media.lower()


# --------------------------------------------------------------------------
# corpus scan
# --------------------------------------------------------------------------

def scan_corpus(files: Sequence[Tuple[Path, str]],
                report: Report) -> Tuple[List[Decl], List[Ref],
                                         Set[str], Set[str]]:
    """Parse every file into declarations + references.

    Returns ``(decls, refs, set_names, get_names)``; counters land in *report*.
    Every ``var()`` site becomes a :class:`Ref`, tagged ``consumer=True`` when
    the holding declaration is a real property (that declaration's value always
    computes) and ``consumer=False, declaring=--a`` when it sits inside another
    custom property's value — the edge the liveness fixed point walks.
    """
    decls: List[Decl] = []
    refs: List[Ref] = []
    set_names: Set[str] = set()
    get_names: Set[str] = set()
    counter = [0]

    def scan_css_text(css: str, rel: str) -> None:
        rules = parse_css(css, rel)
        report.rules += len(rules)
        stripped = strip_comments(css)
        for rule in rules:
            root_spec = _bare_root_spec(rule)
            bare = root_spec is not None
            qual = (not bare) and _root_qualified(rule)
            for prop, value in rule.decls.items():
                custom = prop.startswith("--")
                value_view = _blank_css_strings(value)
                if not custom:
                    # a real property: its var() refs are always live, and
                    # it is not itself a token declaration
                    for vm in VAR_RE.finditer(value_view):
                        refs.append(Ref(vm.group(1), rel, rule.line, True,
                                        rule.media, False, ""))
                        report.references += 1
                    continue
                counter[0] += 1
                line = _decl_line(stripped, prop, rule.line)
                decls.append(Decl(prop, value, rel, line, bare, qual,
                                  rule.media, counter[0],
                                  root_spec or (0, 0, 0)))
                report.declarations += 1
                if bare:
                    report.root_declarations += 1
                elif qual:
                    if rule.media:
                        report.media_root_declarations += 1
                    else:
                        report.theme_root_declarations += 1
                for vm in VAR_RE.finditer(value_view):
                    refs.append(Ref(vm.group(1), rel, line, False,
                                    rule.media, False, prop))
                    report.references += 1

    for path, rel in files:
        ext = path.suffix.lower()
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise InputError(f"unreadable file {path}: {exc}") from None
        if ext in CSS_EXTS:
            report.css_files += 1
            scan_css_text(text, rel)
        elif ext in HTML_EXTS:
            report.html_files += 1
            for css, line0 in extract_style_blocks(text):
                # pad so the parser's line numbers land on the HTML file
                scan_css_text("\n" * (line0 - 1) + css, rel)
            stripped = strip_comments(text)
            for m in STYLE_ATTR_RE.finditer(stripped):
                attr = m.group(1)[1:-1]
                line = stripped.count("\n", 0, m.start()) + 1
                report.style_attributes += 1
                for vm in VAR_RE.finditer(_blank_css_strings(attr)):
                    refs.append(Ref(vm.group(1), rel, line, True, "",
                                    False, ""))
                    report.references += 1
        elif ext in JS_EXTS:
            report.js_files += 1
            blanked = BLOCK_COMMENT_RE.sub(_blank_newlines, text)
            blanked = LINE_COMMENT_RE.sub(_blank_newlines, blanked)
            for m in SET_PROP_RE.finditer(blanked):
                set_names.add(m.group(1))
            for m in GET_PROP_RE.finditer(blanked):
                get_names.add(m.group(1))
            for m in STRING_RE.finditer(blanked):
                body = TEMPLATE_SUB_RE.sub(
                    lambda mm: " " * len(mm.group(0)), m.group(0))
                line = blanked.count("\n", 0, m.start()) + 1
                for vm in VAR_RE.finditer(body):
                    refs.append(Ref(vm.group(1), rel, line, True, "",
                                    True, ""))
                    report.references += 1
    report.set_property_names = len(set_names)
    report.get_property_names = len(get_names)
    return decls, refs, set_names, get_names


# --------------------------------------------------------------------------
# liveness fixed point
# --------------------------------------------------------------------------

def compute_liveness(refs: Sequence[Ref],
                     get_names: Set[str]) -> Tuple[Set[str], Set[str],
                                                   Dict[str, Set[str]]]:
    """``(referenced, live, edges)`` over the whole corpus.

    * ``referenced``: every token named by an exact ``var(--x)`` anywhere,
      plus every ``getPropertyValue('--x')`` name (a read is a reference).
    * ``edges``: ``declaring token -> tokens referenced from its value``.
    * ``live``: seeds are ``get_names`` plus every ``consumer=True`` ref token
      (a real property's value always computes, a style attribute always
      applies, JS inline-style always runs). Then grow along edges: once
      ``--a`` is live, ``--a: … var(--b)`` makes ``--b`` live too. Iterate to
      the fixed point — order-independent and idempotent.
    """
    referenced: Set[str] = {r.token for r in refs} | set(get_names)
    live: Set[str] = set(get_names)
    edges: Dict[str, Set[str]] = {}
    for r in refs:
        if r.consumer:
            live.add(r.token)
        else:
            edges.setdefault(r.declaring, set()).add(r.token)
    grew = True
    while grew:
        grew = False
        for declaring, targets in edges.items():
            if declaring not in live:
                continue
            for t in targets:
                if t not in live:
                    live.add(t)
                    grew = True
    return referenced, live, edges


def _chain_explanation(token: str, edges: Dict[str, Set[str]],
                       live: Set[str]) -> List[str]:
    """Dead declaring tokens whose values reference *token* (why W2 fired)."""
    return sorted(src for src, targets in edges.items()
                  if token in targets and src not in live)


# --------------------------------------------------------------------------
# audit
# --------------------------------------------------------------------------

def audit(roots: Sequence[Path]) -> Report:
    """Scan *roots*, run the liveness fixed point, judge the laws."""
    report = Report()
    report.roots = sorted(str(r.resolve()) for r in roots)
    files = _iter_files(roots)
    decls, refs, set_names, get_names = scan_corpus(files, report)
    referenced, live, edges = compute_liveness(refs, get_names)

    root_decls = [d for d in decls if d.bare_root]
    root_tokens = sorted({d.token for d in root_decls})
    report.distinct_root_tokens = len(root_tokens)

    refs_by_token: Dict[str, List[Ref]] = {}
    for r in refs:
        refs_by_token.setdefault(r.token, []).append(r)

    findings: List[Finding] = []
    for token in root_tokens:
        first = min((d for d in root_decls if d.token == token),
                    key=lambda d: d.rule_order)
        if token not in referenced:
            variants = sorted(t for t in referenced
                              if t != token and t.lower() == token.lower())
            if variants:
                findings.append(Finding(
                    "W1_case_variant_only", SEV_WARNING, first.file,
                    first.line, token,
                    f"referenced only as {', '.join(variants)}; custom "
                    "property names are case-sensitive"))
            elif token in set_names:
                findings.append(Finding(
                    "AU2_dynamic_write_only", SEV_ADVISORY, first.file,
                    first.line, token,
                    "JS setProperty() writes it, nothing reads it"))
            else:
                findings.append(Finding(
                    "U1_root_declared_unused", SEV_ERROR, first.file,
                    first.line, token,
                    "declared on bare root, referenced by no var() anywhere"))
            continue
        if token not in live:
            dead = _chain_explanation(token, edges, live)
            findings.append(Finding(
                "W2_dead_reference_chain", SEV_WARNING, first.file,
                first.line, token,
                "referenced only from values of unreferenced tokens ("
                + ", ".join(dead) + ")"))
            continue
        own_refs = refs_by_token.get(token, [])
        css_consumers = [r for r in own_refs
                         if r.consumer and not r.js]
        has_js_consumer = any(r.js for r in own_refs)
        if css_consumers and not has_js_consumer and \
                all(_print_media(r.media) for r in css_consumers):
            findings.append(Finding(
                "AU1_print_only_consumer", SEV_ADVISORY, first.file,
                first.line, token,
                f"only live consumers are inside @media print "
                f"({len(css_consumers)} site(s))"))

    # W3: same-document bare-root shadowing (value-level deadness)
    by_file_token: Dict[Tuple[str, str], List[Decl]] = {}
    for d in root_decls:
        by_file_token.setdefault((d.file, d.token), []).append(d)
    for key in sorted(by_file_token):
        occ = by_file_token[key]
        if len(occ) < 2:
            continue
        ordered = sorted(occ, key=lambda d: (d.spec, d.rule_order))
        winner = ordered[-1]
        for loser in ordered[:-1]:
            findings.append(Finding(
                "W3_root_value_shadowed", SEV_WARNING, loser.file,
                loser.line, loser.token,
                f"redeclared on bare root at line {winner.line}; this value "
                "never computes"))

    report.findings = _sort_findings(findings)
    return report


def _sort_findings(findings: List[Finding]) -> List[Finding]:
    return sorted(
        findings,
        key=lambda f: (_SEV_RANK[f.severity], f.file, f.line, f.code,
                       f.token))


# --------------------------------------------------------------------------
# rendering
# --------------------------------------------------------------------------

def to_json(report: Report) -> str:
    payload = {
        "schema": SCHEMA,
        "version": VERSION,
        "roots": report.roots,
        "files": {"css": report.css_files, "html": report.html_files,
                  "js": report.js_files},
        "rules": report.rules,
        "declarations": report.declarations,
        "root_declarations": report.root_declarations,
        "distinct_root_tokens": report.distinct_root_tokens,
        "media_root_declarations": report.media_root_declarations,
        "theme_root_declarations": report.theme_root_declarations,
        "references": report.references,
        "style_attributes": report.style_attributes,
        "set_property_names": report.set_property_names,
        "get_property_names": report.get_property_names,
        "summary": {"errors": len(report.errors),
                    "warnings": len(report.warnings),
                    "advisories": len(report.advisories),
                    "by_law": report.law_counts},
        "findings": [f.as_dict() for f in report.findings],
    }
    return json.dumps(payload, sort_keys=True, indent=2) + "\n"


def to_md(report: Report) -> str:
    files = report.css_files + report.html_files + report.js_files
    lines = [f"# mm2_css_var_unused — `{SCHEMA}` v{VERSION}", ""]
    lines.append(f"- corpus: {files} files ({report.css_files} css, "
                 f"{report.html_files} html, {report.js_files} js), "
                 f"{report.rules} rules")
    lines.append(f"- declarations: {report.declarations} custom properties, "
                 f"{report.root_declarations} on bare root "
                 f"({report.distinct_root_tokens} distinct tokens); census: "
                 f"{report.media_root_declarations} media-guarded root, "
                 f"{report.theme_root_declarations} theme-qualified root")
    lines.append(f"- references: {report.references} var()-sites, "
                 f"{report.style_attributes} style attributes, "
                 f"{report.set_property_names} setProperty names, "
                 f"{report.get_property_names} getPropertyValue names")
    lines.append(f"- verdicts: {len(report.errors)} error, "
                 f"{len(report.warnings)} warning, "
                 f"{len(report.advisories)} advisory")
    for sev, title in ((SEV_ERROR, "Errors"), (SEV_WARNING, "Warnings"),
                       (SEV_ADVISORY, "Advisories")):
        rows = report._by(sev)
        lines.append("")
        lines.append(f"## {title} ({len(rows)})")
        if not rows:
            lines.append("- none")
            continue
        for f in rows:
            lines.append(f"- `{f.code}` **{f.token}** `{f.file}:{f.line}` — "
                         f"{f.message}")
    lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="mm2_css_var_unused",
        description="Audits root custom-property liveness "
                    "(U1 / W1 W2 W3 / AU1 AU2). Pure stdlib, offline.")
    ap.add_argument("roots", nargs="*", type=Path,
                    help="directories (or single files) to scan")
    ap.add_argument("--json", action="store_true", dest="as_json",
                    help="machine-readable report to stdout")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the markdown report (rc still gates)")
    ap.add_argument("--strict", action="store_true",
                    help="warnings and advisories also gate rc=1")
    ap.add_argument("--version", action="version",
                    version=f"{SCHEMA} {VERSION}")
    args = ap.parse_args(list(argv) if argv is not None else None)
    if not args.roots:
        ap.print_usage(sys.stderr)
        print("mm2_css_var_unused: at least one root required",
              file=sys.stderr)
        return 2
    try:
        report = audit(args.roots)
    except InputError as exc:
        print(f"mm2_css_var_unused: {exc}", file=sys.stderr)
        return 2
    if args.as_json:
        sys.stdout.write(to_json(report))
    elif not args.quiet:
        sys.stdout.write(to_md(report))
    if report.errors:
        return 1
    if args.strict and (report.warnings or report.advisories):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
