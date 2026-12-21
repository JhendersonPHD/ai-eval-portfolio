#!/usr/bin/env python3
"""build_csp_policy.py — strict static-site Content-Security-Policy builder
and reporter CLI (JSON -> TXT/MD/header/json).

Schema: l3-portfolio/csp-policy/v1

    {
      "schema": "l3-portfolio/csp-policy/v1",
      "site": "ai-eval-portfolio",          # optional, defaults to "static site"
      "title": "optional report title",     # optional, defaults to site + " CSP policy"
      "strict": true,                       # optional bool; --strict forces it
      "directives": [                       # 1..40 entries, INPUT ORDER kept
        {"name": "default-src",             # known CSP3 directive name
         "sources": ["'self'"],             # source list (order kept)
         "note": "optional human note"}     # optional
      ]
    }

A dict of {"name": [sources]} is ALSO accepted (insertion order preserved);
entries may then carry no note.

Renders THREE human artefacts from ONE policy:

  * ``header``  — the exact ``Content-Security-Policy`` header value,
                  directives joined ``"; "`` (deterministic, no clock);
  * ``md``      — Markdown report: header block, directive table, findings
                  table, ``_schema`` footer (no wall clock);
  * ``txt``     — plain-text report, same content, no markdown pipes.

``--json`` emits a machine payload instead of a rendered report.

Pure stdlib: argparse, json, re, sys. Zero deps, zero network, zero clock.

Laws (fail-closed, pinned kinds):

 1  SCHEMA      spec must be a dict with schema == l3-portfolio/csp-policy/v1.
 2  DIRECTIVES  one non-empty list (or dict) of directives, 1..40 inclusive.
 3  NAME        directive name must be a non-empty string in KNOWN (CSP3
                directive set, MDN/W3C); unknown -> violation unknown_directive.
 4  SOURCES     every source a non-empty string matching a keyword (quoted),
                scheme-source (``data:``/``https:``/...), host-source
                (``*.example.com``, ``example.com:8443/x``) or bare ``*``;
                else violation bad_source.
 5  UNQUOTED    bare ``self``/``none``/``unsafe-inline``/``unsafe-eval``/
                ``unsafe-hashes``/``strict-dynamic`` (missing quotes) ->
                violation unquoted_keyword: CSP matches them as HOSTS, so
                the policy silently fails open (w3.org/TR/CSP3 source lists).
 6  EMPTY       empty sources list -> violation empty_sources, EXCEPT the
                two boolean directives upgrade-insecure-requests and
                block-all-mixed-content, which take no sources.
 7  DUPLICATE   a repeated directive name -> violation duplicate_directive;
                FIRST occurrence wins in the emitted header; the later one
                is still listed in the directive tables with emitted=false
                (the report shows what was dropped, not silently hides it).
 8  ORDER       directives render in INPUT order, never sorted (the KPI-ORDER
                precedent: the author's ordering is the contract).
 9  HEADER      header value = ``name source source; name source`` — one
                space between name and sources, sources space-joined,
                ``"; "`` between directives; boolean directives emit the
                bare name. Deterministic: same spec -> same bytes.
10  ESCAPE      markdown cells escape ``|`` as ``\\|`` and newlines as
                spaces; the header block is a fenced ```text block; the
                txt format never uses pipes.
11  STRICT      with strict on (spec ``"strict": true`` or ``--strict``):
                missing frame-ancestors -> warn missing_frame_ancestors;
                missing base-uri -> warn missing_base_uri;
                'unsafe-inline'/'unsafe-eval' in any script-src* -> warn
                unsafe_script_keyword; object-src present and not 'none' ->
                warn object_src_not_none; a bare ``*`` source -> warn
                wildcard_source; an ``http:`` scheme-source -> warn
                http_source (mixed content on an https site).
                Strict checks are WARNINGS; they never move rc.
12  RC          0 clean / 1 at least one VIOLATION / 2 empty, unreadable,
                bad JSON, or schema violation. Warnings never move rc.
13  OUT         --out writes the rendered artefact (byte-identical to the
                stdout render) and creates missing parent dirs; a failure
                to write is rc 2.
14  JSON        --json payload schema l3-portfolio/csp-policy/payload/v1:
                counts, header, per-directive records (name + sources +
                note) and findings records; no markup in the payload.

Where this fits the portfolio: site/ is a zero-build static corpus; waves
320-322 emitted per-asset artefacts (OG cards, JSON-LD, srcset). This is
the FIRST tool that emits the SITE-LEVEL security contract — the exact
header a static host must serve — plus the human-readable audit of it, and
the first TEXT/MD reporter (previous emitters were HTML/XML/SVG).
"""

from __future__ import annotations

import argparse
import json
import re
import sys

SCHEMA = "l3-portfolio/csp-policy/v1"
PAYLOAD_SCHEMA = "l3-portfolio/csp-policy/payload/v1"

MAX_DIRECTIVES = 40

# KNOWN CSP3 directive names (W3C CSP3 + the reporting/boolean members in
# everyday use; MDN's Content-Security-Policy directive reference).
KNOWN_DIRECTIVES = frozenset(
    {
        "child-src",
        "connect-src",
        "default-src",
        "font-src",
        "frame-src",
        "img-src",
        "manifest-src",
        "media-src",
        "object-src",
        "prefetch-src",
        "script-src",
        "script-src-elem",
        "script-src-attr",
        "style-src",
        "style-src-elem",
        "style-src-attr",
        "worker-src",
        "base-uri",
        "form-action",
        "frame-ancestors",
        "sandbox",
        "upgrade-insecure-requests",
        "block-all-mixed-content",
        "report-uri",
        "report-to",
        "trusted-types",
        "require-trusted-types-for",
    }
)

BOOLEAN_DIRECTIVES = frozenset({"upgrade-insecure-requests", "block-all-mixed-content"})

# Quoted keywords. nonce-/sha<N>-/report-/src- carry a payload suffix.
_KEYWORD_RE = re.compile(
    r"^'(?:self|none|unsafe-inline|unsafe-eval|unsafe-hashes|strict-dynamic"
    r"|nonce-[A-Za-z0-9+/_=-]+|sha(?:256|384|512)-[A-Za-z0-9+/=]+"
    r"|report-[A-Za-z0-9-]+|src-[A-Za-z0-9-]+)'$"
)
_UNQUOTED_KEYWORDS = frozenset(
    {
        "self",
        "none",
        "unsafe-inline",
        "unsafe-eval",
        "unsafe-hashes",
        "strict-dynamic",
    }
)
# scheme-source: data:, blob:, mediastream:, filesystem:, https:, http:, ...
_SCHEME_SOURCE_RE = re.compile(r"^[a-z][a-z0-9+.\-]*:$")
# host-source: optional scheme, optional wildcard label, host with alnum
# edges (dots/dashes/underscores inside), optional port, optional path.
# ``*`` alone is a bare wildcard (valid, but warned in strict). Tight
# charset: no spaces, quotes, or ``!`` — a typo'd source must fail closed.
_HOST_SOURCE_RE = re.compile(
    r"^(?:[a-z][a-z0-9+.\-]*://)?"            # optional scheme://
    r"(?:\*\.)?"                              # optional wildcard label
    r"[a-z0-9](?:[a-z0-9.\-_]*[a-z0-9])?"     # host: alnum edges
    r"(?::[0-9*]+)?"                          # optional :port (or :*)
    r"(?:/[^\s]*)?$"                          # optional path
)
_HTTP_SCHEME_RE = re.compile(r"^https?://")


class SpecError(Exception):
    """Fail-closed spec problem -> rc 2 with a pinned kind on stderr."""


# --- findings ---------------------------------------------------------------


def _finding(kind: str, severity: str, directive: str, detail: str) -> dict:
    return {"kind": kind, "severity": severity, "directive": directive, "detail": detail}


VIOL = "violation"
WARN = "warning"


def _valid_source(source: str) -> bool:
    if not source:
        return False
    if _KEYWORD_RE.match(source):
        return True
    if source == "*":
        return True
    if _SCHEME_SOURCE_RE.match(source):
        return True
    return bool(_HOST_SOURCE_RE.match(source))


# --- parsing ----------------------------------------------------------------


def _parse_directive(entry: object, index: int) -> tuple[str, list[str], str]:
    """Return (name, sources, note). Entry may be a dict or a [name, sources]
    pair. Bad shape -> SpecError."""
    if isinstance(entry, dict):
        name = entry.get("name")
        sources = entry.get("sources", [])
        note = entry.get("note", "")
    elif isinstance(entry, (list, tuple)) and len(entry) == 2:
        name, sources = entry
        note = ""
    else:
        raise SpecError(f"directive #{index}: expected an object or a [name, sources] pair")
    if not isinstance(name, str) or not name.strip():
        raise SpecError(f"directive #{index}: name must be a non-empty string")
    if not isinstance(sources, list) or not all(isinstance(s, str) for s in sources):
        raise SpecError(f"directive #{index}: sources must be a list of strings")
    if not isinstance(note, str):
        raise SpecError(f"directive #{index}: note must be a string")
    return name.strip(), list(sources), note.strip()


def _extract_directives(spec: dict) -> list[tuple[str, list[str], str]]:
    raw = spec.get("directives")
    if isinstance(raw, dict):
        # dict form: {"name": [sources]} — insertion order preserved (law 8).
        out: list[tuple[str, list[str], str]] = []
        for name, sources in raw.items():
            if isinstance(sources, dict):
                out.append(_parse_directive({"name": name, **sources}, len(out)))
            elif isinstance(sources, list):
                out.append((str(name), list(sources), ""))
            else:
                raise SpecError(f"directive {name!r}: sources must be a list")
        return out
    if isinstance(raw, list):
        return [_parse_directive(entry, i) for i, entry in enumerate(raw)]
    raise SpecError("directives: expected a list or a dict")


# --- the policy engine ------------------------------------------------------


def build_policy(spec: object, force_strict: bool = False) -> dict:
    """Parse + validate + render. Returns the full state dict:

    {site, title, strict, header, directives: [{name, sources, note,
     emitted}], findings: [...], counts: {directives, violations, warnings}}

    Raises SpecError for rc-2 conditions.
    """
    if not isinstance(spec, dict):
        raise SpecError("spec: expected a JSON object")
    if spec.get("schema") != SCHEMA:
        raise SpecError(f"schema: expected {SCHEMA}, got {spec.get('schema')!r}")
    site = str(spec.get("site") or "static site").strip() or "static site"
    title = str(spec.get("title") or "").strip() or f"{site} CSP policy"
    strict = bool(spec.get("strict", False)) or force_strict

    parsed = _extract_directives(spec)
    if not 1 <= len(parsed) <= MAX_DIRECTIVES:
        raise SpecError(f"directives: expected 1..{MAX_DIRECTIVES} entries, got {len(parsed)}")

    findings: list[dict] = []
    directives: list[dict] = []
    seen: dict[str, int] = {}
    header_parts: list[str] = []

    for index, (name, sources, note) in enumerate(parsed):
        # law 3: known directive name
        known = name in KNOWN_DIRECTIVES
        if not known:
            findings.append(
                _finding(
                    "unknown_directive",
                    VIOL,
                    name,
                    f"directive #{index}: {name!r} is not a known CSP3 directive name",
                )
            )
        # law 7: duplicate — first wins in the header, later one is recorded
        # with emitted=false so the report tables show the drop
        if name in seen:
            findings.append(
                _finding(
                    "duplicate_directive",
                    VIOL,
                    name,
                    f"directive #{index}: {name!r} repeats directive #{seen[name]}; "
                    "the first occurrence wins and the duplicate is dropped",
                )
            )
            directives.append(
                {"name": name, "sources": list(sources), "note": note, "emitted": False}
            )
            continue
        seen[name] = index

        # law 5: unquoted keywords (silent fail-open)
        for source in sources:
            if source in _UNQUOTED_KEYWORDS:
                findings.append(
                    _finding(
                        "unquoted_keyword",
                        VIOL,
                        name,
                        f"source {source!r} must be quoted ('{source}'): unquoted, "
                        "CSP matches it as a HOST and the policy fails open",
                    )
                )
        # law 4: source syntax
        for source in sources:
            if not _valid_source(source):
                findings.append(
                    _finding(
                        "bad_source",
                        VIOL,
                        name,
                        f"source {source!r} is neither a quoted keyword, a scheme-source "
                        "nor a host-source",
                    )
                )
        # law 6: empty sources (booleans exempt)
        if not sources and name not in BOOLEAN_DIRECTIVES:
            findings.append(
                _finding(
                    "empty_sources",
                    VIOL,
                    name,
                    f"directive {name!r} has an empty source list",
                )
            )
        # law 11: strict warnings (never move rc)
        if strict:
            if any(s == "*" for s in sources):
                findings.append(
                    _finding(
                        "wildcard_source",
                        WARN,
                        name,
                        f"strict policy: bare '*' in {name!r} allows every origin",
                    )
                )
            if any(_HTTP_SCHEME_RE.match(s) or s == "http:" for s in sources):
                findings.append(
                    _finding(
                        "http_source",
                        WARN,
                        name,
                        f"strict policy: http scheme-source in {name!r} is mixed content "
                        "on an https site",
                    )
                )
        if name.startswith("script-src") and strict:
            for kw in ("'unsafe-inline'", "'unsafe-eval'"):
                if kw in sources:
                    findings.append(
                        _finding(
                            "unsafe_script_keyword",
                            WARN,
                            name,
                            f"strict policy: {kw} in {name!r} — prefer nonce/hash + "
                            "strict-dynamic (web.dev/articles/strict-csp)",
                        )
                    )
                    break

        # every directive that reaches here is non-duplicate, so all are
        # emitted; booleans emit their bare name (law 9)
        directives.append(
            {"name": name, "sources": list(sources), "note": note, "emitted": True}
        )

        # law 9: header assembly
        if name in BOOLEAN_DIRECTIVES:
            header_parts.append(name)
        else:
            header_parts.append(f"{name} {' '.join(sources)}".rstrip())

    # strict structural warnings
    if strict:
        if "frame-ancestors" not in seen:
            findings.append(
                _finding(
                    "missing_frame_ancestors",
                    WARN,
                    "(policy)",
                    "strict policy has no frame-ancestors: clickjacking surface is open",
                )
            )
        if "base-uri" not in seen:
            findings.append(
                _finding(
                    "missing_base_uri",
                    WARN,
                    "(policy)",
                    "strict policy has no base-uri: a <base> tag can rewrite every "
                    "relative URL",
                )
            )
        if "object-src" in seen:
            obj = next(d for d in directives if d["name"] == "object-src")
            if obj["sources"] and obj["sources"] != ["'none'"]:
                findings.append(
                    _finding(
                        "object_src_not_none",
                        WARN,
                        "object-src",
                        "strict policy: object-src should be 'none' on a zero-plugin "
                        "static site",
                    )
                )

    header = "; ".join(header_parts)
    violations = sum(1 for f in findings if f["severity"] == VIOL)
    warnings = sum(1 for f in findings if f["severity"] == WARN)
    return {
        "site": site,
        "title": title,
        "strict": strict,
        "header": header,
        "directives": directives,
        "findings": findings,
        "counts": {
            "directives": len(directives),
            "violations": violations,
            "warnings": warnings,
        },
    }


# --- renderers --------------------------------------------------------------


def _md_cell(text: str) -> str:
    """Law 10: escape pipes and newlines for a markdown table cell."""
    return text.replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ").replace("\r", " ")


def render_header(state: dict) -> str:
    return state["header"] + "\n"


def render_md(state: dict) -> str:
    counts = state["counts"]
    lines: list[str] = []
    lines.append(f"# {state['title']}")
    lines.append("")
    lines.append(
        f"Site `{_md_cell(state['site'])}` · strict mode "
        f"{'ON' if state['strict'] else 'off'} · {counts['directives']} directives · "
        f"{counts['violations']} violations · {counts['warnings']} warnings"
    )
    lines.append("")
    lines.append("## Content-Security-Policy header")
    lines.append("")
    lines.append("```text")
    lines.append(state["header"])
    lines.append("```")
    lines.append("")
    lines.append("## Directives")
    lines.append("")
    lines.append("| Directive | Sources | In header | Note |")
    lines.append("|---|---|---|---|")
    for d in state["directives"]:
        src = " ".join(d["sources"]) if d["sources"] else "(boolean)"
        lines.append(
            f"| `{_md_cell(d['name'])}` | {_md_cell(src)} | "
            f"{'yes' if d['emitted'] else 'no (duplicate dropped)'} | {_md_cell(d['note'] or '—')} |"
        )
    lines.append("")
    lines.append("## Findings")
    lines.append("")
    if not state["findings"]:
        lines.append("(none)")
    else:
        lines.append("| # | Severity | Kind | Directive | Detail |")
        lines.append("|---|---|---|---|---|")
        for i, f in enumerate(state["findings"], 1):
            lines.append(
                f"| {i} | {f['severity']} | `{_md_cell(f['kind'])}` | "
                f"{_md_cell(f['directive'])} | {_md_cell(f['detail'])} |"
            )
    lines.append("")
    lines.append(f"_schema {SCHEMA} · no wall clock: same spec, same bytes_")
    lines.append("")
    return "\n".join(lines)


def render_txt(state: dict) -> str:
    counts = state["counts"]
    lines: list[str] = []
    bar = "=" * 72
    lines.append(bar)
    lines.append(state["title"])
    lines.append(bar)
    lines.append(f"site: {state['site']}")
    lines.append(f"strict: {'on' if state['strict'] else 'off'}")
    lines.append(
        f"directives: {counts['directives']}  violations: {counts['violations']}  "
        f"warnings: {counts['warnings']}"
    )
    lines.append("")
    lines.append("Content-Security-Policy header:")
    lines.append("")
    lines.append(state["header"])
    lines.append("")
    lines.append("Directives:")
    for d in state["directives"]:
        src = " ".join(d["sources"]) if d["sources"] else "(boolean)"
        flag = "" if d["emitted"] else "  [duplicate dropped]"
        note = f"  # {d['note']}" if d["note"] else ""
        lines.append(f"  {d['name']}: {src}{flag}{note}")
    lines.append("")
    lines.append("Findings:")
    if not state["findings"]:
        lines.append("  (none)")
    else:
        for i, f in enumerate(state["findings"], 1):
            lines.append(f"  {i}. [{f['severity']}] {f['kind']} ({f['directive']}): {f['detail']}")
    lines.append("")
    lines.append(f"_schema {SCHEMA} · no wall clock: same spec, same bytes_")
    lines.append("")
    return "\n".join(lines)


def payload(state: dict) -> dict:
    return {
        "schema": PAYLOAD_SCHEMA,
        "site": state["site"],
        "title": state["title"],
        "strict": state["strict"],
        "header": state["header"],
        "counts": state["counts"],
        "directives": state["directives"],
        "findings": state["findings"],
    }


FORMATS = {"header": render_header, "md": render_md, "txt": render_txt}


# --- CLI ---------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="build_csp_policy.py",
        description=(
            "Build a strict static-site Content-Security-Policy header from a "
            "JSON policy spec and render TXT/MD reports (deterministic, stdlib)."
        ),
    )
    parser.add_argument("spec", help="path to the policy JSON (or - for stdin)")
    parser.add_argument(
        "--format",
        choices=sorted(FORMATS),
        default="md",
        help="rendered artefact format (default: md)",
    )
    parser.add_argument("--out", metavar="PATH", help="write the artefact to PATH (parents created)")
    parser.add_argument("--strict", action="store_true", help="force strict mode on")
    parser.add_argument("--json", action="store_true", help="emit the payload JSON instead")
    parser.add_argument("--title", metavar="TITLE", help="override the report title")
    args = parser.parse_args(argv)

    try:
        if args.spec == "-":
            text = sys.stdin.read()
        else:
            with open(args.spec, encoding="utf-8") as handle:
                text = handle.read()
        if not text.strip():
            raise SpecError("spec: empty input")
        try:
            spec = json.loads(text)
        except json.JSONDecodeError as exc:
            raise SpecError(f"spec: invalid JSON ({exc.msg} at line {exc.lineno})") from exc
    except OSError as exc:
        print(f"build_csp_policy: cannot read spec: {exc}", file=sys.stderr)
        return 2
    except SpecError as exc:
        print(f"build_csp_policy: {exc}", file=sys.stderr)
        return 2

    try:
        state = build_policy(spec, force_strict=args.strict)
    except SpecError as exc:
        print(f"build_csp_policy: {exc}", file=sys.stderr)
        return 2

    if args.title:
        state["title"] = args.title.strip() or state["title"]

    if args.json:
        out = json.dumps(payload(state), indent=2, ensure_ascii=False) + "\n"
    else:
        out = FORMATS[args.format](state)

    if args.out:
        try:
            from pathlib import Path

            path = Path(args.out)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(out, encoding="utf-8")
        except OSError as exc:
            print(f"build_csp_policy: cannot write {args.out}: {exc}", file=sys.stderr)
            return 2
        print(f"wrote {args.out} ({len(out.encode('utf-8'))} bytes)")
    else:
        sys.stdout.write(out)

    return 1 if state["counts"]["violations"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
