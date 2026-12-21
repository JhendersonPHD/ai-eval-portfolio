#!/usr/bin/python3
"""build_callout_cards.py — case-study metric callout card strip generator (JSON -> HTML).

Synthetic before/after outcome metrics manifest:

    {"cards": [{"label": str, "value": str, "delta": str?,
                "direction": "up"|"down"|"flat"?, "note": str?}]}

-> one deterministic dark-theme accessible responsive HTML card strip,
   zero external CDN (inline <style> only, w310 palette family).

Laws:
- Schema law: top level must be an object with a ``cards`` list; absent or
  wrong type -> ``cards_missing`` violation + rc 1. Empty list -> rc 2 with
  a "No cards" notice on stderr (w310 empty-input law).
- Card laws: each card must be an object (``card_not_object``, skipped);
  ``label`` + ``value`` required non-empty strings
  (``label_missing``/``value_missing``, card skipped); ``direction`` must be
  one of up/down/flat, else ``direction_invalid`` + rendered flat.
- Delta law: ``delta`` rendered verbatim (escaped) when present; direction
  adds modifier class ``callout-delta--up`` (#4ade80) / ``--down`` (#f87171) /
  ``--flat`` (#94a3b8); no direction -> plain ``callout-delta``.
- Escape law: ``html.escape(value, quote=True)`` on title + every field.
- Landmark law: line 1 ``<section class="metric-callouts"
  aria-labelledby="callouts-heading">`` naming
  ``<h2 class="callouts-heading" id="callouts-heading">`` (escaped title);
  element order section > style > ul > li > (label, value, delta, note)
  spans; trailing newline.
- Zero-CDN law: inline ``<style>`` only — no ``<script>``, ``<link>``,
  ``url(``, ``@import``, ``xlink``.
- Dark-theme law: strip bg ``#101418``, card bg ``#161b22``, text
  ``#e5e7eb`` (w310 palette family).
- Responsive law: ``grid-template-columns: repeat(auto-fit, minmax(12rem, 1fr))``.
- rc laws: 0 clean; 1 unreadable/bad-JSON/not-object/cards_missing;
  2 missing arg or no cards.
- ``--out`` writes the snippet to a file else stdout; ``--title`` overrides
  the heading (default "Key Outcomes"); ``--report`` prints a stderr JSON
  payload {schema, n_cards, violations, html_sha256}
  (schema ``l3-portfolio/callout-cards-html/v1``, sort_keys).
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import sys

DIRECTIONS = ("up", "down", "flat")

STYLE_BLOCK = (
    "  <style>\n"
    "    .metric-callouts { background: #101418; color: #e5e7eb; padding: 1rem; }\n"
    "    .callouts { list-style: none; margin: 0; padding: 0; display: grid;\n"
    "      gap: 0.75rem;\n"
    "      grid-template-columns: repeat(auto-fit, minmax(12rem, 1fr)); }\n"
    "    .callout { background: #161b22; border: 1px solid #2a3038;\n"
    "      border-radius: 0.5rem; padding: 0.75rem; display: grid;\n"
    "      gap: 0.25rem; }\n"
    "    .callout-label { color: #94a3b8; font-size: 0.8rem; }\n"
    "    .callout-value { font-size: 1.6rem; font-weight: 700; }\n"
    "    .callout-delta { font-size: 0.9rem; font-weight: 600; }\n"
    "    .callout-delta--up { color: #4ade80; }\n"
    "    .callout-delta--down { color: #f87171; }\n"
    "    .callout-delta--flat { color: #94a3b8; }\n"
    "    .callout-note { color: #94a3b8; font-size: 0.75rem; }\n"
    "  </style>"
)


def _esc(value) -> str:
    return html.escape(str(value), quote=True)


def compute(payload) -> tuple[list[dict], list[dict]]:
    """Return (cards in document order, violations sorted by (kind, detail))."""
    violations: list[dict] = []
    cards: list[dict] = []
    if not isinstance(payload, dict):
        return cards, [{"kind": "cards_missing", "detail": "top level not an object"}]
    raw_cards = payload.get("cards")
    if not isinstance(raw_cards, list):
        return cards, [{"kind": "cards_missing", "detail": "cards absent or not a list"}]
    for index, item in enumerate(raw_cards):
        if not isinstance(item, dict):
            violations.append({"kind": "card_not_object", "detail": f"index {index}"})
            continue
        label = item.get("label")
        value = item.get("value")
        if not isinstance(label, str) or not label.strip():
            violations.append({"kind": "label_missing", "detail": f"index {index}"})
            continue
        if not isinstance(value, str) or not value.strip():
            violations.append({"kind": "value_missing", "detail": f"index {index}"})
            continue
        direction = item.get("direction")
        if direction is not None and direction not in DIRECTIONS:
            violations.append({"kind": "direction_invalid", "detail": f"index {index}"})
            direction = "flat"
        delta = item.get("delta")
        note = item.get("note")
        cards.append({
            "label": label,
            "value": value,
            "delta": delta if isinstance(delta, str) else None,
            "direction": direction,
            "note": note if isinstance(note, str) else None,
        })
    violations.sort(key=lambda violation: (violation["kind"], violation["detail"]))
    return cards, violations


def render(cards: list[dict], title: str) -> str:
    lines = [
        '<section class="metric-callouts" aria-labelledby="callouts-heading">',
        f'  <h2 class="callouts-heading" id="callouts-heading">{_esc(title)}</h2>',
        STYLE_BLOCK,
        '  <ul class="callouts">',
    ]
    for card in cards:
        lines.append('    <li class="callout">')
        lines.append(f'      <span class="callout-label">{_esc(card["label"])}</span>')
        lines.append(f'      <span class="callout-value">{_esc(card["value"])}</span>')
        if card["delta"] is not None:
            cls = ("callout-delta callout-delta--" + card["direction"]
                   if card["direction"] else "callout-delta")
            lines.append(f'      <span class="{cls}">{_esc(card["delta"])}</span>')
        if card["note"] is not None:
            lines.append(f'      <span class="callout-note">{_esc(card["note"])}</span>')
        lines.append("    </li>")
    lines.append("  </ul>")
    lines.append("</section>")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="metric callout card strip generator (JSON -> HTML)")
    parser.add_argument("manifest", help="callout cards JSON manifest path")
    parser.add_argument("--out", default=None, help="write the snippet to FILE")
    parser.add_argument("--title", default="Key Outcomes",
                        help="section heading text (default: Key Outcomes)")
    parser.add_argument("--report", action="store_true",
                        help="print a stderr JSON payload")
    args = parser.parse_args(argv)

    try:
        with open(args.manifest, encoding="utf-8") as handle:
            payload = json.load(handle)
    except OSError as exc:
        print(f"error: cannot read {args.manifest}: {exc}", file=sys.stderr)
        return 1
    except json.JSONDecodeError as exc:
        print(f"error: bad JSON: {exc}", file=sys.stderr)
        return 1

    cards, violations = compute(payload)
    if not cards:
        kinds = {violation["kind"] for violation in violations}
        if "cards_missing" in kinds:
            return 1
        print("No cards", file=sys.stderr)
        return 2

    snippet = render(cards, args.title)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(snippet)
    else:
        sys.stdout.write(snippet)

    if args.report:
        report = {
            "schema": "l3-portfolio/callout-cards-html/v1",
            "n_cards": len(cards),
            "violations": violations,
            "html_sha256": hashlib.sha256(snippet.encode("utf-8")).hexdigest(),
        }
        print(json.dumps(report, sort_keys=True), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
