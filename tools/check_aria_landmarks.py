#!/usr/bin/env python3
"""check_aria_landmarks.py — landmark NAME-RESOLUTION fidelity auditor (W366).

Read-only, stdlib-only, offline, deterministic (no clock/mtime in output;
findings sorted page -> law -> line; JSON with ``sort_keys=True``). Walks every
``*.html`` under ``--root`` RECURSIVELY and judges what the assistive tech
actually ANNOUNCES when ``aria-labelledby`` meets duplicate ``id`` values, when
names come from different sources, and when only ``title`` remains — the
resolution layer that every incumbent landmark gate sits on top of and none of
them models.

WHY THIS TOOL EXISTS (incumbents read before writing, all stay in force)
------------------------------------------------------------------------
The presence/byte axes are already owned, to the token:
  * ``scripts/aria_landmark_audit_cli.py`` (W268) L1-L9: role mapping, the
    body-context rule, required landmarks, L6 unlabelled repeats, L7
    BYTE-IDENTICAL same-role names, L8 labelledby id absent, L9 label-empty.
    Its ``accname()`` resolves ``aria-labelledby`` through ``builder.ids``
    built as a plain ``{id: node}`` dict — a LATER duplicate id OVERWRITES the
    first. The browser (``ElementReferring`` in accname 1.2,
    ``getElementById``) resolves to the FIRST element in tree order. W268
    therefore judges a name that no screen reader ever speaks, and never
    notices the ambiguity at all.
  * ``scripts/check_landmark_roles_unique.py`` (W202) E1: spoken-fold
    collisions for NON-NAV roles whose labels differ in bytes — but its
    ``_name()`` never text-resolves ``aria-labelledby`` (surrogate ``"@ids"``,
    its own header says so), so a ``labelledby``-named region can never be
    compared against an ``aria-label``-named twin. E1 also has no
    ``aria-hidden`` subtree concept (only ``template``/``noscript``): a
    landmark hidden from the a11y tree still groups its role and still
    collides.
  * ``l3-portfolio/scripts/html_landmark_unique_cli.py`` (W145) U1: the
    nav-role spoken collision, cross-page registry; nav only.
  * ``tools/check_landmark_skip.py`` (W361): tag counting; ``l3-portfolio/
    scripts/html_dup_id_audit_cli.py``: duplicate ids generically, never
    joined to landmark naming.

UNOWNED until now (the three resolution-fidelity axes F1-F3 + census A1-A2):
  F1  a labelledby token that resolves to SEVERAL elements — none of the
      landmark gates reads duplicate-id ambiguity AT ALL (W268 last-wins
      silently, W202 never resolves, W145 last-wins via its own map, the dup-id
      lint never joins landmarks).
  F2  the dangerous subcase: first match OUTSIDE the landmark, a same-id twin
      INSIDE it (copy-pasted card headers). Every card announces the FIRST
      card's heading — W268's last-wins dict resolves to the inside twin, so
      even its report is the wrong element's text; L7 then compares phantom
      names.
  F3  same-role landmarks whose RESOLVED names spoken-collide across SOURCES
      (one ``aria-label``, one ``labelledby`` text): byte-differing so W268
      L7 stays silent, surrogate-vs-string so W202 E1 stays silent, non-nav so
      W145 U1 stays silent.

SFW: not re-judged here — W202 owns the banned-token gate; this CLI reports
law/count text only (no raw label echo beyond quoted names, same disclosure
W268 uses for its detail strings).

Sources (live-verified 2026-12-26):
  * accname 1.2 https://www.w3.org/TR/accname-1.2/ — aria-labelledby wins;
    references concatenated IN ATTRIBUTE ORDER; each id resolves to the first
    element (getElementById semantics); accessible name falls through to
    aria-label, then to title only as last resort.
  * APG names-and-descriptions
    https://www.w3.org/WAI/ARIA/apg/practices/names-and-descriptions/
    — idrefs must be unique; duplicate ids make the reference ambiguous.
  * Accessibility Insights duplicate-id-aria
    https://accessibilityinsights.io/info-examples/web/needs-review/duplicate-id-aria/
    and Evinced https://knowledge.evinced.com/web/web-validations/duplicate-id-aria
    — the canonical wrong-label-announced failure mode.
  * Accessibility Checker engine note
    https://www.accessibilitychecker.org/platform/engine/ace-aria-unique-id
    — "ARIA references always resolve to the first occurrence".
  * APG landmark-regions https://www.w3.org/WAI/ARIA/apg/patterns/landmarks-regions/
    — unique label per repeated landmark.

Laws (schema ``l3-portfolio/aria-landmark-resolution/v1``); rc 1:
  F1 labelledby_id_ambiguous   a landmark's labelledby token matches >= 2
                               elements (no F2 subcase).
  F2 labelledby_external_override  token's first match is OUTSIDE the landmark
                               subtree while a same-id element sits INSIDE it.
  F3 spoken_collapse_cross_source  same-role same-page pair, one name from
                               aria-label the other fully labelledby-resolved,
                               folded-equal but byte-different (nav pairs and
                               byte-equal pairs are censused, not judged —
                               W145/W268 own them).

Advisories (rc-neutral unless --strict-advisories):
  A1 title_only_landmark_name  the name survives ONLY via the title attribute
                               (incumbents compute "" -> repeats falsely fire
                               L6 "no accessible name"; the title strings are
                               never uniqueness-compared anywhere).
  A2 labelledby_order_mismatch  multi-token labelledby whose attribute order
                               differs from document order of the targets —
                               accname concatenates in attribute order, so the
                               announcement can contradict visual order.

Scoping: ``template``/``noscript`` subtrees exempt (W200/W202 convention);
``aria-hidden="true"`` or ``hidden`` subtrees removed from laws (not in the
a11y tree; W268 A7 owns flagging them) but censused. Duplicate attributes:
first wins. Whitespace-only aria-label counts as unnamed. A labelledby token
resolves only if its first element yields non-empty text; otherwise the chain
falls through to aria-label then title (documented deviation toward
"reference must yield a name", matching what users hear). ``site/page.html``
is NEVER READ (hard-excluded at walk time; owner directive).

Input law: ``--root`` missing/not a directory -> rc 2 with stderr.
exit codes: 0 clean · 1 findings (or advisories with --strict-advisories) · 2
input law.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/aria-landmark-resolution/v1"
WAVE = 366
EXCLUDED_NAME = "page.html"
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr"}
EXEMPT_PARENTS = {"template", "noscript"}
UNCONDITIONAL = {"nav": "navigation", "main": "main", "search": "search"}
CONTEXT_ROLES = {"header": "banner", "footer": "contentinfo",
                 "aside": "complementary"}
SECTIONING = {"article", "aside", "main", "nav", "section"}
LANDMARK_ROLES = {"navigation", "main", "banner", "contentinfo",
                  "complementary", "search", "form", "region"}
_NONALNUM = re.compile(r"[^a-z0-9]+")


def fold(name: str) -> str:
    """AT-spoken form: lower, non-alphanumeric runs -> single space, strip."""
    return _NONALNUM.sub(" ", name.lower()).strip()


class Node:
    __slots__ = ("tag", "attrs", "line", "parent", "children", "order",
                 "desc", "text", "exempt", "hidden")

    def __init__(self, tag: str, attrs: Dict[str, str], line: int,
                 parent: Optional["Node"]) -> None:
        self.tag = tag
        self.attrs = attrs
        self.line = line
        self.parent = parent
        self.children: List["Node"] = []
        self.order = 0
        self.desc: List["Node"] = []
        self.text: List[str] = []
        self.exempt = parent.exempt if parent else False
        ph = parent.hidden if parent else False
        hv = attrs.get("aria-hidden", "") == "true" or "hidden" in attrs
        self.hidden = ph or hv


class Builder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("#document", {}, 0, None)
        self.nodes: List[Node] = [self.root]
        self.ids: Dict[str, List[Node]] = {}
        self._stack: List[Node] = [self.root]
        self._exempt_depth = 0

    def _mk(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> Node:
        d: Dict[str, str] = {}
        for k, v in attrs:
            k = k.lower()
            if k not in d:  # duplicate attribute: first wins
                d[k] = (v if v is not None else "")
        line = self.getpos()[0]
        parent = self._stack[-1]
        n = Node(tag, d, line, parent)
        n.exempt = parent.exempt or tag in EXEMPT_PARENTS
        n.order = len(self.nodes)
        self.nodes.append(n)
        parent.children.append(n)
        ident = d.get("id", "").strip()
        if ident and not n.exempt:
            self.ids.setdefault(ident, []).append(n)
        return n

    def handle_starttag(self, tag, attrs):  # type: ignore[no-untyped-def]
        tag = tag.lower()
        n = self._mk(tag, attrs)
        if tag not in VOID:
            self._stack.append(n)
            if tag in EXEMPT_PARENTS:
                self._exempt_depth += 1

    def handle_startendtag(self, tag, attrs):  # type: ignore[no-untyped-def]
        self._mk(tag.lower(), attrs)

    def handle_endtag(self, tag):  # type: ignore[no-untyped-def]
        tag = tag.lower()
        if tag in EXEMPT_PARENTS and self._exempt_depth:
            self._exempt_depth -= 1
        for i in range(len(self._stack) - 1, 0, -1):
            if self._stack[i].tag == tag:
                del self._stack[i:]
                break

    def handle_data(self, data):  # type: ignore[no-untyped-def]
        if data.strip():
            self._stack[-1].text.append(data)

    def finish(self) -> None:
        def sub(n: Node) -> List[Node]:
            out: List[Node] = []
            for c in n.children:
                out.append(c)
                out.extend(sub(c))
            n.desc = out
            return out
        sub(self.root)

    def text_of(self, n: Node) -> str:
        bits: List[str] = []
        for x in [n] + n.desc:
            bits.extend(x.text)
        return " ".join(" ".join(bits).split())


def role_of(n: Node, doc_text) -> Tuple[str, str]:
    """(landmark role, note) under HTML-AAM; '' role = not a landmark."""
    exp = (n.attrs.get("role") or "").strip().lower().split()
    if exp:
        first = exp[0]
        return (first, "explicit") if first in LANDMARK_ROLES else ("", "")
    if n.tag in UNCONDITIONAL:
        return UNCONDITIONAL[n.tag], "implicit"
    if n.tag in CONTEXT_ROLES:
        p = n.parent
        while p is not None and p.tag != "#document":
            if p.tag in SECTIONING:
                return "", "nested"
            p = p.parent
        return CONTEXT_ROLES[n.tag], "implicit"
    if n.tag in ("section", "form"):
        return ("region" if n.tag == "section" else "form", "implicit") \
            if doc_text(n) else ("", "unnamed")
    return "", ""


def resolve_name(b: Builder, n: Node) -> Tuple[str, str, List[Tuple[str, int]]]:
    """(name, source, ambiguous_tokens) with first-in-document-order refs.
    source in {labelledby, aria-label, title, ''}."""
    ambiguous: List[Tuple[str, int]] = []
    refs = (n.attrs.get("aria-labelledby") or "").strip()
    if refs:
        bits: List[str] = []
        for tok in refs.split():
            matches = b.ids.get(tok, [])
            elig = [m for m in matches if not m.exempt and not m.hidden]
            if len(elig) > 1:
                ambiguous.append((tok, len(elig)))
            if not elig:
                continue
            t = b.text_of(elig[0])
            if t:
                bits.append(t)
        if bits:
            return " ".join(bits), "labelledby", ambiguous
    lab = (n.attrs.get("aria-label") or "").strip()
    if lab:
        return " ".join(lab.split()), "aria-label", ambiguous
    ttl = (n.attrs.get("title") or "").strip()
    if ttl:
        return " ".join(ttl.split()), "title", ambiguous
    return "", "", ambiguous


def audit_page(b: Builder, rel: str) -> Tuple[List[dict], List[dict], dict]:
    findings: List[dict] = []
    advisories: List[dict] = []
    landmarks: List[dict] = []
    hidden_c = exempt_c = 0
    for n in b.nodes[1:]:
        if n.exempt:
            if role_of(n, lambda x: resolve_name(b, x)[0])[0]:
                exempt_c += 1
            continue
        role, _note = role_of(n, lambda x: resolve_name(b, x)[0])
        if not role:
            continue
        if n.hidden:
            hidden_c += 1
            continue
        name, source, ambiguous = resolve_name(b, n)
        landmarks.append({"node": n, "role": role, "name": name,
                          "source": source, "ambiguous": ambiguous})
    census = {
        "landmarks": len(landmarks),
        "hidden_excluded": hidden_c,
        "exempt_excluded": exempt_c,
        "named_labelledby": sum(1 for lm in landmarks
                                if lm["source"] == "labelledby"),
        "named_aria_label": sum(1 for lm in landmarks
                                if lm["source"] == "aria-label"),
        "named_title_only": sum(1 for lm in landmarks
                                if lm["source"] == "title"),
        "unnamed": sum(1 for lm in landmarks if not lm["name"]),
        "ambiguous_tokens": 0,
        "byte_equal_pairs_to_w268": 0,
        "nav_pairs_to_w145": 0,
    }
    seen_tokens = set()
    for lm in landmarks:
        n = lm["node"]
        for tok, cnt in lm["ambiguous"]:
            key = (n.line, tok)
            if key in seen_tokens:
                continue
            seen_tokens.add(key)
            census["ambiguous_tokens"] += 1
            elig = [m for m in b.ids.get(tok, [])
                    if not m.exempt and not m.hidden]
            inside = [m for m in elig if m is n or m in n.desc]
            if inside and elig[0] not in inside:
                findings.append({
                    "fixture": rel, "line": n.line, "kind":
                    "labelledby_external_override", "token": tok,
                    "detail": "aria-labelledby '%s' on this %s landmark: the "
                              "FIRST element with id='%s' is at line %d OUTSIDE "
                              "this landmark, while this subtree holds its "
                              "same-id twin at line %d — the AT announces the "
                              "external element's text (getElementById = first "
                              "in tree order), the inner label is unreachable "
                              "(copy-paste card signature)"
                              % (tok, lm["role"], tok, elig[0].line,
                                 inside[0].line),
                })
            else:
                where = "inside" if inside else "outside"
                findings.append({
                    "fixture": rel, "line": n.line,
                    "kind": "labelledby_id_ambiguous", "token": tok,
                    "detail": "aria-labelledby '%s' resolves to %d elements "
                              "(first at line %d, %s this landmark) — per "
                              "accname 1.2 only the FIRST is announced; the "
                              "duplicate id makes the name an accident of "
                              "source order" % (tok, cnt, elig[0].line,
                                                where),
                })
        if lm["source"] == "title":
            advisories.append({
                "fixture": rel, "line": n.line,
                "kind": "title_only_landmark_name",
                "detail": "%s landmark named only via title='%s' — accname "
                          "computes it, but W268 L7 / W202 E1 compute '' for "
                          "this landmark: repeats misfire L6 and title strings "
                          "are never compared for uniqueness" % (lm["role"],
                                                                 lm["name"]),
            })
        refs = (n.attrs.get("aria-labelledby") or "").strip().split()
        if len(refs) > 1:
            doc_order = sorted(
                (r for r in refs if b.ids.get(r)),
                key=lambda r: b.ids[r][0].order)
            if [r for r in refs if r in doc_order] != doc_order:
                advisories.append({
                    "fixture": rel, "line": n.line,
                    "kind": "labelledby_order_mismatch",
                    "detail": "aria-labelledby lists %d resolvable targets in "
                              "an order different from document order (%s vs "
                              "%s) — accname concatenates in ATTRIBUTE order, "
                              "so the announcement contradicts the visual "
                              "reading order" % (len(doc_order),
                                                 " ".join(refs),
                                                 " ".join(doc_order)),
                })
    by_role: Dict[str, List[dict]] = {}
    for lm in landmarks:
        if lm["name"]:
            by_role.setdefault(lm["role"], []).append(lm)
    for role, inst in sorted(by_role.items()):
        for i in range(len(inst)):
            for j in range(i + 1, len(inst)):
                a, bb = inst[i], inst[j]
                if a["name"] == bb["name"]:
                    census["byte_equal_pairs_to_w268"] += 1
                    continue
                if fold(a["name"]) != fold(bb["name"]):
                    continue
                if role == "navigation":
                    census["nav_pairs_to_w145"] += 1
                    continue
                if {a["source"], bb["source"]} == {"labelledby",
                                                   "aria-label"}:
                    findings.append({
                        "fixture": rel, "line": bb["node"].line,
                        "kind": "spoken_collapse_cross_source",
                        "detail": "two %s landmarks announced identically "
                                  "(lines %d and %d, source aria-label vs "
                                  "aria-labelledby-resolved text): W268 L7 "
                                  "needs byte-equality, W202 E1 sees a '@ids' "
                                  "surrogate, W145 U1 is nav-only — this pair "
                                  "is invisible to all three while the user "
                                  "hears one phrase twice" % (role,
                                                              a["node"].line,
                                                              bb["node"].line),
                    })
                else:
                    census["same_source_fold_pairs"] = \
                        census.get("same_source_fold_pairs", 0) + 1
    census["same_source_fold_pairs"] = census.get("same_source_fold_pairs", 0)
    return findings, advisories, census


def walk_html(root: Path) -> List[Path]:
    out = []
    for p in sorted(root.rglob("*.html")):
        if p.name == EXCLUDED_NAME:
            continue  # owner directive: never read
        out.append(p)
    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="aria landmark name-resolution fidelity auditor (W366)")
    ap.add_argument("--root", default="site")
    ap.add_argument("--json-out")
    ap.add_argument("--strict-advisories", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print("error: --root %r is not a directory" % str(root),
              file=sys.stderr)
        return 2
    all_f: List[dict] = []
    all_a: List[dict] = []
    tot = {k: 0 for k in ("fixtures", "landmarks", "hidden_excluded",
                          "exempt_excluded", "named_labelledby",
                          "named_aria_label", "named_title_only", "unnamed",
                          "ambiguous_tokens", "byte_equal_pairs_to_w268",
                          "nav_pairs_to_w145", "same_source_fold_pairs")}
    law_counts: Dict[str, int] = {}
    for path in walk_html(root):
        rel = path.relative_to(root).as_posix()
        b = Builder()
        try:
            b.feed(path.read_text(encoding="utf-8", errors="replace"))
        except OSError as exc:
            print("error: cannot read %s: %s" % (rel, exc),
                  file=sys.stderr)
            return 2
        b.finish()
        f, a, census = audit_page(b, rel)
        tot["fixtures"] += 1
        for k in census:
            tot[k] = tot.get(k, 0) + census[k]
        all_f.extend(f)
        all_a.extend(a)
    all_f.sort(key=lambda d: (d["fixture"], d["kind"], d["line"]))
    all_a.sort(key=lambda d: (d["fixture"], d["kind"], d["line"]))
    for d in all_f:
        law_counts[d["kind"]] = law_counts.get(d["kind"], 0) + 1
    report = {
        "schema": SCHEMA, "wave": WAVE, "root": str(root),
        "census": tot, "law_counts": law_counts,
        "advisory_counts": {
            k: sum(1 for x in all_a if x["kind"] == k)
            for k in sorted({d["kind"] for d in all_a})
        },
        "findings": all_f, "advisories": all_a,
        "verdict": "FINDINGS" if all_f else
                   ("ADVISORIES" if all_a else "CLEAN"),
    }
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8")
    print("# ARIA landmark name-resolution check (W366)\n")
    print("Schema: `%s` — resolution-fidelity layer over W268 L1-L9 / "
          "W202 E1 / W145 U1 (all still in force; nothing re-judged).\n"
          % SCHEMA)
    print("- fixtures parsed: **%d**" % tot["fixtures"])
    print("- landmarks in a11y tree: **%d** | hidden-excluded: %d | "
          "exempt-excluded: %d" % (tot["landmarks"], tot["hidden_excluded"],
                                   tot["exempt_excluded"]))
    print("- named: labelledby %d / aria-label %d / title-only %d | unnamed "
          "%d" % (tot["named_labelledby"], tot["named_aria_label"],
                  tot["named_title_only"], tot["unnamed"]))
    print("- ambiguous labelledby tokens: **%d** | byte-equal pairs left to "
          "W268 L7: %d | nav pairs left to W145 U1: %d"
          % (tot["ambiguous_tokens"], tot["byte_equal_pairs_to_w268"],
             tot["nav_pairs_to_w145"]))
    print("- findings: **%d** | advisories: %d" % (len(all_f), len(all_a)))
    print("- verdict: **%s**\n" % report["verdict"])
    if all_f:
        print("## Findings\n")
        print("| fixture | line | kind | detail |\n|---|---|---|---|")
        for d in all_f:
            print("| %s | %d | `%s` | %s |" % (d["fixture"], d["line"],
                                               d["kind"], d["detail"]))
        print()
    if all_a:
        print("## Advisories (rc-neutral unless --strict-advisories)\n")
        for d in all_a[:40]:
            print("- %s:%d %s — %s" % (d["fixture"], d["line"], d["kind"],
                                        d["detail"]))
        if len(all_a) > 40:
            print("- … %d more (full list in --json-out)" % (len(all_a) - 40))
        print()
    rc = 1 if all_f or (args.strict_advisories and all_a) else 0
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
