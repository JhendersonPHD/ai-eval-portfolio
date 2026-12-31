#!/usr/bin/env python3
"""md_badge_link_consistency_cli.py — Markdown badge/link syntax consistency
auditor over the local docs corpus (README, docs/, case-studies/,
site/oss-tools/*/README.md).

Read-only, stdlib-only, offline, no clock, no RNG, byte-deterministic.
Schema: ``l3-portfolio/md-badge-link-consistency/v1``.

Why this tool and not another law on a sibling (measured overlap, 2026-12-29):
  scripts/check_md_link_rel.py (W338) — audits rel=noopener + unsafe schemes
    on EVERY md/html link surface; it never parses the BADGE idiom itself, so
    a badge whose shields path silently mis-splits passes clean.
  scripts/check_link_anchor_graph.py (W247) / portfolio_link_graph_cli.py
    (W475) — target EXISTENCE and reachability; a syntactically-valid-but-
    wrongly-escaped shields URL has a fine target and is invisible to them.
  tools/portfolio_img_alt_cli.py — HTML ``<img alt>`` surfaces only.
  tools/leaderboard_badge_strip.py — RENDERS synthetic pills from JSON; never
    audits authored markdown badges.
  Nothing checks the canonical GitHub badge row
  ``[![alt](https://img.shields.io/badge/LABEL-MESSAGE-COLOR.svg)](link)``
  for wrapper integrity, shields static-path escaping law, color validity,
  per-file style consistency, or duplicate-label drift. This CLI owns that.

Grounding (verified 2026-12-29 via search_hub, shields.io docs):
  Static badge path grammar: /badge/<LABEL>-<MESSAGE>-<COLOR>[.svg];
  a literal '-' inside a segment MUST be written '--', a literal '_' MUST be
  '__'; a space is '~-' or '%20'. COLOR is 3- or 6-digit hex (optional
  leading #/%23) or a named color {brightgreen, green, yellowgreen, yellow,
  orange, red, lightgrey, grey, blue, blueviolet}. An UNESCAPED literal dash
  in a segment splits the path into 4+ parts and the badge renders a
  silently wrong label/message pair.

Laws (badge = an image whose src host is img.shields.io):
  B1 wrapper_target_missing   SEVERE   ``[![alt](img)]()`` — door onto nothing.
  B2 wrapper_broken           SEVERE   dangling idiom: ``[![alt](img)`` with no
                                       ``](target)`` closer, or ``![..](img)](t)``
                                       closer without an opener.
  B3 static_segments          SEVERE   /badge/ payload whose dash-split yields
                                       != 3 segments after unescaping ``--``,
                                       ``__``, ``~-`` (unescaped literal dash).
  B4 color_invalid            SEVERE   clean 3-split whose COLOR is neither
                                       named nor 3/6-digit hex.
  B5 bare_badge_unlinked      ADVISORY shields image NOT wrapped in a link on
                                       a page that has any wrapped badge.
  B6 style_drift              ADVISORY within one file, badge URLs mix .svg vs
                                       extensionless, style= values, or
                                       https vs protocol-relative.
  B7 duplicate_label_drift    ADVISORY two badges in one file share a static
                                       LABEL but disagree on MESSAGE.
  B8 empty_alt                ADVISORY badge image with empty alt text.

Exit codes: 0 clean, 1 findings (SEVERE; ADVISORY only with
--advisory-as-error), 2 usage/IO error.
API: ``collect_findings(root)``, ``audit_doc(rel, text)``, ``strip_fences``,
``validate_static``, ``check_color``, ``render_md`` importable for pytest
pins (see test_md_badge_link_consistency_cli.py).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCHEMA_ID = "l3-portfolio/md-badge-link-consistency/v1"
REPO = Path(__file__).resolve().parent.parent

SEVERE_KINDS = ("B1", "B2", "B3", "B4")
ADVISORY_KINDS = ("B5", "B6", "B7", "B8")
LAW_KINDS = SEVERE_KINDS + ADVISORY_KINDS

LAW_LABELS = {
    "B1": "wrapper_target_missing",
    "B2": "wrapper_broken",
    "B3": "static_segments",
    "B4": "color_invalid",
    "B5": "bare_badge_unlinked",
    "B6": "style_drift",
    "B7": "duplicate_label_drift",
    "B8": "empty_alt",
}

NAMED_COLORS = {
    "brightgreen", "green", "yellowgreen", "yellow", "orange", "red",
    "lightgrey", "grey", "blue", "blueviolet",
}

_FENCE_RE = re.compile(r"^\s*(?P<fence>`{3,}|~{3,})")

# One markdown image opener: ![alt](src — src stops at whitespace or ')'.
_IMG_RE = re.compile(r"!\[(?P<alt>[^\[\]]*)\]\(\s*(?P<src>[^)\s]+)")
# The wrapper opener immediately before an image: '[' ending right at '!'
# (optional space tolerated, CommonMark-legal).
_WRAP_OPEN_RE = re.compile(r"\[\s*$")
# The wrapper closer immediately after the image's own ')': ](target)
_WRAP_CLOSE_RE = re.compile(r"^\]\(\s*(?P<tgt>[^)]*)\)")

# shields.io host, https/http or protocol-relative.
_HOST_RE = re.compile(r"^(?:https?:)?//img\.shields\.io/", re.I)
# Path component of a shields URL (stops at ?/#).
_PATH_RE = re.compile(r"^(?:https?:)?//img\.shields\.io(?P<path>[^?#]*)", re.I)
_STATIC_RE = re.compile(r"^/badge/(?P<rest>.*)$", re.I)

_ESC_DASH = "\x00D\x00"   # sentinel for '--'  (literal dash)
_ESC_UND = "\x00U\x00"    # sentinel for '__' / '~-' (literal underscore/space)


def strip_fences(text: str) -> str:
    """Blank fenced code block bodies (line count preserved, content empty).

    Same toggle law as check_md_link_rel.py: >=3 backticks or tildes at line
    start open/close a fence; fenced and fence-marker lines become empty.
    """
    out: List[str] = []
    fence_char: Optional[str] = None
    for line in text.split("\n"):
        m = _FENCE_RE.match(line)
        if fence_char is None:
            if m:
                fence_char = m.group("fence")[0]
            out.append("" if m else line)
            continue
        if m and m.group("fence")[0] == fence_char:
            fence_char = None
        out.append("")
    return "\n".join(out)


def _src_is_shields(src: str) -> bool:
    return bool(_HOST_RE.match(src or ""))


def _static_parts(src: str) -> Optional[str]:
    """The /badge/<rest> payload of a shields URL, or None if not static form."""
    m = _PATH_RE.match(src)
    if not m:
        return None
    sm = _STATIC_RE.match(m.group("path"))
    return sm.group("rest") if sm else None


def validate_static(rest: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """Split a static payload applying the escape law.

    Success: (label, message, color). Failure: ("B3", detail, None).
    """
    if not rest:
        return ("B3", "empty static payload", None)
    rest = re.sub(r"\.(svg|png|eps)$", "", rest, flags=re.I)
    work = rest.replace("--", _ESC_DASH).replace("__", _ESC_UND).replace("~-", _ESC_UND)
    segs = work.split("-")
    if len(segs) != 3:
        return ("B3", f"{len(segs)} segments after unescaping: {segs!r}", None)
    dec = lambda s: s.replace(_ESC_DASH, "-").replace(_ESC_UND, "_")  # noqa: E731
    return (dec(segs[0]), dec(segs[1]), dec(segs[2]))


def check_color(color: str) -> bool:
    """True iff COLOR is a documented named color or 3/6-digit hex (# optional)."""
    c = color.lower()
    if c in NAMED_COLORS:
        return True
    c = re.sub(r"^%23", "#", c)
    return bool(re.fullmatch(r"#?[0-9a-f]{3}(?:[0-9a-f]{3})?", c))


def _wrapper(line: str, img: re.Match) -> Tuple[bool, Optional[str], bool]:
    """Locate badge-wrapper parts around an image match on ``line``.

    Returns (opener, target, closer_missing):
      opener        — True iff '[' immediately precedes the '!';
      target        — the wrapper target text when a proper '](target)'
                      follows the image's own ')'; None otherwise;
      closer_missing — True when the idiom is started but not finished
                      (opener without closer) or finished without a start
                      (closer without opener).
    The image's closing paren is the first ')' after the src token; anything
    before it (title text) is skipped. Multi-line wrappers are out of scope
    (unused in this corpus; B2 catches the truncation they'd produce).
    """
    opener = bool(_WRAP_OPEN_RE.search(line[: img.start()]))
    after = line[img.end():]
    paren = after.find(")")
    closer_after = paren != -1 and after[paren + 1:].startswith("](")
    cm = None
    if closer_after:
        cm = _WRAP_CLOSE_RE.match(after[paren + 1:])
    if opener and cm is None:
        return (True, None, True)
    if opener:
        return (True, (cm.group("tgt").strip() if cm else None), False)
    if closer_after:
        return (False, None, True)  # stray '](target)' with no opener
    return (False, None, False)


class Badge:
    __slots__ = ("file", "line", "col", "alt", "src", "wrapped", "target",
                 "label", "message", "color", "style", "ext", "scheme")

    def __init__(self, file: str, line: int, col: int, alt: str, src: str,
                 wrapped: bool, target: Optional[str]):
        self.file, self.line, self.col = file, line, col
        self.alt, self.src, self.wrapped, self.target = alt, src, wrapped, target
        self.label = self.message = self.color = None
        self.style = None
        self.ext = ""
        low = src.lower()
        self.scheme = ("https" if low.startswith("https:") else
                       "http" if low.startswith("http:") else "protocol-relative")
        rest = _static_parts(src)
        if rest is not None:
            got = validate_static(rest)
            if got[0] != "B3":
                self.label, self.message, self.color = got
        q = re.search(r"[?&]style=([^&#]+)", src)
        if q:
            self.style = q.group(1)
        m = re.search(r"\.(svg|png|eps)(?:[?#]|$)", src, re.I)
        if m:
            self.ext = m.group(1).lower()


def audit_doc(rel: str, text: str) -> List[Dict]:
    """All findings for one markdown document (fences already stripped)."""
    findings: List[Dict] = []
    badges: List[Badge] = []

    def mk(kind: str, sev: str, line: int, col: int, detail: str) -> Dict:
        return {"file": rel, "line": line, "col": col, "kind": kind,
                "law": LAW_LABELS[kind], "severity": sev, "detail": detail}

    for lineno, line in enumerate(text.split("\n"), 1):
        for img in _IMG_RE.finditer(line):
            alt = img.group("alt")
            src = img.group("src")
            col = img.start() + 1
            opener, target, closer_missing = _wrapper(line, img)
            if not _src_is_shields(src):
                continue
            b = Badge(rel, lineno, col, alt, src, opener and not closer_missing, target)
            badges.append(b)
            # B1/B2 wrapper integrity
            if opener and closer_missing:
                findings.append(mk("B2", "SEVERE", lineno, col,
                                   "badge opened with '[' but no '](target)' closer"))
            elif opener and not (b.target or ""):
                findings.append(mk("B1", "SEVERE", lineno, col,
                                   "wrapper target empty: [![..](img)]()"))
            elif not opener and closer_missing:
                findings.append(mk("B2", "SEVERE", lineno, col,
                                   "'](target)' closer with no '[' opener before the image"))
            # B3/B4 static grammar
            rest = _static_parts(src)
            if rest is not None:
                got = validate_static(rest)
                if got[0] == "B3":
                    findings.append(mk("B3", "SEVERE", lineno, col,
                                       f"/badge/ payload invalid: {got[1]}"))
                elif got[2] is not None and not check_color(got[2]):
                    findings.append(mk("B4", "SEVERE", lineno, col,
                                       f"color segment {got[2]!r} is not hex or a named color"))
            # B8 empty alt
            if not alt.strip():
                findings.append(mk("B8", "ADVISORY", lineno, col,
                                   "badge image has empty alt text"))

    # B5 bare badge on a page that also has wrapped badges
    if any(b.wrapped for b in badges):
        for b in badges:
            if not b.wrapped:
                findings.append(mk("B5", "ADVISORY", b.line, b.col,
                                   "bare ![alt](shields) badge on a page whose other badges are linked"))

    # B6 style drift within file
    if badges:
        exts = {b.ext or "none" for b in badges}
        if len(exts) > 1:
            findings.append(mk("B6", "ADVISORY", badges[0].line, badges[0].col,
                               f"badge extensions mixed: {sorted(exts)}"))
        styles = {b.style or "default" for b in badges}
        if len(styles) > 1:
            findings.append(mk("B6", "ADVISORY", badges[0].line, badges[0].col,
                               f"badge style= values mixed: {sorted(styles)}"))
        schemes = {b.scheme for b in badges}
        if len(schemes) > 1:
            findings.append(mk("B6", "ADVISORY", badges[0].line, badges[0].col,
                               f"badge URL schemes mixed: {sorted(schemes)}"))

    # B7 duplicate label, disagreeing messages
    by_label: Dict[str, List[Badge]] = {}
    for b in badges:
        if b.label is not None:
            by_label.setdefault(b.label, []).append(b)
    for label, group in sorted(by_label.items()):
        msgs = {str(g.message) for g in group}
        if len(msgs) > 1:
            g = group[-1]
            findings.append(mk("B7", "ADVISORY", g.line, g.col,
                               f"badge label {label!r} declared with {len(msgs)} messages: {sorted(msgs)}"))
    return findings


SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".pytest_cache"}


def iter_md_files(root: Path) -> List[Path]:
    out: List[Path] = []
    for p in sorted(root.rglob("*.md")):
        if any(part in SKIP_DIRS for part in p.relative_to(root).parts):
            continue
        if p.is_file():
            out.append(p)
    return out


def collect_findings(root: Path) -> Tuple[List[Dict], Dict]:
    findings: List[Dict] = []
    files = iter_md_files(root)
    badge_count = 0
    for p in files:
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel = str(p.relative_to(root))
        findings.extend(audit_doc(rel, strip_fences(text)))
        badge_count += len(re.findall(r"(?:https?:)?//img\.shields\.io/", text))
    counts = {k: sum(1 for f in findings if f["kind"] == k) for k in LAW_KINDS}
    stats = {"schema": SCHEMA_ID, "files_scanned": len(files),
             "badge_images": badge_count, "findings": len(findings),
             "counts": counts,
             "severe": sum(counts[k] for k in SEVERE_KINDS),
             "advisory": sum(counts[k] for k in ADVISORY_KINDS)}
    findings.sort(key=lambda f: (f["file"], f["line"], f["col"], f["kind"]))
    return findings, stats


def render_md(stats: Dict, findings: List[Dict]) -> str:
    lines = [
        "# Markdown badge/link syntax consistency audit",
        "",
        f"Schema: `{stats['schema']}`",
        "",
        f"- files scanned: {stats['files_scanned']}",
        f"- badge images (img.shields.io): {stats['badge_images']}",
        f"- findings: {stats['findings']} "
        f"(SEVERE {stats['severe']}, ADVISORY {stats['advisory']})",
        "",
        "|kind|law|count|",
        "|---|---|---|",
    ]
    for k in LAW_KINDS:
        lines.append(f"|{k}|{LAW_LABELS[k]}|{stats['counts'][k]}|")
    lines.append("")
    if findings:
        lines += ["|file|line|kind|severity|detail|", "|---|---|---|---|---|"]
        for f in findings:
            d = f["detail"].replace("|", "\\|")
            lines.append(f"|{f['file']}|{f['line']}|{f['kind']}|{f['severity']}|{d}|")
    else:
        lines.append("No findings.")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=str(REPO), help="corpus root to scan")
    ap.add_argument("--md", default=str(REPO / "reports" / "md-badge-link-consistency.md"),
                    help="markdown report path")
    ap.add_argument("--json", dest="json_path",
                    default=str(REPO / "reports" / "md-badge-link-consistency.json"),
                    help="json report path")
    ap.add_argument("--advisory-as-error", action="store_true",
                    help="exit 1 on advisory findings too (default: SEVERE only)")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"error: --root {root} is not a directory", file=sys.stderr)
        return 2
    findings, stats = collect_findings(root)
    try:
        Path(args.md).write_text(render_md(stats, findings), encoding="utf-8")
        Path(args.json_path).write_text(
            json.dumps({"stats": stats, "findings": findings}, indent=1, sort_keys=True) + "\n",
            encoding="utf-8")
    except OSError as e:
        print(f"error: cannot write report: {e}", file=sys.stderr)
        return 2
    if not args.quiet:
        c = stats["counts"]
        tail = ", ".join(f"{k} x{c[k]}" for k in LAW_KINDS if c[k])
        print(f"badge-consistency: {stats['files_scanned']} files, "
              f"{stats['badge_images']} badge images, "
              f"{stats['severe']} SEVERE / {stats['advisory']} ADVISORY "
              f"({tail or 'clean'}) -> {args.md}")
    if stats["severe"]:
        return 1
    if args.advisory_as_error and stats["advisory"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
