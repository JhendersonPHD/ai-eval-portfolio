#!/usr/bin/env python3
"""check_md_citation_links.py — Markdown citation & internal-anchor freshness
checker (MD -> MD).

Schema: l3-portfolio/md-citation-links/v1

Answers one question about a case-study Markdown file: does every citation
mechanism a reader can click actually resolve, and is any citation definition
silently dead text?

Divergence from the three sibling checkers, all of which audit RENDERED HTML:
``scripts/check_internal_links.py`` (w282) owns ``href`` file existence,
``tools/check_anchor_fragments.py`` (w305) owns HTML fragment resolution and
``tools/check_link_anchors.py`` owns multi-page HTML reachability. None of them
can see the failure mode that exists only in SOURCE Markdown: a duplicated
reference definition. In HTML the second copy has already been discarded by
the renderer, so nothing downstream can report it; in Markdown it is a lie the
author believes.

Input: synthetic Markdown files given on the command line
(``tools/check_md_citation_links_example.md`` ships as the reference fixture).
NO dogfood path — no live-site scan, no network, no clock, no RNG.

Laws (each finding carries file + line + law + kind + detail; sorted by
``(file, line, law, kind)`` so two runs on the same input are byte-identical):

  F1 footnote_defined_twice   a footnote label is defined more than once; the
                              FIRST definition wins, every later one is dead
                              text (pandoc footnote extension correlates by
                              identifier; there is no override law).
  F2 footnote_undefined       ``[^label]`` reference with no definition.
  R1 reference_defined_twice  a CommonMark link reference definition label
                              repeats. CommonMark 0.31.2 §4.7: "If there are
                              several matching definitions, the first one
                              takes precedence" — the later copies are dead.
  R2 reference_undefined      ``[text][label]`` / ``[label][]`` with no
                              definition. Shortcut ``[label]`` is NOT a law:
                              CommonMark resolves a shortcut reference only
                              when a definition exists, so an unmatched
                              bracket is literal text by design.
  A1 anchor_unresolved        a same-document ``#fragment`` link that matches
                              no generated heading anchor and no explicit
                              ``id``/``name`` attribute.

Advisories (never move the exit code):
  F3 footnote_unreferenced    definition no reference points at.
  U1 reference_unused         reference definition no link uses.
  A2 duplicate_heading_anchor two headings slug to the same anchor; the second
                              gets a ``-1`` suffix, so a hand-written link to
                              the second heading without the suffix is dead.
  A3 fragment_unverified      a fragment on an external or cross-file target;
                              this tool cannot resolve it offline.
  A4 anchor_ambiguous_duplicate  a ``#base`` link where two headings slug to
                              ``base``. It RESOLVES — to the first heading —
                              so it is not a law, but the second heading is
                              only reachable as ``#base-1``.

Anchor law is GitHub's (docs.github.com "Section links"), implemented with the
``github-slugger`` 2.0.0 algorithm: lowercase, drop the punctuation set, then
spaces -> hyphens; a repeated slug gets ``-1``, ``-2``, ...; explicit
``<a id>`` / ``<a name>`` values are anchors too and are NOT numbered.

Exit codes: 0 clean, 2 findings, 1 usage-or-IO.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple
from urllib.parse import unquote

SCHEMA = "l3-portfolio/md-citation-links/v1"
DEFAULT_TITLE = "Markdown citation link audit"

EXIT_CLEAN = 0
EXIT_USAGE = 1
EXIT_FINDINGS = 2

LAWS = ("F1", "F2", "R1", "R2", "A1")
ADVISORIES = ("F3", "U1", "A2", "A3", "A4")

FENCE_RE = re.compile(r"^(?P<indent>[ ]{0,3})(?P<fence>`{3,}|~{3,})(?P<info>.*)$")
HEADING_RE = re.compile(r"^[ ]{0,3}(#{1,6})[ \t]+(.*?)[ \t]*#*[ \t]*$")
#: ``<a id="x">`` / ``<a name='x'>`` / any tag carrying an id attribute.
HTML_ANCHOR_RE = re.compile(
    r"""<[A-Za-z][^>]*?\s(?:id|name)\s*=\s*(?:"([^"]*)"|'([^']*)')""")

#: Footnote identifiers may not contain spaces, tabs, newlines or ``^[]``
#: (pandoc MANUAL, "Footnotes").
FOOTNOTE_DEF_RE = re.compile(r"^[ ]{0,3}\[\^([^\^\[\]\s]+)\]:[ \t]*(.*)$")
FOOTNOTE_REF_RE = re.compile(r"\[\^([^\^\[\]\s]+)\]")

#: CommonMark link reference definition: label, colon, destination, optional
#: title. Destination may be ``<bracketed>`` or a bare run.
REF_DEF_RE = re.compile(
    r"""^[ ]{0,3}\[(?P<label>[^\[\]\n]*)\]:[ \t]*
        (?P<dest><[^<>\n]*>|\S+)(?P<title>[ \t]+(?:"[^"\n]*"|'[^'\n]*'|\([^()\n]*\)))?[ \t]*$""",
    re.VERBOSE,
)
#: ``[text][label]`` and the collapsed ``[label][]`` form.
FULL_REF_RE = re.compile(r"\[([^\[\]\n]*)\]\[([^\[\]\n]*)\]")
INLINE_LINK_RE = re.compile(r"!?\[([^\[\]\n]*)\]\(([^()\n]*)\)")
CODE_SPAN_RE = re.compile(r"(`+)(?:.+?)\1", re.DOTALL)

#: Characters github-slugger 2.0.0 strips before the space->hyphen pass. The
#: published regex is a huge Unicode class; the ASCII slice below is the exact
#: subset that matters for ASCII headings, and non-ASCII punctuation is
#: handled by the Unicode-category pass in ``slugify``.
_SLUG_ASCII_STRIP = re.compile(r"[\x00-\x1f!-,./:-@\[-\^`\{-\x7f]")


def normalize_label(label: str) -> str:
    """CommonMark 0.31.2 §6.3 label normalisation: case-fold, strip outer
    whitespace, collapse internal whitespace runs to one space."""
    folded = " ".join(label.split())
    return folded.casefold()


def _strip_inline_markup(text: str) -> str:
    """Remove the inline markup GitHub ignores when slugging: code spans,
    emphasis markers, and inline link syntax (link text is kept)."""
    text = CODE_SPAN_RE.sub(lambda m: m.group(0).strip("`"), text)
    text = INLINE_LINK_RE.sub(lambda m: m.group(1), text)
    text = re.sub(r"(\*\*\*|\*\*|\*|___|__|_|~~)", "", text)
    return text


def slugify(heading: str) -> str:
    """github-slugger 2.0.0 ``slug()``: lowercase, drop the punctuation class,
    then every space becomes a hyphen."""
    value = _strip_inline_markup(heading).lower()
    value = _SLUG_ASCII_STRIP.sub("", value)
    value = "".join(
        ch for ch in value
        if ch.isalnum() or ch in " -_" or ord(ch) > 0x7F and not _is_punct(ch)
    )
    return value.replace(" ", "-")


def _is_punct(ch: str) -> bool:
    import unicodedata

    return unicodedata.category(ch).startswith("P")


def _mask_code_spans(line: str) -> str:
    """Replace code-span contents with spaces so link syntax inside backticks
    is never parsed. Length is preserved so line numbers stay honest."""
    def repl(match: "re.Match[str]") -> str:
        inner = match.group(0)
        return "`" + " " * (len(inner) - 2) + "`"

    return CODE_SPAN_RE.sub(repl, line)


def _code_spans_of(line: str) -> List[str]:
    return [m.group(0).strip("`") for m in CODE_SPAN_RE.finditer(line)]


def _iter_content_lines(text: str) -> List[Tuple[int, str]]:
    """Yield ``(lineno, line)`` for every line that is NOT inside a fenced
    code block. Fences are ``` and ~~~ with 3+ chars; a closing fence must
    use the same character and be at least as long."""
    out: List[Tuple[int, str]] = []
    fence: Optional[Tuple[str, int]] = None
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.rstrip("\n")
        match = FENCE_RE.match(line)
        if fence is None:
            if match:
                marker = match.group("fence")
                fence = (marker[0], len(marker))
                continue
            out.append((lineno, line))
        else:
            char, length = fence
            if match and match.group("fence")[0] == char \
                    and len(match.group("fence")) >= length \
                    and not match.group("info").strip():
                fence = None
            # Inside a fence: emit nothing.
    return out


def _slug_targets(lines: Sequence[Tuple[int, str]]) -> Tuple[
        Dict[str, int], List[Dict[str, Any]], Dict[str, List[int]]]:
    """Return ``(anchor -> first line, duplicate-heading advisories,
    base-slug -> every line that produced it)`` for all heading slugs plus
    explicit HTML id/name attributes."""
    targets: Dict[str, int] = {}
    occurrences: Dict[str, int] = {}
    bases: Dict[str, List[int]] = {}
    dupes: List[Dict[str, Any]] = []
    for lineno, line in lines:
        for match in HTML_ANCHOR_RE.finditer(line):
            value = match.group(1) if match.group(1) is not None else match.group(2)
            targets.setdefault(value, lineno)
        heading = HEADING_RE.match(line)
        if not heading:
            continue
        base = slugify(heading.group(2))
        if not base:
            continue
        bases.setdefault(base, []).append(lineno)
        slug = base
        while slug in occurrences:
            occurrences[base] += 1
            slug = f"{base}-{occurrences[base]}"
            dupes.append({"line": lineno, "advisory": "A2",
                          "kind": "duplicate_heading_anchor",
                          "detail": f"heading slugs to #{base}; this one is "
                                    f"#{slug}"})
        occurrences.setdefault(slug, 0)
        targets.setdefault(slug, lineno)
    return targets, dupes, bases


def _definitions(lines: Sequence[Tuple[int, str]]) -> Tuple[
        Dict[str, int], List[Dict[str, Any]], Dict[str, int], List[Dict[str, Any]]]:
    """Collect first-wins footnote and reference definitions plus the
    duplicate findings for the dead later copies."""
    foot: Dict[str, int] = {}
    ref: Dict[str, int] = {}
    findings: List[Dict[str, Any]] = []
    foot_dupes: List[Dict[str, Any]] = []
    for lineno, line in lines:
        fmatch = FOOTNOTE_DEF_RE.match(line)
        if fmatch:
            label = fmatch.group(1)
            if label.casefold() in foot:
                foot_dupes.append({
                    "line": lineno, "law": "F1",
                    "kind": "footnote_defined_twice",
                    "detail": f"[^{label}] already defined on line "
                              f"{foot[label.casefold()]}; this copy is dead text",
                })
            else:
                foot[label.casefold()] = lineno
            continue
        rmatch = REF_DEF_RE.match(line)
        if rmatch:
            label = normalize_label(rmatch.group("label"))
            if not label:
                continue
            if label in ref:
                findings.append({
                    "line": lineno, "law": "R1",
                    "kind": "reference_defined_twice",
                    "detail": f"[{label}] already defined on line {ref[label]}; "
                              f"CommonMark keeps the first definition, this "
                              f"copy is dead text",
                })
            else:
                ref[label] = lineno
    return foot, foot_dupes, ref, findings


def _link_scan(lines: Sequence[Tuple[int, str]], ref_defs: Dict[str, int],
               foot_defs: Dict[str, int], targets: Dict[str, int],
               bases: Dict[str, List[int]], name: str) -> Tuple[
        List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, int], Dict[str, int]]:
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    used_refs: Dict[str, int] = {}
    used_foot: Dict[str, int] = {}
    seen_shortcut: Dict[str, int] = {}

    for lineno, raw in lines:
        # Footnote definitions never carry references on their own line.
        if FOOTNOTE_DEF_RE.match(raw) or REF_DEF_RE.match(raw):
            continue
        line = _mask_code_spans(raw)

        for match in FOOTNOTE_REF_RE.finditer(line):
            label = match.group(1).casefold()
            used_foot[label] = lineno
            if label not in foot_defs:
                findings.append({
                    "file": name, "line": lineno, "law": "F2",
                    "kind": "footnote_undefined",
                    "detail": f"[^{match.group(1)}] has no footnote definition",
                })

        consumed = [m.span() for m in INLINE_LINK_RE.finditer(line)]
        for match in FULL_REF_RE.finditer(line):
            if any(s <= match.start() < e for s, e in consumed):
                continue
            text_label, ref_label = match.group(1), match.group(2)
            label = normalize_label(ref_label or text_label)
            if not label:
                continue
            if label in ref_defs:
                used_refs[label] = lineno
            else:
                findings.append({
                    "file": name, "line": lineno, "law": "R2",
                    "kind": "reference_undefined",
                    "detail": f"[{text_label}][{ref_label}] has no reference "
                              f"definition",
                })
            consumed.append(match.span())

        for match in INLINE_LINK_RE.finditer(line):
            dest = match.group(2).strip()
            if not dest:
                continue
            target = dest.split()[0].strip("<>")
            if "#" not in target:
                continue
            path, _, fragment = target.partition("#")
            if not fragment:
                continue  # bare "#" is scroll-to-top, not a claim
            if path:
                advisories.append({
                    "file": name, "line": lineno, "advisory": "A3",
                    "kind": "fragment_unverified",
                    "detail": f"fragment #{fragment} on target {path} is not "
                              f"verifiable offline",
                })
                continue
            resolved = unquote(fragment)
            if resolved in bases and len(bases[resolved]) > 1:
                # #base always lands on the FIRST duplicate; the second copy
                # is only reachable as #base-1. Resolves, but not where the
                # author most likely meant.
                advisories.append({
                    "file": name, "line": lineno, "advisory": "A4",
                    "kind": "anchor_ambiguous_duplicate",
                    "detail": f"#{fragment} resolves to the heading on line "
                              f"{bases[resolved][0]}; the duplicate on line "
                              f"{bases[resolved][-1]} is #{fragment}-1",
                })
            if resolved not in targets:
                findings.append({
                    "file": name, "line": lineno, "law": "A1",
                    "kind": "anchor_unresolved",
                    "detail": f"#{fragment} matches no heading anchor or "
                              f"explicit id/name in this document",
                })

        # Shortcut candidates: a bare [label] whose label has a definition.
        stripped = FULL_REF_RE.sub(" ", INLINE_LINK_RE.sub(" ", line))
        stripped = FOOTNOTE_REF_RE.sub(" ", stripped)
        for match in re.finditer(r"\[([^\[\]\n]*)\]", stripped):
            label = normalize_label(match.group(1))
            if label and label in ref_defs:
                used_refs.setdefault(label, lineno)
                seen_shortcut[label] = lineno
    return findings, advisories, used_refs, used_foot


def analyze_text(text: str, name: str = "input.md") -> Dict[str, Any]:
    """Audit one Markdown document. Pure function of ``(text, name)``."""
    lines = _iter_content_lines(text)
    targets, dupes, bases = _slug_targets(lines)
    foot_defs, foot_dupes, ref_defs, ref_dupes = _definitions(lines)
    findings, advisories, used_refs, used_foot = _link_scan(
        lines, ref_defs, foot_defs, targets, bases, name)

    for item in foot_dupes:
        findings.append({"file": name, **item})
    for item in ref_dupes:
        findings.append({"file": name, **item})
    for item in dupes:
        advisories.append({"file": name, **item})

    for label, lineno in sorted(foot_defs.items()):
        if label not in used_foot:
            advisories.append({
                "file": name, "line": lineno, "advisory": "F3",
                "kind": "footnote_unreferenced",
                "detail": f"[^{label}] is defined but never referenced",
            })
    for label, lineno in sorted(ref_defs.items()):
        if label not in used_refs:
            advisories.append({
                "file": name, "line": lineno, "advisory": "U1",
                "kind": "reference_unused",
                "detail": f"[{label}] is defined but no link uses it",
            })

    findings.sort(key=lambda f: (f["file"], f["line"], f["law"], f["kind"]))
    advisories.sort(key=lambda a: (a["file"], a["line"], a["advisory"], a["kind"]))

    census = {
        "lines": len(text.splitlines()),
        "headings": sum(1 for _, text_line in lines
                        if HEADING_RE.match(text_line)),
        "footnote_definitions": len(foot_defs),
        "footnote_references": sum(1 for _, text_line in lines
                                   if not FOOTNOTE_DEF_RE.match(text_line)
                                   for _ in FOOTNOTE_REF_RE.finditer(
                                       _mask_code_spans(text_line))),
        "reference_definitions": len(ref_defs),
        "anchors": len(targets),
    }
    return {
        "schema": SCHEMA,
        "files": [name],
        "findings": findings,
        "advisories": advisories,
        "census": census,
        "exit_code": EXIT_FINDINGS if findings else EXIT_CLEAN,
    }


def analyze_files(documents: Dict[str, str]) -> Dict[str, Any]:
    """Audit several documents, merging into one deterministic report."""
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    census = {"lines": 0, "headings": 0, "footnote_definitions": 0,
              "footnote_references": 0, "reference_definitions": 0,
              "anchors": 0}
    for name in sorted(documents):
        report = analyze_text(documents[name], name)
        findings.extend(report["findings"])
        advisories.extend(report["advisories"])
        for key, value in report["census"].items():
            census[key] += value
    findings.sort(key=lambda f: (f["file"], f["line"], f["law"], f["kind"]))
    advisories.sort(key=lambda a: (a["file"], a["line"], a["advisory"], a["kind"]))
    return {
        "schema": SCHEMA,
        "files": sorted(documents),
        "findings": findings,
        "advisories": advisories,
        "census": census,
        "exit_code": EXIT_FINDINGS if findings else EXIT_CLEAN,
    }


def render_markdown(report: Dict[str, Any], title: Optional[str] = None) -> str:
    heading = title or DEFAULT_TITLE
    census = report["census"]
    out: List[str] = []
    out.append(f"# {heading} — {len(report['files'])} file(s)")
    out.append("")
    out.append(f"_Schema: {report['schema']}_")
    out.append("")
    out.append("## Census")
    out.append("")
    out.append("| Metric | Count |")
    out.append("|--------|------:|")
    for key in ("lines", "headings", "footnote_definitions",
                "footnote_references", "reference_definitions", "anchors"):
        out.append(f"| {key.replace('_', ' ')} | {census[key]} |")
    out.append("")
    out.append("## Findings")
    out.append("")
    if not report["findings"]:
        out.append("_None._")
    else:
        out.append("| File | Line | Law | Kind | Detail |")
        out.append("|------|-----:|-----|------|--------|")
        for f in report["findings"]:
            out.append(f"| {f['file']} | {f['line']} | {f['law']} | "
                       f"{f['kind']} | {f['detail']} |")
    out.append("")
    out.append("## Advisories")
    out.append("")
    if not report["advisories"]:
        out.append("_None._")
    else:
        out.append("| File | Line | Advisory | Kind | Detail |")
        out.append("|------|-----:|----------|------|--------|")
        for a in report["advisories"]:
            out.append(f"| {a['file']} | {a['line']} | {a['advisory']} | "
                       f"{a['kind']} | {a['detail']} |")
    out.append("")
    out.append(f"_Total: {len(report['findings'])} finding(s), "
               f"{len(report['advisories'])} advisory(ies)._")
    out.append("")
    return "\n".join(out)


def render_json(report: Dict[str, Any], title: Optional[str] = None) -> str:
    payload = dict(report)
    if title:
        payload["title"] = title
    return json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="check_md_citation_links.py",
        description="Audit Markdown citation definitions and internal anchors.")
    parser.add_argument("paths", nargs="+", metavar="MD",
                        help="Markdown file(s) to audit")
    parser.add_argument("--json", action="store_true",
                        help="emit JSON instead of Markdown")
    parser.add_argument("--out", metavar="PATH", help="write the report here")
    parser.add_argument("--title", metavar="TEXT", help="override the H1 title")
    parser.add_argument("--quiet", action="store_true",
                        help="suppress stdout (implies --out)")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return EXIT_USAGE if exc.code else EXIT_CLEAN

    documents: Dict[str, str] = {}
    for raw in args.paths:
        path = Path(raw)
        try:
            documents[path.name] = path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"check_md_citation_links.py: cannot read {path}: {exc}",
                  file=sys.stderr)
            return EXIT_USAGE

    report = analyze_files(documents)
    rendered = (render_json(report, args.title) if args.json
                else render_markdown(report, args.title))

    if args.out:
        out_path = Path(args.out)
        try:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(rendered, encoding="utf-8")
        except OSError as exc:
            print(f"check_md_citation_links.py: cannot write {out_path}: {exc}",
                  file=sys.stderr)
            return EXIT_USAGE

    if not args.quiet:
        sys.stdout.write(rendered)

    return report["exit_code"]


if __name__ == "__main__":  # pragma: no cover - CLI entry
    sys.exit(main())
