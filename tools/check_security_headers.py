#!/usr/bin/env python3
"""check_security_headers.py — static-site HTTP header policy linter (stdlib).

Audits synthetic header-configuration JSON documents describing what a static
site is served with, and emits Markdown (default) or JSON. Read-only, offline,
deterministic, no third-party imports.

Input shape (one document per file; ``sites`` may be a list or a single object):

    {
      "schema": "l3-portfolio/security-headers-config/v1",
      "sites": [
        {
          "name": "portfolio",
          "url": "https://example.test/",
          "headers": {
            "Content-Security-Policy": "default-src 'self'; script-src 'self'",
            "Strict-Transport-Security": "max-age=31536000; includeSubDomains"
          }
        }
      ]
    }

Header names are matched case-insensitively, as HTTP requires.

Content-Security-Policy laws
  C1 csp_missing              — no enforcing ``Content-Security-Policy`` header.
  C2 csp_report_only          — only a ``Content-Security-Policy-Report-Only``
                                header is present, so nothing is enforced.
  C3 csp_directive_duplicate  — a directive name appears twice; the spec says
                                every occurrence after the first is ignored,
                                so the policy an operator reads is not the
                                policy the browser applies.
  C4 csp_directive_malformed  — a directive whose name is not
                                ``1*( ALPHA / DIGIT / "-" )`` per the CSP3
                                serialized-directive ABNF, so the browser
                                cannot match it to any known directive.
  C5 script_src_unrestricted  — neither ``script-src`` nor ``default-src`` is
                                present, so scripts are governed by no source
                                list at all.
  C6 script_src_unsafe_inline — the effective script source list contains
                                ``'unsafe-inline'`` and no nonce-source,
                                hash-source or ``'strict-dynamic'`` neutralises
                                it.
  C7 script_src_wildcard      — the effective script source list contains ``*``
                                or a scheme-source (``http:``, ``https:``,
                                ``data:``), which admits any origin.
  C8 frame_ancestors_missing  — no ``frame-ancestors`` directive. This directive
                                does NOT fall back to ``default-src``: a policy
                                declaring ``default-src 'none'`` still lets
                                anyone embed the page.
  C9 frame_ancestors_wildcard — ``frame-ancestors`` contains ``*`` or a
                                scheme-source.
  C10 default_src_missing     — no ``default-src``, so each omitted fetch
                                directive is unrestricted in turn.

Strict-Transport-Security laws
  S1 hsts_missing             — no ``Strict-Transport-Security`` header.
  S2 hsts_max_age_missing     — the header carries no ``max-age`` directive.
  S3 hsts_max_age_invalid     — ``max-age`` is not a non-negative integer.
  S4 hsts_max_age_zero        — ``max-age=0`` explicitly disables HSTS.
  S5 hsts_max_age_too_low     — ``max-age`` is below ``--min-hsts-age``
                                (default 31536000, the one-year floor the
                                preload list requires).
  S6 hsts_preload_incomplete  — ``preload`` is present without
                                ``includeSubDomains`` (the preload list
                                requires both, plus ``max-age >= 31536000``).

Advisories (never change the exit code)
  A1 unsafe_inline_ignored    — ``'unsafe-inline'`` is present alongside a
                                nonce-source, hash-source or
                                ``'strict-dynamic'``, so the browser ignores
                                it. Harmless but misleading: an operator
                                reading the policy believes inline script is
                                allowed.
  A2 unsafe_eval_present      — ``'unsafe-eval'`` in the effective script
                                source list.
  A3 hsts_no_include_subdomains — HSTS without ``includeSubDomains``.
  A4 hsts_max_age_very_long   — ``max-age`` above ``--max-hsts-age``
                                (default 63072000, two years), the longest
                                value preload guidance treats as normal.
  A5 x_frame_options_redundant — ``X-Frame-Options`` alongside an enforcing
                                ``frame-ancestors``; ``frame-ancestors``
                                supersedes it in every browser that supports
                                CSP, so the legacy header is dead weight.
  A6 referrer_policy_missing  — no ``Referrer-Policy`` header.
  A7 nosniff_missing          — no ``X-Content-Type-Options: nosniff``.

Exit codes: 0 = no findings, 2 = findings, 1 = usage / IO / parse error.

CLI:
    --config PATH       header-config JSON document (repeatable)
    --root PATH         directory scanned for ``*.json``
    --min-hsts-age N    S5 floor in seconds (default 31536000)
    --max-hsts-age N    A4 ceiling in seconds (default 63072000)
    --json              print the JSON payload
    --md                print the Markdown report
    --quiet             suppress stdout (exit code only)

Importable API: ``parse_policy(value)``, ``parse_hsts(value)``,
``audit_site(site, **kw)``, ``audit(paths, **kw)``, ``render_md(payload)``.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

SCHEMA = "l3-portfolio/security-headers/v1"
CONFIG_SCHEMA_PREFIX = "l3-portfolio/security-headers-config/"

CSP = "content-security-policy"
CSP_RO = "content-security-policy-report-only"
HSTS = "strict-transport-security"

SCHEME_SOURCE = re.compile(r"^[a-z][a-z0-9+.-]*:$")
NONCE_SOURCE = re.compile(r"^'nonce-[^']+'$")
HASH_SOURCE = re.compile(r"^'(sha256|sha384|sha512)-[^']+'$")
MAX_AGE = re.compile(r"^max-age=(\d+)$")
# CSP3 serialized-directive ABNF: directive-name = 1*( ALPHA / DIGIT / "-" ).
DIRECTIVE_NAME = re.compile(r"^[a-z0-9-]+$")


def _canon(headers: dict) -> dict:
    """Normalise header names to lowercase; a repeated name keeps the first.

    A null or whitespace-only value is dropped entirely: a header sent with an
    empty value enforces nothing, so treating it as present would let an empty
    ``Content-Security-Policy`` or ``Strict-Transport-Security`` slip past
    C1/S1 as "declared but empty".
    """
    out: dict[str, str] = {}
    for key, value in (headers or {}).items():
        low = str(key).strip().lower()
        if low in out:
            continue
        if value is None or not str(value).strip():
            continue
        out[low] = str(value)
    return out


def parse_policy(value: str) -> dict:
    """Split a CSP header value into directives.

    Returns ``{name: [sources]}`` for the first occurrence of each directive
    plus the lists of duplicate and malformed directive names. Directive names
    are case-insensitive and normalised to lowercase.
    """
    directives: dict[str, list[str]] = {}
    duplicates: list[str] = []
    malformed: list[str] = []
    for chunk in (value or "").split(";"):
        tokens = chunk.split()
        if not tokens:
            continue
        name = tokens[0].lower()
        if not DIRECTIVE_NAME.match(name):
            malformed.append(chunk.strip())
            continue
        if name in directives:
            duplicates.append(name)
            continue
        directives[name] = [t.lower() for t in tokens[1:]]
    return {"directives": directives, "duplicates": duplicates,
            "malformed": malformed}


def parse_hsts(value: str) -> dict:
    """Split an HSTS header value into directives."""
    directives: dict[str, str] = {}
    malformed: list[str] = []
    for chunk in (value or "").split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "=" in chunk:
            name, _, raw = chunk.partition("=")
            directives[name.strip().lower()] = raw.strip()
        else:
            directives[chunk.lower()] = ""
    return {"directives": directives, "malformed": malformed}


def _is_scheme(source: str) -> bool:
    return source == "*" or bool(SCHEME_SOURCE.match(source))


def _effective_script_src(directives: dict) -> tuple[list[str] | None, str]:
    """Sources governing script, and the directive they came from.

    ``script-src`` wins; otherwise ``default-src`` applies; otherwise nothing
    governs scripts and the result is ``None``.
    """
    for name in ("script-src", "default-src"):
        if name in directives:
            return directives[name], name
    return None, ""


def audit_site(site: dict, min_hsts_age: int = 31536000,
               max_hsts_age: int = 63072000) -> dict:
    """Audit one site entry; returns ``{name, url, findings, advisories}``."""
    findings: list[dict] = []
    advisories: list[dict] = []
    name = str(site.get("name") or site.get("url") or "<unnamed>")
    headers = _canon(site.get("headers") or {})

    def add(bucket, kind, detail, header="", directive=""):
        bucket.append({"site": name, "header": header, "directive": directive,
                       "kind": kind, "detail": detail})

    # ---- CSP -------------------------------------------------------------
    enforcing = headers.get(CSP)
    report_only = headers.get(CSP_RO)
    if enforcing is None and report_only is None:
        add(findings, "csp_missing",
            "no Content-Security-Policy header on this site", CSP)
    elif enforcing is None:
        add(findings, "csp_report_only",
            "only Content-Security-Policy-Report-Only is set, so no policy "
            "is enforced", CSP_RO)

    for header, raw in ((CSP, enforcing), (CSP_RO, report_only)):
        if raw is None:
            continue
        parsed = parse_policy(raw)
        directives = parsed["directives"]
        for dup in parsed["duplicates"]:
            add(findings, "csp_directive_duplicate",
                f"directive {dup!r} appears more than once; every occurrence "
                "after the first is ignored", header, dup)
        for bad in parsed["malformed"]:
            add(findings, "csp_directive_malformed",
                f"directive {bad[:40]!r} has no usable name", header)

    if enforcing is not None:
        directives = parse_policy(enforcing)["directives"]
        sources, origin = _effective_script_src(directives)
        if sources is None:
            add(findings, "script_src_unrestricted",
                "neither script-src nor default-src is present, so no source "
                "list governs scripts", CSP)
        else:
            has_nonce_or_hash = any(
                NONCE_SOURCE.match(s) or HASH_SOURCE.match(s) for s in sources)
            strict_dynamic = "'strict-dynamic'" in sources
            if "'unsafe-inline'" in sources:
                if has_nonce_or_hash or strict_dynamic:
                    add(advisories, "unsafe_inline_ignored",
                        "'unsafe-inline' is present but a nonce-source, "
                        "hash-source or 'strict-dynamic' makes the browser "
                        "ignore it; the policy reads as if inline script were "
                        "allowed", CSP, origin)
                else:
                    add(findings, "script_src_unsafe_inline",
                        f"effective script source list ({origin}) contains "
                        "'unsafe-inline', allowing any injected inline script",
                        CSP, origin)
            wild = [s for s in sources if _is_scheme(s)]
            if wild:
                add(findings, "script_src_wildcard",
                    f"effective script source list ({origin}) contains "
                    f"{', '.join(wild)}, admitting any origin", CSP, origin)
            if "'unsafe-eval'" in sources:
                add(advisories, "unsafe_eval_present",
                    f"effective script source list ({origin}) contains "
                    "'unsafe-eval'", CSP, origin)

        if "default-src" not in directives:
            add(findings, "default_src_missing",
                "no default-src, so every omitted fetch directive is "
                "unrestricted in turn", CSP)

        ancestors = directives.get("frame-ancestors")
        if ancestors is None:
            add(findings, "frame_ancestors_missing",
                "no frame-ancestors directive; it does not fall back to "
                "default-src, so any page may embed this site", CSP,
                "frame-ancestors")
        else:
            wild = [s for s in ancestors if _is_scheme(s)]
            if wild:
                add(findings, "frame_ancestors_wildcard",
                    f"frame-ancestors contains {', '.join(wild)}, so any "
                    "origin may embed this site", CSP, "frame-ancestors")

        if "x-frame-options" in headers:
            add(advisories, "x_frame_options_redundant",
                "X-Frame-Options is superseded by an enforcing "
                "frame-ancestors directive", "x-frame-options")

    # ---- HSTS ------------------------------------------------------------
    hsts = headers.get(HSTS)
    if hsts is None:
        add(findings, "hsts_missing",
            "no Strict-Transport-Security header on this site", HSTS)
    else:
        directives = parse_hsts(hsts)["directives"]
        raw_age = directives.get("max-age")
        if raw_age is None:
            add(findings, "hsts_max_age_missing",
                "Strict-Transport-Security carries no max-age directive; the "
                "header is ignored without it", HSTS, "max-age")
        elif not MAX_AGE.match(f"max-age={raw_age}"):
            add(findings, "hsts_max_age_invalid",
                f"max-age={raw_age!r} is not a non-negative integer of "
                "seconds", HSTS, "max-age")
        else:
            age = int(raw_age)
            if age == 0:
                add(findings, "hsts_max_age_zero",
                    "max-age=0 explicitly disables HSTS for this host", HSTS,
                    "max-age")
            elif age < min_hsts_age:
                add(findings, "hsts_max_age_too_low",
                    f"max-age={age} is below the {min_hsts_age}s floor "
                    "(one year, the minimum the preload list accepts)", HSTS,
                    "max-age")
            elif age > max_hsts_age:
                add(advisories, "hsts_max_age_very_long",
                    f"max-age={age} exceeds {max_hsts_age}s; an HSTS mistake "
                    "persists for that long in every visitor's browser",
                    HSTS, "max-age")
        if "preload" in directives and "includesubdomains" not in directives:
            add(findings, "hsts_preload_incomplete",
                "preload requires includeSubDomains (and max-age >= "
                "31536000) before the preload list will accept the host",
                HSTS, "preload")
        if "includesubdomains" not in directives:
            add(advisories, "hsts_no_include_subdomains",
                "HSTS does not cover subdomains", HSTS, "includeSubDomains")

    # ---- other headers ---------------------------------------------------
    if "referrer-policy" not in headers:
        add(advisories, "referrer_policy_missing",
            "no Referrer-Policy header", "referrer-policy")
    if headers.get("x-content-type-options", "").strip().lower() != "nosniff":
        add(advisories, "nosniff_missing",
            "no X-Content-Type-Options: nosniff header",
            "x-content-type-options")

    key = lambda v: (v["kind"], v["header"], v["directive"], v["detail"])
    findings.sort(key=key)
    advisories.sort(key=key)
    return {"name": name, "url": site.get("url", ""), "findings": findings,
            "advisories": advisories}


class NotAConfig(Exception):
    """A JSON file in a --root scan that is not a header-config document."""


def _load(path: str, scan: bool = False) -> list[dict]:
    with open(path, "r", encoding="utf-8") as fh:
        doc = json.load(fh)
    if not isinstance(doc, dict):
        raise ValueError(f"{path}: top level must be an object")
    if scan and "sites" not in doc:
        # A --root sweep walks every *.json in the tree; a sibling manifest or
        # fixture file is not a config document and must not become an error.
        raise NotAConfig(path)
    sites = doc.get("sites")
    if isinstance(sites, dict):
        sites = [sites]
    if not isinstance(sites, list) or not sites:
        raise ValueError(f"{path}: 'sites' must be a non-empty list")
    for site in sites:
        if not isinstance(site, dict) or "headers" not in site:
            raise ValueError(f"{path}: every site needs a 'headers' object")
    return sites


def audit(paths: list[str], min_hsts_age: int = 31536000,
          max_hsts_age: int = 63072000, scan: bool = False) -> dict:
    """Audit every config document in ``paths``.

    With ``scan=True`` (a ``--root`` sweep) JSON files that carry no ``sites``
    key are skipped rather than reported as parse errors, so a fixtures
    directory holding a manifest does not mask the real findings.
    """
    results: list[dict] = []
    errors: list[dict] = []
    for path in paths:
        try:
            sites = _load(path, scan=scan)
        except NotAConfig:
            continue
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            errors.append({"file": path, "detail": str(exc)})
            continue
        for site in sites:
            result = audit_site(site, min_hsts_age, max_hsts_age)
            result["file"] = path
            results.append(result)

    findings = [f for r in results for f in r["findings"]]
    advisories = [a for r in results for a in r["advisories"]]
    by_kind: dict[str, int] = {}
    for item in findings + advisories:
        by_kind[item["kind"]] = by_kind.get(item["kind"], 0) + 1
    return {
        "schema": SCHEMA,
        "config": {"min_hsts_age": min_hsts_age, "max_hsts_age": max_hsts_age},
        "sites": [{"file": r["file"], "name": r["name"], "url": r["url"],
                   "findings": len(r["findings"]),
                   "advisories": len(r["advisories"])} for r in results],
        "errors": errors,
        "findings": findings,
        "advisories": advisories,
        "by_kind": dict(sorted(by_kind.items())),
        "counts": {"sites": len(results), "files": len(paths),
                   "findings": len(findings), "advisories": len(advisories),
                   "errors": len(errors)},
    }


def render_md(payload: dict) -> str:
    c = payload["counts"]
    cfg = payload["config"]
    out = [
        "# Security-header policy audit",
        "",
        f"- sites: {c['sites']} · files: {c['files']}",
        f"- HSTS bounds: {cfg['min_hsts_age']}s floor · "
        f"{cfg['max_hsts_age']}s advisory ceiling",
        f"- findings: {c['findings']} · advisories: {c['advisories']} · "
        f"parse errors: {c['errors']}",
        "",
        "## Findings",
        "",
    ]
    rows = payload["findings"]
    if rows:
        out += ["| site | header | directive | kind | detail |",
                "|---|---|---|---|---|"]
        out += [f"| {r['site']} | `{r['header']}` | `{r['directive']}` | "
                f"{r['kind']} | {r['detail']} |" for r in rows]
    else:
        out.append("_none_")
    out += ["", "## Advisories", ""]
    rows = payload["advisories"]
    if rows:
        out += ["| site | header | directive | kind | detail |",
                "|---|---|---|---|---|"]
        out += [f"| {r['site']} | `{r['header']}` | `{r['directive']}` | "
                f"{r['kind']} | {r['detail']} |" for r in rows]
    else:
        out.append("_none_")
    if payload["errors"]:
        out += ["", "## Parse errors", ""]
        out += [f"- `{e['file']}`: {e['detail']}" for e in payload["errors"]]
    out += ["", "## Sites", "", "| site | findings | advisories | file |",
            "|---|---|---|---|"]
    out += [f"| {s['name']} | {s['findings']} | {s['advisories']} | "
            f"`{s['file']}` |" for s in payload["sites"]]
    return "\n".join(out) + "\n"


def _collect(root: str) -> list[str]:
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            if name.lower().endswith(".json"):
                found.append(os.path.join(dirpath, name))
    return found


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", action="append", default=[])
    ap.add_argument("--root")
    ap.add_argument("--min-hsts-age", type=int, default=31536000)
    ap.add_argument("--max-hsts-age", type=int, default=63072000)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    paths = list(args.config)
    if args.root:
        if not os.path.isdir(args.root):
            print(f"error: root not a directory: {args.root}", file=sys.stderr)
            return 1
        paths += _collect(args.root)
    if not paths:
        print("error: pass --root and/or --config", file=sys.stderr)
        return 1
    for path in paths:
        if not os.path.isfile(path):
            print(f"error: not a file: {path}", file=sys.stderr)
            return 1
    payload = audit(paths, args.min_hsts_age, args.max_hsts_age,
                    scan=bool(args.root))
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
