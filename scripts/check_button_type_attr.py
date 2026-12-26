#!/usr/bin/env python3
"""check_button_type_attr.py — explicit button `type` audit (W201, 2026-12-26).

Read-only, stdlib-only, offline, deterministic (no clock, no mtime in output;
findings sorted by page -> law -> line; JSON emitted with ``sort_keys=True``).
Walks every ``*.html`` under ``--root`` RECURSIVELY and judges every rendered
``<button>`` against the HTML spec's type default.

WHY THIS TOOL EXISTS (incumbents read before writing, all stay in force).
Nothing in the lane audits the ``type`` attribute of ``<button>``:
``check_accessibility_labels.py`` reads buttons for LABELS and focusability,
``check_keyboard_parity.py`` for keydown handlers, ``check_dialog_focus_trap.py``
for trap membership, ``check_mobile_390.py`` for tap targets,
``tools/check_focus_order.py`` for tab order — none of them ever looks at
``get("type")`` (grep for ``type=submit|"submit"|implicit`` across those five:
zero hits). ``check_form_*`` scripts do not exist in this repo. So the
implicit-submit footgun is unowned while the site ships 2600+ buttons.

The footgun is the SPEC default, not a style choice: MDN's button reference
(https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button,
fetched live via search_hub 2026-12-26) states "submit" "is the default if the
attribute is not specified for buttons associated with a <form>, or if the
attribute is an empty or invalid value", and advises "If your buttons are not
for submitting form data to a server, be sure to set their type attribute to
button." Real-world burn reports confirm the class of bug: reactstrap #382 and
ClickHouse click-ui #1092 (component library buttons defaulting to submit and
causing accidental form submissions); splitforms.com and client-side-form.com
(live-checked 2026-12-26) document Enter-key implicit submission through
untyped buttons.

Form-association model (spec-faithful, offline):
  * ancestor model — a button inside an OPEN ``<form>`` element belongs to the
    innermost unclosed ancestor form. ``<form>`` is NOT void: nesting another
    form inside one is ignored by browsers (the inner tag never creates an
    element), so an inner ``<form>`` is censused as ignored and the button's
    owner stays the outer one.
  * ``form=`` override — when a button carries ``form="ID"``, the ID lookup
    replaces the ancestor: if a ``<form id="ID">`` exists in the document the
    button associates with it; if the ID matches nothing, or matched a
    NON-form element, or the value is empty, the attribute is "treated as
    not specified" (WHATWG) — the ancestor model stands and A2 is raised.
  * ``<template>``/``<noscript>`` contents are EXEMPT from laws and only
    censused (template content is inert until cloned; noscript is fallback
    markup), the same scope convention as W200.

Laws (schema ``l3-portfolio/button-type/v1``):

Errors (rc 1):

 B1 implicit_submit_type   the button has NO type attribute, or an empty /
      whitespace-only one. Per spec that is a SUBMIT button — inside a form it
      can fire submission (Enter key, programmatic form.submit() adjacency);
      outside it the default is inert today but silently arms the moment the
      markup moves into a form. Detail states which case applies.
 B2 invalid_type_token   a present, non-empty type whose normalized value is
      not exactly button / submit / reset (e.g. "sumbit", "Btn", "normal").
      The browser falls back to submit — the author's intent was lost.

Advisories (rc-neutral; ``--strict-advisories`` promotes them to rc 1):

 A1 submit_semantics_without_form   the button's COMPUTED type is submit
      (implicit via B1, invalid via B2, or an explicit type="submit") and it
      has NO form owner under the model above: the submit semantics are dead
      weight — this is a JS-driven button that should declare type="button".
      Never fires when the button really owns a form (then B1/B2 alone carry
      the risk, and an explicit submit is fine).
 A2 ghost_form_reference   the button carries ``form=`` but the reference
      cannot resolve: the ID matches no form element, or the value is empty —
      the attribute is then treated as not specified, so a computed submit
      outside a form fires A1 too.
 A3 duplicate_type_attribute   two or more ``type`` attributes on one button;
      HTML keeps the FIRST value and the rest are dead markup — counted,
      never silently passed.

Input law: ``--root`` missing or not a directory -> rc 2 with stderr, no
traceback. SFW law: page text is scanned with the lane's single shared token
list imported from ``check_srcset_width_audit.BANNED_SFW_TOKENS`` (no third
copy, per W199/W200), matched on WORD boundaries (analysis never trips
'anal'); a hit exits rc 3 naming only the offending PAGE, never the matched
text. ``site/page.html`` is NEVER READ (hard-excluded at walk time; owner
directive).

exit codes: 0 clean · 1 findings (or advisories with --strict-advisories)
· 2 input law · 3 SFW refusal.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from check_srcset_width_audit import BANNED_SFW_TOKENS  # noqa: E402

SCHEMA = "l3-portfolio/button-type/v1"
DEFAULT_ROOT = "site"
EXCLUDED_NAME = "page.html"  # owner directive: never read

VALID_TYPES = frozenset({"button", "submit", "reset"})
_EXEMPT_PARENTS = ("template", "noscript")
_WORD_RE = re.compile(r"[a-z]+")
ALL_LAWS = ("B1", "B2", "A1", "A2", "A3")
_ERROR_LAWS = ("B1", "B2")


# ---------------------------------------------------------------------------
# SFW gate (shared list, word-boundary match, never echoed)
# ---------------------------------------------------------------------------

def sfw_scan(text: str) -> Optional[str]:
    """Whole-word match only (same semantics as the W197/W200 gate); returns
    the token, which callers never print."""
    for tok in _WORD_RE.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


# ---------------------------------------------------------------------------
# button + form collection
# ---------------------------------------------------------------------------

class ButtonCollector(HTMLParser):
    """Collect every rendered ``<button>`` with its line, attributes (first
    occurrence wins, per the HTML duplicate-attribute rule) and exemption
    state, plus every ``<form id=..>`` and whether the button sat inside an
    open form.

    ``<button/>`` self-closure is treated as an OPENING tag (HTML has no
    self-closing for non-void elements; browsers would swallow the rest of
    the document) so an unmatched start tag still balances via the implicit
    close at EOF.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.buttons: List[Dict[str, Any]] = []
        self.form_ids: Dict[str, int] = {}   # id -> count of forms with it
        self._skip_depth = 0
        self._form_stack: List[int] = []     # marker per open form
        self._ignored_forms = 0
        self._form_seq = 0

    def handle_starttag(self, tag: str,
                        attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag in _EXEMPT_PARENTS:
            self._skip_depth += 1
            return
        if tag == "form":
            if self._form_stack:
                self._ignored_forms += 1   # nested <form>: browsers ignore it
                return
            self._form_seq += 1
            self._form_stack.append(self._form_seq)
            fid = self._attr(attrs, "id")
            if fid:
                self.form_ids[fid.lower()] = self.form_ids.get(fid.lower(),
                                                               0) + 1
            return
        if tag != "button":
            return
        d: Dict[str, str] = {}
        dupes = 0
        for k, v in attrs:
            k = k.lower()
            if k in d:
                if k == "type":
                    dupes += 1             # A3 counts TYPE dupes only
                continue                   # duplicate attr: first wins
            d[k] = (v if v is not None else "").strip()
        line, _ = self.getpos()
        exempt = self._skip_depth > 0
        in_form = len(self._form_stack) > 0
        self.buttons.append({"line": line, "attrs": d, "exempt": exempt,
                             "in_form": in_form, "dupes": dupes})

    def handle_startendtag(self, tag: str,
                           attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag == "button":
            self.handle_starttag(tag, attrs)
        elif tag in _EXEMPT_PARENTS or tag == "form":
            pass  # inert container self-closure: no depth change to undo
        # other self-closed tags are irrelevant to this census

    def handle_endtag(self, tag: str) -> None:
        if tag in _EXEMPT_PARENTS:
            if self._skip_depth:
                self._skip_depth -= 1
            return
        if tag == "form" and self._form_stack:
            self._form_stack.pop()

    @staticmethod
    def _attr(attrs: List[Tuple[str, Optional[str]]], name: str) -> str:
        for k, v in attrs:
            if k.lower() == name:
                return (v or "").strip()
        return ""


# ---------------------------------------------------------------------------
# per-page judgement
# ---------------------------------------------------------------------------

def computed_submit(raw_type: Optional[str], present: bool) -> bool:
    """Spec default: missing / empty / whitespace / invalid -> submit."""
    if not present:
        return True
    t = (raw_type or "").strip().lower()
    if not t or t not in VALID_TYPES:
        return True
    return t == "submit"


def judge_page(html_text: str) -> Dict[str, Any]:
    parser = ButtonCollector()
    parser.feed(html_text)
    parser.close()
    buttons = parser.buttons
    live = [b for b in buttons if not b["exempt"]]
    findings: List[Dict[str, Any]] = []

    def form_ref_kind(b_attrs: Dict[str, str]) -> str:
        """'none' | 'good' | 'ghost-empty' | 'ghost' for the form= attr."""
        if "form" not in b_attrs:
            return "none"
        val = (b_attrs.get("form") or "").strip()
        if not val:
            return "ghost-empty"
        return "good" if parser.form_ids.get(val.lower(), 0) else "ghost"

    owned_total = 0
    for b in live:
        a = b["attrs"]
        present = "type" in a
        tval = (a.get("type") or "").strip()
        norm = tval.lower()
        implicit = (not present) or (not tval)
        invalid = present and bool(tval) and norm not in VALID_TYPES
        sub = computed_submit(norm, present)
        # form= override vs ancestor
        kind = form_ref_kind(a)
        if kind == "good":
            owned = True
        else:
            # no form=, or an unresolvable one (spec: treated as not
            # specified) -> nearest ancestor <form>, if any
            owned = b["in_form"]
        if owned:
            owned_total += 1
        loc = "inside <form>" if owned else "outside any form"
        if invalid:
            findings.append({
                "line": b["line"], "law": "B2",
                "detail": (f"invalid type={tval!r}: not one of "
                           f"button/submit/reset, browser falls back to "
                           f"submit ({loc}); author intent lost")})
        elif implicit:
            why = ("no type attribute" if not present else
                   f"empty/whitespace type={tval!r}")
            risk = ("can fire form submission (Enter key / implicit "
                    "submission)" if owned else
                    "spec default is submit: silently arms if this markup "
                    "moves into a form")
            findings.append({
                "line": b["line"], "law": "B1",
                "detail": (f"implicit submit ({why}) {loc}: {risk}; "
                           f'declare type="button" unless it submits')})
        if kind in ("ghost", "ghost-empty"):
            bad = ("form= value is empty (invalid; treated as not "
                   "specified)" if kind == "ghost-empty" else
                   f'form="{(a.get("form") or "").strip()}" matches no '
                   f"<form id=...> in this document (treated as not "
                   f"specified; ancestor association stands)")
            findings.append({"line": b["line"], "law": "A2", "detail": bad})
        if sub and not owned:
            src = ("invalid type -> submit default" if invalid else
                   "implicit submit default" if implicit else
                   'explicit type="submit"')
            findings.append({
                "line": b["line"], "law": "A1",
                "detail": (f"submit semantics without a form ({src}, "
                           f"{loc}): dead weight — this is a scripted "
                           f'button; type="button" is the honest claim')})
        if b["dupes"]:
            findings.append({
                "line": b["line"], "law": "A3",
                "detail": (f"duplicate type attribute x{b['dupes'] + 1}: "
                           f"HTML keeps the FIRST value; later copies are "
                           f'dead markup (effective type {norm or "submit"})')})
    findings.sort(key=lambda x: (x["law"], x["line"], x["detail"]))
    counts = {law: sum(1 for f in findings if f["law"] == law)
              for law in ALL_LAWS}
    return {
        "findings": findings,
        "counts": counts,
        "buttons": len(buttons),
        "live": len(live),
        "exempt": len(buttons) - len(live),
        "ignored_forms": parser._ignored_forms,
        "in_form": owned_total,
    }


# ---------------------------------------------------------------------------
# site walk
# ---------------------------------------------------------------------------

def audit_site(root: Path, *, strict: bool) -> Dict[str, Any]:
    root = root.resolve()
    pages = sorted((p for p in root.rglob("*.html")
                    if p.is_file() and p.name != EXCLUDED_NAME),
                   key=lambda p: str(p))
    law_counts: Dict[str, int] = {law: 0 for law in ALL_LAWS}
    sfw_pages: List[str] = []
    per_page: List[Dict[str, Any]] = []
    tot = {"buttons": 0, "live": 0, "in_form": 0, "exempt": 0,
           "ignored_forms": 0, "pages_with_buttons": 0}
    for p in pages:
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            return {"rc": 2, "error": f"cannot read {p}: {exc}"}
        if sfw_scan(text):
            sfw_pages.append(str(p.relative_to(root)))
            continue
        res = judge_page(text)
        rel = str(p.relative_to(root))
        tot["buttons"] += res["buttons"]
        tot["live"] += res["live"]
        tot["in_form"] += res["in_form"]
        tot["exempt"] += res["exempt"]
        tot["ignored_forms"] += res["ignored_forms"]
        if res["buttons"]:
            tot["pages_with_buttons"] += 1
        for fd in res["findings"]:
            law_counts[fd["law"]] = law_counts.get(fd["law"], 0) + 1
            fd["page"] = rel
        if res["buttons"]:
            per_page.append({"page": rel, **res})
    errors = sum(c for law, c in law_counts.items() if law in _ERROR_LAWS)
    advisories = sum(c for law, c in law_counts.items()
                     if law not in _ERROR_LAWS)
    findings_all: List[Dict[str, Any]] = []
    for pg in per_page:
        for fd in pg["findings"]:
            if fd["law"] in _ERROR_LAWS or strict:
                findings_all.append(fd)
    ranked = sorted(({"page": pg["page"], "counts": pg["counts"],
                      "buttons": pg["buttons"], "in_form": pg["in_form"]}
                     for pg in per_page
                     if any(pg["counts"].values())),
                    key=lambda r: (-sum(r["counts"].values()), r["page"]))
    if sfw_pages:
        rc = 3
    elif errors or (strict and advisories):
        rc = 1
    else:
        rc = 0
    return {
        "schema": SCHEMA,
        "rc": rc,
        "args": {"root": str(root), "strict_advisories": strict},
        "census": {
            "files_scanned": len(pages),
            "buttons_total": tot["buttons"],
            "buttons_live": tot["live"],
            "buttons_in_form": tot["in_form"],
            "buttons_exempt_template_noscript": tot["exempt"],
            "nested_forms_ignored": tot["ignored_forms"],
            "pages_with_buttons": tot["pages_with_buttons"],
            "sfw_refused_pages": len(sfw_pages),
        },
        "law_counts": law_counts,
        "errors": errors,
        "advisories": advisories,
        "findings": findings_all,
        "pages_ranked": ranked,
        "sfw_pages": sfw_pages,
    }


# ---------------------------------------------------------------------------
# reports
# ---------------------------------------------------------------------------

def render_md(rep: Dict[str, Any], top: int) -> str:
    c = rep["census"]
    L: List[str] = []
    L.append("# W201 — explicit button `type` audit")
    L.append("")
    L.append(f"Schema `{SCHEMA}` · root `{rep['args']['root']}` · rc "
             f"**{rep['rc']}**")
    L.append("")
    L.append(f"**{c['files_scanned']}** HTML files · **{c['buttons_total']}** "
             f"`<button>` · **{c['buttons_live']}** judged "
             f"({c['buttons_exempt_template_noscript']} template/noscript "
             f"exempt) · **{c['buttons_in_form']}** inside a form · "
             f"**{c['nested_forms_ignored']}** nested forms ignored · "
             f"**{c['pages_with_buttons']}** pages with buttons · "
             f"**{c['sfw_refused_pages']}** SFW-refused pages")
    if rep["sfw_pages"]:
        L.append("")
        L.append("SFW refusals (text never echoed): "
                 + ", ".join(rep["sfw_pages"]))
    L.append("")
    L.append("## Laws")
    L.append("")
    L.append("|law|class|meaning|count|")
    L.append("|---|---|---|---|")
    rows = [("B1", "error", "missing/empty type -> spec default SUBMIT"),
            ("B2", "error", "invalid type token -> fallback SUBMIT"),
            ("A1", "advisory", "computed submit with no form owner (dead "
                               "semantics / scripted button)"),
            ("A2", "advisory", "form= reference cannot resolve"),
            ("A3", "advisory", "duplicate type attributes on one button")]
    for law, cls, meaning in rows:
        L.append(f"|{law}|{cls}|{meaning}|"
                 f"{rep['law_counts'].get(law, 0)}|")
    L.append("")
    L.append(f"## Top {top} pages by findings")
    L.append("")
    L.append("|page|B1|B2|A1|A2|A3|buttons|in-form|")
    L.append("|---|---|---|---|---|---|---|---|")
    for r in rep["pages_ranked"][:top]:
        cc = r["counts"]
        L.append(f"|{r['page']}|{cc['B1']}|{cc['B2']}|{cc['A1']}|"
                 f"{cc['A2']}|{cc['A3']}|{r['buttons']}|{r['in_form']}|")
    L.append("")
    L.append("## Findings")
    L.append("")
    if not rep["findings"]:
        L.append("None under the current scope rules.")
    else:
        L.append("|law|page|line|detail|")
        L.append("|---|---|---|---|")
        for fd in rep["findings"]:
            L.append(f"|{fd['law']}|{fd['page']}|{fd['line']}|"
                     f"{fd['detail']}|")
    L.append("")
    L.append("Sources: MDN Web/HTML/Reference/Elements/button (type: submit "
             "is default when missing/empty/invalid; 'be sure to set type "
             "to button'); reactstrap #382 + ClickHouse click-ui #1092 "
             "(accidental-submit incidents); splitforms.com Enter-key "
             "implicit submission; client-side-form.com implicit submission "
             "and the Enter key (all live-checked 2026-12-26).")
    return "\n".join(L) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="explicit button type audit (W201)")
    ap.add_argument("--root", default=DEFAULT_ROOT)
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--json", dest="json_out", default=None)
    ap.add_argument("--md", dest="md_out", default=None)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print(f"input law: --root {args.root!r} is not a directory",
              file=sys.stderr)
        return 2
    if args.top < 1:
        print("input law: --top must be >= 1", file=sys.stderr)
        return 2

    rep = audit_site(root, strict=args.strict_advisories)
    rc = rep["rc"]
    if rc == 2:
        print(f"input law: {rep['error']}", file=sys.stderr)
        return 2
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(rep, sort_keys=True, indent=1) + "\n",
            encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(rep, args.top),
                                     encoding="utf-8")
    if not args.quiet:
        c = rep["census"]
        print(f"button-type {SCHEMA}: rc={rc} files={c['files_scanned']} "
              f"buttons={c['buttons_total']} live={c['buttons_live']} "
              f"in_form={c['buttons_in_form']} "
              f"errors={rep['errors']} advisories={rep['advisories']} "
              f"laws={rep['law_counts']}")
        if rc == 3:
            print("SFW refusal — pages: " + ", ".join(rep["sfw_pages"]),
                  file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
