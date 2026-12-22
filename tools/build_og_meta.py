#!/usr/bin/env python3
"""build_og_meta.py — OpenGraph + Twitter social-card meta snippet builder (wave 312).

Pure-stdlib CLI: a synthetic page descriptor JSON
``{"title": …, "description": …, "url": …, "image": …, "site_name": …,
"type": …, "twitter_card": …}``
-> one deterministic HTML ``<meta>`` snippet block: OpenGraph rows
(``property=``) then Twitter rows (``name=``), fixed property order,
html.escape(quote=True) on every content value.

Laws pinned:
- Order law: og:title, og:description, og:type, og:url, og:image,
  og:site_name, then twitter:card, twitter:title, twitter:description,
  twitter:image — missing values omit their row entirely.
- Attribute law: og rows use ``property=``, twitter rows use ``name=``.
- Escape law: html.escape(quote=True) — ``& " < >`` all escaped.
- twitter:card derivation law: explicit ``twitter_card`` wins; else
  image present -> ``summary_large_image``, else ``summary``.
- Fallback law: twitter:title/description/image mirror the og values
  (X falls back to OpenGraph when card tags are absent — but we emit
  them explicitly so cards never depend on crawler fallback).
- Required-field law: title + url required; missing -> violation
  ``title_missing``/``url_missing`` and rc 1 (fail-closed).
- type law: default ``website``; value outside
  {article, website, profile, object} -> violation ``type_invalid``
  and default ``website``.
- Empty/non-object descriptor -> rc 2 (house empty-input law).
- Determinism: identical descriptor bytes -> identical output.

CLI: ``build_og_meta.py [descriptor.json] [--out FILE] [--report]``.
--report prints stderr JSON
``{schema: l3-portfolio/og-meta-html/v1, n_meta, violations,
html_sha256}``. rc 0/1/2. Importable: compute/render/main.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import sys
from pathlib import Path

OG_ORDER = ("title", "description", "type", "url", "image", "site_name")
TW_ORDER = ("card", "title", "description", "image")
TYPES_OK = {"article", "website", "profile", "object"}
DEFAULT_TYPE = "website"


def _esc(value) -> str:
    return html.escape(str(value), quote=True)


def _clean(value) -> str | None:
    """String-strip; empty/None -> None (row omitted)."""
    if value is None:
        return None
    s = str(value).strip()
    return s or None


def compute(desc) -> tuple[list[dict], list[dict]]:
    """Return (meta rows in fixed order, violations sorted by (kind,detail)).

    Each row: {"kind": "og"|"tw", "key": str, "value": str}.
    """
    violations: list[dict] = []
    if not isinstance(desc, dict):
        return [], [{"kind": "not_object", "detail": str(type(desc).__name__)}]

    title = _clean(desc.get("title"))
    url = _clean(desc.get("url"))
    if title is None:
        violations.append({"kind": "title_missing", "detail": ""})
    if url is None:
        violations.append({"kind": "url_missing", "detail": ""})

    ptype = _clean(desc.get("type")) or DEFAULT_TYPE
    if ptype not in TYPES_OK:
        violations.append({"kind": "type_invalid", "detail": ptype})
        ptype = DEFAULT_TYPE

    image = _clean(desc.get("image"))
    tw_card = _clean(desc.get("twitter_card"))
    if tw_card is None:
        tw_card = "summary_large_image" if image else "summary"

    og = {"title": title, "description": _clean(desc.get("description")),
          "type": ptype, "url": url, "image": image,
          "site_name": _clean(desc.get("site_name"))}
    tw = {"card": tw_card, "title": title,
          "description": og["description"], "image": image}

    rows: list[dict] = []
    for key in OG_ORDER:
        if og[key] is not None:
            rows.append({"kind": "og", "key": key, "value": og[key]})
    for key in TW_ORDER:
        if tw[key] is not None:
            rows.append({"kind": "tw", "key": key, "value": tw[key]})

    violations.sort(key=lambda v: (v["kind"], v["detail"]))
    return rows, violations


def render(rows: list[dict]) -> str:
    """One <meta> row per line; og uses property=, tw uses name=."""
    out = []
    for r in rows:
        og = r["kind"] == "og"
        attr = "property" if og else "name"
        key = ("og:" if og else "twitter:") + r["key"]
        out.append(f'<meta {attr}="{key}"'
                   f' content="{_esc(r["value"])}">')
    return "\n".join(out) + ("\n" if out else "")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("descriptor", nargs="?", default=None,
                    help="page descriptor JSON path")
    ap.add_argument("--out", default=None, help="write HTML block to FILE")
    ap.add_argument("--report", action="store_true",
                    help="print stderr JSON summary")
    args = ap.parse_args(argv)

    if args.descriptor is None:
        print("usage: build_og_meta.py DESCRIPTOR.json", file=sys.stderr)
        return 2
    path = Path(args.descriptor)
    try:
        desc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"unreadable descriptor: {exc}", file=sys.stderr)
        return 2

    rows, violations = compute(desc)
    if not rows:
        print("empty descriptor — no meta rows", file=sys.stderr)
        return 2
    body = render(rows)
    required_failed = any(v["kind"] in ("title_missing", "url_missing")
                          for v in violations)
    rc = 1 if required_failed else 0

    if args.out:
        Path(args.out).write_text(body, encoding="utf-8")
    else:
        sys.stdout.write(body)

    if args.report:
        payload = {
            "schema": "l3-portfolio/og-meta-html/v1",
            "n_meta": len(rows),
            "violations": violations,
            "html_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
        }
        print(json.dumps(payload, sort_keys=True), file=sys.stderr)
    return rc


if __name__ == "__main__":
    sys.exit(main())
