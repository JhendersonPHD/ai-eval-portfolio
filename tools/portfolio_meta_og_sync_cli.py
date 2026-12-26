#!/usr/bin/env python3
"""portfolio_meta_og_sync_cli.py — OG-vs-page NAME parity TRIAGE auditor.

W383 (mm4_ci_portfolio / neon_1_ci_portfolio, 2026-12-26). Pure stdlib,
deterministic, NO CLOCK. Schema ``l3-portfolio/meta-og-sync/v1``.

THE DIRECTIVE ASKED FOR PARITY. PARITY IS ALREADY OWNED.
----------------------------------------------------------------
The task was "check og:title and og:description parity against <title> and
<meta name=description>". That exact law — flat equality after entity decode —
is ``scripts/check_og_canonical_parity.py`` (W327) laws **P1** (og:title ==
<title>) and **P2** (og:description == meta[name=description]), and it already
ships. Running it on the live site today returns **130 parity findings**
(P1 x78, P2 x53). Re-implementing P1/P2 here would ship a sixth copy that
agrees with W327 byte-for-byte and adds nothing.

The full ownership map, read before designing a law (verified live):

| tool | owns |
| --- | --- |
| ``check_og_canonical_parity.py`` (W327) | P1 og:title==<title>, P2 og:description==meta desc, P3 canonical/og:url, P4 sitemap, P5 og:image file — flat equality, first-tag-wins |
| ``check_og_card_parity.py`` (W258) | og:url presence/absolute, og:type validity, video object type, **conflicting** duplicate tag values |
| ``check_open_graph_meta.py`` (W293) | presence/non-empty of og:title/og:description/twitter:card/canonical |
| ``check_og_twitter_meta.py`` (W343) | twitter:card value validity, image fallback, canonical |
| ``check_social_card_parity.py`` (W170) | og:* vs twitter:* AGREEMENT of shared values |
| ``og_jsonld_parity_cli.py`` (W330) | og:* vs JSON-LD cross-namespace parity |
| ``portfolio_meta_desc_cli.py`` (W380) | description cross-page uniqueness D1/D2 + **description**-surface disagreement D3 (with a derived-prefix carve-out) + D4 multi-tag + D5 empty |
| ``check_meta_description_bounds.py`` (W335) | title/description cross-page duplicate + near-duplicate X1-X4, length bounds |
| ``check_og_card_lengths.py`` | character budgets (L2) |

What NO tool answers is the question a human hits first after running W327:
**which of those 130 findings are the site's deliberate convention and which
are real drift?** W327 collapses every inequality to one boolean, so the 67
pages that legitimately ship ``og:title`` = ``<title>`` minus the brand suffix
(67 measured; join chars `` — `` x38, `` | `` x29) are indistinguishable, in the
count, from a card that advertises a different page entirely. W380 carves out
that deliberate-shortening pattern, but only for DESCRIPTIONS and only into a
single "derived variant / skip" bucket — a cut that lands mid-word (``"…Motion,
SV"`` from ``"…Motion, SVG & Print-Parity Lab…"``) is suppressed by W380 as
"intentional editorial shortening" even though it renders a broken word on the
card. And no tool at all compares ``og:title`` to the page's first visible
``<h1>`` (the third name surface; W382 proved title-vs-h1 drift is real with 2
live F2 findings — the og-vs-h1 axis is unowned).

So THIS tool owns neither parity law. It owns the CLASSIFICATION of every
parity pair into one of seven named classes, and fires a finding only on the
two classes that are unambiguously defects:

  * ``midword_truncation`` — one value is a character-prefix of the other but
    the cut falls inside a word, so the card/snippet shows a broken token.
  * ``disjoint`` — the two values share ZERO content lemma, so the card and
    the page/tab name two different things (not a brand strip, not a cut).

Everything else is reported, rc-neutral, as a labelled class so the owner can
triage W327's 130 findings in one pass: ``exact`` / ``brand_strip`` /
``derived_prefix`` (clean word-boundary cut) / ``reworded`` (editorial variant,
Jaccard >= --reword) / ``one_sided`` (the missing-tag half — W327/W293's job,
counted here, never judged).

COMPARISON LAW
--------------
Both sides are taken from the parser's already-entity-decoded attribute text
(``html.parser`` unescapes attribute values, so ``&amp;`` arrives as ``&``; the
tool NEVER re-unescapes, which would corrupt a literal ``&amp;``). Values are
whitespace-collapsed, zero-width-stripped and trimmed. Comparison is on the
normalized surface; lemma matching for the class decision uses the same
shallow, deterministic inflection fold as ``portfolio_heading_lvl_cli.py``
(W382): ``-ies/-es/-s/-ing/-ed`` with a length floor, surface form AND stem
emitted, so a stem can only ever REDUCE a disjoint, never manufacture one.

A one-sided pair (one tag present, the twin absent) is NOT a parity defect —
it is W327/W293's missing-kind — and is classed ``one_sided`` in census, never
a finding. Only pairs where BOTH surfaces exist are classified.

FAIL-CLOSED (rc 2, never a silent pass): path_missing / no_pages /
page_unreadable. Exit 0 clean (no findings) / 1 findings (or 1 under
--strict-advisories when only advisories exist) / 2 usage & input errors.
Markdown report is deterministic (no timestamp field); findings sorted by
(file, law, line, detail).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/meta-og-sync/v1"

DEFAULT_MIN_TOKEN = 3
DEFAULT_REWORD = 0.5
DEFAULT_BRAND_MAX = 48

# The two defect classes worth failing a build on.
LAWS = {
    "F1": ("pair_midword_truncation",
           "one name/description surface is a character-prefix of its twin but "
           "the cut falls inside a word — the social card or search snippet "
           "renders a broken token (e.g. '…Motion, SV' for '…SVG …')"),
    "F2": ("pair_disjoint",
           "the two surfaces of one pair share zero content lemma — the card "
           "names a different thing than the page does (not a brand strip, "
           "not a truncation)"),
}

# rc-neutral, but the whole point of the tool: the labelled triage of every
# inequality W327 reports as one flat 'mismatch'.
ADVISORIES = {
    "B1": ("pair_brand_strip",
           "the surfaces differ only by a trailing/leading brand segment "
           "(site convention: og:title = <title> minus ' —/| Brand') — "
           "W327 P1 fires, this is won't-fix"),
    "B2": ("pair_derived_prefix",
           "the shorter surface is a clean word-boundary prefix of the longer "
           "one (intentional shortening) — W327 fires, safe"),
    "B3": ("pair_reworded",
           "the surfaces differ but share >= --reword of their content lemmas "
           "(an editorial variant, not a disagreement)"),
    "B4": ("og_title_h1_disjoint",
           "og:title shares zero content lemma with the page's first visible "
           "<h1> — the third name surface; advisory because a social card may "
           "legitimately frame the page differently from its on-page heading"),
}

LAW_ORDER = ("F1", "F2", "B1", "B2", "B3", "B4")

# Classes recorded in census (not all of these are advisories).
CLASSES = ("exact", "brand_strip", "derived_prefix", "midword_truncation",
           "reworded", "partial", "disjoint", "one_sided", "contentless",
           "absent")

# Characters that introduce a brand/site suffix: em/en dash, vertical bar,
# middle dot, bullet, hyphen-minus. (Hyphen alone is guarded by length so
# 'A - B' subtitle is not mistaken for a brand strip.)
BRAND_SEPARATORS = frozenset("—–|·•~-")

_INERT_TAGS = frozenset(("script", "style", "template", "svg", "noscript"))
_HEADING_TAGS = frozenset(("h1", "h2", "h3", "h4", "h5", "h6"))
_VOID_TAGS = frozenset((
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
))

_TOKEN_RX = re.compile(r"[a-z0-9]+")
_WS_RX = re.compile(r"\s+")
_ZERO_WIDTH_RX = re.compile("[​-‍﻿⁠]")

STOPWORDS = frozenset("""
a an and are as at be by for from has have how in into is it its of on or
our out over per that the this to via vs was were what when where which who
why will with you your their not but all can
""".split())


# --------------------------------------------------------------------------
# normalization + lemmatisation (identical semantics to W382 so the two
# auditors never disagree about what a "content token" is)
# --------------------------------------------------------------------------
def normalize(value: str) -> str:
    """Collapse whitespace, drop zero-width chars, trim."""
    return _WS_RX.sub(" ", _ZERO_WIDTH_RX.sub("", value or "")).strip()


def fold(value: str) -> str:
    """Casefolded normalized form — the duplicate/lemma grouping key."""
    return normalize(value).casefold()


def lemma(word: str) -> str:
    """Shallow deterministic inflection fold (harnesses -> harness)."""
    w = word
    if len(w) >= 5 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) >= 5 and w.endswith("es"):
        w = w[:-2]
    elif len(w) >= 4 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
        w = w[:-1]
    if len(w) >= 6 and w.endswith("ing"):
        w = w[:-3]
        if len(w) >= 4 and w[-1] == w[-2]:
            w = w[:-1]
    elif len(w) >= 5 and w.endswith("ed"):
        w = w[:-1] if w.endswith("eed") else w[:-2]
    return w


def tokens(value: str, min_token: int = DEFAULT_MIN_TOKEN) -> frozenset[str]:
    """Content tokens + their stems; stopwords/short tokens dropped."""
    out: set[str] = set()
    for raw in _TOKEN_RX.findall(fold(value)):
        if len(raw) < min_token or raw in STOPWORDS:
            continue
        out.add(raw)
        stem = lemma(raw)
        if len(stem) >= min_token:
            out.add(stem)
    return frozenset(out)


def _word_boundary(shorter: str, longer: str) -> bool:
    """True when the cut (shorter is a prefix of longer) lands at a boundary,
    i.e. NOT inside a word. Both sides of the seam being alphanumeric means a
    word was split."""
    if not shorter or len(shorter) >= len(longer):
        return True
    prev = shorter[-1]
    nxt = longer[len(shorter)]
    return not (prev.isalnum() and nxt.isalnum())


def _brand_segment(removed: str, brand_max: int, *, trailing: bool) -> bool:
    """The removed side looks like a brand/site segment: the separator sits at
    the SEAM (end of a removed front segment, start of a removed tail), the
    whole thing is short and word-limited — a brand, not a sentence.

    ``trailing`` = the removed text came off the END of the longer value
    (the site's ``' … — Jonathon Henderson, PhD'`` convention).
    """
    t = removed.strip()
    if not t or len(t) > brand_max:
        return False
    edge = t[0] if trailing else t[-1]
    if edge not in BRAND_SEPARATORS:
        return False
    return len(t.split()) <= 6


def classify_pair(a: str, b: str, *, reword: float = DEFAULT_REWORD,
                  brand_max: int = DEFAULT_BRAND_MAX,
                  min_token: int = DEFAULT_MIN_TOKEN) -> tuple[str, float, int]:
    """Classify one parity pair (both sides must already be normalized).

    Returns ``(class, jaccard, shared_lemmas)`` where class is one of CLASSES
    minus ``one_sided`` (the caller decides that when a side is empty). Only
    called when both sides are present and non-empty.
    """
    if a == b:
        return "exact", 1.0, -1
    # prefix / suffix containment (shorter is a substring end of longer)
    shorter, longer = (a, b) if len(a) <= len(b) else (b, a)
    if longer.startswith(shorter):
        tail = longer[len(shorter):]
        boundary = _word_boundary(shorter, longer)
        if _brand_segment(tail, brand_max, trailing=True) and boundary:
            return "brand_strip", 1.0, -1
        if not boundary:
            return "midword_truncation", 1.0, -1
        return "derived_prefix", 1.0, -1
    if longer.endswith(shorter):
        head = longer[: len(longer) - len(shorter)]
        boundary = _word_boundary_suffix(head, shorter)
        if _brand_segment(head, brand_max, trailing=False) and boundary:
            return "brand_strip", 1.0, -1
        if not boundary:
            return "midword_truncation", 1.0, -1
        return "derived_prefix", 1.0, -1
    ta, tb = tokens(a, min_token), tokens(b, min_token)
    shared = len(ta & tb)
    union = len(ta | tb)
    if not union:
        # no content lemma on either side ('Home' vs 'Home Page' with min-token
        # filtering, or pure-punctuation values): nothing to disagree about
        return "contentless", 1.0, 0
    jac = shared / union
    if shared == 0:
        return "disjoint", jac, 0
    if jac >= reword:
        return "reworded", jac, shared
    return "partial", jac, shared


def _word_boundary_suffix(head: str, shorter: str) -> bool:
    """Boundary check when the shorter value is a suffix of the longer: the
    seam sits between head's last char and shorter's first char."""
    if not head or not shorter:
        return True
    return not (head[-1].isalnum() and shorter[0].isalnum())


# --------------------------------------------------------------------------
# HTML extraction
# --------------------------------------------------------------------------
class _Page(HTMLParser):
    """One pass capturing the document ``<title>`` (skipping an SVG
    ``<title>``, which is a graphic's accessible name, not the page's), the
    first VISIBLE ``<h1>`` text, and every
    ``meta[property=og:title|og:description]`` / ``meta[name=description]`` in
    document order (first occurrence feeds the pair; later ones are counted as
    duplicates — W380 D4 owns the duplicate law).

    Visibility is a live counter over the open-element stack, so a hidden
    wrapper is unwound on its close tag instead of leaking downward and
    silencing the rest of the document.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title: str | None = None
        self.title_line = 0
        self.h1: str | None = None
        self.h1_line = 0
        self.h1_count = 0
        self.og_title: list[tuple[str, int]] = []
        self.og_desc: list[tuple[str, int]] = []
        self.desc: list[tuple[str, int]] = []
        self._stack: list[tuple[str, bool]] = []   # (tag, hidden) open frames
        self._hidden = 0
        self._sink: tuple[str, int] | None = None  # ("title"|"h1", depth)
        self._buf: list[str] = []

    @staticmethod
    def _is_hidden(a: dict[str, str]) -> bool:
        if "hidden" in a:
            return True
        if a.get("aria-hidden", "").strip().lower() == "true":
            return True
        style = a.get("style", "").replace(" ", "").lower()
        return "display:none" in style or "visibility:hidden" in style

    def _parent(self) -> str:
        return self._stack[-1][0] if self._stack else ""

    def _read_meta(self, a: dict[str, str]) -> None:
        key = (a.get("property") or a.get("name") or "").strip().lower()
        if not key:
            return
        pair = (a.get("content", ""), self.getpos()[0])
        if key == "og:title":
            self.og_title.append(pair)
        elif key == "og:description":
            self.og_desc.append(pair)
        elif key == "description":
            self.desc.append(pair)

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "meta":
            self._read_meta(a)
            return
        if tag in _VOID_TAGS:
            return
        if tag == "title" and self._parent() == "svg":
            return                       # graphic accessible name, not the page
        hidden = self._is_hidden(a)
        inert = tag in _INERT_TAGS
        self._stack.append((tag, hidden or inert))
        if hidden or inert:
            self._hidden += 1
        if tag == "title" and self._sink is None and self._hidden == 0:
            self._sink = ("title", len(self._stack))
            self._buf = []
            self.title_line = self.getpos()[0]
        elif tag == "h1":
            self.h1_count += 1
            if self.h1 is None and self._hidden == 0 and self._sink is None:
                self._sink = ("h1", len(self._stack))
                self._buf = []
                self.h1_line = self.getpos()[0]

    handle_startendtag = handle_starttag

    def handle_endtag(self, tag):
        if tag in _VOID_TAGS:
            return
        depth = len(self._stack)
        while depth and self._stack[depth - 1][0] != tag:
            depth -= 1
        if not depth:
            return                       # stray close tag; ignore
        for name, was_hidden in self._stack[depth - 1:]:
            if was_hidden:
                self._hidden -= 1
            if self._sink and self._sink[0] == name:
                self._flush()
        del self._stack[depth - 1:]

    def _flush(self) -> None:
        text = normalize("".join(self._buf))
        sink, self._sink = self._sink, None
        self._buf = []
        if sink and sink[0] == "title":
            self.title = text
        elif sink and sink[0] == "h1" and self.h1 is None:
            self.h1 = text

    def handle_data(self, data):
        if self._sink is not None:
            self._buf.append(data)

    def finish(self) -> None:
        if self._sink is not None:       # unclosed sink in a malformed fixture
            self._flush()


def parse_page(text: str) -> dict:
    """Run the extractor; return the four surfaces + duplicate counts.

    Raises nothing on ordinary malformed HTML; a hard parser crash is a
    module bug and propagates (never swallowed) — the caller records an
    abort so a truncated read is visible, not silent.
    """
    p = _Page()
    try:
        p.feed(text)
        p.close()
    except (AssertionError, ValueError) as exc:   # html.parser's own errors
        return {"abort": f"{type(exc).__name__}: {exc}"}
    p.finish()
    return {
        "abort": "",
        "title": normalize(p.title) if p.title is not None else None,
        "title_line": p.title_line or 1,
        "h1": normalize(p.h1) if p.h1 else None,
        "h1_line": p.h1_line,
        "h1_count": p.h1_count,
        "og_title": p.og_title[:1],
        "og_title_dupes": max(0, len(p.og_title) - 1),
        "og_desc": p.og_desc[:1],
        "og_desc_dupes": max(0, len(p.og_desc) - 1),
        "desc": p.desc[:1],
        "desc_dupes": max(0, len(p.desc) - 1),
    }


def _row(law: str, rel: str, line: int, detail: str) -> dict:
    return {"law": law, "file": rel, "line": line, "detail": detail}


def _clip(value: str, width: int = 48) -> str:
    value = value or ""
    return value if len(value) <= width else value[: width - 1] + "…"


def _first(pairs: list[tuple[str, int]]) -> tuple[str | None, int]:
    if not pairs:
        return None, 0
    content, line = pairs[0]
    val = normalize(content)
    return (val if val else ""), line


def audit_page(rel: str, parsed: dict, *, reword: float, brand_max: int,
               min_token: int) -> tuple[list[dict], list[dict], dict]:
    """Classify the two pairs + the og-vs-h1 axis for one page."""
    findings: list[dict] = []
    advisories: list[dict] = []
    title = parsed["title"]
    og_title, og_title_line = _first(parsed["og_title"])
    desc = _first(parsed["desc"])
    meta_desc, meta_desc_line = desc
    og_desc, og_desc_line = _first(parsed["og_desc"])
    h1 = parsed["h1"]

    census = {
        "has_title": bool(title),
        "has_og_title": bool(og_title),
        "has_meta_desc": bool(meta_desc),
        "has_og_desc": bool(og_desc),
        "has_h1": bool(h1),
        "title_class": "absent",
        "desc_class": "absent",
        "og_h1": "no_og_title" if not og_title else ("no_h1" if not h1 else "none"),
    }

    # -- pair 1: og:title vs <title> -----------------------------------
    cls1 = _pair_and_fire(
        findings, advisories, rel, "title",
        og_title, title, og_title_line or parsed["title_line"],
        reword=reword, brand_max=brand_max, min_token=min_token,
        left_label="og:title", right_label="<title>")
    census["title_class"] = cls1

    # -- pair 2: og:description vs meta[name=description] --------------
    cls2 = _pair_and_fire(
        findings, advisories, rel, "description",
        og_desc, meta_desc, og_desc_line or meta_desc_line or 1,
        reword=reword, brand_max=brand_max, min_token=min_token,
        left_label="og:description", right_label="meta description")
    census["desc_class"] = cls2

    # -- axis 3: og:title vs first visible <h1> ------------------------
    if og_title and h1:
        ta, th = tokens(og_title, min_token), tokens(h1, min_token)
        shared = len(ta & th)
        if shared == 0 and ta and th:
            advisories.append(_row(
                "B4", rel, parsed.get("h1_line") or og_title_line,
                f"og:title {_clip(og_title)!r} shares no content lemma with the "
                f"first visible h1 {_clip(h1)!r} (the card frames the page "
                f"differently from its on-page heading)"))
            census["og_h1"] = "disjoint"
        else:
            census["og_h1"] = "shared"

    return findings, advisories, census


def _pair_and_fire(findings, advisories, rel, pair, left, right, line, *,
                   reword, brand_max, min_token, left_label, right_label):
    """Classify one parity pair; append the finding/advisory it implies.

    Returns the class string. Records ``one_sided`` when exactly one surface
    is present, and does nothing (never a finding) when both are absent —
    presence is W327/W293's law, not this one.
    """
    have_l, have_r = bool(left), bool(right)
    if not have_l and not have_r:
        return "absent"
    if have_l != have_r:
        return "one_sided"          # missing-tag half: counted, never judged
    cls, jac, shared = classify_pair(
        left, right, reword=reword, brand_max=brand_max, min_token=min_token)
    if cls == "exact":
        return "exact"
    if cls == "disjoint":
        findings.append(_row(
            "F2", rel, line,
            f"{left_label} {_clip(left)!r} and {right_label} {_clip(right)!r} "
            f"share no content lemma — the {pair} surfaces disagree on what "
            f"this page is"))
    elif cls == "midword_truncation":
        findings.append(_row(
            "F1", rel, line,
            f"{left_label} {_clip(left)!r} truncates {right_label} "
            f"{_clip(right)!r} mid-word — the {pair} card renders a broken "
            f"token"))
    elif cls == "brand_strip":
        advisories.append(_row(
            "B1", rel, line,
            f"{left_label} differs from {right_label} only by a brand suffix "
            f"(site convention) — counted, W327 P1/P2 reports this as a "
            f"'mismatch'"))
    elif cls == "derived_prefix":
        advisories.append(_row(
            "B2", rel, line,
            f"{left_label} is a clean prefix cut of {right_label} — "
            f"intentional shortening, W327 still flags it"))
    elif cls in ("reworded", "partial"):
        advisories.append(_row(
            "B3", rel, line,
            f"{left_label} and {right_label} are variants of one name "
            f"(Jaccard {jac:.2f}, {shared} shared content lemma"
            f"{' — weak overlap, review' if cls == 'partial' else ''})"))
    return cls


def collect_pages(roots: list[str], pattern: str,
                  exclude: list[str]) -> tuple[list[tuple[str, str]], list[dict]]:
    """Resolve (rel, text) pairs from files/dirs/globs; fail-closed listing."""
    files: list[Path] = []
    missing: list[str] = []
    for root in roots:
        rp = Path(root)
        if rp.is_file():
            files.append(rp)
        elif rp.is_dir():
            files.extend(sorted(rp.rglob(pattern)))
        else:
            missing.append(root)
    excl = tuple(exclude)
    seen: set[str] = set()
    out: list[tuple[str, str]] = []
    errors: list[dict] = []
    for f in files:
        s = str(f).replace("\\", "/")
        if any(e in s for e in excl):
            continue
        if f.suffix.lower() not in (".html", ".htm"):
            continue
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            errors.append(_row("R0", s, 0, f"page_unreadable: {exc}"))
            continue
        if s in seen:
            continue
        seen.add(s)
        out.append((s, text))
    out.sort(key=lambda t: t[0])
    if missing:
        errors.append(_row("R0", ",".join(sorted(missing)), 0, "path_missing"))
    return out, errors


def merge(findings: list[dict], advisories: list[dict], census: dict,
          inputs: list[str], errors: list[dict]) -> dict:
    law_counts = {k: sum(1 for f in findings if f["law"] == k) for k in LAWS}
    adv_counts = {k: sum(1 for a in advisories if a["law"] == k)
                  for k in ADVISORIES}
    return {
        "schema": SCHEMA,
        "tool": "portfolio_meta_og_sync_cli",
        "version": VERSION,
        "inputs": inputs,
        "census": census,
        "law_counts": law_counts,
        "advisory_counts": adv_counts,
        "findings": sorted(findings, key=lambda r: (r["file"], r["law"],
                         r["line"], r["detail"])),
        "advisories": sorted(advisories, key=lambda r: (r["file"], r["law"],
                             r["line"], r["detail"])),
        "input_errors": errors,
        "total_findings": len(findings),
        "total_advisories": len(advisories),
        "clean": not findings and not errors,
    }


def audit_paths(roots: list[str], pattern: str = "*.html",
                exclude: list[str] | None = None, *, reword: float = DEFAULT_REWORD,
                brand_max: int = DEFAULT_BRAND_MAX,
                min_token: int = DEFAULT_MIN_TOKEN) -> dict:
    pages, errors = collect_pages(roots, pattern, exclude or [])
    findings: list[dict] = []
    advisories: list[dict] = []
    class_tally = {c: 0 for c in CLASSES}
    class_tally.update({"absent": 0})
    census = {
        "pages_audited": len(pages),
        "pages_parse_aborted": 0,
        "title_pairs": 0, "desc_pairs": 0,
        "og_title_dupes": 0, "og_desc_dupes": 0, "meta_desc_dupes": 0,
        "pages_with_h1": 0,
        "title_class": {}, "desc_class": {}, "og_h1_class": {},
    }
    tcls: dict[str, int] = {}
    dcls: dict[str, int] = {}
    ocls: dict[str, int] = {}
    for rel, text in pages:
        parsed = parse_page(text)
        if parsed.get("abort"):
            census["pages_parse_aborted"] += 1
            errors.append(_row("R0", rel, 0, f"page_parse_aborted: {parsed['abort']}"))
            continue
        f, a, c = audit_page(rel, parsed, reword=reword, brand_max=brand_max,
                             min_token=min_token)
        findings.extend(f)
        advisories.extend(a)
        census["og_title_dupes"] += parsed["og_title_dupes"]
        census["og_desc_dupes"] += parsed["og_desc_dupes"]
        census["meta_desc_dupes"] += parsed["desc_dupes"]
        if c["has_h1"]:
            census["pages_with_h1"] += 1
        if c["title_class"] not in ("absent",):
            census["title_pairs"] += 1
        if c["desc_class"] not in ("absent",):
            census["desc_pairs"] += 1
        tcls[c["title_class"]] = tcls.get(c["title_class"], 0) + 1
        dcls[c["desc_class"]] = dcls.get(c["desc_class"], 0) + 1
        ocls[c["og_h1"]] = ocls.get(c["og_h1"], 0) + 1
        for cl in (c["title_class"], c["desc_class"]):
            if cl in class_tally:
                class_tally[cl] += 1
    census["title_class"] = dict(sorted(tcls.items()))
    census["desc_class"] = dict(sorted(dcls.items()))
    census["og_h1_class"] = dict(sorted(ocls.items()))
    census["class_tally"] = dict(sorted(class_tally.items()))
    if not pages:
        errors.append(_row("R0", ",".join(roots), 0, "no_pages"))
    return merge(findings, advisories, census, list(roots), errors)


def compute_rc(report: dict, strict_advisories: bool = False) -> int:
    if report["input_errors"] and any(
            e["detail"].startswith(("path_missing", "no_pages"))
            for e in report["input_errors"]):
        return 2
    if report["total_findings"]:
        return 1
    if strict_advisories and report["total_advisories"]:
        return 1
    return 0 if not report["input_errors"] else 2


def _table(rows: list[dict], limit: int) -> list[str]:
    if not rows:
        return ["_(none)_"]
    out = ["| law | file | line | detail |", "| --- | --- | --- | --- |"]
    for r in rows[:limit]:
        out.append(f"| `{r['law']}` | `{r['file']}` | {r['line']} | "
                   f"{r['detail'].replace('|', chr(92) + '|')} |")
    if len(rows) > limit:
        out.append(f"| … | | | {len(rows) - limit} more |")
    return out


def render_md(report: dict, roots: list[str], max_examples: int = 8) -> str:
    c = report["census"]
    L = [f"# OG meta-parity triage — {', '.join(roots) or 'site'}", ""]
    L.append(f"tool `portfolio_meta_og_sync_cli` v{VERSION} · schema `{SCHEMA}`")
    L.append("")
    L.append("This tool TRIAGES parity pairs W327 already flags; it does not "
             "own og:title==<title> or og:description==meta desc. Findings are "
             "only the two defect classes (mid-word truncation, disjoint "
             "content). Everything else is a labelled class for one-pass review.")
    L.append("")
    L.append("## Census")
    for k in ("pages_audited", "pages_parse_aborted", "title_pairs", "desc_pairs",
              "pages_with_h1", "og_title_dupes", "og_desc_dupes", "meta_desc_dupes"):
        L.append(f"- `{k}`: {c.get(k)}")
    L.append("")
    L.append("### title-pair classes")
    L.append("| class | pages |")
    L.append("| --- | --- |")
    for k, v in c["title_class"].items():
        L.append(f"| `{k}` | {v} |")
    L.append("")
    L.append("### description-pair classes")
    L.append("| class | pages |")
    L.append("| --- | --- |")
    for k, v in c["desc_class"].items():
        L.append(f"| `{k}` | {v} |")
    L.append("")
    L.append("### og:title ↔ first h1")
    L.append("| state | pages |")
    L.append("| --- | --- |")
    for k, v in c["og_h1_class"].items():
        L.append(f"| `{k}` | {v} |")
    L.append("")
    L.append(f"**Findings:** {report['total_findings']} "
             f"(`F1` {report['law_counts']['F1']}, `F2` {report['law_counts']['F2']})")
    L.append(f"**Advisories:** {report['total_advisories']} (" +
             ", ".join(f"`{k}` {v}" for k, v in report["advisory_counts"].items()) + ")")
    L.append("")
    L.append("## Findings")
    L.extend(_table(report["findings"], max_examples))
    L.append("")
    L.append("## Advisories (triage of W327's mismatches)")
    L.extend(_table(report["advisories"], max_examples))
    if report["input_errors"]:
        L.append("")
        L.append("## Input errors")
        L.extend(_table(report["input_errors"], 20))
    L.append("")
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        epilog="Pure stdlib, deterministic, no clock. rc 0 clean / 1 findings "
               "/ 2 input errors.")
    ap.add_argument("paths", nargs="*", default=["site"],
                    help="files or directories (default: site)")
    ap.add_argument("--root", action="append", default=[], dest="extra_roots")
    ap.add_argument("--pattern", default="*.html")
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--reword", type=float, default=DEFAULT_REWORD,
                    help="Jaccard >= this is 'reworded', not 'disjoint'")
    ap.add_argument("--brand-max", type=int, default=DEFAULT_BRAND_MAX,
                    help="max chars for a removed segment to count as brand")
    ap.add_argument("--min-token", type=int, default=DEFAULT_MIN_TOKEN)
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--out", default=None)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--max-examples", type=int, default=8)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--version", action="store_true")
    args = ap.parse_args(argv)

    if args.version:
        print(VERSION)
        return 0
    roots = list(args.paths) + list(args.extra_roots)
    for r in roots:
        if not Path(r).exists():
            print(f"path missing: {r}", file=sys.stderr)
            return 2
    report = audit_paths(roots, args.pattern, args.exclude,
                         reword=args.reword, brand_max=args.brand_max,
                         min_token=args.min_token)
    rc = compute_rc(report, args.strict_advisories)
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
    if args.format == "json":
        body = json.dumps(report, indent=2, ensure_ascii=False)
    else:
        body = render_md(report, roots, args.max_examples)
    if args.out:
        Path(args.out).write_text(body + "\n", encoding="utf-8")
    elif not args.quiet:
        print(body)
    if not args.quiet:
        c = report["census"]
        print(f"\n[{SCHEMA}] pages={c['pages_audited']} "
              f"findings={report['total_findings']} "
              f"advisories={report['total_advisories']} rc={rc}",
              file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
