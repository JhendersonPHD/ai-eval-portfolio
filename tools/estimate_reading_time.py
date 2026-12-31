#!/usr/bin/env python3
"""estimate_reading_time.py — Markdown reading-time & word-count badge
estimator (MD -> MD).

Schema: l3-portfolio/reading-time-badges/v1

Answers one question about a case-study DRAFT: what does the reading-time badge
on its card say, and does the draft earn it?

Divergence from ``scripts/check_case_study_reading_cards.py`` (W336, schema
``case-study-reading-cards/v1``): that auditor reads RENDERED ``site/*.html``
and charges a flat words-per-minute rate to everything — an image costs the
same as nothing, a 200-line code block costs exactly what its tokens weigh.
Both numbers are wrong in opposite directions for a draft, and both are
invisible once the page is HTML, because the renderer has already collapsed
images to ``<img>`` and code to ``<pre>``. This tool reads SOURCE Markdown,
where ``![alt](src)``, fences and table pipes are still visible, and prices
each element by what a reader actually does with it:

  * prose words   — read at ``--wpm`` (default 230, the midpoint of the
                    200-260 adult band W336 publishes, so the two tools agree
                    on any document that is pure prose);
  * code words    — counted separately and never folded into prose, because
                    reading code is not reading prose;
  * images        — Medium's published curve: 12s for the first image, 11s for
                    the second, one second less for each subsequent image, and
                    a flat 3s from the eleventh onward;
  * tables        — counted by their cell text, not their pipes or delimiter
                    row.

Exit codes: 0 clean, 2 findings, 1 usage-or-IO.
Deterministic: no clock, no RNG, no network.

Rounding is FLOOR (``minutes = int(seconds // 60)``), deliberately, and W2
exists because of it. Ceiling would make W2 unreachable — any non-empty
document would round up to at least "1 min read" — so the "0 min read" badge
could never be published and the law that forbids it would be dead code. Floor
matches what a reader experiences: a 40-second document reads as under a
minute, and a card that claims "1 min read" for it overstates. Code words cost
time at the same wpm as prose; the buckets stay separate only so W3 can report
the split, not to make code free.

Laws (findings, exit 2):
  W1 empty_document        0 prose words AND 0 code words. A card with no
                           body cannot carry a reading-time badge.
  W2 badge_rounds_to_zero  non-empty, but the badge would read "0 min read".
                           Never publish a zero-minute badge.
  W3 code_dominates_prose  code_words > prose_words. The badge describes a
                           document the reader will mostly NOT be reading.

Advisories (rc-neutral):
  A1 image_dominated       image seconds exceed half the total; the badge is
                           measuring pictures, not text.
  A2 headingless           no heading, so the card has no spine to badge.
  A3 wpm_out_of_band       --wpm outside the 200-260 adult band.
  A4 image_missing_alt     an image with empty alt text; a screen-reader user
                           gets nothing for the seconds the badge charges.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/reading-time-badges/v1"
DEFAULT_TITLE = "Reading-time badge estimate"

DEFAULT_WPM = 230
BAND_LO = 200
BAND_HI = 260

EXIT_CLEAN = 0
EXIT_USAGE = 1
EXIT_FINDINGS = 2

LAWS = ("W1", "W2", "W3")
ADVISORIES = ("A1", "A2", "A3", "A4")

FENCE_RE = re.compile(r"^[ ]{0,3}(?P<fence>`{3,}|~{3,})(?P<info>.*)$")
HEADING_RE = re.compile(r"^[ ]{0,3}(#{1,6})[ \t]+(.*?)[ \t]*#*[ \t]*$")
IMAGE_RE = re.compile(r"!\[(?P<alt>[^\[\]\n]*)\]\([^()\n]*\)")
INLINE_LINK_RE = re.compile(r"\[([^\[\]\n]*)\]\([^()\n]*\)")
REF_LINK_RE = re.compile(r"\[([^\[\]\n]*)\]\[[^\[\]\n]*\]")
REF_DEF_RE = re.compile(r"^[ ]{0,3}\[[^\[\]\n]*\]:[ \t]*\S")
FOOTNOTE_DEF_RE = re.compile(r"^[ ]{0,3}\[\^[^\^\[\]\s]+\]:")
FOOTNOTE_REF_RE = re.compile(r"\[\^[^\^\[\]\s]+\]")
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
CODE_SPAN_RE = re.compile(r"`+[^`\n]*`+")
BULLET_RE = re.compile(r"^[ ]{0,3}(?:[-*+]|\d+[.)])[ \t]+")
TABLE_DELIM_RE = re.compile(r"^[ ]{0,3}\|?[ \t]*:?-{2,}:?[ \t]*(\|[ \t]*:?-{2,}:?[ \t]*)*\|?[ \t]*$")
WORD_RE = re.compile(r"[^\W_]+(?:[-'’][^\W_]+)*", re.UNICODE)


def _fence_toggle(state: Optional[Tuple[str, int]], line: str) -> Tuple[bool, Optional[Tuple[str, int]]]:
    """Return ``(inside_fence_after, new_state)`` for one line."""
    match = FENCE_RE.match(line)
    if state is None:
        if match:
            marker = match.group("fence")
            return True, (marker[0], len(marker))
        return False, None
    char, length = state
    if (match and match.group("fence")[0] == char
            and len(match.group("fence")) >= length
            and not match.group("info").strip()):
        return False, None
    return True, state


def _clean_prose(line: str) -> str:
    """Strip the markup that is not words, leaving reader-visible text.

    An inline ``code span`` keeps its words: a reader reads ``pytest -q`` in a
    sentence. Only a FENCED block is priced as code rather than prose.
    """
    line = IMAGE_RE.sub(" ", line)          # alt text is not read as prose
    line = INLINE_LINK_RE.sub(lambda m: m.group(1), line)  # text, not URL
    line = REF_LINK_RE.sub(lambda m: m.group(1), line)    # [text][id] -> text
    line = FOOTNOTE_REF_RE.sub(" ", line)
    line = re.sub(r"^\s*>+\s?", " ", line)  # blockquote marker
    line = BULLET_RE.sub(" ", line)
    line = line.replace("|", " ")
    return line


def count_words(text: str) -> int:
    return len(WORD_RE.findall(text))


def image_seconds(images: int) -> int:
    """Medium's published curve: 12, 11, 10, ... 3 for the first ten images,
    then a flat 3 seconds each."""
    total = 0
    for index in range(1, images + 1):
        if index > 10:
            total += 3
        else:
            total += max(3, 13 - index)
    return total


def analyze_text(text: str, name: str = "draft.md",
                 wpm: int = DEFAULT_WPM) -> Dict[str, Any]:
    """Estimate one Markdown document. Pure function of ``(text, name, wpm)``."""
    prose = 0
    code_words = 0
    code_blocks = 0
    headings = 0
    images = 0
    missing_alt = 0

    state: Optional[Tuple[str, int]] = None
    in_code = False
    # Strip comments from the WHOLE document before splitting lines: a comment
    # spans lines, and per-line matching would leak every line but the first.
    # Done here, before fence handling, so a comment inside a fence also goes.
    text = HTML_COMMENT_RE.sub(" ", text)
    for raw in text.splitlines():
        line = raw.rstrip("\n")
        was_in_code = in_code
        in_code, state = _fence_toggle(state, line)
        if in_code and not was_in_code:
            code_blocks += 1
            continue
        if in_code:
            code_words += count_words(line)
            continue

        images += len(IMAGE_RE.findall(line))
        missing_alt += sum(1 for m in IMAGE_RE.finditer(line)
                           if not m.group("alt").strip())
        if HEADING_RE.match(line):
            headings += 1
        if FOOTNOTE_DEF_RE.match(line):
            # Checked before REF_DEF_RE, which also matches "[^1]: ..." and
            # would swallow every footnote definition as a link reference.
            # A footnote definition IS read; its [^label] marker is not.
            prose += count_words(FOOTNOTE_REF_RE.sub(" ", line))
            continue
        if REF_DEF_RE.match(line):
            continue
        if TABLE_DELIM_RE.match(line):
            continue
        prose += count_words(_clean_prose(line))

    seconds = (prose + code_words) / wpm * 60.0 + image_seconds(images)
    minutes = int(seconds // 60)

    return {
        "name": name,
        "prose_words": prose,
        "code_words": code_words,
        "code_blocks": code_blocks,
        "headings": headings,
        "images": images,
        "image_seconds": image_seconds(images),
        "seconds_total": seconds,
        "minutes": minutes,
        "badge": f"{minutes} min read",
        "images_missing_alt": missing_alt,
    }


def _laws_for(doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    if doc["prose_words"] == 0 and doc["code_words"] == 0:
        findings.append({
            "file": doc["name"], "line": 0, "law": "W1",
            "kind": "empty_document",
            "detail": "0 prose words and 0 code words: a card cannot carry a "
                      "reading-time badge",
        })
    elif doc["minutes"] == 0:
        findings.append({
            "file": doc["name"], "line": 0, "law": "W2",
            "kind": "badge_rounds_to_zero",
            "detail": f"{doc['prose_words']} prose word(s) rounds to "
                      f"{doc['seconds_total']:.2f}s, which would publish a "
                      f"'0 min read' badge",
        })
    if doc["code_words"] > doc["prose_words"]:
        findings.append({
            "file": doc["name"], "line": 0, "law": "W3",
            "kind": "code_dominates_prose",
            "detail": f"{doc['code_words']} code word(s) vs "
                      f"{doc['prose_words']} prose word(s): the badge "
                      f"describes a document the reader will mostly not read",
        })
    return findings


def _advisories_for(doc: Dict[str, Any], wpm: int) -> List[Dict[str, Any]]:
    advisories: List[Dict[str, Any]] = []
    if doc["seconds_total"] > 0 and doc["image_seconds"] * 2 > doc["seconds_total"]:
        advisories.append({
            "file": doc["name"], "line": 0, "advisory": "A1",
            "kind": "image_dominated",
            "detail": f"{doc['image_seconds']}s of image time is more than "
                      f"half of {doc['seconds_total']:.2f}s",
        })
    if doc["headings"] == 0 and (doc["prose_words"] or doc["code_words"]):
        advisories.append({
            "file": doc["name"], "line": 0, "advisory": "A2",
            "kind": "headingless",
            "detail": "no heading: the card has no spine to badge",
        })
    if not BAND_LO <= wpm <= BAND_HI:
        advisories.append({
            "file": doc["name"], "line": 0, "advisory": "A3",
            "kind": "wpm_out_of_band",
            "detail": f"--wpm {wpm} is outside the {BAND_LO}-{BAND_HI} adult "
                      f"reading band",
        })
    if doc["images_missing_alt"]:
        advisories.append({
            "file": doc["name"], "line": 0, "advisory": "A4",
            "kind": "image_missing_alt",
            "detail": f"{doc['images_missing_alt']} image(s) have empty alt "
                      f"text yet still cost badge seconds",
        })
    return advisories


def analyze_files(documents: Dict[str, str],
                  wpm: int = DEFAULT_WPM) -> Dict[str, Any]:
    """Estimate several documents, merged into one deterministic report."""
    docs: List[Dict[str, Any]] = []
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    for name in sorted(documents):
        doc = analyze_text(documents[name], name, wpm)
        docs.append(doc)
        findings.extend(_laws_for(doc))
        advisories.extend(_advisories_for(doc, wpm))
    findings.sort(key=lambda f: (f["file"], f["law"], f["kind"]))
    advisories.sort(key=lambda a: (a["file"], a["advisory"], a["kind"]))
    return {
        "schema": SCHEMA,
        "wpm": wpm,
        "documents": docs,
        "findings": findings,
        "advisories": advisories,
        "exit_code": EXIT_FINDINGS if findings else EXIT_CLEAN,
    }


def render_markdown(report: Dict[str, Any], title: Optional[str] = None) -> str:
    out: List[str] = []
    out.append(f"# {title or DEFAULT_TITLE} — {len(report['documents'])} file(s)")
    out.append("")
    out.append(f"_Schema: {report['schema']} · {report['wpm']} wpm_")
    out.append("")
    out.append("## Badges")
    out.append("")
    out.append("| File | Badge | Prose | Code | Images | Image s | Total s |")
    out.append("|------|-------|------:|-----:|-------:|--------:|--------:|")
    for d in report["documents"]:
        out.append(f"| {d['name']} | {d['badge']} | {d['prose_words']} | "
                   f"{d['code_words']} | {d['images']} | {d['image_seconds']} | "
                   f"{d['seconds_total']:.2f} |")
    out.append("")
    out.append("## Findings")
    out.append("")
    if not report["findings"]:
        out.append("_None._")
    else:
        out.append("| File | Law | Kind | Detail |")
        out.append("|------|-----|------|--------|")
        for f in report["findings"]:
            out.append(f"| {f['file']} | {f['law']} | {f['kind']} | "
                       f"{f['detail']} |")
    out.append("")
    out.append("## Advisories")
    out.append("")
    if not report["advisories"]:
        out.append("_None._")
    else:
        out.append("| File | Advisory | Kind | Detail |")
        out.append("|------|----------|------|--------|")
        for a in report["advisories"]:
            out.append(f"| {a['file']} | {a['advisory']} | {a['kind']} | "
                       f"{a['detail']} |")
    out.append("")
    out.append(f"_Total: {len(report['findings'])} finding(s), "
               f"{len(report['advisories'])} advisory(ies)._")
    out.append("")
    return "\n".join(out)


def render_json(report: Dict[str, Any], title: Optional[str] = None) -> str:
    payload = dict(report)
    if title:
        payload["title"] = title
    return json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="estimate_reading_time.py",
        description="Estimate reading-time badges for Markdown drafts.")
    parser.add_argument("paths", nargs="+", metavar="MD",
                        help="Markdown draft(s) to estimate")
    parser.add_argument("--wpm", type=int, default=DEFAULT_WPM,
                        help=f"prose words per minute (default {DEFAULT_WPM})")
    parser.add_argument("--json", action="store_true",
                        help="emit JSON instead of Markdown")
    parser.add_argument("--out", metavar="PATH", help="write the report here")
    parser.add_argument("--title", metavar="TEXT", help="override the H1 title")
    parser.add_argument("--quiet", action="store_true",
                        help="suppress stdout (implies --out)")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return EXIT_USAGE if exc.code else EXIT_CLEAN

    if args.wpm <= 0:
        print(f"estimate_reading_time.py: --wpm must be positive, got {args.wpm}",
              file=sys.stderr)
        return EXIT_USAGE

    documents: Dict[str, str] = {}
    for raw in args.paths:
        path = Path(raw)
        try:
            documents[path.name] = path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"estimate_reading_time.py: cannot read {path}: {exc}",
                  file=sys.stderr)
            return EXIT_USAGE

    report = analyze_files(documents, wpm=args.wpm)
    rendered = (render_json(report, args.title) if args.json
                else render_markdown(report, args.title))

    if args.out:
        out_path = Path(args.out)
        try:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(rendered, encoding="utf-8")
        except OSError as exc:
            print(f"estimate_reading_time.py: cannot write {out_path}: {exc}",
                  file=sys.stderr)
            return EXIT_USAGE

    if not args.quiet:
        sys.stdout.write(rendered)

    return report["exit_code"]


if __name__ == "__main__":  # pragma: no cover - CLI entry
    sys.exit(main())
