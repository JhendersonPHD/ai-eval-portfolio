#!/usr/bin/env python3
"""a11y_locator_resilience.py — accessibility locator resilience scorer (JSON -> MD).

Pure-stdlib CLI. Input: one JSON document describing a synthetic DOM, a set of
candidate locators (css / xpath / aria role+name) and a list of DOM mutations.
Each mutation is applied INDEPENDENTLY to a pristine copy of the DOM (law:
MUTATION INDEPENDENCE — results never depend on mutation order). Every locator
is resolved against every mutated DOM:

  survived  exactly 1 match
  broken    0 matches
  ambiguous 2+ matches (counts as NOT survived)

Output: ONE deterministic Markdown report (stdout, or --out FILE) plus a JSON
envelope (--json) with schema l3-portfolio/a11y-locator-resilience/v1.

Locator subset laws (v1, documented, deterministic):
  CSS   compound selectors tag / #id / .class / [attr] / [attr=value] /
        [attr="value"], joined by descendant (space) or child (>) combinators.
        Tags case-insensitive; ids/classes/attr values exact.
  XPATH single-step `//` only: //tag, //*, predicates in written order:
        [@attr], [@attr='v'], [text()='v'] (DIRECT text only), [N] (1-based
        among survivors, document order).
  ARIA  role + optional accessible name. Role = explicit role attribute else
        IMPLICIT_ROLES tag map. Accessible name = aria-label else title else
        (for NAME_FROM_CONTENT roles) whitespace-collapsed full descendant text.
        No aria-labelledby support in v1.

rc: 0 ok · 3 validation error (stderr receipt, `alr:` prefix).
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import sys

SCHEMA = "l3-portfolio/a11y-locator-resilience/v1"

IMPLICIT_ROLES = {
    "a": "link",
    "button": "button",
    "nav": "navigation",
    "main": "main",
    "header": "banner",
    "footer": "contentinfo",
    "aside": "complementary",
    "form": "form",
    "textarea": "textbox",
    "select": "combobox",
    "img": "img",
    "ul": "list",
    "ol": "list",
    "li": "listitem",
    "table": "table",
    "td": "cell",
    "th": "columnheader",
    "dialog": "dialog",
    "h1": "heading",
    "h2": "heading",
    "h3": "heading",
    "h4": "heading",
    "h5": "heading",
    "h6": "heading",
}
INPUT_TYPE_ROLES = {
    "button": "button",
    "submit": "button",
    "reset": "button",
    "image": "button",
    "text": "textbox",
    "search": "searchbox",
    "email": "textbox",
    "tel": "textbox",
    "url": "textbox",
    "password": "textbox",
    "hidden": None,
}
NAME_FROM_CONTENT = {
    "button",
    "link",
    "heading",
    "cell",
    "columnheader",
    "rowheader",
    "tab",
    "menuitem",
    "option",
}
KNOWN_OPS = {
    "rename_tag",
    "set_attr",
    "add_attr",
    "remove_attr",
    "set_text",
    "reorder_children",
    "wrap",
    "dup_sibling",
}
KIND_ORDER = ("css", "xpath", "aria")


class AlrError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _collapse(s: str) -> str:
    return " ".join(s.split())


def iter_elements(node):
    yield node
    for ch in node.get("children") or []:
        yield from iter_elements(ch)


def parent_map(root):
    pm = {}
    for el in iter_elements(root):
        for ch in el.get("children") or []:
            pm[id(ch)] = el
    return pm


def find_by_id(root, tid):
    for el in iter_elements(root):
        if (el.get("attrs") or {}).get("id") == tid:
            return el
    return None


def direct_text(el):
    return el.get("text") or ""


def full_text(el):
    return _collapse(" ".join(direct_text(e) for e in iter_elements(el)))


def implicit_role(el):
    tag = (el.get("tag") or "").lower()
    if tag == "input":
        return INPUT_TYPE_ROLES.get((el.get("attrs") or {}).get("type", "text"), "textbox")
    return IMPLICIT_ROLES.get(tag)


def computed_role(el):
    explicit = (el.get("attrs") or {}).get("role")
    if explicit:
        return explicit
    return implicit_role(el)


def accessible_name(el):
    attrs = el.get("attrs") or {}
    if attrs.get("aria-label"):
        return _collapse(attrs["aria-label"])
    if attrs.get("title"):
        return _collapse(attrs["title"])
    role = computed_role(el)
    if role in NAME_FROM_CONTENT:
        return full_text(el)
    return ""


# ---------------------------------------------------------------- CSS subset

_COMPOUND_RE = re.compile(
    r"""
    (?P<tag>\*|[A-Za-z][\w-]*)?
    ((?:\#[\w-]+)
     |(?:\.[\w-]+)
     |(?:\[[\w-]+(?:=(?:"[^"]*"|'[^']*'|[^\]\s]+))?\])
    )*
    """,
    re.VERBOSE,
)


def _parse_compound(tok):
    m = _COMPOUND_RE.fullmatch(tok)
    if not m:
        raise AlrError("bad_css")
    tag = m.group("tag")
    rest = tok[len(tag or "") :]
    cid, classes, attrs = None, [], []
    i = 0
    while i < len(rest):
        if rest.startswith("#", i):
            j = i + 1
            while j < len(rest) and (rest[j].isalnum() or rest[j] in "-_"):
                j += 1
            cid = rest[i + 1 : j]
        elif rest.startswith(".", i):
            j = i + 1
            while j < len(rest) and (rest[j].isalnum() or rest[j] in "-_"):
                j += 1
            classes.append(rest[i + 1 : j])
        elif rest.startswith("[", i):
            j = rest.index("]", i)
            inner = rest[i + 1 : j]
            if "=" in inner:
                name, val = inner.split("=", 1)
                val = val.strip("'\"")
                attrs.append((name, val))
            else:
                attrs.append((inner, None))
            i = j + 1
            continue
        else:
            raise AlrError("bad_css")
        i = j
    return (tag, cid, classes, attrs)


def _parse_css_chain(expr):
    """-> (compounds, combinators); combinators[k] joins compound k and k+1."""
    expr = expr.strip()
    if not expr:
        raise AlrError("bad_css")
    toks = expr.split()
    compounds, combinators = [], []
    pending_child = False
    for t in toks:
        if t == ">":
            pending_child = True
            continue
        if compounds:
            combinators.append(">" if pending_child else " ")
        compounds.append(_parse_compound(t))
        pending_child = False
    if not compounds:
        raise AlrError("bad_css")
    return compounds, combinators


def _match_compound(el, comp):
    tag, cid, classes, attrs = comp
    if tag and tag != "*" and (el.get("tag") or "").lower() != tag.lower():
        return False
    ea = el.get("attrs") or {}
    if cid is not None and ea.get("id") != cid:
        return False
    eclasses = (ea.get("class") or "").split()
    for c in classes:
        if c not in eclasses:
            return False
    for name, val in attrs:
        if name not in ea:
            return False
        if val is not None and ea[name] != val:
            return False
    return True


def _match_chain(el, compounds, combinators):
    if not _match_compound(el, compounds[-1]):
        return False
    pm = getattr(_match_chain, "_pm", None)
    cur = el
    for k in range(len(compounds) - 2, -1, -1):
        comb = combinators[k]
        if comb == ">":
            parent = pm.get(id(cur)) if pm else None
            if parent is None or not _match_compound(parent, compounds[k]):
                return False
            cur = parent
        else:
            ok = False
            node = pm.get(id(cur)) if pm else None
            while node is not None:
                if _match_compound(node, compounds[k]):
                    ok = True
                    break
                node = pm.get(id(node))
            if not ok:
                return False
            cur = node
    return True


def css_matches(root, expr):
    compounds, combinators = _parse_css_chain(expr)
    _match_chain._pm = parent_map(root)
    try:
        return [el for el in iter_elements(root) if _match_chain(el, compounds, combinators)]
    finally:
        _match_chain._pm = None


# ---------------------------------------------------------------- XPath subset

_PRED_RE = re.compile(r"\[([^\]]+)\]")


def xpath_matches(root, expr):
    expr = expr.strip()
    if not expr.startswith("//"):
        raise AlrError("bad_xpath")
    rest = expr[2:]
    pm = re.split(r"\[", rest, maxsplit=1)
    tag = pm[0]
    if not tag or (tag != "*" and not re.fullmatch(r"[A-Za-z][\w-]*", tag)):
        raise AlrError("bad_xpath")
    preds = _PRED_RE.findall(rest)
    cands = [
        el
        for el in iter_elements(root)
        if tag == "*" or (el.get("tag") or "").lower() == tag.lower()
    ]
    for p in preds:
        p = p.strip()
        if p.isdigit():
            n = int(p)
            cands = cands[n - 1 : n] if 1 <= n <= len(cands) else []
            continue
        m = re.fullmatch(r"@([\w-]+)", p)
        if m:
            cands = [el for el in cands if m.group(1) in (el.get("attrs") or {})]
            continue
        m = re.fullmatch(r"@([\w-]+)='([^']*)'", p)
        if m:
            cands = [
                el
                for el in cands
                if (el.get("attrs") or {}).get(m.group(1)) == m.group(2)
            ]
            continue
        m = re.fullmatch(r"text\(\)='([^']*)'", p)
        if m:
            cands = [el for el in cands if direct_text(el) == m.group(1)]
            continue
        raise AlrError("bad_xpath")
    return cands


# ---------------------------------------------------------------- mutations

def _require_target(dom, m, idx):
    tid = m.get("target_id")
    el = find_by_id(dom, tid) if isinstance(tid, str) and tid else None
    if el is None:
        raise AlrError(f"bad_target_M{idx}")
    return el


def apply_mutation(dom, m, idx):
    op = m.get("op")
    if op not in KNOWN_OPS:
        raise AlrError(f"bad_op_M{idx}")
    _require_target(dom, m, idx)
    el = find_by_id(dom, m.get("target_id"))
    attrs = el.setdefault("attrs", {})
    pm = parent_map(dom)
    if op == "rename_tag":
        tag = m.get("tag")
        if not isinstance(tag, str) or not tag:
            raise AlrError(f"bad_op_M{idx}")
        el["tag"] = tag
    elif op == "set_attr":
        attr, val = m.get("attr"), m.get("value")
        if not isinstance(attr, str) or not isinstance(val, str):
            raise AlrError(f"bad_op_M{idx}")
        attrs[attr] = val
    elif op == "add_attr":
        attr, val = m.get("attr"), m.get("value")
        if not isinstance(attr, str) or not isinstance(val, str):
            raise AlrError(f"bad_op_M{idx}")
        attrs[attr] = val
    elif op == "remove_attr":
        attr = m.get("attr")
        if not isinstance(attr, str):
            raise AlrError(f"bad_op_M{idx}")
        attrs.pop(attr, None)
    elif op == "set_text":
        text = m.get("text")
        if not isinstance(text, str):
            raise AlrError(f"bad_op_M{idx}")
        el["text"] = text
    elif op == "reorder_children":
        ch = el.get("children") or []
        el["children"] = list(reversed(ch))
    elif op == "wrap":
        parent = pm.get(id(el))
        if parent is None:
            raise AlrError(f"bad_target_M{idx}")
        ch = parent.get("children")
        i = ch.index(el)
        wrapper = {"tag": "div", "attrs": {}, "children": [el]}
        ch[i] = wrapper
    elif op == "dup_sibling":
        parent = pm.get(id(el))
        if parent is None:
            raise AlrError(f"bad_target_M{idx}")
        clone = copy.deepcopy(el)
        old_id = (clone.get("attrs") or {}).get("id") or "anon"
        clone.setdefault("attrs", {})["id"] = f"{old_id}-clone"
        ch = parent.get("children") or []
        ch.insert(ch.index(el) + 1, clone)
        parent["children"] = ch
    return dom


# ---------------------------------------------------------------- resolution

def resolve(locator, dom):
    kind = locator["kind"]
    if kind == "css":
        return css_matches(dom, locator["expr"])
    if kind == "xpath":
        return xpath_matches(dom, locator["expr"])
    role = locator.get("role")
    if not role:
        raise AlrError("bad_aria")
    name = locator.get("name")
    out = []
    for el in iter_elements(dom):
        if computed_role(el) != role:
            continue
        if name is not None and accessible_name(el) != name:
            continue
        out.append(el)
    return out


def verdict_of(n):
    if n == 1:
        return "survived"
    if n == 0:
        return "broken"
    return "ambiguous"


VERDICT_MARK = {"survived": "Y", "broken": "X", "ambiguous": "A"}


# ---------------------------------------------------------------- validation

def validate(doc):
    if not isinstance(doc, dict):
        raise AlrError("bad_schema")
    for k in ("title", "dom", "locators", "mutations"):
        if k not in doc:
            raise AlrError("bad_schema")
    if not isinstance(doc["title"], str):
        raise AlrError("bad_schema")
    dom = doc["dom"]
    if not isinstance(dom, dict) or "tag" not in dom:
        raise AlrError("bad_schema")
    locators, mutations = doc["locators"], doc["mutations"]
    if not isinstance(locators, list) or not locators:
        raise AlrError("no_locators")
    if not isinstance(mutations, list) or not mutations:
        raise AlrError("no_mutations")
    seen = set()
    for loc in locators:
        if not isinstance(loc, dict) or loc.get("kind") not in KIND_ORDER:
            raise AlrError("bad_kind")
        lid = loc.get("id")
        if not isinstance(lid, str) or not lid:
            raise AlrError("bad_schema")
        if lid in seen:
            raise AlrError("dup_locator_name")
        seen.add(lid)
        if loc["kind"] in ("css", "xpath"):
            expr = loc.get("expr")
            if not isinstance(expr, str) or not expr.strip():
                raise AlrError("bad_schema")
            if loc["kind"] == "css":
                _parse_css_chain(expr)
            else:
                xpath_matches(dom, expr)
        else:
            if not isinstance(loc.get("role"), str) or not loc.get("role"):
                raise AlrError("bad_aria")
            nm = loc.get("name")
            if nm is not None and not isinstance(nm, str):
                raise AlrError("bad_aria")
    for i, m in enumerate(mutations, 1):
        if not isinstance(m, dict) or m.get("op") not in KNOWN_OPS:
            raise AlrError(f"bad_op_M{i}")
        target = _require_target(dom, m, i)
        if m.get("op") in ("wrap", "dup_sibling") and target is dom:
            raise AlrError(f"bad_target_M{i}")
        lab = m.get("label")
        if lab is not None and not isinstance(lab, str):
            raise AlrError(f"bad_schema")
    return doc


def default_label(m, idx):
    lab = m.get("label")
    if isinstance(lab, str) and lab.strip():
        return lab.strip()
    tgt = m.get("target_id") or "-"
    return f"M{idx} {m.get('op')} {tgt}"


# ---------------------------------------------------------------- scoring

def score(doc):
    dom = doc["dom"]
    locators = doc["locators"]
    mutations = doc["mutations"]
    n_elem = sum(1 for _ in iter_elements(dom))
    per_loc = []
    for loc in locators:
        cells = []
        for i, m in enumerate(mutations, 1):
            dom_m = apply_mutation(copy.deepcopy(dom), m, i)
            cells.append(verdict_of(len(resolve(loc, dom_m))))
        survived = cells.count("survived")
        pairs = len(cells)
        first = next(
            (f"M{i}" for i, v in enumerate(cells, 1) if v != "survived"), None
        )
        per_loc.append(
            {
                "name": loc["id"],
                "kind": loc["kind"],
                "expr": loc.get("expr") or f"{loc.get('role')}+{loc.get('name')}",
                "cells": cells,
                "survived": survived,
                "pairs": pairs,
                "rate": round(100.0 * survived / pairs, 1) if pairs else 0.0,
                "first_broken": first,
            }
        )
    per_mut = []
    for i, m in enumerate(mutations, 1):
        dom_m = apply_mutation(copy.deepcopy(dom), m, i)
        broken = ambiguous = 0
        for loc in locators:
            v = verdict_of(len(resolve(loc, dom_m)))
            if v == "broken":
                broken += 1
            elif v == "ambiguous":
                ambiguous += 1
        per_mut.append(
            {
                "id": f"M{i}",
                "label": default_label(m, i),
                "op": m["op"],
                "broken": broken,
                "ambiguous": ambiguous,
                "survived": len(locators) - broken - ambiguous,
            }
        )
    kinds = []
    for kind in KIND_ORDER:
        rows = [r for r in per_loc if r["kind"] == kind]
        pairs = sum(r["pairs"] for r in rows)
        survived = sum(r["survived"] for r in rows)
        kinds.append(
            {
                "kind": kind,
                "locators": len(rows),
                "pairs": pairs,
                "survived": survived,
                "rate": round(100.0 * survived / pairs, 1) if pairs else 0.0,
            }
        )
    ranked = sorted(
        [k for k in kinds if k["pairs"]],
        key=lambda k: (-k["rate"], KIND_ORDER.index(k["kind"])),
    )
    for rank, k in enumerate(ranked, 1):
        k["rank"] = rank
    for k in kinds:
        k.setdefault("rank", None)
    worst = max(
        (m for m in per_mut if m["broken"] + m["ambiguous"]),
        key=lambda m: (m["broken"] + m["ambiguous"], -int(m["id"][1:])),
        default=None,
    )
    return {
        "schema": SCHEMA,
        "title": doc["title"],
        "census": {
            "elements": n_elem,
            "locators": {
                kind: sum(1 for r in per_loc if r["kind"] == kind) for kind in KIND_ORDER
            },
            "locators_total": len(per_loc),
            "mutations": len(per_mut),
        },
        "locators": per_loc,
        "mutations": per_mut,
        "kinds": kinds,
        "winner": ranked[0] if ranked else None,
        "most_destructive": worst,
        "findings": findings(per_loc, kinds, ranked, worst, per_mut),
    }


def findings(per_loc, kinds, ranked, worst, per_mut):
    out = []
    if ranked:
        win = ranked[0]
        rest = ", ".join(f"{k['kind']} {k['rate']}%" for k in ranked[1:]) or "(none)"
        out.append(
            f"Pooled survival winner: {win['kind']} ({win['rate']}%) over {rest}."
        )
    always = [r["name"] for r in per_loc if r["pairs"] and r["survived"] == r["pairs"]]
    never = [r["name"] for r in per_loc if r["pairs"] and r["survived"] == 0]
    if always:
        out.append(f"Always survives ({per_loc[0]['pairs']}/{per_loc[0]['pairs']}): {', '.join(always)}.")
    out.append(f"Never survives: {', '.join(never) if never else 'none'}.")
    if worst:
        out.append(
            f"Most destructive mutation: {worst['id']} {worst['label']} — "
            f"{worst['broken'] + worst['ambiguous']} non-survivals "
            f"({worst['broken']} broken, {worst['ambiguous']} ambiguous)."
        )
    return out


# ---------------------------------------------------------------- markdown

def _esc(s):
    return str(s).replace("|", "\\|").replace("\n", " ")


def render_md(env):
    L = []
    c = env["census"]
    L.append(f"# A11y Locator Resilience — {env['title']}")
    L.append("")
    L.append(
        f"- elements: {c['elements']} · locators: {c['locators_total']} "
        f"(css {c['locators']['css']}, xpath {c['locators']['xpath']}, "
        f"aria {c['locators']['aria']}) · mutations: {c['mutations']}"
    )
    if env["winner"]:
        w = env["winner"]
        L.append(f"- pooled survival winner: **{w['kind']} {w['rate']}%**")
    L.append("- marks: Y = survived (exactly 1 match) · X = broken (0) · "
             "A = ambiguous (2+); symbol is never the sole carrier (survived column repeats it).")
    L.append("")
    n_mut = c["mutations"]
    L.append("## Locator x mutation matrix")
    L.append("")
    L.append("| locator | kind | " + " | ".join(f"M{i}" for i in range(1, n_mut + 1))
             + " | survived |")
    L.append("|---" * (n_mut + 3) + "|")
    for r in env["locators"]:
        L.append(
            f"| {_esc(r['name'])} | {r['kind']} | "
            + " | ".join(VERDICT_MARK[v] for v in r["cells"])
            + f" | {r['survived']}/{r['pairs']} |"
        )
    L.append("")
    L.append("## Per-locator survival")
    L.append("")
    L.append("| locator | kind | expr | survived | rate % | first broken |")
    L.append("|---|---|---|---|---|---|")
    for r in env["locators"]:
        L.append(
            f"| {_esc(r['name'])} | {r['kind']} | {_esc(r['expr'])} | "
            f"{r['survived']}/{r['pairs']} | {r['rate']} | "
            f"{r['first_broken'] or 'none'} |"
        )
    L.append("")
    L.append("## Pooled survival by kind")
    L.append("")
    L.append("| kind | locators | pairs | survived | rate % | rank |")
    L.append("|---|---|---|---|---|---|")
    for k in env["kinds"]:
        L.append(
            f"| {k['kind']} | {k['locators']} | {k['pairs']} | {k['survived']} | "
            f"{k['rate']} | {k['rank'] if k['rank'] else '-'} |"
        )
    L.append("")
    L.append("## Per-mutation breakage")
    L.append("")
    L.append("| mutation | label | op | broken | ambiguous | survived |")
    L.append("|---|---|---|---|---|---|")
    for m in env["mutations"]:
        L.append(
            f"| {m['id']} | {_esc(m['label'])} | {m['op']} | {m['broken']} | "
            f"{m['ambiguous']} | {m['survived']} |"
        )
    L.append("")
    L.append("## Findings")
    L.append("")
    for f in env["findings"]:
        L.append(f"- {_esc(f)}")
    L.append("")
    return "\n".join(L)


# ---------------------------------------------------------------- CLI

def run(doc):
    validate(doc)
    env = score(doc)
    md = render_md(env)
    env["markdown_sha256"] = hashlib.sha256(md.encode("utf-8")).hexdigest()
    return env, md


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSON input document")
    ap.add_argument("--out", help="write the Markdown report to this path")
    ap.add_argument("--json", action="store_true", help="print JSON envelope to stdout")
    ap.add_argument("--quiet", action="store_true", help="suppress stdout report")
    args = ap.parse_args(argv)
    try:
        with open(args.input, encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"alr: bad_input ({exc})", file=sys.stderr)
        return 3
    try:
        env, md = run(doc)
    except AlrError as exc:
        print(f"alr: {exc.code}", file=sys.stderr)
        return 3
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(md)
    if args.json:
        print(json.dumps(env, indent=1, sort_keys=True))
    elif not args.quiet:
        print(md, end="")
    if args.out and not args.quiet:
        print(f"alr: wrote {args.out} (sha256 {env['markdown_sha256'][:12]})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
