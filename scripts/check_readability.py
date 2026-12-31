#!/usr/bin/env python3
"""Plain-English readability grader for the portfolio's hero & card copy.

Wave 76. Offline, stdlib-only. Scores the two copy surfaces a first-time
visitor actually reads on `site/index.html`:

  1. HERO copy  - every text element inside `<div class="hero-copy">`
     (eyebrow, h1, lede, CTA labels, proof-ribbon, hero-signals), scored
     as ONE aggregate block.
  2. CARD copy  - each `<article class="card reveal">` bento/study card's
     `<h3>` title + `<p>` summary, scored as one block per card (36 live).

Per block: Flesch-Kincaid Grade Level, Flesch Reading Ease, and jargon
density (domain-lexicon tokens / total tokens). Formulas (the canonical
Kincaid 1975 / Flesch 1948 definitions, as published by every readability
calculator on the market):

    grade = 0.39 * (words / sentences) + 11.8 * (syllables / words) - 15.59
    ease  = 206.835 - 1.015 * (words / sentences) - 84.6 * (syllables / words)

Syllables use the documented vowel-group heuristic (see `count_syllables`):
vowel runs count as one syllable, a trailing silent 'e' subtracts one when
the run count exceeds one, digits/percent tokens count as one. Sentence
splitting is on `[.!?]` followed by whitespace or end-of-text, so decimals
("0.984") and end-of-string periods never split.

Exit-code law: 0 clean (every block under both thresholds), 2 findings,
1 bad input (missing index.html). `--site` overrides the root; `--json`
emits the check_site envelope. All logic lives in pure functions
(`extract_hero_blocks`, `extract_card_blocks`, `clean_text`, `split_sentences`,
`tokenize_words`, `count_syllables`, `flesch_kincaid_grade`, `flesch_reading_ease`,
`jargon_hits`, `score_block`, `check_site`) so the pins drive functions,
not subprocesses.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path
# ---------------------------------------------------------------- thresholds
# Set from the live measurement (wave 76, report section 79): blocks=37
# (hero aggregate + 36 cards); grade mean=20.53, max=29.29 (the CS 12/VLM card),
# min=10.55. GRADE_MAX sits ABOVE the live worst case: the grader flags
# REGRESSIONS past the distribution, not the status quo. JARGON_MAX=0.20 was
# set against the pre-compound-split census (mean 0.0679, max 0.1613); the
# post-split census (mean 0.079, max 0.2258) keeps exactly ONE finding -
# CS 02 at 0.2258 ("Base-vs-adapter ... transfer" copy) - so the grader ships
# with a real, actionable defect (rc 2); the plain-English rewrite of CS 02
# and the threshold ratchet are next_wave work with these numbers as baseline.
GRADE_MAX = 30.0        # per-block Flesch-Kincaid grade ceiling (live max 29.29)
JARGON_MAX = 0.20       # per-block jargon density ceiling (live: 1 finding, CS 02)

# ------------------------------------------------------------------- jargon

# Domain lexicon: terms a non-AI hiring manager would not have at ready.
# Matched case-insensitively on tokenizer output; hyphenated compounds match
# on either side (e.g. "fine-tune" -> "fine", "tune" - only "fine" is listed,
# which is deliberate: the compound still registers once).
JARGON_LEXICON = frozenset(
    """
    eval llm lms lora rag vlm mcp gpu cpu api sdk json yaml ci cd
    benchmark harness telemetry guardrail grounding judge rubric kappa
    bootstrap cluster latency throughput token tokens schema pipeline
    artifact artifacts falsification hallucination multimodal embedding
    embeddings roster parallax aliasing viseme speculative prefill kv moe
    slo sla otel genai quota router routing adapter adapter fine corpus
    decoy cosine pearson mae arcface qwen deepeval vllm comfyui rocm
    vulkan cuda inference finetune finetuning transfer generalization
    generalise generalize reproducibility reproducible ablation
    """.split()
)

# --------------------------------------------------------------- extraction

_ARTICLE_RE = re.compile(
    r'<article class="card reveal"[^>]*>(.*?)</article>', re.S
)
_H3_RE = re.compile(r"<h3>(.*?)</h3>", re.S)
_P_RE = re.compile(r"<p>(.*?)</p>", re.S)
_NUM_RE = re.compile(r'<span class="num">(.*?)</span>', re.S)
_HERO_COPY_RE = re.compile(
    r'<div class="hero-copy">(.*?)</div>\s*\n\s*<div class="hero-stage">', re.S
)
_EYEBROW_RE = re.compile(r'<span class="eyebrow">(.*?)</span>', re.S)
_H1_RE = re.compile(r"<h1>(.*?)</h1>", re.S)
_LEDE_RE = re.compile(r'<p class="lede">(.*?)</p>', re.S)
_BTN_RE = re.compile(r'<a class="btn[^"]*"[^>]*>(.*?)</a>', re.S)
_RIBBON_RE = re.compile(
    r"<li><strong>(.*?)</strong><span>(.*?)</span></li>", re.S
)
_SIGNALS_RE = re.compile(
    r'<li><b>(.*?)</b><span>(.*?)</span></li>', re.S
)
_TAG_RE = re.compile(r"<[^>]+>")
_NUM_RE = re.compile(r'<span class="?num"?\s*>(.*?)</span>', re.S)

# ------------------------------------------------------------------- tokens

_WORD_RE = re.compile(r"[A-Za-z][A-Za-z'\-]*|\d+(?:\.\d+)?%?")
_SENT_RE = re.compile(r"(?<=[.!?])\s+")


def clean_text(raw: str) -> str:
    """Strip tags, unescape entities, collapse whitespace (nbsp included)."""
    txt = _TAG_RE.sub(" ", raw)
    txt = html.unescape(txt)
    return re.sub(r"\s+", " ", txt).strip()


def extract_hero_blocks(index_html: str) -> list[tuple[str, str]]:
    """All hero-copy elements as (label, text) pairs, in document order."""
    m = _HERO_COPY_RE.search(index_html)
    if not m:
        return []
    seg = m.group(1)
    out: list[tuple[str, str]] = []
    for label, rx in (
        ("eyebrow", _EYEBROW_RE),
        ("h1", _H1_RE),
        ("lede", _LEDE_RE),
    ):
        for mm in rx.finditer(seg):
            out.append((label, clean_text(mm.group(1))))
    for mm in _BTN_RE.finditer(seg):
        out.append(("cta", clean_text(mm.group(1))))
    for mm in _RIBBON_RE.finditer(seg):
        out.append(("ribbon", clean_text(mm.group(1) + " " + mm.group(2))))
    for mm in _SIGNALS_RE.finditer(seg):
        out.append(("signal", clean_text(mm.group(1) + " " + mm.group(2))))
    return [(lab, t) for lab, t in out if t]


def extract_card_blocks(index_html: str) -> list[tuple[str, str]]:
    """Every bento/study card as (label, 'title summary') pairs."""
    out: list[tuple[str, str]] = []
    for am in _ARTICLE_RE.finditer(index_html):
        body = am.group(1)
        num = _NUM_RE.search(body)
        h3 = _H3_RE.search(body)
        p = _P_RE.search(body)
        label = clean_text(num.group(1)) if num else f"card-{len(out)}"
        title = clean_text(h3.group(1)) if h3 else ""
        summary = clean_text(p.group(1)) if p else ""
        text = (title + " " + summary).strip()
        if text:
            out.append((label, text))
    return out


# ------------------------------------------------------------------ metrics


def split_sentences(text: str) -> list[str]:
    """Split on [.!?] + whitespace/EOS; decimals and EOS periods survive."""
    parts = [p.strip() for p in _SENT_RE.split(text) if p.strip()]
    return parts


def tokenize_words(text: str) -> list[str]:
    """Words, numbers and percent tokens; punctuation-only runs dropped."""
    return _WORD_RE.findall(text)


def count_syllables(word: str) -> int:
    """Vowel-group heuristic: runs of [aeiouy] count 1; trailing silent 'e'
    subtracts 1 when >1 run; digits/percent/symbols count 1; floor 1."""
    w = word.lower().rstrip("%")
    if not re.search(r"[a-z]", w):
        return 1
    runs = len(re.findall(r"[aeiouy]+", w))
    if runs == 0:
        return 1
    if w.endswith("e") and runs > 1:
        runs -= 1
    return max(1, runs)


def flesch_kincaid_grade(words: int, sentences: int, syllables: int) -> float:
    return round(
        0.39 * (words / sentences) + 11.8 * (syllables / words) - 15.59, 2
    )


def flesch_reading_ease(words: int, sentences: int, syllables: int) -> float:
    return round(
        206.835 - 1.015 * (words / sentences) - 84.6 * (syllables / words), 2
    )


def jargon_hits(words: list[str]) -> list[str]:
    """Lexicon hits in `words` (case-insensitive; hyphen/apostrophe
    compounds match on ANY part), one hit per word token, in order."""
    out = []
    for w in words:
        parts = [p for p in re.split(r"['\-]+", w.lower()) if p]
        if any(p in JARGON_LEXICON for p in parts):
            out.append(w)
    return out


def score_block(label: str, text: str) -> dict:
    sentences = split_sentences(text) or [text]
    words = tokenize_words(text)
    if not words:
        return {
            "label": label,
            "words": 0,
            "sentences": len(sentences),
            "syllables": 0,
            "grade": 0.0,
            "ease": 0.0,
            "jargon_density": 0.0,
            "jargon_hits": [],
        }
    syl = sum(count_syllables(w) for w in words)
    hits = jargon_hits(words)
    return {
        "label": label,
        "words": len(words),
        "sentences": len(sentences),
        "syllables": syl,
        "grade": flesch_kincaid_grade(len(words), len(sentences), syl),
        "ease": flesch_reading_ease(len(words), len(sentences), syl),
        "jargon_density": round(len(hits) / len(words), 4),
        "jargon_hits": hits,
    }


# -------------------------------------------------------------------- checks


def check_site(site: Path) -> dict:
    index = site / "index.html"
    if not index.is_file():
        raise SystemExit(f"readability: missing {index}")
    index_html = index.read_text(encoding="utf-8")

    hero_parts = extract_hero_blocks(index_html)
    hero_text = " ".join(t for _, t in hero_parts)
    card_blocks = extract_card_blocks(index_html)

    scored: list[dict] = []
    if hero_parts:
        scored.append(score_block("hero", hero_text))
    for label, text in card_blocks:
        scored.append(score_block(label, text))

    findings: list[str] = []
    for b in scored:
        if b["grade"] > GRADE_MAX:
            findings.append(f"{b['label']}: grade {b['grade']} > {GRADE_MAX}")
        if b["jargon_density"] > JARGON_MAX:
            findings.append(
                f"{b['label']}: jargon density {b['jargon_density']} > {JARGON_MAX}"
            )

    grades = [b["grade"] for b in scored if b["words"]]
    jd = [b["jargon_density"] for b in scored if b["words"]]
    return {
        "pages": 1,
        "hero_parts": len(hero_parts),
        "cards": len(card_blocks),
        "blocks": len(scored),
        "grade_mean": round(sum(grades) / len(grades), 2) if grades else 0.0,
        "grade_max": max(grades) if grades else 0.0,
        "grade_min": min(grades) if grades else 0.0,
        "jargon_mean": round(sum(jd) / len(jd), 4) if jd else 0.0,
        "jargon_max": max(jd) if jd else 0.0,
        "thresholds": {"grade_max": GRADE_MAX, "jargon_max": JARGON_MAX},
        "scored": scored,
        "findings": findings,
        "site": str(site),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--site",
        default=str(Path(__file__).resolve().parent.parent / "site"),
        help="site root containing index.html",
    )
    ap.add_argument("--json", action="store_true", help="emit the envelope")
    args = ap.parse_args(argv)

    result = check_site(Path(args.site))
    if args.json:
        print(json.dumps(result, indent=1, ensure_ascii=False))
        return 2 if result["findings"] else 0

    print(
        f"READABILITY: blocks={result['blocks']} "
        f"(hero={result['hero_parts']} parts, cards={result['cards']}) | "
        f"grade mean={result['grade_mean']} max={result['grade_max']} "
        f"min={result['grade_min']} | jargon mean={result['jargon_mean']} "
        f"max={result['jargon_max']} | thresholds grade<="
        f"{result['thresholds']['grade_max']} jargon<="
        f"{result['thresholds']['jargon_max']}"
    )
    worst = sorted(
        (b for b in result["scored"] if b["words"]),
        key=lambda b: -b["grade"],
    )[:5]
    for b in worst:
        print(
            f"  top-5 grade: {b['label']}: grade={b['grade']} "
            f"ease={b['ease']} words={b['words']} "
            f"jargon={b['jargon_density']} {b['jargon_hits'][:6]}"
        )
    for f in result["findings"]:
        print(f"  FINDING: {f}")
    return 2 if result["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())