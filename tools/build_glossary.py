#!/usr/bin/env python3
"""build_glossary.py — eval benchmark glossary HTML-table builder (wave 307).

Turns plain-English AI-eval term JSON into an accessible, searchable HTML
table snippet with ZERO external CDN (one embedded vanilla-JS filter; the
page needs no network, no framework, no build).

Input law: a JSON array of term objects, or ``{"terms": [...]}``. Each term:
  term         str, REQUIRED, non-empty (the headword)
  definition   str, REQUIRED, non-empty (plain-English definition)
  category     str, optional (default "General")
  see_also     str | list[str], optional (cross-references)
  source       str, optional (URL, rendered as rel="noopener" link)

Rendering law: rows sorted case-insensitively by term; each row carries a
slug id (``term-<slug>``; duplicate slugs get ``-2``, ``-3`` … suffixes) so
any term is linkable; ``<th scope="col">`` header + ``<th scope="row">``
headwords; ``data-category`` on every row; a search input + aria-live count
region above the table; everything html-escaped. ONE snippet per page
(ids are fixed — embedding twice collides).

Validation issues (each {term, kind, detail}), kinds: not_an_object,
not_a_string, empty_term, empty_definition, duplicate_term (casefold law;
first occurrence wins). Issues never block rendering; they set rc 2.

Exit codes: 0 clean · 2 validation issues · 1 usage/parse error.
Flags: --json PATH (default: built-in eval glossary), --out PATH
       (default stdout), --title, --caption, --report (print issues JSON).
Importable: slugify, load_terms, validate, render.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_JSON = REPO / "glossary.json"

DEFAULT_TERMS = [
    {"term": "pass@k", "category": "Metrics",
     "definition": "Probability that at least one of k sampled solutions "
                   "passes the unit tests; the headline code-generation "
                   "metric (HumanEval/BigCodeBench).",
     "see_also": ["HumanEval"]},
    {"term": "BLEU", "category": "Metrics",
     "definition": "n-gram overlap score between machine translation and "
                   "reference translations, with a brevity penalty; classic "
                   "MT metric, weak on paraphrase.",
     "see_also": ["ROUGE"]},
    {"term": "ROUGE", "category": "Metrics",
     "definition": "Recall-oriented n-gram / longest-common-subsequence "
                   "family for summarization (ROUGE-1, ROUGE-2, ROUGE-L)."},
    {"term": "perplexity", "category": "Metrics",
     "definition": "Exponentiated mean negative log-likelihood per token on "
                   "a held-out corpus; lower is better for language models."},
    {"term": "win rate", "category": "Scoring",
     "definition": "Share of head-to-head comparisons a model wins against "
                   "an opponent, usually judge-scored; the Arena/ELO "
                   "companion metric."},
    {"term": "ELO rating", "category": "Scoring",
     "definition": "Zero-sum rating from pairwise outcomes; an Elo-style "
                   "leaderboard ranks chat models by head-to-head wins."},
]

_SLUG_RE = re.compile(r"[^a-z0-9]+")

_FILTER_JS = """(function(){var i=document.getElementById('glossary-search');
var b=document.getElementById('glossary-body');var c=document.getElementById('glossary-count');
if(!i||!b||!c)return;var rows=b.querySelectorAll('tr');
function f(){var q=i.value.trim().toLowerCase(),n=0;
for(var r=0;r<rows.length;r++){var hit=!q||rows[r].textContent.toLowerCase().indexOf(q)!==-1;
rows[r].hidden=!hit;if(hit)n++;}
c.textContent=n+(n===1?' term':' terms');}
i.addEventListener('input',f);f();})();"""


def slugify(term: str) -> str:
    s = _SLUG_RE.sub("-", term.lower()).strip("-")
    return s or "term"


def load_terms(path: Path | None) -> list:
    """Load the term list: built-in default, or JSON file (array or {"terms":…})."""
    if path is None:
        if DEFAULT_JSON.is_file():
            path = DEFAULT_JSON
        else:
            return [dict(t) for t in DEFAULT_TERMS]
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and isinstance(data.get("terms"), list):
        return data["terms"]
    if isinstance(data, list):
        return data
    raise ValueError("glossary JSON must be an array or {\"terms\": [...]}")


def validate(entries: list) -> tuple[list[dict], list[dict]]:
    """Return (rows sorted case-insensitively, issues)."""
    rows: list[dict] = []
    issues: list[dict] = []
    seen_slugs: dict[str, int] = {}
    seen_terms: set[str] = set()
    for idx, entry in enumerate(entries):
        where = f"entry {idx}"
        if not isinstance(entry, dict):
            issues.append({"term": "", "kind": "not_an_object",
                           "detail": f"{where}: {type(entry).__name__}"})
            continue
        term = entry.get("term")
        definition = entry.get("definition")
        if not isinstance(term, str) or not term.strip():
            issues.append({"term": "", "kind": "empty_term",
                           "detail": f"{where}: term missing or blank"})
            continue
        term = term.strip()
        if not isinstance(definition, str) or not definition.strip():
            issues.append({"term": term, "kind": "empty_definition",
                           "detail": f"{where}: definition missing or blank"})
            continue
        if term.casefold() in seen_terms:
            issues.append({"term": term, "kind": "duplicate_term",
                           "detail": f"{where}: '{term}' repeats an earlier term"})
            continue
        seen_terms.add(term.casefold())
        slug = slugify(term)
        n = seen_slugs.get(slug, 0) + 1
        seen_slugs[slug] = n
        row_id = f"term-{slug}" if n == 1 else f"term-{slug}-{n}"
        rows.append({"term": term, "definition": definition.strip(),
                     "category": str(entry.get("category") or "General"),
                     "see_also": entry.get("see_also"),
                     "source": entry.get("source"),
                     "id": row_id})
    rows.sort(key=lambda r: r["term"].casefold())
    return rows, issues


def _esc(value) -> str:
    return html.escape(str(value), quote=True)


def _see_also_cell(value) -> str:
    if not value:
        return ""
    items = value if isinstance(value, list) else [value]
    return "; ".join(_esc(str(x)) for x in items if str(x).strip())


def render(rows: list[dict], title: str | None = None,
           caption: str | None = None) -> str:
    cap = caption or (title and f"{title} — glossary") or \
        f"{len(rows)} AI eval terms"
    out: list[str] = []
    if title:
        out.append(f'<h2 class="glossary-title">{_esc(title)}</h2>')
    out.append('<section class="glossary">')
    out.append('<p class="glossary-tools">')
    out.append('  <label for="glossary-search">Search terms</label> '
               '<input type="search" id="glossary-search" '
               'autocomplete="off" placeholder="filter…">')
    out.append(f'  <span id="glossary-count" aria-live="polite">'
               f'{len(rows)} terms</span>')
    out.append('</p>')
    out.append('<table class="glossary-table">')
    out.append(f'  <caption>{_esc(cap)}</caption>')
    out.append('  <thead><tr>'
               '<th scope="col">Term</th>'
               '<th scope="col">Definition</th>'
               '<th scope="col">Category</th>'
               '<th scope="col">See also</th></tr></thead>')
    out.append('  <tbody id="glossary-body">')
    for r in rows:
        src = ""
        if r.get("source"):
            src = (f' <a href="{_esc(r["source"])}" rel="noopener">'
                   f'source</a>')
        out.append(
            f'    <tr id="{_esc(r["id"])}" '
            f'data-category="{_esc(r["category"])}">'
            f'<th scope="row">{_esc(r["term"])}</th>'
            f'<td>{_esc(r["definition"])}{src}</td>'
            f'<td>{_esc(r["category"])}</td>'
            f'<td>{_see_also_cell(r.get("see_also"))}</td></tr>')
    out.append('  </tbody>')
    out.append('</table>')
    out.append(f'<script>{_FILTER_JS}</script>')
    out.append('</section>')
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", type=Path, default=None,
                    help="glossary JSON (default: repo/glossary.json or "
                         "the built-in eval glossary)")
    ap.add_argument("--out", type=Path, default=None,
                    help="write the snippet here (default stdout)")
    ap.add_argument("--title", default=None)
    ap.add_argument("--caption", default=None)
    ap.add_argument("--report", action="store_true",
                    help="also print the validation-issues JSON")
    args = ap.parse_args(argv)
    try:
        entries = load_terms(args.json)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"build_glossary: {exc}", file=sys.stderr)
        return 1
    rows, issues = validate(entries)
    snippet = render(rows, title=args.title, caption=args.caption)
    if args.out:
        args.out.write_text(snippet, encoding="utf-8")
    else:
        sys.stdout.write(snippet)
    if args.report:
        print(json.dumps({"rows": len(rows), "issues": issues}, indent=1),
              file=sys.stderr)
    for issue in issues:
        print(f"{issue['kind']}: {issue['detail']}", file=sys.stderr)
    return 2 if issues else 0


if __name__ == "__main__":
    sys.exit(main())