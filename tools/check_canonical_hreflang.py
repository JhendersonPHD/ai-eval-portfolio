#!/usr/bin/env python3
"""FT5 W368 — portfolio canonical-link & hreflang symmetry checker CLI (HTML -> MD).

Parses a CORPUS of HTML pages and checks the three link-symmetry families:

  1. canonical tags are present, unique, and https://
  2. trailing-slash usage is consistent per logical path corpus-wide
     (minority variant flagged; tie prefers the trailing-slash style)
  3. hreflang alternates are bidirectional — every A->B declaration has a
     matching B->A declaration with the SAME language code (one-directional
     hreflang is ignored by Google) — and every target resolves inside the
     corpus.

Laws (findings, rc-affecting):
  C1  canonical_missing          page has no <link rel=canonical>
  C2  canonical_not_https        canonical href is not an https:// URL
  C3  canonical_multiple         page declares more than one canonical
  S1  trailing_slash_conflict    a logical path is referenced with both
                                 slash variants; the minority variant is
                                 flagged (majority wins; tie -> slash style)
  H1  hreflang_missing_attrs     hreflang tag lacks href or has an empty
                                 hreflang code
  H2  hreflang_asymmetric        A declares hreflang code c -> B but B
                                 lacks a c -> A back-link
  H3  hreflang_target_unresolved hreflang target resolves to no corpus page
  H4  hreflang_duplicate_code    hreflang code declared twice on one page

Advisory (rc-neutral):
  A1  hreflang_xdefault_missing  page has hreflang alternates but no
                                 x-default entry

Census (9 exact keys): pages_total, canonical_present, canonical_https,
hreflang_tags, hreflang_symmetric_pairs, hreflang_asymmetric_pairs,
slash_conflicts, findings, advisories.

Result dict siblings: schema, census, findings, advisories, by_law,
by_code, rc (1 if findings else 0). Exit codes: 0 clean, 1 findings,
2 unreadable file. NO CLOCK — output is byte-stable.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
REPORTS_DIR = REPO_ROOT / "reports"

SCHEMA = "l3-portfolio/canonical-hreflang/v1"


def _dedup_sorted(items):
    seen = set()
    out = []
    for it in sorted(items, key=lambda d: (d["page"], d["law"], d["line"],
                                           d["stat"], d["detail"])):
        key = (it["page"], it["law"], it["line"], it["stat"], it["detail"])
        if key in seen:
            continue
        seen.add(key)
        out.append(it)
    return out


def _f(law, line, page, detail, stat=""):
    return {"law": law, "line": line, "stat": stat, "detail": detail,
            "page": page}


def _scheme(u):
    return urlsplit(u or "").scheme.lower()


def _norm_path(path):
    """Trailing-slash-insensitive path key ('' -> '/', '/x//' -> '/x')."""
    if not path:
        return "/"
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/") or "/"
    return path


def _split(u):
    """(host, slashless path) for a URL-ish string; '' host when relative."""
    parts = urlsplit(u or "")
    return (parts.netloc or "").lower(), _norm_path(parts.path)


def _is_internal(href, hosts):
    """Site-relative, corpus-host, or protocol-relative -> internal."""
    if href.startswith("//"):
        return _split(href)[0] in hosts
    if href.startswith("/"):
        return True
    return bool(_split(href)[0]) and _split(href)[0] in hosts


class _LinkCollector(HTMLParser):
    """Collect canonical/hreflang link tags, anchors, and the <head> line."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.head_line = 1
        self.canonicals = []  # (href, line)
        self.hreflangs = []   # (code, href, line)
        self.anchors = []     # (href, line)

    def handle_starttag(self, tag, attrs):
        line = self.getpos()[0]
        a = dict(attrs)
        if tag == "head":
            self.head_line = line
        elif tag == "link":
            rel = (a.get("rel") or "").lower().split()
            if "canonical" in rel:
                self.canonicals.append((a.get("href"), line))
            if "hreflang" in a:
                self.hreflangs.append((a.get("hreflang"), a.get("href"),
                                       line))
        elif tag == "a":
            if a.get("href") is not None:
                self.anchors.append((a["href"], line))


def _parse_page(name, text):
    p = _LinkCollector()
    p.feed(text)
    p.close()
    return {"name": name, "head_line": p.head_line,
            "canonicals": p.canonicals, "hreflangs": p.hreflangs,
            "anchors": p.anchors}


def check(pages):
    """Audit a corpus. ``pages`` is a list of ``(name, html_text)`` tuples."""
    parsed = [_parse_page(name, text) for name, text in pages]
    findings = []
    advisories = []

    hosts = {h for pg in parsed
             for h in [_split(href)[0] for href, _ in pg["canonicals"]] if h}

    # ---- page identities (first canonical per page) + C1/C2/C3 ----
    page_ids = []
    for pg in parsed:
        ident = None
        for href, line in pg["canonicals"]:
            if ident is None:
                ident = _split(href)
            if _scheme(href) != "https":
                findings.append(_f("C2", line, pg["name"],
                                   "canonical %s is not https"
                                   % (href or "(empty)"),
                                   stat=href or ""))
        if not pg["canonicals"]:
            findings.append(_f("C1", pg["head_line"], pg["name"],
                               "page declares no <link rel=canonical>"))
        for href, line in pg["canonicals"][1:]:
            findings.append(_f("C3", line, pg["name"],
                               "second canonical %s" % (href or "(empty)"),
                               stat=href or ""))
        page_ids.append(ident)

    # ---- hreflang entries: H1 validity, H4 duplicates, pair records ----
    valid_entries = {}  # page idx -> [(code, target_key)]
    pairs = []          # (page idx, code, target_key, line, href)
    for idx, pg in enumerate(parsed):
        entries = []
        seen_codes = Counter()
        for code, href, line in pg["hreflangs"]:
            if code is None or not code.strip() or not href or not href.strip():
                findings.append(_f("H1", line, pg["name"],
                                   "hreflang tag missing href or empty code "
                                   "(code=%r href=%r)" % (code, href),
                                   stat=href or (code or "")))
                continue
            code_l = code.strip().lower()
            seen_codes[code_l] += 1
            if seen_codes[code_l] > 1:
                findings.append(_f("H4", line, pg["name"],
                                   'hreflang code "%s" declared more than '
                                   "once on one page" % code_l,
                                   stat=code_l))
            tkey = _split(href)
            entries.append((code_l, tkey))
            pairs.append((idx, code_l, tkey, line, href))
        valid_entries[idx] = entries

    # ---- H2/H3 symmetry ----
    identities = {}
    for idx, ident in enumerate(page_ids):
        if ident is not None:
            identities.setdefault(ident, idx)
    symmetric = asymmetric = 0
    for idx, code_l, tkey, line, href in pairs:
        target = identities.get(tkey)
        if target is None:
            findings.append(_f("H3", line, pg_name := parsed[idx]["name"],
                               'hreflang "%s" -> %s resolves to no corpus '
                               "page" % (code_l, href), stat=href))
            continue
        pid = page_ids[idx]
        if any(c == code_l and tk == pid for c, tk in valid_entries[target]):
            symmetric += 1
        else:
            asymmetric += 1
            findings.append(_f("H2", line, parsed[idx]["name"],
                               'hreflang "%s" -> %s lacks a "%s" back-link '
                               "from the target page" % (code_l, href,
                                                         code_l),
                               stat=href))
    # ---- A1 advisory ----
    for idx, pg in enumerate(parsed):
        codes = {c for c, _ in valid_entries[idx]}
        if codes and "x-default" not in codes:
            advisories.append(_f("A1", pg["head_line"], pg["name"],
                                 "hreflang alternates present but no "
                                 "x-default entry"))

    # ---- S1 trailing-slash consistency across every internal reference ----
    refs = []  # (page idx, line, href, has_slash)
    for idx, pg in enumerate(parsed):
        for href, line in pg["canonicals"]:
            _p = urlsplit(href or "").path
            refs.append((idx, line, href,
                         _p.endswith("/") and len(_p) > 1))
        for code, href, line in pg["hreflangs"]:
            if href and href.strip():
                refs.append((idx, line, href,
                             urlsplit(href).path.endswith("/")
                             and len(urlsplit(href).path) > 1))
        for href, line in pg["anchors"]:
            if _is_internal(href, hosts):
                refs.append((idx, line, href,
                             urlsplit(href).path.endswith("/")
                             and len(urlsplit(href).path) > 1))

    variant_map = {}  # (host, slashless path) -> occurrences
    for idx, line, href, has_slash in refs:
        host, path = _split(href)
        if not host:
            if len(hosts) == 1:
                host = next(iter(hosts))
            else:
                continue  # unresolvable host -> outside the S1 census
        variant_map.setdefault((host, path), []).append(
            (idx, line, href, has_slash))

    slash_conflicts = 0
    for _key, occ in variant_map.items():
        slash = sum(1 for o in occ if o[3])
        bare = len(occ) - slash
        if slash == 0 or bare == 0:
            continue
        slash_conflicts += 1
        minority_has_slash = slash < bare  # tie -> slash style wins
        host, path = _key
        for idx, line, href, has_slash in occ:
            if has_slash == minority_has_slash:
                findings.append(_f(
                    "S1", line, parsed[idx]["name"],
                    "trailing-slash minority variant of https://%s%s "
                    "(%d slash-suffixed vs %d bare refs)"
                    % (host, path, slash, bare),
                    stat=href))

    findings = _dedup_sorted(findings)
    advisories = _dedup_sorted(advisories)
    by_law = Counter(f["law"] for f in findings)
    by_code = Counter(f["stat"] for f in findings if f["stat"])

    return {
        "schema": SCHEMA,
        "census": {
            "pages_total": len(parsed),
            "canonical_present": sum(1 for pg in parsed if pg["canonicals"]),
            "canonical_https": sum(
                1 for pg in parsed
                if pg["canonicals"]
                and _scheme(pg["canonicals"][0][0]) == "https"),
            "hreflang_tags": sum(len(pg["hreflangs"]) for pg in parsed),
            "hreflang_symmetric_pairs": symmetric,
            "hreflang_asymmetric_pairs": asymmetric,
            "slash_conflicts": slash_conflicts,
            "findings": len(findings),
            "advisories": len(advisories),
        },
        "findings": findings,
        "advisories": advisories,
        "by_law": dict(by_law),
        "by_code": dict(by_code),
        "_page_index": [
            {"name": pg["name"], "head_line": pg["head_line"],
             "canonical": (pg["canonicals"][0][0]
                           if pg["canonicals"] else None),
             "hreflang_tags": len(pg["hreflangs"])}
            for pg in parsed
        ],
        "rc": 1 if findings else 0,
    }


def _clean_payload(result):
    return {k: v for k, v in result.items() if not k.startswith("_")}


def render_md(result: dict, sources) -> str:
    c = result["census"]
    out = [
        "# Canonical & Hreflang Audit",
        "",
        "- Sources: %s" % ", ".join(sources),
        "- Schema: %s" % result["schema"],
        "- Census: pages_total=%d, canonical_present=%d, canonical_https=%d, "
        "hreflang_tags=%d, hreflang_symmetric_pairs=%d, "
        "hreflang_asymmetric_pairs=%d, slash_conflicts=%d, findings=%d, "
        "advisories=%d"
        % (c["pages_total"], c["canonical_present"], c["canonical_https"],
           c["hreflang_tags"], c["hreflang_symmetric_pairs"],
           c["hreflang_asymmetric_pairs"], c["slash_conflicts"],
           c["findings"], c["advisories"]),
        "",
    ]
    out.append("## Pages")
    out.append("")
    pidx = result.get("_page_index", [])
    if pidx:
        out.extend("- **%s** — canonical %s | %d hreflang tag(s)"
                   % (p["name"], p["canonical"] or "-", p["hreflang_tags"])
                   for p in pidx)
    else:
        out.append("- none")
    out.append("")
    out.append("## Findings (laws)")
    out.append("")
    if result["findings"]:
        out.extend("- %s @ L%d (%s)%s: %s"
                   % (f["law"], f["line"], f["page"],
                      (" stat %s" % f["stat"]) if f["stat"] else "",
                      f["detail"])
                   for f in result["findings"])
    else:
        out.append("- none")
    out.append("")
    out.append("## Advisories (rc-neutral)")
    out.append("")
    if result["advisories"]:
        out.extend("- %s @ L%d (%s)%s: %s"
                   % (a["law"], a["line"], a["page"],
                      (" stat %s" % a["stat"]) if a["stat"] else "",
                      a["detail"])
                   for a in result["advisories"])
    else:
        out.append("- none")
    out.append("")
    out.append("Verdict: %d finding(s), %d advisory(ies) - rc %d"
               % (len(result["findings"]), len(result["advisories"]),
                  result["rc"]))
    out.append("")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="check_canonical_hreflang.py",
        description="Check canonical links, trailing-slash consistency, and "
                    "bidirectional hreflang symmetry across a corpus of HTML "
                    "pages, rendering the audit as Markdown (HTML -> MD).")
    ap.add_argument("html_files", nargs="+",
                    help="HTML pages forming the audited corpus")
    ap.add_argument("--json", action="store_true",
                    help="print the full result as JSON on stdout")
    ap.add_argument("--md", action="store_true",
                    help="write reports/canonical-hreflang-audit.{md,json}")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the human summary on stdout")
    args = ap.parse_args(argv)

    pages = []
    for fp in args.html_files:
        try:
            text = Path(fp).read_text(encoding="utf-8")
        except OSError as exc:
            print("check_canonical_hreflang: %s" % exc, file=sys.stderr)
            return 2
        pages.append((fp, text))

    result = check(pages)

    if args.md:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        (REPORTS_DIR / "canonical-hreflang-audit.md").write_text(
            render_md(result, [p[0] for p in pages]), encoding="utf-8")
        (REPORTS_DIR / "canonical-hreflang-audit.json").write_text(
            json.dumps(_clean_payload(result), indent=2) + "\n",
            encoding="utf-8")

    if args.json:
        print(json.dumps(_clean_payload(result), indent=2))
    elif not args.quiet:
        c = result["census"]
        print("pages_total=%d canonical_present=%d canonical_https=%d "
              "hreflang_tags=%d symmetric_pairs=%d asymmetric_pairs=%d "
              "slash_conflicts=%d findings=%d advisories=%d"
              % (c["pages_total"], c["canonical_present"],
                 c["canonical_https"], c["hreflang_tags"],
                 c["hreflang_symmetric_pairs"],
                 c["hreflang_asymmetric_pairs"], c["slash_conflicts"],
                 c["findings"], c["advisories"]))
        for f in result["findings"][:40]:
            print("  %s @ L%d (%s)%s: %s"
                  % (f["law"], f["line"], f["page"],
                     (" stat %s" % f["stat"]) if f["stat"] else "",
                     f["detail"]))
        for a in result["advisories"][:40]:
            print("  (advisory) %s @ L%d (%s): %s"
                  % (a["law"], a["line"], a["page"], a["detail"]))

    return result["rc"]


if __name__ == "__main__":
    raise SystemExit(main())