#!/usr/bin/env python3
"""canonical_policy_lint_cli.py — canonical TAG policy conformance linter.

Wave 510 of neon_1_ci_portfolio (mm4_ci_portfolio), 2026-12-29. Read-only,
pure stdlib, fully offline, NO clock: two runs over one corpus are
byte-identical.

WHAT THIS ASKS THAT NO SIBLING ASKS
-----------------------------------
The repo has SIX canonical tools (this is the deliberate seventh; every law
below was checked against the other six before it was written):

  * scripts/check_seo_meta.py (W253) R1 — presence + host prefix + own-path
    equality, but the comparison is ``canon.rstrip("/") != expected.rstrip("/")``:
    it strips the trailing slash off BOTH sides, so the trailing-slash AXIS IS
    STRUCTURALLY INVISIBLE there. Its regex also requires a quoted
    ``rel="canonical"``, so a commented-out tag counts as a real one.
  * scripts/canonical_url_audit_cli.py (W264) K1-K7 — presence / https /
    multiplicity / cross-page COLLISION / own-path / target existence /
    query-fragment. It strips comments and parses attributes properly (best
    incumbent) but its normalisation is explicit that "path percent-encoding is
    left as authored", so ``/a%20b`` and ``/a b`` are two different canonicals
    to K4 — an encoding collision passes it clean. It never records where in
    the document the tag sits, and it collapses http / relative /
    protocol-relative into ONE non-https law (K2) even though they need
    different fixes.
  * tools/check_canonical_hreflang.py (W368) C1-C3 / S1 / H1-H4 — S1 is a
    trailing-slash MINORITY CENSUS over every internal reference (canonical +
    hreflang + ANCHORS), majority-wins per referenced path. That is a
    consistency measure, not a policy check: a site that is 51/49 wrong is
    reported as 49 wrong, and a canonical that agrees with the anchors but
    disagrees with the declared site grammar is invisible.
  * scripts/check_robots_canonical.py (W342) R1-R4 — robots.txt lines +
    canonical HOST inequality (string compare, quoted regex).
  * scripts/check_canonical_https_consistency.py (W210) C1/C2/A1/A2 —
    CROSS-CHANNEL identity (canonical vs og:url vs sitemap <loc> vs feed).
    Needs all four channels; a bare HTML fixture corpus cannot be audited.
  * tools/portfolio_canonical_link_cli.py (W384) G-laws — canonical GRAPH
    walk (chains, cycles, terminal nodes). Needs a resolvable edge set.
  * tools/canonical_host_lint.py (W194) — a JSONL *fetch trace*, not HTML.

The unowned failure mode is the one that ships silently during a template
rewrite: a canonical tag that is **in the wrong part of the document**, or
whose **trailing-slash / scheme spelling disagrees with the site's own
published grammar**, or that is **inert because it is commented out** while
two regex-based incumbents still score it as present. All three are properties
of the tag itself, need no sitemap, no og:url, no feed, no crawl trace and no
cross-page graph — so this linter runs on a bare folder of HTML fixtures.

GROUNDING (fetched/verified this wave, cited not invented)
---------------------------------------------------------
https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls
  "The `rel=\"canonical\"` link element is only accepted if it appears in the
  `<head>` section of the HTML" — hence P1. Same doc: good example
  ``https://www.example.com/dresses/green/green-dress.html``, bad example
  ``/dresses/green/green-dress.html`` (relative) — hence H2 is an ADVISORY, not
  an error; and "Only works for HTML pages, not for files such as PDF. In such
  cases, you can use the rel=canonical HTTP header" — hence D1.
https://developers.google.com/search/blog/2010/04/to-slash-or-not-to-slash.html
  ``/x`` and ``/x/`` are two distinct resources — hence S1 is an ERROR, not a
  style note (constant reused from W194/W210).
https://html.spec.whatwg.org/multipage/semantics.html (link types are a
  space-separated set; interior metadata) + WHATWG syntax page for unquoted
  attribute values — hence the tokenizer here handles quoted, single-quoted
  and unquoted attributes, and a ``rel`` token list.

LAWS (schema l3-portfolio/canonical-policy-lint/v1)
---------------------------------------------------
ERROR (moves rc to 1):
  P1 canonical_outside_head   a canonical link tag whose byte offset is after
                              ``</head>`` / inside ``<body>``. Google ignores
                              it: the page is uncanonicalised while the source
                              looks correct.
  S1 slash_policy_violation   the canonical's own path disagrees with the
                              trailing-slash POLICY (``--slash-policy
                              never|always|infer``; infer = corpus majority,
                              tie -> never). The site root ``/`` is exempt:
                              it is the collapsed directory form, not a slash
                              variant. File-extension paths (``/x.html``) are
                              the ``never`` form.
  H1 canonical_http_scheme    an ABSOLUTE canonical whose scheme is ``http`` on
                              the expected host: the page is served over https
                              and announces a different URL than the one the
                              crawler holds. Split out from H2 because the fix
                              is a 4-character typo, not a rewrite.
  E1 canonical_encoding_collision  two DIFFERENT pages whose canonicals become
                              identical after percent-decode + host/scheme
                              case-fold + default-port drop (``/a%20b`` vs
                              ``/a b``; ``/%41x`` vs ``/Ax``). K4's
                              "as-authored" normalisation lets this through.
  X1 canonical_commented_out  the page's ONLY canonical declaration lives
                              inside ``<!-- -->``. The page has no canonical;
                              W253 R1 and W342 R3 score it as having one
                              because their regexes run comment-blind.

ADVISORY (never moves rc unless --strict-advisories):
  H2 canonical_not_absolute   relative or protocol-relative canonical. Legal
                              HTML, discouraged by Google; fix differs from H1.
  D1 canonical_non_html_target  canonical targets a non-HTML extension
                              (.pdf/.png/.zip/.mp4/...): the link element is
                              ignored there; an HTTP header is the mechanism.

DELIBERATE SKIPS (owned elsewhere or a legitimate published choice; pinned by
test_design_skips_do_not_produce_findings):
  * presence / multiplicity / collision-as-authored / own-path equality /
    target-on-disk existence / query+fragment / canonical chains / hreflang /
    og:url / sitemap-channel parity / robots.txt lines -> W253, W264, W342,
    W368, W210, W384, W194 as itemised above.
  * a page with no canonical at all: W253 R1 + W264 K1 + W368 C1 own it.
  * deliberate cross-domain canonicals (syndication) are NOT an error here;
    only the scheme and the slash spelling are judged.
  * ``index.html`` -> ``/`` collapsing: W210 A1 + W264 K5 own the collapsed
    directory form; the root exception above is only an exemption, never a law.

Exit codes (fail-closed, W262 builder convention):
  0 clean (or advisory-only without --strict-advisories)
  1 any ERROR, or --strict-advisories with >=1 advisory
  2 input law: no --root/--files, --root not a directory, zero HTML pages
    selected, --base not an https:// origin, bad --slash-policy value
  3 protected prefix (ZWork / Probate / koopa backup) — checked BEFORE
    existence, so refusal does not leak whether a path exists

CLI:
  canonical_policy_lint_cli.py [--root DIR ...] [--files PATH ...]
      [--base https://jonathonhendersonphd.com]
      [--slash-policy infer|never|always] [--strict-advisories]
      [--json-out FILE] [--md-out FILE] [--quiet]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from html import unescape
from pathlib import Path
from urllib.parse import unquote, urlsplit

SCHEMA = "l3-portfolio/canonical-policy-lint/v1"
DEFAULT_BASE = "https://jonathonhendersonphd.com"
PROTECTED_PREFIXES = ("/home/jonathon/ZWork", "/home/jonathon/Probate",
                      "koopa:/mnt/backup")
HTML_EXT = (".html", ".htm")

ERROR_LAWS = ("P1", "S1", "H1", "E1", "X1")
LAW_ORDER = ["P1", "S1", "H1", "E1", "X1", "H2", "D1"]
LAW_TITLE = {
    "P1": "canonical outside <head> (ignored by Google)",
    "S1": "trailing-slash policy violation",
    "H1": "canonical announces http://",
    "E1": "canonical collides after percent-decode normalisation",
    "X1": "only canonical on page is commented out",
    "H2": "canonical is relative / protocol-relative",
    "D1": "canonical targets a non-HTML resource",
}
NON_HTML_EXT = (".pdf", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp",
                ".zip", ".mp4", ".webm", ".mov", ".txt", ".xml", ".json",
                ".csv", ".docx", ".epub", ".rar")
POLICY_SLASH = ("infer", "never", "always")

_LINK_RE = re.compile(r"<link\b[^>]*>", re.I | re.S)
_ATTR_RE = re.compile(r"""([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*"""
                      r"""("[^"]*"|'[^']*'|[^\s>]+)""")
_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_HEAD_CLOSE_RE = re.compile(r"</head\s*>", re.I)
_BODY_OPEN_RE = re.compile(r"<body\b", re.I)
_WS_RE = re.compile(r"\s+")


def _protected(path: str) -> bool:
    ap = os.path.abspath(os.path.expanduser(path)) if not path.startswith(
        "koopa:") else path
    return any(ap == p or ap.startswith(p + "/") or path.startswith(p)
               for p in PROTECTED_PREFIXES)


def parse_link_tags(text: str):
    """Every <link ...> tag: (start_offset, rel_tokens, attrs, raw_tag).

    Tokenizer strips comments for CONTENT purposes but records each tag's
    offset in the ORIGINAL text, so commented-out declarations stay visible
    (X1) while their href can never satisfy a real canonical (the engine
    treats them as inert). rel is matched as a space-separated token list per
    the HTML spec, case-insensitively; quoted, single-quoted and unquoted
    attribute values all parse.
    """
    out = []
    for m in _LINK_RE.finditer(text):
        tag = m.group(0)
        attrs = {}
        for am in _ATTR_RE.finditer(tag):
            attrs[am.group(1).lower()] = am.group(2).strip("\"'")
        rel = _WS_RE.split(attrs.get("rel", "").strip().lower())
        rel = [r for r in rel if r]
        out.append((m.start(), rel, attrs, tag))
    return out


def commented_spans(text: str):
    return [(m.start(), m.end()) for m in _COMMENT_RE.finditer(text)]


def in_comment(off: int, spans) -> bool:
    return any(a <= off < b for a, b in spans)


def head_cut(text: str):
    """Byte offset where <head> stops, or None if the document has no marker.

    Uses the earlier of ``</head>`` and ``<body``; comments are stripped first
    so a commented-out ``</head>`` cannot move the boundary.
    """
    clean = _COMMENT_RE.sub(lambda m: " " * len(m.group(0)), text)
    ends = []
    for rx in (_HEAD_CLOSE_RE, _BODY_OPEN_RE):
        m = rx.search(clean)
        if m:
            ends.append(m.start())
    return min(ends) if ends else None


def normalise(url: str, base_host: str):
    """(scheme, host, path) for an absolute http(s) URL, else None.

    scheme+host lowercased, default port dropped, path percent-DECODED (the
    deliberate difference from W264's "as authored" normalisation, and the
    whole reason E1 exists). Returning None for anything that is not a
    fetchable http(s) document URL is what lets the caller split relative /
    protocol-relative (H2) from a wrong-scheme target (H1); a tuple with an
    empty host would instead be swallowed by the cross-host skip below.
    """
    sp = urlsplit(url)
    scheme = (sp.scheme or "").lower()
    if scheme not in ("http", "https") or not sp.netloc:
        return None
    host = sp.netloc.lower()
    if ":" in host:
        name, _, port = host.rpartition(":")
        if port in ("", "80", "443"):
            host = name
    # entity-decode first (an HTML parser would), then percent-decode:
    # so `&amp;#37;20` and `%26` normalise the way a crawler sees them.
    path = unquote(unescape(sp.path or "") or "/")
    return (scheme, host, path)


def own_path(rel_from_root: str) -> str:
    """The page's own path under the site grammar: index.html collapses to
    the directory root; every other file keeps its name."""
    p = "/" + rel_from_root.replace("\\", "/").lstrip("/")
    if p.endswith("/index.html"):
        return p[: -len("index.html")]
    return p


def slash_form(path: str):
    """'root' | 'bare' | 'slash' for a canonical path. Root ('/') is exempt
    from the policy: it is the collapsed directory form, not a variant."""
    if path in ("", "/"):
        return "root"
    return "slash" if path.endswith("/") else "bare"


def expected_form(policy: str, inferred: str) -> str:
    return policy if policy in ("never", "always") else inferred


def extract_canonicals(text: str, host: str):
    """One parse of a page: (live (offset,href) list, commented count,
    same-host entries as (normalised_path, authored_href)).

    Shared by the census pass and the per-page lint so the two can never
    drift on what counts as a live canonical declaration. The AUTHORED
    spelling is carried next to the normalised one because E1 is exactly the
    gap between the two: a pair that is identical after percent-decode but
    different as written. Dropping the authored form here silently kills E1.
    """
    spans = commented_spans(text)
    live, commented, entries = [], 0, []
    for off, rel_tokens, attrs, _tag in parse_link_tags(text):
        if "canonical" not in rel_tokens:
            continue
        href = attrs.get("href")
        if href is None:
            continue  # a canonical link with no href has nothing to lint
        if in_comment(off, spans):
            commented += 1
            continue
        live.append((off, href))
        n = normalise(href, host)
        if n and n[1] == host:
            entries.append((n[2], href))
    return live, commented, entries


def lint_page(rel: str, own: str, text: str, base: str, policy_form: str):
    """Findings for one page + its canonical census entries.

    Returns (findings, canonical_paths) where canonical_paths are the LIVE
    (uncommented) same-host absolute canonical paths that participate in the
    trailing-slash policy census.
    """
    host = urlsplit(base).netloc.lower()
    cut = head_cut(text)
    live, commented, entries = extract_canonicals(text, host)
    findings = []
    if not live and commented:
        findings.append({
            "law": "X1", "file": rel,
            "detail": "page's only rel=canonical declaration(s) (%d) sit "
                      "inside an HTML comment; the page is uncanonicalised "
                      "and comment-blind regex linters score it as clean"
                      % commented})
    paths = []
    for off, href in live:
        # Placement first: Google accepts the element only inside <head>, and
        # that is a property of the tag's position, independent of what its
        # href says. Checking it here (rather than at the foot of the loop)
        # is what stops a relative or odd-scheme canonical in <body> from
        # escaping P1 through a `continue`.
        if cut is not None and off >= cut:
            findings.append({
                "law": "P1", "file": rel,
                "detail": "canonical tag at byte %d is at or after the "
                          "</head>/<body> boundary (offset %d): Google "
                          "accepts rel=canonical only inside <head>"
                          % (off, cut)})
        norm = normalise(href, host)
        if norm is None:
            sp = urlsplit(href)
            if sp.scheme and sp.scheme.lower() not in ("http", "https"):
                # a mailto:/data:/ftp: canonical is not a deferred absolute
                # URL, it is a wrong target: same fix as H1 (re-point it).
                findings.append({
                    "law": "H1", "file": rel,
                    "detail": "canonical href %r uses scheme %r, which is not "
                              "an http(s) document URL at all; rel=canonical "
                              "can only name a fetchable page"
                              % (href[:80], sp.scheme[:16])})
                continue
            kind = ("protocol-relative" if href.strip().startswith("//")
                    else "relative")
            findings.append({
                "law": "H2", "file": rel,
                "detail": "canonical href %r is %s; Google recommends an "
                          "absolute URL (legal HTML, so advisory)"
                          % (href[:80], kind)})
            continue
        scheme, chost, path = norm
        if chost != host:
            continue  # deliberate cross-domain canonical = syndication, not
            # this linter's business (W210 C1 owns cross-channel origin fork)
        paths.append(path)
        if scheme == "http":
            findings.append({
                "law": "H1", "file": rel,
                "detail": "canonical %r announces http:// on the site's own "
                          "host; the page is served over https, so the tag "
                          "names a URL the crawler never holds" % href[:90]})
        if path.lower().endswith(NON_HTML_EXT):
            findings.append({
                "law": "D1", "file": rel,
                "detail": "canonical targets %r: rel=canonical is ignored for "
                          "non-HTML resources (Google: use the Link: "
                          "rel=canonical HTTP header there)" % path[-50:]})
        form = slash_form(path)
        # 'never' => the bare form is correct, 'always' => trailing slash.
        want = "slash" if policy_form == "always" else "bare"
        if form != "root" and form != want:
            findings.append({
                "law": "S1", "file": rel,
                "detail": "canonical path %r is %r but the site slash policy "
                          "is '%s' (own page path %r is %r)"
                          % (path[:70], "trailing-slash" if form == "slash"
                             else "bare", policy_form, own[-40:],
                             slash_form(own))})
    return findings, paths


def pick_pages(roots, files):
    """[(label, path, own_path)] — deterministic, collision-safe.

    ``label`` is what a finding reports as the file; ``own_path`` is the page's
    URL path under the site grammar (index.html collapsed to the directory
    root), computed at SELECTION time so it stays correct for --files entries
    whose label is a full path. Two roots that hold the same relative name get
    distinct labels ("<root>/<rel>") instead of silently overwriting each
    other - the failure mode a name-only label has.
    """
    seen, rows = set(), []
    multi = len(roots) > 1
    for r in roots:
        rp = Path(r)
        if not rp.is_dir():
            raise ValueError("--root is not a directory: %s" % r)
        tag = rp.name or str(r)
        for p in sorted(rp.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in HTML_EXT:
                continue
            if any(part.startswith(".") for part in p.relative_to(rp).parts):
                continue
            key = str(p.resolve())
            if key in seen:
                continue
            seen.add(key)
            rel = p.relative_to(rp).as_posix()
            label = "%s/%s" % (tag, rel) if multi else rel
            rows.append((label, p, own_path(rel)))
    for f in files:
        p = Path(f)
        if not p.is_file():
            raise ValueError("--files entry does not exist: %s" % f)
        key = str(p.resolve())
        if key in seen:
            continue
        seen.add(key)
        # an explicitly-passed path keeps its own spelling as the label (no
        # name filter: fixtures are often named alpha.html/clean.html)
        rows.append((str(p), p, "/" + p.name))
    labels = {}
    for row in rows:
        labels[row[0]] = labels.get(row[0], 0) + 1
    if any(n > 1 for n in labels.values()):
        fixed, used = [], set()
        for label, p, own in rows:
            new = label
            if labels[label] > 1:
                new = "%s/%s" % (p.parent.name, label)
                i = 2
                while new in used:
                    new = "%s/%s#%d" % (p.parent.name, label, i)
                    i += 1
            used.add(new)
            fixed.append((new, p, own))
        rows = fixed
    rows.sort(key=lambda t: t[0])
    return rows


def render_md(doc: dict) -> str:
    L = []
    L.append("# Canonical tag policy lint — `%s`" % doc["schema"])
    L.append("")
    L.append("Base: `%s` · slash policy: **%s** (%s) · strict advisories: %s"
             % (doc["base"], doc["policy_effective"], doc["policy_requested"],
                "yes" if doc["strict_advisories"] else "no"))
    L.append("")
    L.append("|pages|canonicals (live)|commented-out|errors|advisories|rc|")
    L.append("|---:|---:|---:|---:|---:|---:|")
    L.append("|%d|%d|%d|%d|%d|%d|" % (
        doc["page_count"], doc["canonical_count"], doc["commented_count"],
        doc["error_count"], doc["advisory_count"], doc["exit_code"]))
    L.append("")
    L.append("## Law counts")
    L.append("")
    L.append("|law|severity|title|count|")
    L.append("|---|---|---|---:|")
    for law in LAW_ORDER:
        n = doc["law_counts"].get(law, 0)
        if not n:
            continue
        L.append("|`%s`|%s|%s|%d|" % (law, "ERROR" if law in ERROR_LAWS
                                      else "ADVISORY", LAW_TITLE[law], n))
    if not any(doc["law_counts"].values()):
        L.append("|—|—|no law fired|0|")
    L.append("")
    if doc["findings"]:
        L.append("## Findings")
        L.append("")
        L.append("|law|sev|file|detail|")
        L.append("|---|---|---|---|")
        for f in doc["findings"]:
            L.append("|`%s`|%s|`%s`|%s|" % (
                f["law"], f["severity"], f["file"],
                f["detail"].replace("|", "\\|")))
        L.append("")
    L.append("## Slash grammar census")
    L.append("")
    L.append("bare=%d · trailing-slash=%d · root=%d" % (
        doc["census"]["bare"], doc["census"]["slash"], doc["census"]["root"]))
    L.append("")
    L.append("## Sources linted")
    L.append("")
    for s in doc["sources"]:
        L.append("* `%s` (%d canonicals)" % (s["file"], s["canonicals"]))
    L.append("")
    L.append("Grounding: https://developers.google.com/search/docs/"
             "crawling-indexing/consolidate-duplicate-urls · "
             "https://developers.google.com/search/blog/2010/04/"
             "to-slash-or-not-to-slash.html")
    L.append("")
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="canonical_policy_lint_cli.py",
        description="Offline canonical-tag policy conformance linter.")
    ap.add_argument("--root", action="append", default=[],
                    metavar="DIR", help="directory to rglob for *.html "
                    "(repeatable)")
    ap.add_argument("--files", action="append", default=[], nargs="*",
                    metavar="PATH", help="explicit page(s); no name filter "
                    "applies (appendable)")
    ap.add_argument("--base", default=DEFAULT_BASE,
                    help="expected canonical origin (default %(default)s)")
    ap.add_argument("--slash-policy", default="infer",
                    choices=list(POLICY_SLASH),
                    help="never|always|infer (infer = corpus majority, "
                         "tie -> never)")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories move the exit code to 1")
    ap.add_argument("--json-out", metavar="FILE", help="write the JSON report")
    ap.add_argument("--md-out", metavar="FILE", help="write the Markdown "
                    "report")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the human-readable stdout line")
    args = ap.parse_args(argv)

    # --files is appendable with nargs='*', so a group arrives as a list;
    # flatten FIRST, otherwise the guard stringifies "['/…/ZWork/x.html']"
    # and lets a protected path through unnoticed.
    files = [f for group in args.files for f in (
        group if isinstance(group, list) else [group])]
    # rc 3 BEFORE any existence check: refusal must not leak whether a path
    # is there.
    for p in list(args.root) + files:
        if _protected(str(p)):
            sys.stderr.write("refused: %s is under a protected prefix "
                             "(read-only historical record)\n" % p)
            return 3

    bsp = urlsplit(args.base)
    if bsp.scheme != "https" or not bsp.netloc:
        sys.stderr.write("error: --base must be an https:// origin, got %r\n"
                         % args.base)
        return 2
    if not args.root and not files:
        sys.stderr.write("error: nothing to lint — pass --root DIR or "
                         "--files PATH\n")
        return 2

    try:
        picked = pick_pages(args.root, files)
    except ValueError as exc:
        sys.stderr.write("error: %s\n" % exc)
        return 2
    if not picked:
        sys.stderr.write("error: zero HTML pages selected (--root / --files)\n")
        return 2

    texts = []
    for label, path, own in picked:
        try:
            texts.append((label, own, path.read_text(encoding="utf-8",
                                                     errors="replace")))
        except OSError as exc:
            sys.stderr.write("error: cannot read %s: %s\n" % (path, exc))
            return 2

    # ---- pass 1: collect live canonical paths for the infer census --------
    per_page = []
    all_paths = []
    commented_total = 0
    base_host = urlsplit(args.base).netloc.lower()
    for label, own, text in texts:
        live, commented, entries = extract_canonicals(text, base_host)
        commented_total += commented
        all_paths.extend(p for p, _ in entries)
        per_page.append((label, own, text, len(live), entries))

    bare = sum(1 for p in all_paths if slash_form(p) == "bare")
    slash = sum(1 for p in all_paths if slash_form(p) == "slash")
    root = sum(1 for p in all_paths if slash_form(p) == "root")
    if args.slash_policy in ("never", "always"):
        effective, reason = args.slash_policy, "explicit flag"
    elif bare == slash == 0:
        effective, reason = "never", "no same-host absolute canonicals"
    elif bare == slash:
        effective, reason = "never", "tie in corpus (bare=%d, slash=%d)" % (
            bare, slash)
    else:
        effective = "bare" if bare > slash else "slash"
        effective = "never" if effective == "bare" else "always"
        reason = "corpus majority (bare=%d, trailing-slash=%d)" % (bare, slash)

    findings = []
    canonical_total = 0
    src_counts = {}
    for label, own, text, live, _paths in per_page:
        fs, _ = lint_page(label, own, text, args.base, effective)
        canonical_total += live
        src_counts[label] = live
        findings.extend(fs)


    # ---- E1: encoding-normalised collision across DIFFERENT pages ---------
    # Group on the DECODED path, then prove the authored spellings differ.
    # Grouping on the decoded path alone would fire on a genuine duplicate
    # canonical (W264 K4's finding); requiring two distinct authored strings
    # is what keeps the two linters from reporting the same fact twice.
    by_norm = {}
    for label, _own, _text, _live, entries in per_page:
        for path, href in entries:
            by_norm.setdefault(path.lower(), []).append((label, href))
    for key, hits in sorted(by_norm.items()):
        owners = {lbl for lbl, _ in hits}
        authored = {h for _, h in hits}
        if len(owners) < 2 or len(authored) < 2:
            continue
        findings.append({
            "law": "E1", "file": "; ".join(sorted(owners)),
            "detail": "pages declare distinct-as-authored canonicals %r that "
                      "collapse to ONE normalised URL %r after percent-decode "
                      "+ case-fold — one of the two pages is being "
                      "canonicalised away and W264's as-authored K4 cannot "
                      "see it" % (sorted(authored)[:4], key)})

    sev = lambda law: "ERROR" if law in ERROR_LAWS else "ADVISORY"  # noqa: E731
    for f in findings:
        f["severity"] = sev(f["law"])
    findings.sort(key=lambda f: (f["law"] not in ERROR_LAWS,
                                 LAW_ORDER.index(f["law"]),
                                 f["file"], f["detail"]))

    law_counts = {law: 0 for law in LAW_ORDER}
    for f in findings:
        law_counts[f["law"]] += 1
    error_count = sum(1 for f in findings if f["severity"] == "ERROR")
    advisory_count = len(findings) - error_count
    rc = 0
    if error_count or (args.strict_advisories and advisory_count):
        rc = 1

    doc = {
        "schema": SCHEMA,
        "base": args.base,
        "policy_requested": args.slash_policy,
        "policy_effective": effective,
        "policy_reason": reason,
        "strict_advisories": bool(args.strict_advisories),
        "page_count": len(picked),
        "canonical_count": canonical_total,
        "commented_count": commented_total,
        "error_count": error_count,
        "advisory_count": advisory_count,
        "law_counts": law_counts,
        "census": {"bare": bare, "slash": slash, "root": root},
        "exit_code": rc,
        "findings": [{"law": f["law"], "severity": f["severity"],
                      "file": f["file"], "detail": f["detail"]}
                     for f in findings],
        "sources": [{"file": k, "canonicals": v}
                    for k, v in sorted(src_counts.items())],
    }
    blob = json.dumps(doc, indent=2, sort_keys=True) + "\n"

    if args.json_out:
        if _protected(args.json_out):
            sys.stderr.write("refused: --json-out under a protected prefix\n")
            return 3
        Path(args.json_out).write_text(blob, encoding="utf-8")
    if args.md_out:
        if _protected(args.md_out):
            sys.stderr.write("refused: --md-out under a protected prefix\n")
            return 3
        Path(args.md_out).write_text(render_md(doc), encoding="utf-8")
    if not args.quiet:
        print("canonical policy lint: %d pages, %d live canonicals, "
              "%d commented-out, policy=%s (%s), %d ERROR, %d ADVISORY -> "
              "rc %d" % (doc["page_count"], doc["canonical_count"],
                         doc["commented_count"], effective, reason,
                         error_count, advisory_count, rc))
        for f in findings:
            print("  %s %s [%s] %s: %s" % (f["severity"][0], f["law"],
                                           f["severity"], f["file"],
                                           f["detail"]))
    if args.json_out or args.md_out:
        print("wrote: " + " ".join(
            x for x in (args.json_out, args.md_out) if x))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
