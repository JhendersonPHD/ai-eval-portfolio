#!/usr/bin/env python3
"""check_font_preload_attrs.py — attribute-CONSISTENCY linter for <link rel=preload> font tags.

Wave 364 (mm4_ci_portfolio; PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md): the
overhaul re-authors Deep Dive / explainer pages one by one, and each new page
hand-writes its font preload tags. The fleet's existing gates catch the big
silent-discard classes, but none checks the CONSISTENCY triangle of a tag that
declares everything:

  * ``tools/check_preload_font_budget.py`` (W298) P1-P3: duplicate (rel,href),
    missing ``as``, missing ``crossorigin`` — presence only, no values.
  * ``tools/check_webfont_hints.py`` (W358) W1: missing ``crossorigin``.
  * ``scripts/font_preload_coverage_cli.py`` (W266) F3/F4/A1: missing
    ``crossorigin``; ``type`` present but not ``font/*`` AT ALL; ``as`` absent.

The gap all three leave open, measured 2026-12-26:

  * ``type="font/woff"`` on a ``.woff2`` file PASSES W266 F4 (it is a font/*
    type) yet the browser fetches the declared format first and the preload
    mismatches what ``@font-face`` requests — the exact double-fetch class the
    hint exists to remove. Nothing compares ``type`` against the href extension.
  * A wrong ``crossorigin`` VALUE (``crossorigin="true"``, ``"yes"``,
    ``"use-credentials"`` typos): the HTML Living Standard maps an invalid
    keyword to the anonymous state, so the author's intent is silently lost —
    every incumbent law only tests presence.
  * ``rel="preload stylesheet"`` multi-token: per the preload spec the hint is
    for a single resource fetched for a specific destination; a tag that is
    also a stylesheet is processed as the stylesheet and the preload is dead.
  * the SAME font href preloaded twice with DIFFERENT as/type/crossorigin —
    P1 only counts exact (rel, href) duplicates and stays silent on the drift.

SCOPE / DIVERGENCE (stated so no law is double-owned):
  * site-wide preload <-> @font-face COVERAGE (which faces are preloaded, href
    resolution, A1/A2/A3 census) stays W266; this tool never opens a CSS file
    and never reads @font-face.
  * preload-hint BYTE budget stays W298; presence-of-crossorigin as a SEVERE
    site law stays P3/W1/F3 — here presence is advisory A1 (fixture corpus;
    values are the finding class).
  * W299 (html_preload_link_contract_cli) audits SITE <link rel=preload>
    contracts incl. as=font crossorigin presence — again presence, not the
    value/extension triangle. This wave's input is HTML fixtures the site
    walkers never glob (docs examples, tests fixtures, notes pages), so the
    consistency laws above have had NO gate at any scope until now.

Input:
  --fixture PATH   an HTML file (repeatable, checked in argument order)
  --root DIR       directory globbed recursively for *.html (repeatable, sorted)
At least one of --fixture/--root is required; zero selected fixtures -> rc 2.

Laws (findings; each bumps exit code to 1)
------------------------------------------
  F1 type_ext_mismatch      as=font, type=font/X, href extension is a known
                            font extension Y != X (font/woff on .woff2 and
                            vice versa, font/ttf on .woff2, ...). The declared
                            format must be the format on disk or the hint
                            advertises bytes the CSS will never request.
  F2 dest_type_swap         as=font with a NON-font type (image/*, text/...)
                            or as=<non-font> with a font/* type: the
                            destination and the advertised MIME disagree, the
                            preload is skipped and the real fetch double-pays.
                            (Distinct from W266 F4: F4 fires on any non-font/*
                            type when as=font; F2 also fires the REVERSE arm
                            as=image + font/* type, which F4 never sees, and
                            only claims a tag-level swap when BOTH sides are
                            declared.)
  F3 crossorigin_value      crossorigin present with a non-empty value that is
                            not anonymous/use-credentials (ASCII case-
                            insensitive). Spec maps invalid -> anonymous, so
                            the author's stated intent is silently dropped.
  F4 as_missing_font_href   rel=preload on a font-extension href with NO usable
                            as token: the hint is discarded outright (MDN:
                            preload requires as). (W266 A1 covers as!=font
                            advisory on the SITE corpus; here it is a finding
                            on fixtures because a dead preload is a defect, and
                            the as=style+font-href arm overlaps W266 A1
                            deliberately — the fixture corpus is unwalked by it.)
  F5 multi_token_rel        rel is a whitespace-separated set that contains
                            preload plus any other keyword (preload stylesheet,
                            preload font): the link resolves as the other
                            relationship and the preload hint never applies.
  F6 dup_attr_drift         the same (normalized) href is preloaded >=2 times
                            in one document with conflicting as / type /
                            crossorigin values — two tags, two claims, the
                            browser cannot honour both.

Advisories (rc-neutral unless --strict-advisories)
--------------------------------------------------
  A1 crossorigin_missing    as=font preload without a crossorigin attribute
                            (presence law, owned SEVERE site-side by P3/W1/F3;
                            census row here so fixture authors see it early).
  A2 type_unknown_ext       type=font/X present, href extension unknown or
                            absent (.bin, extensionless CDN paths): the
                            triangle cannot be checked, not a defect.

Exit codes: 0 clean | 1 findings (advisories too with --strict-advisories) |
2 InputLaw (--root not a dir, --fixture not a file / wrong extension, zero
fixtures selected). Deterministic: fixtures in argument order, globbed roots
sorted by path, tags in document order; byte-identical JSON across reruns.

Sources (grounding for the laws): HTML Living Standard 4.2.5.1 link types /
preload destination + CORS settings attributes (invalid crossorigin keyword ->
anonymous state); MDN Web Docs <link> and "preloading critical assets" (as is
required; type must match the resource format); web.dev "Preload key
components — fonts" (font preloads MUST be crossorigin; same-origin mismatch
double-fetch); https://github.com/davidcalhoun/awesome_preload/ ; prior fleet
verification W298 P3, W358 W1, W266 F3/F4/A1, W299 P2 (cited in
scripts/font_preload_coverage_cli.py docstring so the next wave re-searches
nothing).

Report schema id: l3-portfolio/font-preload-attrs/v1
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/font-preload-attrs/v1"

# extension (lower, no dot) -> declared MIME for that extension
EXT_MIME: Dict[str, str] = {
    "woff": "font/woff",
    "woff2": "font/woff2",
    "ttf": "font/ttf",
    "otf": "font/otf",
    "ttc": "font/collection",
}
MIME_TO_EXT: Dict[str, str] = {mime: ext for ext, mime in EXT_MIME.items()}
CORS_VALUES = {"anonymous", "use-credentials"}
FONT_TYPE_RE = re.compile(r"^font/[a-z0-9.+-]+$", re.I)

FINDING_KINDS = ["type_ext_mismatch", "dest_type_swap", "crossorigin_value",
                 "as_missing_font_href", "multi_token_rel", "dup_attr_drift"]
ADVISORY_KINDS = ["crossorigin_missing", "type_unknown_ext"]


class InputLaw(Exception):
    """Bad CLI input: root missing, fixture not a file, zero fixtures."""


class _Collector(HTMLParser):
    """Order-safe <link> collector (HTMLParser normalises attr keys to lower)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: List[Tuple[int, Dict[str, Optional[str]], str]] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag != "link":
            return
        d: Dict[str, Optional[str]] = {}
        for name, value in attrs:
            d[name] = value  # valueless attr arrives as None
        self.links.append((self.getpos()[0], d, self.get_starttag_text() or ""))


def _tokens(value: Optional[str]) -> List[str]:
    if not value:
        return []
    return [t.lower() for t in re.split(r"[\s,]+", value.strip()) if t]


def _norm_href(href: str) -> str:
    """Strip fragment+query, drop scheme+host for absolute URLs -> path."""
    h = href.strip()
    h = h.split("#", 1)[0].split("?", 1)[0]
    if "://" in h:
        rest = h.split("://", 1)[1]
        h = "/" + rest.split("/", 1)[1] if "/" in rest else "/"
    return h.lower()


def _ext(href: str) -> str:
    path = _norm_href(href)
    if "." not in path.rsplit("/", 1)[-1]:
        return ""
    return path.rsplit(".", 1)[-1]


def lint_html(text: str, fixture: str) -> Tuple[List[dict], List[dict]]:
    """Return (findings, advisories) for one HTML document."""
    col = _Collector()
    col.feed(text)
    col.close()

    findings: List[dict] = []
    advisories: List[dict] = []
    preloads_by_href: Dict[str, List[dict]] = {}

    def add(kind: str, line: int, raw: str, detail: str, sink: List[dict]) -> None:
        sink.append({
            "kind": kind, "fixture": fixture, "line": line,
            "tag": raw if len(raw) <= 120 else raw[:117] + "...",
            "detail": detail,
        })

    for line, d, raw in col.links:
        rel = _tokens(d.get("rel"))
        if "preload" not in rel:
            continue
        href = (d.get("href") or "").strip()
        asv = (d.get("as") or "").strip().lower()
        typev = (d.get("type") or "").strip()
        xo = d.get("crossorigin")  # None = valueless-but-present, absent = None too

        # F5: rel set containing preload plus ANOTHER distinct keyword
        # (rel="preload preload" is one keyword; HTML link types are a set)
        if len(set(rel)) > 1:
            add("multi_token_rel", line, raw,
                f'rel="{d.get("rel")}" carries {len(set(rel))} distinct keywords; '
                f'the link resolves as the other relationship too and the preload '
                f'hint does not apply (spec: preload is a single-destination hint)',
                findings)

        if not href:
            continue
        ext = _ext(href)
        looks_font = ext in EXT_MIME
        type_font = bool(typev) and bool(FONT_TYPE_RE.match(typev))
        type_known = typev.lower() in MIME_TO_EXT
        has_xo = "crossorigin" in d

        # record for the duplicate-drift census
        preloads_by_href.setdefault(_norm_href(href), []).append(
            {"line": line, "as": asv, "type": typev.lower(),
             "xo": None if xo is None else xo.strip().lower()})

        # F3: crossorigin present with an invalid non-empty value
        if has_xo and xo is not None and xo.strip().lower() not in CORS_VALUES:
            add("crossorigin_value", line, raw,
                f'crossorigin="{xo}" is not anonymous/use-credentials; the parser '
                f'falls back to the anonymous state, silently dropping the author '
                f'intent (HTML LS CORS settings attributes)', findings)

        # A1: presence census (severe site-side elsewhere)
        if asv == "font" and not has_xo:
            add("crossorigin_missing", line, raw,
                "as=font preload without crossorigin: font fetches are always "
                "CORS-mode, the no-cors preloaded copy is discarded and the font "
                "is fetched twice (web.dev preload key requests)", advisories)

        # F4: font href with no usable as
        if looks_font and not asv:
            add("as_missing_font_href", line, raw,
                f'href ends .{ext} but the preload declares no as token; the hint '
                f'is discarded outright (MDN: preload requires as)', findings)
        elif looks_font and asv and asv != "font":
            # destination swap by extension evidence, e.g. as=image on .woff2
            if not typev:  # with a type the triangle laws below handle it once
                add("dest_type_swap", line, raw,
                    f'as="{asv}" on a .{ext} font href: fetched as {asv}, never '
                    f'linked as a font face, the CSS fetch double-pays', findings)

        # F2: destination/type swap when both sides declared
        if asv == "font" and typev and not type_font and typev not in (
                "application/vnd.ms-fontobject",):
            add("dest_type_swap", line, raw,
                f'as=font with type="{typev}": destination and advertised MIME '
                f'disagree, conformant fetchers skip the hint', findings)
        if asv and asv != "font" and type_font:
            add("dest_type_swap", line, raw,
                f'type="{typev}" (a font MIME) with as="{asv}": the bytes are '
                f'preloaded for the wrong destination and discarded', findings)

        # F1 / A2: the type-vs-extension triangle
        if asv == "font" and type_known and looks_font:
            want = EXT_MIME[ext]
            if typev.lower() != want:
                add("type_ext_mismatch", line, raw,
                    f'type="{typev}" but {href.rsplit("/", 1)[-1]} is '
                    f'{want} by extension; the hint advertises a format the '
                    f'@font-face request will not match', findings)
        elif asv == "font" and type_known and not looks_font:
            add("type_unknown_ext", line, raw,
                f'type="{typev}" is a known font MIME but href extension '
                f'"{ext or "none"}" is not: the triangle cannot be checked '
                f'(census, not a defect)', advisories)
        elif asv == "font" and typev and not type_known:
            if type_font:
                add("type_unknown_ext", line, raw,
                    f'type="{typev}" has no known file extension; the triangle '
                    f'cannot be checked (census, not a defect)', advisories)
            elif not looks_font:
                add("type_unknown_ext", line, raw,
                    f'type="{typev}" on href with unknown extension: unverifiable '
                    f'(census, not a defect)', advisories)

    # F6: same href, conflicting claims
    for href_norm, rows in preloads_by_href.items():
        if len(rows) < 2:
            continue
        for field in ("as", "type", "xo"):
            vals = {(r["line"], r[field]) for r in rows if r[field] not in (None, "")}
            distinct = {v for _, v in vals}
            if len(distinct) > 1:
                shown = ", ".join(f'line {ln}: {field}="{v}"' for ln, v in sorted(vals))
                add("dup_attr_drift", rows[-1]["line"], href_norm,
                    f'{href_norm} preloaded {len(rows)}x with conflicting {field}: '
                    f'{shown}; the browser cannot honour both declarations', findings)
    return findings, advisories


def check_fixture(path: Path, root: Path) -> Tuple[List[dict], List[dict], int]:
    """Return (findings, advisories, preload_tag_count) for one HTML fixture."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:  # unreadable fixture is an input law
        raise InputLaw(f"fixture unreadable: {path}: {exc}") from exc
    try:
        fixture = str(path.relative_to(root))
    except ValueError:
        fixture = path.name
    findings, advisories = lint_html(text, fixture)
    col = _Collector()
    col.feed(text)
    col.close()
    n_preload = sum(1 for _, d, _ in col.links if "preload" in _tokens(d.get("rel")))
    return findings, advisories, n_preload


def collect_fixtures(args: argparse.Namespace) -> Tuple[List[Path], Path]:
    fixtures: List[Path] = []
    for f in args.fixture:
        p = Path(f)
        if not p.is_file():
            raise InputLaw(f"--fixture is not a file: {f}")
        if p.suffix.lower() not in (".html", ".htm"):
            raise InputLaw(f"--fixture has unknown extension: {f}")
        fixtures.append(p)
    bases = [Path(r).resolve() for r in args.root] or [Path.cwd()]
    for r in args.root:
        d = Path(r)
        if not d.is_dir():
            raise InputLaw(f"--root is not a directory: {r}")
        fixtures.extend(sorted(p for p in d.rglob("*.html") if p.is_file()))
        fixtures.extend(sorted(p for p in d.rglob("*.htm") if p.is_file()))
    if not fixtures:
        raise InputLaw("zero fixtures selected (pass --fixture or --root)")
    root = bases[0] if bases else Path.cwd()
    # de-duplicate while keeping first-seen order
    seen = set()
    out: List[Path] = []
    for p in fixtures:
        key = str(p.resolve())
        if key not in seen:
            seen.add(key)
            out.append(p)
    return out, root


def render_md(report: dict) -> str:
    lines = [
        "# Font preload attribute consistency check",
        "",
        f'Schema: `{SCHEMA}` (wave 364, fixture-side attribute triangle; site '
        "coverage stays W266, byte budget W298, site presence laws P3/W1/F3/W299).",
        "",
        f"- fixtures parsed: **{report['census']['fixtures']}**",
        f"- preload font-adjacent tags: **{report['census']['preload_tags']}**",
        f"- findings: **{report['findings_total']}** | advisories: "
        f"**{report['advisories_total']}**",
        f"- verdict: **{'FINDINGS' if report['findings_total'] else ('ADVISORIES' if report['advisories_total'] else 'CLEAN')}**",
        "",
    ]
    if report["findings_total"]:
        lines += ["## Findings", "", "| fixture | line | kind | detail |", "|---|---|---|---|"]
        for f in report["findings"]:
            lines.append(f"| {f['fixture']} | {f['line']} | `{f['kind']}` | {f['detail']} |")
        lines.append("")
    if report["advisories"]:
        lines += ["## Advisories (rc-neutral unless --strict-advisories)", ""]
        for a in report["advisories"]:
            lines.append(f"- {a['fixture']}:{a['line']} {a['kind']} — {a['detail']}")
        lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="check_font_preload_attrs.py",
        description="Fixture-side <link rel=preload> font attribute consistency: "
                    "as x type x href-extension triangle, crossorigin values, "
                    "multi-token rel, duplicate-href drift.")
    ap.add_argument("--fixture", action="append", default=[], metavar="PATH",
                    help="HTML fixture (repeatable, argument order)")
    ap.add_argument("--root", action="append", default=[], metavar="DIR",
                    help="glob **/*.html recursively (repeatable, sorted)")
    ap.add_argument("--json-out", metavar="PATH", help="write full JSON report")
    ap.add_argument("--md-out", metavar="PATH", help="write Markdown here instead of stdout")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories also move rc to 1")
    return ap


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        fixtures, root = collect_fixtures(args)
    except InputLaw as exc:
        print(f"input-law: {exc}", file=sys.stderr)
        return 2

    all_find: List[dict] = []
    all_adv: List[dict] = []
    preload_tags = 0
    for p in fixtures:
        findings, advisories, n_pre = check_fixture(p, root)
        all_find.extend(findings)
        all_adv.extend(advisories)
        preload_tags += n_pre

    report = {
        "schema": SCHEMA,
        "wave": 364,
        "census": {"fixtures": len(fixtures), "preload_tags": preload_tags},
        "findings_total": len(all_find),
        "advisories_total": len(all_adv),
        "finding_kinds": {k: sum(1 for f in all_find if f["kind"] == k) for k in FINDING_KINDS},
        "advisory_kinds": {k: sum(1 for f in all_adv if f["kind"] == k) for k in ADVISORY_KINDS},
        "findings": all_find,
        "advisories": all_adv,
    }
    md = render_md(report)
    if args.md_out:
        Path(args.md_out).write_text(md + "\n", encoding="utf-8")
    else:
        print(md)
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    if all_find:
        return 1
    if all_adv and args.strict_advisories:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
