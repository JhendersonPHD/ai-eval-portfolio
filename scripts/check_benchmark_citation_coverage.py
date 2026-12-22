#!/usr/bin/env python3
"""check_benchmark_citation_coverage.py — case-study benchmark citation
coverage table CLI (MD -> MD).

Summarizes, across the case-study Markdown drafts (``case-studies/*.md``),
every NUMERIC METRIC CLAIM against its CITED SOURCE LINKS and renders a
per-file coverage table (MD report) plus a machine payload (JSON).

Distinct from the existing surfaces: ``tools/extract_citations.py`` +
``tools/citation_grounding_matrix.py`` ground RAG-study citations;
``scripts/check_case_study_sections.py`` checks section presence;
``scripts/check_benchmark_schema.py`` / ``check_benchmark_seed_repro.py``
check the runs/ JSON artifacts. This module is the COVERAGE TABLE:
claims <-> citations per draft, with broken-link and stale-artifact
fail-closed findings.

Claim law (deterministic, documented — bare integers and one-decimal
numbers are excluded as too noisy for prose drafts):
  pct        ``91.7%`` — percentage with optional decimals.
  fraction   ``40/40`` — n/m ratio (recall-style counts).
  multiplier ``19.5×`` or ``29x`` — speedup/capacity multipliers.
  decimal    ``0.7843`` — score with >= 2 fractional digits.

Citation law: a markdown link ``[text](target)`` (optional title) or a
bare ``http(s)://`` URL. Targets classify as internal (relative path —
resolved against the citing file's directory and existence-checked on
disk), external (http/https), or anchor-only (``#...``). A claim is
COVERED when a citation link appears on the claim's line or within
``--citation-window`` lines (default 3) of it.

Findings (fail-closed, each carries file + line):
  no_citations          file has claims but zero citation links.
  broken_internal_link  internal markdown target missing on disk.
  zero_claims           file has no numeric claims at all.
  artifact_path_missing header ``**Artifact path:**`` run dir absent.
  root_missing          the case-studies root does not exist.

Coverage invariant per file: ``covered <= claims`` and
``coverage_pct = 100 * covered / claims`` (6-dp round). Findings and
per-file rows are deterministically SORTED (kind, file, line) so two
runs on one root are byte-identical.

Payload schema: l3-portfolio/benchmark-citation-coverage/v1
Exit codes: 0 = clean, 2 = findings (including an unreadable root).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/benchmark-citation-coverage/v1"
DEFAULT_ROOT = Path(__file__).resolve().parent.parent / "case-studies"
DEFAULT_CITATION_WINDOW = 3

_CLAIM_RES: List[Tuple[str, re.Pattern]] = [
    ("pct", re.compile(r"\b\d+(?:\.\d+)?%")),
    ("fraction", re.compile(r"\b\d+/\d+\b")),
    ("multiplier", re.compile(r"\b\d+(?:\.\d+)?(?:×|x\b)")),
    ("decimal", re.compile(r"\b\d+\.\d{2,}\b")),
]
# A decimal that is also a pct/fraction/multiplier match must not double-count.
_LINK_RE = re.compile(r"\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_BARE_URL_RE = re.compile(r"(?<!\()\bhttps?://[^\s)\]>,]+")
_ARTIFACT_RE = re.compile(r"\*\*Artifact path:?\*\*\s*`?([^`\n]+?)`?\s*$", re.M)


def _dedup_claims(line: str) -> List[Dict[str, Any]]:
    """All claim matches on one line, deduplicated by (kind, text, span)."""
    claims: List[Dict[str, Any]] = []
    seen_spans: List[Tuple[int, int]] = []
    for kind, rx in _CLAIM_RES:
        for m in rx.finditer(line):
            span = m.span()
            # skip if this span is already inside a richer match (pct wins
            # over decimal for "91.7%"; fraction wins over both parts)
            if any(s <= span[0] and span[1] <= e for s, e in seen_spans):
                continue
            seen_spans.append(span)
            claims.append({"kind": kind, "text": m.group(0)})
    return claims


def extract_claims(text: str) -> List[Dict[str, Any]]:
    """Numeric metric claims with 1-based line numbers (file order)."""
    out: List[Dict[str, Any]] = []
    for i, line in enumerate(text.splitlines(), start=1):
        for c in _dedup_claims(line):
            out.append({"line": i, **c})
    return out


def extract_links(text: str) -> List[Dict[str, Any]]:
    """Markdown + bare-URL citations with 1-based line numbers."""
    out: List[Dict[str, Any]] = []
    for i, line in enumerate(text.splitlines(), start=1):
        for m in _LINK_RE.finditer(line):
            out.append({"line": i, "target": m.group(2), "style": "markdown"})
        for m in _BARE_URL_RE.finditer(line):
            target = m.group(0).rstrip(".,;:")
            if not any(l["target"] == target and l["line"] == i for l in out):
                out.append({"line": i, "target": target, "style": "bare"})
    return out


def _classify(target: str) -> str:
    if target.startswith("#"):
        return "anchor"
    if re.match(r"^https?://", target):
        return "external"
    return "internal"


def audit_file(path: Path, root: Path,
               citation_window: int) -> Dict[str, Any]:
    """One case-study draft -> claims, citations, coverage, findings."""
    text = path.read_text(encoding="utf-8")
    claims = extract_claims(text)
    links = extract_links(text)
    file_dir = path.parent

    finding_rows: List[Dict[str, Any]] = []
    internal = external = anchor = 0
    broken: List[str] = []
    for ln in links:
        cls = _classify(ln["target"])
        if cls == "internal":
            internal += 1
            rel = ln["target"].split("#", 1)[0]
            if rel and not (file_dir / rel).exists():
                broken.append(ln["target"])
                finding_rows.append({
                    "kind": "broken_internal_link", "file": str(path),
                    "line": ln["line"],
                    "detail": "internal target missing: " + ln["target"]})
        elif cls == "external":
            external += 1
        else:
            anchor += 1

    # coverage: a citation link within the window (same line included)
    covered = 0
    link_lines = sorted({ln["line"] for ln in links})
    for c in claims:
        if any(abs(ll - c["line"]) <= citation_window for ll in link_lines):
            covered += 1

    if claims and not links:
        finding_rows.append({"kind": "no_citations", "file": str(path),
                             "line": claims[0]["line"],
                             "detail": "%d claims, zero citation links"
                                       % len(claims)})
    if not claims:
        finding_rows.append({"kind": "zero_claims", "file": str(path),
                             "line": 1, "detail": "no numeric metric claims"})

    m = _ARTIFACT_RE.search(text)
    artifact_path = None
    if m:
        artifact_path = m.group(1).strip()
        if not artifact_path.startswith(("http://", "https://")):
            # Header convention: repo-root-relative (`runs/<slug>/`), but
            # accept draft-dir-relative too — existence in EITHER passes.
            exists = ((file_dir / artifact_path).exists()
                      or (root.parent / artifact_path).exists())
            if not exists:
                finding_rows.append({
                    "kind": "artifact_path_missing", "file": str(path),
                    "line": text[:m.start()].count("\n") + 1,
                    "detail": "artifact path absent: " + artifact_path})

    finding_rows.sort(key=lambda f: (f["kind"], f["file"], f["line"]))
    return {
        "path": str(path),
        "claims": len(claims),
        "citations": len(links),
        "covered": covered,
        "coverage_pct": round(100.0 * covered / len(claims), 6) if claims else 0.0,
        "internal_links": internal,
        "external_links": external,
        "anchor_links": anchor,
        "broken_internal": sorted(broken),
        "artifact_path": artifact_path,
        "findings": finding_rows,
    }


def build_payload(root: Path, citation_window: int) -> Dict[str, Any]:
    root = Path(root)
    if not root.is_dir():
        return {"schema": SCHEMA, "root": str(root), "clean": False,
                "findings": [{"kind": "root_missing", "file": str(root),
                              "line": 0,
                              "detail": "case-studies root not a directory"}],
                "summary": _summary([]), "files": []}
    paths = sorted(root.glob("*.md"))
    files = [audit_file(p, root, citation_window) for p in paths]
    findings = [f for row in files for f in row["findings"]]
    findings.sort(key=lambda f: (f["kind"], f["file"], f["line"]))
    return {"schema": SCHEMA, "root": str(root), "clean": not findings,
            "findings": findings, "summary": _summary(files), "files": files}


def _summary(files: List[Dict[str, Any]]) -> Dict[str, Any]:
    claims = sum(f["claims"] for f in files)
    citations = sum(f["citations"] for f in files)
    covered = sum(f["covered"] for f in files)
    return {
        "file_count": len(files),
        "claim_count": claims,
        "citation_count": citations,
        "covered_claims": covered,
        "coverage_pct": round(100.0 * covered / claims, 6) if claims else 0.0,
        "internal_links": sum(f["internal_links"] for f in files),
        "external_links": sum(f["external_links"] for f in files),
        "broken_internal": sum(len(f["broken_internal"]) for f in files),
        "files_zero_claims": sum(1 for f in files if f["claims"] == 0),
        "files_zero_citations": sum(1 for f in files if f["citations"] == 0),
    }


def render_md(payload: Dict[str, Any]) -> str:
    s = payload["summary"]
    out: List[str] = []
    out.append("# Benchmark citation coverage — %s" % payload["root"])
    out.append("")
    out.append("- Schema: %s" % payload["schema"])
    out.append("- Result: %s" % ("CLEAN" if payload["clean"]
                                 else "%d findings" % len(payload["findings"])))
    out.append("- Files: %d | claims: %d | citations: %d | covered: %d "
               "(%.2f%%) | internal: %d | external: %d | broken: %d" %
               (s["file_count"], s["claim_count"], s["citation_count"],
                s["covered_claims"], s["coverage_pct"], s["internal_links"],
                s["external_links"], s["broken_internal"]))
    out.append("- Zero-claim files: %d | zero-citation files: %d" %
               (s["files_zero_claims"], s["files_zero_citations"]))
    out.append("")
    out.append("## Per-file coverage table")
    out.append("")
    out.append("| file | claims | citations | covered | cov% | "
               "internal | external | findings |")
    out.append("|------|-------:|----------:|--------:|-----:|"
               "---------:|---------:|--------:|")
    for f in payload["files"]:
        kinds = ",".join(sorted({x["kind"] for x in f["findings"]})) or "-"
        out.append("| %s | %d | %d | %d | %.2f | %d | %d | %s |" %
                   (Path(f["path"]).name, f["claims"], f["citations"],
                    f["covered"], f["coverage_pct"], f["internal_links"],
                    f["external_links"], kinds))
    out.append("")
    out.append("## Findings")
    out.append("")
    if not payload["findings"]:
        out.append("(none — every draft's metric claims cite a source)")
    else:
        for fnd in payload["findings"]:
            out.append("- **%s** @ %s:%d — %s" %
                       (fnd["kind"], Path(fnd["file"]).name, fnd["line"],
                        fnd["detail"]))
    out.append("")
    return "\n".join(out)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Case-study benchmark citation coverage table "
                    "(MD -> MD + JSON).")
    ap.add_argument("--root", default=str(DEFAULT_ROOT),
                    help="case-studies directory (default: repo case-studies/)")
    ap.add_argument("--citation-window", type=int,
                    default=DEFAULT_CITATION_WINDOW,
                    help="lines around a claim that may carry its citation "
                         "(default 3)")
    ap.add_argument("--md", default=None,
                    help="write the MD coverage table here (default: stdout)")
    ap.add_argument("--json", dest="json_out", default=None,
                    help="write the JSON payload here")
    args = ap.parse_args(argv)

    payload = build_payload(Path(args.root), args.citation_window)
    md = render_md(payload)
    if args.md:
        Path(args.md).write_text(md, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
    if not args.md:
        sys.stdout.write(md)
    return 0 if payload["clean"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
