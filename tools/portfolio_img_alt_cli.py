#!/usr/bin/env python3
"""portfolio_img_alt_cli.py — img ALT IN CONTEXT / CORPUS auditor (HTML -> MD/JSON).

W381 (mm4_ci_portfolio / neon_1_ci_portfolio, 2026-12-26). Pure stdlib,
deterministic, NO CLOCK. Schema ``l3-portfolio/img-alt-context/v1``.

WHY THIS TOOL EXISTS (sibling delta, verified by reading all five shipped
alt tools before designing a law):

  * ``tools/check_alt_text_quality.py`` (FT5 W364, schema
    ``l3-portfolio/alt-text-quality/v1``) owns the per-``<img>`` CONTENT axis:
    M1 alt_missing, M2 whitespace-only, G1 generic word, **G2 alt_filename
    (an alt ENDING IN an image extension)**, V1 >125 chars, R1 redundant
    "image of" prefix.
  * ``scripts/check_alt_text_quality.py`` owns Q1 missing, Q2 too_short,
    Q3 too_long, Q4 redundant prefix, **Q5 alt_is_filename**, **Q6
    alt_duplicate PER PAGE**, Q7 placeholder, D1 decorative, P1-P3 src
    resolution, M1-M3 declared-vs-intrinsic dimensions.
  * ``scripts/check_alt_coverage.py`` owns the strict coverage floor
    (non-empty descriptive alt + width/height, ``--allow-decorative``).
  * ``scripts/check_accessibility_labels.py`` (W326) owns alt PRESENCE.
  * ``scripts/portfolio_img_alt_quality_cli.py`` (W129) owns the CONTEXT
    axis: E1 link unnamed by image only, E2 ``aria-label``/``alt`` conflict,
    E3 generic alt inside a link, A1 ``aria-hidden`` carrying a name, A2 alt
    duplicating its ``<figcaption>``, A3 title-only name.

So "missing alt" and "alt IS a filename" are already owned FIVE TIMES OVER.
Re-emitting them would double-count. What the union structurally cannot see:

  1. A filename **leaked inside otherwise-prose alt**. Every existing
     filename law matches the alt as a WHOLE (Q5) or requires it to END in
     an extension (G2). ``alt="Poster frame of the rendered H3 hook clip
     agent-zombie-trace-hook-12s"`` is well-formed prose that ships the
     filename stem verbatim, and all five tools pass it. 23 such ``<img>``
     elements exist on this site today.
  2. A **corpus** property. Q6 is per page by construction, so two pages
     describing the same poster frame differently — or identically — is
     invisible. 22 sources on this site are described by 2+ different alt
     texts across pages, and 4 alt strings are duplicated across pages.

LAWS
  F1 alt_embeds_src_stem        the alt embeds its OWN ``src`` filename stem
                                VERBATIM, separators intact. The author
                                pasted the filename into prose; a screen
                                reader reads the slug aloud. Separator-
                                normalized matching is deliberately NOT used:
                                ``latency-by-model.png`` normalizes to
                                "latency by model", which is what an author
                                legitimately writes, so it false-positived.
                                An alt that IS a whole filename is B3
                                (census), because Q5/G2 already score it.
  F2 same_src_inconsistent_alt  one ``src`` described by 2+ different alt
                                texts across the corpus. The same image
                                cannot be two things; at least one page is
                                wrong, and neither page can tell.
  F3 cross_page_duplicate_alt   one normalized alt on 2+ DIFFERENT pages.
                                Q6 owns per-page duplication only.
  F4 alt_names_foreign_file     the alt names an image/video filename that is
                                not its own ``src`` — a copy-paste leftover
                                describing a different asset.

ADVISORIES (rc-neutral)
  B1 alt_missing                no ``alt`` attribute. CENSUS ONLY: M1/Q1/
                                coverage own this as an error.
  B2 alt_empty                  ``alt=""`` — the WCAG decorative marker.
                                Census only, never a finding.
  B3 alt_is_whole_filename      the alt IS a filename. CENSUS ONLY: Q5/G2 own
                                it; reported so the overlap stays auditable.
  B4 near_duplicate_alt         cross-page token Jaccard >= ``--near-dup``
                                (default 0.85) without being fold-equal.
                                Advisory: similar wording across pages is
                                weaker evidence than an exact duplicate.

BOUNDARY / OWNERSHIP
  * Missing, empty, generic, over-long, redundant-prefix and whole-filename
    alts are NEVER findings here — they are census rows, because five tools
    already score them.
  * ``aria-label`` / ``aria-hidden`` / ``<figcaption>`` conflicts are not
    re-derived (E1-E3/A1-A3 own them); ``aria-label`` is read only to skip an
    image whose name is authoritatively supplied elsewhere.
  * ``<script>`` / ``<style>`` bodies are CDATA to ``html.parser``, so an
    ``<img>`` inside a JS string literal is never counted. Comments produce
    no start-tag events, so commented-out images are never counted either.
  * An ``<img>`` with no ``src`` cannot be stem-compared and is counted in
    ``img_without_src`` rather than guessed at.

rc CONTRACT
  0 clean (findings empty; advisories rc-neutral)
  1 one or more findings
  2 collection problem (missing path, or a root that matched zero pages)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from fnmatch import fnmatch
from html.parser import HTMLParser
from pathlib import Path

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/img-alt-context/v1"

DEFAULT_NEAR_DUP = 0.85
DEFAULT_MIN_STEM = 8

LAWS = {
    "F1": ("alt_embeds_src_stem",
           "the alt embeds its own src filename stem — the author pasted the "
           "filename into prose, so a screen reader reads the slug aloud"),
    "F2": ("same_src_inconsistent_alt",
           "one src is described by two or more different alt texts across "
           "the corpus; the same image cannot be two things"),
    "F3": ("cross_page_duplicate_alt",
           "one normalized alt appears on two or more different pages (Q6 "
           "owns per-page duplication only)"),
    "F4": ("alt_names_foreign_file",
           "the alt names an image/video filename that is not its own src — "
           "a copy-paste leftover describing a different asset"),
}

ADVISORIES = {
    "B1": ("alt_missing",
           "no alt attribute (census only — M1/Q1/coverage own this)"),
    "B2": ("alt_empty",
           "alt=\"\" — the WCAG decorative marker (census only)"),
    "B3": ("alt_is_whole_filename",
           "the alt IS a filename (census only — Q5/G2 own this)"),
    "B4": ("near_duplicate_alt",
           "cross-page alt wording is token-similar but not identical"),
}

LAW_ORDER = ("F1", "F2", "F3", "F4", "B1", "B2", "B3", "B4")

_MEDIA_EXT = r"(?:png|jpe?g|gif|webp|avif|svg|bmp|mp4|webm|mov)"
_EXT_SUFFIX_RX = re.compile(rf"\.{_MEDIA_EXT}$", re.I)
_FILE_IN_TEXT_RX = re.compile(rf"[\w][\w.-]*\.{_MEDIA_EXT}", re.I)
# The alt as a WHOLE is one bare filename token: no spaces, no slash, no
# other prose around it. Anchored, unlike _EXT_SUFFIX_RX.
_BARE_FILENAME_RX = re.compile(rf"^[\w][\w.-]*\.{_MEDIA_EXT}$", re.I)
_TOKEN_RX = re.compile(r"[a-z0-9]+")
_WS_RX = re.compile(r"\s+")

STOPWORDS = frozenset("""
a an and are as at be by for from has have in is it its of on or that the
this to was were will with your you our their
""".split())


def normalize(value: str) -> str:
    """Collapse whitespace and strip. The display form."""
    return _WS_RX.sub(" ", value or "").strip()


def fold(value: str) -> str:
    """Casefolded normalized form — the F2/F3 grouping key."""
    return normalize(value).casefold()


def loose(value: str) -> str:
    """Alphanumeric-only fold: punctuation and separators collapse to one
    space, so ``agent-zombie-trace — Loop`` and ``Agent Zombie Trace Loop``
    compare equal. This is what makes F3 see a duplicate that differs only in
    slug-vs-title rendering."""
    return _WS_RX.sub(" ", re.sub(r"[^a-z0-9]+", " ", fold(value))).strip()


def tokens(value: str) -> frozenset[str]:
    """Content tokens (stopwords dropped) for the B4 Jaccard comparison."""
    return frozenset(t for t in _TOKEN_RX.findall(fold(value))
                     if t not in STOPWORDS)


def src_stem(src: str) -> str:
    """Filename of ``src`` with query/hash and media extension removed."""
    base = re.sub(r"[?#].*", "", src or "").strip().split("/")[-1]
    return _EXT_SUFFIX_RX.sub("", base)


def embeds_stem(alt: str, stem: str, min_stem: int = DEFAULT_MIN_STEM) -> bool:
    """True when ``alt`` contains ``stem`` VERBATIM — separators intact.

    Verbatim only, deliberately. A separator-normalized match is not
    evidence of anything: ``latency-by-model.png`` normalizes to
    "latency by model", which is exactly what an author legitimately
    writes as prose, so that variant false-positived on good alt text.
    A stem still carrying its ``-``/``_`` inside a sentence is a paste,
    and nothing else.

    Short stems are ignored: a stem like ``logo`` matching the word "logo"
    inside real prose is not a filename leak. ``min_stem`` is the guard.
    """
    if len(stem) < min_stem:
        return False
    verbatim = stem.casefold()
    return bool(verbatim) and verbatim in fold(alt)


class _ImgCollector(HTMLParser):
    """Every ``<img>`` start tag with its line number and attributes."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.imgs: list[tuple[int, dict[str, str]]] = []

    def handle_starttag(self, tag, attrs):
        if tag == "img":
            self.imgs.append((self.getpos()[0], {k.lower(): (v or "")
                                                 for k, v in attrs}))


class ImgFacts:
    """One ``<img>`` element."""

    __slots__ = ("rel", "line", "attrs", "alt", "src", "aria_label")

    def __init__(self, rel: str, line: int, attrs: dict[str, str]):
        self.rel = rel
        self.line = line
        self.attrs = attrs
        self.alt = attrs.get("alt")
        self.src = attrs.get("src", "")
        self.aria_label = attrs.get("aria-label", "")

    @property
    def has_alt(self) -> bool:
        return "alt" in self.attrs

    @property
    def alt_text(self) -> str:
        return normalize(self.alt or "")

    @property
    def descriptive(self) -> bool:
        return bool(self.alt_text)


def parse_page(rel: str, text: str) -> list[ImgFacts]:
    """Every ``<img>`` on the page. Never raises on malformed markup."""
    parser = _ImgCollector()
    try:
        parser.feed(text)
        parser.close()
    except Exception:  # pragma: no cover - html.parser is lenient
        pass
    return [ImgFacts(rel, line, attrs) for line, attrs in parser.imgs]


def _clip(value: str, width: int = 40) -> str:
    v = normalize(value)
    return v if len(v) <= width else v[:width - 1] + "…"


def _row(law: str, rel: str, line: int, detail: str) -> dict:
    return {"law": law, "file": rel, "line": line, "detail": detail}


def audit_page(rel: str, text: str,
               min_stem: int = DEFAULT_MIN_STEM) -> tuple[list[dict], list[dict], dict]:
    """Per-page laws (F1, F4) + advisories (B1-B3) + census."""
    findings: list[dict] = []
    advisories: list[dict] = []
    census = {
        "img": 0, "img_without_src": 0, "img_without_alt": 0,
        "img_alt_empty": 0, "img_alt_descriptive": 0,
        "img_alt_whole_filename": 0, "img_with_aria_label": 0,
        "img_stem_leak": 0,
    }
    for img in parse_page(rel, text):
        census["img"] += 1
        if not img.src:
            census["img_without_src"] += 1
        if img.aria_label:
            census["img_with_aria_label"] += 1

        if not img.has_alt:
            census["img_without_alt"] += 1
            advisories.append(_row("B1", rel, img.line,
                                   "no alt attribute (owned by M1/Q1 — "
                                   "census only here)"))
            continue
        if not img.alt_text:
            census["img_alt_empty"] += 1
            advisories.append(_row("B2", rel, img.line,
                                   'alt="" — decorative marker (census only)'))
            continue

        census["img_alt_descriptive"] += 1

        # B3 owns the alt that IS a bare filename token. Prose that merely
        # ENDS in a filename ("Chart from other-chart.png") is not that —
        # it is a foreign-file reference, which is F4's business.
        whole_filename = bool(_BARE_FILENAME_RX.match(img.alt_text))
        if whole_filename:
            census["img_alt_whole_filename"] += 1
            advisories.append(_row("B3", rel, img.line,
                                   f"the alt IS a filename ({_clip(img.alt_text)}) "
                                   "— owned by Q5/G2, census only here"))

        if not img.src or whole_filename:
            # A whole-filename alt trivially contains its own stem; F1 is
            # about a leak INSIDE prose, and Q5/G2 already own the former.
            continue

        stem = src_stem(img.src)
        if embeds_stem(img.alt_text, stem, min_stem):
            census["img_stem_leak"] += 1
            findings.append(_row("F1", rel, img.line,
                                 f"alt embeds its own src filename stem "
                                 f"'{stem}' — a screen reader reads the slug "
                                 f"aloud ({_clip(img.alt_text)})"))

        own = re.sub(r"[?#].*", "", img.src).casefold().split("/")[-1]
        for named in _FILE_IN_TEXT_RX.findall(img.alt_text):
            if named.casefold() != own:
                findings.append(_row("F4", rel, img.line,
                                     f"alt names '{named}' but the element's "
                                     f"own src is '{own}' — copy-paste "
                                     "leftover describing a different asset"))
    return findings, advisories, census


def corpus_findings(pages: list[tuple[str, list[ImgFacts]]],
                    near_dup: float = DEFAULT_NEAR_DUP
                    ) -> tuple[list[dict], list[dict]]:
    """F2 (one src, inconsistent alt), F3 (one alt, many pages), B4."""
    findings: list[dict] = []
    advisories: list[dict] = []

    # ---- F2: same src, differing alt texts -------------------------------
    by_src: dict[str, list[ImgFacts]] = {}
    for _, imgs in pages:
        for img in imgs:
            if img.src and img.descriptive:
                by_src.setdefault(img.src, []).append(img)
    for src, imgs in sorted(by_src.items()):
        variants: dict[str, list[ImgFacts]] = {}
        for img in imgs:
            variants.setdefault(fold(img.alt_text), []).append(img)
        if len(variants) > 1:
            for key, group in sorted(variants.items()):
                others = sorted({f"{o.rel}:{o.line}"
                                 for k, g in variants.items() if k != key
                                 for o in g})
                first = group[0]
                findings.append(_row(
                    "F2", first.rel, first.line,
                    f"src '{src}' is described {len(variants)} different ways "
                    f"across the corpus; this one ({_clip(first.alt_text)}) "
                    f"differs from {', '.join(others[:3])}"
                    + (f" +{len(others) - 3} more" if len(others) > 3 else "")))

    # ---- F3: same normalized alt on different pages ----------------------
    by_alt: dict[str, list[ImgFacts]] = {}
    for _, imgs in pages:
        for img in imgs:
            if img.descriptive:
                by_alt.setdefault(loose(img.alt_text), []).append(img)
    for key, imgs in sorted(by_alt.items()):
        distinct_pages = sorted({i.rel for i in imgs})
        if len(distinct_pages) > 1:
            owner = distinct_pages[0]
            for img in sorted(imgs, key=lambda i: (i.rel, i.line)):
                if img.rel == owner:
                    continue
                findings.append(_row(
                    "F3", img.rel, img.line,
                    f"alt is the same as on {owner} "
                    f"({len(distinct_pages)} pages share this description: "
                    f"{_clip(img.alt_text)}) — Q6 only sees per-page "
                    "duplication"))

    # ---- B4: cross-page near-duplicates (advisory) -----------------------
    unique: dict[str, ImgFacts] = {}
    for _, imgs in pages:
        for img in imgs:
            if img.descriptive:
                unique.setdefault(f"{img.rel}:{img.line}:{fold(img.alt_text)}",
                                  img)
    indexed = [(img, tokens(img.alt_text)) for img in unique.values()]
    indexed = [(i, t) for i, t in indexed if t]
    seen: set[tuple[str, str]] = set()
    for a in range(len(indexed)):
        img_a, tok_a = indexed[a]
        for b in range(a + 1, len(indexed)):
            img_b, tok_b = indexed[b]
            if img_a.rel == img_b.rel:
                continue  # per-page duplication is Q6's business
            if loose(img_a.alt_text) == loose(img_b.alt_text):
                continue  # already F3
            union = tok_a | tok_b
            if not union:
                continue
            sim = len(tok_a & tok_b) / len(union)
            if sim >= near_dup:
                pair = (img_a.rel, img_b.rel)
                if pair in seen:
                    continue
                seen.add(pair)
                advisories.append(_row(
                    "B4", img_b.rel, img_b.line,
                    f"alt is {sim:.2f} token-similar to {img_a.rel} "
                    f"(>= --near-dup {near_dup}) — similar wording across "
                    "pages, weaker evidence than an exact duplicate"))
    return findings, advisories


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
        if rp.is_file():
            cands = [rp]
        else:
            cands = []
            for pat in pats:
                cands.extend(sorted(rp.rglob(pat)))
            if not cands:
                errors.append(f"no pages matching {pattern} under: {root}")
        for cand in sorted(set(cands), key=str):
            if cand in seen or not cand.is_file():
                continue
            try:
                parts = (cand.relative_to(Path.cwd()).parts
                         if cand.is_relative_to(Path.cwd()) else cand.parts)
            except ValueError:
                parts = cand.parts
            if any(fnmatch(part, g) for part in parts for g in excludes):
                continue
            seen.add(cand)
            out.append(cand)
    return out, errors


def merge(findings: list[dict], advisories: list[dict],
          census: dict, collected: int, readable: int,
          errors: list[str]) -> dict:
    findings = sorted(findings, key=lambda r: (r["file"], r["line"],
                                               r["law"], r["detail"]))
    advisories = sorted(advisories, key=lambda r: (r["file"], r["line"],
                                                   r["law"], r["detail"]))
    counts = {code: sum(1 for r in findings + advisories if r["law"] == code)
              for code in LAW_ORDER}
    return {
        "schema": SCHEMA,
        "tool": "portfolio_img_alt_cli",
        "version": VERSION,
        "pages_collected": collected,
        "pages_readable": readable,
        "input_errors": list(errors),
        "census": census,
        "law_counts": counts,
        "findings": findings,
        "advisories": advisories,
    }


def audit_text(rel: str, text: str,
               min_stem: int = DEFAULT_MIN_STEM) -> dict:
    """Single-page convenience: per-page laws only (no corpus laws)."""
    findings, advisories, census = audit_page(rel, text, min_stem=min_stem)
    return merge(findings, advisories, census, collected=1, readable=1,
                 errors=[])


def audit_paths(roots: list[str], pattern: str = "*.html",
                excludes: list[str] | None = None,
                min_stem: int = DEFAULT_MIN_STEM,
                near_dup: float = DEFAULT_NEAR_DUP) -> dict:
    excludes = excludes or []
    paths, errors = collect_pages(roots, pattern, excludes)
    findings: list[dict] = []
    advisories: list[dict] = []
    census: dict[str, int] = {}
    pages: list[tuple[str, list[ImgFacts]]] = []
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
        page_f, page_a, page_c = audit_page(rel, text, min_stem=min_stem)
        findings.extend(page_f)
        advisories.extend(page_a)
        for k, v in page_c.items():
            census[k] = census.get(k, 0) + v
        pages.append((rel, parse_page(rel, text)))

    corpus_f, corpus_a = corpus_findings(pages, near_dup)
    findings.extend(corpus_f)
    advisories.extend(corpus_a)
    return merge(findings, advisories, census, collected=len(paths),
                 readable=readable, errors=errors)


def compute_rc(report: dict, strict_advisories: bool = False) -> int:
    if not report["pages_readable"]:
        return 2
    if report["findings"]:
        return 1
    if strict_advisories and report["advisories"]:
        return 1
    return 0


def _table(rows: list[dict], limit: int) -> list[str]:
    out = ["", "| law | file | line | detail |", "| --- | --- | --- | --- |"]
    for r in rows[:limit]:
        out.append(f"| `{r['law']}` | `{r['file']}` | {r['line']} | "
                   f"{r['detail']} |")
    if len(rows) > limit:
        out.append(f"| … | … | … | +{len(rows) - limit} more |")
    return out


def render_md(report: dict, roots: list[str], max_examples: int = 6) -> str:
    verdict = "FAIL" if report["findings"] else "PASS"
    lines = [f"# img alt-in-context audit — {' '.join(roots)}", "",
             f"tool `portfolio_img_alt_cli` v{report['version']} · "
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
        lines += _table(report["findings"], max_examples)
    if report["advisories"]:
        lines += ["", "## Advisories", ""]
        lines += _table(report["advisories"], max_examples)
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="portfolio_img_alt_cli",
        description="img alt-in-context auditor: filename leaks inside prose "
                    "alt, cross-page duplication, and one src described "
                    "inconsistently. Does not re-score missing/generic alt.")
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--root", action="append", default=[])
    ap.add_argument("--pattern", default="*.html")
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--min-stem", type=int, default=DEFAULT_MIN_STEM,
                    help="shortest src stem treated as a filename leak "
                         "(default 8; guards against 'logo' matching prose)")
    ap.add_argument("--near-dup", type=float, default=DEFAULT_NEAR_DUP)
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
                         min_stem=args.min_stem, near_dup=args.near_dup)
    rc = compute_rc(report, args.strict_advisories)
    rendered = (json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True)
                if args.format == "json"
                else render_md(report, roots, args.max_examples))
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True)
            + "\n", encoding="utf-8")
    if args.out:
        Path(args.out).write_text(rendered, encoding="utf-8")
    else:
        print(rendered)
    if not args.quiet:
        active = " ".join(f"{k}={v}" for k, v in report["law_counts"].items()
                          if v) or "clean"
        print(f"img-alt: pages {report['pages_readable']} "
              f"findings {len(report['findings'])} "
              f"advisories {len(report['advisories'])} · {active} · rc {rc}",
              file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
