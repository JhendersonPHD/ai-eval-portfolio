#!/usr/bin/env python3
"""citation_grounding_report.py — claim-to-source grounding verifier (JSON -> MD).

Schema: l3-portfolio/citation-grounding-report/v1

    {
      "schema": "l3-portfolio/citation-grounding-report/v1",
      "title": "Agent answer grounding audit",
      "sources": [{"id": "S1", "text": "…", "url": "…"}],   # url optional
      "claims": [
        {"id": "C1", "sentence": "…",
         "citations": [{"source_id": "S1", "start": 0, "end": 18,
                        "quote": "…"}]}                      # quote optional
      ]
    }

The CLI verifies a synthetic claim-to-source mapping and renders ONE Markdown
report. Three things are checked, in this order:

  1. BROKEN SPAN INDICES  — every citation is classified; a citation is
     usable only when its `source_id` resolves, both indices are ints
     (bool rejected), `0 <= start < end <= len(source.text)`, the extracted
     span is not whitespace-only, and an optional `quote` reproduces the
     span byte-for-byte. Broken citations are FINDINGS, not fatal errors:
     the report still renders, and a broken citation contributes nothing to
     evidence, so it drags its claim's coverage down with it.
  2. UNSUPPORTED SENTENCES — a claim is `unsupported` when it has zero
     usable citations or zero lexical coverage; `partial` when coverage is
     above zero but below the full-support law (100.0%); `supported` only
     at full coverage with at least one usable citation. The report
     discloses the unsupported-sentence ratio (USR).
  3. COVERAGE PERCENTAGES — sentence coverage = share of the claim's
     alphanumeric tokens that appear (casefolded) in the union of its cited
     span texts; per-source coverage = share of a source's characters
     covered by the UNION of its cited spans (overlapping spans count once,
     never twice); corpus coverage = same union maths over the whole corpus.

Laws (all fail-closed; rc 2 means the spec itself is unusable):

  SCHEMA      top level must be a dict with schema == the string above.
  TITLE       non-empty string; `--title` overrides.
  SOURCES     list, >= 1 source; each a dict with non-empty `id` and
              non-empty `text`; optional `url` must be a string when present;
              ids unique (first-occurrence-wins is NOT the law here — a
              duplicate id is a violation, because a span would resolve
              ambiguously).
  CLAIMS      list, >= 1 claim; each a dict with non-empty unique `id` and a
              non-empty `sentence`; absent `citations` == zero citations
              (an uncited claim is the fabricated-claim case, and it is a
              FINDING, not a violation).
  FINDINGS    reported, never fatal: `span_not_object`,
              `span_unknown_source`, `span_not_integer` (bool is not an int
              here), `span_negative_index`, `span_inverted`,
              `span_out_of_range`, `span_empty_text`, `span_quote_mismatch`,
              `span_quote_not_string`, `unsupported_sentence`,
              `partial_sentence`. A citation is blamed ONCE (first failure
              wins). Findings sort by (kind, where, detail); claim and source
              rows stay in input order.
  REPEAT      the SAME (source_id, start, end) cited twice — on one claim or
              across claims — is counted ONCE in the envelope
              (`n_repeat_citations`) and once in the source's union coverage;
              it is reported, never silently dropped.
  rc          0 clean (zero findings) / 1 findings, report written /
              2 unusable spec (no report written) / 1 unreadable input file.

Disclosed divergence from tools/citation_grounding_matrix.py (wave 81):
that sibling scores a FIXED synthetic corpus with human gold labels
(precision / recall / F1 against gold passages). This tool scores an
ARBITRARY mapping a grader supplies, with no gold labels — support is
LEXICAL token overlap, not entailment, so a paraphrase that shares no token
reads as unsupported. That is the honest limit of a stdlib-only checker and
it is printed in the report's own footer.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

TOOLS = Path(__file__).resolve().parent
REPO = TOOLS.parent
SCHEMA = "l3-portfolio/citation-grounding-report/v1"
DEFAULT_INPUT = TOOLS / "citation_grounding_example.json"
DEFAULT_OUT = REPO / "runs" / "citation-grounding-report"
MD_NAME = "grounding_report.md"
JSON_NAME = "grounding_report.json"

# Alphanumeric tokens plus intra-word apostrophes ("don't" stays one token).
# Punctuation is stripped, digits kept, case folded.
TOKEN_RE = re.compile(r"[a-z0-9']+")

STATUS_SUPPORTED = "supported"
STATUS_PARTIAL = "partial"
STATUS_UNSUPPORTED = "unsupported"
FULL_SUPPORT_PCT = 100.0


def tokens(text: str) -> List[str]:
    return TOKEN_RE.findall(text.casefold())


def is_str(x: object) -> bool:
    return isinstance(x, str)


def is_int(x: object) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def is_num(x: object) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def pct(numerator: int, denominator: int) -> float:
    """Coverage percentage, rounded half-even to 2 dp (0 when empty)."""
    if denominator <= 0:
        return 0.0
    return round(numerator * 100.0 / denominator, 2)


def md_cell(text: str) -> str:
    """Markdown table-cell escape law: pipes escaped, newlines collapsed."""
    flat = " ".join(str(text).split())
    return flat.replace("|", "\\|")


def union_chars(spans: List[Tuple[int, int]]) -> int:
    """Characters covered by the UNION of half-open [start, end) spans."""
    if not spans:
        return 0
    total = 0
    cur_s, cur_e = sorted(spans)[0]
    for s, e in sorted(spans)[1:]:
        if s <= cur_e:
            cur_e = max(cur_e, e)
        else:
            total += cur_e - cur_s
            cur_s, cur_e = s, e
    return total + (cur_e - cur_s)


def relocatable(path: Path) -> Optional[str]:
    """Repo-root-relative spelling of *path* (leak law), else None."""
    try:
        return str(path.resolve().relative_to(REPO))
    except (ValueError, OSError):
        return None


# ---------------------------------------------------------------- validation


def parse_spec(doc: object, title: Optional[str]) -> Tuple[
        Dict[str, Any], List[Dict[str, Any]], List[Dict[str, str]]]:
    """Validate the spec. Returns (spec, violations, unused).

    `violations` are fatal (rc 2); every other problem is a finding.
    """
    viol: List[Dict[str, str]] = []

    def bad(kind: str, where: str, detail: str) -> None:
        viol.append({"kind": kind, "where": where, "detail": detail})

    if not isinstance(doc, dict):
        bad("schema", "$", "top level must be a JSON object")
        return {}, viol, []
    if doc.get("schema") != SCHEMA:
        bad("schema", "$", f"schema must be {SCHEMA}")
    resolved = title if is_str(title) and title.strip() else None
    if resolved is None:
        t = doc.get("title")
        if not is_str(t) or not t.strip():
            bad("title", "$", "title must be a non-empty string")
        else:
            resolved = t
    else:
        resolved = resolved.strip()

    raw_sources = doc.get("sources")
    if not isinstance(raw_sources, list) or not raw_sources:
        bad("sources", "$", "sources must be a non-empty list")
        raw_sources = []
    sources: List[Dict[str, Any]] = []
    by_id: Dict[str, str] = {}
    for i, s in enumerate(raw_sources):
        where = f"sources[{i}]"
        if not isinstance(s, dict):
            bad("source", where, "each source must be an object")
            continue
        sid = s.get("id")
        text = s.get("text")
        if not is_str(sid) or not sid.strip():
            bad("source_id", where, "id must be a non-empty string")
            sid = None
        else:
            sid = sid.strip()
            if sid in by_id:
                bad("duplicate_source_id", where, f"source id {sid!r} appears twice")
        if not is_str(text) or not text.strip():
            bad("source_text", where, "text must be a non-empty string")
            text = None
        url = s.get("url")
        if url is not None and not is_str(url):
            bad("source_url", where, "url must be a string when present")
        if sid is not None and text is not None:
            by_id[sid] = text
            sources.append({"id": sid, "text": text,
                            "url": url if is_str(url) else None})

    raw_claims = doc.get("claims")
    if not isinstance(raw_claims, list) or not raw_claims:
        bad("claims", "$", "claims must be a non-empty list")
        raw_claims = []
    claims: List[Dict[str, Any]] = []
    seen_ids = set()
    for i, c in enumerate(raw_claims):
        where = f"claims[{i}]"
        if not isinstance(c, dict):
            bad("claim", where, "each claim must be an object")
            continue
        cid = c.get("id")
        sentence = c.get("sentence")
        if not is_str(cid) or not cid.strip():
            bad("claim_id", where, "id must be a non-empty string")
            cid = None
        else:
            cid = cid.strip()
            if cid in seen_ids:
                bad("duplicate_claim_id", where, f"claim id {cid!r} appears twice")
        seen_ids.add(cid)
        if not is_str(sentence) or not sentence.strip():
            bad("sentence", where, "sentence must be a non-empty string")
            sentence = None
        cits = c.get("citations", [])
        if not isinstance(cits, list):
            bad("citations", where, "citations must be a list")
            cits = []
        claims.append({"id": cid, "sentence": sentence, "citations": cits,
                       "index": i})

    spec = {"title": resolved, "sources": sources, "by_id": by_id,
            "claims": claims}
    return spec, viol, []


def classify_citation(cit: object, by_id: Dict[str, str], where: str,
                      out: List[Dict[str, str]]) -> Optional[Tuple[str, str]]:
    """Return (source_id, excerpt) for a usable citation, else None.

    Every unusable citation appends one finding to *out* (first failure wins,
    so a citation is never blamed twice).
    """
    def finding(kind: str, detail: str) -> None:
        out.append({"kind": kind, "where": where, "detail": detail})

    if not isinstance(cit, dict):
        finding("span_not_object", "citation must be an object")
        return None
    sid = cit.get("source_id")
    if not is_str(sid) or not sid.strip():
        finding("span_unknown_source", f"source_id {sid!r} is missing or empty")
        return None
    sid = sid.strip()
    if sid not in by_id:
        finding("span_unknown_source", f"source id {sid!r} is not declared")
        return None
    start, end = cit.get("start"), cit.get("end")
    if not is_int(start) or not is_int(end):
        finding("span_not_integer",
                f"start/end must be ints (got {start!r}, {end!r}); bool is not an int here")
        return None
    text = by_id[sid]
    if start < 0 or end < 0:
        finding("span_negative_index", f"[{start}, {end}) on {sid!r} of length {len(text)}")
        return None
    if start >= end:
        finding("span_inverted", f"[{start}, {end}) on {sid!r}: start must be < end")
        return None
    if end > len(text):
        finding("span_out_of_range",
                f"[{start}, {end}) on {sid!r} of length {len(text)}: end exceeds the text")
        return None
    excerpt = text[start:end]
    if not excerpt.strip():
        finding("span_empty_text", f"[{start}, {end}) on {sid!r} is whitespace only")
        return None
    quote = cit.get("quote")
    if quote is not None:
        if not is_str(quote):
            finding("span_quote_not_string", "quote must be a string when present")
            return None
        if quote != excerpt:
            finding("span_quote_mismatch",
                    f"quote does not reproduce {sid!r}[{start}:{end}] byte-for-byte")
            return None
    return sid, excerpt


def verify(spec: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Score the spec. Returns (row-level detail, envelope)."""
    by_id: Dict[str, str] = spec["by_id"]
    findings: List[Dict[str, str]] = []
    claim_rows: List[Dict[str, Any]] = []
    seen: Set[Tuple[str, int, int]] = set()
    repeats = 0
    n_citations = 0
    n_valid = 0
    n_broken = 0
    all_spans: List[Tuple[str, int, int]] = []

    for claim in spec["claims"]:
        cid = claim["id"]
        sentence = claim["sentence"]
        cits = claim["citations"]
        n_citations += len(cits)
        evidence: List[str] = []
        broken = 0
        for j, cit in enumerate(cits):
            where = f"claims[{claim['index']}].citations[{j}]"
            hit = classify_citation(cit, by_id, where, findings)
            if hit is None:
                broken += 1
                continue
            sid, excerpt = hit
            key = (sid, cit["start"], cit["end"])
            if key in seen:
                repeats += 1
            seen.add(key)
            all_spans.append((cid, sid, cit["start"], cit["end"]))
            evidence.append(excerpt)
        n_valid += len(evidence)
        n_broken += broken

        claim_tokens = tokens(sentence) if sentence is not None else []
        evidence_tokens = {t for chunk in evidence for t in tokens(chunk)}
        total = len(claim_tokens)
        supported = sum(1 for t in claim_tokens if t in evidence_tokens) if total else 0
        coverage = pct(supported, total)
        if not evidence:
            status = STATUS_UNSUPPORTED
        elif supported == 0:
            status = STATUS_UNSUPPORTED
        elif coverage < FULL_SUPPORT_PCT:
            status = STATUS_PARTIAL
        else:
            status = STATUS_SUPPORTED
        sent_where = f"claims[{claim['index']}]"
        if status == STATUS_UNSUPPORTED:
            findings.append({
                "kind": "unsupported_sentence", "where": sent_where,
                "detail": f"claim {cid!r}: zero usable citations or zero "
                          f"coverage ({supported}/{total} tokens found in the "
                          f"cited evidence)"})
        elif status == STATUS_PARTIAL:
            findings.append({
                "kind": "partial_sentence", "where": sent_where,
                "detail": f"claim {cid!r}: {coverage:.2f}% covered — "
                          f"{total - supported} of {total} tokens are absent "
                          f"from the cited evidence"})
        claim_rows.append({
            "id": cid, "sentence": sentence, "status": status,
            "coverage_pct": coverage, "supported_tokens": supported,
            "total_tokens": total, "n_citations": len(cits),
            "n_valid_citations": len(evidence), "n_broken_citations": broken,
        })

    n_unsupported = sum(1 for r in claim_rows if r["status"] == STATUS_UNSUPPORTED)
    n_partial = sum(1 for r in claim_rows if r["status"] == STATUS_PARTIAL)
    n_supported = sum(1 for r in claim_rows if r["status"] == STATUS_SUPPORTED)
    n_claims = len(claim_rows)

    source_rows: List[Dict[str, Any]] = []
    covered_total = 0
    chars_total = 0
    for src in spec["sources"]:
        sid = src["id"]
        mine = [(st, en) for (_cid, sid_, st, en) in all_spans if sid_ == sid]
        covered = union_chars(mine)
        covered_total += covered
        chars_total += len(src["text"])
        source_rows.append({
            "id": sid, "chars": len(src["text"]), "covered_chars": covered,
            "coverage_pct": pct(covered, len(src["text"])),
            "claims_citing": len({cid_ for (cid_, sid_, _s, _e) in all_spans
                                  if sid_ == sid}),
        })

    mean_cov = round(sum(r["coverage_pct"] for r in claim_rows) / n_claims, 2) \
        if n_claims else 0.0
    findings.sort(key=lambda f: (f["kind"], str(f["where"]), f["detail"]))
    envelope: Dict[str, Any] = {
        "schema": SCHEMA,
        "title": spec["title"],
        "n_sources": len(spec["sources"]),
        "n_claims": n_claims,
        "n_citations": n_citations,
        "n_valid_citations": n_valid,
        "n_broken_citations": n_broken,
        "n_repeat_citations": repeats,
        "summary": {
            "supported": n_supported,
            "partial": n_partial,
            "unsupported": n_unsupported,
            "usr_pct": pct(n_unsupported, n_claims),
            "mean_sentence_coverage_pct": mean_cov,
            "corpus_coverage_pct": pct(covered_total, chars_total),
        },
        "claims": claim_rows,
        "sources": source_rows,
        "findings": findings,
        "rc": 0 if not findings else 1,
    }
    return {"claim_rows": claim_rows, "source_rows": source_rows,
            "spans": all_spans}, envelope


# ------------------------------------------------------------------- render


def render_markdown(env: Dict[str, Any]) -> str:
    s = env["summary"]
    out: List[str] = []
    a = out.append
    a(f"# {md_cell(env['title'])}")
    a("")
    a(f"_{env['n_claims']} claims · {env['n_sources']} sources · "
      f"{env['n_citations']} citations · schema `{SCHEMA}`_")
    a("")
    a("## Summary")
    a("")
    a("| metric | value |")
    a("| --- | ---: |")
    a(f"| supported sentences | {s['supported']}/{env['n_claims']} |")
    a(f"| partial sentences | {s['partial']}/{env['n_claims']} |")
    a(f"| unsupported sentences | {s['unsupported']}/{env['n_claims']} |")
    a(f"| unsupported-sentence ratio (USR) | {s['usr_pct']:.2f}% |")
    a(f"| mean sentence coverage | {s['mean_sentence_coverage_pct']:.2f}% |")
    a(f"| corpus source coverage | {s['corpus_coverage_pct']:.2f}% |")
    a(f"| broken span indices | {env['n_broken_citations']} |")
    a(f"| repeat citations (same span reused; counted once) | "
      f"{env['n_repeat_citations']} |")
    a("")
    a("## Findings")
    a("")
    if env["findings"]:
        a("| kind | where | detail |")
        a("| --- | --- | --- |")
        for f in env["findings"]:
            a(f"| `{md_cell(f['kind'])}` | {md_cell(f['where'])} | "
              f"{md_cell(f['detail'])} |")
    else:
        a("_none — every citation resolves and every sentence is fully "
          "supported._")
    a("")
    a("## Claims")
    a("")
    a("| id | status | coverage | supported/total tokens | "
      "valid/total citations |")
    a("| --- | --- | ---: | ---: | ---: |")
    for r in env["claims"]:
        a(f"| `{md_cell(r['id'])}` | {r['status']} | "
          f"{r['coverage_pct']:.2f}% | {r['supported_tokens']}/"
          f"{r['total_tokens']} | {r['n_valid_citations']}/{r['n_citations']} |")
    a("")
    a("## Sources")
    a("")
    a("| id | characters | covered characters | coverage | claims citing |")
    a("| --- | ---: | ---: | ---: | ---: |")
    for r in env["sources"]:
        a(f"| `{md_cell(r['id'])}` | {r['chars']} | {r['covered_chars']} | "
          f"{r['coverage_pct']:.2f}% | {r['claims_citing']} |")
    a("")
    a("## Method (the honest limits)")
    a("")
    a("- Support is LEXICAL: a claim token counts as supported when the "
      "same token (casefolded, punctuation stripped, intra-word apostrophes "
      "kept) occurs in the union of its cited span texts. This is not "
      "entailment, so a correct paraphrase with no shared token reads as "
      "unsupported.")
    a("- A source's coverage is the UNION of its cited spans: overlapping "
      "and duplicated spans count once.")
    a("- Sentence coverage is 100.0% only when every token of the sentence "
      "appears in the cited evidence; anything lower is `partial`, and zero "
      "evidence or zero coverage is `unsupported`.")
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------- main


def build_report(doc: object, title: Optional[str] = None,
                 source_path: Optional[Path] = None
                 ) -> Tuple[Optional[str], Dict[str, Any]]:
    """Returns (markdown or None when the spec is unusable, envelope)."""
    spec, viol = parse_spec(doc, title)[:2]
    env: Dict[str, Any] = {
        "schema": SCHEMA,
        "input": relocatable(source_path) if source_path else None,
        "title": spec.get("title"),
        "violations": viol,
        "rc": 2,
    }
    if viol:
        return None, env
    env = verify(spec)[1]
    env["input"] = relocatable(source_path) if source_path else None
    return render_markdown(env), env


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="citation_grounding_report",
        description="Claim-to-source mapping JSON -> Markdown grounding "
                    "report. rc 0 clean / 1 findings / 2 unusable spec.")
    ap.add_argument("input", nargs="?", type=Path, default=DEFAULT_INPUT,
                    help=f"spec JSON (default {DEFAULT_INPUT.name})")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT,
                    help="output directory for the report + envelope")
    ap.add_argument("--title", default=None, help="report heading override")
    ap.add_argument("--json", action="store_true",
                    help="print the results envelope to stdout")
    args = ap.parse_args(argv)
    try:
        doc = json.loads(args.input.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    text, env = build_report(doc, args.title, source_path=args.input)
    if args.json:
        print(json.dumps(env, indent=1, sort_keys=True) + "\n", end="")
    if text is not None:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / MD_NAME).write_text(text, encoding="utf-8")
        (args.out / JSON_NAME).write_text(
            json.dumps(env, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(f"wrote {MD_NAME} + {JSON_NAME} to {args.out} "
              f"(rc {env['rc']})", file=sys.stderr)
    else:
        print("unusable spec — no report written", file=sys.stderr)
        for v in env["violations"]:
            print(f"  {v['kind']} @ {v['where']}: {v['detail']}", file=sys.stderr)
    return int(env["rc"])


if __name__ == "__main__":
    sys.exit(main())
