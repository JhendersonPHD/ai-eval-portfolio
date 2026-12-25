#!/usr/bin/env python3
"""img ALT-QUALITY audit CLI in CONTEXT (W129) - read-only, stdlib-only.

WHY THIS EXISTS, AND WHY IT IS NOT ANOTHER alt LINTER. Three alt tools already
ship in this repo, and their union is almost exactly the naive reading of
"missing, generic, or filename-only alt":

  * ``scripts/check_alt_text_quality.py`` (schema
    l3-portfolio/alt-text-quality/v1) owns the alt CONTENT axis: Q1
    alt_missing, Q2 too_short, Q3 too_long, Q4 redundant_prefix ("image of"),
    Q5 alt_is_filename, Q6 alt_duplicate per page, Q7 alt_placeholder, plus
    D1 decorative_undeclared, P1-P3 src resolution and M1-M3 declared-vs-
    intrinsic dimensions.
  * ``scripts/check_alt_coverage.py`` owns the strict COVERAGE floor: every
    ``<img>`` must carry a non-empty descriptive alt plus width/height, with
    ``--allow-decorative`` to restore the WCAG allowance.
  * ``scripts/check_accessibility_labels.py`` (W326) owns alt PRESENCE.

What none of them asks is what the alt is DOING - i.e. the element's SURROUNDINGS.
An alt that is a perfectly good sentence can still be a conformance failure:

  * If it is the ONLY content of an ``<a>`` and it is empty, decorative or
    filename-derived, the LINK has no accessible name. A screen-reader user
    tabbing to it hears "link" and nothing else. WCAG 2.4.4 Link Purpose (In
    Context) is about the link, and the image is where that name comes from.
  * ``aria-label`` on an ``<img>`` takes precedence over ``alt`` in the accname
    computation. An author who writes both, with different text, is shipping
    one string the user will never hear. No existing tool reads ``aria-label``
    on an image at all.
  * ``aria-hidden="true"`` / ``role="presentation"`` on an image that carries a
    non-empty alt discards a name the author clearly intended.
  * An ``alt`` that restates its own ``<figcaption>`` is announced twice.
  * A name coming only from a ``title`` attribute is a fallback, not a name.

So THIS CLI owns the CONTEXT/CONFLICT axis and deliberately does NOT re-emit
the page-level content laws: a generic or filename alt on its own is reported
here only as an ADVISORY (E3), because Q5/Q7 already own it as an error and
duplicating that would double-count the same defect. Inside a link, the same
text IS reported, because there it changes the outcome from "bad description"
to "unusable control".

LAWS.
  E1_link_unnamed_by_image_only   an ``<a href>`` whose entire accessible
      name must come from its ``<img>`` children (no visible text, no
      ``aria-label``/``aria-labelledby`` on the anchor, no ``title``) but
      every one of those images is unnamed, decorative, or named only by a
      filename/placeholder/redundant-prefix token. Error (WCAG 2.4.4).
  E2_img_aria_label_conflicts_with_alt
      ``<img>`` carrying BOTH a non-empty ``aria-label`` and a non-empty
      ``alt`` whose text differs. Error: ``aria-label`` wins, so the ``alt``
      is dead text and ``alt``-only consumers (image-loading failures, text
      browsers, crawlers) get the other string.
  E3_link_named_by_generic_alt    an ``<a>`` named by an image whose alt is
      filename-derived, a placeholder token, or a redundant prefix.
      Advisory at page level - Q5/Q7/Q4 own the content law - and the reason
      it is not E1 is that a name technically exists.
  A1_img_aria_hidden_carries_name ``aria-hidden="true"`` or
      ``role="presentation"``/``role="none"`` while ``alt`` is non-empty.
      Advisory: the name is computed and then discarded.
  A2_alt_duplicates_figcaption    non-empty alt whose normalised text equals
      or contains the text of the ``<figcaption>`` of the ``<figure>`` it sits
      in. Advisory: announced twice.
  A3_title_only_image_name        ``alt=""`` (or no alt) with the only
      available text being a ``title`` attribute, inside a link or a figure.
      Advisory: ``title`` is a weak, inconsistently exposed fallback.

FALSE-POSITIVE CLASSES REFUSED. Both learned the hard way in wave 128.
  1. ``<script>`` and ``<style>`` BODIES are blanked (offset-preserving) before
     scanning, so an ``<img>`` inside a JS string literal is not markup and
     produces no findings; such elements are counted in
     ``img_in_script_skipped``.
  2. Comments are blanked with byte offsets PRESERVED, so an image inside an
     HTML comment is not counted and every reported line number is a line
     number in the file the reader opens.
  3. An ``<a>`` with no closing tag before the next ``<a>`` or end of document
     is NOT judged: guessing its extent would invent a defect. It is counted in
     ``unterminated_anchors`` and disclosed.

CONTRACT. Read-only. Never writes inside the scanned tree. Byte-deterministic
(findings sorted by (path, line, law); JSON dumped with sort_keys). SFW
fail-closed: banned L2 tokens matched as whole words over the root path and
every scanned relative path BEFORE any content read, and again over the
rendered report; a hit exits rc 3 and nothing is written.
Exit codes: 0 clean or advisories-only · 1 errors (or advisories under
--strict-advisories) · 2 input law violated · 3 SFW law violated.

Usage:
  scripts/portfolio_img_alt_quality_cli.py --root site
  scripts/portfolio_img_alt_quality_cli.py --root site --exclude assets/ \
      --strict-advisories --top 20 --md-out report.md --json-out report.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA = "ai-eval-portfolio/img-alt-context/v1"

BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})

SKIP_DIRS = frozenset({".git", "node_modules", "__pycache__", ".venv"})
WORD = re.compile(r"[a-z]+")

HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
LINE_COMMENT_RE = re.compile(r"(?<![:\w])//[^\n]*")
SCRIPT_RE = re.compile(r"<script\b[^>]*>.*?</script>", re.I | re.S)
STYLE_RE = re.compile(r"<style\b[^>]*>.*?</style>", re.I | re.S)

IMG_RE = re.compile(r"<img\b((?:[^>\"']|\"[^\"]*\"|'[^']*')*)>", re.I | re.S)
A_OPEN_RE = re.compile(r"<a\b((?:[^>\"']|\"[^\"]*\"|'[^']*')*)>", re.I | re.S)
A_CLOSE_RE = re.compile(r"</\s*a\s*>", re.I)
FIGURE_RE = re.compile(r"<figure\b((?:[^>\"']|\"[^\"]*\"|'[^']*')*)>", re.I | re.S)
FIGCAPTION_RE = re.compile(
    r"<figcaption\b(?:[^>\"']|\"[^\"]*\"|'[^']*')*>(.*?)</\s*figcaption\s*>",
    re.I | re.S)
ATTR_RE = re.compile(
    r"""([A-Za-z_:][-A-Za-z0-9_:.]*)\s*=\s*("[^"]*"|'[^']*'|[^\s>]+)""")
BARE_ATTR_RE = re.compile(r"(?:^|\s)([A-Za-z][A-Za-z0-9_:.-]*)(?=[\s/>]|$)")
TAG_STRIP_RE = re.compile(r"<[^>]*>")
ENTITIES = {"&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"',
            "&#39;": "'", "&nbsp;": " ", "&mdash;": "-", "&ndash;": "-",
            "&rsquo;": "'", "&lsquo;": "'", "&hellip;": "..."}

REDUNDANT_PREFIX_RE = re.compile(
    r"^\s*(an?\s+)?(image|picture|photo|photograph|graphic|screenshot|icon|"
    r"thumbnail|diagram|logo)\s+(of|showing|with|for)\b", re.I)
PLACEHOLDERS = {"image", "photo", "picture", "placeholder", "todo", "tbd",
                "alt", "n/a", "na", "untitled", "test", "img", "graphic",
                "logo", "icon", "chart", "graph", "avatar", "banner", "logo image"}


class InputLaw(Exception):
    """Bad invocation: missing root, root is not a directory, bad --top."""


class SfwLaw(Exception):
    """L2/L3 air-gap token hit: fail closed, write nothing."""


def sfw_scan(text: str) -> Optional[str]:
    """First banned token appearing as a WHOLE word (lower-cased)."""
    for tok in WORD.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


def attrs(tag_body: str) -> Dict[str, str]:
    """Attribute map of a tag body, keys lower-cased. A BARE boolean
    attribute (``<img loading>``) is legal HTML and must read as present with
    an empty value; W126 lost a whole wave to this.
    """
    out: Dict[str, str] = {}
    for name, raw in ATTR_RE.findall(tag_body):
        value = raw[1:-1] if raw[:1] in "\"'" else raw
        out[name.lower()] = value
    for bare in BARE_ATTR_RE.findall(ATTR_RE.sub("", tag_body)):
        out.setdefault(bare.lower(), "")
    return out


def blank_comments(text: str, html: bool = True) -> str:
    """Comment bodies replaced by spaces of the SAME length, newlines kept, so
    offsets stay identical to the raw file and a reported line number is a
    line number in the file the reader opens.
    """
    def _blank(m: "re.Match[str]") -> str:
        return re.sub(r"[^\n]", " ", m.group(0))
    out = HTML_COMMENT_RE.sub(_blank, text)
    out = BLOCK_COMMENT_RE.sub(_blank, out)
    if not html:
        return LINE_COMMENT_RE.sub(_blank, out)
    return SCRIPT_RE.sub(lambda m: LINE_COMMENT_RE.sub(_blank, m.group(0)),
                         out)


def blank_code(text: str) -> str:
    """Whole <script> and <style> BODIES blanked, offsets preserved: an
    ``<img>`` built inside a JS string is not markup (wave-128 lesson).
    """
    def _blank(m: "re.Match[str]") -> str:
        head = re.match(r"<[^>]*>", m.group(0))
        n = head.end() if head else 0
        return m.group(0)[:n] + re.sub(r"[^\n]", " ", m.group(0)[n:])
    return SCRIPT_RE.sub(_blank, STYLE_RE.sub(_blank, text))


def visible_text(fragment: str) -> str:
    """Tag-stripped, entity-decoded, whitespace-collapsed text."""
    txt = TAG_STRIP_RE.sub(" ", fragment)
    for k, v in ENTITIES.items():
        txt = txt.replace(k, v)
    return re.sub(r"\s+", " ", txt).strip()


def norm(text: str) -> str:
    """Lower-case alphanumeric words joined by single spaces."""
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


def stem(src: str) -> str:
    """Filename-derived word set of a src, query/fragment stripped."""
    base = src.split("?")[0].split("#")[0].rsplit("/", 1)[-1]
    base = re.sub(r"\.[A-Za-z0-9]{1,5}$", "", base)
    return norm(base.replace("_", "-"))


def generic_reason(alt: str, src: str) -> str:
    """Why an alt counts as generic for CONTEXT purposes ('' if it does not).
    Deliberately narrow: length and duplicate laws stay with
    check_alt_text_quality.py (Q2/Q3/Q6) and are NOT re-emitted here.
    """
    if not alt.strip():
        return ""
    low = alt.strip().lower().rstrip(".!")
    if low in PLACEHOLDERS:
        return f"placeholder token {low!r}"
    if REDUNDANT_PREFIX_RE.match(alt):
        return 'redundant prefix ("image of"-style): the role is announced'
    s = stem(src)
    if s and norm(alt) == s:
        return f"identical to the src filename stem {s!r}"
    if s and len(s.split()) >= 2 and s in norm(alt) and len(norm(alt).split()) <= 4:
        return f"reads as the src filename stem {s!r}"
    return ""


@dataclass
class Finding:
    law: str
    level: str
    path: str
    line: int
    detail: str
    element: str = ""

    def as_dict(self) -> Dict[str, Any]:
        out = {"law": self.law, "level": self.level, "path": self.path,
               "line": self.line, "detail": self.detail}
        if self.element:
            out["element"] = self.element
        return out


def figure_spans(src: str) -> List[Tuple[int, int, str]]:
    """(start, end, figcaption text) per <figure>. Unclosed figures run to EOF
    - the figcaption inside them is still real text, so this is safe.
    """
    out: List[Tuple[int, int, str]] = []
    for m in FIGURE_RE.finditer(src):
        close = src.find("</figure>", m.end())
        if close == -1:
            nxt = FIGURE_RE.search(src, m.end())
            close = nxt.start() if nxt else len(src)
        caps = [visible_text(c) for c in FIGCAPTION_RE.findall(src[m.end():close])]
        out.append((m.start(), close, " | ".join(t for t in caps if t)))
    return out


def anchor_spans(src: str) -> List[Tuple[int, int, Dict[str, str], bool]]:
    """(open_start, close_end, attrs, terminated) per <a>. Anchors do not nest
    in HTML, so the first following </a> is the match; an <a> whose </a> would
    land past the next <a> open (or never arrives) is reported unterminated and
    NOT judged, rather than guessed.
    """
    out: List[Tuple[int, int, Dict[str, str], bool]] = []
    opens = list(A_OPEN_RE.finditer(src))
    for i, m in enumerate(opens):
        close = A_CLOSE_RE.search(src, m.end())
        nxt = opens[i + 1].start() if i + 1 < len(opens) else None
        if not close or (nxt is not None and close.start() > nxt):
            out.append((m.start(), m.end(), attrs(m.group(1)), False))
            continue
        out.append((m.start(), close.end(), attrs(m.group(1)), True))
    return out


def scan(root: Path, exclude: Sequence[str]) -> Tuple[List[Finding],
                                                     Dict[str, Any]]:
    """Findings + census for the tree under `root`. Raises SfwLaw on a hit."""
    if sfw_scan(str(root)):
        raise SfwLaw(f"banned token in root {root}")

    def kept(rel: Path) -> bool:
        if set(rel.parts) & SKIP_DIRS:
            return False
        posix = rel.as_posix()
        return not any(posix == e or posix.startswith(e.rstrip("/") + "/")
                       for e in exclude)

    files = sorted(p for p in root.rglob("*")
                   if p.is_file() and p.suffix.lower() in (".html", ".htm")
                   and kept(p.relative_to(root)))
    for p in files:
        hit = sfw_scan(p.relative_to(root).as_posix())
        if hit:
            raise SfwLaw(f"banned token {hit!r} in path {p}")

    findings: List[Finding] = []
    census: Dict[str, int] = {
        "files_scanned": len(files),
        "files_with_img": 0,
        "img_elements": 0,
        "img_in_script_skipped": 0,
        "anchors": 0,
        "unterminated_anchors": 0,
        "img_only_anchors": 0,
        "figures": 0,
        "alt_missing": 0,
        "alt_empty": 0,
        "alt_generic": 0,
        "alt_present": 0,
        "aria_hidden_or_presentational": 0,
        "aria_label_on_img": 0,
        "e1_link_unnamed": 0,
        "e2_aria_label_conflict": 0,
        "e3_generic_in_link": 0,
        "a1_hidden_with_name": 0,
        "a2_figcaption_dup": 0,
        "a3_title_only": 0,
    }

    def code_spans(text: str) -> List[Tuple[int, int]]:
        """<script>/<style> element spans, kept so markup that blank_code()
        removes can be COUNTED rather than silently dropped."""
        return sorted([(m.start(), m.end())
                       for m in list(SCRIPT_RE.finditer(text))
                       + list(STYLE_RE.finditer(text))])

    for p in files:
        rel = p.relative_to(root).as_posix()
        raw = p.read_text(encoding="utf-8", errors="replace")
        commented = blank_comments(raw, html=True)
        # Wave-128 lesson: an <img> inside a <script>/<style> body is a
        # string literal, not markup. Count what blank_code removes.
        code = code_spans(commented)
        census["img_in_script_skipped"] += sum(
            1 for mm in IMG_RE.finditer(commented)
            if any(s <= mm.start() < e for s, e in code))
        src = blank_code(commented)
        figs = figure_spans(src)
        census["figures"] += len(figs)

        def add(law: str, level: str, detail: str, pos: int, ident: str,
                _src: str = src, _rel: str = rel) -> None:
            findings.append(Finding(
                law, level, _rel, _src.count("\n", 0, pos) + 1, detail,
                element=ident))

        images: Dict[int, Dict[str, Any]] = {}
        for m in IMG_RE.finditer(src):
            a = attrs(m.group(1))
            alt = a.get("alt")
            hidden = ("aria-hidden" in a
                      and a.get("aria-hidden", "").strip().lower() != "false") \
                or a.get("role", "").strip().lower() in ("presentation", "none")
            labelled = a.get("aria-label", "").strip()
            labelledby = a.get("aria-labelledby", "").strip()
            ident = a.get("id") or a.get("class") or a.get("src", "")[:40]
            why = generic_reason(alt or "", a.get("src", ""))
            if alt is None:
                census["alt_missing"] += 1
            elif not alt.strip():
                census["alt_empty"] += 1
            else:
                census["alt_present"] += 1
            if why:
                census["alt_generic"] += 1
            if hidden:
                census["aria_hidden_or_presentational"] += 1
            if labelled or labelledby:
                census["aria_label_on_img"] += 1
            images[m.start()] = {
                "alt": alt, "hidden": hidden, "label": labelled,
                "labelledby": labelledby, "title": a.get("title", "").strip(),
                "why": why, "src": a.get("src", ""), "ident": ident,
            }
            # E2 is element-local: it fires wherever the image sits
            if labelled and alt and alt.strip() and norm(labelled) != norm(alt):
                census["e2_aria_label_conflict"] += 1
                add("E2_img_aria_label_conflicts_with_alt", "error",
                    f"aria-label={labelled[:60]!r} and alt={alt[:60]!r} "
                    "disagree; aria-label wins the accessible-name "
                    "computation, so this alt is text no screen-reader user "
                    "will hear while alt-only consumers (broken image, text "
                    "mode, crawlers) get the other string",
                    m.start(), ident)
            if hidden and alt and alt.strip():
                census["a1_hidden_with_name"] += 1
                add("A1_img_aria_hidden_carries_name", "advisory",
                    f"aria-hidden/role=presentation with a non-empty "
                    f"alt={alt[:60]!r}: the name is computed and then "
                    "discarded - either the image is decorative (drop the "
                    "alt) or it is informative (drop aria-hidden)",
                    m.start(), ident)
            cap = next((t for s0, s1, t in figs if s0 <= m.start() < s1), "")
            if cap and alt and alt.strip() and norm(alt) and (
                    norm(alt) in norm(cap) or norm(cap) in norm(alt)):
                census["a2_figcaption_dup"] += 1
                add("A2_alt_duplicates_figcaption", "advisory",
                    f"alt restates its own figcaption ({cap[:60]!r}), so the "
                    "same sentence is announced twice - the caption already "
                    "carries the description, so the alt should be empty or "
                    "complementary",
                    m.start(), ident)

        census["img_elements"] += len(images)
        if images:
            census["files_with_img"] += 1

        for a_start, a_end, a_attrs, terminated in anchor_spans(src):
            census["anchors"] += 1
            if not terminated:
                census["unterminated_anchors"] += 1
                continue
            mine = [images[i.start()]
                    for i in IMG_RE.finditer(src, a_start, a_end)
                    if i.start() in images]
            if not mine:
                continue
            href = (a_attrs.get("href", "") or a_attrs.get("name", "")).strip()
            if not href:
                continue
            text = visible_text(IMG_RE.sub(" ", src[a_start:a_end]))
            if text:
                # the anchor names itself from its own content
                continue
            census["img_only_anchors"] += 1
            if a_attrs.get("aria-label", "").strip() \
                    or a_attrs.get("aria-labelledby", "").strip():
                continue
            named = [i for i in mine
                     if (i["alt"] and i["alt"].strip() and not i["hidden"]
                         and not i["why"]) or i["label"] or i["labelledby"]]
            if named:
                continue
            weak = [i for i in mine if i["why"]]
            titled = [i for i in mine
                      if i["title"] and not (i["alt"] or "").strip()]
            aid = a_attrs.get("class") or a_attrs.get("id") or href[:40]
            if weak:
                census["e3_generic_in_link"] += 1
                add("E3_link_named_by_generic_alt", "advisory",
                    f"this <a href={href[:60]!r}> is named only by an image "
                    f"whose alt is {weak[0]['why']}, so the LINK is announced "
                    "with that noise. check_alt_text_quality.py Q5/Q7/Q4 own "
                    "the content law on the alt itself; this is the "
                    "link-purpose consequence, which they do not see",
                    a_start, aid)
            elif titled:
                census["a3_title_only"] += 1
                add("A3_title_only_image_name", "advisory",
                    f"an <a href={href[:60]!r}> named only by an image with "
                    f"an empty or absent alt and title="
                    f"{titled[0]['title'][:60]!r}: title is an inconsistent "
                    "fallback that much AT never exposes as a name - put the "
                    "text in alt",
                    a_start, aid)
            else:
                census["e1_link_unnamed"] += 1
                decorative = [i for i in mine if i["hidden"]
                              or not (i["alt"] or "").strip()]
                reason = ("every image inside is decorative (empty alt, "
                          "aria-hidden or role=presentation)"
                          if len(decorative) == len(mine)
                          else "no image inside yields a usable name")
                add("E1_link_unnamed_by_image_only", "error",
                    f"<a href={href[:70]!r}> has no text content, no "
                    "aria-label and no aria-labelledby, and its only content "
                    f"is an image - {reason}, so the link exposes NO "
                    "accessible name (WCAG 2.4.4 Link Purpose: In Context)",
                    a_start, aid)

    findings.sort(key=lambda f: (f.path, f.line, f.law, f.element))
    return findings, census


def _table(rows: List[List[str]], header: List[str]) -> List[str]:
    out = ["| " + " | ".join(header) + " |",
           "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(r.replace("|", "\\|") for r in row) + " |"
            for row in rows]
    return out


def render_md(findings: Sequence[Finding], census: Dict[str, int], root: Path,
              strict: bool, top: int) -> str:
    errors = [f for f in findings if f.level == "error"]
    advisories = [f for f in findings if f.level == "advisory"]
    lines = ["# img alt quality in context audit", "",
             f"Schema `{SCHEMA}` · root `{root}` · strict advisories "
             f"`{strict}` · top `{top}`", "", "## Census", ""]
    lines += _table([[k, str(v)] for k, v in census.items()],
                    ["metric", "value"])
    lines += ["", "## Errors (%d)" % len(errors), ""]
    if errors:
        lines += _table([[f.path, str(f.line), f.law, f.element or "-",
                          f.detail] for f in errors[:top]],
                        ["path", "line", "law", "id/class", "detail"])
    else:
        lines.append("None. Every image-only link exposes an accessible name "
                     "and no image ships an aria-label/alt conflict.")
    lines += ["", "## Advisories (%d)" % len(advisories), ""]
    if advisories:
        lines += _table([[f.path, str(f.line), f.law, f.element or "-",
                          f.detail] for f in advisories[:top]],
                        ["path", "line", "law", "id/class", "detail"])
    else:
        lines.append("None.")
    lines += ["", "Laws: E1_link_unnamed_by_image_only · "
              "E2_img_aria_label_conflicts_with_alt · "
              "E3_link_named_by_generic_alt · A1_img_aria_hidden_carries_name "
              "· A2_alt_duplicates_figcaption · A3_title_only_image_name. "
              "Overlap disclosed: scripts/check_alt_text_quality.py "
              "(alt-text-quality/v1) owns Q1 alt_missing, Q2/Q3 length, Q4 "
              "redundant prefix, Q5 alt_is_filename, Q6 duplicate, Q7 "
              "placeholder, D1, P1-P3, M1-M3; scripts/check_alt_coverage.py "
              "owns the strict coverage floor; scripts/"
              "check_accessibility_labels.py (W326) owns alt presence. This "
              "CLI owns the CONTEXT/CONFLICT axis (link naming, aria-label "
              "precedence, aria-hidden discard, figcaption duplication, "
              "title-only fallback) and re-emits no page-level content law as "
              "an error. References: "
              "https://www.w3.org/WAI/WCAG22/Understanding/link-purpose-in-"
              "context.html · "
              "https://developer.mozilla.org/en-US/docs/Web/Accessibility/"
              "ARIA/Reference/Attributes/aria-label · "
              "https://www.w3.org/TR/accname-1.2/ · "
              "https://webaim.org/articles/guidelines/", ""]
    return "\n".join(lines)


def parse_count(name: str):
    def _parse(text: str) -> int:
        try:
            value = int(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"--{name} not an int: {text!r}")
        if value < 0:
            raise argparse.ArgumentTypeError(
                f"--{name} must be >= 0, got {value}")
        return value
    return _parse


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="portfolio_img_alt_quality_cli",
                                 description="img alt quality in context")
    ap.add_argument("--root", required=True)
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--top", type=parse_count("top"), default=25)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--json-out")
    ap.add_argument("--md-out")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.root)
    try:
        if not root.exists():
            raise InputLaw(f"root does not exist: {root}")
        if not root.is_dir():
            raise InputLaw(f"root is not a directory: {root}")
        findings, census = scan(root, args.exclude)
    except InputLaw as exc:
        print(f"input law: {exc}", file=sys.stderr)
        return 2
    except SfwLaw as exc:
        print(f"SFW fail-closed: {exc}. No report written.", file=sys.stderr)
        return 3

    errors = [f for f in findings if f.level == "error"]
    advisories = [f for f in findings if f.level == "advisory"]
    payload = {
        "schema": SCHEMA,
        "root": str(root),
        "strict_advisories": args.strict_advisories,
        "exclude": list(args.exclude),
        "census": census,
        "findings": [f.as_dict() for f in findings],
    }
    md = render_md(findings, census, root, args.strict_advisories, args.top)
    blob = json.dumps(payload, indent=1, sort_keys=True) + "\n"

    gate = sfw_scan(md) or sfw_scan(blob)
    if gate:
        print(f"SFW fail-closed: banned token {gate!r} in report text. "
              "Nothing written.", file=sys.stderr)
        return 3

    rc = 1 if errors or (args.strict_advisories and advisories) else 0
    try:
        if args.json_out:
            Path(args.json_out).write_text(blob, encoding="utf-8")
        if args.md_out:
            Path(args.md_out).write_text(md, encoding="utf-8")
    except OSError as exc:
        print(f"io fault: {exc}", file=sys.stderr)
        return 2
    if args.json:
        sys.stdout.write(blob)
    elif not args.quiet:
        print(f"img-alt-context census: {census['img_elements']} img in "
              f"{census['files_with_img']} files (+{census['img_in_script_skipped']}"
              f" script-built skipped) · {census['anchors']} anchors "
              f"({census['unterminated_anchors']} unterminated, "
              f"{census['img_only_anchors']} img-only) · alt present "
              f"{census['alt_present']} / empty {census['alt_empty']} / "
              f"missing {census['alt_missing']} / generic "
              f"{census['alt_generic']} · aria-hidden "
              f"{census['aria_hidden_or_presentational']} · aria-label "
              f"{census['aria_label_on_img']} · E1 "
              f"{census['e1_link_unnamed']} · E2 "
              f"{census['e2_aria_label_conflict']} · E3 "
              f"{census['e3_generic_in_link']} · A1 "
              f"{census['a1_hidden_with_name']} · A2 "
              f"{census['a2_figcaption_dup']} · A3 "
              f"{census['a3_title_only']} · errors {len(errors)} "
              f"advisories {len(advisories)} · rc {rc}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
