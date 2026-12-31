#!/usr/bin/env python3
"""port_csp_header_directive_cli.py — CSP header-config directive audit:
the inline-attribute script sink, the effective object-src source list, and
frame-ancestors ancestor-source grammar (W460).

Read-only, stdlib, offline, deterministic. Reads a local header-config JSON
document (the ``{schema, sites: [{name, url, headers}]}`` shape used by
``fixtures/security-headers/*.json``) and judges the ``Content-Security-Policy``
values it declares. It never opens a socket, never reads a clock and never
writes anything except an optional ``--json`` payload.

Schema: l3-portfolio/csp-header-directive/v1

WHY THIS AXIS — measured against the incumbents in this repo, by execution
(2026-12-28, scratch fixtures, ``tools/check_security_headers.py --config
<fixture> --json`` and ``tools/csp_directive_lint.py --headers <fixture>``):

  tools/check_security_headers.py (509 lines) — owns csp_missing,
    csp_report_only, csp_directive_duplicate/malformed,
    script_src_unrestricted/unsafe_inline/wildcard, default_src_missing,
    frame_ancestors_missing/wildcard, HSTS, nosniff/referrer advisories. It
    resolves ONE effective script list (``script-src`` else ``default-src``)
    and contains zero references to ``object-src`` (grep). ``_canon()``
    lowercases header names and keeps the FIRST case-duplicate.
  tools/csp_directive_lint.py (822 lines) — laws P1..P11/E0/R0 over a
    ``route | policy`` text file. ``SCRIPT_DIRECTIVES`` is
    ``("script-src", "script-src-elem")``, so ``script-src-attr`` is
    explicitly out of its scope; P8 fires only on a UNIVERSAL source in
    ``object-src``; ``parse_policy`` splits on ``;`` only.
  tools/build_csp_policy.py — EMITS a policy from a spec; it never audits a
    delivered header.
  scripts/port_csp_inline_cli.py (W458) — scans HTML for inline script /
    event-handler / meta policies, not header JSON.

  Executed probes, all six below produced ZERO findings from BOTH auditors:

    1. ``object-src 'self'`` and ``object-src 'none' https://x.example``
       (check_security_headers: only hsts_missing; csp_directive_lint: only
       P10 base_uri_missing). An ``object-src`` that is present but not
       ``'none'`` — including one where ``'none'`` sits beside another
       expression — is judged by nobody.
    2. ``script-src-attr 'unsafe-inline'`` — the event-handler sink.
    3. ``frame-ancestors 'nonce-abc' 'self'`` — a source expression that is
       not an ancestor-source at all.
    4. ``frame-ancestors 'none' https://evil.example`` — ``'none'`` beside a
       real host source.
    5. A comma-joined header value (``... frame-ancestors 'none', script-src-attr
       'unsafe-inline'; object-src 'self'``) — both auditors read it as ONE
       policy whose ``frame-ancestors`` sources are ``"'none',"``,
       ``"script-src-attr"``, ``"'unsafe-inline'"``, and report nothing about
       the attribute sink.
    6. A headers object carrying ``Content-Security-Policy`` AND
       ``content-security-policy`` — ``json.load`` collapses the pair, so one
       of the two delivered policies is never read (check_security_headers
       reported only hsts_missing for a document whose second policy was
       ``object-src 'self'; frame-ancestors *``).

  ``default-src 'unsafe-inline'`` is NOT re-owned here: check_security_headers
  already catches it through the default-src fallback.

SPEC BASIS — W3C Content Security Policy Level 3, Working Draft
2026-12-08, https://www.w3.org/TR/2026/WD-CSP3-20261208/ (fetched 2026-12-28;
cited by section number, anchors not verified):

  §2.2   a *serialized CSP* is semicolon-delimited; a *serialized CSP list*
         is a comma-delimited series of serialized CSPs.
  §2.2.1 parse: split on ``;``, drop empty / non-ASCII tokens, lowercase the
         name, SKIP a token whose name is already in the directive set (first
         occurrence wins), value = the remaining whitespace-split tokens. A
         directive value MAY be empty.
  §2.2.2 each header-list value is parsed as its OWN policy.
  §8.1   multiple policies are each enforced; adding a policy can only
         further restrict.
  §6.1.9 ``object-src``: a request "MUST be blocked if ``object-src``'s value
         is ``'none'``, but will otherwise be allowed".
  §6.1.12 ``script-src-attr`` "applies to event handlers and, if present, it
         will override the ``script-src`` directive for relevant checks"; its
         inline check (§6.1.12.1) runs against THIS directive's own value.
  §6.4.2 ``ancestor-source-list = ( ancestor-source *( ws ancestor-source ) )
         / "'none'"`` with ``ancestor-source = scheme-source / host-source /
         "'self'"``; frame-ancestors does NOT fall back to ``default-src``.
  §6.7.2.7 an EMPTY source list is equivalent to ``'none'``; a size-1 list of
         ``'none'`` matches nothing; "The ``'none'`` keyword has no effect
         when other source expressions are present."
  §6.7.2.8 an expression that is neither scheme-source, host-source nor
         ``'self'`` returns "Does Not Match" — dead text.
  §6.7.3.2 a source list allows all inline behavior of type "script attribute"
         when it holds ``'unsafe-inline'`` and holds no nonce-source, no
         hash-source and no ``'strict-dynamic'``.
  §6.8.3 fallback lists: ``object-src`` -> ``<< object-src, default-src >>``;
         ``script-src-attr`` -> ``<< script-src-attr, script-src,
         default-src >>``.

Laws (errors):
  X1 malformed_document            unparsable JSON, a document that is not an
                                   object, no ``sites`` list, a site that is
                                   not an object, a site whose ``headers`` is
                                   not an object, or a CSP header value that
                                   is neither a string nor a list of strings.
                                   Fail-closed: an unreadable document is a
                                   finding, never a pass.
  M1 duplicate_header_name         two or more keys in one ``headers`` object
                                   whose ASCII-lowercased form is
                                   ``content-security-policy``. A JSON reader
                                   collapses them; HTTP delivers both. Both
                                   values are audited here.
  S1 script_attr_unsafe_inline     an EXPLICIT ``script-src-attr`` directive
                                   whose own source list allows all inline
                                   behavior for type "script attribute"
                                   (§6.7.3.2): ``'unsafe-inline'`` with no
                                   nonce-source, no hash-source and no
                                   ``'strict-dynamic'``. A nonce/hash that does
                                   not match the grammar neutralises nothing.
  O1 object_src_not_none           the EFFECTIVE ``object-src`` source list
                                   (``object-src`` else ``default-src``, per
                                   §6.8.3; absent both = unrestricted) is not
                                   closed — i.e. it is neither empty nor a
                                   size-1 list of ``'none'``.
  F1 frame_ancestors_invalid_source
                                   a ``frame-ancestors`` expression that is
                                   not an ancestor-source (scheme-source,
                                   host-source or ``'self'``). It matches
                                   nothing (§6.7.2.8), so the directive does
                                   not say what it reads as.
  F2 frame_ancestors_none_ineffective
                                   ``frame-ancestors`` holds ``'none'``
                                   alongside at least one VALID ancestor-source
                                   (§6.7.2.7 note): ``'none'`` is inert and the
                                   listed origins may still embed the page.

Advisories (rc-neutral unless --strict):
  A1 multiple_policies             the header value is a serialized CSP LIST
                                   (comma-delimited). Every policy is enforced
                                   independently (§8.1), so each is audited on
                                   its own; a single-policy read of this value
                                   computes source lists that no browser
                                   computes.

Explicitly NOT re-owned: a missing policy (csp_missing), report-only policies
(csp_report_only), duplicate/malformed directives inside one policy
(csp_directive_duplicate/malformed, P6), ``script-src``/``default-src``
``'unsafe-inline'``, wildcards and ``'unsafe-eval'``
(script_src_unsafe_inline/wildcard/unrestricted, P2/P3/P4/P5), a missing
default-src (default_src_missing, P1), a missing ``frame-ancestors`` or a
wildcard one (frame_ancestors_missing/wildcard, P9), ``base-uri`` (P10),
HSTS, nosniff and referrer advisories. ``Content-Security-Policy-Report-Only``
headers are read by nobody here: a report-only policy enforces nothing, which
is the incumbent's law.

Input handling: a header value may be a string (one header line) or a list of
strings (repeated header lines, matching "extracting header list values" in
§2.2.2). Each line is split on ``,`` into policies. First occurrence of a
directive name inside one policy wins (§2.2.1), which is how the effective
lists below are computed.

rc 0 clean / 1 findings / 2 input law. Findings sort by (law, site, detail).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

SCHEMA = "l3-portfolio/csp-header-directive/v1"
CSP_HEADER = "content-security-policy"

_ASCII_WS = re.compile(r"[\t\n\f\r ]+")
_SCHEME_SOURCE = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*:$")
_HOST_SOURCE = re.compile(
    r"^(?:[A-Za-z][A-Za-z0-9+.\-]*://)?"
    r"(?:\*|(?:\*\.)?[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.?)"
    r"(?::(?:[0-9]+|\*))?"
    r"(?:/[^;,]*)?$")
_NONCE_SOURCE = re.compile(r"^'nonce-[A-Za-z0-9+/\-_]+={0,2}'$")
_HASH_SOURCE = re.compile(r"^'sha(?:256|384|512)-[A-Za-z0-9+/\-_]+={0,2}'$")


class _Pairs(dict):
    """dict that also keeps the raw (key, value) pairs json.load saw."""

    __slots__ = ("pairs",)


def _pairs_hook(pairs):
    obj = _Pairs()
    obj.pairs = list(pairs)
    for key, value in pairs:
        obj[key] = value
    return obj


def parse_policy(serialized):
    """One serialized CSP -> ``{lowercased name: [source, ...]}``.

    First occurrence of a name wins and later duplicates are dropped (§2.2.1
    step 5). Empty and non-ASCII tokens are skipped (step 2). A directive
    without a value maps to an empty list, which §6.7.2.7 treats as ``'none'``.
    """
    directives = {}
    for token in serialized.split(";"):
        token = _ASCII_WS.sub(" ", token).strip()
        if not token or not token.isascii():
            continue
        parts = [part for part in _ASCII_WS.split(token) if part]
        if not parts:
            continue
        name = parts[0].lower()
        if name in directives:
            continue
        directives[name] = parts[1:]
    return directives


def split_policies(value):
    """One header line -> the list of serialized CSPs it carries (§2.2)."""
    return [part for part in value.split(",") if part.strip()]


def _is_none(expression):
    return expression.lower() == "'none'"


def _is_closed(sources):
    """True when a source list matches no URL at all (§6.7.2.7 steps 2-3)."""
    if not sources:
        return True
    return len(sources) == 1 and _is_none(sources[0])


def _is_ancestor_source(expression):
    lowered = expression.lower()
    if lowered == "'self'":
        return True
    return bool(_SCHEME_SOURCE.match(expression)
                or _HOST_SOURCE.match(expression))


def _allows_all_inline(sources):
    """§6.7.3.2 for type "script attribute"."""
    for expression in sources:
        if _NONCE_SOURCE.match(expression) or _HASH_SOURCE.match(expression):
            return False
    for expression in sources:
        if expression.lower() == "'strict-dynamic'":
            return False
    return any(expression.lower() == "'unsafe-inline'" for expression in sources)


def _finding(level, law, site, detail, **extra):
    row = {"level": level, "law": law, "site": site, "detail": detail}
    row.update(extra)
    return row


def _audit_policy(site, index, directives, findings):
    """Judge one policy; ``index`` identifies it inside a policy list."""
    tag = site if index is None else "%s#%d" % (site, index)

    if "script-src-attr" in directives:
        sources = directives["script-src-attr"]
        if _allows_all_inline(sources):
            findings.append(_finding(
                "error", "S1", tag,
                "script-src-attr source list %s allows all inline behavior for "
                "type 'script attribute' (CSP3 §6.7.3.2): 'unsafe-inline' with "
                "no nonce-source, hash-source or 'strict-dynamic', so every "
                "injected event handler runs"
                % " ".join(sources), directive="script-src-attr"))

    if "object-src" in directives:
        sources = directives["object-src"]
        origin = "object-src"
    elif "default-src" in directives:
        sources = directives["default-src"]
        origin = "default-src (object-src fallback, CSP3 §6.8.3)"
    else:
        sources = None
        origin = None
    if sources is None:
        findings.append(_finding(
            "error", "O1", tag,
            "neither object-src nor default-src is declared, so the "
            "plugin/embed sink is unrestricted (CSP3 §6.1.9)",
            directive="object-src"))
    elif not _is_closed(sources):
        if any(_is_none(expression) for expression in sources):
            detail = ("effective object-src list %s (from %s) is not 'none': "
                      "'none' has no effect beside another source expression "
                      "(CSP3 §6.7.2.7 note), so the sink stays open"
                      % (" ".join(sources), origin))
        else:
            detail = ("effective object-src list %s (from %s) is not 'none', "
                      "so plugin/embed requests are allowed (CSP3 §6.1.9)"
                      % (" ".join(sources), origin))
        findings.append(_finding("error", "O1", tag, detail,
                                 directive="object-src"))

    if "frame-ancestors" in directives:
        sources = directives["frame-ancestors"]
        invalid = [e for e in sources
                   if not _is_none(e) and not _is_ancestor_source(e)]
        for expression in invalid:
            findings.append(_finding(
                "error", "F1", tag,
                "frame-ancestors expression %r is not an ancestor-source "
                "(scheme-source, host-source or 'self', CSP3 §6.4.2); it "
                "matches nothing (§6.7.2.8), so it is dead text"
                % expression, directive="frame-ancestors"))
        if any(_is_none(e) for e in sources):
            allowing = [e for e in sources
                        if not _is_none(e) and _is_ancestor_source(e)]
            if allowing:
                findings.append(_finding(
                    "error", "F2", tag,
                    "frame-ancestors holds 'none' beside %s, and 'none' has no "
                    "effect when other source expressions are present (CSP3 "
                    "§6.7.2.7 note), so those origins may still embed the page"
                    % ", ".join(allowing), directive="frame-ancestors"))


def audit(text):
    """Return (findings, stats) for one header-config document."""
    findings = []
    try:
        document = json.loads(text, object_pairs_hook=_pairs_hook)
    except ValueError as exc:
        return [_finding("error", "X1", "",
                         "JSON does not parse: %s" % exc)], {}
    if not isinstance(document, dict):
        return [_finding("error", "X1", "",
                         "document root is %s, expected an object"
                         % type(document).__name__)], {}
    sites = document.get("sites")
    if not isinstance(sites, list) or not sites:
        return [_finding("error", "X1", "",
                         "no sites list: 'sites' is %s"
                         % type(sites).__name__)], {}

    stats = {"sites": len(sites), "csp_headers": 0, "policies": 0}
    for position, site in enumerate(sites):
        if not isinstance(site, dict):
            findings.append(_finding(
                "error", "X1", "site[%d]" % position,
                "site entry is %s, expected an object" % type(site).__name__))
            continue
        name = site.get("name")
        label = name if isinstance(name, str) and name else "site[%d]" % position
        headers = site.get("headers")
        if not isinstance(headers, dict):
            findings.append(_finding(
                "error", "X1", label,
                "'headers' is %s, expected an object" % type(headers).__name__))
            continue

        raw_pairs = getattr(headers, "pairs", list(headers.items()))
        csp_pairs = [(key, value) for key, value in raw_pairs
                     if isinstance(key, str) and key.lower() == CSP_HEADER]
        if not csp_pairs:
            continue
        stats["csp_headers"] += 1
        if len(csp_pairs) > 1:
            findings.append(_finding(
                "error", "M1", label,
                "%d header keys lowercase to %r (%s); a JSON reader keeps one "
                "and HTTP delivers both, so every value is audited here"
                % (len(csp_pairs), CSP_HEADER,
                   ", ".join(sorted(key for key, _ in csp_pairs))),
                keys=sorted(key for key, _ in csp_pairs)))

        lines = []
        malformed = False
        for _key, value in csp_pairs:
            if isinstance(value, str):
                lines.append(value)
            elif isinstance(value, list) and all(isinstance(v, str)
                                                 for v in value):
                lines.extend(value)
            else:
                malformed = True
        if malformed:
            findings.append(_finding(
                "error", "X1", label,
                "a %s value is neither a string nor a list of strings"
                % CSP_HEADER))
            continue

        for line in lines:
            policies = split_policies(line)
            if len(policies) > 1:
                findings.append(_finding(
                    "advisory", "A1", label,
                    "header value is a serialized CSP list of %d policies "
                    "(CSP3 §2.2); each is enforced independently (§8.1) and "
                    "audited separately here"
                    % len(policies), policies=len(policies)))
            for index, policy in enumerate(policies):
                directives = parse_policy(policy)
                if not directives:
                    continue
                stats["policies"] += 1
                _audit_policy(label,
                              index if len(policies) > 1 else None,
                              directives, findings)

    findings.sort(key=lambda f: (f["law"], f["site"], f["detail"]))
    return findings, stats


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", required=True,
                    help="header-config JSON document")
    ap.add_argument("--md", action="store_true", help="Markdown report to stdout")
    ap.add_argument("--strict", action="store_true",
                    help="advisories also fail the run (rc 1)")
    ap.add_argument("--json", dest="json_out", default=None,
                    help="also write the full finding set as JSON to this path")
    args = ap.parse_args(argv)

    if not os.path.isfile(args.config):
        print("input law: --config %r is not a file" % args.config,
              file=sys.stderr)
        return 2
    try:
        with open(args.config, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        print("input law: cannot read %s: %s" % (args.config, exc),
              file=sys.stderr)
        return 2

    findings, stats = audit(text)
    errors = [f for f in findings if f["level"] == "error"]
    advisories = [f for f in findings if f["level"] == "advisory"]
    rc = 1 if errors or (args.strict and advisories) else 0
    summary = ("sites=%d csp_headers=%d policies=%d errors=%d advisories=%d "
               "rc=%d" % (stats.get("sites", 0), stats.get("csp_headers", 0),
                          stats.get("policies", 0), len(errors),
                          len(advisories), rc))

    if args.md:
        print("# CSP header-directive audit (`%s`)" % SCHEMA)
        print()
        print(summary)
        print()
        if findings:
            print("| law | level | site | detail |")
            print("|---|---|---|---|")
            for f in findings:
                detail = f["detail"].replace("|", "\\|")
                print("| %s | %s | %s | %s |"
                      % (f["law"], f["level"], f["site"] or "-", detail))
        else:
            print("No findings.")
    else:
        for f in findings:
            print("%s %s [%s] %s"
                  % (f["level"].upper(), f["law"], f["site"] or "-",
                     f["detail"]))
        print(summary)

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump({"schema": SCHEMA, "config": args.config,
                       "stats": stats, "errors": len(errors),
                       "advisories": len(advisories), "findings": findings},
                      fh, indent=1, sort_keys=True)
    return rc


if __name__ == "__main__":
    sys.exit(main())
