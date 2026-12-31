#!/usr/bin/env python3
"""Person/Organization JSON-LD consistency checker (stdlib-only, air-gap).

Walks every ``<script type="application/ld+json">`` block on the portfolio
HTML pages under ``site/``, recurses ``@graph`` / ``author`` / ``provider`` /
``mainEntity`` nesting to collect every schema.org node, and audits the
Person identity contract plus Organization presence across the corpus.

Laws (each finding carries its law id):
  S1 person_url_drift     — a Person node whose ``url`` is missing, blank, or
                            not the canonical site root
                            ``https://jonathonhendersonphd.com/``.
  S2 identity_sameas_missing
                        — an identity-grade Person node (carries jobTitle,
                            description, or knowsAbout) with no non-empty
                            ``sameAs`` list.
  S3 person_name_drift   — cross-page: a Person node whose ``name`` differs
                            from the corpus canonical name (the most frequent
                            name string; ties break lexicographically).
  S4 sameas_not_https    — a ``sameAs`` entry that is not an https:// URL.

Organization nodes are reported per page and in the corpus summary (the
checker owns Organization/Person parity); they raise no law of their own in
v1 because the live site carries none — the card makes their absence
visible instead of silent.

Markdown cards + JSON audit are written to ``reports/`` next to the CLI.
Exit codes: 0 = clean corpus, 2 = findings, 1 = usage/IO error.

Sources: schema.org Person/Organization + sameAs guidance (Google video/
profile structured-data docs, wave-337 search_hub web search).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

SCHEMA_ID = "l3-portfolio/person-jsonld-schema/v1"
CANON_URL = "https://jonathonhendersonphd.com/"
HTTPS_RE = re.compile(r"^https://\S+$")


class LdJsonCollector(HTMLParser):
    """Collect raw bodies of every application/ld+json script block."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._in_script = False
        self._buf: list[str] = []
        self.bodies: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            for k, v in attrs:
                if k == "type" and (v or "").lower() == "application/ld+json":
                    self._in_script = True
                    self._buf = []

    def handle_endtag(self, tag):
        if tag == "script" and self._in_script:
            self._in_script = False
            self.bodies.append("".join(self._buf))

    def handle_data(self, data):
        if self._in_script:
            self._buf.append(data)


def _iter_nodes(obj):
    """Yield every dict node in a parsed JSON-LD document (@graph, nesting)."""
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from _iter_nodes(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _iter_nodes(v)


def _types(node) -> list[str]:
    t = node.get("@type")
    if isinstance(t, str):
        return [t]
    if isinstance(t, list):
        return [x for x in t if isinstance(x, str)]
    return []


def _type_hit(types, want: str) -> bool:
    return any(x.strip().lower() == want for x in types)


def parse_page(path: Path) -> dict:
    collector = LdJsonCollector()
    collector.feed(path.read_text(encoding="utf-8"))
    persons: list[dict] = []
    orgs: list[dict] = []
    for body in collector.bodies:
        try:
            doc = json.loads(body)
        except json.JSONDecodeError:
            continue
        for node in _iter_nodes(doc):
            types = _types(node)
            if _type_hit(types, "person"):
                persons.append(node)
            elif _type_hit(types, "organization"):
                orgs.append(node)
    return {"persons": persons, "orgs": orgs}


def identity_grade(person: dict) -> bool:
    return any(
        isinstance(person.get(k), (str, list)) and person.get(k)
        for k in ("jobTitle", "description", "knowsAbout")
    )


def canonical_name(counter: Counter) -> str:
    """Most frequent name; ties break lexicographically (deterministic)."""
    if not counter:
        return ""
    best = max(counter.items(), key=lambda kv: (kv[1], tuple(-ord(c) for c in kv[0])))
    return best[0]


def _display_root(root: Path) -> str:
    """Repo-relative display path, so reports never leak the absolute home path."""
    repo = Path(__file__).resolve().parents[1]
    if root.resolve() == repo:
        return "."
    try:
        return root.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return str(root)


def audit(root: Path) -> dict:
    pages = sorted((root / "site").glob("*.html"))
    parsed = {p: parse_page(p) for p in pages}
    counter: Counter = Counter()
    for p, d in parsed.items():
        for person in d["persons"]:
            name = person.get("name")
            if isinstance(name, str) and name.strip():
                counter[name.strip()] += 1
    canon = canonical_name(counter)

    cards = []
    findings = []
    for p, d in parsed.items():
        rel = p.name
        names = sorted(
            {n.strip() for person in d["persons"] if isinstance(n := person.get("name"), str) and n.strip()}
        )
        urls = sorted(
            {u for person in d["persons"] if isinstance(u := person.get("url"), str) and u.strip()}
        )
        sameas = sorted(
            {s for person in d["persons"] for s in person.get("sameAs") or [] if isinstance(s, str)}
        )
        page_findings = []
        for person in d["persons"]:
            u = person.get("url")
            if not (isinstance(u, str) and u.strip()) or u.strip() != CANON_URL:
                page_findings.append(
                    {
                        "law": "S1",
                        "id": "person_url_drift",
                        "detail": f"Person url {u!r} is missing/blank or not the canonical root {CANON_URL}",
                    }
                )
            if identity_grade(person) and not [
                s for s in (person.get("sameAs") or []) if isinstance(s, str) and s.strip()
            ]:
                page_findings.append(
                    {"law": "S2", "id": "identity_sameas_missing",
                     "detail": "identity-grade Person node carries no non-empty sameAs"}
                )
            for s in person.get("sameAs") or []:
                if isinstance(s, str) and not HTTPS_RE.match(s.strip()):
                    page_findings.append(
                        {"law": "S4", "id": "sameas_not_https", "detail": f"sameAs entry not https: {s!r}"}
                    )
        drifted = sorted(n for n in names if canon and n != canon)
        if drifted:
            page_findings.append(
                {"law": "S3", "id": "person_name_drift",
                 "detail": f"Person name(s) {drifted} drift from canonical {canon!r}"}
            )
        seen: set = set()
        deduped = []
        for f in page_findings:
            key = (f["law"], json.dumps(f["detail"], sort_keys=True))
            if key not in seen:
                seen.add(key)
                deduped.append(f)
        for f in deduped:
            findings.append({"page": rel, **f})
        cards.append(
            {
                "page": rel,
                "person_nodes": len(d["persons"]),
                "org_nodes": len(d["orgs"]),
                "person_names": names,
                "person_urls": urls,
                "sameas_urls": sameas,
                "identity_grade_nodes": sum(1 for x in d["persons"] if identity_grade(x)),
                "findings": [f["law"] for f in deduped],
            }
        )
    return {
        "schema": SCHEMA_ID,
        "root": _display_root(root),
        "canonical_name": canon,
        "canonical_url": CANON_URL,
        "name_variants": dict(sorted(counter.items())),
        "pages": cards,
        "findings": findings,
    }


def render_md(result: dict) -> str:
    lines = [
        "# Person/Organization JSON-LD schema audit",
        "",
        f"- schema: `{result['schema']}`",
        f"- root: `{result['root']}`",
        f"- canonical Person name: `{result['canonical_name']}`",
        f"- canonical Person url: `{result['canonical_url']}`",
        f"- name variants: {len(result['name_variants'])}",
        f"- pages: {len(result['pages'])}  findings: {len(result['findings'])}",
        "",
        "## Corpus",
        "",
        "|page|person nodes|org nodes|identity-grade|names|urls|sameAs|findings|",
        "|---|---|---|---|---|---|---|---|",
    ]
    for c in result["pages"]:
        lines.append(
            "|{p}|{n}|{o}|{ig}|{names}|{urls}|{sa}|{f}|".format(
                p=c["page"], n=c["person_nodes"], o=c["org_nodes"],
                ig=c["identity_grade_nodes"],
                names="; ".join(c["person_names"]) or "-",
                urls="; ".join(c["person_urls"]) or "-",
                sa="; ".join(c["sameas_urls"]) or "-",
                f="; ".join(c["findings"]) or "-",
            )
        )
    lines += ["", "## Findings", ""]
    if result["findings"]:
        lines += ["|page|law|id|detail|", "|---|---|---|---|"]
        for f in result["findings"]:
            lines.append(
                "|{p}|{l}|{i}|{d}|".format(p=f["page"], l=f["law"], i=f["id"], d=f["detail"])
            )
    else:
        lines.append("- none")
    lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=str(here.parent), help="repo root containing site/")
    ap.add_argument("--md", default=None, help="markdown audit path (default reports/person-jsonld-schema-audit.md)")
    ap.add_argument("--json", dest="json_out", default=None, help="json audit path")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    if not (root / "site").is_dir():
        print(f"no site/ under {root}", file=sys.stderr)
        return 1
    result = audit(root)
    md_path = Path(args.md) if args.md else here.parent / "reports" / "person-jsonld-schema-audit.md"
    json_path = Path(args.json_out) if args.json_out else md_path.with_suffix(".json")
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text(render_md(result), encoding="utf-8")
    json_path.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    if not args.quiet:
        print(f"pages={len(result['pages'])} findings={len(result['findings'])}")
        for f in result["findings"]:
            print(f"  {f['law']} {f['id']} {f['page']}: {f['detail']}")
        print(f"wrote {md_path} + {json_path}")
    return 2 if result["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())