"""Reading level estimator for case-study intros (pure Python, stdlib).

Estimates average words per sentence plus Flesch Reading Ease and
Flesch-Kincaid grade from plain prose, with an executive-friendly
gate (default: <= 25 words/sentence and Flesch >= 60). Distinct from
the read-time modules (``case_study_readtime``, ``ft7_case_read_min``,
``reading_time_est``), which estimate minutes, not sentence length or
grade level. Sentence splitting is abbreviation-aware (``Dr.``,
``e.g.``, decimals, ellipses do not split).

Public API:
    split_sentences(text) -> list[str]
    count_words(text) -> int
    count_syllables(word) -> int
    average_words_per_sentence(text) -> float
    flesch_reading_ease(text) -> float
    flesch_kincaid_grade(text) -> float
    estimate_reading_level(text, *, max_avg_words_per_sentence=25.0,
                           min_flesch=60.0) -> dict
    is_executive_friendly(text, **kwargs) -> bool
    render_markdown(report) -> str
"""
import re

SCHEMA = "l3-portfolio/ft7-rd-lvl-q13/v1"
DEFAULT_MAX_AVG_WORDS = 25.0
DEFAULT_MIN_FLESCH = 60.0
_ABBREV_RE = re.compile(
    r"\b(?:dr|mr|mrs|ms|prof|sr|jr|st|vs|etc|e\.g|i\.e|a\.m|p\.m|u\.s|"
    r"u\.k|inc|corp|ltd|fig|no|al|approx|dept|est)\.", re.IGNORECASE)
_SENT_END_RE = re.compile(r"(?<=[.!?])\s+(?=[\"'(\[]?[A-Z0-9])")
_WORD_RE = re.compile(r"[A-Za-z]+(?:['-][A-Za-z]+)*|\d+(?:\.\d+)?")
_VOWEL_GROUPS_RE = re.compile(r"[aeiouy]+")


class RdLvlError(ValueError):
    """Raised for bad text or thresholds."""


def _check_threshold(name, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or value != value or value in (float("inf"), float("-inf")):
        raise RdLvlError(f"{name} must be a finite number, got {value!r}")
    return float(value)


def _check_text(text):
    if not isinstance(text, str):
        raise RdLvlError(f"text must be a string, got {text!r}")
    return text


def split_sentences(text):
    """Split prose into sentences; abbreviations/decimals/ellipses kept."""
    _check_text(text)
    protected = _ABBREV_RE.sub(lambda m: m.group(0).replace(".", "\x00"), text)
    protected = re.sub(r"(?<=\d)\.(?=\d)", "\x00", protected)
    protected = protected.replace("...", "\x00\x00\x00")
    parts = _SENT_END_RE.split(protected)
    sentences = []
    for part in parts:
        cleaned = part.replace("\x00", ".").strip()
        if cleaned:
            sentences.append(cleaned)
    return sentences


def count_words(text):
    """Count word tokens (letters with internal ' / -, or numbers)."""
    _check_text(text)
    return len(_WORD_RE.findall(text))


def count_syllables(word):
    """Heuristic syllable count: vowel groups, silent trailing e, min 1."""
    letters = re.sub(r"[^a-z]", "", word.lower())
    if not letters:
        return 0
    if len(letters) <= 3:
        return 1
    count = len(_VOWEL_GROUPS_RE.findall(letters))
    if letters.endswith("e") and not letters.endswith(("le", "ee", "ye")):
        count -= 1
    return max(1, count)


def _stats(text):
    sentences = split_sentences(text)
    words = count_words(text)
    syllables = sum(count_syllables(w) for w in _WORD_RE.findall(text))
    return sentences, words, syllables


def average_words_per_sentence(text):
    """Mean words per sentence; 0.0 for empty text."""
    sentences, words, _ = _stats(_check_text(text))
    return words / len(sentences) if sentences else 0.0


def flesch_reading_ease(text):
    """Flesch Reading Ease (0-100+); 0.0 for empty text."""
    sentences, words, syllables = _stats(_check_text(text))
    if not sentences or not words:
        return 0.0
    return 206.835 - 1.015 * (words / len(sentences)) \
        - 84.6 * (syllables / words)


def flesch_kincaid_grade(text):
    """Flesch-Kincaid grade level; 0.0 for empty text."""
    sentences, words, syllables = _stats(_check_text(text))
    if not sentences or not words:
        return 0.0
    return 0.39 * (words / len(sentences)) + 11.8 * (syllables / words) - 29.39


def estimate_reading_level(text, *, max_avg_words_per_sentence=DEFAULT_MAX_AVG_WORDS,
                           min_flesch=DEFAULT_MIN_FLESCH):
    """Estimate reading level and apply the executive-friendly gate."""
    _check_text(text)
    max_avg = _check_threshold("max_avg_words_per_sentence",
                               max_avg_words_per_sentence)
    min_flesch = _check_threshold("min_flesch", min_flesch)
    sentences, words, syllables = _stats(text)
    avg = words / len(sentences) if sentences else 0.0
    ease = flesch_reading_ease(text) if sentences else 0.0
    grade = flesch_kincaid_grade(text) if sentences else 0.0
    ok = bool(sentences) and avg <= max_avg and ease >= min_flesch
    return {"schema": SCHEMA, "words": words, "sentences": len(sentences),
            "syllables": syllables, "avg_words_per_sentence": round(avg, 4),
            "flesch_reading_ease": round(ease, 4),
            "flesch_kincaid_grade": round(grade, 4),
            "max_avg_words_per_sentence": max_avg, "min_flesch": min_flesch,
            "ok": ok}


def is_executive_friendly(text, **kwargs):
    """True iff the text passes the executive-friendly gate."""
    return estimate_reading_level(text, **kwargs)["ok"]


def render_markdown(report):
    """Render an estimate_reading_level report as Markdown."""
    return ("## Reading level\n\n"
            f"- words: {report['words']} | sentences: {report['sentences']} | "
            f"avg words/sentence: {report['avg_words_per_sentence']} "
            f"(max {report['max_avg_words_per_sentence']})\n"
            f"- flesch reading ease: {report['flesch_reading_ease']} "
            f"(min {report['min_flesch']}) | flesch-kincaid grade: "
            f"{report['flesch_kincaid_grade']} | ok: {report['ok']}\n")
