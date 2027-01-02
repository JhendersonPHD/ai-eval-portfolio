"""Project card balance checker (pure Python, stdlib only).

Scores showcase cards 0-100 on summary balance (40-280 chars) and tag
coverage (at least one tag, ideally at most five, no duplicates/empties).
``ok`` requires score >= 70 and no errors. Distinct from
``ft7_json_card_audit`` (full JSON card: title/metrics/demo/thumbnail) and
``ft7_blurb_len_check`` (word-count blurbs only). No I/O. Strict L2/L3 air-gap.
"""
SCHEMA = "l3-portfolio/ft7-card-grid-score/v1"

SUMMARY_MIN = 40
SUMMARY_MAX = 280
MIN_TAGS = 1
IDEAL_MAX_TAGS = 5
PASS_SCORE = 70


class CardGridScoreError(ValueError):
    """Raised for bad card inputs."""


def _clean_tags(tags):
    if tags is None:
        return []
    if not isinstance(tags, (list, tuple)):
        raise CardGridScoreError(f"tags must be a list, got {type(tags).__name__}")
    cleaned = []
    for tag in tags:
        if not isinstance(tag, str):
            raise CardGridScoreError(f"tag must be a string, got {tag!r}")
        cleaned.append(tag.strip().casefold())
    return cleaned


def score_card(card, *, summary_min=SUMMARY_MIN, summary_max=SUMMARY_MAX,
               min_tags=MIN_TAGS, ideal_max_tags=IDEAL_MAX_TAGS,
               pass_score=PASS_SCORE):
    """Score one card mapping (``summary``/``tags`` keys; ``id``/``slug`` optional)."""
    if not isinstance(card, dict):
        raise CardGridScoreError(f"card must be a mapping, got {type(card).__name__}")
    score, errors, warnings = 100, [], []
    summary = card.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        score -= 40
        errors.append("missing summary")
        summary_len = 0
    else:
        summary_len = len(summary.strip())
        if summary_len > summary_max:
            score -= 30
            errors.append(f"summary too long: {summary_len} > {summary_max} chars")
        elif summary_len < summary_min:
            score -= 20
            warnings.append(f"summary short: {summary_len} < {summary_min} chars")
    tags = _clean_tags(card.get("tags"))
    usable = [t for t in tags if t]
    if len(usable) < min_tags:
        score -= 30
        errors.append(f"missing tags: need at least {min_tags}")
    elif len(usable) == 1:
        score -= 10
        warnings.append("only one tag: add at least one more")
    if len(usable) > ideal_max_tags:
        score -= 5 * (len(usable) - ideal_max_tags)
        warnings.append(f"too many tags: {len(usable)} > {ideal_max_tags}")
    if len(usable) != len(set(usable)):
        score -= 10
        warnings.append("duplicate tags")
    if len(usable) != len(tags):
        score -= 5
        warnings.append("empty tag entries")
    score = max(0, min(100, score))
    return {"schema": SCHEMA, "id": card.get("id") or card.get("slug"),
            "ok": score >= pass_score and not errors, "score": score,
            "errors": errors, "warnings": warnings,
            "summary_len": summary_len, "tag_count": len(usable)}


def score_cards(cards, **kwargs):
    """Score a batch of cards, preserving order; bad cards reported, not raised."""
    if not isinstance(cards, (list, tuple)):
        raise CardGridScoreError("cards must be a list of mappings")
    out = []
    for index, card in enumerate(cards):
        try:
            result = score_card(card, **kwargs)
        except CardGridScoreError as exc:
            out.append({"index": index, "id": None, "ok": False, "score": 0,
                        "errors": [str(exc)], "warnings": [],
                        "summary_len": 0, "tag_count": 0})
        else:
            out.append({"index": index, **result})
    return out


def render_markdown(results):
    """Render scored cards as a Markdown report."""
    lines = [f"# Card grid score ({SCHEMA})", ""]
    for r in results:
        status = "OK" if r["ok"] else "FAIL"
        lines.append(f"- [{status}] {r.get('id') or r['index']}: score={r['score']} "
                     f"summary_len={r['summary_len']} tags={r['tag_count']}")
        for error in r["errors"]:
            lines.append(f"  - {error}")
        for warning in r["warnings"]:
            lines.append(f"  - warn: {warning}")
    lines.append("")
    return "\n".join(lines)
