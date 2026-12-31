#!/usr/bin/env python3
"""Wave 282 (2026-12-21) — internal link verifier for ai-eval-portfolio/site.

Validates every ``href``, ``src`` and ``poster`` path across every HTML
page under the site root (default: ``<repo>/site``, ``site/**/*.html``):

  * relative paths resolve against the page's own directory;
  * paths starting with ``/`` resolve against the SITE root (the
    directory ``server.py`` serves), so ``/media/x.png`` is checked as
    ``<site>/media/x.png``;
  * ``#fragment`` / ``?query`` suffixes are stripped before resolution;
  * non-file URIs are skipped by class: empty, bare ``#fragment``,
    ``data:``, ``mailto:``, ``tel:``, ``javascript:``, ``http(s)://``,
    protocol-relative ``//``.

Attribute matching uses a ``(?<![\\w-])`` boundary so ``data-intro-src``
and ``xhref`` do NOT register as ``src``/``href`` (wave-100's adversary
lesson: a narrow regex silently under-collects). ``data-intro-src`` media
refs stay pinned by the wave-100 root link-integrity file — this
verifier owns href/src/poster only.

Exit codes: ``0`` = clean, ``2`` = broken refs found, ``1`` = usage/IO
error. Identical contract to ``scripts/check_seo_meta.py`` (wave 253).

Offline and deterministic: stdlib only, no network, no browser.
Findings are sorted by (relpath, attr, value) so repeated runs produce
byte-identical output. Pure functions (``classify``, ``extract_refs``,
``resolve``, ``check_site``) are importable for pytest pins (see
``test_wave282_check_internal_links_pins.py``).

Wave 400 (2026-12-23) extension: attribute coverage grows to
``cite``/``srcset``/``action`` (srcset comma-split per candidate URL),
and ``--extra-root`` scans additional HTML roots (e.g. ``runs``) whose
file refs resolve against the page dir OR the repo root — generated
artifact pages genuinely mix bases. The site-root policy is unchanged
(page dir, or site root for ``/``-prefixed refs).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parent.parent
DEFAULT_SITE = REPO / "site"

# (?<![\w-]) boundary: "data-intro-src" / "xhref" must NOT match.
_REF_RE = re.compile(
    r"""(?<![\w-])(href|src|poster|cite|srcset|action)\s*=\s*(?:"([^"]*)"|'([^']*)')""",
    re.I,
)

# value -> skip class label; order matters (scheme checks first).
_SKIP_PREFIXES: Tuple[Tuple[str, str], ...] = (
    ("data:", "data"),
    ("mailto:", "mailto"),
    ("tel:", "tel"),
    ("javascript:", "javascript"),
    ("http:", "http"),
    ("https:", "https"),
    ("//", "protocol-relative"),
)


def classify(value: str) -> str:
    """Return the skip-class label for a raw attribute value, or ``"file"``
    when the value names a local path that must exist on disk."""
    v = value.strip()
    if not v:
        return "empty"
    low = v.lower()
    if low.startswith("#"):
        return "fragment"
    for prefix, label in _SKIP_PREFIXES:
        if low.startswith(prefix):
            return "skip:" + label
    # W222: inline-script string concatenations ("' + tool.study + '") are JS
    # expressions, not markup — they cannot be resolved statically and were
    # reported as broken links on oss-tools-hub.html. Browser DOM is ground
    # truth for those (tools/…playwright audits).
    if "'" in v and "+" in v:
        return "skip:js-expression"
    return "file"


def extract_refs(page: Path, text: str) -> List[Tuple[str, str, str, str]]:
    """All (page_relpath_hint, attr, value, class) refs in ``text``.

    The page argument is carried through for reporting; callers pass
    ``page.relative_to(REPO).as_posix()`` when they want repo-relative
    keys — this function stays IO-free.

    Wave 400: ``srcset`` values are comma-separated candidate lists
    (``"url 1x, url 2x"``); each candidate's URL token (first
    whitespace-delimited word — descriptors are not paths) becomes its
    own ref, keeping ``resolve`` a pure single-path function.
    """
    page_key = page if isinstance(page, str) else str(page)
    out: List[Tuple[str, str, str, str]] = []
    for m in _REF_RE.finditer(text):
        attr = m.group(1).lower()
        value = m.group(2) if m.group(2) is not None else (m.group(3) or "")
        if attr == "srcset":
            for cand in value.split(","):
                stripped = cand.strip()
                if not stripped:
                    continue
                url = stripped.split()[0]
                out.append((page_key, attr, url, classify(url)))
            continue
        out.append((page_key, attr, value, classify(value)))
    return out


def resolve(page: Path, site: Path, value: str) -> Path:
    """Resolve a file-class ref value against the page dir or the site
    root (leading ``/``), stripping ``#fragment`` and ``?query``."""
    v = value.strip()
    for sep in ("#", "?"):
        v = v.split(sep, 1)[0]
    if v.startswith("/"):
        return (site / v.lstrip("/")).resolve()
    return (page.parent / v).resolve()

_MD_REF_RE = re.compile(r"(!?)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_FENCE_RE = re.compile(r"```.*?```", re.S)
_ID_RE = re.compile(r"""(?<![\w-])(?:id|name)\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.I)
_HEADING_RE = re.compile(r"^#{1,6}\s+(.+?)\s*$", re.M)


def _strip_md_code_fences(text: str) -> str:
    """Drop fenced code blocks so example links inside them are not refs."""
    return _FENCE_RE.sub("", text)


def extract_md_refs(page: Path, text: str) -> List[Tuple[str, str, str, str]]:
    """Inline Markdown links/images as (page_key, attr, value, class).

    ``attr`` is ``md-image`` for ``![...](...)`` and ``md-link``
    otherwise. Reference-style links (``[text][id]``) are not parsed —
    they are rare in this repo and a missed ref beats a guessed one.
    """
    page_key = page if isinstance(page, str) else str(page)
    out: List[Tuple[str, str, str, str]] = []
    for m in _MD_REF_RE.finditer(_strip_md_code_fences(text)):
        out.append((page_key, "md-image" if m.group(1) else "md-link",
                    m.group(2), classify(m.group(2))))
    return out


def html_anchor_ids(text: str) -> set:
    """All ``id=`` / ``name=`` anchor targets in an HTML document."""
    return {(m.group(1) or m.group(2) or "") for m in _ID_RE.finditer(text)}


def md_heading_slugs(text: str) -> set:
    """GitHub-style slugs for ATX headings (lowercase, punctuation
    dropped, spaces -> hyphens). Duplicate headings get ``-1``,
    ``-2`` suffixes, as GitHub does."""
    slugs, seen = set(), {}
    for m in _HEADING_RE.finditer(_strip_md_code_fences(text)):
        slug = re.sub(r"[^\w\s-]", "", m.group(1).strip().lower())
        slug = re.sub(r"\s+", "-", slug).strip("-")
        if slug in seen:
            seen[slug] += 1
            slug = f"{slug}-{seen[slug]}"
        else:
            seen[slug] = 0
        slugs.add(slug)
    # Docs also carry explicit <a id="..."></a> anchors (e.g.
    # part-1-intake in onsite-enterprise-ai-eval-practice.md) that
    # heading slugs do not produce; they are valid fragment targets.
    slugs |= html_anchor_ids(text)
    return slugs


def _anchor_targets(path: Path, cache: Dict[str, set]) -> set:
    """Anchor set for an existing .html/.md target, cached by path."""
    key = str(path)
    if key not in cache:
        text = path.read_text(encoding="utf-8", errors="replace")
        cache[key] = (html_anchor_ids(text) if path.suffix.lower() == ".html"
                      else md_heading_slugs(text))
    return cache[key]

def _scan_pages(pages: List[Path], roots: Tuple[Path, ...],
                key_from, repo_relative: bool = False,
                extract_fn=extract_refs, anchors: bool = False
                ) -> Tuple[int, int, Dict[str, int],
                           List[Tuple[str, str, str, str]]]:
    """Shared scan loop: returns (refs_total, checked, skips, broken).

    A file-class ref is broken only when it fails EVERY candidate:
    the page's own directory always participates, plus each root in
    ``roots`` (a root also maps ``/``-prefixed refs). The site call
    passes one root (the site) — identical to the wave-282 policy.
    With ``repo_relative`` the extra-root call ALSO tries each root
    against RELATIVE values: generated artifact pages mix bases
    (``runs/...`` / ``case-studies/...`` written repo-root-style), so
    repo-root resolution participates there too (wave 400).
    """
    refs_total = 0
    checked = 0
    skips: Dict[str, int] = {}
    broken: List[Tuple[str, str, str, str]] = []
    anchor_cache: Dict[str, set] = {}
    for page in pages:
        rel = key_from(page)
        page_text = page.read_text(encoding="utf-8", errors="replace")
        refs = extract_fn(rel, page_text)
        refs_total += len(refs)
        for _rel, attr, value, klass in refs:
            if klass == "fragment" and anchors:
                frag = value.strip().lstrip("#").split("?", 1)[0]
                if frag and frag not in _anchor_targets(page, anchor_cache):
                    broken.append((rel, attr, value, rel + value))
                continue
            if klass != "file":
                skips[klass] = skips.get(klass, 0) + 1
                continue
            checked += 1
            cands = [resolve(page, r, value) for r in roots]
            if repo_relative:
                # Artifact pages mix bases: a RELATIVE value written
                # against the repo root ("runs/x/y.html",
                # "case-studies/z.md") must also be tried there.
                stripped = value.strip()
                for s in ("#", "?"):
                    stripped = stripped.split(s, 1)[0]
                for r in roots:
                    cands.append((r / stripped.lstrip("/")).resolve())
            if not any(c.exists() for c in cands):
                target = cands[0]
                try:
                    tkey = target.relative_to(REPO).as_posix()
                except ValueError:
                    tkey = str(target)
                broken.append((rel, attr, value, tkey))
                continue
            if anchors and "#" in value:
                frag = value.split("#", 1)[1].split("?", 1)[0]
                if frag:
                    hit = next((c for c in cands
                                if c.exists() and c.suffix.lower() in (".html", ".md")), None)
                    if hit is not None and frag not in _anchor_targets(hit, anchor_cache):
                        try:
                            tkey = hit.relative_to(REPO).as_posix()
                        except ValueError:
                            tkey = str(hit)
                        broken.append((rel, attr, value, tkey + "#" + frag))
    return refs_total, checked, skips, broken


def check_markdown(root: Path, repo: Optional[Path] = None) -> Dict[str, Any]:
    """Walk ``root/**/*.md`` and check inline links/images.

    Refs resolve against the Markdown file's own directory first,
    then the repo root (docs link ``../site/...`` and
    ``../case-studies/...`` page-dir style). ``#fragment`` targets
    are validated against heading slugs (Markdown) or ``id=``
    anchors (HTML targets). Same result shape as ``check_site``;
    keys are repo-relative.
    """
    base = repo if repo is not None else REPO

    def _key(page: Path) -> str:
        try:
            return page.relative_to(base).as_posix()
        except ValueError:
            return page.as_posix()

    pages = sorted(root.rglob("*.md"))
    refs_total, checked, skips, broken = _scan_pages(
        pages, (root, base), _key, repo_relative=True,
        extract_fn=extract_md_refs, anchors=True)
    broken.sort()
    return {"pages": len(pages), "refs_total": refs_total,
            "refs_checked": checked, "skips": dict(sorted(skips.items())),
            "broken": broken}


def check_site(site: Path, extra_roots: Tuple[Path, ...] = (),
               repo: Optional[Path] = None, anchors: bool = False) -> Dict[str, Any]:
    """Walk ``site/**/*.html`` (plus optional ``extra_roots``) and
    return the measurement dict: pages, refs_total, refs_checked,
    skips (class -> count), and the sorted broken list
    ``(relpath, attr, value, target)``.

    Site keys are site-relative (tmp_path fixtures work); extra-root
    keys are repo-relative. ``repo`` overrides the repo root used for
    extra-root ``/`` resolution and keys (pytest fixtures).
    """

    def _site_key(page: Path) -> str:
        # Site-relative key so tmp_path fixtures (outside REPO) work.
        return page.relative_to(site).as_posix()

    base = repo if repo is not None else REPO

    def _repo_key(page: Path) -> str:
        try:
            return page.relative_to(base).as_posix()
        except ValueError:
            return page.as_posix()

    pages = sorted(site.rglob("*.html"))
    refs_total, checked, skips, broken = _scan_pages(pages, (site,),
                                                     _site_key, anchors=anchors)
    pages_total = len(pages)
    for root in extra_roots:
        root_pages = sorted(root.rglob("*.html"))
        pages_total += len(root_pages)
        t2, c2, s2, b2 = _scan_pages(root_pages, (base,), _repo_key,
                                       repo_relative=True)
        refs_total += t2
        checked += c2
        for klass, n in s2.items():
            skips[klass] = skips.get(klass, 0) + n
        broken.extend(b2)
    broken.sort()
    return {
        "pages": pages_total,
        "refs_total": refs_total,
        "refs_checked": checked,
        "skips": dict(sorted(skips.items())),
        "broken": broken,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site", default=str(DEFAULT_SITE),
                    help="site root to verify (default: <repo>/site)")
    ap.add_argument("--json", action="store_true",
                    help="emit machine-readable JSON")
    ap.add_argument("--extra-root", action="append", default=[],
                    metavar="DIR",
                    help="additional HTML root (absolute or repo-relative) "
                         "to scan; its file refs resolve against the page "
                         "dir OR the repo root. Repeatable (wave 400).")
    ap.add_argument("--anchors", action="store_true",
                    help="validate #fragment targets against id= anchors "
                         "(HTML) and heading slugs (Markdown)")
    ap.add_argument("--docs", action="store_true",
                    help="also scan <repo>/docs/**/*.md")
    ap.add_argument("--markdown", action="append", default=[],
                    metavar="DIR",
                    help="additional Markdown root to scan (repeatable)")
    args = ap.parse_args(argv)

    site = Path(args.site)
    if not site.is_dir():
        print(f"site root not found: {site}", file=sys.stderr)
        return 1

    extra_roots: List[Path] = []
    for spec in args.extra_root:
        p = Path(spec)
        if not p.is_absolute():
            p = REPO / p
        if not p.is_dir():
            print(f"extra root not found: {p}", file=sys.stderr)
            return 1
        extra_roots.append(p)

    result = check_site(site, extra_roots=tuple(extra_roots), anchors=args.anchors)
    md_roots: List[Path] = []
    if args.docs:
        md_roots.append(REPO / "docs")
    for spec in args.markdown:
        p = Path(spec)
        md_roots.append(p if p.is_absolute() else REPO / p)
    for root in md_roots:
        if not root.is_dir():
            print(f"markdown root not found: {root}", file=sys.stderr)
            return 1
        md = check_markdown(root)
        result["pages"] += md["pages"]
        result["refs_total"] += md["refs_total"]
        result["refs_checked"] += md["refs_checked"]
        for klass, n in md["skips"].items():
            result["skips"][klass] = result["skips"].get(klass, 0) + n
        result["broken"].extend(md["broken"])
    result["broken"].sort()
    result["skips"] = dict(sorted(result["skips"].items()))
    broken = result["broken"]

    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"pages scanned        : {result['pages']}")
        print(f"refs total           : {result['refs_total']}")
        print(f"refs checked (files) : {result['refs_checked']}")
        print(f"skipped by class     : "
              + ", ".join(f"{k}={v}" for k, v in result["skips"].items()))
        if extra_roots:
            print("extra roots scanned: "
                  + ", ".join(str(r) for r in extra_roots))
        if broken:
            print(f"BROKEN ({len(broken)}):")
            for rel, attr, value, target in broken:
                print(f"  {rel}: {attr}=\"{value}\" -> missing {target}")
        else:
            print("BROKEN (0): all href/src/poster/cite/srcset/action "
                  "file refs resolve")
    return 2 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
