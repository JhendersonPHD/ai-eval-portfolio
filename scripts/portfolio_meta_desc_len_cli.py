#!/usr/bin/env python3
"""portfolio_meta_desc_len_cli.py — meta-description MISSING / DUPLICATE /
OUT-OF-BAND gate over HTML pages (read-only, stdlib, deterministic).

Wave 284 (mm4_ci_portfolio; PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md).
The overhaul re-authors case-study and Deep Dive pages one by one, and each
rewrite touches the page's ``<meta name="description">`` — the one SERP
sentence the site controls. Before that authored pass starts, the lane needs
ONE gate that answers all three questions at once, per page: is the
description *there*, is it *shared* with another page, and is it inside the
70-160 character editorial band.

SCOPE / DIVERGENCE (stated so no law is double-owned). Meta description is
audited three times already, and none of the three is the three-in-one gate:

  * ``scripts/check_meta_description_bounds.py`` (W253-era) is the broad
    title+description findings tool: D1 missing, D2 empty, D3 >160, D4 <50,
    X1/X2 exact cross-page duplicates, X3/X4 near-duplicates (word-shingle
    Jaccard), G1/G2 og parity. Its description FLOOR is 50, not the 70 this
    directive bands; it sweeps ``site/`` findings per page and reports
    duplicates as per-page findings, never as GROUPS (shared text + member
    pages + each member's band status) — the view a rewrite pass needs to
    decide "which one page keeps this sentence".
  * ``scripts/page_meta_desc_len_cli.py`` (W263) owns the length BAND CENSUS
    (50/120/160 histogram, any roots, longest-first table, L5 duplicate
    TAGS within one page) — it is a measurement tool, never a gate, and has
    no cross-page duplicate axis at all.
  * ``../scripts/portfolio_meta_desc_len_cli.py`` (W276, OUTER repo) is the
    dedicated 70-160 length gate (E1/S1/L1/M1/X1, delta-to-band) — it has NO
    duplicate axis whatsoever, and lives outside the inner repo so an
    ``ai-eval-portfolio`` build cannot run it.

W284's niche: the first INNER tool gating all three axes together —
missing + cross-page duplicate + 70-160 band — with duplicates emitted as
GROUPS carrying each member's length and band status, so one report answers
both "fix the sentence" and "split the clone". Measurement is deliberately
IDENTICAL to W276 (first ``<meta name=description>`` in source order,
entity-decode -> whitespace-collapse -> strip, counted in code points), so
the two length reports can never disagree; run them side by side and S1/L1
findings match exactly, while P1 groups here are new surface.

GROUNDING (live-verified 2026-12-25): Google Search Central
(developers.google.com/search/docs/appearance/snippet) states there is NO
character limit on meta descriptions and that snippets are truncated to fit
device width — truncation is PIXEL-based (~920 px desktop / ~680 px mobile
in 2026 guides). The 70-160 band is therefore THIS PROJECT'S editorial
band, not a Google rule: it is enforced as exit status because the lane
chose it, and both edges are flags (``--min-chars`` / ``--max-chars``).

Reads only; never writes into a scanned root. Stdlib only; no network, no
wall clock — two runs over an unchanged tree are byte-identical.

Laws
----
E1 ``desc_blank``       error   tag present, 0 chars after normalisation.
S1 ``desc_short``       error   band length < ``--min-chars`` (default 70).
L1 ``desc_long``        error   band length > ``--max-chars`` (default 160).
M1 ``desc_missing``     warn    no ``<meta name=description>`` tag at all;
                                exit-neutral unless ``--fail-on-missing``.
P1 ``duplicate_group``  error   identical normalised description shared by
                                >= 2 pages — reported as one GROUP with each
                                member's char length + band status (the
                                rewrite work list).
P2 ``near_duplicate``   advisory  >= 2 pages whose descriptions shingle-
                                match at Jaccard >= ``--near-dup-threshold``
                                (default 0.85) but are not identical — the
                                template-clone signal; never gates unless
                                ``--strict-advisories`` promotes it.
X1 ``extra_tags``       advisory  >1 description tag in one page (first in
                                source order is measured, same as W276/W263).

Exit codes: 0 clean · 1 any error law fired (P2 under ``--strict-advisories``
also promotes to 1) · 2 InputLaw (--min-chars < 1, --min-chars >
--max-chars, --near-dup-threshold outside 0..1, --max-examples < 1, root not
a directory, no HTML pages matched, unreadable page, --out/--json-out inside
a scanned root, emitted page path absolute-or-home-leaking) · 3 SFW gate on
the emitted Markdown/JSON before any write.

Payload schema: l3-portfolio/meta-desc-len/v1
Usage:
    scripts/portfolio_meta_desc_len_cli.py [--root DIR]... [--exclude GLOB]...
        [--page REL]... [--min-chars 70] [--max-chars 160]
        [--near-dup-threshold 0.85] [--fail-on-missing] [--strict-advisories]
        [--top 15] [--max-examples 15] [--out MD] [--json-out JSON] [--quiet]
"""
from __future__ import annotations

import argparse
import fnmatch
import html
from html.parser import HTMLParser
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/meta-desc-len/v1"
DEFAULT_MIN = 70
DEFAULT_MAX = 160
DEFAULT_NEAR = 0.85

# html.parser (W276's method): attribute order, entities, and quotes,
# '&nbsp;' or '=>' INSIDE a content value never truncate the capture —
# a regex tag scan does (verified live on kappa-calculator.html).
_WS_RE = re.compile(r"\s+")
_WORD_RE = re.compile(r"[a-z0-9]+")

LAWS = {
    "E1": "desc_blank",
    "S1": "desc_short",
    "L1": "desc_long",
    "M1": "desc_missing",
    "P1": "duplicate_group",
    "P2": "near_duplicate",
    "X1": "extra_tags",
}


def norm(content: str) -> str:
    """Entity-decode -> collapse whitespace -> strip (identical to W276)."""
    return _WS_RE.sub(" ", html.unescape(content or "")).strip()


def extract_descs(text: str) -> List[Tuple[str, int]]:
    """All ``<meta name=description>`` contents in SOURCE ORDER as
    (raw_content, line_no) — same parser and attr keys as W276's
    ``_Page``, so the two tools' lengths are identical by construction."""
    hits: List[Tuple[str, int]] = []

    class _P(HTMLParser):
        def __init__(self) -> None:
            super().__init__(convert_charrefs=True)

        def handle_starttag(self, tag: str,
                            attrs: List[Tuple[str, Optional[str]]]) -> None:
            if tag.lower() != "meta":
                return
            a = {k.lower(): (v or "") for k, v in attrs}
            if a.get("name", "").strip().lower() == "description":
                hits.append((a.get("content", ""), self.getpos()[0]))

    _P().feed(text)
    return hits



def shingles(words: List[str]) -> set:
    """3-word shingles; short sentences fall back to the whole word list so
    a 2-word duplicate still scores 1.0 instead of zero shingles."""
    if len(words) < 3:
        return {tuple(words)} if words else set()
    return {tuple(words[i:i + 3]) for i in range(len(words) - 2)}


def jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return inter / len(a | b) if inter else 0.0


def band_of(n: int, lo: int, hi: int) -> str:
    if n == 0:
        return "blank"
    if n < lo:
        return "short"
    if n > hi:
        return "long"
    return "in-band"


def delta_to_band(n: int, lo: int, hi: int) -> int:
    """0 when in band; negative chars to ADD to reach lo; positive chars to
    CUT to reach hi (the rewrite work list unit)."""
    if n < lo:
        return n - lo
    if n > hi:
        return n - hi
    return 0


def discover_pages(roots: List[Path], excludes: List[str],
                   explicit: List[str]) -> Tuple[List[Tuple[str, Path]],
                                                 List[str]]:
    """(rel-path, path) sorted, deduped; rel = path relative to its root.
    Exclusion globs match the rel path (fnmatch) — directive pins."""
    out: Dict[str, Path] = {}
    skipped_excluded: List[str] = []
    if explicit:
        for rel in explicit:
            hit = None
            for root in roots:
                cand = root / rel
                if cand.is_file():
                    hit = cand
                    break
            if hit is None:
                raise InputLaw(f"InputLaw: --page {rel!r} not found under any "
                               f"--root")
            out[rel] = hit
        return sorted(out.items()), skipped_excluded
    for root in roots:
        for path in sorted(root.rglob("*.html")):
            rel = path.relative_to(root).as_posix()
            if any(fnmatch.fnmatch(rel, g) or fnmatch.fnmatch(
                    path.name, g) for g in excludes):
                skipped_excluded.append(rel)
                continue
            out[rel] = path
    return sorted(out.items()), skipped_excluded


class InputLaw(Exception):
    pass


def scan_page(rel: str, path: Path, lo: int, hi: int) -> Dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="replace")
    hits = extract_descs(text)
    rec: Dict[str, Any] = {"page": rel, "tags": len(hits)}
    if not hits:
        rec["norm"] = None
        rec["chars"] = None
        rec["band"] = "missing"
        rec["line"] = None
        return rec
    raw, line = hits[0]
    n = norm(raw)
    rec.update(norm=n, chars=len(n), band=band_of(len(n), lo, hi), line=line)
    return rec


def build_findings(records: List[Dict[str, Any]], lo: int, hi: int) -> List[Dict]:
    out: List[Dict] = []
    for r in records:
        if r["band"] == "missing":
            out.append({"law": "M1", "kind": LAWS["M1"], "severity": "warn",
                        "page": r["page"], "chars": None, "delta": None,
                        "detail": "no <meta name=description> tag"})
            continue
        if r["chars"] == 0:
            out.append({"law": "E1", "kind": LAWS["E1"], "severity": "error",
                        "page": r["page"], "chars": 0, "delta": None,
                        "detail": "description blank after normalisation"})
        elif r["band"] == "short":
            out.append({"law": "S1", "kind": LAWS["S1"], "severity": "error",
                        "page": r["page"], "chars": r["chars"],
                        "delta": delta_to_band(r["chars"], lo, hi),
                        "detail": f"{r['chars']} chars < {lo} "
                                  f"(add {-delta_to_band(r['chars'], lo, hi)})"})
        elif r["band"] == "long":
            out.append({"law": "L1", "kind": LAWS["L1"], "severity": "error",
                        "page": r["page"], "chars": r["chars"],
                        "delta": delta_to_band(r["chars"], lo, hi),
                        "detail": f"{r['chars']} chars > {hi} "
                                  f"(cut {delta_to_band(r['chars'], lo, hi)})"})
        if r["tags"] > 1:
            out.append({"law": "X1", "kind": LAWS["X1"], "severity": "advisory",
                        "page": r["page"], "chars": r["chars"], "delta": None,
                        "detail": f"{r['tags']} description tags; first "
                                  f"(L{r['line']}) measured"})
    return out


def build_groups(records: List[Dict[str, Any]], lo: int, hi: int,
                 threshold: float) -> Tuple[List[Dict], List[Dict]]:
    """(exact groups >=2 pages, near-dup pairs) — duplicates as GROUPS:
    shared text + every member's length/band, the W284 surface."""
    with_desc = [r for r in records if r["norm"]]
    by_norm: Dict[str, List[Dict]] = {}
    for r in with_desc:
        by_norm.setdefault(r["norm"], []).append(r)
    exact: List[Dict] = []
    for key in sorted(by_norm):
        members = by_norm[key]
        if len(members) < 2:
            continue
        exact.append({
            "kind": "exact", "chars": len(key),
            "band": band_of(len(key), lo, hi),
            "text": key, "line": members[0]["line"],
            "members": [{"page": m["page"], "chars": m["chars"],
                         "band": m["band"]} for m in members],
        })
    near: List[Dict] = []
    singles = [key for key in by_norm if len(by_norm[key]) == 1]
    sh = {key: shingles(_WORD_RE.findall(key.lower())) for key in singles}
    for i in range(len(singles)):
        for j in range(i + 1, len(singles)):
            a, b = singles[i], singles[j]
            sim = jaccard(sh[a], sh[b])
            if sim >= threshold:
                ra, rb = by_norm[a][0], by_norm[b][0]
                near.append({
                    "kind": "near", "similarity": round(sim, 4),
                    "pages": [ra["page"], rb["page"]],
                    "chars": [ra["chars"], rb["chars"]],
                    "text_a": a[:80], "text_b": b[:80],
                })
    near.sort(key=lambda g: (-g["similarity"], g["pages"][0]))
    return exact, near


def stats(vals: List[int]) -> Dict[str, Any]:
    if not vals:
        return {"n": 0}
    s = sorted(vals)
    mid = len(s) // 2
    med = s[mid] if len(s) % 2 else (s[mid - 1] + s[mid]) / 2
    return {"n": len(s), "min": s[0], "median": med,
            "mean": round(sum(s) / len(s), 1), "max": s[-1]}


def scan(roots: List[Path], excludes: List[str], pages: List[str],
         lo: int, hi: int, threshold: float,
         fail_missing: bool) -> Dict[str, Any]:
    found, skipped_excluded = discover_pages(roots, excludes, pages)
    if not found:
        raise InputLaw("InputLaw: no HTML pages matched the roots/pattern")
    records: List[Dict[str, Any]] = []
    for rel, path in found:
        try:
            records.append(scan_page(rel, path, lo, hi))
        except OSError as exc:
            raise InputLaw(f"InputLaw: unreadable page {rel}: {exc}") from exc
    findings = build_findings(records, lo, hi)
    exact, near = build_groups(records, lo, hi, threshold)
    for g in exact:
        for m in g["members"]:
            findings.append({"law": "P1", "kind": LAWS["P1"],
                             "severity": "error", "page": m["page"],
                             "chars": m["chars"], "delta": None,
                             "detail": f"shared with {len(g['members']) - 1} "
                                       f"other page(s): {g['text'][:60]!r}"})
    for g in near:
        for pg, ch in zip(g["pages"], g["chars"]):
            findings.append({"law": "P2", "kind": LAWS["P2"],
                             "severity": "advisory", "page": pg,
                             "chars": ch, "delta": None,
                             "detail": f"near-dup (Jaccard {g['similarity']}) "
                                       f"with the other member"})
    bands = {"missing": 0, "blank": 0, "short": 0, "in-band": 0, "long": 0}
    for r in records:
        bands[r["band"]] += 1
    counts = {c: sum(1 for f in findings if f["law"] == c)
              for c in ("E1", "S1", "L1", "M1", "P1", "P2", "X1")}
    errs = [f for f in findings if f["severity"] == "error"]
    warns = [f for f in findings if f["severity"] == "warn"]
    return {
        "schema": SCHEMA,
        "band": {"min_chars": lo, "max_chars": hi,
                 "near_dup_threshold": threshold,
                 "fail_on_missing": fail_missing},
        "pages": len(records),
        "skipped_excluded": len(skipped_excluded),
        "census": {**bands, "with_desc": len(records) - bands["missing"],
                   "stats": stats([r["chars"] for r in records
                                   if r["chars"]])},
        "counts": counts,
        "groups": exact,
        "near_groups": near,
        "findings": sorted(findings, key=lambda f: (f["law"], f["page"])),
        "errors": len(errs),
        "warnings": len(warns),
        "advisories": sum(1 for f in findings if f["severity"] == "advisory"),
        "gate_errors": len(errs) + (len(warns) if fail_missing else 0),
    }


def _safe_page(p: str) -> str:
    return not (p.startswith("/") or "~" in p or ".." in Path(p).parts)


def render_md(rep: Dict[str, Any], top: int, max_examples: int) -> str:
    lo, hi = rep["band"]["min_chars"], rep["band"]["max_chars"]
    c = rep["census"]
    ln: List[str] = [
        "# Meta description length + duplicate gate (W284)",
        "",
        f"Schema `{SCHEMA}` — band {lo}-{hi} chars (editorial, "
        f"developers.google.com/search/docs/appearance/snippet), first tag "
        f"per page, entity-decoded, code points. Pages: {rep['pages']} "
        f"(excluded {rep['skipped_excluded']}).",
        "",
        "## Band census",
        "",
        "| band | pages |",
        "|---|---|",
    ]
    for k in ("in-band", "short", "long", "blank", "missing"):
        ln.append(f"| {k} | {c[k]} |")
    if c["stats"].get("n"):
        st = c["stats"]
        ln += ["", f"Lengths (pages with text): min {st['min']} · median "
                   f"{st['median']} · mean {st['mean']} · max {st['max']}."]
    ln += ["", "## Duplicate groups (exact, shared by >= 2 pages)", ""]
    if not rep["groups"]:
        ln.append("None.")
    for g in rep["groups"][:max_examples]:
        ln.append(f"- **{len(g['members'])} pages**, {g['chars']} chars "
                  f"[{g['band']}]: {g['text'][:70]!r}")
        for m in g["members"]:
            ln.append(f"  - `{m['page']}` ({m['chars']} chars, {m['band']})")
    if len(rep["groups"]) > max_examples:
        ln.append(f"- … {len(rep['groups']) - max_examples} more group(s); "
                  f"full list in --json-out.")
    ln += ["", "## Near-duplicate pairs (advisory)", ""]
    if not rep["near_groups"]:
        ln.append("None.")
    for g in rep["near_groups"][:max_examples]:
        ln.append(f"- Jaccard {g['similarity']}: `{g['pages'][0]}` vs "
                  f"`{g['pages'][1]}`")
    if len(rep["near_groups"]) > max_examples:
        ln.append(f"- … {len(rep['near_groups']) - max_examples} more pair(s).")
    ln += ["", f"## Out-of-band / blank / missing (top {top}, longest first)",
           ""]
    rows = [f for f in rep["findings"] if f["law"] in ("E1", "S1", "L1", "M1")]
    rows.sort(key=lambda f: (-(f["chars"] or -1), f["page"]))
    if not rows:
        ln.append("None.")
    ln += ["| law | page | chars | delta | detail |", "|---|---|---|---|---|"]
    for f in rows[:top]:
        d = f["delta"]
        dtxt = "-" if d in (None, 0) else (f"+{d}" if d > 0 else str(d))
        ln.append(f"| {f['law']} | `{f['page']}` | {f['chars']} | {dtxt} | "
                  f"{f['detail'][:60]} |")
    if len(rows) > top:
        ln.append(f"\n… {len(rows) - top} more row(s) in --json-out.")
    verdict = ("GATE=FAIL" if rep["gate_errors"] else "GATE=PASS")
    ln += ["", f"VERDICT {verdict} errors={rep['errors']} "
               f"missing={rep['counts']['M1']}"
               f"{' (gated)' if rep['band']['fail_on_missing'] else ''} "
               f"P1={rep['counts']['P1']} S1={rep['counts']['S1']} "
               f"L1={rep['counts']['L1']} E1={rep['counts']['E1']} "
               f"P2={rep['counts']['P2']} X1={rep['counts']['X1']}"]
    return "\n".join(ln) + "\n"


SFW_RE = re.compile(
    r"(<script|javascript:|data:text/html|passwd|password\s*=|secret\s*=|"
    r"api[_-]?key|token\s*=|BEGIN [A-Z ]*PRIVATE KEY)", re.I)


def sfw_clean(rep: Dict[str, Any], md: str) -> bool:
    """No executable markup, no secret-looking text in emitted surfaces;
    every emitted page path relative and home-leak-free."""
    if SFW_RE.search(md):
        return False
    if SFW_RE.search(json.dumps(rep, default=str)):
        return False
    for f in rep["findings"]:
        if not _safe_page(f["page"]):
            return False
    return True


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="portfolio_meta_desc_len_cli",
        description="meta description missing/duplicate/out-of-band gate "
                    "(HTML -> MD/JSON, read-only)")
    here = Path(__file__).resolve().parent
    ap.add_argument("--root", action="append", default=None,
                    help="dir to sweep (repeatable; default <repo>/site)")
    ap.add_argument("--exclude", action="append", default=[],
                    help="glob matched against rel path or file name")
    ap.add_argument("--page", action="append", default=[],
                    help="explicit rel path under a root (repeatable)")
    ap.add_argument("--min-chars", type=int, default=DEFAULT_MIN)
    ap.add_argument("--max-chars", type=int, default=DEFAULT_MAX)
    ap.add_argument("--near-dup-threshold", type=float, default=DEFAULT_NEAR)
    ap.add_argument("--fail-on-missing", action="store_true",
                    help="M1 counts toward the gate exit code")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="P2 promotes to rc 1")
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--max-examples", type=int, default=15)
    ap.add_argument("--out", default=None, help="write Markdown here")
    ap.add_argument("--json-out", default=None, help="write JSON here")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress Markdown on stdout")
    args = ap.parse_args(argv)

    if args.min_chars < 1:
        print("InputLaw: --min-chars must be >= 1", file=sys.stderr)
        return 2
    if args.min_chars > args.max_chars:
        print("InputLaw: --min-chars exceeds --max-chars", file=sys.stderr)
        return 2
    if not 0.0 < args.near_dup_threshold <= 1.0:
        print("InputLaw: --near-dup-threshold must be in (0,1]",
              file=sys.stderr)
        return 2
    if args.top < 1 or args.max_examples < 1:
        print("InputLaw: --top and --max-examples must be >= 1",
              file=sys.stderr)
        return 2
    roots = [Path(r).resolve() for r in (args.root or [here.parent / "site"])]
    for root in roots:
        if not root.is_dir():
            print(f"InputLaw: --root {root} is not a directory",
                  file=sys.stderr)
            return 2
    for opt in (args.out, args.json_out):
        if opt:
            p = Path(opt).resolve()
            if any(p == r or r in p.parents for r in roots):
                print(f"InputLaw: refusing --out/--json-out inside a "
                      f"scanned root: {opt}", file=sys.stderr)
                return 2
    try:
        rep = scan(roots, args.exclude, args.page, args.min_chars,
                   args.max_chars, args.near_dup_threshold,
                   args.fail_on_missing)
    except InputLaw as exc:
        print(str(exc), file=sys.stderr)
        return 2

    md = render_md(rep, args.top, args.max_examples)
    if not sfw_clean(rep, md):
        print("SFW gate: refusing to emit report (path or content leak)",
              file=sys.stderr)
        return 3
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(rep, indent=1,
                                                  sort_keys=True,
                                                  default=str) + "\n",
                                       encoding="utf-8")
    if not args.quiet:
        sys.stdout.write(md)
    if rep["gate_errors"] > 0:
        return 1
    if args.strict_advisories and rep["counts"]["P2"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
