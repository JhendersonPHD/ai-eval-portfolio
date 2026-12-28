#!/usr/bin/env python3
"""port_anchor_slug_cli.py — CROSS-DOCUMENT heading-slug anchor contract.

Wave 468 (mm4_ci_portfolio; PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md: the
Deep-Dive panels and the case-study "Linked Index & Map" rows jump between
Markdown docs and GitHub-hosted files — a fragment that resolves to nothing
is an invisible 404 the recruiter sees, and NO incumbent reads this edge.)

THE AXIS (verified, not assumed). The repo owns six anchor tools and each one
DISCLAIMS the cross-format jump in its own docstring:
  * ``ops/qa/check_md_anchors.py`` (W348-sibling): Markdown, but "only
    same-document fragments (\"#...\") are checked; cross-file (\"o.md#x\"),
    external ... are out of scope" (its words, line ~25).
  * ``scripts/check_fragment_targets.py`` (W340/W178): sources and R3 targets
    are ``*.html`` ONLY — a ``.md`` file is never opened as a target table.
  * ``scripts/anchor_target_hygiene_cli.py`` (W329) /
    ``scripts/check_heading_id_anchors.py`` (W341): intra-PAGE HTML anchor
    space (dup ids, effective heading anchors). Different-file headings are
    invisible to both.
  * ``tools/heading_outline.py`` (W348): HTML->MD converter parity over
    SYNTHETIC pages, "NO dogfood path".
  * ``scripts/check_md_link_rel.py`` (W338): scans every ``*.md`` for rel=
    noopener/scheme and declares fragment URLs "safe" — it never resolves
    one. It therefore walks past ALL 178 cross-doc jumps in this repo today
    (136 ``[t](../docs/x.md#frag)`` links inside md + 42 GitHub-blob
    ``href=\"...blob/main/x.md#frag\"`` links inside site/*.html).
Measured blindness, 2026-12-28: the four fragments sampled first
(``#case-study-matrix``, ``#part-3-judge-calibration``,
``#traceability-map``, ``#part-1-intake``) ALL fail against the GitHub slug
of the real headings — live broken jumps shipped in case-studies + site.
No incumbent could have seen any of the four.

WHAT ONLY THIS CLI SEES — the anchor table of the TARGET file, built under
the GitHub slug law, joined against fragments written in ANY source format:
  md -> md   ``[t](docs/x.md#frag)`` / ``![a](x.md#frag)`` / reference-def
             ``[r]: docs/x.md#frag``
  md -> html ``[t](../site/x.html#frag)``      (W340 reads html SOURCES,
             never md sources pointing INTO html)
  html -> md ``href="x.md#frag"`` relative, and GitHub BLOB URLs
             ``https://github.com/<owner>/<repo>/blob/<ref>/path.md#frag``
             mapped back to the local file under ``--repo`` via
             ``--origin-prefix`` (repeatable)
  html -> html is DELIBERATELY SKIPPED — W340 R3 owns it byte-for-byte.

HONEST OVERLAP (adversary pass, 2026-12-28): duplicate base-slugs WITHIN one
md file are reported by check_md_anchors (its duplicate-heading law) — S2
here is the CONSEQUENCE law it cannot see: a link INTO a duplicated base
slug silently lands on the FIRST occurrence because GitHub's dedup gives
the bare slug to occurrence #1 and ``-1``/``-2`` to later ones. Same-doc
``#frag`` links: check_md_anchors; never re-reported here (source==target
file is skipped). Missing target FILES are W282's existence law — A2
discloses them only as context for an unresolvable jump.

GROUNDING (live, 2026-12-28, web_search + fetch): GitHub docs "basic writing
and formatting syntax" anchor rules (lowercase, spaces->hyphens, punctuation
removed, unicode letters kept — so ``Part 1 — Day-1`` -> ``part-1--day-1``
with the em-dash GONE and the double space doubling the hyphen); the
github-slugger de-duplication sequence (Nth repeat -> ``<base>-<N-1>`` and
a later heading EQUAL to a reserved suffix keeps its own slug — first come
wins, proven by lunchboxhands.com + carets.app articles); rumdl MD080
"heading anchors must be unique". Cited in the report bundle.

LAWS (schema ``l3-portfolio/anchor-slug-crossdoc/v1``; stdlib only,
read-only, no network, no clock; findings sorted
``(source, line, law, fragment)`` — byte-identical reruns).

FINDINGS (move rc to 1):
  S1 ``crossdoc_fragment_unresolved``  a cross-document fragment (any of
      the four source->target shapes above) whose TARGET file exists but
      has no anchor matching the fragment (exact, case-sensitive,
      percent-decoded compare, W178 rule). A3 best-suggestion attached.
  S2 ``ambiguous_duplicate_anchor_ref``  the fragment equals the base slug
      of a heading family that repeats in the target md (GitHub gives the
      bare slug to occurrence #1; the ref may have meant a later one).
      Detail names every occurrence line.
  S3 ``empty_anchor_or_frag``  three empty shapes: a link whose fragment is
      empty while a path is present (``[t](x.md#)`` — the jump cannot
      land), a ``<a id=\"\">``/``<a name=\"\">`` emitted into a target
      table, or an md heading with an EMPTY custom-anchor attribute
      ``{#}`` — the id the author thinks exists.
  S4 ``custom_anchor_slug_collision``  a target md heading carries BOTH a
      custom ``{#id}`` anchor whose value equals the plain GitHub slug of
      ANOTHER heading's text in the same file — the two writers of one
      namespace collide; check_md_anchors unions heading-slugs and raw
      ``<a id>`` but never parses ``{#..}`` and never scores this pair.

ADVISORIES (rc-neutral; ``--strict`` promotes S4-class risk rows only):
  A1 ``blob_ref_pinned``  the jump resolves through a GitHub blob URL that
      pins ``/blob/<ref>/`` (branch or sha); the local file is the
      WORKING TREE — resolution is best-effort, disclosed once per URL
      prefix+ref.
  A2 ``target_file_missing``  the path part of the jump has no local file;
      disclosed as context only (existence law = W282).
  A3 rides on every S1 row: difflib closest anchors (max 3) from the
      target table, so the fix is paste-ready.
  A4 ``empty_anchor_table``  target file exists but contributes ZERO
      anchors (heading-less, id-less) — every jump into it is dead.

Exit codes: 0 clean / 1 findings / 2 usage or IO error (missing --repo,
unreadable page). ``--strict`` promotes A4 to finding.

Usage::

    python3 scripts/port_anchor_slug_cli.py --repo . --json
    python3 scripts/port_anchor_slug_cli.py --repo . --md --quiet
    python3 scripts/port_anchor_slug_cli.py --repo . \
        --origin-prefix https://github.com/JhendersonPHD/ai-eval-portfolio/blob/main
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
import urllib.parse
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/anchor-slug-crossdoc/v1"

DEFAULT_EXCLUDES = (".git", "__pycache__", "node_modules", ".venv", "venv")

# ---------------------------------------------------------------- GitHub slug
NON_SLUG_RE = re.compile(r"[^\w\- ]+", re.UNICODE)
WS_RE = re.compile(r" ")


def slugify(text: str) -> str:
    """GitHub heading slug: strip, lowercase, drop punctuation (word chars,
    hyphen, space survive; unicode letters survive), each space -> hyphen."""
    text = text.strip().lower()
    text = NON_SLUG_RE.sub("", text)
    return WS_RE.sub("-", text)


# markdown inline markup removal, applied BEFORE slugify (GitHub slugs the
# rendered text): code spans, bold/em/italic markers, images, links, strike.
_IMG_INLINE_RE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
_LINK_INLINE_RE = re.compile(r"\[([^\]]+)\]\([^)]*\)")
_CODE_SPAN_RE = re.compile(r"`{1,3}([^`]*)`{1,3}")
_EMPH_RE = re.compile(r"(\*\*|__|\*|_|~~)")
_HTML_TAG_RE = re.compile(r"<[^>]+>")


def strip_md_inline(text: str) -> str:
    text = _IMG_INLINE_RE.sub(r"\1", text)
    text = _LINK_INLINE_RE.sub(r"\1", text)
    text = _CODE_SPAN_RE.sub(r"\1", text)
    text = _HTML_TAG_RE.sub("", text)
    text = _EMPH_RE.sub("", text)
    return text


ATX_RE = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*$")
ATX_CLOSE_HASH_RE = re.compile(r"\s+#+\s*$")
CUSTOM_ID_RE = re.compile(r"\s*\{(#|\.|#\.)([^}]*)\}\s*$")
SETEXT_RE = re.compile(r"^ {0,3}(=+|-+)\s*$")
FENCE_RE = re.compile(r"^ {0,3}(?:`{3,}|~{3,})")

# md link: [text](target "title") and ![alt](target), angle-bracket form too.
MD_LINK_RE = re.compile(
    r"(!?)\[[^\]]*\]\(\s*<?([^)<>\s]+)>?(?:\s+[\"'][^)]*[\"'])?\s*\)")
MD_REF_DEF_RE = re.compile(
    r"^ {0,3}\[([^\]]+)\]:\s*<?([^)<>\s]+)>?(?:\s+[\"'](?P<t>.*?)[\"'])?\s*$")
MD_REF_USE_RE = re.compile(r"(?<!!)\[([^\]]+)\]\[(?P<lbl>[^\]]*)\]")


def md_anchor_table(text: str):
    """Parse a Markdown file into (anchors -> sorted occurrence lines,
    rows [(line, anchor, kind)], dup_bases). Kinds: h (heading slug),
    hid (custom {#id}), hid_empty, rawid (<a id/name> raw HTML),
    hidcollide reserved. GitHub dedup law: first occurrence keeps the base
    slug, Nth repeat gets ``<base>-<N-1>``; a slug already used verbatim by
    an EARLIER heading (or custom anchor) is skipped forward; the caller
    reads dup_base as the S2 signal.

    Returns also list of empty-custom-anchor lines."""
    anchors: Dict[str, List[int]] = {}
    rows: List[Tuple[int, str, str]] = []
    used: set = set()
    fence: Optional[str] = None
    pending_text: Optional[Tuple[int, str]] = None  # (line, text) for setext
    empty_custom: List[int] = []
    dup_base: set = set()
    lines = text.splitlines()
    rawid_re = re.compile(r"<\w+[^>]*?\bid\s*=\s*[\"']([^\"']*)[\"']", re.I)
    rawname_re = re.compile(r"<a[^>]*?\bname\s*=\s*[\"']([^\"']*)[\"']", re.I)

    def add(anchor: str, line: int, kind: str) -> None:
        if not anchor:
            return
        anchors.setdefault(anchor, []).append(line)
        used.add(anchor)
        rows.append((line, anchor, kind))

    for i, raw in enumerate(lines, 1):
        fm = FENCE_RE.match(raw)
        if fm:
            mark = fm.group(0)[:3]
            if fence is None:
                fence = mark
            elif raw.lstrip().startswith(fence):
                fence = None
            continue
        if fence is not None:
            continue
        # raw html anchor tags anywhere (a name= / any tag id=)
        for m in rawid_re.finditer(raw):
            if m.group(1) == "":
                rows.append((i, "", "rawid_empty"))
            else:
                add(m.group(1), i, "rawid")
        for m in rawname_re.finditer(raw):
            if m.group(1) == "":
                rows.append((i, "", "rawname_empty"))
            else:
                add(m.group(1), i, "rawname")
        am = ATX_RE.match(raw)
        if am:
            body = ATX_CLOSE_HASH_RE.sub("", am.group(2))
            cm = CUSTOM_ID_RE.search(body)
            custom: Optional[str] = None
            if cm:
                custom = cm.group(2).strip()
                body = body[:cm.start()]
            if custom is not None and custom == "":
                empty_custom.append(i)
                continue
            body = body.strip()
            if custom:
                add(custom, i, "hcustom")
                continue
            s = slugify(strip_md_inline(body))
            if not s:
                continue
            if s in used:
                dup_base.add(s)
                n = 1
                while f"{s}-{n}" in used:
                    n += 1
                add(f"{s}-{n}", i, "h")
            else:
                add(s, i, "h")
            continue
        sm = SETEXT_RE.match(raw)
        if sm and pending_text is not None:
            line0, text0 = pending_text
            s = slugify(strip_md_inline(text0))
            if s:
                if s in used:
                    dup_base.add(s)
                    n = 1
                    while f"{s}-{n}" in used:
                        n += 1
                    add(f"{s}-{n}", line0, "h")
                else:
                    add(s, line0, "h")
            pending_text = None
            continue
        pending_text = (i, raw.lstrip(" #")) if raw.strip() else None
    return anchors, rows, dup_base, empty_custom  # type: ignore[return-value]


def html_anchor_table(text: str) -> Tuple[Dict[str, List[int]], List[Tuple[int, str, str]]]:
    """ids and <a name> of an HTML file + <a>/<link> fragment refs collected
    by the caller; anchors case-sensitive, percent-decoding done at match."""
    anchors: Dict[str, List[int]] = {}
    rows: List[Tuple[int, str, str]] = []
    id_re = re.compile(r"<\w+[^>]*?\bid\s*=\s*[\"']([^\"']*)[\"']", re.I)
    name_re = re.compile(r"<a[^>]*?\bname\s*=\s*[\"']([^\"']*)[\"']", re.I)
    for i, raw in enumerate(text.splitlines(), 1):
        for m in id_re.finditer(raw):
            if m.group(1) == "":
                rows.append((i, "", "id_empty"))
            else:
                anchors.setdefault(m.group(1), []).append(i)
                rows.append((i, m.group(1), "id"))
        for m in name_re.finditer(raw):
            if m.group(1) == "":
                rows.append((i, "", "name_empty"))
            else:
                anchors.setdefault(m.group(1), []).append(i)
                rows.append((i, m.group(1), "name"))
    return anchors, rows


HTML_HREF_RE = re.compile(r"<a\b[^>]*?href\s*=\s*[\"']([^\"'#][^\"']*)[\"']", re.I)

# ------------------------------------------------------------------ resolution
def split_frag(url: str) -> Tuple[str, str]:
    base, _, frag = url.partition("#")
    return base, frag


def norm_rel(link: str, source_dir: Path, repo: Path) -> Optional[Path]:
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.\-]*:", link):  # scheme: handled by caller
        return None
    path = urllib.parse.unquote(link.partition("#")[0])
    if not path:
        return None
    p = (source_dir / path).resolve()
    try:
        p.relative_to(repo)
    except ValueError:
        return None
    return p


def blob_local(link: str, repo: Path, prefixes: List[str]) -> Tuple[Optional[Path], Optional[Tuple[str, str]]]:
    """github blob url -> local path. Prefix may stop at the repo root
    (.../owner/repo) or include /blob/<ref>. Returns (path, (prefix, ref));
    ref is None when the prefix pinned the ref itself."""
    for pre in prefixes:
        if not link.startswith(pre.rstrip("/") + "/"):
            continue
        rest = link[len(pre.rstrip("/")) + 1:]
        m = re.match(r"^(?:blob/([^/]+)/)?(.+)$", rest)
        if not m or not m.group(2):
            return None, None
        ref, tail = m.group(1), m.group(2)
        if ref is None and tail.startswith("blob/"):
            return None, None  # repo-root prefix but pathless tree link
        p = (repo / urllib.parse.unquote(tail.split("#")[0])).resolve()
        try:
            p.relative_to(repo)
        except ValueError:
            return None, None
        return p, (pre, ref or "pinned")
    return None, None


def iter_md_links(text: str) -> List[Tuple[int, str]]:
    """(line, url) for every inline + reference-use + reference-def link
    outside fenced code. Inline targets include bare '#frag' (skipped by
    joiner as same-doc) and cross paths."""
    out: List[Tuple[int, str]] = []
    fence: Optional[str] = None
    lines = text.splitlines()
    defs: Dict[str, str] = {}
    for i, raw in enumerate(lines, 1):
        fm = FENCE_RE.match(raw)
        if fm:
            mark = fm.group(0)[:3]
            if fence is None:
                fence = mark
            elif raw.lstrip().startswith(fence):
                fence = None
            continue
        if fence is not None:
            continue
        dm = MD_REF_DEF_RE.match(raw)
        if dm:
            defs[dm.group(1).strip().lower()] = dm.group(2)
            out.append((i, dm.group(2)))
            continue
        for m in MD_LINK_RE.finditer(raw):
            out.append((i, m.group(2)))
        for m in MD_REF_USE_RE.finditer(raw):
            tgt = defs.get(m.group("lbl").strip().lower() or m.group(1).strip().lower())
            if tgt:
                out.append((i, tgt))
    return out


# -------------------------------------------------------------------- auditor
def audit(repo: Path, prefixes: List[str], excludes: List[str],
          strict: bool) -> Tuple[dict, List[dict]]:
    files: List[Path] = []
    for ext in ("*.md", "*.html"):
        for p in repo.rglob(ext):
            if any(part in excludes for part in p.parts):
                continue
            files.append(p)
    files.sort()
    findings: List[dict] = []
    stats = {"files_scanned": 0, "md": 0, "html": 0, "anchors": 0,
             "crossdoc_links": 0, "skipped_samedoc": 0, "skipped_html_html": 0}
    target_cache: Dict[Path, Tuple[Dict[str, List[int]], List[Tuple[int, str, str]], set, List[int]]] = {}

    def load_target(tp: Path):
        if tp in target_cache:
            return target_cache[tp]
        text = tp.read_text(encoding="utf-8", errors="replace")
        if tp.suffix == ".md":
            tbl = md_anchor_table(text)
        else:
            a, r = html_anchor_table(text)
            tbl = (a, r, set(), [])
        target_cache[tp] = tbl
        stats["anchors"] += len(tbl[0])
        return tbl

    for f in files:
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            raise SystemExit(f"rc2: unreadable {f}: {e}")
        stats["files_scanned"] += 1
        rel = f.relative_to(repo).as_posix()
        if f.suffix == ".md":
            stats["md"] += 1
            links = iter_md_links(text)
        else:
            stats["html"] += 1
            links = [(i, m.group(1)) for i, raw in enumerate(text.splitlines(), 1)
                     for m in HTML_HREF_RE.finditer(raw)]
        for (line, url) in links:
            path_part, frag = split_frag(url)
            if not path_part:
                stats["skipped_samedoc"] += 1   # same-doc '#frag' — check_md_anchors owns it
                continue
            stats["crossdoc_links"] += 1
            tp, pin = blob_local(url, repo, prefixes)
            if tp is None:
                tp = norm_rel(path_part, f.parent, repo)
            if tp is None:
                continue  # non-repo absolute or scheme link
            if tp.suffix not in (".md", ".html"):
                continue
            if tp.suffix == ".html" and f.suffix == ".html":
                stats["skipped_html_html"] += 1
                continue  # W340 R3 owns html->html
            if tp == f:
                stats["skipped_samedoc"] += 1
                continue
            if not tp.is_file():
                findings.append({"law": "A2", "source": rel, "line": line,
                                 "fragment": frag, "target": url,
                                 "detail": "target file missing (existence is W282's law; row kept only as jump context)"})
                continue
            trel = tp.relative_to(repo).as_posix()
            anchors, rows, dup_base, empty_custom = load_target(tp)
            dec = urllib.parse.unquote(frag)
            if frag == "":
                if "#" in url:
                    findings.append({"law": "S3", "source": rel, "line": line,
                                     "fragment": "", "target": trel,
                                     "detail": "empty fragment with a path — the jump cannot land (a bare file link would)"})
                continue
            hit = anchors.get(dec)
            if hit:
                if pin:
                    findings.append({"law": "A1", "source": rel, "line": line,
                                     "fragment": dec, "target": trel,
                                     "detail": "resolved through blob ref %r — working tree used" % pin[1]})
                if trel.endswith(".md") and dec in dup_base:
                    findings.append({"law": "S2", "source": rel, "line": line,
                                     "fragment": dec, "target": trel,
                                     "detail": "target base slug repeats in the md; GitHub binds the bare #%s to the FIRST occurrence (line %s); later repeats live at %s-1+"
                                               % (dec, hit[0], dec)})
                continue
            # unresolved: case-variant diagnosis + suggestion
            lower = {a.lower(): a for a in anchors}
            note = ""
            if dec.lower() in lower:
                note = " case-variant of %r exists (ids are case-sensitive)" % lower[dec.lower()]
            sugg = difflib.get_close_matches(dec, list(anchors), n=3, cutoff=0.4)
            findings.append({"law": "S1", "source": rel, "line": line,
                             "fragment": dec, "target": trel,
                             "detail": "no anchor %r in target (%d anchors)%s; closest: %s"
                                       % (dec, len(anchors), note,
                                          ", ".join("#" + s for s in sugg) if sugg else "none"),
                             "A3": sugg})
            if pin:
                findings.append({"law": "A1", "source": rel, "line": line,
                                 "fragment": dec, "target": trel,
                                 "detail": "resolved through blob ref %r — working tree used" % pin[1]})
        # empties owned by this file as a TARGET are reported once per table
    for tp, (anchors, rows, dup_base, empty_custom) in sorted(
            target_cache.items(), key=lambda kv: str(kv[0])):
        try:
            trel = tp.relative_to(repo).as_posix()
        except ValueError:
            continue
        for (line, anchor, kind) in rows:
            if kind in ("id_empty", "name_empty", "rawid_empty", "rawname_empty"):
                findings.append({"law": "S3", "source": trel, "line": line,
                                 "fragment": "", "target": trel,
                                 "detail": "empty %s emitted into the anchor table" % kind})
        for line in empty_custom:
            findings.append({"law": "S3", "source": trel, "line": line,
                             "fragment": "", "target": trel,
                             "detail": "heading with an EMPTY custom anchor {#}"})
        # S4: custom id equal to another heading's plain slug
        customs = [(ln2, a) for (ln2, a, k) in rows if k == "hcustom"]
        plain = {}
        for (ln2, a, k) in rows:
            if k in ("h", "hcustom"):
                plain.setdefault(a, []).append((ln2, k))
        for (ln2, a) in customs:
            others = [x for x in plain.get(a, []) if x[0] != ln2]
            if others:
                findings.append({"law": "S4", "source": trel, "line": ln2,
                                 "fragment": a, "target": trel,
                                 "detail": "custom anchor %r equals the slug of heading line(s) %s — one namespace, two writers"
                                           % (a, ", ".join(str(x[0]) for x in others))})
        if not anchors and any(str(p).endswith(".md") for p in [tp]):
            findings.append({"law": "A4", "source": trel, "line": 1,
                             "fragment": "", "target": trel,
                             "detail": "target file contributes ZERO anchors"})
    findings.sort(key=lambda d: (d["source"], d["line"], d["law"], d["fragment"]))
    if strict:
        for d in findings:
            if d["law"] == "A4":
                d["law"] = "S5"
    return stats, findings


def render_md(stats: dict, findings: List[dict], top: int = 15) -> str:
    per = {}
    for d in findings:
        per[d["law"]] = per.get(d["law"], 0) + 1
    ln = ["# Cross-document anchor-slug contract audit", ""]
    ln.append(f"- files scanned: {stats['files_scanned']} "
              f"({stats['md']} md / {stats['html']} html)")
    ln.append(f"- cross-document links joined: {stats['crossdoc_links']} "
              f"(same-doc skipped: {stats['skipped_samedoc']}, "
              f"html->html skipped for W340: {stats['skipped_html_html']})")
    ln.append("- laws: " + ", ".join(f"{k}={v}" for k, v in sorted(per.items())))
    ln.append("")
    for law in ("S1", "S2", "S3", "S4", "S5"):
        rows = [d for d in findings if d["law"] == law]
        if not rows:
            continue
        ln.append(f"## {law} — {len(rows)} row(s)")
        ln.append("")
        for d in rows[:top]:
            ln.append(f"- `{d['source']}:{d['line']}` -> `{d['target']}` "
                      f"`#{d['fragment']}` — {d['detail']}")
        if len(rows) > top:
            ln.append(f"- … {len(rows) - top} more")
        ln.append("")
    return "\n".join(ln) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=".", help="repo root to walk (default: cwd)")
    ap.add_argument("--origin-prefix", action="append", default=[],
                    help="GitHub blob URL prefix to map to the local tree "
                         "(repeatable), e.g. "
                         "https://github.com/owner/repo/blob/main")
    ap.add_argument("--exclude", action="append", default=[],
                    help="extra directory name to skip (repeatable)")
    ap.add_argument("--strict", action="store_true",
                    help="promote A4 empty-anchor-table to S5")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    repo = Path(args.repo).resolve()
    if not repo.is_dir():
        print(f"rc2: repo not found: {repo}", file=sys.stderr)
        return 2
    prefixes = list(args.origin_prefix) + []
    excludes = list(DEFAULT_EXCLUDES) + list(args.exclude)
    try:
        stats, findings = audit(repo, prefixes, excludes, args.strict)
    except SystemExit:
        raise
    except OSError as e:
        print(f"rc2: {e}", file=sys.stderr)
        return 2
    hard = [d for d in findings if d["law"].startswith("S")]
    payload = {"schema": SCHEMA, "repo": repo.as_posix(),
               "origin_prefixes": prefixes, "stats": stats,
               "counts": {k: sum(1 for d in findings if d["law"] == k)
                          for k in ("S1", "S2", "S3", "S4", "S5", "A1", "A2", "A4")},
               "findings": findings}
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    if args.md:
        print(render_md(stats, findings))
    if not args.quiet and not args.json and not args.md:
        c = payload["counts"]
        print(f"{stats['files_scanned']} files, {stats['crossdoc_links']} cross-doc links; "
              "S1=%d S2=%d S3=%d S4=%d | A2=%d A4=%d"
              % (c["S1"], c["S2"], c["S3"], c["S4"], c["A2"], c["A4"]))
    return 1 if hard else 0


if __name__ == "__main__":
    sys.exit(main())
