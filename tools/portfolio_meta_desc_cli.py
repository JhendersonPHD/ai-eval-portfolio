#!/usr/bin/env python3
"""portfolio_meta_desc_cli.py — meta-description SURFACE AUDITOR (HTML -> MD/JSON).

W380 (mm4_ci_portfolio / neon_1_ci_portfolio, 2026-12-26). Pure stdlib,
deterministic, NO CLOCK. Schema ``l3-portfolio/meta-desc/v1``.

WHY THIS TOOL EXISTS (sibling delta, verified against the shipped linters):

  * ``check_meta_completeness.py`` (W205-era) owns **M2**: per-page
    ``meta[name=description]`` presence + a hard ``[50,165]`` length band.
    It reads exactly ONE tag per page (``_find`` returns the first regex
    match) and scores nothing else.
  * ``check_og_card_lengths.py`` owns **L2**: ``og:description`` / ``twitter:description``
    per-platform length caps.
  * ``check_og_card.py`` owns **D1/D2**: og:description presence + 160 cap.

  None of them does the three things this tool does:

  1. **Cross-page uniqueness.** Google Search Central: "Identical or similar
     descriptions on every page of a site aren't helpful... create unique
     descriptions for each page" and "A good meta description is short,
     unique to one particular page". Uniqueness is a CORPUS property; a
     per-page linter structurally cannot see it.
  2. **Cross-surface consistency.** A page can carry the same text three
     times — ``meta[name=description]``, ``og:description``, and a JSON-LD
     ``"description"`` member (133/147 site pages carry the JSON-LD form).
     When those drift, a search snippet, a social card and a rich result
     describe the same page differently. No sibling compares surfaces.
  3. **Keyword presence.** Nothing in ``tools/`` scores whether a
     description actually contains the page's subject terms.

LENGTH IS ADVISORY, NOT A LAW. Google: "There's no limit on how long a meta
description can be, but the snippet is truncated in Google Search results as
needed". The site median is 253 chars — a hard length FAIL would contradict
the primary source, so over-length surfaces are reported as an ``A2``
truncation advisory and never as a finding.

LAWS
  D1 ``duplicate_across_pages``    the same normalized description on 2+ pages.
                                   Corpus-level; the second and later pages are
                                   reported, the first is the "owner".
  D2 ``near_duplicate_across_pages``  two descriptions whose token Jaccard
                                   similarity is >= --near-dup (default 0.85)
                                   but not identical — the "similar
                                   descriptions" half of the Google guidance.
  D3 ``surface_disagreement``      two description surfaces on ONE page whose
                                   text genuinely diverges. A surface that is
                                   a TRUNCATION-STYLE VARIANT of another (one
                                   contains the other, or they share the first
                                   --derived-prefix chars) is intentional
                                   editorial shortening — the site ships
                                   ``og:description`` as a shorter social cut
                                   on 100 of 147 pages — and is NOT flagged.
                                   Only divergent copy is: 73 real site pages
                                   ship a JSON-LD description that describes a
                                   different subject than the meta description.
  D4 ``multi_description_tag``     2+ ``meta[name=description]`` on one page;
                                   crawlers take the first and ignore the rest.
  D5 ``empty_description``         a description surface that exists but whose
                                   content is empty/whitespace-only.

ADVISORIES
  A1 ``missing_description``       no ``meta[name=description]`` at all.
  A2 ``truncation_risk``           a surface longer than --soft-max (default
                                   160) — Google's snippet truncates; NOT a
                                   violation, per the primary source.
  A3 ``keyword_absent``            none of the --keyword terms appear in the
                                   description (only when --keyword is given).
  A4 ``no_terminal_punctuation``   the description does not end in . ! ? —
                                   reads as truncated boilerplate.
  A5 ``og_missing``                no ``og:description`` (og presence itself is
                                   check_og_card D1's job; this is census +
                                   consistency context only).

BOUNDARY / OWNERSHIP
  * Length bands are NOT scored (M2/L2/D2 own them); length appears only as
    the A2 truncation advisory, which is rc-neutral.
  * ``og:description`` / ``twitter:description`` presence is NOT scored (D1/M3
    own it); they are read only for the D3 cross-surface comparison.
  * JSON-LD is read for a top-level-ish ``description`` string in any object
    of any ``application/ld+json`` block; unparseable blocks are counted, never
    crashed on.
  * ``<script>``/``<template>``/``<noscript>`` subtrees are skipped for the
    meta scan, but ``application/ld+json`` blocks are read by design.

rc CONTRACT
  0 clean (findings empty, advisories rc-neutral)
  1 one or more findings
  2 collection problem (missing path, or a root that matched zero pages)
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from fnmatch import fnmatch
from pathlib import Path

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/meta-desc/v1"

DEFAULT_SOFT_MAX = 160
DEFAULT_NEAR_DUP = 0.85
DEFAULT_DERIVED_PREFIX = 60
NEAR_DUP_CEILING = 1.0  # anything >= 1.0 collapses into D1 (exact)

LAWS = {
    "D1": ("duplicate_across_pages",
           "same normalized description on two or more pages; only one can "
           "rank as the canonical snippet"),
    "D2": ("near_duplicate_across_pages",
           "descriptions are token-similar (>= --near-dup) but not identical"),
    "D3": ("surface_disagreement",
           "two description surfaces on one page carry different text"),
    "D4": ("multi_description_tag",
           "two or more meta[name=description] tags on one page"),
    "D5": ("empty_description",
           "a description surface exists but its content is empty"),
}

ADVISORIES = {
    "A1": ("missing_description", "no meta[name=description] on the page"),
    "A2": ("truncation_risk",
           "a description surface exceeds --soft-max and may be truncated in "
           "SERP; advisory only (Google sets no hard length limit)"),
    "A3": ("keyword_absent", "none of the --keyword terms appear"),
    "A4": ("no_terminal_punctuation",
           "description does not end in . ! ?"),
    "A5": ("og_missing", "no og:description on the page"),
}

LAW_ORDER = ("D1", "D2", "D3", "D4", "D5",
             "A1", "A2", "A3", "A4", "A5")

_TOKEN_RX = re.compile(r"[a-z0-9]+")
_WS_RX = re.compile(r"\s+")
_META_RX = re.compile(r"<meta\b[^>]*>", re.I)
_ATTR_RX = re.compile(r"""([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*
                          (?:"([^"]*)"|'([^']*)'|([^\s>]+))""", re.X)
_LD_RX = re.compile(
    r"<script\b[^>]*application/ld\+json[^>]*>(.*?)</script\s*>",
    re.I | re.S)
_SKIP_RX = re.compile(
    r"<(script|template|noscript)\b[^>]*>.*?</\1\s*>", re.I | re.S)

STOPWORDS = frozenset("""
a an and are as at be by for from has have in is it its of on or that the
this to was were will with your you our their
""".split())


def normalize(value: str) -> str:
    """Entity-decode, collapse whitespace, strip. The comparison key."""
    return _WS_RX.sub(" ", html.unescape(value)).strip()


def fold(value: str) -> str:
    """Casefolded normalized form — the D1/D2 grouping key."""
    return normalize(value).casefold()


def tokens(value: str) -> frozenset[str]:
    """Content tokens (stopwords dropped) for the D2 Jaccard comparison."""
    return frozenset(t for t in _TOKEN_RX.findall(fold(value))
                     if t not in STOPWORDS)


def _attrs(tag: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for m in _ATTR_RX.finditer(tag):
        raw = m.group(2)
        if raw is None:
            raw = m.group(3)
        if raw is None:
            raw = m.group(4)
        out[m.group(1).lower()] = html.unescape(raw or "")
    return out


def _line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


class PageFacts:
    """Every description surface on one page."""

    __slots__ = ("rel", "meta_descs", "og_descs", "twitter_descs",
                 "jsonld_descs", "ld_blocks", "ld_unparseable",
                 "primary_text", "primary_line")

    def __init__(self, rel: str):
        self.rel = rel
        self.meta_descs: list[tuple[str, int]] = []
        self.og_descs: list[tuple[str, int]] = []
        self.twitter_descs: list[tuple[str, int]] = []
        self.jsonld_descs: list[tuple[str, int]] = []
        self.ld_blocks = 0
        self.ld_unparseable = 0
        self.primary_text = ""
        self.primary_line = 1

    @property
    def primary(self) -> str:
        """The canonical per-page description: first meta, else first og."""
        if self.meta_descs:
            return self.meta_descs[0][0]
        if self.og_descs:
            return self.og_descs[0][0]
        return ""


def _jsonld_descriptions(block: str) -> list[str]:
    """Every ``description`` string in a JSON-LD block, any nesting depth.

    Empty/whitespace values are INCLUDED: a surface that exists but carries
    no text is a D5 finding, so dropping it here would hide the defect.
    """
    try:
        data = json.loads(block)
    except (ValueError, TypeError):
        return []
    out: list[str] = []
    stack = [data]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            val = node.get("description")
            if isinstance(val, str):
                out.append(val)
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
    return out


def parse_page(rel: str, text: str) -> PageFacts:
    """One pass over the source. Deterministic; never raises on malformed."""
    facts = PageFacts(rel)

    # JSON-LD first (blocks are stripped from the meta scan below).
    for m in _LD_RX.finditer(text):
        facts.ld_blocks += 1
        block = m.group(1)
        descs = _jsonld_descriptions(block)
        if not descs:
            try:
                json.loads(block)
            except (ValueError, TypeError):
                facts.ld_unparseable += 1
        line = _line_of(text, m.start())
        for d in descs:
            facts.jsonld_descs.append((d, line))

    stripped = _SKIP_RX.sub(lambda m: " " * len(m.group(0)), text)
    for m in _META_RX.finditer(stripped):
        attrs = _attrs(m.group(0))
        name = attrs.get("name", "").strip().lower()
        prop = attrs.get("property", "").strip().lower()
        if "content" not in attrs:
            continue
        content = attrs["content"]
        line = _line_of(text, m.start())
        if name == "description":
            facts.meta_descs.append((content, line))
        elif prop == "og:description" or name == "og:description":
            facts.og_descs.append((content, line))
        elif name == "twitter:description":
            facts.twitter_descs.append((content, line))

    # Single canonical surface per page, for the corpus laws.
    facts.primary_text = facts.primary
    if facts.meta_descs:
        facts.primary_line = facts.meta_descs[0][1]
    elif facts.og_descs:
        facts.primary_line = facts.og_descs[0][1]
    return facts


class PageAudit:
    """Per-page findings + advisories + census."""

    __slots__ = ("rel", "findings", "advisories", "census",
                 "primary_text", "primary_line")

    def __init__(self, rel: str):
        self.rel = rel
        self.findings: list[dict] = []
        self.advisories: list[dict] = []
        self.primary_text = ""
        self.primary_line = 1
        self.census = {
            "pages": 1,
            "meta_desc": 0,
            "og_desc": 0,
            "twitter_desc": 0,
            "jsonld_desc": 0,
            "ld_blocks": 0,
            "ld_unparseable": 0,
            "multi_meta_pages": 0,
            "surface_disagreements": 0,
        }

    def add(self, law: str, line: int, detail: str) -> None:
        row = {"law": law, "file": self.rel, "line": line,
               "detail": detail}
        if law in LAWS:
            self.findings.append(row)
        else:
            self.advisories.append(row)

    def result(self) -> dict:
        return {"file": self.rel, "findings": self.findings,
                "advisories": self.advisories, "census": dict(self.census)}


def _clip(value: str, width: int = 40) -> str:
    v = normalize(value)
    return v if len(v) <= width else v[:width - 1] + "…"


def derived_variant(a: str, b: str, prefix: int = DEFAULT_DERIVED_PREFIX) -> bool:
    """True when one surface is an intentional shortening of the other.

    Editorial practice (and this site): ``og:description`` / ``twitter:description``
    are shorter cuts of the ``meta`` description, and a cut lands wherever the
    copy ran out — including before the sentence's terminal punctuation. So
    the containment test is TOKEN-PREFIX, not raw substring: "Alpha beta
    gamma." is a truncation of "Alpha beta gamma delta epsilon." even though
    neither string contains the other.

    Two surfaces also agree when they share the first ``prefix`` characters
    of the shorter one; ``prefix=0`` disables that clause (containment and
    the word-prefix clause always apply).
    """
    a_f, b_f = fold(a), fold(b)
    if not a_f or not b_f:
        return True
    if a_f in b_f or b_f in a_f:
        return True
    a_w, b_w = _TOKEN_RX.findall(a_f), _TOKEN_RX.findall(b_f)
    if not a_w or not b_w:
        return False
    short, long = sorted((a_w, b_w), key=len)
    if long[:len(short)] == short:
        return True
    if prefix <= 0:
        return False
    n = min(len(a_f), len(b_f), prefix)
    return n > 0 and a_f[:n] == b_f[:n]


def audit_page(rel: str, text: str,
               keywords: list[str] | None = None,
               soft_max: int = DEFAULT_SOFT_MAX,
               derived_prefix: int = DEFAULT_DERIVED_PREFIX) -> PageAudit:
    """All per-page laws (D3/D4/D5 + A1-A5). Corpus laws are added later."""
    aud = PageAudit(rel)
    p = parse_page(rel, text)
    aud.primary_text = p.primary_text
    aud.primary_line = p.primary_line

    aud.census["meta_desc"] = len(p.meta_descs)
    aud.census["og_desc"] = len(p.og_descs)
    aud.census["twitter_desc"] = len(p.twitter_descs)
    aud.census["jsonld_desc"] = len(p.jsonld_descs)
    aud.census["ld_blocks"] = p.ld_blocks
    aud.census["ld_unparseable"] = p.ld_unparseable

    # ---- A1 / D4 / D5 over the meta surface -------------------------------
    if not p.meta_descs:
        aud.add("A1", 1, "no meta[name=description] on the page")
    if len(p.meta_descs) > 1:
        aud.census["multi_meta_pages"] += 1
        lines = ", ".join(str(ln) for _, ln in p.meta_descs)
        aud.add("D4", p.meta_descs[1][1],
                f"{len(p.meta_descs)} meta[name=description] tags (lines "
                f"{lines}) — crawlers take the first and ignore the rest")

    for surface, rows in (("meta", p.meta_descs),
                          ("og:description", p.og_descs),
                          ("twitter:description", p.twitter_descs),
                          ("JSON-LD", p.jsonld_descs)):
        for raw, line in rows:
            if not normalize(raw):
                aud.add("D5", line,
                        f"{surface} description content is empty or "
                        "whitespace-only")

    # ---- A5 og presence (census context; D1/M3 own the law) ---------------
    if not p.og_descs:
        aud.add("A5", 1, "no og:description on the page")

    # ---- D3 cross-surface disagreement ------------------------------------
    # Two surfaces AGREE when they share a value OR when one is a
    # truncation-style variant of the other. Comparing first-values only
    # produced false positives on pages where a later JSON-LD description
    # matched meta exactly; ignoring derived variants removed the 100 pages
    # that intentionally ship a shorter og:description.
    surface_sets: list[tuple[str, list[str], list[int]]] = []
    for label, rows in (("meta", p.meta_descs),
                        ("og:description", p.og_descs),
                        ("JSON-LD", p.jsonld_descs)):
        vals = [fold(v) for v, _ in rows if normalize(v)]
        if vals:
            surface_sets.append((label, vals,
                                 [len(normalize(v)) for v, _ in rows
                                  if normalize(v)]))
    divergent: list[tuple[str, str]] = []
    for i, (label_a, vals_a, _) in enumerate(surface_sets):
        for label_b, vals_b, _ in surface_sets[i + 1:]:
            if not any(derived_variant(x, y, derived_prefix)
                       for x in vals_a for y in vals_b):
                divergent.append((label_a, label_b))
    if divergent:
        aud.census["surface_disagreements"] += 1
        names = ", ".join(f"{a}↔{b}" for a, b in divergent)
        lens = "; ".join(f"{label}={max(lens)}c"
                         for label, _, lens in surface_sets)
        aud.add("D3", (p.meta_descs[0][1] if p.meta_descs
                       else p.og_descs[0][1] if p.og_descs
                       else p.jsonld_descs[0][1]),
                f"description surfaces carry genuinely different copy "
                f"({names}; {lens}) — a search snippet, a social card and a "
                "rich result would describe this page differently")

    # ---- A2 truncation + A4 punctuation + A3 keywords ---------------------
    for surface, rows in (("meta", p.meta_descs),
                          ("og:description", p.og_descs),
                          ("JSON-LD", p.jsonld_descs)):
        for raw, line in rows:
            val = normalize(raw)
            if not val:
                continue
            if len(val) > soft_max:
                aud.add("A2", line,
                        f"{surface} description is {len(val)} chars > "
                        f"--soft-max {soft_max} — Google truncates the "
                        "snippet, so the tail is invisible (advisory: there "
                        "is no hard length limit)")
            if val[-1] not in ".!?":
                aud.add("A4", line,
                        f"{surface} description does not end in . ! ? — "
                        f"reads as truncated boilerplate (…{_clip(val[-30:], 30)})")

    kws = [k.strip() for k in (keywords or []) if k.strip()]
    if kws:
        primary = fold(p.primary)
        if primary and not any(fold(k) in primary for k in kws):
            aud.add("A3", p.meta_descs[0][1] if p.meta_descs else 1,
                    f"none of the {len(kws)} --keyword terms appear in the "
                    f"description ({_clip(p.primary)})")
    return aud


def _corpus_findings(page_rows: list[tuple[str, str, int]],
                     near_dup: float) -> list[dict]:
    """page_rows = [(rel, primary_text, line)] for pages with a description."""
    rows: list[dict] = []

    by_fold: dict[str, list[tuple[str, str, int]]] = {}
    for rel, text, line in page_rows:
        by_fold.setdefault(fold(text), []).append((rel, text, line))
    for key, group in sorted(by_fold.items()):
        if len(group) > 1:
            owner = group[0][0]
            for rel, text, line in group[1:]:
                rows.append({
                    "law": "D1", "file": rel, "line": line,
                    "detail": (f"description is identical to {owner} "
                               f"({len(group)} pages share it: "
                               f"{_clip(text)}) — Google wants a unique "
                               "description per page")})

    # D2 near-duplicates (Jaccard over content tokens), exact pairs excluded.
    indexed = [(rel, tokens(text), text, line)
               for rel, text, line in page_rows]
    seen: set[tuple[str, str]] = set()
    for i in range(len(indexed)):
        rel_a, tok_a, text_a, line_a = indexed[i]
        if not tok_a:
            continue
        for j in range(i + 1, len(indexed)):
            rel_b, tok_b, text_b, line_b = indexed[j]
            if not tok_b:
                continue
            if fold(text_a) == fold(text_b):
                continue  # already D1
            union = tok_a | tok_b
            if not union:
                continue
            sim = len(tok_a & tok_b) / len(union)
            if sim >= near_dup:
                pair = (rel_a, rel_b)
                if pair in seen:
                    continue
                seen.add(pair)
                rows.append({
                    "law": "D2", "file": rel_b, "line": line_b,
                    "detail": (f"description is {sim:.2f} token-similar to "
                               f"{rel_a} (>= --near-dup {near_dup}) — "
                               "Google flags 'similar descriptions' as "
                               "boilerplate")})
    rows.sort(key=lambda r: (r["file"], r["line"], r["law"], r["detail"]))
    return rows


def audit_text(rel: str, text: str,
               keywords: list[str] | None = None,
               soft_max: int = DEFAULT_SOFT_MAX,
               derived_prefix: int = DEFAULT_DERIVED_PREFIX) -> dict:
    """Single-page convenience: per-page laws only (no corpus laws)."""
    aud = audit_page(rel, text, keywords=keywords, soft_max=soft_max,
                     derived_prefix=derived_prefix)
    return merge_pages([aud.result()], collected=1, readable=1)


def merge_pages(pages: list[dict], collected: int = 0,
                readable: int = 0, errors: list[str] | None = None) -> dict:
    findings = [f for pg in pages for f in pg["findings"]]
    advisories = [a for pg in pages for a in pg["advisories"]]
    census = {k: 0 for k in PageAudit("").census}
    for pg in pages:
        for k, v in pg["census"].items():
            census[k] += v
    law_counts = {code: sum(1 for f in findings + advisories
                            if f["law"] == code) for code in LAW_ORDER}
    findings.sort(key=lambda f: (f["file"], f["line"], f["law"], f["detail"]))
    advisories.sort(key=lambda f: (f["file"], f["line"], f["law"],
                                   f["detail"]))
    return {
        "schema": SCHEMA,
        "tool": "portfolio_meta_desc_cli",
        "version": VERSION,
        "pages_collected": collected,
        "pages_readable": readable,
        "input_errors": list(errors or []),
        "census": census,
        "law_counts": law_counts,
        "findings": findings,
        "advisories": advisories,
    }


def collect_pages(roots: list[str], pattern: str,
                  excludes: list[str]) -> tuple[list[Path], list[str]]:
    out: list[Path] = []
    errors: list[str] = []
    pats = [pattern] if pattern != "*.html" else ["*.html", "*.htm"]
    seen: set[Path] = set()

    for root in roots:
        rp = Path(root)
        if not rp.exists():
            errors.append(f"no such path: {root}")
            continue
        cands: list[Path] = []
        if rp.is_file():
            cands = [rp]
        else:
            for pat in pats:
                cands.extend(sorted(rp.rglob(pat)))
            if not cands:
                errors.append(f"no pages matching {pattern} under: {root}")
        for c in sorted(set(cands), key=lambda q: str(q)):
            if c in seen or not c.is_file():
                continue
            try:
                relparts = (c.relative_to(Path.cwd()).parts
                            if c.is_relative_to(Path.cwd()) else c.parts)
            except ValueError:
                relparts = c.parts
            if any(fnmatch(part, g) for part in relparts for g in excludes):
                continue
            seen.add(c)
            out.append(c)
    return out, errors


def audit_paths(roots: list[str], pattern: str = "*.html",
                excludes: list[str] | None = None,
                keywords: list[str] | None = None,
                soft_max: int = DEFAULT_SOFT_MAX,
                near_dup: float = DEFAULT_NEAR_DUP,
                derived_prefix: int = DEFAULT_DERIVED_PREFIX) -> dict:
    excludes = excludes or []
    paths, errors = collect_pages(roots, pattern, excludes)
    audits: list[PageAudit] = []
    page_rows: list[tuple[str, str, int]] = []
    readable = 0
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            errors.append(f"unreadable {path}: {exc.strerror or exc}")
            continue
        readable += 1
        try:
            rel = str(path.relative_to(Path.cwd()))
        except ValueError:
            rel = str(path)
        aud = audit_page(rel, text, keywords=keywords, soft_max=soft_max,
                         derived_prefix=derived_prefix)
        audits.append(aud)
        if normalize(aud.primary_text):
            page_rows.append((rel, aud.primary_text, aud.primary_line))

    results = [a.result() for a in audits]
    corpus = _corpus_findings(page_rows, near_dup)
    for row in corpus:
        for pg in results:
            if pg["file"] == row["file"]:
                pg["findings"].append(row)
                break
        else:
            results.append({"file": row["file"], "findings": [row],
                            "advisories": [],
                            "census": {k: 0 for k in PageAudit("").census}})
    return merge_pages(results, collected=len(paths), readable=readable,
                       errors=errors)


def compute_rc(report: dict, strict_advisories: bool = False) -> int:
    if not report["pages_readable"]:
        return 2
    if report["findings"]:
        return 1
    if strict_advisories and report["advisories"]:
        return 1
    return 0


def _law_rows(rows: list[dict], max_examples: int) -> list[str]:
    out = ["", "| law | file | line | detail |", "| --- | --- | --- | --- |"]
    for r in rows[:max_examples]:
        out.append(f"| `{r['law']}` | `{r['file']}` | {r['line']} | "
                   f"{r['detail']} |")
    if len(rows) > max_examples:
        out.append(f"| … | … | … | +{len(rows) - max_examples} more |")
    return out


def render_md(report: dict, roots: list[str],
              max_examples: int = 6) -> str:
    verdict = "FAIL" if report["findings"] else "PASS"
    lines = [f"# Meta-description audit — {' '.join(roots)}", "",
             f"tool `portfolio_meta_desc_cli` v{report['version']} · "
             f"schema `{report['schema']}`",
             f"- {verdict} findings: **{len(report['findings'])}** · "
             f"advisories: **{len(report['advisories'])}** · "
             f"rc {compute_rc(report)}",
             f"- pages: {report['pages_readable']}/"
             f"{report['pages_collected']} readable · with findings: "
             f"{len({f['file'] for f in report['findings']})}",
             "", "## Census", ""]
    for k, v in sorted(report["census"].items()):
        lines.append(f"- `{k}`: {v}")
    if report["input_errors"]:
        lines += ["", "## Input errors", ""]
        lines += [f"- {e}" for e in report["input_errors"]]
    if report["findings"]:
        lines += ["", "## Findings", ""]
        lines += _law_rows(report["findings"], max_examples)
    if report["advisories"]:
        lines += ["", "## Advisories", ""]
        lines += _law_rows(report["advisories"], max_examples)
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="portfolio_meta_desc_cli",
        description="Meta-description surface auditor (length advisories, "
                    "cross-page uniqueness, cross-surface consistency, "
                    "keyword presence).")
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--root", action="append", default=[])
    ap.add_argument("--pattern", default="*.html")
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--keyword", action="append", default=[],
                    help="repeatable term that should appear in the "
                         "description (enables A3)")
    ap.add_argument("--soft-max", type=int, default=DEFAULT_SOFT_MAX)
    ap.add_argument("--near-dup", type=float, default=DEFAULT_NEAR_DUP)
    ap.add_argument("--derived-prefix", type=int,
                    default=DEFAULT_DERIVED_PREFIX,
                    help="shared leading chars that mark one description "
                         "surface as a truncation-style variant of another "
                         "(D3); 0 disables the variant allowance")
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--out", default=None)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--max-examples", type=int, default=6)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--version", action="store_true")
    args = ap.parse_args(argv)
    if args.version:
        print(VERSION)
        return 0
    roots = list(args.paths) + list(args.root)
    if not roots:
        roots = [str(Path(__file__).resolve().parent.parent / "site")]
    report = audit_paths(roots, args.pattern, args.exclude,
                         keywords=args.keyword, soft_max=args.soft_max,
                         near_dup=args.near_dup,
                         derived_prefix=args.derived_prefix)
    rc = compute_rc(report, args.strict_advisories)
    rendered = (json.dumps(report, indent=2, ensure_ascii=False,
                           sort_keys=True)
                if args.format == "json"
                else render_md(report, roots, args.max_examples))
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(report, indent=2, ensure_ascii=False,
                       sort_keys=True) + "\n", encoding="utf-8")
    if args.out:
        Path(args.out).write_text(rendered, encoding="utf-8")
    else:
        print(rendered)
    if not args.quiet:
        c = report["law_counts"]
        active = " ".join(f"{k}={v}" for k, v in c.items() if v) or "clean"
        print(f"meta-desc: pages {report['pages_readable']} "
              f"findings {len(report['findings'])} "
              f"advisories {len(report['advisories'])} · {active} · rc {rc}",
              file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
