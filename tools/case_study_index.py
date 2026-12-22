#!/usr/bin/env python3
"""case_study_index.py — reading-time & outline index builder (HTML -> JSON + MD).

Schema ``l3-portfolio/case-study-index/v1``. Pure stdlib (``html.parser``,
``json``, ``math``, ``argparse``): parses the local case-study HTML pages and
emits ONE deterministic index document (JSON envelope + Markdown index) with
per-study title, visible-body word count, reading time in minutes, and the
ordered section-heading outline (h1/h2/h3, entity-decoded, anchor ids kept).

CLI
---
::

    case_study_index.py [--files P [P ...]] [--case-studies DIR]
                        [--out-dir DIR] [--json] [--wpm N]

Defaults: ``--case-studies`` = ``<repo-root>/site/case-studies`` (repo root =
parent of ``tools/``); ``--out-dir`` = ``<repo-root>/runs/case-study-index``.
With ``--files`` the explicit list wins and the directory glob is skipped.
``--json`` prints the SAME envelope that is written to ``--out-dir``.

Word-count law
--------------
Visible BODY text only: ``script`` / ``style`` / ``noscript`` / ``nav`` /
``footer`` / ``aside`` subtrees are excluded; a whitespace-split token counts
as a word iff it contains at least one alphanumeric character (so bare
punctuation and decoded entities like ``&mdash;`` / ``&amp;`` never count).
Character references are decoded (``convert_charrefs=True``), so heading text
matches what a reader sees.

Reading-time law
----------------
``minutes = max(1, ceil(words / wpm))`` with ``wpm`` default 200 (the low end
of the 200-250 wpm silent-reading band cited in provenance) and ``--wpm``
override. Never zero, never fractional below one minute.

Outline law
--------------
One entry per ``h1``/``h2``/``h3`` in DOCUMENT ORDER: ``{level, text, id}``,
where ``id`` is the heading's ``id`` attribute or ``null``. The first heading
of every page MUST be an ``h1`` (fail-closed ValueError otherwise); deeper
levels may nest under it. Duplicate headings are preserved (order is data).

Determinism law
---------------
Entries are ordered by repo-relative path; the document carries no clock and
no RNG. ``main --json`` stdout byte-equals the written ``.json`` envelope.

Fail-closed law
---------------
Negative or non-numeric ``--wpm``, a page without ``<h1>``, or an empty
heading set each raise ``ValueError`` naming the file; ``main`` maps them to
rc 2 on stderr (stdout stays one parseable JSON document under ``--json``).
"""
from __future__ import annotations

import argparse
import html as html_mod
import json
import math
import sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/case-study-index/v1"
WORDS_PER_MINUTE = 200
HEADING_LEVELS = (1, 2, 3)
SKIP_TAGS = ("script", "style", "noscript", "nav", "footer", "aside")

LAWS = [
    "word count = whitespace-split tokens of visible BODY text (heading text INCLUDED) containing >=1 alphanumeric char; script/style/noscript/nav/footer/aside excluded; entities decoded (convert_charrefs)",
    "reading time = max(1, ceil(words / wpm)); wpm default 200, --wpm override; never 0, never <1 (ceil over round: round(7/200)=0 would need the clamp anyway; ceil is monotone and deterministic)",
    "outline = every h1/h2/h3 in document order as {level, text, id}; first heading MUST be h1 (fail-closed); duplicates preserved",
    "determinism: entries ordered by path; no clock, no RNG; main --json stdout byte-equals the written .json envelope",
    "fail-closed: non-positive/non-numeric wpm, missing h1, empty heading set -> ValueError naming the file; main maps to rc 2 on stderr",
]

PROVENANCE = [
    "tools/build_search_index.py (wave precedent) — html.parser page extraction, repo-relative path law, (url,id)-style total order, rc 2 usage errors.",
    "https://www.spainexchange.com/faq/what-is-the-ideal-speaking-speed and https://www.automateed.com/how-many-words-are-in-a-100-page-book — the 200-250 wpm silent-reading band behind the default (search results, cited 2026-12-21).",
    "adversary.py review 2026-12-21 — counter-hypotheses: (1) round-vs-ceil (ceil chosen, see law 2), (2) code blocks/tables count as words (they are visible text; a study's tables ARE its claims), (3) hidden accordions/tabs would need DOM-visibility filtering — none exist in the six case studies, so the simple visible-body law holds.",
]


def esc(s: str) -> str:
    return html_mod.escape(str(s), quote=True)


def reading_time(words: int, wpm: int) -> int:
    return max(1, math.ceil(words / wpm))


class _PageParser(HTMLParser):
    """Extracts (title-source h1, ordered headings, visible-body word count)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.headings: list[dict] = []
        self.word_count = 0
        self._skip_depth = 0
        self._in_body = False
        self._cap: dict | None = None

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag == "body":
            self._in_body = True
        if tag in SKIP_TAGS:
            self._skip_depth += 1
            return
        if (self._cap is None and self._skip_depth == 0
                and tag in ("h1", "h2", "h3") and self._in_body):
            a = dict(attrs)
            self._cap = {"level": int(tag[1]), "text": "", "id": a.get("id")}

    def handle_endtag(self, tag: str) -> None:
        if tag in SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if self._cap is not None and tag == "h%d" % self._cap["level"]:
            self._cap["text"] = " ".join(self._cap["text"].split())
            self.headings.append(self._cap)
            self._cap = None

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0 or not self._in_body:
            return
        n = sum(1 for tok in data.split()
                if any(c.isalnum() for c in tok))
        if self._cap is not None:
            self._cap["text"] += data
            self.word_count += n
            return
        self.word_count += n

def parse_page(path: Path) -> dict:
    """Parse one HTML page -> {headings, word_count}. Fail-closed on no h1."""
    parser = _PageParser()
    parser.feed(path.read_text(encoding="utf-8"))
    parser.close()
    if not parser.headings:
        raise ValueError("%s: no headings found" % path.name)
    if parser.headings[0]["level"] != 1:
        raise ValueError(
            "%s: first heading is h%d, not h1" % (path.name,
                                                  parser.headings[0]["level"]))
    return {"headings": parser.headings, "word_count": parser.word_count}


def _rel(path: Path) -> str:
    root = Path(__file__).resolve().parent.parent
    try:
        return str(path.resolve().relative_to(root))
    except ValueError:
        return str(path)


def build_index(files: list[Path], wpm: int = WORDS_PER_MINUTE) -> list[dict]:
    """Per-file index entries, ordered by repo-relative path."""
    if not isinstance(wpm, int) or isinstance(wpm, bool) or wpm <= 0:
        raise ValueError("wpm must be a positive int, got %r" % (wpm,))
    entries = []
    for f in sorted(files, key=_rel):
        parsed = parse_page(f)
        title = parsed["headings"][0]["text"]
        words = parsed["word_count"]
        entries.append({
            "id": f.stem,
            "path": _rel(f),
            "title": title,
            "word_count": words,
            "reading_time_minutes": reading_time(words, wpm),
            "section_count": len(parsed["headings"]),
            "sections": parsed["headings"],
        })
    return entries


def build_summary(files: list[Path],
                  wpm: int = WORDS_PER_MINUTE) -> dict:
    """The full JSON envelope (schema, wpm, entries, laws, provenance)."""
    entries = build_index(files, wpm)
    return {
        "schema": SCHEMA,
        "wpm": wpm,
        "entries": entries,
        "census": {
            "files": len(entries),
            "total_words": sum(e["word_count"] for e in entries),
            "median_reading_time_minutes": (
                sorted(e["reading_time_minutes"] for e in entries)[
                    len(entries) // 2] if len(entries) % 2
                else sum(sorted(e["reading_time_minutes"] for e in entries)[
                    len(entries) // 2 - 1:len(entries) // 2 + 1]) / 2),
            "total_sections": sum(e["section_count"] for e in entries),
        },
        "laws": LAWS,
        "provenance": PROVENANCE,
    }


def render_markdown(summary: dict) -> str:
    """The Markdown index: summary table, then one outline block per study."""
    out = ["# Case-study reading-time & outline index", ""]
    c = summary["census"]
    out.append("_%d studies, %d visible words, %d sections; "
               "reading time at %d wpm (max(1, ceil(words/wpm)))._"
               % (c["files"], c["total_words"], c["total_sections"],
                  summary["wpm"]))
    out.append("")
    out.append("| path | words | read (min) | sections |")
    out.append("| --- | --- | --- | --- |")
    for e in summary["entries"]:
        out.append("| `%s` | %d | %d | %d |"
                   % (e["path"], e["word_count"],
                      e["reading_time_minutes"], e["section_count"]))
    out.append("")
    for e in summary["entries"]:
        out.append("## %s" % e["title"])
        out.append("")
        out.append("`%s` — %d words, ~%d min read, %d sections."
                   % (e["path"], e["word_count"],
                      e["reading_time_minutes"], e["section_count"]))
        out.append("")
        for s in e["sections"]:
            indent = "  " * (s["level"] - 1)
            anchor = " `#%s`" % s["id"] if s["id"] else ""
            out.append("%s- %s%s" % (indent, esc(s["text"]), anchor))
        out.append("")
    return "\n".join(out)


def write_artifacts(out_dir: Path, files: list[Path],
                    wpm: int = WORDS_PER_MINUTE) -> dict:
    """Write ``case_study_index.{json,md}`` under out_dir; return paths."""
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = build_summary(files, wpm)
    paths = {
        "json": out_dir / "case_study_index.json",
        "md": out_dir / "case_study_index.md",
    }
    paths["json"].write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")
    paths["md"].write_text(render_markdown(summary), encoding="utf-8")
    return paths


def _census_line(summary: dict, out_dir: Path) -> str:
    c = summary["census"]
    return ("CASE-STUDY-INDEX: files=%d words=%d sections=%d | median read %s "
            "min @%d wpm | wrote case_study_index.{json,md} to %s"
            % (c["files"], c["total_words"], c["total_sections"],
               c["median_reading_time_minutes"], summary["wpm"], out_dir))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    repo_root = Path(__file__).resolve().parent.parent
    ap.add_argument("--files", nargs="*", type=Path, default=None)
    ap.add_argument("--case-studies", type=Path,
                    default=repo_root / "site" / "case-studies")
    ap.add_argument("--out-dir", type=Path,
                    default=repo_root / "runs" / "case-study-index")
    ap.add_argument("--wpm", type=int, default=WORDS_PER_MINUTE)
    ap.add_argument("--json", action="store_true",
                    help="print the envelope to stdout (byte-parity with the "
                    "written .json)")
    args = ap.parse_args(argv)

    files = (sorted(set(args.files)) if args.files
             else sorted(args.case_studies.glob("*.html")))
    if not files:
        print("no HTML case studies found under %s" % args.case_studies,
              file=sys.stderr)
        return 2
    try:
        write_artifacts(args.out_dir, files, args.wpm)
        summary = build_summary(files, args.wpm)
    except ValueError as exc:
        print("CASE-STUDY-INDEX: %s" % exc, file=sys.stderr)
        return 2
    if args.json:
        sys.stdout.write(json.dumps(summary, indent=2, ensure_ascii=False)
                         + "\n")
    else:
        print(_census_line(summary, args.out_dir))
    return 0


if __name__ == "__main__":
    sys.exit(main())
