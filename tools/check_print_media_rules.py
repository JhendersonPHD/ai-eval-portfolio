#!/usr/bin/env python3
"""check_print_media_rules.py — print-stylesheet media-rule checker (stdlib).

Audits synthetic resume / case-study stylesheets for the two things that make a
printed handout unusable: page chrome that survives into print, and headings
stranded at the bottom of a page. Read-only, offline, deterministic, no
third-party imports.

Input: one or more CSS files (``--file``) or every ``*.css`` under ``--root``.

Which rules count
  A rule is in *print scope* when it sits inside an ``@media`` block whose
  media query list matches print, or inside an ``@page`` block. A query matches
  print when one of its comma-separated queries names the media type ``print``
  or ``all`` and is not negated by a leading ``not``. So ``@media print``,
  ``@media only print and (min-width: 1px)``, ``@media screen, print`` and
  ``@media all`` all apply; ``@media screen`` and ``@media not print`` do not.
  Top-level (unconditional) rules are NOT print scope: a chrome rule declared
  outside any ``@media`` is hidden on screen too, which is a different defect,
  reported as advisory ``A4``.

Laws
  P1 print_media_missing      — no ``@media`` block applies to print at all.
  P2 chrome_not_hidden        — print scope never hides page chrome
                                (``display: none`` on a chrome selector).
  P3 nav_not_hidden           — print scope hides no navigation selector.
  P4 video_not_hidden         — print scope hides no video/player selector.
  P5 heading_guard_missing    — print scope declares no ``break-after: avoid``
                                (or its legacy alias ``page-break-after: avoid``)
                                on a heading selector, so a heading can be
                                stranded as the last line of a page.
  P6 orphans_missing          — print scope declares no ``orphans``.
  P7 widows_missing           — print scope declares no ``widows``.
  P8 fragmentation_invalid    — an ``orphans`` / ``widows`` value that is not a
                                positive integer (the property takes
                                ``<integer>`` and "the value must be positive").
  P9 at_rule_unbalanced       — a brace does not balance, so the print scope
                                cannot be delimited reliably.
  P10 declaration_malformed   — a declaration with no ``:`` or an empty property
                                name inside the print scope.

Advisories (never change the exit code)
  A1 chrome_visibility_only   — chrome is hidden with ``visibility: hidden``
                                rather than ``display: none``; it still occupies
                                its layout box and prints as blank space.
  A2 legacy_page_break_alias  — a break guard uses the legacy
                                ``page-break-*`` spelling. Browsers alias it to
                                ``break-*``, so it works, but ``page-break-*:
                                always`` maps to ``break-*: page`` and the
                                modern spelling is what the spec documents.
  A3 print_scope_empty        — a print-matching ``@media`` block contains no
                                declarations.
  A4 chrome_hidden_globally   — a chrome selector is hidden outside any
                                ``@media``, so it is hidden on screen too; that
                                does not satisfy P2.
  A5 orphans_widows_default   — ``orphans`` and ``widows`` are declared but left
                                at the initial value ``2``, which is a no-op
                                unless a block is taller than a page.

Exit codes: 0 = no findings, 2 = findings, 1 = usage / IO / parse error.

CLI:
    --file PATH           stylesheet to audit (repeatable)
    --root PATH           directory scanned recursively for ``*.css``
    --nav-token WORD      selector token treated as navigation (repeatable;
                          replaces the built-in navigation set)
    --video-token WORD    selector token treated as video chrome (repeatable)
    --json                print the JSON payload
    --md                  print the Markdown report
    --quiet               suppress stdout (exit code only)

Importable API: ``strip_comments(text)``, ``parse_stylesheet(text)``,
``applies_to_print(query)``, ``audit(paths, **kw)``, ``render_md(payload)``.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

SCHEMA = "l3-portfolio/print-media-rules/v1"

DEFAULT_NAV_TOKENS = ("nav", "navbar", "site-nav", "site-header", "menu",
                      "breadcrumb", "breadcrumbs", "skip-link", "topbar",
                      "pagination", "pager")
DEFAULT_VIDEO_TOKENS = ("video", "player", "video-card", "video-chrome",
                        "vp-video", "poster", "controls", "deep-dive",
                        "drawer", "lightbox")
HEADING_TOKENS = ("h1", "h2", "h3", "h4", "h5", "h6", "heading", "title")

POSITIVE_INT = re.compile(r"^[1-9]\d*$")
BREAK_AFTER = ("break-after", "page-break-after")
FRAGMENTATION = ("orphans", "widows")


def strip_comments(text: str) -> str:
    """Remove ``/* ... */`` comments, preserving line count for reporting."""
    out = []
    i = 0
    n = len(text)
    while i < n:
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            if end == -1:
                out.append("\n" * text.count("\n", i))
                break
            out.append("\n" * text.count("\n", i, end + 2))
            i = end + 2
            continue
        out.append(text[i])
        i += 1
    return "".join(out)


def applies_to_print(query: str) -> bool:
    """Does an ``@media`` query list apply when printing?

    True when any comma-separated query names ``print`` or ``all`` as its
    media type and is not negated by a leading ``not``.
    """
    for part in (query or "").split(","):
        tokens = part.split()
        if not tokens:
            continue
        negated = tokens[0].lower() == "not"
        if negated:
            tokens = tokens[1:]
        if not tokens:
            continue
        if tokens[0].lower() == "only":
            tokens = tokens[1:]
        if not tokens:
            continue
        if tokens[0].startswith("("):
            # Media Queries 4: "the media type is optional and the all type
            # is implied", so a feature-only query matches print too.
            if not negated:
                return True
            continue
        media_type = tokens[0].lower()
        if media_type in ("print", "all") and not negated:
            return True
    return False


def _split_declarations(body: str) -> list[tuple[str, str]]:
    """Split a declaration block into ``(property, value)`` pairs."""
    out = []
    for chunk in body.split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        if ":" not in chunk:
            out.append(("", chunk))
            continue
        prop, _, value = chunk.partition(":")
        out.append((prop.strip().lower(), value.strip()))
    return out


def parse_stylesheet(text: str) -> dict:
    """Split a stylesheet into top-level rules and ``@media`` blocks.

    Returns ``{rules, media, unbalanced}`` where ``rules`` are the
    unconditional rules and ``media`` are ``{query, line, rules}`` blocks.
    """
    clean = strip_comments(text)
    rules: list[dict] = []
    media: list[dict] = []
    unbalanced = False

    i = 0
    n = len(clean)
    line = 1
    while i < n:
        ch = clean[i]
        if ch == "\n":
            line += 1
            i += 1
            continue
        if ch in " \t\r":
            i += 1
            continue
        if ch == "}":
            unbalanced = True
            i += 1
            continue
        start_line = line
        brace = clean.find("{", i)
        semi = clean.find(";", i)
        if brace == -1:
            unbalanced = True
            break
        if semi != -1 and semi < brace:
            # An at-rule with no block, e.g. @import or @charset.
            i = semi + 1
            continue
        prelude = clean[i:brace].strip()
        depth = 1
        j = brace + 1
        while j < n and depth:
            if clean[j] == "{":
                depth += 1
            elif clean[j] == "}":
                depth -= 1
            elif clean[j] == "\n":
                line += 1
            j += 1
        if depth:
            unbalanced = True
            body = clean[brace + 1:]
            i = n
        else:
            body = clean[brace + 1:j - 1]
            i = j
        if prelude.lower().startswith("@media"):
            query = prelude[len("@media"):].strip()
            inner = _parse_rules(body, start_line)
            media.append({"query": query, "line": start_line,
                          "rules": inner["rules"],
                          "unbalanced": inner["unbalanced"] or depth > 0})
        elif prelude.lower().startswith("@page"):
            decls = _split_declarations(body)
            rules.append({"selector": prelude, "line": start_line,
                          "declarations": decls, "at_page": True})
        elif prelude.startswith("@"):
            # @font-face, @keyframes, @supports: not print scope, not a rule.
            continue
        else:
            rules.append({"selector": prelude, "line": start_line,
                          "declarations": _split_declarations(body),
                          "at_page": False})
    return {"rules": rules, "media": media, "unbalanced": unbalanced}


def _parse_rules(body: str, base_line: int) -> dict:
    """Parse the inside of an ``@media`` block into rules."""
    rules: list[dict] = []
    unbalanced = False
    i = 0
    n = len(body)
    line = base_line
    while i < n:
        ch = body[i]
        if ch == "\n":
            line += 1
            i += 1
            continue
        if ch in " \t\r":
            i += 1
            continue
        if ch == "}":
            unbalanced = True
            i += 1
            continue
        start_line = line
        brace = body.find("{", i)
        if brace == -1:
            unbalanced = True
            break
        selector = body[i:brace].strip()
        depth = 1
        j = brace + 1
        while j < n and depth:
            if body[j] == "{":
                depth += 1
            elif body[j] == "}":
                depth -= 1
            elif body[j] == "\n":
                line += 1
            j += 1
        if depth:
            unbalanced = True
            inner = body[brace + 1:]
            i = n
        else:
            inner = body[brace + 1:j - 1]
            i = j
        if selector.startswith("@"):
            continue
        rules.append({"selector": selector, "line": start_line,
                      "declarations": _split_declarations(inner),
                      "at_page": False})
    return {"rules": rules, "unbalanced": unbalanced}


def _selector_matches(selector: str, tokens: tuple[str, ...]) -> bool:
    """Substring-token match on a selector.

    A hyphen is a boundary on both sides, so ``site-nav-item`` matches
    ``site-nav`` and ``section-heading`` matches ``heading``. An alphanumeric
    is not, so ``navigate-results`` does not match ``nav``.
    """
    low = selector.lower()
    for token in tokens:
        if re.search(r"(^|[^a-z0-9_])" + re.escape(token) + r"($|[^a-z0-9_])",
                     low):
            return True
    return False


def _important(value: str) -> str:
    """Strip a trailing ``!important``; it does not change the declared value."""
    low = value.lower()
    if low.endswith("!important"):
        return value[: -len("!important")].strip().lower()
    return low


def _hides(rule: dict) -> tuple[str, str]:
    """Return ``(how, value)`` when a rule hides its subject, else ``("", "")``.

    ``display: none`` wins over ``visibility: hidden`` regardless of source
    order, because it also removes the layout box. A trailing ``!important``
    is stripped: ``display: none !important`` is the common spelling in a
    print sheet and would otherwise be a silent false negative.
    """
    for prop, value in rule["declarations"]:
        if prop == "display" and _important(value) == "none":
            return "display", "none"
    for prop, value in rule["declarations"]:
        if prop == "visibility" and _important(value) == "hidden":
            return "visibility", "hidden"
    return "", ""


def audit_file(path: str, nav_tokens: tuple[str, ...],
               video_tokens: tuple[str, ...]) -> dict:
    """Audit one stylesheet; returns ``{file, findings, advisories, stats}``."""
    findings: list[dict] = []
    advisories: list[dict] = []
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError as exc:
        return {"file": path, "findings": [], "advisories": [],
                "stats": {}, "error": str(exc)}

    sheet = parse_stylesheet(text)

    def add(bucket, kind, detail, line=0, selector=""):
        bucket.append({"file": path, "line": line, "selector": selector,
                       "kind": kind, "detail": detail})

    if sheet["unbalanced"]:
        add(findings, "at_rule_unbalanced",
            "braces do not balance, so the print scope cannot be delimited")

    print_rules: list[dict] = []
    print_blocks = 0
    empty_blocks = 0
    for block in sheet["media"]:
        if block["unbalanced"]:
            add(findings, "at_rule_unbalanced",
                f"@media {block['query']} block does not close", block["line"])
        if not applies_to_print(block["query"]):
            continue
        print_blocks += 1
        if not block["rules"]:
            empty_blocks += 1
        print_rules.extend(block["rules"])
    page_rules = [r for r in sheet["rules"] if r.get("at_page")]

    if print_blocks == 0:
        add(findings, "print_media_missing",
            "no @media block applies to print, so the sheet prints exactly "
            "as it renders on screen")
    if empty_blocks:
        add(advisories, "print_scope_empty",
            f"{empty_blocks} print-matching @media block(s) contain no "
            "declarations")

    # ---- chrome ---------------------------------------------------------
    nav_hidden = nav_weak = False
    video_hidden = video_weak = False
    for rule in print_rules + page_rules:
        how, _ = _hides(rule)
        if not how:
            continue
        if _selector_matches(rule["selector"], nav_tokens):
            if how == "display":
                nav_hidden = True
            else:
                nav_weak = True
        if _selector_matches(rule["selector"], video_tokens):
            if how == "display":
                video_hidden = True
            else:
                video_weak = True

    if print_blocks:
        if not nav_hidden and not video_hidden:
            add(findings, "chrome_not_hidden",
                "print scope hides no chrome at all; navigation, video "
                "players and controls print as page furniture")
        if not nav_hidden:
            add(findings, "nav_not_hidden",
                "print scope never sets display: none on a navigation "
                "selector")
        if not video_hidden:
            add(findings, "video_not_hidden",
                "print scope never sets display: none on a video/player "
                "selector")
    if nav_weak or video_weak:
        add(advisories, "chrome_visibility_only",
            "chrome is hidden with visibility: hidden, which still occupies "
            "its layout box and prints as blank space; use display: none")

    for rule in sheet["rules"]:
        if rule.get("at_page"):
            continue
        how, _ = _hides(rule)
        if how and (_selector_matches(rule["selector"], nav_tokens)
                    or _selector_matches(rule["selector"], video_tokens)):
            add(advisories, "chrome_hidden_globally",
                "chrome is hidden outside any @media block, so it is hidden "
                "on screen too; that does not satisfy the print laws",
                rule["line"], rule["selector"])

    # ---- heading orphan guard ------------------------------------------
    guarded = False
    legacy_guard = False
    for rule in print_rules + page_rules:
        if not _selector_matches(rule["selector"], HEADING_TOKENS):
            continue
        for prop, value in rule["declarations"]:
            if value.lower() != "avoid":
                continue
            if prop == "break-after":
                guarded = True
            elif prop == "page-break-after":
                guarded = True
                legacy_guard = True
    if print_blocks and not guarded:
        add(findings, "heading_guard_missing",
            "no break-after: avoid on a heading selector in print scope, so a "
            "heading can be stranded as the last line of a page")
    if legacy_guard:
        add(advisories, "legacy_page_break_alias",
            "a heading guard uses the legacy page-break-after spelling; "
            "browsers alias it to break-after, but break-after is the "
            "documented property")

    # ---- orphans / widows ----------------------------------------------
    seen: dict[str, list[tuple[int, str, str]]] = {}
    for rule in print_rules + page_rules:
        for prop, value in rule["declarations"]:
            if prop in FRAGMENTATION:
                seen.setdefault(prop, []).append(
                    (rule["line"], rule["selector"], value))
    for prop in FRAGMENTATION:
        if not seen.get(prop):
            if print_blocks:
                add(findings, f"{prop}_missing",
                    f"print scope declares no {prop}; the initial value is 2 "
                    "and an explicit guard is what survives a tall block")
            continue
        for line, selector, value in seen[prop]:
            if not POSITIVE_INT.match(_important(value)):
                add(findings, "fragmentation_invalid",
                    f"{prop}: {value!r} is not a positive integer", line,
                    selector)
    if seen.get("orphans") and seen.get("widows"):
        vals = {v for _, _, v in seen["orphans"]} | \
               {v for _, _, v in seen["widows"]}
        if vals == {"2"}:
            add(advisories, "orphans_widows_default",
                "orphans and widows are declared but both sit at the initial "
                "value 2, which changes nothing unless a block is taller "
                "than a page")

    # ---- malformed declarations ----------------------------------------
    for rule in print_rules + page_rules:
        for prop, value in rule["declarations"]:
            if not prop:
                add(findings, "declaration_malformed",
                    f"declaration {value[:40]!r} has no property name",
                    rule["line"], rule["selector"])

    stats = {"print_blocks": print_blocks,
             "print_rules": len(print_rules),
             "media_blocks": len(sheet["media"]),
             "top_level_rules": len(sheet["rules"])}
    return {"file": path, "findings": findings, "advisories": advisories,
            "stats": stats, "error": None}


def audit(paths: list[str], nav_tokens: tuple[str, ...] = DEFAULT_NAV_TOKENS,
          video_tokens: tuple[str, ...] = DEFAULT_VIDEO_TOKENS) -> dict:
    """Audit every stylesheet in ``paths``."""
    results = [audit_file(p, nav_tokens, video_tokens) for p in paths]
    findings = [f for r in results for f in r["findings"]]
    advisories = [a for r in results for a in r["advisories"]]
    errors = [{"file": r["file"], "detail": r["error"]}
              for r in results if r["error"]]
    by_kind: dict[str, int] = {}
    for item in findings + advisories:
        by_kind[item["kind"]] = by_kind.get(item["kind"], 0) + 1
    return {
        "schema": SCHEMA,
        "config": {"nav_tokens": list(nav_tokens),
                   "video_tokens": list(video_tokens)},
        "files": [{"file": r["file"], **r["stats"]} for r in results],
        "errors": errors,
        "findings": findings,
        "advisories": advisories,
        "by_kind": dict(sorted(by_kind.items())),
        "counts": {"files": len(results), "findings": len(findings),
                   "advisories": len(advisories), "errors": len(errors)},
    }


def render_md(payload: dict) -> str:
    c = payload["counts"]
    out = [
        "# Print-stylesheet media-rule audit",
        "",
        f"- files: {c['files']}",
        f"- findings: {c['findings']} · advisories: {c['advisories']} · "
        f"read errors: {c['errors']}",
        "",
        "## Findings",
        "",
    ]
    for title, rows in (("Findings", payload["findings"]),
                        ("Advisories", payload["advisories"])):
        if title == "Advisories":
            out += ["", "## Advisories", ""]
        if rows:
            out += ["| file | line | selector | kind | detail |",
                    "|---|---|---|---|---|"]
            out += [f"| `{r['file']}` | {r['line']} | `{r['selector']}` | "
                    f"{r['kind']} | {r['detail']} |" for r in rows]
        else:
            out.append("_none_")
    if payload["errors"]:
        out += ["", "## Read errors", ""]
        out += [f"- `{e['file']}`: {e['detail']}" for e in payload["errors"]]
    out += ["", "## Files", "",
            "| file | media blocks | print blocks | print rules |",
            "|---|---|---|---|"]
    out += [f"| `{f['file']}` | {f.get('media_blocks', 0)} | "
            f"{f.get('print_blocks', 0)} | {f.get('print_rules', 0)} |"
            for f in payload["files"]]
    return "\n".join(out) + "\n"


def _collect(root: str) -> list[str]:
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            if name.lower().endswith(".css"):
                found.append(os.path.join(dirpath, name))
    return found


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--file", action="append", default=[])
    ap.add_argument("--root")
    ap.add_argument("--nav-token", action="append", default=[])
    ap.add_argument("--video-token", action="append", default=[])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    paths = list(args.file)
    if args.root:
        if not os.path.isdir(args.root):
            print(f"error: root not a directory: {args.root}", file=sys.stderr)
            return 1
        paths += _collect(args.root)
    if not paths:
        print("error: pass --root and/or --file", file=sys.stderr)
        return 1
    for path in paths:
        if not os.path.isfile(path):
            print(f"error: not a file: {path}", file=sys.stderr)
            return 1

    nav = tuple(args.nav_token) or DEFAULT_NAV_TOKENS
    video = tuple(args.video_token) or DEFAULT_VIDEO_TOKENS
    payload = audit(paths, nav, video)
    if not args.quiet:
        if args.json:
            print(json.dumps(payload, indent=2, sort_keys=True))
        if args.md or not args.json:
            print(render_md(payload), end="")
    if payload["errors"]:
        return 1
    return 2 if payload["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
