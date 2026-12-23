#!/usr/bin/env python3
"""W180 — case-study word-budget & skimmability checker (Markdown -> MD/JSON).

Audits Markdown case-study sources for the three properties a skim-reader
depends on: paragraph length, heading density, and visual-to-text cadence.
Unlike W177 (HTML, visible-text readability) this reads the SOURCE Markdown
that authors edit, so a wall of prose is caught before it is published.

Block model — the file is scanned line by line into ordered blocks:
  heading   ATX `#`..`######` (setext `===`/`---` underlines also count)
  paragraph any other non-blank run of lines, EXCLUDING list items,
            blockquotes, table rows and fenced code
  list      `-`/`*`/`+`/`1.` items (words counted, never P1-flagged)
  quote     `>` lines (words counted, never P1-flagged)
  table     `|` rows (a visual)
  code      ``` / ~~~ fenced span (a visual)
  visual    `![alt](src)`, `<video`, `<iframe`, `<picture`, `<img`

Words: markdown syntax is stripped first (inline code backticks, link
targets, emphasis markers, list bullets, leading `>`), then split on
whitespace. A "word" is a whitespace-delimited token containing at least one
alphanumeric character, so bare `--` / `|` / `*` separators do not count.

Laws — findings (rc=2):
  P1 paragraph_too_long — a paragraph longer than --max-paragraph-words
     (default 120); reported with word count, line, and a 60-char preview.
  H1 heading_density_low — words per heading above --words-per-heading
     (default 250), with at least one heading present. A file with ZERO
     headings raises H1 too (density is undefined; the wall is the defect).
  V1 visual_gap_too_long — more than --max-gap-words (default 300) prose
     words between consecutive visuals, or before the first visual, or
     after the last one (the trailing run counts; a page that ends in 400
     words of prose has the same cadence defect).

Advisory (rc-independent):
  A1 no_visuals — the file contains no visual block at all. Cadence cannot
     be judged, but absence is not a defect in a short note; kept visible.

Per-file card: word_count, paragraph_count, longest_paragraph_words,
heading_count, words_per_heading, visual_count, gaps (list), worst_gap.

Exit codes: 0 clean / 2 findings / 1 bad args or root.
Schema: l3-portfolio/case-study-skimmability/v1
Deterministic: no wall-clock field; findings sorted file -> law -> line.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/case-study-skimmability/v1"

ATX_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
SETEXT_RE = re.compile(r"^(=+|-+)\s*$")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
TABLE_RE = re.compile(r"^\s*\|")
LIST_RE = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)")
QUOTE_RE = re.compile(r"^\s*>")
IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)|<img\b|<video\b|<iframe\b|<picture\b", re.I)
MD_LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
INLINE_CODE_RE = re.compile(r"`[^`]*`")
HTML_TAG_RE = re.compile(r"<[^>]+>")
MARKER_RE = re.compile(r"[*_~#>]+")
WORD_RE = re.compile(r"[0-9A-Za-z]")


def count_words(text: str) -> int:
    """Whitespace tokens carrying at least one alphanumeric character."""
    stripped = INLINE_CODE_RE.sub(" ", text)
    stripped = IMAGE_RE.sub(" ", stripped)
    stripped = MD_LINK_RE.sub(r"\1", stripped)
    stripped = HTML_TAG_RE.sub(" ", stripped)
    stripped = MARKER_RE.sub(" ", stripped)
    return sum(1 for tok in stripped.split() if WORD_RE.search(tok))


def _visual_kind(text: str) -> str:
    low = text.lower()
    if "<video" in low:
        return "video"
    if "<iframe" in low:
        return "embed"
    return "image"


def scan_blocks(text: str) -> list[dict]:
    """Ordered block list: {kind, line, words, preview, visual}."""
    blocks: list[dict] = []
    lines = text.splitlines()
    i = 0
    n = len(lines)
    buf: list[str] = []
    buf_line = 0

    def flush() -> None:
        nonlocal buf
        if not buf:
            return
        joined = " ".join(s.strip() for s in buf)
        words = count_words(joined)
        if words:
            blocks.append(
                {
                    "kind": "paragraph",
                    "line": buf_line,
                    "words": words,
                    "preview": joined[:60],
                    "visual": False,
                }
            )
        buf = []

    while i < n:
        raw = lines[i]
        line_no = i + 1
        stripped = raw.strip()

        m_fence = FENCE_RE.match(raw)
        if m_fence:
            flush()
            fence = m_fence.group(1)
            j = i + 1
            while j < n and not lines[j].strip().startswith(fence):
                j += 1
            blocks.append(
                {"kind": "code", "line": line_no, "words": 0, "preview": "", "visual": True}
            )
            i = j + 1
            continue

        if not stripped:
            flush()
            i += 1
            continue

        m_atx = ATX_RE.match(raw)
        if m_atx:
            flush()
            blocks.append(
                {
                    "kind": "heading",
                    "line": line_no,
                    "words": count_words(m_atx.group(2)),
                    "preview": m_atx.group(2)[:60],
                    "visual": False,
                    "level": len(m_atx.group(1)),
                }
            )
            i += 1
            continue

        # setext underline promotes the buffered/previous plain line to a heading
        if SETEXT_RE.match(raw) and buf:
            joined = " ".join(s.strip() for s in buf)
            buf = []
            blocks.append(
                {
                    "kind": "heading",
                    "line": buf_line,
                    "words": count_words(joined),
                    "preview": joined[:60],
                    "visual": False,
                    "level": 1 if raw.strip()[0] == "=" else 2,
                }
            )
            i += 1
            continue

        if TABLE_RE.match(raw):
            flush()
            j = i
            while j < n and TABLE_RE.match(lines[j]):
                j += 1
            blocks.append(
                {"kind": "table", "line": line_no, "words": 0, "preview": "", "visual": True}
            )
            i = j
            continue

        if LIST_RE.match(raw) or QUOTE_RE.match(raw):
            flush()
            kind = "quote" if QUOTE_RE.match(raw) else "list"
            body = QUOTE_RE.sub(" ", raw) if kind == "quote" else LIST_RE.sub(" ", raw, count=1)
            blocks.append(
                {
                    "kind": kind,
                    "line": line_no,
                    "words": count_words(body),
                    "preview": body.strip()[:60],
                    "visual": False,
                }
            )
            i += 1
            continue

        if IMAGE_RE.search(raw):
            flush()
            blocks.append(
                {
                    "kind": _visual_kind(raw),
                    "line": line_no,
                    "words": count_words(IMAGE_RE.sub(" ", raw)),
                    "preview": stripped[:60],
                    "visual": True,
                }
            )
            i += 1
            continue

        if not buf:
            buf_line = line_no
        buf.append(raw)
        i += 1

    flush()
    return blocks


def analyse(path: Path, text: str, max_paragraph_words: int, words_per_heading: int,
            max_gap_words: int) -> dict:
    blocks = scan_blocks(text)
    paragraphs = [b for b in blocks if b["kind"] == "paragraph"]
    headings = [b for b in blocks if b["kind"] == "heading"]
    visuals = [b for b in blocks if b["visual"]]

    word_count = sum(b["words"] for b in blocks)
    heading_words = sum(b["words"] for b in headings)
    prose_words = word_count - heading_words

    findings: list[dict] = []
    advisories: list[dict] = []

    for b in paragraphs:
        if b["words"] > max_paragraph_words:
            findings.append(
                {
                    "law": "P1",
                    "name": "paragraph_too_long",
                    "line": b["line"],
                    "words": b["words"],
                    "detail": b["preview"],
                }
            )

    heading_count = len(headings)
    if heading_count == 0:
        findings.append(
            {
                "law": "H1",
                "name": "heading_density_low",
                "line": 1,
                "words": prose_words,
                "detail": "no headings in %d prose words" % prose_words,
            }
        )
    else:
        wph = prose_words / heading_count
        if wph > words_per_heading:
            findings.append(
                {
                    "law": "H1",
                    "name": "heading_density_low",
                    "line": headings[0]["line"],
                    "words": round(wph, 1),
                    "detail": "%.1f prose words per heading > %d" % (wph, words_per_heading),
                }
            )

    gaps: list[dict] = []
    running = 0
    start_line = 1
    for b in blocks:
        if b["visual"]:
            if running:
                gaps.append({"after_line": start_line, "before_line": b["line"], "words": running})
            running = 0
            start_line = b["line"]
        elif b["kind"] != "heading":
            if running == 0:
                start_line = b["line"]
            running += b["words"]
    if running:
        gaps.append({"after_line": start_line, "before_line": None, "words": running})

    for g in gaps:
        if g["words"] > max_gap_words:
            where = "trailing run" if g["before_line"] is None else "before line %d" % g["before_line"]
            findings.append(
                {
                    "law": "V1",
                    "name": "visual_gap_too_long",
                    "line": g["after_line"],
                    "words": g["words"],
                    "detail": "%d prose words %s" % (g["words"], where),
                }
            )

    if not visuals:
        advisories.append(
            {
                "law": "A1",
                "name": "no_visuals",
                "line": 1,
                "words": prose_words,
                "detail": "no image/table/code/video block",
            }
        )

    longest = max((b["words"] for b in paragraphs), default=0)
    return {
        "file": path.name,
        "word_count": word_count,
        "prose_words": prose_words,
        "paragraph_count": len(paragraphs),
        "longest_paragraph_words": longest,
        "heading_count": heading_count,
        "words_per_heading": round(prose_words / heading_count, 1) if heading_count else None,
        "visual_count": len(visuals),
        "gaps": gaps,
        "worst_gap_words": max((g["words"] for g in gaps), default=0),
        "findings": findings,
        "advisories": advisories,
    }


def build_report(cards: list[dict], max_paragraph_words: int, words_per_heading: int,
                 max_gap_words: int) -> dict:
    findings = [
        dict(f, file=c["file"]) for c in cards for f in c["findings"]
    ]
    advisories = [
        dict(a, file=c["file"]) for c in cards for a in c["advisories"]
    ]
    findings.sort(key=lambda f: (f["file"], f["law"], f["line"]))
    advisories.sort(key=lambda a: (a["file"], a["law"], a["line"]))
    by_law: dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    return {
        "schema": SCHEMA,
        "thresholds": {
            "max_paragraph_words": max_paragraph_words,
            "words_per_heading": words_per_heading,
            "max_gap_words": max_gap_words,
        },
        "files": len(cards),
        "findings_total": len(findings),
        "advisories_total": len(advisories),
        "by_law": dict(sorted(by_law.items())),
        "cards": cards,
        "findings": findings,
        "advisories": advisories,
    }


def render_md(report: dict) -> str:
    t = report["thresholds"]
    out = ["# Case-study skimmability (W180)", ""]
    out.append(
        "Schema `%s` — files=%d findings=%d advisories=%d by_law=%s"
        % (report["schema"], report["files"], report["findings_total"],
           report["advisories_total"], json.dumps(report["by_law"]))
    )
    out.append("")
    out.append(
        "Thresholds: max_paragraph_words=%d words_per_heading=%d max_gap_words=%d"
        % (t["max_paragraph_words"], t["words_per_heading"], t["max_gap_words"])
    )
    out.append("")
    out.append("| file | words | paras | longest | headings | w/heading | visuals | worst gap | findings |")
    out.append("|---|---|---|---|---|---|---|---|---|")
    for c in report["cards"]:
        out.append(
            "| %s | %d | %d | %d | %d | %s | %d | %d | %d |"
            % (c["file"], c["word_count"], c["paragraph_count"],
               c["longest_paragraph_words"], c["heading_count"],
               "n/a" if c["words_per_heading"] is None else "%.1f" % c["words_per_heading"],
               c["visual_count"], c["worst_gap_words"], len(c["findings"]))
        )
    out.append("")
    if report["findings"]:
        out.append("## Findings")
        out.append("")
        for f in report["findings"]:
            out.append(
                "- `%s` %s:%d — %d — %s"
                % (f["law"], f["file"], f["line"], f["words"], f["detail"])
            )
        out.append("")
    if report["advisories"]:
        out.append("## Advisories")
        out.append("")
        for a in report["advisories"]:
            out.append(
                "- `%s` %s:%d — %s" % (a["law"], a["file"], a["line"], a["detail"])
            )
        out.append("")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default="case-studies", help="directory of Markdown sources")
    ap.add_argument("--glob", default="*.md", help="filename glob under --root")
    ap.add_argument("--max-paragraph-words", type=int, default=120)
    ap.add_argument("--words-per-heading", type=int, default=250)
    ap.add_argument("--max-gap-words", type=int, default=300)
    ap.add_argument("--json", dest="json_out", default=None)
    ap.add_argument("--md", dest="md_out", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print("error: --root %s is not a directory" % root, file=sys.stderr)
        return 1
    if args.max_paragraph_words < 1 or args.words_per_heading < 1 or args.max_gap_words < 1:
        print("error: thresholds must be >= 1", file=sys.stderr)
        return 1

    cards = []
    for path in sorted(root.glob(args.glob)):
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        cards.append(
            analyse(path, text, args.max_paragraph_words, args.words_per_heading,
                    args.max_gap_words)
        )

    report = build_report(cards, args.max_paragraph_words, args.words_per_heading,
                          args.max_gap_words)
    md = render_md(report)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                                       encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if not args.quiet:
        sys.stdout.write(md)
    return 2 if report["findings_total"] else 0


if __name__ == "__main__":
    sys.exit(main())
