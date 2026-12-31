#!/usr/bin/env python3
"""html_role_semantics_lint_cli.py — W489: redundant / invalid ARIA role linter.

Read-only, stdlib-only, offline, deterministic. Schema
``l3-portfolio/html-role-semantics/v1``.

Question answered
-----------------
When an element carries an explicit ``role`` attribute, does that role EXIST
in the ARIA vocabulary, is it one an author is allowed to use, does it CHANGE
anything about how the element is already exposed, or does it FIGHT another
contract on the same element? An explicit role is a takeover: the browser
stops exposing the implicit role and trusts the author. A takeover with a
typo, an abstract token, or a token identical to the implicit role is noise
that silently deletes semantics the moment the tag changes.

Why a new tool
--------------
The incumbents read before writing:

* ``scripts/aria_landmark_audit_cli.py`` (W268) counts landmark roles
  (``role="main"``, ``role="navigation"`` …) per page and judges repeats /
  labels, but NEVER asks whether a role token is real, abstract, redundant
  with its own element, or in conflict with focusability — a page where every
  ``<main>`` also says ``role="main"`` and one div says ``role="wiget"`` is
  clean for W268 until the typo stops it from being counted as anything.
* ``scripts/svg_role_title_conformance_cli.py`` (W195) validates unknown role
  tokens (R5) ONLY inside ``<svg>`` roots (graphics-aria world).
* ``scripts/check_landmark_roles_unique.py`` (W202), ``html_aria_label_empty_*``
  (W349), dialog (W182) audits own their NAME axis, not the ROLE axis.
* pa11y/axe are external runners, not offline repo CLIs.

Unowned: the tree-wide role-VALUE lint for plain HTML. Grounded live:
W3C ARIA 1.2 §Role Definitions (abstract roles "must not be used by authors";
https://www.w3.org/TR/wai-aria-1.2/#role_definitions), HTML-AAM implicit role
table (https://www.w3.org/TR/html-aria/), axe-core rule-descriptions
``aria-allowed-role`` / ``presentation-role-conflict``
(https://github.com/dequelabs/axe-core/blob/develop/doc/rule-descriptions.md).

Laws (severity; advisories never move rc unless ``--strict-advisories``)
------------------------------------------------------------------------
R1 ``unknown_role_token`` ERROR — no token in the (space-separated fallback)
   list is a registered ARIA 1.2 role: ``role="image"`` (meant ``img``),
   ``role="header"`` (meant ``banner``), ``role="modal"``, ``role="tooltip"``
   IS real in 1.2. UAs ignore the whole attribute, the element keeps its
   implicit role, and the author's contract silently never applies.
R2 ``abstract_role_token`` ERROR — token is in the abstract set (command,
   composite, input, landmark, range, roletype, structure, widget, window):
   vocabulary-real, author-prohibited, always ignored by browsers.
R3 ``redundant_implicit_role`` ADV — first valid token equals the element's
   OWN implicit role for its context (``<main role="main">``,
   ``<nav role="navigation">``, top-level ``<header role="banner">``,
   ``<button role="button">``, ``<a href role="link">``): no behavioural gain
   today, and a semantic REGRESSION time-bomb — change the tag, or move the
   header inside a ``<main>`` (implicit generic), and the stale explicit role
   starts LIEING.
R4 ``presentation_role_conflict`` ERROR — ``none``/``presentation`` on a
   natively-focusable or interactive element (``button``, ``a[href]``,
   ``input`` (non-hidden), ``select``, ``textarea``, ``summary``,
   ``[tabindex]``, ``[contenteditable]``): the element is still focusable and
   still takes activation — the removed role makes the keyboard trap
   unannounced (axe presentation-role-conflict, WCAG 4.1.2). ``img alt`` +
   ``role=none`` is NOT flagged: documented deliberate hiding.
R5 ``role_on_nonrendered`` ADV — role attribute on head/script/template-ish
   elements (head, title, meta, link, base, style, script, noscript,
   template, slot, param, source, track, col, colgroup, html): nothing is
   exposed, so the declaration is a no-op the author believes works.
R6 ``role_token_hygiene`` ADV — (a) empty/whitespace role value (attribute
   present, silently absent); (b) non-canonical casing or stray spacing
   (``role="Button"``, ``role=" main "``) — conforming UAs match ASCII
   case-insensitively but every literal ``[role="button"]`` CSS selector and
   grep in the fleet misses the element; (c) >1 valid concrete token
   (fallback list) — legal, first-valid wins, but two plausible roles name an
   undecided contract.

SVG subtrees are SKIPPED (graphics-aria; W195 owns them and re-firing here
would double-report). ``<img alt=""> role="presentation"`` and other deliberate
decorative pins are redundant-AGAINST the empty-alt implicit ``presentation``
and ARE reported as R3 with the alt-state noted.

Flags: --root (repeatable) --base --allow (regex on "law|page|token")
--strict-advisories --json --json-out --md-out. rc 0 clean / 1 findings at or
above the severity floor / 2 input law. Deterministic: findings sorted by
(page, line, law, token), JSON sort_keys.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/html-role-semantics/v1"

# ---------------------------------------------------------------- vocabulary
# ARIA 1.2 concrete roles (https://www.w3.org/TR/wai-aria-1.2/#role_definitions)
VALID_ROLES = {
    "alert", "alertdialog", "application", "article", "banner", "blockquote",
    "button", "caption", "cell", "checkbox", "code", "columnheader",
    "combobox", "complementary", "contentinfo", "definition", "deletion",
    "dialog", "directory", "document", "emphasis", "feed", "figure", "form",
    "generic", "grid", "gridcell", "group", "heading", "img", "insertion",
    "link", "list", "listbox", "listitem", "log", "main", "marquee", "math",
    "menu", "menubar", "menuitem", "menuitemcheckbox", "menuitemradio",
    "meter", "navigation", "none", "note", "option", "paragraph",
    "presentation", "progressbar", "radio", "radiogroup", "region", "row",
    "rowgroup", "rowheader", "scrollbar", "search", "searchbox", "separator",
    "slider", "spinbutton", "status", "strong", "subscript", "superscript",
    "switch", "tab", "table", "tabpanel", "tablist", "term", "textbox",
    "time", "timer", "toolbar", "tooltip", "tree", "treegrid", "treeitem",
}
# DPUB-ARIA 1.1 (W3C REC 2025-06-12, https://www.w3.org/TR/dpub-aria-1.1/)
# is a registered ARIA EXTENSION vocabulary: conforming per ARIA-in-HTML, but
# "not intended for implementation of websites" (§General note). Live-extracted
# 39 tokens; core-ARIA-only VALID_ROLES would mis-report every real doc-* use
# as unknown, so they route to R6 (extension) not R1 (unknown).
DPUB_ROLES = {
    "doc-abstract", "doc-acknowledgments", "doc-afterword", "doc-appendix",
    "doc-backlink", "doc-biblioentry", "doc-bibliography", "doc-biblioref",
    "doc-chapter", "doc-colophon", "doc-conclusion", "doc-cover", "doc-credit",
    "doc-credits", "doc-dedication", "doc-endnote", "doc-endnotes",
    "doc-epigraph", "doc-epilogue", "doc-errata", "doc-example", "doc-footnote",
    "doc-foreword", "doc-glossary", "doc-glossref", "doc-index",
    "doc-introduction", "doc-noteref", "doc-notice", "doc-pagebreak",
    "doc-pagelist", "doc-part", "doc-preface", "doc-prologue", "doc-pullquote",
    "doc-qna", "doc-subtitle", "doc-tip", "doc-toc",
}
# Abstract roles per ARIA 1.2 §Role Definitions: vocabulary-real,
# author-prohibited, ignored by every UA (kept OUT of VALID_ROLES).
# graphics-aria tokens (graphics-document …) are W195's SVG axis, not here.
ABSTRACT_ROLES = {"command", "composite", "input", "landmark", "range",
                  "roletype", "structure", "widget", "window"}
for _r in ABSTRACT_ROLES:
    VALID_ROLES.discard(_r)
KNOWN = VALID_ROLES | DPUB_ROLES  # everything a UA may honour


def _suggest(token: str) -> Optional[str]:
    """Closest registered roles for an unknown token: edit distance first,
    then same-vocabulary stem by shared-prefix length. Turns 'doc-preamble'
    into 'doc-preface or doc-prologue'-class advice, not bare 'not a role'."""
    t = token.lower()

    def common(a: str, b: str) -> int:
        n = 0
        for x, y in zip(a, b):
            if x != y:
                break
            n += 1
        return n

    near = sorted(KNOWN, key=lambda k: (_lev(t, k, 3), -common(t, k), k))
    if near and _lev(t, near[0], 3) <= 2:
        return " or ".join(near[:2])
    stem = t.split("-")[0]
    kin = sorted((k for k in near if k.split("-")[0] == stem and k != t),
                 key=lambda k: -common(t, k))
    return " or ".join(kin[:2]) if kin else None


def _lev(a: str, b: str, cap: int) -> int:
    """Bounded Levenshtein: returns cap+1 once the row proves hopeless."""
    if abs(len(a) - len(b)) > cap:
        return cap + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        row_min = i
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            v = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
            cur.append(v)
            row_min = min(row_min, v)
        if row_min > cap:
            return cap + 1
        prev = cur
    return prev[len(b)]

NONRENDERED = {"head", "title", "meta", "link", "base", "style", "script",
               "noscript", "template", "slot", "param", "source", "track",
               "col", "colgroup", "html"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr"}
# tags whose context matters for implicit roles / conflicts
INTERACTIVE_FOCUSABLE = {"button", "select", "textarea", "summary", "input"}
SCOPE_LANDMARK_PARENTS = {"article", "aside", "main", "nav", "section"}

# element -> implicit role fn(tag, attrs, ctx) ; ctx = ancestor stack snapshot
def implicit_role(tag: str, attrs: Dict[str, str],
                  anc: List[str]) -> Optional[str]:
    """HTML-AAM implicit role for plain-HTML tags; None where disputed/skip."""
    if tag == "a":
        return "link" if attrs.get("href") is not None else None
    if tag == "area":
        return "link" if attrs.get("href") is not None else None
    t = tag
    if t in ("article",):
        return "article"
    if t == "aside":
        return "complementary"
    if t == "blockquote":
        return "blockquote"
    if t == "button":
        return "button"
    if t == "caption":
        return "caption"
    if t == "code":
        return "code"
    if t == "dd":
        return "definition"
    if t == "del":
        return "deletion"
    if t == "details":
        return "group"
    if t == "dfn":
        return "term"
    if t == "dialog":
        return "dialog"
    if t == "em":
        return "emphasis"
    if t == "fieldset":
        return "group"
    if t == "figure":
        return "figure"
    if t in ("h1", "h2", "h3", "h4", "h5", "h6"):
        return "heading"
    if t == "hr":
        return "separator"
    if t == "img":
        alt = attrs.get("alt")
        if alt is None:
            return "img"
        return "presentation" if alt.strip() == "" else "img"
    if t == "input":
        ty = (attrs.get("type") or "text").strip().lower()
        return {
            "text": "textbox", "search": "searchbox", "tel": "textbox",
            "url": "textbox", "email": "textbox", "password": "textbox",
            "number": "spinbutton", "range": "slider", "checkbox": "checkbox",
            "radio": "radio", "submit": "button", "reset": "button",
            "button": "button", "image": "button", "file": "button",
        }.get(ty)
    if t == "ins":
        return "insertion"
    if t == "li":
        return "listitem" if any(a in ("ul", "ol", "menu") for a in anc) else None
    if t == "main":
        return "main"
    if t == "math":
        return "math"
    if t == "menu":
        return "list"
    if t == "meter":
        return "meter"
    if t == "nav":
        return "navigation"
    if t == "ol" or t == "ul":
        return "list"
    if t == "option":
        return "option"
    if t == "output":
        return "status"
    if t == "p":
        return "paragraph"
    if t == "progress":
        return "progressbar"
    if t == "search":
        return "search"
    if t == "section":
        # region ONLY when the section carries an accessible name; else generic
        if attrs.get("aria-label", "").strip() or attrs.get("aria-labelledby", "").strip():
            return "region"
        return "generic"
    if t == "select":
        multiple = "multiple" in attrs
        try:
            big = int(attrs.get("size", "1")) > 1
        except ValueError:
            big = True
        return "listbox" if (multiple or big) else "combobox"
    if t == "strong":
        return "strong"
    if t == "sub":
        return "subscript"
    if t == "summary":
        return "button"
    if t == "sup":
        return "superscript"
    if t == "table":
        return "table"
    if t in ("tbody", "tfoot", "thead"):
        return "rowgroup"
    if t == "td":
        return "cell"
    if t == "textarea":
        return "textbox"
    if t in ("th",):
        return "rowheader" if "row" in anc else "columnheader"
    if t == "time":
        return "time"
    if t == "tr":
        return "row"
    if t == "form":
        return "form" if (attrs.get("aria-label", "").strip()
                          or attrs.get("aria-labelledby", "").strip()
                          or attrs.get("name", "").strip()) else "generic"
    if t == "header":
        # banner only when NOT scoped to sectioning content
        if any(a in SCOPE_LANDMARK_PARENTS for a in anc):
            return "generic"
        return "banner"
    if t == "footer":
        if any(a in SCOPE_LANDMARK_PARENTS for a in anc):
            return "generic"
        return "contentinfo"
    return None


def _is_focusable(tag: str, attrs: Dict[str, str]) -> bool:
    if tag in INTERACTIVE_FOCUSABLE:
        if tag == "input":
            return (attrs.get("type") or "text").lower() != "hidden"
        return True
    if tag == "a" and attrs.get("href") is not None:
        return True
    if "tabindex" in attrs:
        return True
    ce = attrs.get("contenteditable")
    if ce is not None and ce.strip().lower() not in ("", "false"):
        return True
    return False


def split_tokens(raw: str) -> Tuple[List[str], List[str]]:
    """Return (tokens_lower, canons) for a role attribute value.

    UAs match ASCII case-insensitively and walk the space-separated list
    taking the FIRST registered token (ARIA 1.2 §Roles).
    """
    toks = [t for t in raw.split() if t]
    return toks, [t for t in toks]


def classify_role(tag: str, raw_role: str, attrs: Dict[str, str],
                  anc: List[str]) -> Tuple[List[Tuple[str, str, str]], Dict[str, object]]:
    """(findings, meta) for one element's role attribute.

    findings rows: (law, token_note, detail). meta: what exposure resulted.
    """
    rows: List[Tuple[str, str, str]] = []
    toks, _ = split_tokens(raw_role)
    if not toks:
        rows.append(("R6", "empty",
                     "role attribute present but empty — the element behaves "
                     "exactly as if absent (silently absent contract)"))
        return rows, {"exposed": None}
    lowered = [t.lower() for t in toks]
    concrete = [t for t in lowered if t in VALID_ROLES]
    abstracts = [t for t in lowered if t in ABSTRACT_ROLES]
    dpub = [t for t in lowered if t in DPUB_ROLES]
    unknown = [t for t in lowered if t not in KNOWN and t not in ABSTRACT_ROLES]
    if not concrete and not dpub and not abstracts:
        hints = "; ".join(
            f"'{t}'" + (f" — did you mean {s}?" if (s := _suggest(t)) else "")
            for t in unknown)
        rows.append(("R1", ",".join(toks),
                     "no token is a registered ARIA 1.2 or DPUB-ARIA 1.1 role "
                     f"({hints}) — browsers ignore the attribute and the "
                     "element keeps its implicit role"))
        return rows, {"exposed": None}
    if not concrete and not dpub and abstracts:
        rows.append(("R2", ",".join(abstracts),
                     "abstract roles are author-prohibited (ARIA 1.2 "
                     "§Role Definitions) and ignored by every UA"))
        return rows, {"exposed": None}
    first = concrete[0] if concrete else dpub[0]  # first registered token wins
    if abstracts:
        rows.append(("R2", ",".join(abstracts),
                     "abstract token present (ignored; the concrete fallback "
                     "wins — the author likely meant it alone)"))
    if not concrete and dpub:
        rows.append(("R6", " ".join(dpub),
                     "DPUB-ARIA 1.1 extension vocabulary: conforming per "
                     "ARIA-in-HTML, but the spec states these are 'not "
                     "intended for implementation of websites' — UAs expose "
                     "the superclass, so on a marketing/eval page this is "
                     "semantics the reader never gets"))
    if len(toks) >= 2:
        losers = toks[lowered.index(first) + 1:]  # tokens after the winner
        if losers:
            dead = ", ".join(
                f"'{t}'" if t.lower() in KNOWN else f"'{t}' (not a role)"
                for t in losers)
            rows.append(("R6", " ".join(toks),
                         f"first-valid token '{first}' wins; dead fallback "
                         f"{dead} — an undecided role contract"))
    elif raw_role != first:
        rows.append(("R6", raw_role,
                     f"valid but non-canonical spelling — UAs expose "
                     f"'{first}', literal [role] CSS selectors miss it"))
    # R3 redundancy vs implicit
    imp = implicit_role(tag, attrs, anc)
    if imp is not None and first == imp:
        note = f"element <{tag}> already exposes '{imp}'"
        if tag == "img" and imp == "presentation":
            note += " (empty alt)"
        if tag == "header" and imp == "banner":
            note += " (top-level context; inside article/aside/main/nav/section "\
                    "implicit becomes generic and this token starts lying)"
        rows.append(("R3", first, note))
    # R4 presentation conflict
    if first in ("none", "presentation") and _is_focusable(tag, attrs):
        rows.append(("R4", first,
                     f"<{tag}> stays focusable/activatable with the role "
                     "removed — unannounced keyboard stop (axe "
                     "presentation-role-conflict, WCAG 4.1.2)"))
    if tag in NONRENDERED:  # defensive; audit() filters earlier
        rows.append(("R5", first, f"<{tag}> exposes nothing; role ignored"))
    return rows, {"exposed": first}


# ---------------------------------------------------------------- parser
class _RoleScan(HTMLParser):
    """Records every start tag with a role attribute + context stack.

    SVG subtrees are skipped wholesale (W195 owns graphics-aria). Void and
    auto-closed tags keep the stack honest for the header/footer context rule.
    """

    AUTO_CLOSE = {"p": {"p", "li", "blockquote", "div", "section", "article",
                        "aside", "nav", "header", "footer", "table", "ul",
                        "ol", "h1", "h2", "h3", "h4", "h5", "h6", "hr",
                        "form", "fieldset"},
                  "li": {"li"}, "dt": {"dt", "dd"}, "dd": {"dt", "dd"},
                  "tr": {"tr", "td", "th"}, "td": {"td", "th"},
                  "th": {"td", "th"}, "option": {"option"},
                  "thead": {"tbody", "tfoot"}, "tbody": {"tbody", "tfoot", "thead"}}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: List[str] = []
        self.svg_depth = 0
        self.hits: List[Tuple[int, int, str, Dict[str, str], Tuple[str, ...]]] = []
        self.svg_skipped = 0

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag == "svg":
            self.svg_depth += 1
        ad = {k.lower(): (v if v is not None else "") for k, v in attrs}
        # auto-close siblings on stack top (li closes li, p closes p, …)
        closers = self.AUTO_CLOSE.get(tag, set())
        while self.stack and self.stack[-1] in closers:
            self.stack.pop()
        line, col = self.getpos()
        if self.svg_depth == 0 and "role" in ad:
            self.hits.append((line, col, tag, ad, tuple(self.stack)))
        if self.svg_depth > 0:
            if "role" in ad:
                self.svg_skipped += 1
        if tag in VOID:
            return
        self.stack.append(tag)

    def handle_startendtag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        ad = {k.lower(): (v if v is not None else "") for k, v in attrs}
        line, col = self.getpos()
        if self.svg_depth == 0 and "role" in ad:
            self.hits.append((line, col, tag, ad, tuple(self.stack)))

    def handle_endtag(self, tag: str) -> None:
        if tag == "svg" and self.svg_depth:
            self.svg_depth -= 1
        # pop to matching open (tolerate strays)
        if tag in VOID:
            return
        if tag in self.stack:
            while self.stack and self.stack[-1] != tag:
                self.stack.pop()
            if self.stack:
                self.stack.pop()


def scan_text(text: str) -> Tuple[List[Tuple[int, int, str, Dict[str, str], Tuple[str, ...]]], int]:
    p = _RoleScan()
    try:
        p.feed(text)
        p.close()
    except Exception:
        pass  # malformed HTML: keep what was parsed
    return p.hits, p.svg_skipped


# ---------------------------------------------------------------- audit
_SEV = {"R1": "error", "R2": "error", "R4": "error",
        "R3": "advisory", "R5": "advisory", "R6": "advisory"}
_LAWNAME = {"R1": "unknown_role_token", "R2": "abstract_role_token",
            "R3": "redundant_implicit_role", "R4": "presentation_role_conflict",
            "R5": "role_on_nonrendered", "R6": "role_token_hygiene"}


def audit(roots: List[str], base: Path, allow: List[re.Pattern],
          strict: bool) -> Dict[str, object]:
    pages: List[Path] = []
    for r in roots:
        rp = Path(r)
        if not rp.is_absolute():
            rp = base / rp
        pages.extend(sorted(rp.rglob("*.html")))
    findings: List[Dict[str, object]] = []
    census = {"pages": 0, "role_elements": 0, "svg_role_skipped": 0,
              "redundant_by_tag": {}, "tokens": {}}
    for page in pages:
        try:
            text = page.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        census["pages"] += 1
        hits, svg_skip = scan_text(text)
        census["svg_role_skipped"] += svg_skip
        for (line, col, tag, ad, anc) in hits:
            census["role_elements"] += 1
            raw_role = ad.get("role", "")
            census["tokens"][raw_role.strip().lower()] = \
                census["tokens"].get(raw_role.strip().lower(), 0) + 1
            if tag in NONRENDERED and raw_role.strip():
                law_rows = [("R5", raw_role,
                             f"<{tag}> never renders a node; the role is dead "
                             "weight (aria in HTML: roles apply to rendered "
                             "content)")]
            else:
                law_rows, _meta = classify_role(tag, raw_role, ad, list(anc))
            for law, token, detail in law_rows:
                rel = page.relative_to(base) if base in page.parents or \
                    page.parent == base else page
                key = f"{law}|{rel}|{token}"
                if any(rx.search(key) or rx.search(detail) for rx in allow):
                    continue
                sev = _SEV[law]
                if law == "R3":
                    b = census["redundant_by_tag"]
                    b[tag] = b.get(tag, 0) + 1
                findings.append({"law": law, "law_name": _LAWNAME[law],
                                 "severity": sev, "page": str(rel),
                                 "line": line, "col": col, "tag": tag,
                                 "token": token, "detail": detail})
    findings.sort(key=lambda f: (f["page"], f["line"], f["law"], f["token"]))
    errors = [f for f in findings if f["severity"] == "error"]
    advs = [f for f in findings if f["severity"] == "advisory"]
    failing = errors + (advs if strict else [])
    return {"schema": SCHEMA, "tool": "html_role_semantics_lint_cli",
            "roots": roots, "allow": [rx.pattern for rx in allow],
            "strict_advisories": strict, "findings": findings,
            "census": census,
            "summary": {"pages": census["pages"],
                        "role_elements": census["role_elements"],
                        "errors": len(errors), "advisories": len(advs),
                        "by_law": {k: sum(1 for f in findings if f["law"] == k)
                                   for k in ("R1", "R2", "R3", "R4", "R5", "R6")}},
            "rc": 1 if failing else 0}


def to_markdown(rep: Dict[str, object]) -> str:
    s = rep["summary"]  # type: ignore[index]
    out = [f"# ARIA role semantics lint — {s['pages']} pages, "
           f"{s['role_elements']} role elements", "",
           f"errors **{s['errors']}** · advisories {s['advisories']} · "
           f"rc {rep['rc']}", "", "|law|page|tag|token|detail|", "|-|-|-|-|-|"]
    for f in rep["findings"]:  # type: ignore[index]
        out.append(f"|{f['law']} {f['severity'][:3]}|{f['page']}:{f['line']}"
                   f"|<{f['tag']}>|`{f['token']}`|{f['detail']}|")
    return "\n".join(out) + "\n"


def main(argv: List[str]) -> int:
    ap = argparse.ArgumentParser(
        description="redundant/invalid ARIA role linter (W489)")
    ap.add_argument("--root", action="append", dest="roots", default=None,
                    help="directory to scan (repeatable)")
    ap.add_argument("--base", type=Path, default=Path("."))
    ap.add_argument("--allow", action="append", default=[],
                    help="regex suppressed on 'law|page|token' or detail")
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true", help="print JSON to stdout")
    ap.add_argument("--json-out", type=Path, default=None)
    ap.add_argument("--md-out", type=Path, default=None)
    ns = ap.parse_args(argv)
    if not ns.roots:
        print("error: at least one --root is required", file=sys.stderr)
        return 2
    for r in ns.roots:
        rp = Path(r) if Path(r).is_absolute() else ns.base / r
        if not rp.is_dir():
            print(f"error: --root is not a directory: {r}", file=sys.stderr)
            return 2
    try:
        allow = [re.compile(p) for p in ns.allow]
    except re.error as e:
        print(f"error: bad --allow regex: {e}", file=sys.stderr)
        return 2
    rep = audit(ns.roots, ns.base, allow, ns.strict_advisories)
    blob = json.dumps(rep, sort_keys=True, indent=1, ensure_ascii=True)
    if ns.json:
        print(blob)
    if ns.json_out:
        ns.json_out.parent.mkdir(parents=True, exist_ok=True)
        ns.json_out.write_text(blob + "\n", encoding="utf-8")
    if ns.md_out:
        ns.md_out.parent.mkdir(parents=True, exist_ok=True)
        ns.md_out.write_text(to_markdown(rep), encoding="utf-8")
    if not ns.json:
        s = rep["summary"]
        print(f"role lint: {s['pages']} pages, {s['role_elements']} role "
              f"elements, errors {s['errors']}, advisories {s['advisories']} "
              f"-> rc {rep['rc']}")
    return int(rep["rc"])


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
