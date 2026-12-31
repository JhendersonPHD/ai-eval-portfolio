#!/usr/bin/env python3
"""html_datalist_option_lint_cli.py — ``<datalist>``/``<option>``/``list=`` lint.

Read-only stdlib audit of every ``*.html`` page under ``--root`` for the three
things that have to agree for native autocomplete to work at all: a
``<datalist>`` needs an ``id``, an ``<input>`` needs a ``list`` attribute naming
that ``id``, and the datalist needs at least one ``<option>`` whose *value* is a
non-empty string. Each half is silent when it breaks: a typo in ``list`` or a
missing ``value`` does not throw, it just means the user types blind.

Laws (a subject can raise more than one: an id-less datalist reports D1 and, if
  it also carries a role, D7; option-level laws report once per offending row):
  D1 ``datalist_missing_id``      **error** — ``<datalist>`` with no ``id`` (or
     an empty/whitespace one). ``list`` is an IDREF, so an unnamed datalist can
     never be reached: its suggestions exist in the DOM and nowhere else.
  D2 ``list_target_missing``      **error** — ``list="X"`` on an element with no
     ``<datalist id="X">`` in the same page. The attribute is inert; the control
     renders exactly as if it were absent.
  D3 ``datalist_unreferenced``    advisory — a datalist whose ``id`` no ``list``
     attribute points at. Dead markup shipped to the client for nothing.
  D4 ``option_empty_value``       **error** — an option whose effective
     suggestion value is the empty string (no ``value`` attribute *and* no text,
     or an explicit ``value=""``). WHATWG filters these out of the suggestion
     set, so the row can never be picked.
  D5 ``option_disabled``          advisory — ``disabled`` options are filtered
     from the suggestion list by the same rule, so they occupy source lines and
     surface nothing.
  D6 ``duplicate_option_value``   advisory — two suggestions with the same
     effective value in one datalist: the dropdown shows the same string twice.
  D7 ``datalist_role_forbidden``  **error** — ``role=`` on a ``<datalist>``. Its
     implicit role is ``listbox`` and no role override is permitted; setting one
     (typically ``role="list"`` or ``role="presentation"``) hides or mangles the
     very popup the element exists to provide.
  D8 ``list_inert_on_target``     **error** — ``list=`` on an element the
     attribute does not apply to: a non-``input`` element, or an input in a
     type that ignores it (``password``, ``checkbox``, ``radio``, ``file``,
     ``submit``, ``image``, ``hidden``, ``button``, ``reset``). Supported types:
     text, search, url, tel, email, number, date, month, week, time,
     datetime-local, range, color.
  D9 ``datalist_no_options``      **error** — a referenced datalist with zero
     ``<option>`` descendants. The binding is wired correctly and the suggestion
     set is still empty, so the affordance (the dropdown arrow) lies.

Everything else passes: a datalist with an ``id``, one or more valued options,
and at least one input pointing at it.

Deliberately out of scope (owned elsewhere or by design): duplicate ``id``
values across the page are ``html_dup_id_audit_cli.py``'s axis -- here a second
datalist sharing an id simply resolves to the first and is reported as D3;
``label``/``for`` wiring is the form-label CLIs' axis. An option's ``label``
attribute is NOT validated: per MDN browsers disagree on whether it replaces
``value`` (Firefox) or supplements it (Chrome/Safari), so it is a styling
choice, not a defect.

Exit codes: 0 clean (no errors), 1 errors present (or advisories present under
``--strict-advisories``), 2 InputLaw (missing root / root not a directory /
zero HTML pages).

Outputs: human Markdown on stdout (or ``--md-out``), or the JSON payload with
``--json``/``--json-out``. Schema ``l3-portfolio/html-datalist-option/v1``.
Deterministic: pages sorted by root-relative path, findings sorted by
(page, line, code, detail), JSON keys sorted. No absolute path ever enters the
payload: pages are recorded relative to ``--root``.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set

SCHEMA = "l3-portfolio/html-datalist-option/v1"

VOID_TAGS = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
})

# WHATWG 4.10.5.1.3 + MDN input/list: the states that honour a datalist binding.
LIST_SUPPORTING_TYPES = frozenset({
    "text", "search", "url", "tel", "email", "number", "date", "month",
    "week", "time", "datetime-local", "range", "color",
})
# Types that accept the attribute in source but ignore it entirely.
LIST_IGNORING_TYPES = frozenset({
    "password", "checkbox", "radio", "file", "submit", "image", "hidden",
    "button", "reset",
})

LAWS: Dict[str, str] = {
    "D1": "datalist has no id, so no list attribute can ever reach it",
    "D2": "list attribute points at an id with no datalist in the same page",
    "D3": "datalist id is not referenced by any list attribute on the page",
    "D4": "option contributes no suggestion (effective value is empty)",
    "D5": "disabled option is filtered out of the suggestion set",
    "D6": "two options in one datalist share the same suggestion value",
    "D7": "role attribute set on a datalist; implicit listbox role is not "
          "overridable",
    "D8": "list attribute on an element or input type that ignores it",
    "D9": "referenced datalist holds no option elements, so the suggestion set "
          "is empty",
}

SEVERITY: Dict[str, str] = {
    "D1": "error", "D2": "error", "D4": "error", "D7": "error",
    "D8": "error", "D9": "error",
    "D3": "advisory", "D5": "advisory", "D6": "advisory",
}

_WS_RE = re.compile(r"\s+")


def _flat(text: str) -> str:
    return _WS_RE.sub(" ", text).strip()


class _Node:
    """Minimal element record: tag, lower-cased attrs, position, children."""

    __slots__ = ("tag", "attrs", "line", "children", "parent", "text")

    def __init__(self, tag: str, attrs: Dict[str, str], line: int,
                 parent: Optional["_Node"]) -> None:
        self.tag = tag
        self.attrs = attrs
        self.line = line
        self.parent = parent
        self.children: List["_Node"] = []
        self.text = ""

    def get(self, name: str) -> str:
        return (self.attrs.get(name) or "").strip()

    def has(self, name: str) -> bool:
        return name in self.attrs


class _TreeBuilder(HTMLParser):
    """Tolerant element tree: auto-closes ``option`` and drops void children."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Node("#document", {}, 0, None)
        self.stack: List[_Node] = [self.root]
        self.nodes: List[_Node] = []

    def _push(self, tag: str, attrs: Dict[str, str]) -> _Node:
        parent = self.stack[-1]
        node = _Node(tag, attrs, self.getpos()[0], parent)
        parent.children.append(node)
        self.nodes.append(node)
        return node

    def handle_starttag(self, tag: str, attrs) -> None:  # noqa: ANN001
        d = {(k or "").lower(): (v if v is not None else "") for k, v in attrs}
        if tag == "option":
            # <option> end tags are omissible; an unclosed sibling is implicitly
            # closed so options stay siblings instead of nesting inside one
            # another, which would double-count every descendant walk.
            while len(self.stack) > 1 and self.stack[-1].tag == "option":
                self.stack.pop()
        node = self._push(tag, d)
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs) -> None:  # noqa: ANN001
        d = {(k or "").lower(): (v if v is not None else "") for k, v in attrs}
        self._push(tag, d)            # self-closing: never takes children

    def handle_endtag(self, tag: str) -> None:
        if tag in VOID_TAGS:
            return
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data: str) -> None:
        if len(self.stack) > 1:
            self.stack[-1].text += data


def _descendant_options(node: _Node) -> List[_Node]:
    """Every ``option`` beneath ``node``, in document order (spec says
    descendant, not child, so nested wrappers still count)."""
    out: List[_Node] = []
    stack = list(node.children)
    while stack:
        cur = stack.pop(0)
        if cur.tag == "option":
            out.append(cur)
        stack = list(cur.children) + stack
    return out


def _option_value(opt: _Node) -> str:
    """Effective suggestion value: the ``value`` attribute when present, else
    the option's own text content."""
    if opt.has("value"):
        return opt.attrs.get("value", "")
    return _flat(opt.text)


def _excerpt(opt: _Node, value: str) -> str:
    """Short label for a finding: the suggestion value when there is one,
    otherwise the option's raw source text, so the report stays traceable."""
    return _flat(value or opt.attrs.get("value", "") or opt.text)[:60]


def _collect(page: Path, rel: str) -> Dict[str, Any]:
    builder = _TreeBuilder()
    try:
        builder.feed(page.read_text(encoding="utf-8", errors="replace"))
    except (OSError, UnicodeError) as exc:
        return {"page": rel, "error": str(exc), "datalists": [], "lists": []}
    datalists = [n for n in builder.nodes if n.tag == "datalist"]
    lists = [n for n in builder.nodes if n.has("list")]
    return {"page": rel, "nodes": builder.nodes, "datalists": datalists,
            "lists": lists}


def audit_page(page: Path, root: Path) -> Dict[str, Any]:
    """Lint one page's datalist wiring. Returns per-page record + findings."""
    rel = str(page.relative_to(root))
    col = _collect(page, rel)
    findings: List[Dict[str, Any]] = []

    def add(code: str, node: _Node, detail: str,
           value: Optional[str] = None, excerpt: Optional[str] = None) -> None:
        findings.append({
            "page": rel, "line": node.line, "code": code,
            "severity": SEVERITY[code], "law": LAWS[code],
            "value": value, "excerpt": excerpt, "detail": detail,
        })

    if col.get("error"):
        return {"page": rel, "error": col["error"], "datalists": 0,
                "options": 0, "list_refs": 0, "findings": []}

    datalists: List[_Node] = col["datalists"]
    lists: List[_Node] = col["lists"]

    # id -> first datalist carrying it, matching getElementById semantics.
    by_id: Dict[str, _Node] = {}
    for dl in datalists:
        did = dl.get("id")
        if did and did not in by_id:
            by_id[did] = dl

    referenced: Set[str] = set()
    for ref in lists:
        target = ref.get("list")
        if not target:
            add("D2", ref, "list attribute present but empty; nothing to bind")
            continue
        if target not in by_id:
            add("D2", ref,
                f"list=\"{target}\" resolves to no datalist on this page",
                value=target)
            continue
        referenced.add(target)
        # D8: the binding resolves, but the host ignores it.
        if ref.tag != "input":
            add("D8", ref,
                f"list attribute on <{ref.tag}>, which is not a text-entry "
                f"control", value=target)
        else:
            itype = (ref.get("type") or "text").lower()
            if itype in LIST_IGNORING_TYPES:
                add("D8", ref,
                    f"input type=\"{itype}\" ignores the list attribute",
                    value=target)
            elif itype not in LIST_SUPPORTING_TYPES:
                add("D8", ref,
                    f"input type=\"{itype}\" is not a list-supporting state",
                    value=target)

    total_options = 0
    for dl in datalists:
        did = dl.get("id")
        if not did:
            add("D1", dl, "datalist carries no usable id, so the element is "
                          "unreachable from any input")
        if dl.has("role"):
            add("D7", dl,
                f"role=\"{dl.get('role')}\" on a datalist; the implicit listbox "
                f"role may not be overridden")
        opts = _descendant_options(dl)
        total_options += len(opts)
        if not opts:
            if did and did in referenced:
                add("D9", dl,
                    f"datalist id=\"{did}\" is bound by a list attribute but "
                    f"contains no option elements", value=did)
            elif not did:
                add("D9", dl, "datalist contains no option elements")
        else:
            # Option-level laws apply to every datalist, referenced or not: an
            # empty or duplicated suggestion is dead markup either way, and
            # gating on `referenced` would hide D4/D5/D6 inside orphan lists.
            seen: Dict[str, int] = {}
            for opt in opts:
                value = _option_value(opt)
                exc = _excerpt(opt, value)
                if opt.has("disabled"):
                    add("D5", opt,
                        "disabled option is filtered from the suggestion set",
                        value=value or None, excerpt=exc or None)
                    continue
                if not value.strip():
                    why = ("value attribute is empty" if opt.has("value")
                           else "no value attribute and no text content")
                    add("D4", opt,
                        f"option yields an empty suggestion ({why})",
                        value=value or "", excerpt="<empty>")
                    continue
                seen[value] = seen.get(value, 0) + 1
                if seen[value] == 2:
                    add("D6", opt,
                        f"suggestion value \"{value[:40]}\" already offered by "
                        f"an earlier option in this datalist",
                        value=value, excerpt=exc or None)
        if did and did not in referenced and did in by_id \
                and by_id[did] is dl:
            add("D3", dl,
                f"datalist id=\"{did}\" is never named by a list attribute on "
                f"this page", value=did)

    findings.sort(key=lambda f: (f["page"], f["line"], f["code"], f["detail"]))
    return {"page": rel, "datalists": len(datalists),
            "options": total_options, "list_refs": len(lists),
            "findings": findings}


def summarize(root: Path, exclude: Sequence[str] = ()) -> Dict[str, Any]:
    pages = sorted(p for p in root.rglob("*.html") if p.is_file())
    if exclude:
        from fnmatch import fnmatch

        def dropped(p: Path) -> bool:
            rel = str(p.relative_to(root))
            return any(fnmatch(rel, g) or fnmatch(p.name, g) for g in exclude)

        pages = [p for p in pages if not dropped(p)]
    results = [audit_page(p, root) for p in pages]

    findings: List[Dict[str, Any]] = []
    for res in results:
        findings.extend(res["findings"])
    errors = [f for f in findings if f["severity"] == "error"]
    advisories = [f for f in findings if f["severity"] == "advisory"]
    by_code: Dict[str, int] = {}
    for f in findings:
        by_code[f["code"]] = by_code.get(f["code"], 0) + 1
    pages_with_findings = sorted({f["page"] for f in findings})
    return {
        "schema": SCHEMA,
        "root": str(root),
        "summary": {
            "pages": len(pages),
            "pages_with_datalists": sum(1 for r in results if r["datalists"]),
            "pages_with_list_refs": sum(1 for r in results if r["list_refs"]),
            "datalists": sum(r["datalists"] for r in results),
            "options": sum(r["options"] for r in results),
            "list_refs": sum(r["list_refs"] for r in results),
            "errors": len(errors),
            "advisories": len(advisories),
            "by_code": dict(sorted(by_code.items())),
            "pages_with_findings": pages_with_findings,
            "clean": not errors,
        },
        "findings": findings,
        "errors": errors,
        "advisories": advisories,
        "pages": results,
    }


def render_md(payload: Dict[str, Any], title: str) -> str:
    s = payload["summary"]
    lines = [
        f"# {title}", "",
        f"- schema: `{payload['schema']}`",
        f"- root: `{payload['root']}`",
        f"- pages: {s['pages']}  datalists: {s['datalists']}  options: "
        f"{s['options']}  list refs: {s['list_refs']}",
        f"- pages with datalists: {s['pages_with_datalists']}  with list refs: "
        f"{s['pages_with_list_refs']}",
        f"- errors: {s['errors']}  advisories: {s['advisories']}  by_code: "
        f"{json.dumps(s['by_code'], sort_keys=True)}",
        f"- verdict: {'CLEAN' if s['clean'] else 'FAIL'}"
        f"{' (advisories present)' if s['advisories'] else ''}", "",
        "## Laws", "",
        "|code|severity|law|",
        "|---|---|---|",
    ]
    for code in sorted(LAWS):
        lines.append(f"|{code}|{SEVERITY[code]}|{LAWS[code]}|")
    lines.append("")
    if payload["findings"]:
        lines += ["## Findings", "",
                  "|page|line|code|severity|value|excerpt|detail|",
                  "|---|---|---|---|---|---|---|"]
        for f in payload["findings"]:
            lines.append(
                f"|{f['page']}|{f['line']}|{f['code']}|{f['severity']}"
                f"|{f.get('value') or '-'}|{f.get('excerpt') or '-'}"
                f"|{f['detail']}|")
        lines.append("")
    else:
        lines += ["No findings: every datalist is named, reachable, bound, and "
                  "offers at least one valued suggestion.", ""]
    lines += ["## Per-page rollup", "",
              "|page|datalists|options|list refs|findings|",
              "|---|---|---|---|---|"]
    fmap: Dict[str, int] = {}
    for f in payload["findings"]:
        fmap[f["page"]] = fmap.get(f["page"], 0) + 1
    for res in payload["pages"]:
        if not res["datalists"] and not res["list_refs"]:
            continue
        lines.append(f"|{res['page']}|{res['datalists']}|{res['options']}"
                     f"|{res['list_refs']}|{fmap.get(res['page'], 0)}|")
    lines.append("")
    return "\n".join(lines)


def _inputlaw(msg: str) -> int:
    print(f"datalist-option-lint InputLaw: {msg}", file=sys.stderr)
    return 2


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Audit local HTML for broken <datalist>/<option>/list "
                    "wiring (D1-D9).")
    ap.add_argument("--root", default="site", help="HTML tree to audit "
                                                  "(default site)")
    ap.add_argument("--exclude", action="append", default=[], metavar="GLOB",
                    help="glob matched against the root-relative page path "
                         "(repeatable)")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="treat D3/D5/D6 advisories as rc-1 failures")
    ap.add_argument("--json", action="store_true",
                    help="print the JSON report instead of Markdown")
    ap.add_argument("--md-out", default=None, metavar="FILE",
                    help="write the Markdown report here")
    ap.add_argument("--json-out", default=None, metavar="FILE",
                    help="write the JSON report here")
    args = ap.parse_args(list(argv) if argv is not None else None)

    root = Path(args.root)
    if not root.exists():
        return _inputlaw(f"root missing: {root}")
    if not root.is_dir():
        return _inputlaw(f"root not a directory: {root}")
    payload = summarize(root, args.exclude)
    if payload["summary"]["pages"] == 0:
        return _inputlaw(f"zero HTML pages under {root}")

    md = render_md(payload, "HTML datalist/option/list lint (D1-D9)")
    js = json.dumps(payload, indent=1, sort_keys=True)
    if args.md_out:
        Path(args.md_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.md_out).write_text(md + "\n", encoding="utf-8")
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(js + "\n", encoding="utf-8")
    if not args.md_out or not args.json_out:
        print(js if args.json else md)

    s = payload["summary"]
    fail = (not s["clean"]) or (args.strict_advisories and s["advisories"])
    # Status line goes to stderr so stdout stays pure Markdown or pure JSON.
    print(f"datalist-option-lint: pages={s['pages']} "
          f"datalists={s['datalists']} options={s['options']} "
          f"list_refs={s['list_refs']} errors={s['errors']} "
          f"advisories={s['advisories']} "
          f"by_code={json.dumps(s['by_code'], sort_keys=True)} "
          f"rc={1 if fail else 0}", file=sys.stderr)
    return 1 if fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
