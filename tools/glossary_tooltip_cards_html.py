#!/usr/bin/env python3
"""glossary_tooltip_cards_html.py — plain-English glossary tooltip cards (JSON -> HTML).

Schema: l3-portfolio/glossary-tooltip-cards/v1

    {
      "schema": "l3-portfolio/glossary-tooltip-cards/v1",
      "title": "Eval terms in plain English",
      "terms": [
        {"term": "ECE", "expansion": "expected calibration error",
         "explanation": "A single number for how far ...",
         "category": "Calibration",          # optional
         "see_also": ["Brier"]}              # optional str or list[str]
      ]
    }

Emits ONE embeddable dark-theme-friendly accessible HTML FRAGMENT: zero-JS
`<abbr title>` native tooltips + native `<details>/<summary>` disclosure
cards (zero external CDN, zero script tags, zero keyboard traps — summary
is natively focusable). Pure stdlib: json, sys, re.

Term family is compatible with notes/plain-english-glossary.json
(l3-portfolio/plain-english-glossary/v1) so the site's tooltip surface can
swap its inline-JS injector for this zero-JS builder via a thin adapter.

Laws (all fail-closed with rc 2 and a pinned kind on stderr):

  SCHEMA      spec must be a dict with schema == l3-portfolio/metric... v1.
  TITLE       non-empty string (or --title override).
  TERM-COUNT  3..12 terms inclusive (boundary-exact: 2 and 13 fail).
  TERM-ORDER  cards render in INPUT order, never sorted.
  DUP-TERM    casefold + whitespace-collapsed duplicate headword fails
              (first-occurrence-wins is the OTHER family's law; here dup = violation).
  EXPANSION   optional non-empty string -> <abbr title="expansion">term</abbr>;
              absent/empty -> plain headword text, no abbr element.
  EXPLANATION required non-empty string, the <details> body.
  SEE-ALSO    optional str or list[str]; every target must casefold-resolve
              to a term in this spec (self-reference allowed; dangling fails).
  SLUG        slugify: casefold, non-alphanumeric runs -> single "-",
              trim "-"; in-spec collisions get "-2", "-3" suffixes; see-also
              links are href="#<slug>".
  CATEGORY    optional string; rendered as a muted <span> only when non-empty.
  NO-JS       output contains zero "<script" (zero-JS law, pinned).
  ESCAPE      &, <, > escaped in every text node and attribute.
  ACCESSIBILITY  <section aria-labelledby="gtc-h"> + <h2 id="gtc-h"> + <ol>
              card list; <summary> carries the headword (native focus target).
  DETERMINISM same input -> byte-identical output.
  rc          0 success; 2 usage / bad-spec-json / first fail-closed violation.

Embedded-use note: ids use the fixed "gtc-" prefix, so TWO fragments on one
page collide (duplicate-id law). One fragment per page, or renamespace.
"""

from __future__ import annotations

import json
import re
import sys

SCHEMA = "l3-portfolio/glossary-tooltip-cards/v1"

MIN_TERMS = 3
MAX_TERMS = 12


class Fail(Exception):
    """Fail-closed validation error carrying a pinned kind name."""

    def __init__(self, kind: str) -> None:
        super().__init__(kind)
        self.kind = kind


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def esc_attr(s: str) -> str:
    return esc(s).replace('"', "&quot;")


def fold(s: str) -> str:
    """DUP-TERM / see-also resolution key: casefold + collapse whitespace."""
    return re.sub(r"\s+", " ", s.casefold()).strip()


def slugify(term: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", term.casefold()).strip("-")
    return s or "term"


def assign_slugs(terms: list[str]) -> dict[str, str]:
    """Deterministic slug per term; collisions get -2/-3 suffixes (input order)."""
    out: dict[str, str] = {}
    seen: dict[str, int] = {}
    for t in terms:
        base = slugify(t)
        n = seen.get(base, 0) + 1
        seen[base] = n
        out[t] = base if n == 1 else "%s-%d" % (base, n)
    return out


def _opt_str(v: object, kind: str) -> str | None:
    if v is None:
        return None
    if not isinstance(v, str) or not v.strip():
        raise Fail(kind)
    return v.strip()


def validate(spec: object, title_override: str | None) -> tuple[str, list[dict]]:
    """Return (title, validated term rows) in input order."""
    if not isinstance(spec, dict):
        raise Fail("bad-schema")
    if spec.get("schema") != SCHEMA:
        raise Fail("bad-schema")
    title = title_override if title_override is not None else spec.get("title")
    if not isinstance(title, str) or not title.strip():
        raise Fail("bad-title")
    terms = spec.get("terms")
    if not isinstance(terms, list):
        raise Fail("bad-terms")
    if not (MIN_TERMS <= len(terms) <= MAX_TERMS):
        raise Fail("term-count")
    rows: list[dict] = []
    by_fold: dict[str, dict] = {}
    for t in terms:
        if not isinstance(t, dict):
            raise Fail("bad-entry")
        term = t.get("term")
        if not isinstance(term, str) or not term.strip():
            raise Fail("bad-term")
        term = term.strip()
        key = fold(term)
        if key in by_fold:
            raise Fail("dup-term")
        expansion = _opt_str(t.get("expansion"), "bad-expansion")
        explanation = t.get("explanation")
        if not isinstance(explanation, str) or not explanation.strip():
            raise Fail("bad-explanation")
        category = t.get("category", "")
        if not isinstance(category, str):
            raise Fail("bad-category")
        see_raw = t.get("see_also")
        see: list[str] = []
        if see_raw is not None:
            if isinstance(see_raw, str):
                see = [see_raw]
            elif isinstance(see_raw, list) and all(isinstance(x, str) for x in see_raw):
                see = list(see_raw)
            else:
                raise Fail("bad-see-also")
        row = {
            "term": term,
            "expansion": expansion,
            "explanation": explanation.strip(),
            "category": category.strip(),
            "see_also": [s.strip() for s in see if s.strip()],
        }
        by_fold[key] = row
        rows.append(row)
    slugs = assign_slugs([r["term"] for r in rows])
    for r in rows:
        r["slug"] = slugs[r["term"]]
        for s in r["see_also"]:
            if fold(s) not in by_fold:
                raise Fail("dangling-see-also")
    return title, rows


def render(spec: object, title_override: str | None = None) -> tuple[str, dict]:
    """Return (html_text, payload). Raises Fail(kind) on the first violation."""
    title, rows = validate(spec, title_override)
    if title_override is None:
        title = spec.get("title", "").strip()  # type: ignore[union-attr]
    lines: list[str] = []
    lines.append('<section class="gtc" aria-labelledby="gtc-h">')
    lines.append('<h2 id="gtc-h">%s</h2>' % esc(title))
    lines.append('<ol class="gtc-cards">')
    for r in rows:
        head = (
            '<abbr title="%s">%s</abbr>' % (esc_attr(r["expansion"]), esc(r["term"]))
            if r["expansion"]
            else esc(r["term"])
        )
        cat = (
            ' <span class="gtc-cat">%s</span>' % esc(r["category"])
            if r["category"]
            else ""
        )
        lines.append('<li class="gtc-card">')
        lines.append("<details>")
        lines.append("<summary>%s%s</summary>" % (head, cat))
        lines.append("<p>%s</p>" % esc(r["explanation"]))
        if r["see_also"]:
            links = ", ".join(
                '<a href="#%s">%s</a>' % (by_slug_target(rows, s), esc(s))
                for s in r["see_also"]
            )
            lines.append('<p class="gtc-see">See also: %s</p>' % links)
        lines.append("</details>")
        lines.append("</li>")
    lines.append("</ol>")
    lines.append("</section>")
    out = "\n".join(lines) + "\n"

    payload = {
        "schema": SCHEMA,
        "title": title,
        "terms": [
            {
                "term": r["term"],
                "slug": r["slug"],
                "expansion": r["expansion"],
                "explanation": r["explanation"],
                "category": r["category"],
                "see_also": r["see_also"],
            }
            for r in rows
        ],
        "bytes": len(out.encode("utf-8")),
    }
    return out, payload


def by_slug_target(rows: list[dict], name: str) -> str:
    for r in rows:
        if fold(r["term"]) == fold(name):
            return r["slug"]
    return slugify(name)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    title_override: str | None = None
    as_json = False
    pos: list[str] = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--json":
            as_json = True
            i += 1
        elif a == "--title" and i + 1 < len(argv):
            title_override = argv[i + 1]
            i += 2
        else:
            pos.append(a)
            i += 1
    if len(pos) != 1:
        print("usage: glossary_tooltip_cards_html.py <spec.json> [--json] [--title T]", file=sys.stderr)
        return 2
    try:
        with open(pos[0], encoding="utf-8") as fh:
            spec = json.load(fh)
    except (OSError, json.JSONDecodeError):
        print("glossary_tooltip_cards_html: bad-spec-json", file=sys.stderr)
        return 2
    try:
        out, payload = render(spec, title_override)
    except Fail as f:
        print("glossary_tooltip_cards_html: %s" % f.kind, file=sys.stderr)
        return 2
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        sys.stdout.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())