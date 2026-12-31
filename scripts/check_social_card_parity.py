#!/usr/bin/env python3
"""check_social_card_parity.py — W170 OpenGraph/Twitter card PARITY auditor.

Pure-stdlib CLI (no third-party imports, offline, deterministic, read-only).
Scans ``site/*.html`` and answers one question per page: does the page's
Twitter/X card preview say the SAME thing as its OpenGraph preview?

Scope split (no duplicated ownership):
  * scripts/check_open_graph_meta.py (W293) — tag PRESENCE + non-empty.
  * scripts/check_og_canonical_parity.py (W327) — og vs <title>/canonical/
    sitemap/og:image-file agreement.
  * this CLI — CROSS-NAMESPACE agreement: og:* vs twitter:* for the same
    page, plus twitter:card validity against the image surfaces.

Laws (findings; exit 0 clean / 2 with findings / 1 bad --root):
  T1 twitter_title_missing      — no twitter:title while og:title exists.
  T2 twitter_title_mismatch     — both present, normalized values differ.
  T3 twitter_description_mismatch — both present, normalized values differ.
  T4 twitter_image_missing      — og:image present, twitter:image absent
                                  (card silently rides X's og fallback).
  T5 twitter_image_mismatch     — both present, normalized values differ.
  T6 twitter_card_missing       — no twitter:card at all.
  T7 twitter_card_invalid       — twitter:card outside
                                  {summary, summary_large_image, app, player}.
  T8 card_large_without_image   — twitter:card=summary_large_image but
                                  neither og:image nor twitter:image present.
  T9 og_title_missing           — no og:title.
  T10 og_image_missing          — no og:image.

Comparison law: both sides are html.unescape()d and whitespace-collapsed
before equality, so ``&amp;`` == ``&`` and ``a  b`` == ``a b`` (same norm as
check_og_canonical_parity.py). One-sided absence is reported by the
``*_missing`` law, never as a mismatch.

Fragment law: a file with no ``<html`` tag is not a page (scratch fixture);
it is listed under ``skipped`` and produces no findings.

Schema: l3-portfolio/social-card-parity/v1
CLI:    --root DIR (default: repo root of this file's parents[1])
        --md PATH    write the MD report
        --json PATH  write the JSON audit
        --quiet      suppress stdout summary
Importable: extract_meta, normalize, audit_text, audit_page, audit, render_md.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/social-card-parity/v1"
CARDS_OK = ("summary", "summary_large_image", "app", "player")

META_RE = re.compile(r"<meta\b[^>]*>", re.I)
ATTR_RE = re.compile(r"""\b([a-zA-Z_:][-\w:.]*)\s*=\s*("([^"]*)"|'([^']*)')""")
HTML_TAG_RE = re.compile(r"<html\b", re.I)

LAWS = (
    "T1 twitter_title_missing",
    "T2 twitter_title_mismatch",
    "T3 twitter_description_mismatch",
    "T4 twitter_image_missing",
    "T5 twitter_image_mismatch",
    "T6 twitter_card_missing",
    "T7 twitter_card_invalid",
    "T8 card_large_without_image",
    "T9 og_title_missing",
    "T10 og_image_missing",
)


def normalize(value: str | None) -> str | None:
    """Entity-decode + whitespace-collapse; None/blank -> None."""
    if value is None:
        return None
    s = re.sub(r"\s+", " ", html.unescape(value)).strip()
    return s or None


def extract_meta(src: str) -> dict[str, str]:
    """First occurrence wins per key; keys are lowercased
    ``property``/``name`` values (og:*, twitter:*) -> raw content."""
    out: dict[str, str] = {}
    for tag in META_RE.findall(src):
        attrs: dict[str, str] = {}
        for m in ATTR_RE.finditer(tag):
            attrs[m.group(1).lower()] = m.group(3) if m.group(3) is not None else m.group(4)
        key = attrs.get("property") or attrs.get("name")
        if not key:
            continue
        key = key.strip().lower()
        if not (key.startswith("og:") or key.startswith("twitter:")):
            continue
        content = attrs.get("content")
        if content is None or key in out:
            continue
        out[key] = content
    return out


def audit_text(src: str, page: str) -> dict:
    """Findings for one page source. ``skipped`` True for non-documents."""
    if not HTML_TAG_RE.search(src):
        return {"page": page, "skipped": True, "findings": [], "meta": {}}
    meta = extract_meta(src)
    og_title = normalize(meta.get("og:title"))
    og_desc = normalize(meta.get("og:description"))
    og_image = normalize(meta.get("og:image"))
    tw_title = normalize(meta.get("twitter:title"))
    tw_desc = normalize(meta.get("twitter:description"))
    tw_image = normalize(meta.get("twitter:image"))
    tw_card = normalize(meta.get("twitter:card"))

    findings: list[str] = []

    def add(law: str, detail: str = "") -> None:
        findings.append(f"{law}: {detail}" if detail else law)

    if og_title is None:
        add("T9 og_title_missing")
    if og_image is None:
        add("T10 og_image_missing")

    if og_title is not None and tw_title is None:
        add("T1 twitter_title_missing")
    elif og_title is not None and tw_title is not None and og_title != tw_title:
        add("T2 twitter_title_mismatch", f"og={og_title!r} twitter={tw_title!r}")

    if og_desc is not None and tw_desc is not None and og_desc != tw_desc:
        add("T3 twitter_description_mismatch", f"og={og_desc!r} twitter={tw_desc!r}")

    if og_image is not None and tw_image is None:
        add("T4 twitter_image_missing", f"og={og_image!r}")
    elif og_image is not None and tw_image is not None and og_image != tw_image:
        add("T5 twitter_image_mismatch", f"og={og_image!r} twitter={tw_image!r}")

    if tw_card is None:
        add("T6 twitter_card_missing")
    elif tw_card not in CARDS_OK:
        add("T7 twitter_card_invalid", f"card={tw_card!r}")
    elif tw_card == "summary_large_image" and og_image is None and tw_image is None:
        add("T8 card_large_without_image")

    return {
        "page": page,
        "skipped": False,
        "findings": sorted(findings),
        "meta": {
            "og_title": og_title,
            "og_description": og_desc,
            "og_image": og_image,
            "twitter_title": tw_title,
            "twitter_description": tw_desc,
            "twitter_image": tw_image,
            "twitter_card": tw_card,
        },
    }


def audit_page(path: Path) -> dict:
    return audit_text(path.read_text(encoding="utf-8"), path.name)


def audit(root: Path) -> dict:
    pages: list[dict] = []
    for path in sorted(root.glob("*.html")):
        pages.append(audit_page(path))
    findings = [
        {"page": p["page"], "finding": f}
        for p in pages
        if not p["skipped"]
        for f in p["findings"]
    ]
    findings.sort(key=lambda r: (r["page"], r["finding"]))
    by_law: dict[str, int] = {}
    for row in findings:
        law = row["finding"].split(":", 1)[0]
        by_law[law] = by_law.get(law, 0) + 1
    return {
        "schema": SCHEMA,
        "root": str(root),
        "pages": pages,
        "scanned": sum(1 for p in pages if not p["skipped"]),
        "skipped": [p["page"] for p in pages if p["skipped"]],
        "findings": findings,
        "by_law": by_law,
    }


def render_md(result: dict) -> str:
    lines = [
        "# Social card parity (OpenGraph vs Twitter/X)",
        "",
        f"Schema: `{result['schema']}`",
        f"Root: `{result['root']}`",
        f"Pages scanned: {result['scanned']} | skipped fragments: "
        f"{len(result['skipped'])} | findings: {len(result['findings'])}",
        "",
        "## Laws",
        "",
    ]
    lines += [f"- {law}" for law in LAWS]
    lines += ["", "## Findings by law", ""]
    if result["by_law"]:
        lines += [f"- {k}: {v}" for k, v in sorted(result["by_law"].items())]
    else:
        lines.append("- none")
    lines += ["", "## Findings", ""]
    if result["findings"]:
        lines += ["| page | finding |", "|---|---|"]
        lines += [f"| {r['page']} | {r['finding']} |" for r in result["findings"]]
    else:
        lines.append("Clean: every page's twitter:* surface agrees with its og:* surface.")
    if result["skipped"]:
        lines += ["", "## Skipped (no `<html>` tag)", ""]
        lines += [f"- {p}" for p in result["skipped"]]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1] / "site")
    ap.add_argument("--md", type=Path)
    ap.add_argument("--json", dest="json_path", type=Path)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    root = args.root
    if not root.is_dir():
        print(f"error: root not a directory: {root}", file=sys.stderr)
        return 1
    result = audit(root)
    md = render_md(result)
    if args.md:
        args.md.write_text(md, encoding="utf-8")
    if args.json_path:
        args.json_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if not args.quiet:
        print(f"pages={result['scanned']} skipped={len(result['skipped'])} "
              f"findings={len(result['findings'])}")
        for row in result["findings"]:
            print(f"{row['page']}: {row['finding']}")
    return 2 if result["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
