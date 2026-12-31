#!/usr/bin/env python3
"""check_landmark_roles_unique.py — landmark label uniqueness audit (W202).

Read-only, stdlib-only, offline, deterministic (no clock, no mtime in output;
findings sorted by page -> law -> line; JSON emitted with ``sort_keys=True``).
Walks every ``*.html`` under ``--root`` RECURSIVELY, computes each landmark
ROLE + ACCESSIBLE NAME the way HTML-AAM does (implicit tags with context
scoping, explicit role overrides, aria-label / aria-labelledby naming), and
judges the WAI-ARIA Authoring Practices rule: "If a specific landmark role is
used more than once on a page, provide each instance of that landmark with a
unique label."

WHY THIS TOOL EXISTS (incumbents read before writing, all stay in force).
The literal axis — MULTIPLE landmarks of the SAME ROLE on one page carrying
labels AT USERS cannot tell apart — is only half owned today, and W202 ships
exactly the unowned half:
  * ``scripts/aria_landmark_audit_cli.py`` (W268, inner) owns per-page
    duplicate landmarks whose labels are BYTE-IDENTICAL (L7
    landmark_label_duplicate, ``seen.get(name)``, any role) and unnamed
    repeats (L6 duplicate_unlabelled). It never normalizes case, whitespace
    or punctuation, so ``aria-label="Contact forms"`` next to
    ``aria-label="contact  FORMS"`` passes L7 untouched.
  * ``l3-portfolio/scripts/html_landmark_unique_cli.py`` (W145, parent) owns
    the spoken-normalization collision (U1) but NAV-ONLY, and its own header
    defers everything else: "repeat labels ... belong to W268 L7 / U1".
  * The gap nobody covers: NON-NAV roles — region (named ``<section>`` or
    ``role="region"``), complementary, form, search, main, banner,
    contentinfo — with labels that differ in bytes (so W268 L7 stays silent)
    yet COLLIDE once an AT speaks them (so they are the same announcement to
    a screen-reader user). On this corpus 96 of 140 site pages put
    ``aria-label`` on ``<section>`` elements, i.e. dozens of regions per page
    whose uniqueness has never been checked at all.
  * Second unowned axis: a label that merely RESTATES the role
    (``<nav aria-label="Navigation">``, ``<aside aria-label="Sidebar">``)
    adds zero distinguishability even when it is unique — the AT already
    announces the role. Sources: APG landmark-regions (unique label =
    purpose, not role name), IBM equal-access ``aria_search_label_unique``
    ("uniquely describes the purpose"), MDN ``region`` role ("author should
    provide a label that describes the purpose of the contents").
  * Third unowned axis: an ``aria-labelledby`` that points at no element in
    the document — the name silently degrades, so any "unique label" the
    author believes they typed does not exist at runtime. W268 only looks at
    the LABEL STRING; W145 does not resolve references either.

Census-only (NEVER re-judged here, W163 discipline): byte-identical same-role
repeat pairs are counted (``exact_byte_duplicate_pairs``) and reported as
belonging to W268 L7; nav-role spoken collisions that differ in bytes are
counted (``nav_u1_shadow_pairs``) and reported as belonging to W145 U1.
W202 judges the REMAINDER: non-nav roles, byte-differing, spoken-identical.

Sources (live-verified 2026-12-26 via search_hub/web_search):
  * WAI-ARIA Authoring Practices, Landmarks Regions
    https://www.w3.org/WAI/ARIA/apg/patterns/landmarks-regions/ — unique
    label per repeated role instance (rare identical-content exception).
  * axe-core landmark-unique — duplicate accessible names WITHIN a role are
    the violation; uniqueness is per (role, name) combination.
    https://github.com/dequelabs/axe-core/blob/develop/doc/check-rules.md
  * MDN <search> https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/search
    — the <search> element IS a search landmark and removes the need for
    role="search" (added 2023; older landmark tooling misses it — this tool
    counts both spellings as one role).
  * MDN role=region — "author should provide a label that describes the
    purpose of the contents" (an unnamed <section> is NOT a region; it stays
    generic, per HTML-AAM).
  * HTML-AAM / WHATWG: form -> role=form ONLY when it has an accessible
    name; header/footer/aside are banner/contentinfo/complementary ONLY when
    NOT nested inside article/aside/main/nav/section.

Laws (schema ``l3-portfolio/landmark-roles-unique/v1``):

Errors (rc 1):

 E1 spoken_label_collision   two or more landmarks of the SAME role on one
      page whose accessible names differ in bytes but normalize to the SAME
      spoken form (case, whitespace and punctuation folded:
      ``re.sub("[^a-z0-9]+", " ", lower)``) — the AT announces both with the
      identical phrase, so a landmark list cannot distinguish them. Excludes
      nav-role pairs (owned by W145 U1; censused, not judged) and
      byte-identical pairs (owned by W268 L7; censused, not judged).

Advisories (rc-neutral; ``--strict-advisories`` promotes them to rc 1):

 A1 generic_role_restatement   a named landmark whose spoken form consists
      ONLY of tokens that restate the role itself (nav -> navigation/nav/
      menu, region -> section/region/content, complementary -> aside/sidebar/
      complementary, search -> search/find, form -> form/search-form...) —
      the label adds nothing beyond the role announcement; it should state
      the PURPOSE ("Primary navigation" passes; "Navigation" does not).
      Conservative vocabulary; multi-word purpose labels never trip.
 A2 dangling_labelledby   aria-labelledby lists an id that exists nowhere in
      this document — the computed name degrades (to aria-label, title or
      nothing), so whatever uniqueness the author typed is not what an AT
      speaks. Counted per landmark, never silently passed.

Scope model (spec-faithful, offline):
  * ``<template>``/``<noscript>`` contents are EXEMPT from laws and only
    censused (same convention as W200/W201).
  * aria-labelledby is NOT text-resolved (offline, like W268); the landmark
    counts as named via a deterministic surrogate ``@<ids>``, so two
    landmarks referencing DIFFERENT ids can never falsely collide, and
    references to MISSING ids land in A2.
  * duplicate attributes: first occurrence wins (HTML rule); whitespace-only
    aria-label counts as unnamed.
Input law: ``--root`` missing or not a directory -> rc 2 with stderr, no
traceback; ``--top < 1`` -> rc 2. SFW law: page text is scanned with the
lane's single shared token list imported from
``check_srcset_width_audit.BANNED_SFW_TOKENS`` (no fourth copy), matched on
WORD boundaries; a hit exits rc 3 naming only the offending PAGE, never the
matched text. ``site/page.html`` is NEVER READ (hard-excluded at walk time;
owner directive).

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

SCHEMA = "l3-portfolio/landmark-roles-unique/v1"
DEFAULT_ROOT = "site"
EXCLUDED_NAME = "page.html"  # owner directive: never read

# tag -> role implied when NOT nested in a sectioning/content container
CONTEXT_ROLES = {"header": "banner", "footer": "contentinfo",
                 "aside": "complementary"}
UNCONDITIONAL = {"nav": "navigation", "main": "main", "search": "search"}
# elements that demote header/footer/aside to generic when ancestors
SCOPING = frozenset({"article", "aside", "main", "nav", "section"})
# role attr spellings we treat as landmarks (others -> generic wrapper)
EXPLICIT_LANDMARKS = frozenset({
    "navigation", "main", "banner", "contentinfo", "complementary",
    "region", "search", "form"})
_U1_ROLES = frozenset({"navigation"})

GENERIC_VOCAB = {
    "navigation": frozenset({"nav", "navigation", "menu", "navbar",
                             "navigationmenu"}),
    "region": frozenset({"section", "region", "content", "contents"}),
    "complementary": frozenset({"aside", "sidebar", "side", "bar",
                                "complementary"}),
    "search": frozenset({"search", "find", "searchbox"}),
    "form": frozenset({"form", "searchform", "contactform"}),
    "banner": frozenset({"banner", "header", "pageheader"}),
    "contentinfo": frozenset({"contentinfo", "footer", "pagefooter"}),
}
_ALL_ROLES = ("banner", "complementary", "contentinfo", "form", "main",
              "navigation", "region", "search")

_EXEMPT_PARENTS = ("template", "noscript")
_VOID = frozenset({"area", "base", "br", "col", "embed", "hr", "img",
                   "input", "link", "meta", "param", "source", "track",
                   "wbr"})
_WORD_RE = re.compile(r"[a-z]+")
_NONALNUM_RE = re.compile(r"[^a-z0-9]+")
ALL_LAWS = ("E1", "A1", "A2")
_ERROR_LAWS = ("E1",)


# ---------------------------------------------------------------------------
# SFW gate (shared list, word-boundary match, never echoed)
# ---------------------------------------------------------------------------

def sfw_scan(text: str) -> Optional[str]:
    """Whole-word match only (same semantics as the W197/W200/W201 gate);
    returns the token, which callers never print."""
    for tok in _WORD_RE.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


def spoken_form(label: str) -> str:
    """What an AT effectively says: lower-case, every run of non-alnum
    folded to one space (identical rule to W145's U1, reused semantics)."""
    return _NONALNUM_RE.sub(" ", label.lower()).strip()


# ---------------------------------------------------------------------------
# landmark collection
# ---------------------------------------------------------------------------

class LandmarkCollector(HTMLParser):
    """Every rendered landmark: computed role (HTML-AAM implicit tags with
    context scoping + explicit role overrides), accessible-name presence
    (aria-label / surrogate aria-labelledby), line, exemption state, plus
    the document id registry for A2."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.landmarks: List[Dict[str, Any]] = []
        self.ids: set = set()
        self._skip_depth = 0
        self._stack: List[str] = []

    def _in_scoping(self) -> bool:
        return any(t in SCOPING for t in self._stack)

    def handle_starttag(self, tag: str,
                        attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag in _EXEMPT_PARENTS:
            self._skip_depth += 1
            return
        d: Dict[str, str] = {}
        for k, v in attrs:
            k = k.lower()
            if k not in d:                      # duplicate attr: first wins
                d[k] = (v if v is not None else "").strip()
        role = self._compute_role(tag, d.get("role", ""))
        if tag not in _VOID:
            self._stack.append(tag)
        if d.get("id"):
            self.ids.add(d["id"])
        if role is None:
            return
        line, _ = self.getpos()
        name, lby = self._name(d)
        self.landmarks.append({"line": line, "role": role, "tag": tag,
                               "name": name, "lby": lby,
                               "exempt": self._skip_depth > 0})

    def handle_startendtag(self, tag: str,
                           attrs: List[Tuple[str, Optional[str]]]) -> None:
        # self-closed: element opens and closes with no children; no push,
        # so landmark detection still runs against its own attributes
        if tag in _EXEMPT_PARENTS:
            return
        d: Dict[str, str] = {}
        for k, v in attrs:
            k = k.lower()
            if k not in d:
                d[k] = (v if v is not None else "").strip()
        if d.get("id"):
            self.ids.add(d["id"])
        role = self._compute_role(tag, d.get("role", ""))
        if role is None:
            return
        line, _ = self.getpos()
        name, lby = self._name(d)
        self.landmarks.append({"line": line, "role": role, "tag": tag,
                               "name": name, "lby": lby,
                               "exempt": self._skip_depth > 0})

    def handle_endtag(self, tag: str) -> None:
        if tag in _EXEMPT_PARENTS:
            if self._skip_depth:
                self._skip_depth -= 1
            return
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i] == tag:
                del self._stack[i:]
                break

    def _compute_role(self, tag: str, explicit: str) -> Optional[str]:
        """HTML-AAM mapping; returns a landmark role or None (generic)."""
        ex = explicit.strip().lower()
        if ex:
            # explicit role wins; non-landmark roles make the element a
            # generic wrapper for our purposes
            return ex if ex in EXPLICIT_LANDMARKS else None
        if tag in UNCONDITIONAL:
            return UNCONDITIONAL[tag]
        if tag in CONTEXT_ROLES:
            return None if self._in_scoping() else CONTEXT_ROLES[tag]
        if tag == "section":
            # region only when named (checked via _name caller convention:
            # unnamed section is generic and never groups)
            return "section-named"
        if tag == "form":
            return "form"
        return None

    @staticmethod
    def _name(d: Dict[str, str]) -> Tuple[str, List[str]]:
        """(accessible-name surrogate, aria-labelledby id list).
        aria-label wins the byte string; labelledby is not text-resolved
        offline (W268 convention) but does make the landmark named."""
        label = d.get("aria-label", "").strip()
        lby = [t for t in d.get("aria-labelledby", "").split() if t]
        if label and lby:
            return label, lby
        if label:
            return label, []
        if lby:
            return "@" + " ".join(lby), lby
        return "", []


def _finalize_roles(parser: LandmarkCollector) -> None:
    """Unnamed <section> is generic (HTML-AAM): drop section-named entries
    that carry no name; named ones become region."""
    kept: List[Dict[str, Any]] = []
    for lm in parser.landmarks:
        if lm["role"] == "section-named":
            if not lm["name"]:
                kept.append({**lm, "role": None})   # census as generic
                continue
            lm = {**lm, "role": "region"}
        if lm["role"] == "form" and not lm["name"]:
            lm = {**lm, "role": None}               # unnamed form: generic
        kept.append(lm)
    parser.landmarks = kept


# ---------------------------------------------------------------------------
# per-page judgement
# ---------------------------------------------------------------------------

def judge_page(html_text: str) -> Dict[str, Any]:
    parser = LandmarkCollector()
    parser.feed(html_text)
    parser.close()
    _finalize_roles(parser)
    all_lm = parser.landmarks
    live = [l for l in all_lm if l["role"] and not l["exempt"]]
    generic_censused = sum(1 for l in all_lm if l["role"] is None)
    findings: List[Dict[str, Any]] = []

    by_role: Dict[str, List[Dict[str, Any]]] = {}
    for lm in live:
        by_role.setdefault(lm["role"], []).append(lm)

    exact_pairs = 0      # W268 L7 shadow
    u1_pairs = 0         # W145 U1 shadow
    repeat_roles = 0
    rep_detail: Dict[str, int] = {}
    for role in sorted(by_role):
        lms = sorted(by_role[role], key=lambda l: l["line"])
        if len(lms) < 2:
            continue
        repeat_roles += 1
        rep_detail[role] = len(lms)
        named = [l for l in lms if l["name"]]
        # exact-byte pairs -> census only (L7)
        seen: Dict[str, int] = {}
        for l in named:
            seen[l["name"]] = seen.get(l["name"], 0) + 1
        exact_pairs += sum(n * (n - 1) // 2 for n in seen.values())
        # spoken groups
        groups: Dict[str, List[Dict[str, Any]]] = {}
        for l in named:
            groups.setdefault(spoken_form(l["name"]), []).append(l)
        for sp in sorted(groups):
            grp = groups[sp]
            if len(grp) < 2:
                continue
            bytes_ = {l["name"] for l in grp}
            if len(bytes_) == 1:
                continue                        # exact pair, L7's case
            if role in _U1_ROLES:
                u1_pairs += len(grp) * (len(grp) - 1) // 2
                continue                        # nav byte-differ: W145 U1
            lines = ", ".join(str(l["line"]) for l in sorted(
                grp, key=lambda l: l["line"]))
            labels = ", ".join(sorted({l["name"] for l in grp}))
            findings.append({
                "line": min(l["line"] for l in grp), "law": "E1",
                "detail": (f'role "{role}" x{len(grp)} at lines {lines} '
                           f'labels [{labels}] differ in bytes but speak '
                           f'identically as "{sp}": a landmark list cannot '
                           f'distinguish them; restate each PURPOSE')})

    # A1 generic restatement + A2 dangling labelledby on named landmarks
    for lm in sorted(live, key=lambda l: l["line"]):
        if lm["lby"]:
            missing = [i for i in lm["lby"] if i not in parser.ids]
            if missing:
                findings.append({
                    "line": lm["line"], "law": "A2",
                    "detail": (f'aria-labelledby ids {missing} match no '
                               f'element in this document: the computed '
                               f'name degrades, so any uniqueness claimed '
                               f'by the reference is not what AT speaks '
                               f'(role "{lm["role"]}")')})
        vocab = GENERIC_VOCAB.get(lm["role"])
        if not vocab or not lm["name"] or lm["name"].startswith("@"):
            continue
        sp = spoken_form(lm["name"])
        toks = _WORD_RE.findall(sp)
        if not toks or re.search(r"\d", sp):
            continue                            # empty / has a number
        if not all(t in vocab for t in toks):
            continue                            # states a purpose
        findings.append({
            "line": lm["line"], "law": "A1",
            "detail": (f'label {lm["name"]!r} only restates role '
                       f'"{lm["role"]}" (AT already announces it): no '
                       f'distinguishability — describe the purpose')})

    findings.sort(key=lambda x: (x["law"], x["line"], x["detail"]))
    counts = {law: sum(1 for f in findings if f["law"] == law)
              for law in ALL_LAWS}
    return {
        "findings": findings,
        "counts": counts,
        "landmarks": len(all_lm),
        "live": len(live),
        "generic": generic_censused,
        "exempt": len([l for l in all_lm
                       if l["role"] and l["exempt"]]),
        "repeat_roles": rep_detail,
        "role_counts": {r: sum(1 for l in live if l["role"] == r)
                        for r in _ALL_ROLES},
        "exact_pairs": exact_pairs,
        "u1_pairs": u1_pairs,
        "named_regions": sum(1 for l in live
                             if l["role"] == "region" and l["name"]),
        "search_lm": sum(1 for l in live if l["role"] == "search"),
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
    tot = {"landmarks": 0, "live": 0, "exempt": 0, "generic": 0,
           "pages_with_landmarks": 0, "pages_with_repeats": 0,
           "named_regions": 0, "search_lm": 0,
           "exact_pairs": 0, "u1_pairs": 0}
    role_totals: Dict[str, int] = {r: 0 for r in _ALL_ROLES}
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
        tot["landmarks"] += res["landmarks"]
        tot["live"] += res["live"]
        tot["exempt"] += res["exempt"]
        tot["generic"] += res["generic"]
        tot["exact_pairs"] += res["exact_pairs"]
        tot["u1_pairs"] += res["u1_pairs"]
        tot["named_regions"] += res["named_regions"]
        tot["search_lm"] += res["search_lm"]
        for r, n in res["role_counts"].items():
            role_totals[r] += n
        if res["landmarks"]:
            tot["pages_with_landmarks"] += 1
        if res["repeat_roles"]:
            tot["pages_with_repeats"] += 1
        for fd in res["findings"]:
            law_counts[fd["law"]] = law_counts.get(fd["law"], 0) + 1
            fd["page"] = rel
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
                      "landmarks": pg["live"],
                      "repeats": pg["repeat_roles"]}
                     for pg in per_page
                     if any(pg["counts"].values()) or pg["repeat_roles"]),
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
            "landmarks_total": tot["landmarks"],
            "landmarks_judged": tot["live"],
            "landmarks_exempt_template_noscript": tot["exempt"],
            "landmarks_generic_unnamed_section_form": tot["generic"],
            "pages_with_landmarks": tot["pages_with_landmarks"],
            "pages_with_repeated_role": tot["pages_with_repeats"],
            "named_region_landmarks": tot["named_regions"],
            "search_landmarks": tot["search_lm"],
            "exact_byte_duplicate_pairs_w268_l7": tot["exact_pairs"],
            "nav_spoken_pairs_w145_u1": tot["u1_pairs"],
            "sfw_refused_pages": len(sfw_pages),
            "roles": dict(sorted(role_totals.items())),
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
    L.append("# W202 — ARIA landmark label uniqueness audit")
    L.append("")
    L.append(f"Schema `{SCHEMA}` · root `{rep['args']['root']}` · rc "
             f"**{rep['rc']}**")
    L.append("")
    L.append(f"**{c['files_scanned']}** HTML files · **{c['landmarks_total']}**"
             f" landmarks · **{c['landmarks_judged']}** judged "
             f"({c['landmarks_exempt_template_noscript']} template/noscript "
             f"exempt, {c['landmarks_generic_unnamed_section_form']} generic "
             f"unnamed section/form) · **{c['pages_with_landmarks']}** pages "
             f"with landmarks · **{c['pages_with_repeated_role']}** pages with "
             f"a repeated role · **{c['named_region_landmarks']}** named "
             f"regions · **{c['search_landmarks']}** search landmarks · "
             f"**{c['exact_byte_duplicate_pairs_w268_l7']}** exact-byte pairs "
             f"(W268 L7 shadow) · **{c['nav_spoken_pairs_w145_u1']}** nav "
             f"spoken pairs (W145 U1 shadow) · **{c['sfw_refused_pages']}** "
             f"SFW-refused pages")
    if rep["sfw_pages"]:
        L.append("")
        L.append("SFW refusals (text never echoed): "
                 + ", ".join(rep["sfw_pages"]))
    L.append("")
    L.append("## Laws")
    L.append("")
    L.append("|law|class|meaning|count|")
    L.append("|---|---|---|---|")
    rows = [("E1", "error", "same-role labels differ in bytes but speak "
                            "identically (non-nav; nav -> W145 U1, exact -> "
                            "W268 L7)"),
            ("A1", "advisory", "label only restates the role (AT announces "
                               "the role anyway)"),
            ("A2", "advisory", "aria-labelledby references a missing id "
                               "(computed name degrades)")]
    for law, cls, meaning in rows:
        L.append(f"|{law}|{cls}|{meaning}|"
                 f"{rep['law_counts'].get(law, 0)}|")
    L.append("")
    L.append(f"## Top {top} pages by findings or repeated roles")
    L.append("")
    L.append("|page|E1|A1|A2|landmarks|repeated roles|")
    L.append("|---|---|---|---|---|---|")
    for r in rep["pages_ranked"][:top]:
        cc = r["counts"]
        repd = ", ".join(f"{k}x{v}" for k, v in sorted(r["repeats"].items()))
        L.append(f"|{r['page']}|{cc['E1']}|{cc['A1']}|{cc['A2']}|"
                 f"{r['landmarks']}|{repd or '-'}|")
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
    L.append("Sources: WAI-ARIA APG landmark-regions (unique label per "
             "repeated role instance), axe-core landmark-unique (uniqueness "
             "is per role+name pair), MDN <search> and role=region, IBM "
             "equal-access aria_search_label_unique, HTML-AAM naming/scoping "
             "(all live-checked 2026-12-26). Ownership: exact-byte dupes = "
             "W268 L7, nav spoken = W145 U1 — both censused here, never "
             "re-judged.")
    return "\n".join(L) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="ARIA landmark label uniqueness audit (W202)")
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
        print(f"landmark-unique {SCHEMA}: rc={rc} files={c['files_scanned']} "
              f"landmarks={c['landmarks_total']} "
              f"judged={c['landmarks_judged']} "
              f"repeat_pages={c['pages_with_repeated_role']} "
              f"errors={rep['errors']} advisories={rep['advisories']} "
              f"laws={rep['law_counts']}")
        if rc == 3:
            print("SFW refusal — pages: " + ", ".join(rep["sfw_pages"]),
                  file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
