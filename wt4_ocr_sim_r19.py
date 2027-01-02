"""Label token overlap (pure stdlib).

Fuzzy OCR button-text similarity with punctuation-folded Jaccard
tokens: text is lowercased, punctuation folds to word boundaries,
and alphanumeric tokens are compared by Jaccard overlap (plus a
containment variant, ``|A & B| / min(|A|, |B|)``). Both empty ->
1.0; one empty -> 0.0. No CLI.

Public API: ``fold_text``, ``tokenize``, ``jaccard_similarity``,
``containment``, ``score_pair``, ``evaluate_pairs``.
Report schema ``l3-portfolio/wt4-ocr-sim-r19/v1``.
"""
import re

SCHEMA = "l3-portfolio/wt4-ocr-sim-r19/v1"
DEFAULT_THRESHOLDS = (0.5, 0.8, 1.0)

_PUNCT_RE = re.compile(r"[^a-z0-9]+")
_TOKEN_RE = re.compile(r"[a-z0-9]+")


def fold_text(text):
    """Lowercase and fold every run of non-alphanumerics to one space."""
    if not isinstance(text, str):
        raise ValueError(f"text must be a string, got {text!r}")
    return _PUNCT_RE.sub(" ", text.lower()).strip()


def tokenize(text):
    """Set of alphanumeric tokens after punctuation folding."""
    return set(_TOKEN_RE.findall(fold_text(text)))


def _sets(a, b):
    return tokenize(a), tokenize(b)


def jaccard_similarity(a, b):
    """Jaccard overlap of folded tokens; 1.0 when both empty."""
    ta, tb = _sets(a, b)
    if not ta and not tb:
        return 1.0
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def containment(a, b):
    """Fraction of the smaller token set present in the larger."""
    ta, tb = _sets(a, b)
    if not ta and not tb:
        return 1.0
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / min(len(ta), len(tb))


def score_pair(pred, gold, thresholds=DEFAULT_THRESHOLDS):
    """Score one OCR reading against its golden label."""
    jaccard = jaccard_similarity(pred, gold)
    return {
        "jaccard": jaccard,
        "containment": containment(pred, gold),
        "exact_folded": fold_text(pred) == fold_text(gold),
        "passes": {str(t): jaccard >= t for t in thresholds},
    }


def evaluate_pairs(pairs, thresholds=DEFAULT_THRESHOLDS):
    """Score (pred, gold) pairs; return (entries, aggregate report)."""
    entries = [score_pair(p, g, thresholds) for p, g in pairs]
    n = len(entries)
    report = {
        "schema": SCHEMA,
        "checked": n,
        "mean_jaccard": sum(e["jaccard"] for e in entries) / n if n else 0.0,
        "mean_containment": sum(e["containment"] for e in entries) / n if n else 0.0,
        "exact_folded_rate": sum(e["exact_folded"] for e in entries) / n if n else 0.0,
    }
    for t in thresholds:
        report[f"pass@{t}"] = sum(e["passes"][str(t)] for e in entries) / n if n else 0.0
    return entries, report
