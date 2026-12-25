#!/usr/bin/env python3
"""Wave 131 (2026-12-25) — unreferenced media asset audit of site/media/,
resolved by REFERENCE PATH, reported into Markdown.

WHAT THIS LANE ALREADY HAS, AND WHY THIS IS NOT A DUPLICATE
  portfolio_asset_orphan_cli.py (W260) owns the BASENAME axis: any token that
      looks like `x.mp4` anywhere in repo-wide .html/.md/.json/.js counts as a
      reference to EVERY file named x.mp4, and its whole-repo scan SKIPS
      reports/, notes/, fixtures/, runs/, state/, ops/ (so build output never
      saves an asset from orphan-hood, and a stale mention never costs one).
      It never checks WHERE a reference points.
  check_asset_refs.py (W265)       cache-bust version queries on css/js links.
  check_html_media.py (W58)         <img> CLS/lazy attributes, not references.
  css_unused_custom_prop_cli.py     custom properties, not media.
  portfolio_img_budget_cli.py (W124), media_mime_ext_check_cli.py (W120),
  W122 poster ratios                 weight / honesty / shape of assets that
                                     ARE referenced.
  Measured gap: nobody resolves the reference. `../media/videos/x.mp4` from a
  case-study page, `url("media/charts/y.svg?rev=3")` in CSS, an absolute
  `https://jonathonhendersonphd.com/media/reel-poster.webp` in an og:image or
  sitemap <loc>, a `"../media/z.webp"` string inside an island *-data.js — all
  of these are PATHS, and path resolution is what turns "the basename appears
  somewhere" into "this exact file is rendered by this exact page". A moved
  asset whose old basename is still pasted in a note is *referenced* to W260
  and 404s in production; the inverse — the deployed tree ships bytes no path
  ever fetches — is the reclaim number nobody in this lane has ever printed.
  The mirror axis is just as valuable: a reference whose path resolves INSIDE
  the media root to a file that does not exist is a guaranteed user-facing 404
  (dead reference). No tool in the tree emits it.

THE MODEL (documented approximation, never a silent one)
  * Assets: every file with a media extension under each --root (default
    `site/media`). Sizes are stat-only; file CONTENT is never read here.
  * Corpus: every .html/.htm/.css/.js/.json/.xml under each --corpus (default
    `site`), minus the asset roots themselves (assets are not their own
    referrers). Reference extraction is one bounded URL-ish token regex over
    raw text: it catches src/href/poster/data-src attributes, srcset
    candidates, CSS `url(...)`, quoted/backticked strings in JS and JSON
    islands, and `<loc>` in sitemaps — the same token a browser would fetch,
    with `?query` and `#fragment` stripped and `%xx` unquoted.
  * Canonical origins: hosts declared by http(s) `<loc>` entries in corpus XML
    (plus --origin). An absolute reference whose origin is canonical is
    resolved as a ROOT-RELATIVE path against the corpus directory (that is the
    deployment contract the sitemap states: document root == site/); any other
    absolute URL is external and is counted, never trusted, never blamed.
  * Resolution: relative tokens resolve against the REFERENCING DOCUMENT's
    directory with posixpath semantics (a page in site/case-studies/ referring
    `../media/x.mp4` lands on site/media/x.mp4); tokens escaping the corpus
    root are unmapped and ignored (they cannot address this asset tree).
  * Soundness: an asset is M1 only when its PATH is unreferenced AND its
    BASENAME appears NOWHERE in repo-wide text (same skip-dirs as W260, so
    this CLI's M1 set is a provable SUBSET of W260's O1 — pinned in tests).
    Path-unreferenced but basename-seen assets downgrade to advisories, never
    errors: W260's conservatism is kept as the floor, this CLI only ever
    REPORTS, it NEVER removes anything.

LAWS
  M1  orphan_asset          file under an asset root, referenced by NO path and
                            NO basename anywhere — dead weight shipped to the
                            public tree. Error; bytes counted as reclaimable.
  M2  dead_reference        a corpus reference resolves INSIDE an asset root to
                            a file that does not exist — user-facing 404. Error.
  A1  basename_ghost        path-unreferenced, but the basename appears in the
                            corpus (renamed/moved asset, or a reference form
                            this CLI cannot resolve) — advisory.
  A2  consumer_outside_corpus path- and corpus-basename-free, but the basename
                            appears in repo text OUTSIDE the corpus (build
                            scripts, notes, docs) — advisory: something on this
                            machine generates or cites it; the SITE does not.
  A3  variant_orphan        unreferenced asset whose same-stem sibling in the
                            same directory IS referenced (classic leftover of
                            a jpg→webp conversion pass) — advisory.

EXIT CODES  0 clean · 1 M1/M2 findings · 2 InputLaw (bad root, empty corpus)
· 3 SfwLaw (L2/L3 air-gap token in any path, reference or report: fail closed,
write NOTHING). `--strict` promotes A1 and A3 to errors (A2 stays advisory —
an outside-corpus consumer is a fact about this repo, not a bug).

Usage::

    python3 scripts/portfolio_media_orphan_cli.py --quiet
    python3 scripts/portfolio_media_orphan_cli.py --root site/media \
        --corpus site --md-out r.md --json-out r.json
    python3 scripts/portfolio_media_orphan_cli.py --json
"""
from __future__ import annotations

import argparse
import json
import os
import posixpath
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

REPO = Path(__file__).resolve().parent.parent

SCHEMA = "l3-portfolio/media-orphan/v1"

# Parity with W260's MEDIA_EXTS is REQUIRED: the soundness claim (every M1 is
# also a W260 O1) only holds for the extension set that tool also sees.
MEDIA_EXTS = ("mp4", "webm", "mov", "mkv", "avi", "jpg", "jpeg", "png",
              "webp", "avif", "gif", "ico", "svg")
CORPUS_EXTS = (".html", ".htm", ".css", ".js", ".json", ".xml")
# Superset of W260's {.html,.md,.json,.js} — more text can only downgrade an
# M1 to an advisory, never invent one.
BASENAME_SCAN_EXTS = (".html", ".htm", ".md", ".json", ".js", ".css", ".xml",
                      ".py", ".txt")

# The repo-wide basename scan must skip EXACTLY what W260 skips: skipping more
# would hide a reference W260 counted and break the subset invariant.
SCAN_SKIP_DIRS = frozenset({".git", "node_modules", "__pycache__", "build",
                            "dist", ".venv", "venv", "reports", "notes",
                            "fixtures", "runs", "state", "proxy", "ops"})

# Dirs the corpus/asset walks never descend into.
SKIP_DIRS = frozenset(set(SCAN_SKIP_DIRS) | {".pytest-tmp", ".pytest_cache",
                                             ".deepeval", ".proof"})

BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})
WORD_RE = re.compile(r"[a-z]+")

MAX_DOC_BYTES = 8 * 1024 * 1024  # corpus guard; live corpus is far below

# Two token shapes are matched, because a URL token depends on its context:
#   _ABS_RE  — a full http(s) URL (og:image, sitemap <loc>, JSON islands).
#              These carry their own origin and MUST be caught even though
#              `/` precedes the path segment.
#   _REL_RE  — a relative/root-relative path. Its lookbehind rejects a
#              preceding path char so `poster.jpg` never matches inside
#              `hero-poster.jpg`; a single optional leading `/` is allowed so
#              `/media/x.png` resolves.
_EXTS_ALT = "|".join(MEDIA_EXTS)
_ABS_RE = re.compile(
    r"(?P<t>https?://[^\s\"'<>()]+?\.(?:" + _EXTS_ALT + r"))"
    r"(?:[?#][^\s\"'<>()]*)?", re.IGNORECASE)
_REL_RE = re.compile(
    r'(?<![A-Za-z0-9._~%/-:])((?:/|\.{1,2}/)?(?:[A-Za-z0-9._~%-]+/)*'
    r'[A-Za-z0-9._~%-]+\.(?:' + _EXTS_ALT + r'))(?![A-Za-z0-9])',
    re.IGNORECASE)
_LOC_RE = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>", re.IGNORECASE)
_ORIGIN_RE = re.compile(r"https?://([^/<>\s]+)", re.IGNORECASE)


class InputLaw(Exception):
    """Bad invocation: missing/empty root, missing/empty corpus, IO."""


class SfwLaw(Exception):
    """L2/L3 air-gap token hit: fail closed, write nothing."""


def sfw_hit(text: str) -> Optional[str]:
    """First banned whole-word token in `text`, else None."""
    words = {w.lower() for w in WORD_RE.findall(text)}
    for tok in sorted(BANNED_SFW_TOKENS & words):
        return tok
    return None


# ---------------------------------------------------------------- walking --

def iter_text_files(root: Path, exts: Sequence[str],
                    skip_roots: Set[Path]) -> Iterable[Path]:
    """Sorted files under `root` with one of `exts`, pruning skip dirs and
    the given absolute skip roots (the asset tree is not its own referrer)."""
    out: List[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        d = Path(dirpath)
        dirnames[:] = sorted(x for x in dirnames if x not in SKIP_DIRS)
        if any(d == s or s in d.parents for s in skip_roots):
            dirnames[:] = []
            continue
        for name in filenames:
            if Path(name).suffix.lower() in exts:
                out.append(d / name)
    return sorted(out)


def read_text(path: Path) -> str:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise InputLaw(f"cannot read {path}: {exc}") from exc
    if len(raw) > MAX_DOC_BYTES:
        raw = raw[:MAX_DOC_BYTES]
    return raw.decode("utf-8", "replace")


def collect_assets(roots: List[Path]) -> List[Tuple[Path, str]]:
    """(abs path, root-relative posix path) for every media-extension file,
    deduplicated across roots by absolute path, sorted by rel path."""
    seen: Set[Path] = set()
    out: List[Tuple[Path, str]] = []
    for root in roots:
        for dirpath, dirnames, filenames in os.walk(root):
            d = Path(dirpath)
            dirnames[:] = sorted(x for x in dirnames if x not in SKIP_DIRS)
            for name in sorted(filenames):
                f = d / name
                if not f.is_file() or f in seen:
                    continue
                if f.suffix.lower().lstrip(".") not in MEDIA_EXTS:
                    continue
                seen.add(f)
                out.append((f, f.relative_to(root).as_posix()))
    return sorted(out, key=lambda t: t[1])


# ---------------------------------------------------------------- tokens --

def strip_url(token: str) -> str:
    """Drop ?query/#fragment from a token (they never change the file)."""
    for cut in ("?", "#"):
        i = token.find(cut)
        if i >= 0:
            token = token[:i]
    return token


def unquote(path: str) -> str:
    """Minimal %xx decode (enough for spaces/case names; latin1-safe)."""
    def one(m: re.Match) -> str:
        try:
            return chr(int(m.group(1), 16))
        except ValueError:
            return m.group(0)
    return re.sub(r"%([0-9A-Fa-f]{2})", one, path)


def line_of(text: str, needle: str) -> int:
    i = text.find(needle)
    return text.count("\n", 0, i) + 1 if i >= 0 else 1


def tokens_in(text: str) -> List[Tuple[str, int]]:
    """[(raw token, line)] for both URL shapes, document order, deduped."""
    seen: Dict[str, int] = {}
    for rx, grp in ((_ABS_RE, "t"), (_REL_RE, 1)):
        for m in rx.finditer(text):
            tok = m.group(grp)
            if tok not in seen:
                seen[tok] = line_of(text, m.group(0))
    return sorted(seen.items(), key=lambda kv: kv[1])


def extract_tokens(text: str) -> List[Tuple[str, int]]:
    """[(raw token, line)] in document order, deduplicated by token."""
    return tokens_in(text)


def canonical_origins(corpus_files: List[Path], cli_hosts: List[str]) -> Set[str]:
    """Hosts the deployment declares as itself: http(s) <loc> authorities from
    corpus XML (sitemaps) plus --origin values."""
    hosts = {h.lower() for h in cli_hosts}
    for f in corpus_files:
        if f.suffix.lower() != ".xml":
            continue
        for m in _LOC_RE.finditer(read_text(f)):
            om = _ORIGIN_RE.match(m.group(1))
            if om:
                hosts.add(om.group(1).lower())
    return hosts


# ------------------------------------------------------------- reference ---

def resolve_token(token: str, doc: Path, doc_roots: List[Path],
                  origins: Set[str]) -> Tuple[str, Optional[str]]:
    """Map one token to (kind, posix path relative to the corpus root it
    landed under). kind: 'external' | 'out' | 'path'.

    Root-relative tokens (/a/b.png) and canonical-origin absolutes resolve
    against their DOCUMENT'S corpus root (the sitemap contract: corpus dir ==
    deployed document root). Relative tokens resolve against the document's
    directory. Anything escaping every corpus root is 'out' — it cannot
    address this asset tree, so it neither references nor 404s an asset."""
    low = token.lower()
    if low.startswith(("mailto:", "tel:", "data:", "javascript:", "blob:")):
        return "external", None
    rest = token
    if "://" in low:
        scheme, _, tail = low.partition("://")
        if scheme not in ("http", "https"):
            return "external", None
        _, _, tail_path = token.partition("://")
        host, _, path = tail_path.partition("/")
        if host.rstrip("/").lower() not in origins:
            return "external", None
        rest = "/" + path
    path = unquote(strip_url(rest))
    if not path:
        return "out", None
    if path.startswith("/"):
        # document root: the corpus dir that contains this doc
        for cdir in doc_roots:
            if cdir in doc.parents or cdir == doc.parent:
                return "path", posixpath.normpath(path).lstrip("/")
        return "out", None
    base = doc.parent
    for cdir in doc_roots:
        if cdir in base.parents or base == cdir or cdir in (base,) :
            rel_doc = base.relative_to(cdir).as_posix() if base != cdir else ""
            joined = posixpath.normpath(f"{rel_doc}/{path}" if rel_doc
                                        else path)
            if joined == ".." or joined.startswith("../"):
                return "out", None
            return "path", joined
    return "out", None


# ------------------------------------------------------------------ audit --

def audit(roots: List[Path], corpus: List[Path], excludes: List[str],
          cli_hosts: List[str]) -> Dict[str, Any]:
    """Pure computation of the payload. `roots`/`corpus` are existing dirs."""
    exclude_ns = tuple(e.replace("\\", "/").rstrip("/") for e in excludes if e)

    def excluded(rel: str) -> bool:
        return any(rel == p or rel.startswith(p + "/") for p in exclude_ns)

    asset_root_paths = [r.resolve() for r in roots]
    corpus_root_paths = [c.resolve() for c in corpus]
    assets = collect_assets(asset_root_paths)
    assets = [(f, rel) for f, rel in assets
              if not excluded(rel)]
    if not assets:
        raise InputLaw("no media-extension files under any --root")
    asset_by_rel: Dict[str, Path] = {rel: f for f, rel in assets}

    corpus_files: List[Path] = []
    for cdir in corpus_root_paths:
        corpus_files.extend(iter_text_files(cdir, CORPUS_EXTS,
                                           set(asset_root_paths)))
    corpus_files = list(dict.fromkeys(corpus_files))
    if not corpus_files:
        raise InputLaw("no .html/.css/.js/.json/.xml files under any --corpus")

    origins = canonical_origins(corpus_files, cli_hosts)

    referenced: Set[str] = set()
    dead: List[Dict[str, Any]] = []
    external = 0
    out_count = 0
    corpus_basenames: Set[str] = set()

    for doc in corpus_files:
        text = read_text(doc)
        doc_roots = [c for c in corpus_root_paths
                     if c in doc.parents or c == doc.parent]
        for tok, line in extract_tokens(text):
            base = posixpath.basename(unquote(strip_url(tok))).lower()
            corpus_basenames.add(base)
            kind, rp = resolve_token(tok, doc, doc_roots or corpus_root_paths,
                                     origins)
            if kind == "external":
                external += 1
                continue
            if kind == "out":
                out_count += 1
                continue
            assert rp is not None
            # rp is corpus-root-relative; asset rels are root-relative.
            # Match against each root's position inside that corpus dir.
            hit = match_asset(rp, doc_roots or corpus_root_paths,
                              asset_root_paths, asset_by_rel)
            if hit:
                referenced.add(hit)
            else:
                under = under_asset_root(rp, doc_roots or corpus_root_paths,
                                         asset_root_paths)
                if under is not None:
                    dead.append({"file": under,
                                 "referenced_by": rel_to_repo(doc),
                                 "line": line, "token": tok})

    # dedupe dead refs by (file, doc) keeping the first line
    dead_seen: Set[Tuple[str, str]] = set()
    dead_unique = []
    for d in dead:
        key = (d["file"], d["referenced_by"])
        if key not in dead_seen:
            dead_seen.add(key)
            dead_unique.append(d)

    # repo-wide basename scan OUTSIDE the corpus (W260 skip-dirs respected)
    scan_roots = sorted({c.parent for c in corpus_root_paths},
                        key=lambda p: len(p.parts))
    outside_basenames = corpus_basenames | basename_scan(
        scan_roots, corpus_root_paths)

    orphans, ghosts, outside_consumers = [], [], []
    for rel, path in asset_by_rel.items():
        base = posixpath.basename(rel).lower()
        if rel in referenced:
            continue
        if base in corpus_basenames:
            ghosts.append(rel)
        elif base in outside_basenames:
            outside_consumers.append(rel)
        else:
            orphans.append(rel)

    # variant siblings: unreferenced stem whose sibling IS referenced
    referenced_stems = {posixpath.basename(rel).rsplit(".", 1)[0]
                        for rel in referenced}
    variants = [rel for rel in orphans
                if posixpath.basename(rel).rsplit(".", 1)[0]
                in referenced_stems]
    variants_set = set(variants)
    orphan_hard = [rel for rel in orphans if rel not in variants_set]

    def nbytes(rel: str) -> int:
        try:
            return asset_by_rel[rel].stat().st_size
        except OSError:
            return 0

    total_bytes = sum(nbytes(rel) for _, rel in assets)
    orphan_bytes = sum(nbytes(rel) for rel in orphan_hard)

    return {
        "schema": SCHEMA,
        "roots": [rel_to_repo(r) for r in asset_root_paths],
        "corpus": [rel_to_repo(c) for c in corpus_root_paths],
        "origins": sorted(origins),
        "census": {
            "assets": len(assets), "assets_bytes": total_bytes,
            "corpus_files": len(corpus_files),
            "referenced": len(referenced),
            "orphan_m1": len(orphan_hard),
            "orphan_bytes": orphan_bytes,
            "dead_references": len(dead_unique),
            "a1_basename_ghosts": len(ghosts),
            "a2_outside_corpus": len(outside_consumers),
            "a3_variant_orphans": len(variants),
            "external_refs": external, "out_of_tree_refs": out_count,
        },
        "orphans": sorted(orphan_hard),
        "dead": sorted(dead_unique, key=lambda d: (d["file"],
                                                   d["referenced_by"])),
        "a1_ghosts": sorted(ghosts),
        "a2_outside": sorted(outside_consumers),
        "a3_variants": sorted(variants),
        "bytes": {rel: nbytes(rel) for rel in
                  sorted(set(orphan_hard) | set(ghosts)
                         | set(outside_consumers) | set(variants))},
    }


def rel_to_repo(p: Path) -> str:
    try:
        return str(p.resolve().relative_to(REPO))
    except ValueError:
        return str(p)


def under_asset_root(rel: str, corpus_roots: List[Path],
                     asset_roots: List[Path]) -> Optional[str]:
    """If a 404'd path lies inside an asset root, return its root-relative
    posix path (for the report), else None."""
    for cdir in corpus_roots:
        try:
            full = (cdir / rel).resolve()
        except OSError:
            continue
        for aroot in asset_roots:
            try:
                return full.relative_to(aroot).as_posix()
            except ValueError:
                continue
    return None


def match_asset(corpus_rel: str, corpus_roots: List[Path],
                asset_roots: List[Path],
                asset_by_rel: Dict[str, Path]) -> Optional[str]:
    """Map a resolved corpus-root-relative path to the asset-key it hits."""
    for cdir in corpus_roots:
        try:
            full = (cdir / corpus_rel).resolve()
        except OSError:
            continue
        for aroot in asset_roots:
            try:
                key = full.relative_to(aroot).as_posix()
            except ValueError:
                continue
            if key in asset_by_rel:
                return key


def basename_scan(roots: Iterable[Path], skip_dirs_abs: Iterable[Path]
                  ) -> Set[str]:
    """Basenames of media-extension tokens in text files under `roots` but
    OUTSIDE the corpus dirs (the W260 skip-dirs law, shared set). Content
    never leaves here; only basenames are returned."""
    skip_abs = {p.resolve() for p in skip_dirs_abs}
    out: Set[str] = set()
    for root in sorted(roots, key=lambda p: len(p.parts)):
        for dirpath, dirnames, filenames in os.walk(root):
            d = Path(dirpath)
            dirnames[:] = sorted(x for x in dirnames
                                 if x not in SCAN_SKIP_DIRS)
            if any(d == s or s in d.parents for s in skip_abs):
                dirnames[:] = []
                continue
            for name in filenames:
                if Path(name).suffix.lower() not in BASENAME_SCAN_EXTS:
                    continue
                f = d / name
                try:
                    if f.stat().st_size > MAX_DOC_BYTES:
                        continue
                    text = f.read_bytes()[:MAX_DOC_BYTES].decode(
                        "utf-8", "replace")
                except OSError:
                    continue
                if SCHEMA in text:   # never eat our own report
                    continue
                for rx, grp in ((_ABS_RE, "t"), (_REL_RE, 1)):
                    for m in rx.finditer(text):
                        out.add(posixpath.basename(
                            unquote(strip_url(m.group(grp)))).lower())
    return out


# -------------------------------------------------------------- markdown --

def render_md(payload: Dict[str, Any], strict: bool) -> str:
    c = payload["census"]
    lines = [
        "# W131 — unreferenced media asset audit (site/media, path-resolved)",
        "",
        f"Schema: `{payload['schema']}` · roots: "
        + ", ".join(f"`{r}`" for r in payload["roots"])
        + f" · corpus: {c['corpus_files']} files",
        "Canonical origins (from sitemap <loc>): "
        + (", ".join(f"`{h}`" for h in payload["origins"]) or "none"),
        "",
        "| metric | value |",
        "|---|---|",
        f"| media assets | {c['assets']} ({fmt_bytes(c['assets_bytes'])}) |",
        f"| referenced by resolved path | {c['referenced']} |",
        f"| **M1 orphan (error)** | **{c['orphan_m1']} "
        f"({fmt_bytes(c['orphan_bytes'])} reclaimable)** |",
        f"| **M2 dead reference (error)** | **{c['dead_references']}** |",
        f"| A1 basename ghost | {c['a1_basename_ghosts']} |",
        f"| A2 consumer outside corpus | {c['a2_outside_corpus']} |",
        f"| A3 variant orphan (sibling referenced) | "
        f"{c['a3_variant_orphans']} |",
        f"| external refs (skipped) | {c['external_refs']} |",
        f"| refs escaping the tree (skipped) | {c['out_of_tree_refs']} |",
        "",
    ]
    rc = "1" if (c["orphan_m1"] or c["dead_references"]) else "0"
    lines += [f"**Verdict: rc {rc}.**", ""]
    if payload["orphans"]:
        lines += ["## M1 — orphan assets (unreferenced by any path or "
                  "basename; report only, never deleted)", "",
                  "| asset | bytes |", "|---|---|"]
        lines += [f"| `{o}` | {fmt_bytes(payload['bytes'].get(o, 0))} |"
                  for o in payload["orphans"]]
        lines.append("")
    if payload["dead"]:
        lines += ["## M2 — dead references (path resolves inside the media "
                  "root to a missing file: user-facing 404)", "",
                  "| missing path | referenced by | line | token |",
                  "|---|---|---|---|"]
        lines += [f"| `{d['file']}` | `{d['referenced_by']}`:{d['line']} | "
                  f"{d['line']} | `{d['token']}` |" for d in payload["dead"]]
        lines.append("")
    for key, title in (("a1_ghosts", "A1 — basename ghosts"),
                       ("a2_outside", "A2 — consumers outside the corpus"),
                       ("a3_variants", "A3 — variant orphans (referenced "
                                       "sibling of another format)")):
        items = payload[key]
        if items:
            lines += [f"## {title}", "",
                      "| asset | bytes |", "|---|---|"]
            lines += [f"| `{o}` | {fmt_bytes(payload['bytes'].get(o, 0))} |"
                      for o in items]
            lines.append("")
    if strict:
        lines.append("_(--strict: A1 ghosts and A3 variants count as errors; "
                     "A2 stays advisory.)_")
    lines.append(f"Generated by scripts/{Path(__file__).name}; deterministic, "
                 "read-only, stdlib-only.")
    return "\n".join(lines) + "\n"


def fmt_bytes(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.1f} KiB"
    return f"{n / (1024 * 1024):.2f} MiB"


# -------------------------------------------------------------------- CLI --

def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="portfolio_media_orphan_cli",
        description="Path-resolved orphan/dead-reference audit of site "
                    "media assets. Read-only; reports, never removes.")
    ap.add_argument("--root", action="append", default=[],
                    help="asset directory (repeatable; default site/media)")
    ap.add_argument("--corpus", action="append", default=[],
                    help="referencing-tree directory (repeatable; default "
                         "site)")
    ap.add_argument("--exclude", action="append", default=[],
                    help="asset-root-relative posix path prefix to skip "
                         "(repeatable)")
    ap.add_argument("--origin", action="append", default=[],
                    help="extra canonical host for absolute-URL resolution "
                         "(repeatable)")
    ap.add_argument("--strict", action="store_true",
                    help="promote A1 ghosts and A3 variants to errors")
    ap.add_argument("--json", action="store_true", help="payload to stdout")
    ap.add_argument("--json-out", help="write the JSON payload here")
    ap.add_argument("--md-out", help="write the Markdown receipt here")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    roots = [Path(r) if Path(r).is_absolute() else REPO / r
             for r in (args.root or ["site/media"])]
    corpus = [Path(c) if Path(c).is_absolute() else REPO / c
              for c in (args.corpus or ["site"])]
    for d in roots + corpus:
        if not d.is_dir():
            print(f"input law: not a directory: {d}", file=sys.stderr)
            return 2

    try:
        payload = audit(roots, corpus, args.exclude, args.origin)
        cen = payload["census"]
        cen["errors"] = cen["orphan_m1"] + cen["dead_references"]
        if strict_errors(payload, args.strict):
            cen["errors"] += (cen["a1_basename_ghosts"]
                              + cen["a3_variant_orphans"])
        cen["advisories"] = (cen["a1_basename_ghosts"] + cen["a2_outside_corpus"]
                             + cen["a3_variant_orphans"])
        blob = json.dumps(payload, indent=1, sort_keys=True) + "\n"
        md = render_md(payload, args.strict)
        probe = "\n".join(payload["orphans"] + payload["a1_ghosts"]
                          + payload["a2_outside"] + payload["a3_variants"]
                          + [d["token"] for d in payload["dead"]])
        hit = sfw_hit(probe) or sfw_hit(blob) or sfw_hit(md)
        if hit:
            print(f"sfw law: banned token '{hit}' in corpus; wrote nothing",
                  file=sys.stderr)
            return 3
    except InputLaw as exc:
        print(f"input law: {exc}", file=sys.stderr)
        return 2
    except SfwLaw as exc:
        print(f"sfw law: {exc}; wrote nothing", file=sys.stderr)
        return 3

    rc = 1 if payload["census"]["errors"] else 0
    try:
        if args.json_out:
            Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.json_out).write_text(blob, encoding="utf-8")
        if args.md_out:
            Path(args.md_out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.md_out).write_text(md, encoding="utf-8")
    except OSError as exc:
        print(f"io fault: {exc}", file=sys.stderr)
        return 2
    if args.json:
        sys.stdout.write(blob)
    elif not args.quiet:
        c = payload["census"]
        print(f"media-orphan: {c['assets']} assets "
              f"({fmt_bytes(c['assets_bytes'])}), {c['referenced']} "
              f"referenced, M1 {c['orphan_m1']} "
              f"({fmt_bytes(c['orphan_bytes'])}), M2 {c['dead_references']}, "
              f"A1 {c['a1_basename_ghosts']}, A2 {c['a2_outside_corpus']}, "
              f"A3 {c['a3_variant_orphans']}, rc {rc}")
    return rc


def strict_errors(payload: Dict[str, Any], strict: bool) -> bool:
    return strict and (payload["census"]["a1_basename_ghosts"]
                       or payload["census"]["a3_variant_orphans"])


if __name__ == "__main__":
    sys.exit(main())
