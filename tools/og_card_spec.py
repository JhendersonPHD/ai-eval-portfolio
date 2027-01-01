#!/usr/bin/env python3
"""OG card spec generator: case-study JSON -> validated 1200x630 SVG card.

Pure Python, stdlib only. Accepts a bare case-study object, or a wrapper
``{"case_study": {...}}``. Required: non-blank ``title`` (<= 100 chars).
Optional: ``slug`` (``^[a-z0-9](?:[a-z0-9-]{0,78}[a-z0-9])?$``), ``summary``
(<= 200 chars), ``url`` (http/https with netloc), ``site_name``,
``published`` (ISO ``YYYY-MM-DD``), ``metrics`` (1-4 items, each a string
<= 60 chars or ``{"label", "value"}`` with both non-blank <= 60 chars),
``tags`` (<= 6 items, each <= 24 chars). Invalid required fields are
errors (exit 2, no SVG); missing optional fields are warnings (exit 1).

Renders a deterministic, accessible 1200x630 SVG in the house obsidian
style: root ``role="img"`` with ``<title>``/``<desc>`` first, XML-escaped
text, integer coordinates, no scripts. Title/summary are word-wrapped to
fixed character budgets and truncated with an ellipsis. ``--out`` writes
the SVG (stdout default); ``--json`` prints a spec summary
(schema ``l3-portfolio/og-card-spec/v1``, width/height, errors, warnings,
``svg_sha256``) instead of the SVG. Exit 0 clean, 1 warnings, 2 errors.
"""
import argparse
import hashlib
import html
import json
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

SCHEMA = "l3-portfolio/og-card-spec/v1"
WIDTH, HEIGHT = 1200, 630
PANEL, BORDER = "#0e131c", "#263042"
FG, MUTED, ACCENT = "#eef2f8", "#b9c5d8", "#3ad6f2"
_SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,78}[a-z0-9])?$")
_TITLE_MAX, _SUMMARY_MAX, _METRIC_MAX, _TAG_MAX = 100, 200, 60, 24
# Character budgets per rendered line at the chosen font sizes
# (0.60 * font-size per char, 80px title / 28px body, 1100px text area).
_TITLE_BUDGET, _SUMMARY_BUDGET = 22, 110


def _is_blank(value):
    return not isinstance(value, str) or not value.strip()


def _check_url(value):
    if _is_blank(value):
        return "missing"
    parsed = urlparse(value.strip())
    return "ok" if parsed.scheme in ("http", "https") and parsed.netloc else "invalid"


def _normalize_metric(item):
    if isinstance(item, str) and item.strip():
        return item.strip()
    if isinstance(item, dict) and not _is_blank(item.get("label")) and not _is_blank(item.get("value")):
        return f"{item['label'].strip()}: {item['value'].strip()}"
    return None


def validate_card(data):
    """Return (normalized_card, errors, warnings)."""
    if isinstance(data, dict) and isinstance(data.get("case_study"), dict):
        data = data["case_study"]
    if not isinstance(data, dict):
        return None, ["top level must be an object"], []
    errors, warnings = [], []
    card = {}
    if _is_blank(data.get("title")):
        errors.append("title_missing")
    elif len(data["title"].strip()) > _TITLE_MAX:
        errors.append("title_too_long")
    else:
        card["title"] = data["title"].strip()
    if data.get("slug") is not None:
        if not isinstance(data["slug"], str) or not _SLUG_RE.match(data["slug"]):
            errors.append("slug_invalid")
        else:
            card["slug"] = data["slug"]
    if data.get("summary") is not None:
        if _is_blank(data["summary"]):
            errors.append("summary_invalid")
        elif len(data["summary"].strip()) > _SUMMARY_MAX:
            errors.append("summary_too_long")
        else:
            card["summary"] = data["summary"].strip()
    if data.get("url") is not None:
        status = _check_url(data["url"])
        if status == "invalid":
            errors.append("url_invalid")
        else:
            card["url"] = data["url"].strip()
    elif data.get("url") is None:
        warnings.append("url_missing")
    if data.get("site_name") is not None and not _is_blank(data["site_name"]):
        card["site_name"] = data["site_name"].strip()
    if data.get("published") is not None:
        try:
            date.fromisoformat(str(data["published"]).strip())
            card["published"] = str(data["published"]).strip()
        except ValueError:
            warnings.append("published_invalid")
    if data.get("metrics") is not None:
        if not isinstance(data["metrics"], list) or not 1 <= len(data["metrics"]) <= 4:
            errors.append("bad_metric_count")
        else:
            metrics = [_normalize_metric(item) for item in data["metrics"]]
            if any(item is None or len(item) > _METRIC_MAX for item in metrics):
                errors.append("bad_metric")
            else:
                card["metrics"] = metrics
    if data.get("tags") is not None:
        if not isinstance(data["tags"], list) or len(data["tags"]) > 6:
            errors.append("bad_tag_count")
        elif any(_is_blank(tag) or len(tag.strip()) > _TAG_MAX for tag in data["tags"]):
            errors.append("bad_tag")
        else:
            card["tags"] = [tag.strip() for tag in data["tags"]]
    if errors:
        return None, errors, warnings
    return card, errors, warnings


def wrap_text(text, budget):
    """Word-wrap to ``budget`` chars/line; truncate overflow with ellipsis."""
    lines, current = [], ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if len(candidate) <= budget:
            current = candidate
        elif current:
            lines.append(current)
            current = word
        else:  # single word longer than the budget: hard-split it
            while len(word) > budget:
                lines.append(word[:budget])
                word = word[budget:]
            current = word
    if current:
        lines.append(current)
    return lines


def _truncate_lines(lines, max_lines):
    if len(lines) <= max_lines:
        return lines
    kept = lines[:max_lines]
    kept[-1] = kept[-1].rstrip(".") + "…"
    return kept


def render_svg(card):
    """Render the validated card as a 1200x630 SVG string."""
    title_lines = _truncate_lines(wrap_text(card["title"], _TITLE_BUDGET), 3)
    summary_lines = _truncate_lines(
        wrap_text(card.get("summary", ""), _SUMMARY_BUDGET), 3)
    kicker = (card.get("site_name") or "L3 PORTFOLIO — AI EVAL").upper()
    footer_parts = [p for p in (card.get("slug"), card.get("published")) if p]
    if card.get("url"):
        host = urlparse(card["url"]).netloc
        if host:
            footer_parts.append(host)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
        f'viewBox="0 0 {WIDTH} {HEIGHT}" role="img" '
        f'aria-label="{html.escape(card["title"], quote=True)}">',
        f"<title>{html.escape(card['title'])}</title>",
        f"<desc>{html.escape(card.get('summary', ''))}</desc>",
        f'<rect width="{WIDTH}" height="{HEIGHT}" fill="{PANEL}"/>',
        f'<rect x="1" y="1" width="{WIDTH - 2}" height="{HEIGHT - 2}" fill="none" stroke="{BORDER}"/>',
        f'<text x="60" y="90" font-family="monospace" font-size="26" fill="{ACCENT}">'
        f'{html.escape(kicker)}</text>',
    ]
    y = 190
    for line in title_lines:
        parts.append(f'<text x="60" y="{y}" font-family="sans-serif" font-size="80" '
                     f'font-weight="bold" fill="{FG}">{html.escape(line)}</text>')
        y += 100
    if summary_lines:
        y += 20
        for line in summary_lines:
            parts.append(f'<text x="60" y="{y}" font-family="sans-serif" font-size="28" '
                         f'fill="{MUTED}">{html.escape(line)}</text>')
            y += 42
    for index, metric in enumerate(card.get("metrics", [])):
        x = 60 + index * 285
        parts.append(f'<rect x="{x}" y="470" width="265" height="64" fill="none" '
                     f'stroke="{BORDER}"/>')
        parts.append(f'<text x="{x + 12}" y="510" font-family="monospace" font-size="20" '
                     f'fill="{FG}">{html.escape(metric[:32])}</text>')
    if footer_parts:
        parts.append(f'<text x="60" y="600" font-family="monospace" font-size="22" '
                     f'fill="{MUTED}">{html.escape("  ·  ".join(footer_parts))}</text>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def build_spec(card, errors, warnings, svg):
    return {"schema": SCHEMA, "width": WIDTH, "height": HEIGHT,
            "errors": errors, "warnings": warnings,
            "svg_sha256": hashlib.sha256(svg.encode()).hexdigest() if svg else None,
            "has_metrics": bool(card and card.get("metrics")),
            "has_summary": bool(card and card.get("summary"))}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="case-study JSON file")
    ap.add_argument("--json", action="store_true",
                    help="print JSON spec instead of the SVG")
    ap.add_argument("--out", default=None, help="write SVG to this path")
    args = ap.parse_args(argv)
    try:
        data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"og_card_spec: {exc}", file=sys.stderr)
        return 2
    card, errors, warnings = validate_card(data)
    if errors:
        print(json.dumps(build_spec(None, errors, warnings, None), indent=2))
        return 2
    svg = render_svg(card)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(svg, encoding="utf-8")
    if args.json:
        print(json.dumps(build_spec(card, errors, warnings, svg), indent=2))
    else:
        print(svg, end="")
    return 1 if warnings else 0


if __name__ == "__main__":
    raise SystemExit(main())
