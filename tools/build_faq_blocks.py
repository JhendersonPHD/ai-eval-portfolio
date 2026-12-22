#!/usr/bin/python3
"""build_faq_blocks.py — JSON -> accessible FAQ accordion HTML snippet generator.

Synthetic Q&A manifest:

    {"faqs": [{"q": str, "a": str, "id"?: str, "open"?: bool}]}

-> one deterministic HTML block set using NATIVE <details>/<summary>
   accordion semantics (zero JS, zero CDN).

Laws:
- Schema law: top level must be an object with an ``faqs`` list; absent or
  wrong type -> ``faqs_missing`` violation + rc 1. Empty list -> rc 2 with
  a "No FAQs" notice on stderr (w315 structural-vs-empty law).
- FAQ laws: each entry must be an object (``faq_not_object``, skipped);
  ``q`` + ``a`` required non-empty strings (``q_missing``/``a_missing``,
  skipped); ``id`` optional — absent -> auto-slug from ``q`` (w314 slug
  law: ``[^a-z0-9]+`` -> ``-``, both-side strip, empty -> ``section``);
  present but not a non-empty string -> ``id_invalid`` + auto-slug;
  rendered ids collision-suffixed ``-2``/``-3`` first-wins (w307 law);
  ``open`` must be a bool, else ``open_invalid`` + rendered closed.
- Open law: ``open: true`` renders the native ``open`` attribute (no JS).
- Answer law: ``a`` split on blank lines -> one ``<p>`` per non-empty
  chunk; whitespace-only chunks dropped.
- Escape law: ``html.escape(value, quote=True)`` on title + every field.
- Landmark law: line 1 ``<section class="faq" aria-labelledby="faq-heading">``
  naming ``<h2 class="faq-heading" id="faq-heading">`` (escaped title,
  default "FAQ"); then one ``<details class="faq-item">`` per FAQ;
  element order section > h2 > details; per block: summary first child
  then ``<p>`` answer(s); trailing newline.
- Zero-JS/zero-CDN law: no ``<script>``, ``<link>``, ``onclick``, ``url(``,
  ``@import``.
- rc laws: 0 clean; 1 unreadable/bad-JSON/not-object/faqs_missing;
  2 missing arg or no FAQs.
- ``--out`` writes the snippet to a file else stdout; ``--title`` overrides
  the heading (default "FAQ"); ``--report`` prints a stderr JSON payload
  {schema, n_faqs, violations, html_sha256}
  (schema ``l3-portfolio/faq-blocks-html/v1``, sort_keys).
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sys


def _esc(value) -> str:
    return html.escape(str(value), quote=True)


def _slug(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "section"


def compute(payload) -> tuple[list[dict], list[dict]]:
    """Return (faqs in document order, violations sorted by (kind, detail))."""
    violations: list[dict] = []
    faqs: list[dict] = []
    seen: dict[str, int] = {}
    if not isinstance(payload, dict):
        return faqs, [{"kind": "faqs_missing", "detail": "top level not an object"}]
    raw_faqs = payload.get("faqs")
    if not isinstance(raw_faqs, list):
        return faqs, [{"kind": "faqs_missing", "detail": "faqs absent or not a list"}]
    for index, item in enumerate(raw_faqs):
        if not isinstance(item, dict):
            violations.append({"kind": "faq_not_object", "detail": f"index {index}"})
            continue
        question = item.get("q")
        answer = item.get("a")
        if not isinstance(question, str) or not question.strip():
            violations.append({"kind": "q_missing", "detail": f"index {index}"})
            continue
        if not isinstance(answer, str) or not answer.strip():
            violations.append({"kind": "a_missing", "detail": f"index {index}"})
            continue
        explicit = item.get("id")
        if explicit is None:
            ident = _slug(question)
        elif isinstance(explicit, str) and explicit.strip():
            ident = explicit
        else:
            violations.append({"kind": "id_invalid", "detail": f"index {index}"})
            ident = _slug(question)
        count = seen.get(ident, 0) + 1
        seen[ident] = count
        if count > 1:
            ident = f"{ident}-{count}"
        is_open = item.get("open")
        if is_open is not None and not isinstance(is_open, bool):
            violations.append({"kind": "open_invalid", "detail": f"index {index}"})
            is_open = False
        faqs.append({"q": question, "a": answer, "id": ident,
                     "open": bool(is_open)})
    violations.sort(key=lambda violation: (violation["kind"], violation["detail"]))
    return faqs, violations


def render(faqs: list[dict], title: str) -> str:
    lines = [
        '<section class="faq" aria-labelledby="faq-heading">',
        f'  <h2 class="faq-heading" id="faq-heading">{_esc(title)}</h2>',
    ]
    for faq in faqs:
        open_attr = " open" if faq["open"] else ""
        lines.append(f'  <details class="faq-item" id="{_esc(faq["id"])}"{open_attr}>')
        lines.append(f"    <summary>{_esc(faq['q'])}</summary>")
        for chunk in faq["a"].split("\n\n"):
            chunk = chunk.strip()
            if chunk:
                lines.append(f"    <p>{_esc(chunk)}</p>")
        lines.append("  </details>")
    lines.append("</section>")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="FAQ accordion snippet generator (JSON -> HTML)")
    parser.add_argument("manifest", help="FAQ pairs JSON manifest path")
    parser.add_argument("--out", default=None, help="write the snippet to FILE")
    parser.add_argument("--title", default="FAQ",
                        help="section heading text (default: FAQ)")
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

    faqs, violations = compute(payload)
    if not faqs:
        kinds = {violation["kind"] for violation in violations}
        if "faqs_missing" in kinds:
            return 1
        print("No FAQs", file=sys.stderr)
        return 2

    snippet = render(faqs, args.title)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(snippet)
    else:
        sys.stdout.write(snippet)

    if args.report:
        report = {
            "schema": "l3-portfolio/faq-blocks-html/v1",
            "n_faqs": len(faqs),
            "violations": violations,
            "html_sha256": hashlib.sha256(snippet.encode("utf-8")).hexdigest(),
        }
        print(json.dumps(report, sort_keys=True), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
