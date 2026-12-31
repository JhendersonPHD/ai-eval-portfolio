#!/usr/bin/env python3
"""portfolio_hreflang_cli.py — hreflang RECIPROCITY + x-default FALLBACK audit.

Wave 415 (mm4_ci_portfolio; PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md: the
Deep Dive / explainer pages are re-authored one by one, and every localized
variant of a case-study page has to keep a complete, bidirectional alternate
set or Google silently ignores the whole cluster).

SCOPE / DIVERGENCE (overlap is real and partial; stated so no law is
double-owned):
  * ``tools/check_canonical_hreflang.py`` (W368) owns C1-C3 canonical presence /
    https / multiplicity, S1 trailing-slash consistency, and a per-FILE-LIST
    H1-H4 hreflang pass whose page identity is the FIRST CANONICAL ONLY — a page
    with no canonical (its own ``zeta.html`` fixture) is unresolvable, so its
    alternates are reported as H3 unresolved rather than audited for symmetry.
    It has no x-default target law, no cluster view, and no self-reference law.
  * ``scripts/canonical_url_audit_cli.py`` (W264) owns K1-K7 canonical integrity
    and applies NO hreflang analysis.
  * ``scripts/check_seo_meta.py`` (W253) owns site/-only title/description/og
    metadata, not alternates.
  THIS CLI owns: page identity with a canonical FALLBACK (base + relpath under
  its root), the Google self-reference requirement, return-tag reciprocity with
  code matching, x-default fallback resolution and cluster-wide x-default
  agreement, alternate-set identity per cluster, and a reciprocity census with a
  per-page table. It re-states nothing about canonicals beyond using the first
  canonical as an identity.

GUIDANCE (fetched 2026-12-27, cited not invented) — Google Search Central,
"Tell Google about localized versions of your page"
(developers.google.com/search/docs/specialty/international/localized-versions):
  * "Each language version must list itself as well as all other language
    versions." -> R2.
  * "Alternate URLs must be fully-qualified, including the transport method
    (http/https), so: https://example.com/foo, not //example.com/foo or /foo"
    -> R1.
  * "If two pages don't both point to each other, the tags will be ignored."
    -> R3 / R4.
  * "For each variation of the page, include a set of link elements ... The set
    of links is identical for every version of the page." -> X5 (advisory: the
    doc states the requirement but also allows omitting some languages on some
    pages, so it is reported, never auto-fixed).
  * "Consider adding a fallback page for unmatched languages ... Use the
    x-default value" -> X1 is ADVISORY ("consider"), X2/X3/X4 are the
    consistency laws a fallback must satisfy once present.
  * ``x-default`` "to match any language not explicitly listed by an hreflang
    tag on the page" -> X3: an x-default pointing outside the page's own
    alternate set is a legal but suspicious fallback; advisory.

LAWS
----
R1 alternate_not_absolute   href is not a fully-qualified URL (relative path,
                            protocol-relative ``//host``, or empty).
R2 self_reference_missing   page declares >=1 alternate but never lists its own
                            identity among them.
R3 return_tag_missing       A declares language code c -> B, and B declares no
                            alternate back to A. rc-affecting ("If two pages
                            don't both point to each other, the tags will be
                            ignored"). x-default edges are exempt — a fallback
                            pointer is not a language version.
R4 return_code_mismatch     B links back to A, but under a code A does not
                            declare for ITSELF. ADVISORY: the return code is
                            B's assertion about A's language, so this is an
                            alternate-set disagreement, not a broken pair.
R5 alternate_unresolved     the alternate URL resolves to no page in the audited
                            corpus.
R6 duplicate_code           one page declares the same code twice.
R7 invalid_code             code is neither ``x-default`` nor a BCP-47-shaped
                            language[-region] tag (2-3 letter primary subtag,
                            alphanumeric subtags of 2-8 chars).
X1 xdefault_missing         page declares alternates but no ``x-default``.
                            ADVISORY (Google says "consider").
X2 xdefault_unresolved      ``x-default`` href resolves to no corpus page.
X3 xdefault_outside_set     ``x-default`` href is not one of the page's own
                            alternate URLs. ADVISORY.
X4 xdefault_cluster_split   pages in one alternate cluster declare different
                            ``x-default`` targets. rc-affecting.
X5 alternate_set_drift      pages in one cluster declare different alternate
                            URL sets. ADVISORY.

Exit: 0 clean · 1 findings · 2 InputLaw (--repo not a dir, --root not a dir,
explicit --page not a file, zero pages selected, --base not https://).
Comments are stripped before tag matching; ``rel`` matching is
case-insensitive and token-based; attribute values may be double-quoted,
single-quoted, or unquoted. Identity normalisation lowercases scheme+host,
drops the default port and any fragment/query, and treats ``/a`` and ``/a/``
as the same path so a trailing-slash variant never fakes a missing return tag.
A cluster is the connected component of pages joined by RESOLVED alternate
edges. Output is sorted with zero clock, so two runs are byte-identical.
Read-only except ``--md-out`` / ``--json-out``; no network, no browser, no
third-party parser.

Usage::

    python3 scripts/portfolio_hreflang_cli.py
    python3 scripts/portfolio_hreflang_cli.py --root site --root ops/qa
    python3 scripts/portfolio_hreflang_cli.py --page site/index.html
    python3 scripts/portfolio_hreflang_cli.py --base https://example.com/ --json
"""
from __future__ import annotations

import argparse
import html as html_mod
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import urlsplit

REPO = Path(__file__).resolve().parent.parent

OUT_SCHEMA = "l3-portfolio/portfolio-hreflang/v1"
DEFAULT_ROOT = "site"
DEFAULT_BASE = "https://jonathonhendersonphd.com/"

_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_LINK_RE = re.compile(r"<link\b[^>]*>", re.I)
_ATTR_RE = re.compile(
    r"""([A-Za-z_:][-A-Za-z0-9_:.]*)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""")
_WS_RE = re.compile(r"\s+")
_CODE_RE = re.compile(r"^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*$")

X_DEFAULT = "x-default"


def _rel(p: Path, base: Path) -> str:
    try:
        return p.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return p.as_posix()


def _attrs(tag: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for m in _ATTR_RE.finditer(tag):
        key = m.group(1).lower()
        val = m.group(2) if m.group(2) is not None else (
            m.group(3) if m.group(3) is not None else (m.group(4) or ""))
        out.setdefault(key, val)
    return out


def extract_alternates(text: str) -> List[Tuple[str, Optional[str]]]:
    """``(code, href)`` of every ``<link rel=... alternate ... hreflang=...>``.

    Comments are stripped first. ``href`` is ``None`` when the attribute is
    absent. Tags carrying ``hreflang`` without an ``alternate`` rel token are
    ignored — they are not alternate annotations."""
    out: List[Tuple[str, Optional[str]]] = []
    for tag in _LINK_RE.findall(_COMMENT_RE.sub("", text)):
        attrs = _attrs(tag)
        if "hreflang" not in attrs:
            continue
        rel = _WS_RE.sub(" ", attrs.get("rel", "")).strip().lower().split()
        if "alternate" not in rel:
            continue
        code = _WS_RE.sub(" ", html_mod.unescape(attrs["hreflang"])).strip()
        href = attrs.get("href")
        if href is not None:
            href = _WS_RE.sub(" ", html_mod.unescape(href)).strip()
        out.append((code, href))
    return out


def extract_canonical(text: str) -> Optional[str]:
    """First ``<link rel=... canonical ...>`` href, or ``None``."""
    for tag in _LINK_RE.findall(_COMMENT_RE.sub("", text)):
        attrs = _attrs(tag)
        rel = _WS_RE.sub(" ", attrs.get("rel", "")).strip().lower().split()
        if "canonical" in rel:
            href = attrs.get("href")
            if href is None:
                return None
            return _WS_RE.sub(" ", html_mod.unescape(href)).strip()
    return None


def is_absolute(raw: str) -> bool:
    """Fully-qualified per Google: scheme AND host present."""
    if not raw:
        return False
    parts = urlsplit(raw)
    return bool(parts.scheme) and bool(parts.netloc)


def identity(raw: str) -> str:
    """Normalised identity key: scheme+host lowercased, default port, query and
    fragment dropped, trailing slash stripped (``/a/`` == ``/a``), and a
    ``/a/index.html`` href folded to the ``/a/`` URL a static host serves the
    same file at — so a file-style alternate never looks like a second page."""
    parts = urlsplit(raw or "")
    if not parts.scheme or not parts.netloc:
        return ""
    scheme = parts.scheme.lower()
    host = parts.netloc.lower()
    if (scheme == "https" and host.endswith(":443")) or \
       (scheme == "http" and host.endswith(":80")):
        host = host.rsplit(":", 1)[0]
    path = parts.path or "/"
    if path.endswith("/index.html"):
        path = path[: -len("index.html")]
    if len(path) > 1:
        path = path.rstrip("/") or "/"
    return "%s://%s%s" % (scheme, host, path)


def page_identity(path: Path, root: Optional[Path], base: str,
                  canonical: Optional[str]) -> str:
    """First canonical when it is absolute, else ``base`` + relpath under root.

    Every ``index.html`` maps to its DIRECTORY URL — the URL a static host
    serves it at — so a corpus without canonicals still resolves."""
    if canonical and is_absolute(canonical):
        return identity(canonical)
    if root is None:
        return ""
    try:
        rel = path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return ""
    if rel == "index.html":
        return identity(base)
    if rel.endswith("/index.html"):
        return identity(base + rel[: -len("index.html")])
    return identity(base + rel)


def valid_code(code: str) -> bool:
    return code.lower() == X_DEFAULT or bool(_CODE_RE.match(code))


def select_pages(roots: List[str], pages: List[str], repo: Path
                 ) -> Tuple[List[Path], Dict[str, Path], List[str]]:
    picked: List[Path] = []
    owner: Dict[str, Path] = {}
    labels: List[str] = []
    seen: Set[str] = set()
    for p in pages:
        fp = Path(p) if Path(p).is_absolute() else repo / p
        if not fp.is_file():
            raise ValueError("--page is not a file: %s" % _rel(fp, repo))
        key = fp.resolve().as_posix()
        if key not in seen:
            seen.add(key)
            picked.append(fp)
        owner.setdefault(key, fp.parent)
    for r in roots:
        root = Path(r) if Path(r).is_absolute() else repo / r
        if not root.is_dir():
            raise ValueError("--root is not a directory: %s" % _rel(root, repo))
        labels.append(_rel(root, repo))
        for f in sorted(root.rglob("*.html")):
            if not f.is_file():
                continue
            key = f.resolve().as_posix()
            if key not in seen:
                seen.add(key)
                picked.append(f)
            owner.setdefault(key, root)
    picked.sort(key=lambda p: _rel(p, repo))
    return picked, owner, labels


def audit(repo: Path, roots: List[str], pages: List[str], base: str
          ) -> Dict[str, Any]:
    files, owner, labels = select_pages(roots, pages, repo)
    if not files:
        raise ValueError("zero HTML pages selected (roots=%s pages=%s)"
                         % (roots, pages))

    rows: List[Dict[str, Any]] = []
    findings: List[Dict[str, str]] = []
    advisories: List[Dict[str, str]] = []

    def add(bucket: List[Dict[str, str]], rule: str, kind: str, page: str,
            detail: str) -> None:
        bucket.append({"rule": rule, "kind": kind, "page": page,
                       "detail": detail})

    for f in files:
        rel = _rel(f, repo)
        text = f.read_text(encoding="utf-8", errors="replace")
        ident = page_identity(f, owner.get(f.resolve().as_posix()), base,
                              extract_canonical(text))
        rows.append({"page": rel, "identity": ident,
                     "_abs": f.resolve().as_posix(),
                     "alternates": extract_alternates(text)})

    # A page is reachable by its canonical/directory identity AND by the
    # file-style URLs a static host serves it at (relpath, and the index.html
    # form of its directory). Without the aliases an alternate href written
    # file-style (``/dir/index.html``) would fake an R5 against a page whose
    # identity is the directory URL.
    by_identity: Dict[str, int] = {}
    for idx, row in enumerate(rows):
        if row["identity"]:
            by_identity.setdefault(row["identity"], idx)
        root = owner.get(row["_abs"])
        if root is None:
            continue
        try:
            rel = Path(row["_abs"]).resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            continue
        by_identity.setdefault(identity(base + rel), idx)
        if rel.endswith("/index.html"):
            by_identity.setdefault(identity(base + rel[: -len("index.html")]),
                                   idx)

    # ---- per-page tag laws (R1, R6, R7) + normalised edge records ----
    edges: List[Tuple[int, str, str, str]] = []  # (idx, code, target_id, href)
    for idx, row in enumerate(rows):
        page = row["page"]
        counts: Dict[str, int] = {}
        for code, href in row["alternates"]:
            code_l = code.lower()
            counts[code_l] = counts.get(code_l, 0) + 1
            if counts[code_l] > 1:
                add(findings, "R6", "duplicate_code", page,
                    'hreflang "%s" declared %d times on one page'
                    % (code_l, counts[code_l]))
            if not valid_code(code):
                add(findings, "R7", "invalid_code", page,
                    "hreflang code %r is neither x-default nor a "
                    "language[-region] tag" % code[:40])
            if href is None or not href:
                add(findings, "R1", "alternate_not_absolute", page,
                    'hreflang "%s" has an empty href' % code_l)
                continue
            if not is_absolute(href):
                add(findings, "R1", "alternate_not_absolute", page,
                    'hreflang "%s" href is not fully-qualified: %r'
                    % (code_l, href[:80]))
                continue
            edges.append((idx, code_l, identity(href), href))
        row["codes"] = sorted(counts)

    # ---- R5 unresolved targets, R2 self reference ----
    declared: Dict[int, Set[str]] = {}
    lang_targets: Dict[int, Set[str]] = {}
    for idx, code, target, _href in edges:
        declared.setdefault(idx, set()).add(target)
        if code != X_DEFAULT:
            lang_targets.setdefault(idx, set()).add(target)
    for idx, code, target, href in edges:
        if code == X_DEFAULT:
            continue  # X2 owns the fallback pointer
        if target not in by_identity:
            add(findings, "R5", "alternate_unresolved", rows[idx]["page"],
                'hreflang "%s" -> %s resolves to no audited page'
                % (code, href[:90]))
    for idx, row in enumerate(rows):
        if not row["alternates"]:
            continue
        if not row["identity"]:
            add(findings, "R2", "self_reference_missing", row["page"],
                "page has no resolvable identity (no canonical, no root) so "
                "its self-reference cannot be verified")
        elif row["identity"] not in declared.get(idx, set()):
            add(findings, "R2", "self_reference_missing", row["page"],
                "page does not list its own URL %s among its alternates"
                % row["identity"])

    # ---- R3 / R4 reciprocity over RESOLVED LANGUAGE edges ----
    # A -> B under code c asserts "B is the c version of this content"; Google
    # requires only that B point back at A ("If two pages don't both point to
    # each other, the tags will be ignored"). The RETURN code is B's own
    # assertion about A's language, so it is compared against the codes A
    # declares for ITSELF — not against c. A disagreement there means the two
    # pages describe the same cluster differently: advisory, not a broken pair.
    # x-default is a fallback pointer, not a language version, so it never
    # participates in reciprocity or cluster membership (X2-X4 own it).
    declared_codes: Dict[int, Dict[str, Set[str]]] = {}
    for idx, code, target, _href in edges:
        if code == X_DEFAULT:
            continue
        declared_codes.setdefault(idx, {}).setdefault(target, set()).add(code)
    self_codes: Dict[int, Set[str]] = {}
    for idx, row in enumerate(rows):
        own = declared_codes.get(idx, {}).get(row["identity"], set())
        if own:
            self_codes[idx] = own
    reciprocal = 0
    for idx, code, target, href in edges:
        if code == X_DEFAULT:
            continue
        tgt = by_identity.get(target)
        if tgt is None:
            continue
        codes = declared_codes.get(tgt, {}).get(rows[idx]["identity"], set())
        if not codes:
            add(findings, "R3", "return_tag_missing", rows[idx]["page"],
                'hreflang "%s" -> %s has no return tag from the target page'
                % (code, href[:80]))
            continue
        reciprocal += 1
        mine = self_codes.get(idx)
        if mine and not (codes & mine):
            add(advisories, "R4", "return_code_mismatch", rows[idx]["page"],
                'hreflang "%s" -> %s is returned by the target under %s, but '
                "this page declares itself as %s"
                % (code, href[:80], "/".join(sorted(codes)),
                   "/".join(sorted(mine))))

    # ---- x-default laws (X1-X3) ----
    for idx, row in enumerate(rows):
        xdef = [href for _i, code, _t, href in edges
                if _i == idx and code == X_DEFAULT]
        if not row["alternates"]:
            continue
        if not xdef:
            add(advisories, "X1", "xdefault_missing", row["page"],
                "page declares alternates but no x-default fallback")
            continue
        target = identity(xdef[0])
        if target not in by_identity:
            add(findings, "X2", "xdefault_unresolved", row["page"],
                "x-default -> %s resolves to no audited page" % xdef[0][:90])
            continue  # an unresolved fallback is X2; X3 would just repeat it
        # X3 compares against the LANGUAGE alternates only — the x-default
        # edge itself is in ``declared`` and would always self-satisfy.
        if target not in lang_targets.get(idx, set()):
            add(advisories, "X3", "xdefault_outside_set", row["page"],
                "x-default -> %s is not one of this page's own alternates"
                % xdef[0][:90])

    # ---- clusters (union-find over resolved edges) ----
    parent = list(range(len(rows)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for idx, code, target, _href in edges:
        if code == X_DEFAULT:
            continue
        tgt = by_identity.get(target)
        if tgt is not None:
            a, b = find(idx), find(tgt)
            if a != b:
                parent[max(a, b)] = min(a, b)
    clusters: Dict[int, List[int]] = {}
    for idx in range(len(rows)):
        clusters.setdefault(find(idx), []).append(idx)

    for members in clusters.values():
        if len(members) < 2:
            continue
        xdefs: Dict[str, List[str]] = {}
        sets: Dict[Tuple[str, ...], List[str]] = {}
        for idx in members:
            row = rows[idx]
            x = sorted({identity(h) for i, c, _t, h in edges
                        if i == idx and c == X_DEFAULT and h})
            if x:  # a page with no x-default is X1, not a cluster split
                xdefs.setdefault(tuple(x), []).append(row["page"])
            sets.setdefault(tuple(sorted(declared.get(idx, set()))),
                           []).append(row["page"])
        if len(xdefs) > 1:
            for pages in xdefs.values():
                for page in pages:
                    add(findings, "X4", "xdefault_cluster_split", page,
                        "cluster of %d pages declares %d different x-default "
                        "targets" % (len(members), len(xdefs)))
        if len(sets) > 1:
            for pages in sets.values():
                for page in pages:
                    add(advisories, "X5", "alternate_set_drift", page,
                        "cluster of %d pages declares %d different alternate "
                        "sets" % (len(members), len(sets)))

    for row in rows:
        row["findings"] = sorted({f["rule"] for f in findings
                                  if f["page"] == row["page"]})
        row["advisories"] = sorted({a["rule"] for a in advisories
                                    if a["page"] == row["page"]})
        row.pop("alternates", None)
        row.pop("_abs", None)

    def dedup(bucket: List[Dict[str, str]]) -> List[Dict[str, str]]:
        seen: Set[Tuple[str, str, str]] = set()
        out: List[Dict[str, str]] = []
        for it in bucket:
            key = (it["rule"], it["page"], it["detail"])
            if key not in seen:
                seen.add(key)
                out.append(it)
        return out

    findings = dedup(findings)
    advisories = dedup(advisories)
    findings.sort(key=lambda f: (f["rule"], f["page"], f["detail"]))
    advisories.sort(key=lambda a: (a["rule"], a["page"], a["detail"]))

    return {
        "schema": OUT_SCHEMA,
        "base": base,
        "roots": labels,
        "census": {
            "pages": len(rows),
            "pages_with_alternates": sum(1 for r in rows if r["codes"]),
            "distinct_codes": sum(len(r["codes"]) for r in rows),
            "resolved_edges": sum(1 for _i, c, t, _h in edges
                                  if c != X_DEFAULT and t in by_identity),
            "reciprocal_edges": reciprocal,
            "clusters": len(clusters),
            "findings": len(findings),
            "advisories": len(advisories),
        },
        "pages": rows,
        "findings": findings,
        "advisories": advisories,
    }


def render_md(payload: Dict[str, Any]) -> str:
    c = payload["census"]
    out = ["# Portfolio hreflang reciprocity & x-default audit", ""]
    out.append("- roots: %s | pages: %d | findings: %d | advisories: %d"
               % (", ".join(payload["roots"]) or "(explicit pages)",
                  c["pages"], c["findings"], c["advisories"]))
    out.append("- base: `%s` | pages with alternates: %d | clusters: %d"
               % (payload["base"], c["pages_with_alternates"], c["clusters"]))
    out.append("- resolved edges: %d | reciprocal: %d"
               % (c["resolved_edges"], c["reciprocal_edges"]))
    out.append("")
    out.append("## Pages")
    out.append("")
    out.append("| page | identity | codes | findings | advisories |")
    out.append("| --- | --- | --- | --- | --- |")
    for p in payload["pages"]:
        out.append("| %s | %s | %s | %s | %s |" % (
            p["page"].replace("|", "\\|"),
            (p["identity"] or "—").replace("|", "\\|")[:90],
            ", ".join(p["codes"]) or "—",
            ", ".join(p["findings"]) or "—",
            ", ".join(p["advisories"]) or "—"))
    out.append("")
    for title, bucket in (("Findings", payload["findings"]),
                          ("Advisories (rc-neutral)", payload["advisories"])):
        if not bucket:
            continue
        out.append("## %s" % title)
        out.append("")
        for f in bucket:
            out.append("- `%s` [%s] %s — %s"
                       % (f["rule"], f["kind"], f["page"], f["detail"]))
        out.append("")
    return "\n".join(out) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--root", action="append", dest="roots", default=[],
                    help="directory to sweep for *.html (repeatable; "
                         "default: site)")
    ap.add_argument("--page", action="append", dest="pages", default=[],
                    help="explicit HTML file (repeatable)")
    ap.add_argument("--base", default=DEFAULT_BASE,
                    help="site base URL used for the identity fallback")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)
    repo = Path(args.repo)
    if not repo.is_dir():
        print("INPUT-LAW: repo root is not a directory: %s" % repo,
              file=sys.stderr)
        return 2
    base = args.base if args.base.endswith("/") else args.base + "/"
    if not base.lower().startswith("https://"):
        print("INPUT-LAW: --base must be an https:// URL: %s" % args.base,
              file=sys.stderr)
        return 2
    roots = args.roots or ([] if args.pages else [DEFAULT_ROOT])
    try:
        payload = audit(repo, roots, args.pages, base)
    except ValueError as exc:
        print("INPUT-LAW: %s" % exc, file=sys.stderr)
        return 2
    md = render_md(payload)
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1, sort_keys=True) + "\n",
            encoding="utf-8")
    if args.json:
        print(json.dumps(payload, indent=1, sort_keys=True))
    else:
        sys.stdout.write(md)
    return 1 if payload["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
