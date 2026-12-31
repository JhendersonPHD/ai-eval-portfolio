#!/usr/bin/env python3
"""csp_directive_lint.py — Content-Security-Policy header directive conflict
linter CLI (TXT -> MD).

Schema: l3-portfolio/csp-directive-lint/v1

Answers one question about the portfolio's video overhaul: is each route's
``Content-Security-Policy`` header actually a *guard*, or does it contain
directives that silently neutralise each other?

Divergence from ``tools/build_csp_policy.py`` (schema ``csp-policy/v1``): that
tool **emits** a header from a JSON spec and never audits one. This tool takes
a header string that already exists — the thing a browser will read — and
reports the conflicts inside it. A builder cannot see a duplicate directive,
because it wrote the spec, not the header.

Input format (TXT, one record per line)::

    # comment, blank lines ignored
    /index.html | default-src 'self'; script-src 'self' 'unsafe-inline'
    /case-studies/rag.html<TAB>default-src 'self'; frame-ancestors 'none'

A leading ``Content-Security-Policy:`` (or ``Content-Security-Policy-Report-Only:``)
prefix on the policy half is accepted and stripped; the report-only spelling
raises advisory A5, never a law. A line with no ``|`` is treated as a bare
policy whose route is ``(line N)``.

Exit codes: **0** clean, **2** findings, **1** usage-or-IO (lane-dominant;
sibling ``tools/og_image_budget.py`` uses 0/1/2 — divergence noted here).

Deterministic: no clock, no RNG, no network, no environment reads. Findings are
emitted in (line, law) order so two runs on the same file are byte-identical.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/csp-directive-lint/v1"
DEFAULT_TITLE = "CSP directive conflict audit"

EXIT_CLEAN = 0
EXIT_USAGE = 1
EXIT_FINDINGS = 2

# --------------------------------------------------------------------------
# Directive tables.
#
# FETCH_DIRECTIVES fall back to default-src when absent. NON_FETCH_DIRECTIVES
# do NOT: a policy with no base-uri is not "covered by default-src", it is
# simply unguarded. That asymmetry is the reason P9/P10 exist as laws rather
# than as a consequence of P1.
# --------------------------------------------------------------------------
FETCH_DIRECTIVES = frozenset({
    "child-src", "connect-src", "default-src", "font-src", "frame-src",
    "img-src", "manifest-src", "media-src", "object-src", "prefetch-src",
    "script-src", "script-src-attr", "script-src-elem", "style-src",
    "style-src-attr", "style-src-elem", "worker-src",
})

NON_FETCH_DIRECTIVES = frozenset({
    "base-uri", "block-all-mixed-content", "fenced-frame-src", "form-action",
    "frame-ancestors", "navigate-to", "plugin-types", "report-to", "report-uri",
    "require-sri-for", "require-trusted-types-for", "sandbox", "trusted-types",
    "upgrade-insecure-requests", "webrtc",
})

KNOWN_DIRECTIVES = FETCH_DIRECTIVES | NON_FETCH_DIRECTIVES

#: Ordered fallback chain per directive, first existing ancestor wins. A chain
#: ending in ``default-src`` is exactly the set of directives P1 leaves unguarded.
FALLBACKS: Dict[str, Tuple[str, ...]] = {
    "frame-src": ("child-src", "default-src"),
    "worker-src": ("child-src", "script-src", "default-src"),
    "script-src-elem": ("script-src", "default-src"),
    "script-src-attr": ("script-src", "default-src"),
    "style-src-elem": ("style-src", "default-src"),
    "style-src-attr": ("style-src", "default-src"),
}

#: Directives whose *content* is a script execution policy. P3/P4/P5/P7/P11
#: read the effective policy as script-src-elem if present, else script-src —
#: so a policy that puts 'unsafe-inline' only in script-src-attr is NOT flagged
#: by the script-src laws (it is a different sink).
SCRIPT_DIRECTIVES = ("script-src", "script-src-elem")

#: Sources that match every URL. A bare ``*`` and every scheme-wildcard form.
UNIVERSAL_EXACT = frozenset({
    "*", "*:", "*://*", "http://*", "https://*", "ws://*", "wss://*",
    "ftp://*", "file://*",
})

#: Schemes that carry attacker-controlled payloads for a <script> src.
SCRIPT_BYPASS_SCHEMES = frozenset({"data:", "blob:"})

#: Directives whose VALUE is a source list, so an empty value means 'none'.
#: A directive outside this set (sandbox, upgrade-insecure-requests, a
#: report-uri, a flag-style token) takes a token that is NOT a source
#: expression, so "empty" is not a claim about permissions and A6 must stay
#: silent — otherwise a correctly valueless directive reads as a defect.
SOURCE_LIST_DIRECTIVES = FETCH_DIRECTIVES | frozenset({
    "base-uri", "form-action", "frame-ancestors", "navigate-to",
    "plugin-types", "require-trusted-types-for", "trusted-types",
})

NONCE_PREFIXES = ("'nonce-", "'sha256-", "'sha384-", "'sha512-")

HEADER_PREFIXES = (
    "content-security-policy-report-only:",
    "content-security-policy:",
)

LAWS = (
    "P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8", "P9", "P10", "P11", "E0", "R0",
)
ADVISORIES = ("A1", "A2", "A3", "A4", "A5", "A6", "A7")

LAW_TEXT: Dict[str, Tuple[str, str]] = {
    "P1": ("missing_default_src",
           "no default-src at all, so every fetch directive that is absent falls "
           "through to 'allow anything' instead of to a guard"),
    "P2": ("default_src_universal",
           "default-src itself contains a universal source, so the guard the "
           "whole fallback chain bottoms out on is not a guard"),
    "P3": ("script_src_universal",
           "a universal source in the script policy lets any origin execute "
           "script, which is the whole class of bug a CSP exists to stop"),
    "P4": ("script_src_unsafe_eval",
           "'unsafe-eval' opens a string-to-code path; no nonce or hash "
           "neutralises it, so it cannot be argued away"),
    "P5": ("script_src_unsafe_inline",
           "'unsafe-inline' with no nonce and no hash lets any injected inline "
           "script run — the exact payload a CSP is supposed to block"),
    "P6": ("duplicate_directive",
           "W3C CSP3 ignores a directive whose name is already in the policy's "
           "directive set: the FIRST occurrence wins and the later ones are dead "
           "text, so the header reads as a guard it is not"),
    "P7": ("script_src_data_or_blob",
           "data: or blob: in the script policy is a same-policy bypass: the "
           "payload is attacker-authored yet matches an allowed scheme"),
    "P8": ("object_src_universal",
           "a universal source in object-src re-opens the plugin/embed sink that "
           "object-src 'none' exists to close"),
    "P9": ("frame_ancestors_missing",
           "no frame-ancestors, so the page can be framed; frame-ancestors is a "
           "NON-fetch directive and default-src does NOT cover it"),
    "P10": ("base_uri_missing",
            "no base-uri, so an injected <base> retargets every relative URL on "
            "the page; base-uri is a NON-fetch directive and default-src does "
            "NOT cover it"),
    "P11": ("strict_dynamic_inert",
            "'strict-dynamic' with no nonce and no hash is inert, and worse, it "
            "makes the browser ignore the host allowlist beside it — so the "
            "directive is weaker than it reads"),
    "E0": ("entry_incomplete",
           "one finding per line naming EVERY reason it could not be read"),
    "R0": ("not_a_csp_header_log",
           "the file yielded no line carrying a known CSP directive; exit 1"),
}

ADVISORY_TEXT: Dict[str, Tuple[str, str]] = {
    "A1": ("unsafe_inline_ignored_by_nonce",
           "'unsafe-inline' beside a nonce or hash is ignored per spec — but it "
           "re-opens the page the moment the nonce is dropped, so delete it"),
    "A2": ("host_wildcard_source",
           "a *.host source is broad but scoped; it is not universal and does "
           "not fire a law"),
    "A3": ("http_scheme_source",
           "an http:// source: CSP3 matches insecure schemes to their secure "
           "variants, so http://example.com:80 also allows https:// — the "
           "intent is ambiguous"),
    "A4": ("mixed_case_directive_name",
           "directive names are case-insensitive, so a mixed-case name is legal "
           "— and it is the classic way a duplicate slips past a human reader"),
    "A5": ("report_only_policy",
           "Content-Security-Policy-Report-Only enforces nothing: every law "
           "still fires, but the browser only reports"),
    "A6": ("empty_source_list",
           "a directive with no sources means 'none', not 'unrestricted' — the "
           "inverse trap, and it silently blocks the resource"),
    "A7": ("unknown_directive",
           "not a known CSP3 directive name; a typo is dropped by the browser "
           "with no error, so the guard the author meant to write is absent"),
}


# --------------------------------------------------------------------------
# Source-expression helpers.
# --------------------------------------------------------------------------
def keyword(token: str) -> Optional[str]:
    """Return the bare keyword of a quoted CSP source expression, else None.

    ``'unsafe-inline'`` -> ``unsafe-inline``; ``*`` -> None; ``'self'`` ->
    ``self``. Unquoted tokens are never keywords, so a host that happens to be
    spelled like one is not misread.
    """
    tok = token.strip()
    if len(tok) >= 2 and tok[0] == "'" and tok[-1] == "'":
        return tok[1:-1].lower()
    return None


def is_universal(token: str) -> bool:
    """True when the source matches every URL regardless of host."""
    tok = token.strip().lower()
    if tok in UNIVERSAL_EXACT:
        return True
    return tok.endswith("://*") or tok.endswith(":*")


def is_host_wildcard(token: str) -> bool:
    """True for a scoped wildcard such as ``*.example.com``.

    Deliberately excludes the universal forms: ``*`` is a law, ``*.host`` is an
    advisory, and conflating them would either bury P2/P3 or flood them.
    """
    tok = token.strip()
    return "*" in tok and not is_universal(tok)


def has_nonce_or_hash(sources: Sequence[str]) -> bool:
    """True when a nonce or a hash source expression is present."""
    for tok in sources:
        low = tok.strip().lower()
        if any(low.startswith(prefix) for prefix in NONCE_PREFIXES):
            return True
    return False


def is_http_source(token: str) -> bool:
    tok = token.strip().lower()
    return tok.startswith("http://") or tok.startswith("http:")


# --------------------------------------------------------------------------
# Parsing.
# --------------------------------------------------------------------------
class Directive:
    """One parsed directive: its position, both spellings of its name, sources."""

    __slots__ = ("index", "raw_name", "name", "sources")

    def __init__(self, index: int, raw_name: str, name: str,
                 sources: Tuple[str, ...]) -> None:
        self.index = index
        self.raw_name = raw_name
        self.name = name
        self.sources = sources

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Directive({self.index}, {self.raw_name!r}, {self.sources!r})"


class EntryError(Exception):
    """Carries every reason a line could not be read, never just the first."""

    def __init__(self, reasons: List[str]) -> None:
        super().__init__("; ".join(reasons))
        self.reasons = reasons


class Policy:
    """One route's parsed policy."""

    __slots__ = ("line", "route", "report_only", "directives")

    def __init__(self, line: int, route: str, report_only: bool,
                 directives: List[Directive]) -> None:
        self.line = line
        self.route = route
        self.report_only = report_only
        self.directives = directives

    def first(self, name: str) -> Optional[Directive]:
        """The directive the browser will honour: the FIRST occurrence.

        Per W3C CSP3, a later duplicate is ignored, so reading the last one
        would audit text no browser executes.
        """
        for directive in self.directives:
            if directive.name == name:
                return directive
        return None

    def names(self) -> List[str]:
        return [d.name for d in self.directives]


def parse_policy_value(value: str, lineno: int) -> Tuple[List[Directive], bool]:
    """Split a header value into directives.

    Raises :class:`EntryError` carrying every reason, so one bad line yields one
    E0 naming all of them rather than a cascade of half-read findings.
    """
    reasons: List[str] = []
    text = value.strip()
    report_only = False

    lowered = text.lower()
    for prefix in HEADER_PREFIXES:
        if lowered.startswith(prefix):
            report_only = prefix.startswith("content-security-policy-report-only")
            text = text[len(prefix):].strip()
            break

    if not text:
        reasons.append("no policy value")

    directives: List[Directive] = []
    if text:
        for index, part in enumerate(text.split(";")):
            tokens = part.split()
            if not tokens:
                continue
            raw_name = tokens[0]
            directives.append(
                Directive(index=index, raw_name=raw_name,
                          name=raw_name.lower(), sources=tuple(tokens[1:]))
            )
        if not directives:
            reasons.append("no directives after splitting on ';'")

    if directives and not any(d.name in KNOWN_DIRECTIVES for d in directives):
        reasons.append("no known CSP directive name in the policy")

    if reasons:
        raise EntryError(reasons)
    return directives, report_only


def parse_line(text: str, lineno: int) -> Policy:
    """Parse one non-comment, non-blank line into a :class:`Policy`."""
    reasons: List[str] = []
    body = text.strip()

    if "|" in body:
        route_part, policy_part = body.split("|", 1)
        route = route_part.strip()
        if not route:
            reasons.append("empty route before '|'")
        policy_text = policy_part.strip()
    else:
        route = f"(line {lineno})"
        policy_text = body

    if not policy_text:
        reasons.append("no policy value")

    if reasons:
        raise EntryError(reasons)

    try:
        directives, report_only = parse_policy_value(policy_text, lineno)
    except EntryError as exc:
        raise EntryError(list(exc.reasons)) from None

    return Policy(line=lineno, route=route, report_only=report_only,
                  directives=directives)


# --------------------------------------------------------------------------
# Audit.
# --------------------------------------------------------------------------
def _finding(policy: Policy, law: str, detail: str) -> Dict[str, Any]:
    code, _ = LAW_TEXT[law]
    return {"line": policy.line, "route": policy.route, "law": law,
            "kind": code, "detail": detail}


def _advisory(policy: Policy, kind: str, detail: str) -> Dict[str, Any]:
    return {"line": policy.line, "route": policy.route, "advisory": kind,
            "kind": ADVISORY_TEXT[kind][0], "detail": detail}


def _script_policies(policy: Policy) -> List[Directive]:
    """Every directive whose source list is a script execution policy.

    Audited independently, NOT resolved through the fallback chain: an absent
    ``script-src`` is P1's business, and reporting "no script-src" here as well
    would name one gap twice.
    """
    return [d for d in policy.directives if d.name in SCRIPT_DIRECTIVES]


def _effective_script_directives(policy: Policy) -> List[Directive]:
    """The script-family directives a browser will actually honour.

    W3C CSP3 ignores any directive whose name is already in the policy's
    directive set, so a second ``script-src`` is dead text. Reporting a law
    against that dead copy would send a fixer to a line no browser reads, and
    would silently bless the opposite case — a strict FIRST copy followed by an
    unsafe second copy that reads like the fix.
    """
    effective: List[Directive] = []
    for directive in _script_policies(policy):
        if policy.first(directive.name) is directive:
            effective.append(directive)
    return effective


def _universal_sources(directive: Directive) -> List[str]:
    return [s for s in directive.sources if is_universal(s)]


def audit_policy(policy: Policy) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Return ``(findings, advisories)`` for one parsed policy."""
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []

    names = policy.names()

    # -- P1: no default-src guard at all. -------------------------------
    if "default-src" not in names:
        unguarded = sorted(
            name for name in FETCH_DIRECTIVES
            if name != "default-src" and name not in names
        )
        detail = ("no default-src directive, so the absent fetch directives fall "
                  "through to allow-anything")
        if unguarded:
            detail += "; unguarded: " + ", ".join(unguarded)
        findings.append(_finding(policy, "P1", detail))

    # -- P2: the default-src guard is itself universal. ------------------
    default_src = policy.first("default-src")
    if default_src is not None:
        universal = _universal_sources(default_src)
        if universal:
            findings.append(_finding(
                policy, "P2",
                "default-src contains universal source(s) " + ", ".join(universal)
                + " — the fallback chain bottoms out on no guard at all"))

    # -- P3/P4/P5/P7/P11: the script execution policy. -------------------
    # Every script-family law must read the directive the BROWSER honours. P6
    # has already established that a later duplicate is ignored, so auditing the
    # ignored copy would report a defect no browser executes — and, worse, would
    # hide the case where the FIRST copy is the unsafe one and the second is the
    # fix someone believed was in force.
    script_directives = _effective_script_directives(policy)
    for directive in script_directives:
        universal = _universal_sources(directive)
        if universal:
            findings.append(_finding(
                policy, "P3",
                f"{directive.name} contains universal source(s) "
                + ", ".join(universal)))

        keywords = [keyword(s) for s in directive.sources]
        nonce_or_hash = has_nonce_or_hash(directive.sources)

        if "unsafe-eval" in keywords:
            findings.append(_finding(
                policy, "P4",
                f"{directive.name} allows 'unsafe-eval'; no nonce or hash "
                "neutralises it"))

        if "unsafe-inline" in keywords:
            if nonce_or_hash:
                advisories.append(_advisory(
                    policy, "A1",
                    f"{directive.name} carries 'unsafe-inline' next to a nonce or "
                    "hash, so the browser ignores it — delete it so a dropped "
                    "nonce cannot silently re-open the page"))
            else:
                findings.append(_finding(
                    policy, "P5",
                    f"{directive.name} allows 'unsafe-inline' with no nonce and "
                    "no hash, so any injected inline script executes"))

        if "strict-dynamic" in keywords and not nonce_or_hash:
            findings.append(_finding(
                policy, "P11",
                f"{directive.name} carries 'strict-dynamic' with no nonce and no "
                "hash, so it is inert — and it makes the browser ignore the host "
                "allowlist beside it"))

        bypass = [s for s in directive.sources
                  if s.strip().lower() in SCRIPT_BYPASS_SCHEMES]
        if bypass:
            findings.append(_finding(
                policy, "P7",
                f"{directive.name} allows {', '.join(bypass)}, a same-policy "
                "bypass for attacker-authored script"))

    # -- P8: object-src universal. --------------------------------------
    object_src = policy.first("object-src")
    if object_src is not None:
        universal = _universal_sources(object_src)
        if universal:
            findings.append(_finding(
                policy, "P8",
                "object-src contains universal source(s) " + ", ".join(universal)))

    # -- P6: duplicate directives are dead text. ------------------------
    seen: Dict[str, List[int]] = {}
    for directive in policy.directives:
        seen.setdefault(directive.name, []).append(directive.index)
    for name, indexes in seen.items():
        if len(indexes) > 1:
            ignored = ", ".join(str(i) for i in indexes[1:])
            findings.append(_finding(
                policy, "P6",
                f"{name} appears {len(indexes)} times; W3C CSP3 keeps the FIRST "
                f"(index {indexes[0]}) and ignores the rest (index {ignored}), so "
                "the later text is dead policy"))

    # -- P9/P10: NON-fetch directives default-src does not cover. --------
    if "frame-ancestors" not in names:
        findings.append(_finding(
            policy, "P9",
            "no frame-ancestors, so the page can be framed; frame-ancestors is a "
            "non-fetch directive and default-src does not cover it"))

    if "base-uri" not in names:
        findings.append(_finding(
            policy, "P10",
            "no base-uri, so an injected <base> retargets every relative URL; "
            "base-uri is a non-fetch directive and default-src does not cover it"))

    # -- Advisories. -----------------------------------------------------
    for directive in policy.directives:
        if directive.raw_name != directive.name:
            advisories.append(_advisory(
                policy, "A4",
                f"directive name {directive.raw_name!r} is not lower-case; names "
                "are case-insensitive, so this is legal and is the classic way a "
                "duplicate slips past a reader"))

        if directive.name not in KNOWN_DIRECTIVES:
            advisories.append(_advisory(
                policy, "A7",
                f"{directive.raw_name!r} is not a known CSP3 directive; a typo is "
                "dropped by the browser with no error"))

        if (not directive.sources
                and directive.name in SOURCE_LIST_DIRECTIVES):
            advisories.append(_advisory(
                policy, "A6",
                f"{directive.name} has an empty source list, which means 'none' "
                "— not 'unrestricted'"))

        scoped = [s for s in directive.sources if is_host_wildcard(s)]
        if scoped:
            advisories.append(_advisory(
                policy, "A2",
                f"{directive.name} carries scoped wildcard(s) "
                + ", ".join(scoped) + " — broad but not universal"))

        http_sources = [s for s in directive.sources if is_http_source(s)]
        if http_sources:
            advisories.append(_advisory(
                policy, "A3",
                f"{directive.name} carries http source(s) "
                + ", ".join(http_sources)
                + " — CSP3 also matches their secure variants, so the intent is "
                "ambiguous"))

    if policy.report_only:
        advisories.append(_advisory(
            policy, "A5",
            "the header is Content-Security-Policy-Report-Only, so nothing is "
            "enforced; every law above still fires but the browser only reports"))

    return findings, advisories


def audit_text(text: str) -> Dict[str, Any]:
    """Audit a whole header log. Pure: no clock, no IO."""
    lines = text.splitlines()
    policies: List[Policy] = []
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    parse_errors = 0

    for lineno, raw in enumerate(lines, start=1):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        try:
            policy = parse_line(stripped, lineno)
        except EntryError as exc:
            parse_errors += 1
            findings.append({
                "line": lineno, "route": "(unreadable)", "law": "E0",
                "kind": LAW_TEXT["E0"][0],
                "detail": "; ".join(exc.reasons),
            })
            continue
        policies.append(policy)
        policy_findings, policy_advisories = audit_policy(policy)
        findings.extend(policy_findings)
        advisories.extend(policy_advisories)

    if not policies:
        findings.append({
            "line": 0, "route": "(file)", "law": "R0",
            "kind": LAW_TEXT["R0"][0],
            "detail": "no line yielded a policy carrying a known CSP directive",
        })

    findings.sort(key=lambda f: (f["line"], LAWS.index(f["law"])))
    advisories.sort(key=lambda a: (a["line"], ADVISORIES.index(a["advisory"])))

    fired = sorted({f["law"] for f in findings}, key=LAWS.index)
    raised = sorted({a["advisory"] for a in advisories}, key=ADVISORIES.index)

    if any(f["law"] == "R0" for f in findings):
        exit_code = EXIT_USAGE
    elif findings:
        exit_code = EXIT_FINDINGS
    else:
        exit_code = EXIT_CLEAN

    return {
        "schema": SCHEMA,
        "title": DEFAULT_TITLE,
        "exit_code": exit_code,
        "lines_seen": len(lines),
        "policies_seen": len(policies),
        "unreadable_lines": parse_errors,
        "laws_fired": fired,
        "advisories_raised": raised,
        "findings": findings,
        "advisories": advisories,
        "counts": {
            "findings": len(findings),
            "advisories": len(advisories),
        },
        "policies": [
            {
                "line": p.line,
                "route": p.route,
                "report_only": p.report_only,
                "directives": [
                    {"index": d.index, "name": d.name, "raw_name": d.raw_name,
                     "sources": list(d.sources)}
                    for d in p.directives
                ],
            }
            for p in policies
        ],
    }


# --------------------------------------------------------------------------
# Rendering.
# --------------------------------------------------------------------------
def _cell(value: Any) -> str:
    """GFM-safe cell: escape the pipe, flatten newlines, never emit an empty row."""
    text = str(value).replace("\n", " ").replace("|", "\\|")
    return text if text.strip() else "—"


def _num(value: Any) -> str:
    """Render a number without an exponent, so a large byte count stays readable."""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return f"{value:.3f}".rstrip("0").rstrip(".")
    return str(value)


def render_markdown(report: Dict[str, Any], title: Optional[str] = None) -> str:
    heading = title or report["title"]
    out: List[str] = [f"# {heading}", ""]
    out.append(f"**Schema** — `{report['schema']}`")
    out.append("")
    out.append("|metric|value|")
    out.append("|---|---|")
    out.append(f"|exit code|{_num(report['exit_code'])}|")
    out.append(f"|lines seen|{_num(report['lines_seen'])}|")
    out.append(f"|policies parsed|{_num(report['policies_seen'])}|")
    out.append(f"|unreadable lines|{_num(report['unreadable_lines'])}|")
    out.append(f"|findings|{_num(report['counts']['findings'])}|")
    out.append(f"|advisories|{_num(report['counts']['advisories'])}|")
    out.append("")

    out.append("## Findings")
    out.append("")
    if report["findings"]:
        out.append("|line|route|law|kind|detail|")
        out.append("|---|---|---|---|---|")
        for f in report["findings"]:
            out.append(
                f"|{_num(f['line'])}|{_cell(f['route'])}|{_cell(f['law'])}"
                f"|{_cell(f['kind'])}|{_cell(f['detail'])}|"
            )
    else:
        out.append("None — no law fired.")
    out.append("")

    out.append("## Advisories (rc-neutral)")
    out.append("")
    if report["advisories"]:
        out.append("|line|route|id|kind|detail|")
        out.append("|---|---|---|---|---|")
        for a in report["advisories"]:
            out.append(
                f"|{_num(a['line'])}|{_cell(a['route'])}|{_cell(a['advisory'])}"
                f"|{_cell(a['kind'])}|{_cell(a['detail'])}|"
            )
    else:
        out.append("None.")
    out.append("")

    out.append("## Parsed directives")
    out.append("")
    if report["policies"]:
        out.append("|line|route|report-only|index|name|sources|")
        out.append("|---|---|---|---|---|---|")
        for p in report["policies"]:
            for d in p["directives"]:
                sources = " ".join(d["sources"]) if d["sources"] else "(empty)"
                out.append(
                    f"|{_num(p['line'])}|{_cell(p['route'])}"
                    f"|{'yes' if p['report_only'] else 'no'}|{_num(d['index'])}"
                    f"|{_cell(d['raw_name'])}|{_cell(sources)}|"
                )
    else:
        out.append("None.")
    out.append("")

    out.append("## Law reference")
    out.append("")
    out.append("|law|kind|fires on|")
    out.append("|---|---|---|")
    for law in LAWS:
        code, why = LAW_TEXT[law]
        out.append(f"|{_cell(law)}|{_cell(code)}|{_cell(why)}|")
    out.append("")

    out.append("## Advisory reference")
    out.append("")
    out.append("|id|kind|raises on|")
    out.append("|---|---|---|")
    for kind in ADVISORIES:
        code, why = ADVISORY_TEXT[kind]
        out.append(f"|{_cell(kind)}|{_cell(code)}|{_cell(why)}|")
    out.append("")

    out.append(f"<!-- _schema: {report['schema']} -->")
    return "\n".join(out) + "\n"


def render_json(report: Dict[str, Any], title: Optional[str] = None) -> str:
    payload = dict(report)
    if title:
        payload["title"] = title
    return json.dumps(payload, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


# --------------------------------------------------------------------------
# CLI.
# --------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="csp_directive_lint.py",
        description="Audit Content-Security-Policy headers for directive "
                    "conflicts, broad wildcards and missing default-src guards.",
    )
    parser.add_argument("--headers", required=True, metavar="PATH",
                        help="path to the CSP header log (TXT, one record/line)")
    parser.add_argument("--json", action="store_true",
                        help="emit the JSON envelope instead of Markdown")
    parser.add_argument("--md", action="store_true",
                        help="emit Markdown (the default; accepted for symmetry "
                             "with the sibling CLIs)")
    parser.add_argument("--out", metavar="PATH",
                        help="write the artefact to PATH (parents created)")
    parser.add_argument("--title", metavar="TITLE",
                        help="override the report title")
    parser.add_argument("--quiet", action="store_true",
                        help="suppress stdout; the exit code still reports")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:  # argparse already printed its own message
        return EXIT_USAGE if exc.code else EXIT_CLEAN

    path = Path(args.headers)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"csp_directive_lint.py: cannot read {path}: {exc}",
              file=sys.stderr)
        return EXIT_USAGE

    report = audit_text(text)
    if args.title:
        report["title"] = args.title

    rendered = (render_json(report, args.title) if args.json
                else render_markdown(report, args.title))

    if args.out:
        out_path = Path(args.out)
        try:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(rendered, encoding="utf-8")
        except OSError as exc:
            print(f"csp_directive_lint.py: cannot write {out_path}: {exc}",
                  file=sys.stderr)
            return EXIT_USAGE

    if not args.quiet:
        sys.stdout.write(rendered)

    return report["exit_code"]


if __name__ == "__main__":  # pragma: no cover - CLI entry
    sys.exit(main())
