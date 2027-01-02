"""OCR label normalizer / fuzzy matcher (pure stdlib).

Compares noisy screen-read (OCR) text against ground-truth GUI
button labels. Normalization folds accents, case, punctuation and
common OCR confusions (``0``->``o``, ``1``/``|``->``l``, ``5``->``s``,
``8``->``b``); similarity is a Levenshtein ratio. No CLI.

Public API: ``normalize_ocr``, ``edit_distance``, ``similarity``,
``match_label``, ``best_match``, ``match_labels``.
Report schema ``l3-portfolio/wt4-ocr-norm-match/v1``.
"""
import re
import unicodedata

SCHEMA = "l3-portfolio/wt4-ocr-norm-match/v1"
DEFAULT_THRESHOLD = 0.8
_CONFUSIONS = str.maketrans({"0": "o", "1": "l", "|": "l", "5": "s", "8": "b"})


def normalize_ocr(text, confusions=True):
    """Normalize noisy OCR text for label comparison.

    Strips accents, lowercases, folds OCR confusions (optional),
    collapses punctuation/whitespace to single spaces, strips ends.
    """
    if text is None:
        return ""
    decomposed = unicodedata.normalize("NFKD", str(text))
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    folded = stripped.lower()
    if confusions:
        folded = folded.translate(_CONFUSIONS)
    return re.sub(r"[^a-z0-9]+", " ", folded).strip()


def edit_distance(a, b):
    """Levenshtein distance between two strings (two-row DP)."""
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def similarity(a, b):
    """1 - distance/max_len on normalized inputs; 1.0 if both empty."""
    na, nb = normalize_ocr(a), normalize_ocr(b)
    if not na and not nb:
        return 1.0
    if not na or not nb:
        return 0.0
    return 1.0 - edit_distance(na, nb) / max(len(na), len(nb))


def match_label(observed, expected, threshold=DEFAULT_THRESHOLD):
    """Score ``observed`` OCR text against one expected label."""
    if not 0 <= threshold <= 1:
        raise ValueError("threshold must be in [0, 1]")
    score = similarity(observed, expected)
    return {"schema": SCHEMA, "observed": normalize_ocr(observed),
            "expected": normalize_ocr(expected), "score": round(score, 4),
            "threshold": threshold, "match": score >= threshold}


def best_match(observed, candidates, threshold=DEFAULT_THRESHOLD):
    """Return the highest-scoring candidate (ties: first), or None if empty."""
    if not candidates:
        return None
    best = max((match_label(observed, c, threshold=threshold) for c in candidates),
               key=lambda r: r["score"])
    best["candidate"] = best["expected"]
    return best


def match_labels(pairs, threshold=DEFAULT_THRESHOLD):
    """Score ``(observed, expected)`` pairs; return (results, report)."""
    results = [match_label(o, e, threshold=threshold) for o, e in pairs]
    return results, {"schema": SCHEMA, "checked": len(results),
                     "matched": sum(1 for r in results if r["match"]),
                     "entries": results}
