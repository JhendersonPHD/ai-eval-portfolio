#!/usr/bin/env python3
"""W114 (mm2, 2026-12-24) — SVG accessible-name CONTRACT: file root + host element.

Stands up ONE question no sibling answers: for a graphic that lives in a
standalone ``.svg`` FILE, is there any accessible name at all on either side of
the embedding, and do the two sides CONTRADICT each other? A screen reader
reaching ``<img src="chart.svg" alt="">`` gets silence if the file also names
nothing, and ``check_svg_charts.py`` would still report that file clean because
its ``<title>`` merely *exists*.

Read-only, stdlib only. Never writes, never mutates, never opens a browser.

Sibling boundaries (deliberate non-overlap; this module never re-implements them):
  * ``scripts/check_inline_svg_a11y.py`` (W175, mm4) — INLINE ``<svg>`` blocks in
    ``site/**/*.html``: S1 missing role, S2 role=img unnamed, S3 empty/dangling
    name, A1 hidden+role. Same-file page-level subtree. THIS module ignores
    inline blocks entirely (they are counted for census only).
  * ``tools/check_svg_a11y.py`` (W352, ft5) — same inline law set over explicit
    file arguments, schema ``l3-portfolio/svg-a11y/v1``.
  * ``scripts/check_svg_charts.py`` (et6 w289) — standalone ``*.svg`` files for
    PRESENCE of ``<title>`` / ``<desc>`` / ``viewBox`` (``missing_title``,
    ``empty_title``, ``missing_desc``, ``invalid_viewbox``); explicitly does not
    look at inline. It asks "is a title there"; THIS module asks "would the
    graphic be announced at all, and does the host agree".
  * ``scripts/check_accessibility_labels.py`` (W326) — A1 owns generic
    ``img_alt_missing`` / ``img_alt_blank`` for EVERY ``<img>``. THIS module only
    fires img-side laws for ``src`` ending in ``.svg`` AND only when the file
    side is needed to reach the verdict (the join is new surface).
  * ``scripts/check_svg_contrast.py`` (W173, mm2) — colour, not names.
  * ``scripts/check_alt_text_quality.py`` (mm4) — alt WORDING for any img.

Laws (schema ``l3-portfolio/svg-a11y-labels/v1``). Grounded live 2026-12-24T19:15Z
via web_search / ops/research/search_hub.py:
  E1 ``svg_root_ambiguous``      root ``<svg>`` declares neither an informative
                                  role (``img``/``graphics-document``/
                                  ``graphics-symbol``) nor decoration
                                  (``presentation``/``none``/
                                  ``aria-hidden="true"``), and carries no
                                  non-empty ``<title>`` — the AT behaviour is
                                  implementation-defined.
                                  (MDN <title> accessible-name element,
                                  developer.mozilla.org/en-US/docs/Web/SVG/
                                  Reference/Element/title ; equalweb.com/wiki/
                                  svg-img-name)
  E2 ``svg_root_unnamed``        root has ``role="img"`` (or a graphics role)
                                  with NO resolvable name: no non-empty
                                  ``aria-label``, ``aria-labelledby`` dangling or
                                  empty, no non-empty descendant ``<title>``.
                                  (Accessibility Insights svg-img-alt,
                                  accessibilityinsights.io/info-examples/web/
                                  svg-img-alt/ ; rocketvalidator accesslint
                                  svg-img-alt)
  E3 ``img_svg_invisible``       ``<img src="*.svg">`` with NO ``alt`` attribute
                                  whose target file also exposes no name on the
                                  root — the a11y tree carries no name for this
                                  graphic from either side.  (W3C ARIA APG
                                  names-and-descriptions, w3.org/WAI/ARIA/apg/
                                  practices/names-and-descriptions/)
  E4 ``img_svg_target_missing``  ``<img src="*.svg">`` resolves to no file under
                                  ``--root``: the name contract is untestable and
                                  users get a broken image.
  A1 ``svg_title_not_first_child``  named only by ``<title>`` that is not the
                                  FIRST element child of the root (SVG 1.1 puts
                                  the title first; late titles are read by
                                  browsers but are fragile for ATs that map the
                                  subtree).
  A2 ``img_svg_double_named``    host ``alt`` non-empty AND the file root carries
                                  its own non-empty name.  Through ``<img>`` the
                                  file internals are sandboxed and ``alt`` is what
                                  is announced, so the live risk is DRIFT: inline
                                  the chart and the label silently changes.  The
                                  detail states whether the texts already differ.
  A3 ``svg_missing_desc``        named root with no non-empty ``<desc>`` (chart
                                  readers get a name but no long description).
  A4 ``svg_file_unreferenced``   file matches no ``<img>``, ``<object>``,
                                  ``<embed>`` or ``href`` in the pages scanned:
                                  no AT surface exists, so its name law is
                                  unreachable.
  A5 ``svg_icon_context``        file referenced ONLY through ``<link rel=...icon>``
                                  / ``apple-touch-icon``: exempt from E1/E2 (the
                                  tab title names it, not the DOM).
  A6 ``svg_decorative_vs_named_file``  ``alt=""`` host whose file root carries a
                                  name.  Correct today (``<img>`` honours the
                                  decoration), but inlining would announce it —
                                  the intent lives on one side only by accident.

Decorative rule: ``role="presentation"``, ``role="none"`` or
``aria-hidden="true"`` on the root exempts E1/E2/A1/A3; a decorative file under an
``alt=""``/no-alt host is consistent and clean (no finding).

Exit codes (house convention, W112/W113): 0 = clean, 1 = advisories only,
2 = errors, 3 = SFW banned term in a name/alt (fail-closed, ZERO writes).

"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import List

SCHEMA = "l3-portfolio/svg-a11y-labels/v1"

ERROR_KINDS = {
    "svg_root_ambiguous": "E1",
    "svg_root_unnamed": "E2",
    "img_svg_invisible": "E3",
    "img_svg_target_missing": "E4",
}
ADVISORY_KINDS = {
    "svg_title_not_first_child": "A1",
    "img_svg_double_named": "A2",
    "svg_missing_desc": "A3",
    "svg_file_unreferenced": "A4",
    "svg_icon_context": "A5",
    "svg_decorative_vs_named_file": "A6",
}
KIND_LAW = {**ERROR_KINDS, **ADVISORY_KINDS}

NAMES = {"img", "graphics-document", "graphics-symbol", "graphics-object"}
DECOR = {"presentation", "none"}

BANNED = (
    " nun_",
    "nuns ",
    "god sister",
    " mother ",
    "porn",
    "nsfw",
    "erotic",
    "nude",
    "explicit",
    "l2-",
    "glassthorn",
    "kink",
    "seduct",
    "tempt",
)


def clean_text(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def banned_hit(text: str):
    low = " " + (text or "").lower() + " "
    for w in BANNED:
        if w in low:
            return w.strip()
    return None


# ---------------------------------------------------------------- file parsing
class SvgFileParser(HTMLParser):
    """Tolerant pull-parse of a standalone .svg: root contract + first title/desc."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.found_svg = False
        self.root_attrs: dict = {}
        self.root_line = 0
        self.child_order: list = []       # element tag names at root depth, in order
        self.titles: list = []            # (text, depth, root_child_index)
        self.descs: list = []
        self.ids: set = set()
        self._depth = 0
        self._buf = None                  # [text, root_child_index]
        self._pending_child = None

    def handle_starttag(self, tag, attrs):
        ad = dict(attrs)
        tag = tag.lower()
        if tag == "svg" and not self.found_svg:
            self.found_svg = True
            self.root_attrs = {k.lower(): v for k, v in attrs}
            self.root_line = self.getpos()[0]
            self._depth = 1
            if ad.get("id"):
                self.ids.add(ad["id"])
            return
        if not self.found_svg:
            return
        self._depth += 1
        if ad.get("id"):
            self.ids.add(ad["id"])
        if self._depth == 2:
            self.child_order.append(tag)
        if tag in ("title", "desc"):
            self._buf = [tag, "", self._pending_child]

    def handle_startendtag(self, tag, attrs):
        tag = tag.lower()
        if tag == "svg" and not self.found_svg:
            self.handle_starttag(tag, attrs)
            self._depth = 0
            return
        if not self.found_svg:
            return
        if self._depth == 1:
            self.child_order.append(tag)
        ad = dict(attrs)
        if ad.get("id"):
            self.ids.add(ad["id"])

    def handle_data(self, data):
        if self._buf is not None:
            self._buf[1] += data

    def handle_endtag(self, tag):
        tag = tag.lower()
        if not self.found_svg:
            return
        if self._buf is not None and self._buf[0] == tag:
            (kind, text, idx) = self._buf
            (self.titles if kind == "title" else self.descs).append(
                (clean_text(text), idx))
            self._buf = None
        if self._depth > 0:
            self._depth -= 1

    @property
    def first_child_index(self):
        """Index in child_order of the first <title> element child of root."""
        return self.child_order.index("title") if "title" in self.child_order else None


def parse_svg_file(path: Path):
    text = path.read_text(encoding="utf-8", errors="replace")
    parser = SvgFileParser()
    parser.feed(text)
    parser.close()
    if not parser.found_svg:
        return None
    root = parser.root_attrs
    role = clean_text(root.get("role", "")).lower()
    hidden = clean_text(root.get("aria-hidden", "")).lower() == "true"
    named_by = None            # "aria-label" | "aria-labelledby" | "title"
    name_text = ""
    first_title_idx = parser.first_child_index
    title_first = None
    aria_label = clean_text(root.get("aria-label", ""))
    label_ids = [t for t in clean_text(root.get("aria-labelledby", "")).split() if t]
    lab_text = ""
    dangling = [i for i in label_ids if i not in parser.ids]
    if label_ids and not dangling:
        # Resolve ids inside the file only; an id living in a host document is
        # invisible to a standalone-file parse (documented limit).
        lab_text = clean_text(_text_for_ids(text, label_ids))
    non_empty_titles = [(t, idx) for (t, idx) in parser.titles if t]
    if aria_label:
        named_by, name_text = "aria-label", aria_label
    elif lab_text:
        named_by, name_text = "aria-labelledby", lab_text
    elif non_empty_titles:
        named_by, name_text = "title", non_empty_titles[0][0]
        title_first = first_title_idx == 0
    return {
        "found": True,
        "role": role,
        "hidden": hidden,
        "decorative": role in DECOR or hidden,
        "informative": role in NAMES,
        "named_by": named_by,
        "name_text": name_text,
        "labelledby_ids": label_ids,
        "labelledby_dangling": dangling,
        "titles": parser.titles,
        "descs": [d for d, _ in parser.descs if d],
        "title_first": title_first,
        "child_order": parser.child_order[:6],
        "line": parser.root_line,
    }


def _text_for_ids(text: str, ids) -> str:
    """Concatenated text content of elements carrying the given ids."""
    out = []
    for lid in ids:
        m = re.search(r'\bid="%s"[^>]*>(.{0,400}?)</' % re.escape(lid), text, re.S)
        if not m:
            m = re.search(r"\bid='%s'[^>]*>(.{0,400}?)</" % re.escape(lid), text, re.S)
        if m:
            out.append(clean_text(re.sub(r"<[^>]+>", " ", m.group(1))))
    return " ".join(out)


# --------------------------------------------------------------- page parsing
class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.imgs: list = []      # (line, src, alt_present, alt_value)
        self.icon_refs: list = []
        self.hrefs: list = []
        self.inline_svgs = 0
        self._inline_depth = 0

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        ad = {k.lower(): (v or "") for k, v in attrs}
        if tag == "svg":
            if self._inline_depth == 0:
                self.inline_svgs += 1
            self._inline_depth += 1
            return
        if self._inline_depth:
            return
        line = self.getpos()[0]
        if tag == "img":
            src = clean_text(ad.get("src", ""))
            self.imgs.append((line, src, "alt" in ad, clean_text(ad.get("alt", ""))))
        elif tag in ("object", "embed"):
            self.hrefs.append((line, clean_text(ad.get("data", ad.get("src", "")))))
        elif tag == "link":
            rel = clean_text(ad.get("rel", "")).lower()
            href = clean_text(ad.get("href", ""))
            if href.endswith(".svg"):
                if "icon" in rel:
                    self.icon_refs.append((line, href))
                else:
                    self.hrefs.append((line, href))
        elif tag == "a":
            href = clean_text(ad.get("href", ""))
            if href.endswith(".svg"):
                self.hrefs.append((line, href))

    def handle_startendtag(self, tag, attrs):
        tag = tag.lower()
        if tag in ("img", "link", "object", "embed", "a"):
            self.handle_starttag(tag, attrs)
        elif tag == "svg":
            self.handle_starttag(tag, attrs)
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag.lower() == "svg" and self._inline_depth:
            self._inline_depth -= 1


def parse_page(path: Path):
    parser = PageParser()
    parser.feed(path.read_text(encoding="utf-8", errors="replace"))
    parser.close()
    return parser


def strip_ref(src: str) -> str:
    src = src.split("#", 1)[0].split("?", 1)[0]
    return src


def is_local(src: str) -> bool:
    return bool(src) and not re.match(r"^(https?:)?//|^data:|^blob:", src, re.I)


# --------------------------------------------------------------------- report
def render_md(rep) -> str:
    L = ["# W114 — portfolio SVG accessible-name contract (file root + host)", ""]
    L.append(f"Schema `{rep['schema']}` (read-only; no mutation, no browser).")
    L.append("")
    L.append(f"- svg files scanned: **{rep['counts']['files_total']}** "
             f"(unreadable {rep['counts']['read_errors']})")
    L.append(f"- html pages scanned: **{rep['counts']['pages_total']}** "
             f"(inline `<svg>` blocks {rep['counts']['inline_svg_blocks']}, owned by "
             f"`scripts/check_inline_svg_a11y.py`)")
    L.append(f"- `.svg` host refs: `<img>` {rep['counts']['img_svg_refs']} · "
             f"object/embed/a {len(rep['img_host']['host_edge'])} · icon links "
             f"{rep['counts']['icon_refs']}")
    L.append(f"- errors: **{rep['totals']['errors']}** · advisories: "
             f"**{rep['totals']['advisories']}**")
    L.append(f"- file contracts: role+name {rep['totals']['named_informative']} · "
             f"decorative {rep['totals']['decorative']} · ambiguous "
             f"{rep['totals']['ambiguous']} · unnamed role=img "
             f"{rep['totals']['role_img_unnamed']} · not an svg document "
             f"{rep['totals']['no_svg_root']}")
    L.append("")
    L.append("|law|kind|count|")
    L.append("|---|---|---|")
    for law, kind in sorted(KIND_LAW.items()):
        L.append(f"|{law}|`{kind}`|{rep['by_law'].get(law, 0)}|")
    L.append("")
    L.append("## Findings")
    L.append("")
    if not rep["findings"]:
        L.append("None. Every non-decorative SVG names itself or is named by its host, "
                 "and every decorative SVG is consistently silent.")
    else:
        L.append("|law|kind|subject|line|detail|")
        L.append("|---|---|---|---|---|")
        for f in rep["findings"]:
            subj = f["file"]
            L.append(f"|{f['law']}|`{f['kind']}`|{subj}|{f['line']}|"
                     f"{f['detail'].replace('|', '/')}|")
    L.append("")
    L.append("## File contract census")
    L.append("")
    L.append("|file|root role|named by|first-child title|desc|hosts|")
    L.append("|---|---|---|---|---|---|")
    for f in rep["files"]:
        hosts = ",".join(sorted({h.split("/")[-1] for h in f["hosts"]})) or "-"
        tf = {True: "yes", False: "NO", None: "n/a"}[f["title_first"]]
        L.append(f"|{f['file']}|{f['role'] or '-'}|{f['named_by'] or 'NONE'}|{tf}|"
                 f"{'yes' if f['has_desc'] else 'no'}|{hosts}|")
    L.append("")
    L.append("## Host-edge census (no verdict: the AT name is host-side by design)")
    L.append("")
    if rep["img_host"]["host_edge"]:
        L.append("|subject|line|ref kind|note|")
        L.append("|---|---|---|---|")
        for h in rep["img_host"]["host_edge"]:
            L.append(f"|{h['subject']}|{h['line']}|{h['ref']}|{h['note']}|")
    else:
        L.append("None.")
    L.append("")
    if rep["img_host"]["unresolvable"]:
        L.append("## Unresolvable references (counted, never guessed as violations)")
        L.append("")
        for h in rep["img_host"]["unresolvable"]:
            L.append(f"- `{h['subject']}:{h['line']}` src `{h['src']}` → {h['why']}")
        L.append("")
    L.append("## Limits")
    for lim in rep["limits"]:
        L.append(f"- {lim}")
    L.append("")
    L.append("## Verdict")
    L.append("")
    if rep["sfw_gate"]["banned_words_hit"]:
        L.append("FAIL-CLOSED — an SVG name/alt tripped the SFW screen: "
                 + ", ".join("`%s`" % w for w in rep["sfw_gate"]["banned_words_hit"])
                 + ". Report withheld; zero writes.")
    else:
        L.append(f"**PASS — 0 errors, {rep['totals']['advisories']} advisories**"
                 if not rep["totals"]["errors"] else
                 f"**FAIL — {rep['totals']['errors']} error(s), "
                 f"{rep['totals']['advisories']} advisories**")
    L.append("")
    L.append(f"exit {rep['exit_code']}")
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------------- check
def check(root: Path, *, svg_glob="**/*.svg", page_glob="**/*.html",
          page_filter=None, strict=False):
    rep = {
        "schema": SCHEMA,
        "root": str(root),
        "sfw_gate": {"checked": False, "banned_words": sorted(
            w.strip() for w in BANNED), "banned_words_hit": []},
        "counts": {"files_total": 0, "pages_total": 0, "read_errors": 0,
                   "inline_svg_blocks": 0, "img_svg_refs": 0, "icon_refs": 0},
        "totals": {"errors": 0, "advisories": 0, "decorative": 0,
                   "named_informative": 0, "ambiguous": 0, "role_img_unnamed": 0,
                   "no_svg_root": 0, "host_edge": 0},
        "by_law": {},
        "findings": [],
        "files": [],
        "img_host": {"host_edge": [], "unresolvable": []},
        "limits": [
            "read-only; inline <svg> page-subtree laws belong to "
            "scripts/check_inline_svg_a11y.py (W175) and tools/check_svg_a11y.py "
            "(W352) — counted here, never judged",
            "generic img_alt_missing/img_alt_blank belongs to "
            "scripts/check_accessibility_labels.py (W326); this tool only fires "
            "img-side laws that need the .svg FILE to reach a verdict",
            "aria-labelledby is resolved WITHIN the file only: an id living in "
            "the host document is not visible to a standalone-file parse",
            "SVGs embedded via <object>/<embed>/<a href> expose the FILE's own "
            "contract (no host alt slot) → host-edge census, no verdict",
            "icon-context files (<link rel=icon>) are exempt from E1/E2 by "
            "design; their name comes from the document <title>",
            "decorative roots (role=presentation/none, aria-hidden=true) are "
            "consistent with alt=''/no-alt hosts and never raise E3/E4",
            "no timestamps: byte-identical reruns asserted in tests",
        ],
    }
    findings = []
    alt_hits: List[str] = []

    def add(law, kind, file, line, detail):
        findings.append({"law": law, "kind": kind, "file": file, "line": line,
                         "detail": detail})

    files = sorted(p for p in root.glob(svg_glob)
                   if p.is_file() and not any(
                       q.startswith(".") or q == "node_modules"
                       for q in p.relative_to(root).parts))
    pages = sorted(p for p in root.rglob(page_glob)
                   if p.is_file() and not any(
                       q.startswith(".") or q == "node_modules"
                       for q in p.relative_to(root).parts))
    if page_filter:
        pages = [p for p in pages if page_filter in str(p.relative_to(root))]
    rep["counts"]["files_total"] = len(files)
    rep["counts"]["pages_total"] = len(pages)

    fileinfo = {}
    for p in files:
        rel = str(p.relative_to(root))
        try:
            info = parse_svg_file(p)
        except Exception as exc:                       # noqa: BLE001
            rep["counts"]["read_errors"] += 1
            add("E1", "svg_root_ambiguous", rel, 1, f"unreadable: {exc}")
            continue
        if info is None:
            rep["totals"]["no_svg_root"] += 1
            rep["files"].append({"file": rel, "role": "", "named_by": None,
                                 "title_first": None, "has_desc": False,
                                 "hosts": [], "decorative": False,
                                 "informative": False})
            add("A4", "svg_file_unreferenced", rel, 1,
                "no <svg> root element found in a *.svg file (empty or foreign)")
            continue
        info["rel"] = rel
        info["hosts"] = []
        info["icon_only"] = False
        info["host_alt"] = []
        fileinfo[rel] = info
        rep["files"].append({"file": rel, "role": info["role"],
                             "named_by": info["named_by"],
                             "name_text": info.get("name_text") or "",
                             "title_first": info["title_first"],
                             "has_desc": bool(info["descs"]), "hosts": [],
                             "decorative": info["decorative"],
                             "informative": info["informative"]})

    # pages
    for p in pages:
        rel = str(p.relative_to(root))
        try:
            pp = parse_page(p)
        except Exception:                              # noqa: BLE001
            rep["counts"]["read_errors"] += 1
            continue
        rep["counts"]["inline_svg_blocks"] += pp.inline_svgs
        for (line, src, alt_present, alt_val) in pp.imgs:
            s = strip_ref(src)
            if alt_val:
                w = banned_hit(alt_val)
                if w:
                    alt_hits.append(w)
            if not s.lower().endswith(".svg"):
                continue
            rep["counts"]["img_svg_refs"] += 1
            if not is_local(s):
                rep["img_host"]["unresolvable"].append(
                    {"subject": rel, "line": line, "src": src,
                     "why": "remote/data URI: file-side contract not "
                            "verifiable from this repository"})
                continue
            cand = None
            norm = s.lstrip("/")
            for prefix in (str(p.parent.relative_to(root)), ""):
                q = Path(prefix) / norm
                try:
                    relq = q.relative_to(root) if prefix else Path(norm)
                except ValueError:
                    relq = Path(re.sub(r"^(\.\./)+", "", str(q)))
                if str(relq) in fileinfo:
                    cand = str(relq)
                    break
            if cand is None:
                hits = [k for k in fileinfo if s.endswith(k) or k.endswith(norm)]
                if len(hits) == 1:
                    cand = hits[0]
            if cand is None:
                add("E4", "img_svg_target_missing", rel, line,
                    f'<img src="{src}"> resolves to no *.svg under {root}')
                rep["img_host"]["unresolvable"].append(
                    {"subject": rel, "line": line, "src": src,
                     "why": "no matching file on disk"})
                continue
            info = fileinfo[cand]
            info["hosts"].append(rel)
            info["host_alt"].append([rel, line, alt_present, alt_val])
            if not alt_present:
                add("E3", "img_svg_invisible", rel, line,
                    f'<img src="{src}"> carries no alt attribute and the a11y tree '
                    "cannot borrow a name from inside an image: through <img> the "
                    "file internals are sandboxed, so "
                    + (f'the in-file {info["named_by"]} name on {cand} is DEAD — no '
                       "channel announces this graphic (w3.org/WAI/ARIA/apg/"
                       "names-and-descriptions)" if info["named_by"] else
                       f'{cand} names itself on no side either — nothing is ever '
                       "announced"))
            elif alt_val == "" and info["named_by"]:
                add("A6", "svg_decorative_vs_named_file", rel, line,
                    f'host declares alt="" decorative while {cand} carries a name '
                    f'({info["named_by"]})'
                    + (f' and role="{info["role"]}"' if info["informative"] else "")
                    + ": honoured today because <img> sandboxes the file, but the "
                    "decoration decision lives on one side by accident")
            elif alt_val and info["named_by"]:
                same = alt_val.lower() == info["name_text"].lower()
                add("A2", "img_svg_double_named", rel, line,
                    f"host alt and {cand} both name the graphic; alt is what is "
                    "announced through <img>, so inlining this file would silently "
                    "swap the label"
                    + (" (identical text)" if same
                       else " (DIFFERENT text — drift already present)"))
        for (line, href) in pp.icon_refs:
            rep["counts"]["icon_refs"] += 1
            s = strip_ref(href)
            for known in fileinfo:
                if s.endswith(known):
                    fileinfo[known]["hosts"].append(f"{rel}#icon")
                    break
        for (line, href) in pp.hrefs:
            s = strip_ref(href)
            if not s.lower().endswith(".svg") or not is_local(s):
                continue
            for known in fileinfo:
                if s.endswith(known):
                    fileinfo[known]["hosts"].append(f"{rel}#ref")
                    break

    # host-edge + orphan census (file level, after pages)
    for rel, info in sorted(fileinfo.items()):
        img_hosts = sorted({h for h in info["hosts"]
                            if "#" not in h})
        ref_hosts = sorted({h for h in info["hosts"] if h.endswith("#ref")})
        icon_hosts = sorted({h for h in info["hosts"] if h.endswith("#icon")})
        real_hosts = sorted(set(img_hosts) | set(ref_hosts))
        for entry in rep["files"]:
            if entry["file"] == rel:
                entry["hosts"] = sorted(set(info["hosts"]))
        # ---- deferred file-side laws (reference context now known) ----
        icon_only = (not real_hosts) and bool(icon_hosts)
        if info["decorative"]:
            rep["totals"]["decorative"] += 1
        elif icon_only:
            pass                      # A5 carries the verdict; no AT surface
        elif info["informative"]:
            if not info["named_by"]:
                rep["totals"]["role_img_unnamed"] += 1
                add("E2", "svg_root_unnamed", rel, info["line"],
                    'root role="%s" with no non-empty aria-label, resolvable '
                    "aria-labelledby in-file or descendant <title> "
                    "(accessibilityinsights.io svg-img-alt)" % info["role"])
            else:
                rep["totals"]["named_informative"] += 1
        elif info["named_by"]:
            rep["totals"]["named_informative"] += 1
        else:
            rep["totals"]["ambiguous"] += 1
            add("E1", "svg_root_ambiguous", rel, info["line"],
                "root declares no role (img/graphics-* or presentation/none), no "
                "aria-hidden and no <title>: AT behaviour implementation-defined "
                "(MDN SVG <title>; equalweb svg-img-name)")
        if info["labelledby_ids"] and info["labelledby_dangling"]:
            add("E2", "svg_root_unnamed", rel, info["line"],
                "aria-labelledby ids not present in this file: "
                + ", ".join(info["labelledby_dangling"]))
        if not info["decorative"] and not icon_only and info["named_by"]:
            if info["named_by"] == "title" and info["title_first"] is False:
                add("A1", "svg_title_not_first_child", rel, info["line"],
                    "<title> is element child #%s of the root (%s) — SVG 1.1 puts "
                    "the title first; late titles risk partial announcement"
                    % ((info["child_order"].index("title") + 1)
                       if "title" in info["child_order"] else "?",
                       " ".join(info["child_order"][:5])))
            if not info["descs"]:
                add("A3", "svg_missing_desc", rel, info["line"],
                    f"named root ({info['named_by']}) carries no non-empty "
                    "<desc> long description")
        if not info["hosts"]:
            add("A4", "svg_file_unreferenced", rel, info["line"],
                "no <img>/<object>/<embed>/<a href>/<link> in the scanned pages "
                "references this file: no AT surface exists")
        elif not real_hosts and icon_hosts:
            info["icon_only"] = True
            rep["totals"]["host_edge"] += 1
            rep["img_host"]["host_edge"].append(
                {"subject": rel, "line": info["line"], "ref": "link rel=icon",
                 "note": "icon context: exempt from E1/E2 (document title names it)"})
            add("A5", "svg_icon_context", rel, info["line"],
                f"referenced only as an icon by {len(icon_hosts)} page(s); "
                "file-side name law not applicable")
        elif ref_hosts and info["named_by"]:
            rep["totals"]["host_edge"] += 1
            rep["img_host"]["host_edge"].append(
                {"subject": rel, "line": info["line"],
                 "ref": "object/embed/a href",
                 "note": f"named via {info['named_by']}: the file's own root "
                         "contract is the only channel (no alt slot exists) — "
                         "counted for census"})
        elif img_hosts and info["named_by"] and \
                all((not ap) or av == "" for (_h, _l, ap, av) in info["host_alt"]):
            rep["totals"]["host_edge"] += 1
            rep["img_host"]["host_edge"].append(
                {"subject": rel, "line": info["line"], "ref": "img(silent alt)",
                 "note": f"file carries a name ({info['named_by']}) but every host "
                         "is alt-less or alt=\"\" — through <img> the file name is "
                         "sandboxed, so E3/A6 already carry the verdict"})

    rep["img_host"]["host_edge"].sort(key=lambda d: (d["subject"], d["line"]))
    rep["img_host"]["unresolvable"].sort(
        key=lambda d: (d["subject"], d["line"], d["src"]))
    findings.sort(key=lambda d: (KIND_LAW[d["kind"]], d["file"], d["line"],
                                 d["detail"]))
    for f in findings:
        rep["by_law"][f["law"]] = rep["by_law"].get(f["law"], 0) + 1
    rep["findings"] = findings
    rep["totals"]["errors"] = sum(1 for f in findings if f["law"].startswith("E"))
    rep["totals"]["advisories"] = sum(1 for f in findings if f["law"].startswith("A"))
    if strict:
        rep["totals"]["errors"] += rep["totals"]["advisories"]
    rep["totals"]["host_edge"] = len(rep["img_host"]["host_edge"])

    gate = rep["sfw_gate"]
    gate["checked"] = True
    for f in findings:
        w = banned_hit(f["detail"]) or banned_hit(f["file"]) or \
            banned_hit(f["kind"])
        if w:
            gate["banned_words_hit"].append(w)
    for entry in rep["files"]:
        w = banned_hit(entry["file"]) or banned_hit(entry.get("name_text") or "")
        if w:
            gate["banned_words_hit"].append(w)
    for w in alt_hits:
        gate["banned_words_hit"].append(w)
    gate["banned_words_hit"] = sorted(set(gate["banned_words_hit"]))
    if gate["banned_words_hit"]:
        rep["findings"] = []
        rep["files"] = []
        rep["img_host"] = {"host_edge": [], "unresolvable": []}
    rep["exit_code"] = (3 if gate["banned_words_hit"] else
                        2 if rep["totals"]["errors"] else
                        1 if rep["totals"]["advisories"] else 0)
    return rep


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="check_svg_a11y_labels.py",
        description="File-root + host-element accessible-name contract for "
                    "standalone .svg graphics (read-only, stdlib).")
    ap.add_argument("--root", default="site", help="directory to scan")
    ap.add_argument("--svg-glob", default="**/*.svg")
    ap.add_argument("--page-glob", default="**/*.html")
    ap.add_argument("--page", default=None, help="substring page filter")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="promote advisories to blocking errors")
    ap.add_argument("--json", dest="json_out", default=None)
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.exists() or not root.is_dir():
        print("ERROR: root not a directory: %s" % root, file=sys.stderr)
        return 4
    rep = check(root, svg_glob=args.svg_glob, page_glob=args.page_glob,
                page_filter=args.page, strict=args.strict_advisories)
    md = render_md(rep)
    if rep["sfw_gate"]["banned_words_hit"]:
        print("FAIL-CLOSED (SFW): " + ", ".join(rep["sfw_gate"]["banned_words_hit"])
              + " — zero writes", file=sys.stderr)
        return 3
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n",
                                       encoding="utf-8")
    if not args.quiet and not args.md_out:
        print(md)
    if not args.quiet:
        print("check_svg_a11y_labels: files=%s pages=%s img_svg_refs=%s errors=%s "
              "advisories=%s exit=%s" % (
                  rep["counts"]["files_total"], rep["counts"]["pages_total"],
                  rep["counts"]["img_svg_refs"], rep["totals"]["errors"],
                  rep["totals"]["advisories"], rep["exit_code"]))
    return rep["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
