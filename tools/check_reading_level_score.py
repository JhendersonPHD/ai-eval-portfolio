#!/usr/bin/env python3
"""check_reading_level_score.py — prose reading-level scorer (MD -> MD).

Schema: l3-portfolio/reading-level-score/v1

Answers one question about a case-study DRAFT: if a non-expert visitor reads
the prose, what do sentence length, passive voice and undefined acronyms cost
them — measured on the SOURCE Markdown, before any renderer touches it?

Divergence from the readability tools that already exist here:

  scripts/check_readability.py (W76) owns Flesch-Kincaid grade, Flesch
    reading ease and a DOMAIN-LEXICON jargon density, scored per block on the
    RENDERED ``site/index.html`` hero and card copy only. It cannot see a
    case-study draft.
  scripts/check_case_study_readability.py (W177) owns word count, long
    sentences (>40 words) and reading time on RENDERED ``site/case-studies/*.html``.
  scripts/check_case_study_skimmability.py (W180) owns paragraph length,
    heading density and visual cadence on Markdown.
  tools/estimate_reading_time.py (W336) prices reading time; it scores no
    sentence.
  scripts/check_case_study_reading_cards.py (W336) reads rendered cards.

None of them measures PASSIVE VOICE, none measures UNDEFINED ACRONYMS (the
jargon a technical case study actually leaks), and none scores a sentence
against the plain-language band rather than a 40-word cliff. This tool reads
SOURCE Markdown prose only: no HTML, no renderer, no network, no clock.

Prose model — what is and is not scored
---------------------------------------
Scored: paragraph blocks (consecutive prose lines joined, so a soft-wrapped
sentence stays one sentence), list items and blockquote lines (markers
stripped, each item its own block).
Never scored: YAML front matter, fenced code (``` or ~~~), indented code,
HTML comments, table rows, ATX and setext HEADINGS (a heading is a label, not
a sentence), inline code spans (an identifier in backticks is code, not
prose), image syntax, link targets. A link's visible text IS prose.

Laws (findings, exit 2):
  X1 no_prose                the document has no scorable sentence at all, so
                             every ratio below is undefined. Fail-closed.
  S1 sentence_too_long       a sentence longer than ``--max-sentence-words``
                             (default 25). Carries the word count.
  P1 passive_ratio_over_cap  passive sentences / sentences above
                             ``--max-passive-ratio`` (default 0.10).
  J1 undefined_acronym       an all-caps acronym (2-8 chars) that is never
                             expanded in the document and is not in
                             ``--known-acronyms``. One finding per acronym.
  J2 jargon_density_over_cap undefined-acronym tokens / words above
                             ``--max-jargon-density`` (default 0.05).

Ratio laws DEFER below ``--min-sentences`` (default 5) sentences: a passive
ratio computed over two sentences is noise, and A5 says so rather than
letting a short note fail on one clause. J1 is per-acronym and never defers.

J1 and J2 are the same defect on two axes — J1 answers "which terms", J2
answers "how much of the page" — so a document with three undefined acronyms
can legitimately raise both.

Advisories (rc-neutral):
  A1 avg_sentence_over_target  mean sentence length above
                               ``--target-avg-words`` (default 20).
  A2 passive_sentence          an individual passive sentence, reported while
                               the ratio is clean (the rewrite list).
  A3 acronym_defined_late      an acronym used on an earlier line than the
                               line that expands it.
  A4 long_word_density         words of 4+ syllables above 10% of prose.
  A5 ratio_unreliable          fewer than ``--min-sentences`` sentences: P1
                               and J2 deferred.

Passive-voice heuristic (documented limits, no parser)
------------------------------------------------------
A sentence is passive when a form of *be* (am/is/are/was/were/be/been/being)
is followed, within the next three tokens, by a past participle — allowing
adverbs (``-ly``) and ``not``/``never``/``also``/``already``/``still`` in
between. A participle is a word ending in ``ed`` or one of an explicit
irregular list. ADJECTIVAL_PARTICIPLES (``tired``, ``interested``, ``known``
…) are EXCLUDED: "the team was tired" has no agent to restore, so calling it
passive would be a false positive. ``get``-passives ("got written"), reduced
clauses ("the report filed yesterday") and passive infinitives beyond the
three-token window are NOT detected. The detector is a cue counter, not a
parser; the ratio is only as good as that and the docs say so.

Acronym expansion — ``Full Form (ACR)`` or ``ACR (Full Form)`` anywhere in
the document's prose counts as a definition, and A3 fires when the first use
precedes it. ALL-CAPS English stopwords (THE, AND, NOT …) and the default
``--known-acronyms`` allowlist (API, URL, JSON, HTML, CSS, HTTP …) are never
flagged; pass ``--known-acronyms ""`` for a cold read.

Exit codes: 0 clean, 2 findings, 1 usage-or-IO.
Deterministic: no clock, no RNG; findings sort by (file, law, line, kind).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/reading-level-score/v1"
DEFAULT_TITLE = "Prose reading-level score"

DEFAULT_MAX_SENTENCE_WORDS = 25
DEFAULT_TARGET_AVG_WORDS = 20.0
DEFAULT_MAX_PASSIVE_RATIO = 0.10
DEFAULT_MAX_JARGON_DENSITY = 0.05
DEFAULT_MIN_SENTENCES = 5
DEFAULT_LONG_WORD_SYLLABLES = 4
DEFAULT_LONG_WORD_DENSITY = 0.10

EXIT_CLEAN = 0
EXIT_USAGE = 1
EXIT_FINDINGS = 2

BE_FORMS = frozenset("am is are was were be been being".split())

_ADVERBS = frozenset(
    "not never also already still often always usually only just even "
    "previously recently fully partially carefully deliberately".split()
)

IRREGULAR_PARTICIPLES = frozenset("""
done made built written taken given shown seen known found held kept left
lost paid put read run said sent set sold told understood brought bought
caught taught thought sought fought chosen driven broken spoken stolen
hidden forgotten gotten begun won hung struck spread split shut cut hit let
met led fed fled spun swung clung flung wrung bound ground born drawn grown
thrown worn torn sworn borne beaten bitten blown chosen frozen proven
""".split())

ADJECTIVAL_PARTICIPLES = frozenset("""
tired worried interested excited pleased surprised confused bored scared
afraid aware pleased delighted relieved embarrassed ashamed astonished
concerned convinced determined dedicated committed prepared supposed used
accustomed opposed devoted attached attracted inclined obliged alleged
learned skilled trained experienced educated limited advanced complicated
sophisticated red bed shed sled speed need feed seed weed deed breed greed
bleed proceed succeed exceed hundred sacred wicked naked beloved
""".split())

ACRONYM_ALLOWLIST = frozenset("""
API URL HTML CSS JSON XML HTTP HTTPS PDF CSV SQL UI UX ID CPU GPU RAM SSD
USB OS IP TV FAQ USA UK EU AI ML CI CD PR QA TBD TODO NOTE PDF PNG JPG SVG
MP4 WEBM VTT SEO WCAG ARIA PDF
""".split())

ALLCAPS_STOPWORDS = frozenset("""
THE AND FOR NOT BUT YOU ALL ANY NEW NOW ONE TWO OUT USE SEE HOW WHY WHAT
WHEN WHO THIS THAT WITH FROM INTO OVER MORE MOST SOME SUCH THAN THEN THEM
THEY WERE BEEN HAVE WILL MUST SHOULD COULD WOULD CANNOT ALSO VERY ONLY
""".split())

_WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9'\-]*")
_ACRONYM_RE = re.compile(r"\b[A-Z][A-Z0-9]{1,7}\b")
_SENT_RE = re.compile(r"(?<=[.!?])\s+(?=[\"'(\[]?[A-Z0-9])")
_ABBREV_RE = re.compile(
    r"\b(?:e\.g|i\.e|etc|vs|cf|approx|est|dr|mr|ms|prof|fig|no|vol|al|"
    r"ca|resp)\.$", re.I)
_FENCE_RE = re.compile(r"^\s{0,3}(```+|~~~+)")
_ATX_RE = re.compile(r"^\s{0,3}#{1,6}(?:\s|$)")
_SETEXT_RE = re.compile(r"^\s{0,3}(=+|-+)\s*$")
_LIST_RE = re.compile(r"^\s{0,3}(?:[-*+]|\d{1,9}[.)])\s+")
_QUOTE_RE = re.compile(r"^\s{0,3}>\s?")
_TABLE_RE = re.compile(r"^\s*\|")
_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_INLINE_CODE_RE = re.compile(r"`[^`]*`")
_IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_HTML_TAG_RE = re.compile(r"</?[A-Za-z][^>]*>")
_EMPHASIS_RE = re.compile(r"[*_]{1,3}|~~")
_DEFINITION_RE = re.compile(
    r"(?P<first>[A-Z][A-Za-z0-9\-]*(?:[ ][A-Z][A-Za-z0-9\-]*){0,7})"
    r"\s*\((?P<acr>[A-Z][A-Z0-9]{1,7})\)"
    r"|(?P<acr2>[A-Z][A-Z0-9]{1,7})"
    r"\s*\((?P<rest>[A-Z][A-Za-z0-9\-]*(?:[ ][A-Za-z0-9\-]+){0,7})\)")


def count_syllables(word: str) -> int:
    """Vowel-group heuristic (W76's, restated): runs of [aeiouy] count 1, a
    trailing silent 'e' subtracts 1 when more than one run, floor 1."""
    w = word.lower()
    if not re.search(r"[a-z]", w):
        return 1
    runs = len(re.findall(r"[aeiouy]+", w))
    if runs > 1 and w.endswith("e") and not w.endswith(("le", "ee")):
        runs -= 1
    return max(1, runs)


def is_participle(word: str) -> bool:
    """Past-participle test: explicit irregulars, else an ``ed`` ending."""
    w = word.lower().strip("'-")
    if not w or w in ADJECTIVAL_PARTICIPLES:
        return False
    if w in IRREGULAR_PARTICIPLES:
        return True
    return len(w) >= 4 and w.endswith("ed")


def passive_cue(words: Sequence[str]) -> Optional[str]:
    """The matched passive fragment, or ``None``. See module docstring."""
    lowered = [w.lower().strip("'-") for w in words]
    for i, token in enumerate(lowered):
        if token not in BE_FORMS:
            continue
        for j in range(i + 1, min(i + 4, len(lowered))):
            candidate = lowered[j]
            if not candidate:
                continue
            if candidate in _ADVERBS or candidate.endswith("ly"):
                continue
            if is_participle(candidate):
                return " ".join(words[i:j + 1])
            break
    return None


def strip_markdown(line: str) -> str:
    """Prose text of one source line: markup removed, link text kept."""
    text = _IMAGE_RE.sub(" ", line)
    text = _LINK_RE.sub(r"\1", text)
    text = _INLINE_CODE_RE.sub(" ", text)
    text = _HTML_TAG_RE.sub(" ", text)
    text = _EMPHASIS_RE.sub("", text)
    text = _LIST_RE.sub("", text)
    text = _QUOTE_RE.sub("", text)
    return text


def extract_prose_blocks(text: str) -> List[Tuple[int, str]]:
    """``(first_line_number, prose_text)`` for every scorable prose block.

    A block is a run of consecutive prose source lines joined with a space, so
    a soft-wrapped sentence stays ONE sentence and a definition split across a
    wrap (``Service Level Objective`` / ``(SLO)``) is still a definition. A
    blank line, heading, fence, table, comment or indented-code line ends the
    block; list items and blockquote lines are their own blocks (their markers
    are stripped, and each item is already a unit).

    Skips front matter, fenced and indented code, HTML comments, tables, ATX
    and setext headings. Line numbers are 1-based and refer to the source
    file; a sentence is attributed to its BLOCK's first line.
    """
    body = _COMMENT_RE.sub(lambda m: "\n" * m.group(0).count("\n"), text)
    lines = body.split("\n")
    blocks: List[Tuple[int, str]] = []
    pending: List[Tuple[int, str]] = []
    fence: Optional[str] = None
    previous_lineno = 0
    index = 0
    if lines and lines[0].strip() == "---":
        index = 1
        while index < len(lines) and lines[index].strip() != "---":
            index += 1
        index += 1

    def flush() -> None:
        if pending:
            blocks.append((pending[0][0],
                           " ".join(prose for _, prose in pending)))
            pending.clear()

    while index < len(lines):
        raw = lines[index]
        lineno = index + 1
        index += 1
        fence_match = _FENCE_RE.match(raw)
        if fence:
            if fence_match and fence_match.group(1)[0] == fence[0]:
                fence = None
            previous_lineno = lineno
            continue
        if fence_match:
            flush()
            fence = fence_match.group(1)
            previous_lineno = lineno
            continue
        if (_SETEXT_RE.match(raw) and pending
                and previous_lineno == pending[-1][0]):
            pending.pop()  # the line above was a setext heading's text
            flush()
            previous_lineno = lineno
            continue
        if (not raw.strip() or _ATX_RE.match(raw) or _TABLE_RE.match(raw)
                or raw.startswith("    ") or raw.startswith("\t")):
            flush()
            previous_lineno = lineno
            continue
        prose = strip_markdown(raw).strip()
        is_item = bool(_LIST_RE.match(raw) or _QUOTE_RE.match(raw))
        if is_item:
            flush()
        if prose:
            pending.append((lineno, prose))
        if is_item:
            flush()
        previous_lineno = lineno
    flush()
    return blocks


def split_sentences(text: str) -> List[str]:
    """Split on ``[.!?]`` + whitespace before an uppercase/digit/opening
    quote. Decimals (``0.984``) and trailing abbreviations (``e.g.``) survive."""
    return [s for _, s in split_sentences_spans(text)]


def split_sentences_spans(text: str) -> List[Tuple[int, str]]:
    """``(char_offset, sentence)`` pairs; the offset is the sentence's start in
    the block text, which orders uses against definitions INSIDE one block."""
    parts: List[Tuple[int, str]] = []
    start = 0
    for match in _SENT_RE.finditer(text):
        if _ABBREV_RE.search(text[:match.start()].rstrip()):
            continue
        chunk = text[start:match.start()].strip()
        if chunk:
            parts.append((start, chunk))
        start = match.end()
    tail = text[start:].strip()
    if tail:
        parts.append((start, tail))
    return parts


def tokenize(text: str) -> List[str]:
    return _WORD_RE.findall(text)


def _finding(name: str, line: int, law: str, kind: str, detail: str,
             value: Optional[float] = None,
             limit: Optional[float] = None) -> Dict[str, Any]:
    return {"file": name, "line": line, "law": law, "kind": kind,
            "detail": detail, "value": value, "limit": limit}


def _advisory(name: str, line: int, code: str, kind: str,
              detail: str) -> Dict[str, Any]:
    return {"file": name, "index": line, "advisory": code, "kind": kind,
            "detail": detail}


def _preview(sentence: str, width: int = 60) -> str:
    text = re.sub(r"\s+", " ", sentence).strip()
    return text if len(text) <= width else text[: width - 1] + "…"


def analyze_text(text: str, name: str = "draft.md",
                 max_sentence_words: int = DEFAULT_MAX_SENTENCE_WORDS,
                 target_avg_words: float = DEFAULT_TARGET_AVG_WORDS,
                 max_passive_ratio: float = DEFAULT_MAX_PASSIVE_RATIO,
                 max_jargon_density: float = DEFAULT_MAX_JARGON_DENSITY,
                 min_sentences: int = DEFAULT_MIN_SENTENCES,
                 known_acronyms: Sequence[str] = tuple(ACRONYM_ALLOWLIST),
                 long_word_syllables: int = DEFAULT_LONG_WORD_SYLLABLES,
                 long_word_density: float = DEFAULT_LONG_WORD_DENSITY
                 ) -> Dict[str, Any]:
    """Score one Markdown document. Pure function of its arguments."""
    prose_blocks = extract_prose_blocks(text)
    sentences: List[Dict[str, Any]] = []
    for block_index, (lineno, prose) in enumerate(prose_blocks):
        for offset, sentence in split_sentences_spans(prose):
            words = tokenize(sentence)
            if not words:
                continue
            cue = passive_cue(words)
            sentences.append({
                "line": lineno,
                "position": (block_index, offset),
                "text": sentence,
                "words": len(words),
                "passive": cue,
            })

    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []

    if not sentences:
        findings.append(_finding(
            name, 0, "X1", "no_prose",
            "the document has no scorable prose sentence: every ratio below "
            "is undefined, so the draft cannot be scored"))
        return {"name": name, "sentences": 0, "words": 0, "avg_words": 0.0,
                "longest_words": 0, "passive_count": 0, "passive_ratio": 0.0,
                "undefined_acronyms": [], "jargon_density": 0.0,
                "long_word_density": 0.0, "ratio_reliable": False,
                "sentence_rows": [], "findings": findings,
                "advisories": advisories}

    all_words: List[str] = []
    for row in sentences:
        all_words.extend(tokenize(row["text"]))
    word_count = len(all_words)
    sentence_count = len(sentences)
    avg_words = word_count / sentence_count
    passive_rows = [r for r in sentences if r["passive"]]
    passive_ratio = len(passive_rows) / sentence_count
    longest = max(r["words"] for r in sentences)
    ratio_reliable = sentence_count >= min_sentences

    for row in sentences:
        if row["words"] > max_sentence_words:
            findings.append(_finding(
                name, row["line"], "S1", "sentence_too_long",
                f"{row['words']} words exceeds --max-sentence-words "
                f"{max_sentence_words}: {_preview(row['text'])}",
                float(row["words"]), float(max_sentence_words)))

    if avg_words > target_avg_words:
        advisories.append(_advisory(
            name, 0, "A1", "avg_sentence_over_target",
            f"mean sentence length {avg_words:.1f} words is above the "
            f"--target-avg-words {target_avg_words:g} plain-language band"))

    if ratio_reliable:
        if passive_ratio > max_passive_ratio:
            findings.append(_finding(
                name, 0, "P1", "passive_ratio_over_cap",
                f"{len(passive_rows)} of {sentence_count} sentences are "
                f"passive ({passive_ratio:.1%}), above "
                f"--max-passive-ratio {max_passive_ratio:.0%}: "
                + "; ".join(f"L{r['line']} {r['passive']!r}"
                            for r in passive_rows[:5]),
                round(passive_ratio, 4), max_passive_ratio))
        else:
            for row in passive_rows:
                advisories.append(_advisory(
                    name, row["line"], "A2", "passive_sentence",
                    f"passive cue {row['passive']!r}: "
                    f"{_preview(row['text'])}"))
    else:
        advisories.append(_advisory(
            name, 0, "A5", "ratio_unreliable",
            f"{sentence_count} sentence(s) is under --min-sentences "
            f"{min_sentences}: the passive and jargon ratios are deferred "
            f"rather than judged on a sample this small"))

    # --- acronyms ---------------------------------------------------------
    # A position is (block_index, char_offset_in_block): document order, and
    # fine-grained enough to order a use against a definition in the SAME
    # block, which a bare line number cannot do.
    defined: Dict[str, Tuple[int, int]] = {}
    for block_index, (_, prose) in enumerate(prose_blocks):
        for match in _DEFINITION_RE.finditer(prose):
            acronym = match.group("acr") or match.group("acr2")
            if acronym and acronym not in defined:
                defined[acronym] = (block_index, match.start())

    allow = {a.strip().upper() for a in known_acronyms if a.strip()}
    uses: Dict[str, List[Tuple[int, int]]] = {}
    undefined_tokens = 0
    for row in sentences:
        block_index, offset = row["position"]
        for token in _ACRONYM_RE.finditer(row["text"]):
            text_token = token.group(0)
            if text_token in ALLCAPS_STOPWORDS or text_token in allow:
                continue
            if not any(ch.isalpha() for ch in text_token):
                continue
            position = (block_index, offset + token.start())
            uses.setdefault(text_token, []).append(position)
            if text_token not in defined:
                undefined_tokens += 1

    def _line(position: Tuple[int, int]) -> int:
        return prose_blocks[position[0]][0]

    undefined = sorted(t for t in uses if t not in defined)
    for acronym in undefined:
        positions = uses[acronym]
        findings.append(_finding(
            name, _line(positions[0]), "J1", "undefined_acronym",
            f"{acronym} is used {len(positions)} time(s) (first at line "
            f"{_line(positions[0])}) and never expanded as "
            f"'Full Form ({acronym})' or '{acronym} (Full Form)': a "
            f"non-expert reader has no way in",
            float(len(positions)), None))
    for acronym, defined_at in sorted(defined.items()):
        if acronym in uses and uses[acronym][0] < defined_at:
            advisories.append(_advisory(
                name, _line(uses[acronym][0]), "A3", "acronym_defined_late",
                f"{acronym} is used at line {_line(uses[acronym][0])} but "
                f"only expanded at line {_line(defined_at)}: the first use "
                f"reads as jargon"))

    jargon_density = undefined_tokens / word_count if word_count else 0.0
    if ratio_reliable and jargon_density > max_jargon_density:
        findings.append(_finding(
            name, 0, "J2", "jargon_density_over_cap",
            f"{undefined_tokens} undefined-acronym tokens of {word_count} "
            f"words ({jargon_density:.1%}) is above --max-jargon-density "
            f"{max_jargon_density:.0%}", round(jargon_density, 4),
            max_jargon_density))

    long_words = [w for w in all_words
                  if w.isalpha()
                  and count_syllables(w) >= long_word_syllables]
    long_density = len(long_words) / word_count if word_count else 0.0
    if long_density > long_word_density:
        advisories.append(_advisory(
            name, 0, "A4", "long_word_density",
            f"{len(long_words)} of {word_count} words have "
            f"{long_word_syllables}+ syllables ({long_density:.1%}), above "
            f"{long_word_density:.0%}"))

    findings.sort(key=lambda f: (f["file"], f["law"], f["line"], f["kind"]))
    advisories.sort(key=lambda a: (a["file"], a["advisory"], a["index"],
                                   a["kind"]))
    return {
        "name": name,
        "sentences": sentence_count,
        "words": word_count,
        "avg_words": round(avg_words, 2),
        "longest_words": longest,
        "passive_count": len(passive_rows),
        "passive_ratio": round(passive_ratio, 4),
        "undefined_acronyms": undefined,
        "jargon_density": round(jargon_density, 4),
        "long_word_density": round(long_density, 4),
        "ratio_reliable": ratio_reliable,
        "sentence_rows": sentences,
        "findings": findings,
        "advisories": advisories,
    }


def analyze_files(documents: Dict[str, str], **kwargs: Any) -> Dict[str, Any]:
    """Score several documents into one deterministic report."""
    docs: List[Dict[str, Any]] = []
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    for name in sorted(documents):
        doc = analyze_text(documents[name], name, **kwargs)
        docs.append({k: v for k, v in doc.items()
                     if k not in ("findings", "advisories")})
        findings.extend(doc["findings"])
        advisories.extend(doc["advisories"])
    findings.sort(key=lambda f: (f["file"], f["law"], f["line"], f["kind"]))
    advisories.sort(key=lambda a: (a["file"], a["advisory"], a["index"],
                                   a["kind"]))
    return {
        "schema": SCHEMA,
        "max_sentence_words": kwargs.get("max_sentence_words",
                                         DEFAULT_MAX_SENTENCE_WORDS),
        "target_avg_words": kwargs.get("target_avg_words",
                                       DEFAULT_TARGET_AVG_WORDS),
        "max_passive_ratio": kwargs.get("max_passive_ratio",
                                        DEFAULT_MAX_PASSIVE_RATIO),
        "max_jargon_density": kwargs.get("max_jargon_density",
                                         DEFAULT_MAX_JARGON_DENSITY),
        "min_sentences": kwargs.get("min_sentences", DEFAULT_MIN_SENTENCES),
        "documents": docs,
        "findings": findings,
        "advisories": advisories,
        "exit_code": EXIT_FINDINGS if findings else EXIT_CLEAN,
    }


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def render_markdown(report: Dict[str, Any], title: Optional[str] = None) -> str:
    out: List[str] = []
    out.append(f"# {title or DEFAULT_TITLE} — {len(report['documents'])} file(s)")
    out.append("")
    out.append(f"_Schema: {report['schema']} · max sentence "
               f"{report['max_sentence_words']} words · max passive "
               f"{report['max_passive_ratio']:.0%} · max jargon "
               f"{report['max_jargon_density']:.0%} · min sentences "
               f"{report['min_sentences']}_")
    out.append("")
    out.append("## Documents")
    out.append("")
    out.append("| File | Sentences | Words | Avg words | Longest | Passive | "
               "Undefined acronyms | Jargon density |")
    out.append("|------|----------:|------:|----------:|--------:|--------:|"
               "---------------------|---------------:|")
    for d in report["documents"]:
        acronyms = ", ".join(d["undefined_acronyms"]) or "—"
        out.append(
            f"| {d['name']} | {d['sentences']} | {d['words']} | "
            f"{d['avg_words']:.1f} | {d['longest_words']} | "
            f"{d['passive_count']} ({d['passive_ratio']:.1%}) | "
            f"{_cell(acronyms)} | {d['jargon_density']:.1%} |")
    out.append("")
    out.append("## Findings")
    out.append("")
    if not report["findings"]:
        out.append("_None._")
    else:
        out.append("| File | Line | Law | Kind | Value | Limit | Detail |")
        out.append("|------|-----:|-----|------|------:|------:|--------|")
        for f in report["findings"]:
            value = "—" if f["value"] is None else f"{f['value']:g}"
            limit = "—" if f["limit"] is None else f"{f['limit']:g}"
            out.append(f"| {f['file']} | {f['line']} | {f['law']} | "
                       f"{f['kind']} | {value} | {limit} | "
                       f"{_cell(f['detail'])} |")
    out.append("")
    out.append("## Advisories")
    out.append("")
    if not report["advisories"]:
        out.append("_None._")
    else:
        out.append("| File | Line | Advisory | Kind | Detail |")
        out.append("|------|-----:|----------|------|--------|")
        for a in report["advisories"]:
            out.append(f"| {a['file']} | {a['index']} | {a['advisory']} | "
                       f"{a['kind']} | {_cell(a['detail'])} |")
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
        prog="check_reading_level_score.py",
        description="Score Markdown prose for sentence length, passive voice "
                    "and undefined-acronym jargon (MD -> MD).")
    parser.add_argument("paths", nargs="+", metavar="MD",
                        help="Markdown draft(s) to score")
    parser.add_argument("--max-sentence-words", type=int,
                        default=DEFAULT_MAX_SENTENCE_WORDS,
                        help=f"longest sentence allowed (default "
                             f"{DEFAULT_MAX_SENTENCE_WORDS})")
    parser.add_argument("--target-avg-words", type=float,
                        default=DEFAULT_TARGET_AVG_WORDS,
                        help=f"advisory mean sentence length (default "
                             f"{DEFAULT_TARGET_AVG_WORDS:g})")
    parser.add_argument("--max-passive-ratio", type=float,
                        default=DEFAULT_MAX_PASSIVE_RATIO,
                        help=f"passive sentences / sentences (default "
                             f"{DEFAULT_MAX_PASSIVE_RATIO:g})")
    parser.add_argument("--max-jargon-density", type=float,
                        default=DEFAULT_MAX_JARGON_DENSITY,
                        help=f"undefined-acronym tokens / words (default "
                             f"{DEFAULT_MAX_JARGON_DENSITY:g})")
    parser.add_argument("--min-sentences", type=int,
                        default=DEFAULT_MIN_SENTENCES,
                        help=f"below this the ratio laws defer (default "
                             f"{DEFAULT_MIN_SENTENCES})")
    parser.add_argument("--known-acronyms", metavar="LIST",
                        default=",".join(sorted(ACRONYM_ALLOWLIST)),
                        help="comma-separated acronyms never flagged; "
                             "pass an empty string for a cold read")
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

    if args.max_sentence_words < 1 or args.min_sentences < 1:
        print("check_reading_level_score.py: --max-sentence-words and "
              "--min-sentences must be >= 1", file=sys.stderr)
        return EXIT_USAGE
    for flag, value in (("--target-avg-words", args.target_avg_words),
                        ("--max-passive-ratio", args.max_passive_ratio),
                        ("--max-jargon-density", args.max_jargon_density)):
        if value < 0:
            print(f"check_reading_level_score.py: {flag} must be >= 0, got "
                  f"{value}", file=sys.stderr)
            return EXIT_USAGE

    documents: Dict[str, str] = {}
    for raw in args.paths:
        path = Path(raw)
        try:
            documents[path.name] = path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"check_reading_level_score.py: cannot read {path}: {exc}",
                  file=sys.stderr)
            return EXIT_USAGE

    report = analyze_files(
        documents,
        max_sentence_words=args.max_sentence_words,
        target_avg_words=args.target_avg_words,
        max_passive_ratio=args.max_passive_ratio,
        max_jargon_density=args.max_jargon_density,
        min_sentences=args.min_sentences,
        known_acronyms=args.known_acronyms.split(","),
    )
    rendered = (render_json(report, args.title) if args.json
                else render_markdown(report, args.title))

    if args.out:
        out_path = Path(args.out)
        try:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(rendered, encoding="utf-8")
        except OSError as exc:
            print(f"check_reading_level_score.py: cannot write {out_path}: "
                  f"{exc}", file=sys.stderr)
            return EXIT_USAGE

    if not args.quiet:
        sys.stdout.write(rendered)
    return report["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
