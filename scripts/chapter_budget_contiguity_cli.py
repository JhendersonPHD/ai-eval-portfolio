#!/usr/bin/env python3
"""Chapter budget + cumulative-offset auditor for authored chapter JSON.

WHY THIS AXIS — measured against the incumbents in this repo:
  scripts/check_chapter_cue_sheet.py (W183) owns the PAIRWISE interval
    algebra (G1 gap / O1 overlap / M1 non-monotonic / N1 nonpositive /
    D1 out-of-bounds / X1 malformed) over start_s+end_s. It reconciles no
    total: no sum, no cap, no accumulated offset.
  scripts/port_intro_chapter_timeline_cli.py (W458) owns the INTRO timeline
    and DOES reconcile a total (S2 duration_sum_mismatch) — but against the
    DECLARED ``duration_s``, never against a class ceiling, and it fail-closes
    as X1 unless the document carries a top-level ``duration_s`` AND every
    chapter carries start_s+end_s. It therefore cannot read
    ``fixtures/chapter-cue-sheet/*.json`` (which declare ``clip_duration_s``).
  scripts/chapter_manifest_sweep_cli.py (W513) owns the class ceiling (B1) —
    but judges the DECLARED clip duration only, so a sheet that declares
    30.0s while its chapters measure 32.5s of content passes B1 clean.
    (Live witness: ``fixtures/chapter-cue-sheet/defects.json``.)
  tools/check_chapter_timestamp_laws.py owns a START-ONLY marker list.
  scripts/check_chapter_cue_audit.py / check_vtt_chapters.py own WEBVTT text.

This CLI therefore owns the MEASURED budget: what the chapters actually add
up to, against the ceiling of the class they are judged as, and whether each
chapter's offset is where the accumulated budget says it should be. Class
resolution and interval algebra are DELEGATED, not re-implemented:
``declared_class`` / ``bucket_class`` / ``resolve_duration`` / ``is_manifest``
/ ``discover`` come from W513, and the pairwise laws come from W183 verbatim
under their own law ids.

Laws — findings (rc 1):
  C1 measured_sum_over_cap   the sum of MEASURED chapter durations exceeds the
                             ceiling of the class the manifest is judged as.
                             Judged duration is the declared clip duration when
                             present, else the measured sum itself, so a
                             start+end sheet with no declared duration is
                             still budgeted. Carries the overrun seconds.
  W183 delegated             G1 / O1 / M1 / N1 / D1 / X1, verbatim. These
                             include the contiguous-offset laws: G1/O1 already
                             judge every chapter's offset against the previous
                             chapter's end and already carry the gap/overlap
                             seconds, so this gate adds NO offset law of its
                             own. An accumulated-budget drift law was written
                             and then deleted: it either re-anchors at each
                             chapter (which makes it arithmetically identical
                             to G1/O1) or does not (which reports one hole at
                             every downstream chapter). Both are wrong, so
                             contiguity stays with W183.

Advisories (rc-neutral unless --strict-advisories):
  C3 budget_unmeasurable     the ledger is undefined: at least one chapter
                             carries no usable start_s/end_s (W183 X1). C1 is
                             suppressed rather than cascaded off a partial
                             total. A nonpositive duration does NOT raise C3 —
                             W183 reports that as N1 and the total still counts.
  C4 class_inferred          no ``clip_class``/``kind``/``class`` label, so the
                             ceiling comes from the duration bucket alone
                             (the same condition W513 reports as K1, on the
                             declared duration).
  W183 delegated             A1 title_missing / A2 duplicate_title /
                             A3 short_chapter.

Fail-closed input law (rc 2): zero manifest sources, an explicit ``--manifest``
that is not a chapter manifest, an unreadable/unparsable source, a missing
delegate, a negative tolerance, a non-positive class ceiling, or an output
path inside a scanned root.

A JSON file is a manifest only when its top level is an object AND
``chapters`` is a LIST; W183/W458 report payloads (where ``chapters`` is an
integer count) are counted as ``skipped``, never audited as timelines.

Exit codes: 0 clean / 1 findings / 2 input law.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/chapter-budget-contiguity/v1"
W183_REL = "scripts/check_chapter_cue_sheet.py"
W513_REL = "scripts/chapter_manifest_sweep_cli.py"
SHOWCASE_MAX_S = 90.0
EXPLAINER_MAX_S = 30.0


class InputLaw(Exception):
    """Fail-closed usage/IO defect (rc 2)."""


# --------------------------------------------------------------- delegates

def _load(name: str, path: Path):
    if not path.is_file():
        raise InputLaw("missing delegate %s: %s" % (name, path))
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise InputLaw("unimportable delegate %s: %s" % (name, path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_delegates(repo: Path) -> Tuple[Any, Any]:
    """Import W183's law engine and W513's class-resolution helpers."""
    return _load("w183_cue_sheet", repo / W183_REL), \
        _load("w513_manifest_sweep", repo / W513_REL)


def _rel(path: Path, roots: List[Path]) -> str:
    for root in roots:
        try:
            return path.relative_to(root).as_posix()
        except ValueError:
            continue
    return path.as_posix()


# --------------------------------------------------------------- per file

def audit_doc(doc: Dict[str, Any], *, tol_s: float, min_chapter_s: float,
              showcase_max_s: float, explainer_max_s: float,
              w183, w513) -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    chapters = doc["chapters"]
    declared = w513.resolve_duration(doc)

    # W183 owns the pairwise interval algebra; a duration it cannot read is
    # its X1. It is never asked to judge a total.
    delegated = w183.validate(
        declared if declared is not None else 0.0,
        chapters, tol_s, min_chapter_s)
    for item in delegated["findings"]:
        findings.append(dict(item, origin="w183"))
    for item in delegated["advisories"]:
        advisories.append(dict(item, origin="w183"))
    rows = delegated["rows"]

    measured = [row["end_s"] - row["start_s"] for row in rows]
    measured_sum = round(sum(measured), 6)
    label = w513.declared_class(doc)

    # The ledger needs every chapter to carry usable timestamps. A
    # nonpositive duration does NOT unmake the total: W183 already reports it
    # as N1, and suppressing C1 there would hide a real budget overrun behind
    # an unrelated row defect (defects.json measures 32.5s against a 30.0s
    # ceiling and must say so).
    ledger_reason = None
    if len(rows) != len(chapters):
        ledger_reason = ("%d of %d chapters carry no usable start_s/end_s"
                         % (len(chapters) - len(rows), len(chapters)))

    judged_duration = declared if declared is not None else measured_sum
    bucket = (w513.bucket_class(judged_duration, explainer_max_s)
              if judged_duration > 0 else None)
    judged_class = label if label is not None else bucket
    ceiling = (None if judged_class is None
               else showcase_max_s if judged_class == "showcase"
               else explainer_max_s)

    if ledger_reason is not None:
        advisories.append({
            "law": "C3", "index": -1, "origin": "budget",
            "detail": "budget ledger undefined (%s); C1 suppressed"
                      % ledger_reason})
    else:
        if label is None:
            advisories.append({
                "law": "C4", "index": -1, "origin": "budget",
                "detail": "no clip_class/kind/class label; ceiling comes from "
                          "the %s bucket implied by %.3fs"
                          % (bucket, judged_duration)})
        if ceiling is not None and measured_sum > ceiling + tol_s:
            findings.append({
                "law": "C1", "index": -1, "origin": "budget",
                "seconds": round(measured_sum - ceiling, 6),
                "detail": "measured chapter total %.3f exceeds the %s ceiling "
                          "%.3f" % (measured_sum, judged_class, ceiling)})

    return {
        "class": judged_class,
        "declared_class": label,
        "ceiling_s": ceiling,
        "declared_duration_s": declared,
        "judged_duration_s": round(judged_duration, 6),
        "measured_sum_s": measured_sum if ledger_reason is None else None,
        "chapters": len(chapters),
        "rows": len(rows),
        "findings": findings,
        "advisories": advisories,
    }


def audit_file(path: Path, *, roots: List[Path], explicit: bool,
               **kwargs) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise InputLaw("unreadable source %s: %s" % (path, exc))
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as exc:
        if explicit:
            raise InputLaw("unparsable source %s: %s" % (path, exc))
        return None, "unparsable JSON"
    if not kwargs["w513"].is_manifest(doc):
        if explicit:
            raise InputLaw("not a chapter manifest (top level must be an "
                           "object with a chapters LIST): %s" % path)
        return None, "no chapters list"
    result = audit_doc(doc, **kwargs)
    result["path"] = _rel(path, roots)
    return result, None


# --------------------------------------------------------------- payload

def build_payload(roots: List[Path], sources: List[Path], *, explicit:
                  List[Path], **kwargs) -> Dict[str, Any]:
    files: List[Dict[str, Any]] = []
    skipped: List[Dict[str, str]] = []
    explicit_set = {p.resolve() for p in explicit}
    for path in sources:
        result, reason = audit_file(
            path, roots=roots, explicit=path.resolve() in explicit_set,
            **kwargs)
        if result is None:
            skipped.append({"path": _rel(path, roots), "reason": reason})
        else:
            files.append(result)

    by_law: Dict[str, int] = {}
    for entry in files:
        for item in entry["findings"]:
            by_law[item["law"]] = by_law.get(item["law"], 0) + 1
    return {
        "schema": SCHEMA,
        "roots": [r.as_posix() for r in roots],
        "tol_s": kwargs["tol_s"],
        "min_chapter_s": kwargs["min_chapter_s"],
        "showcase_max_s": kwargs["showcase_max_s"],
        "explainer_max_s": kwargs["explainer_max_s"],
        "n_sources": len(sources),
        "n_manifests": len(files),
        "n_skipped": len(skipped),
        "findings_total": sum(len(f["findings"]) for f in files),
        "advisories_total": sum(len(f["advisories"]) for f in files),
        "by_law": dict(sorted(by_law.items())),
        "files": files,
        "skipped": skipped,
    }


def render_md(payload: Dict[str, Any]) -> str:
    out: List[str] = []
    out.append("# Chapter budget + cumulative offset — %s"
               % (", ".join(payload["roots"]) or "explicit"))
    out.append("")
    out.append("- Schema: `%s`" % payload["schema"])
    out.append("- Sources: %d | manifests: %d | skipped: %d"
               % (payload["n_sources"], payload["n_manifests"],
                  payload["n_skipped"]))
    out.append("- Findings: %d | advisories: %d | by law: `%s`"
               % (payload["findings_total"], payload["advisories_total"],
                  json.dumps(payload["by_law"], sort_keys=True)))
    out.append("- Class ceilings: showcase %.3fs / explainer %.3fs (tol %.3fs)"
               % (payload["showcase_max_s"], payload["explainer_max_s"],
                  payload["tol_s"]))
    out.append("")
    out.append("| manifest | class | declared_s | measured_sum_s | ceiling_s "
               "| chapters | findings | advisories |")
    out.append("|---|---|---|---|---|---|---|---|")
    for entry in payload["files"]:
        out.append("| `%s` | %s | %s | %s | %s | %d | %d | %d |"
                   % (entry["path"], entry["class"] or "-",
                      "n/a" if entry["declared_duration_s"] is None
                      else "%.3f" % entry["declared_duration_s"],
                      "n/a" if entry["measured_sum_s"] is None
                      else "%.3f" % entry["measured_sum_s"],
                      "n/a" if entry["ceiling_s"] is None
                      else "%.3f" % entry["ceiling_s"],
                      entry["chapters"], len(entry["findings"]),
                      len(entry["advisories"])))
    out.append("")
    for entry in payload["files"]:
        if not entry["findings"] and not entry["advisories"]:
            continue
        out.append("## %s" % entry["path"])
        out.append("")
        for item in entry["findings"] + entry["advisories"]:
            out.append("- `%s` (chapter %s, %s) %s"
                       % (item["law"], item.get("index", -1),
                          item.get("origin", "budget"), item.get("detail", "")))
        out.append("")
    if payload["skipped"]:
        out.append("## Skipped (not chapter manifests)")
        out.append("")
        for item in payload["skipped"]:
            out.append("- `%s` — %s" % (item["path"], item["reason"]))
        out.append("")
    return "\n".join(out) + "\n"


# --------------------------------------------------------------- cli

def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Chapter-JSON budget auditor: measured chapter total vs "
                    "class ceiling, cumulative-offset drift; W183 interval "
                    "algebra and W513 class resolution delegated.")
    ap.add_argument("--root", action="append", default=[],
                    help="directory to sweep for **/*.json manifests "
                         "(repeatable; scanned trees are never written to)")
    ap.add_argument("--manifest", action="append", default=[],
                    help="explicit manifest path (repeatable)")
    ap.add_argument("--tol-s", type=float, default=0.0,
                    help="cap/offset tolerance in seconds (default 0.0)")
    ap.add_argument("--min-chapter-s", type=float, default=2.0,
                    help="W183 short-chapter advisory floor (default 2.0)")
    ap.add_argument("--showcase-max-s", type=float, default=SHOWCASE_MAX_S,
                    help="showcase class ceiling (default 90.0)")
    ap.add_argument("--explainer-max-s", type=float, default=EXPLAINER_MAX_S,
                    help="explainer class ceiling (default 30.0)")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories also set rc 1")
    ap.add_argument("--json", action="store_true", help="JSON on stdout")
    ap.add_argument("--md-out", default=None, help="write the Markdown report")
    ap.add_argument("--json-out", default=None, help="write the JSON payload")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the stdout report")
    args = ap.parse_args(argv)

    try:
        if args.tol_s < 0:
            raise InputLaw("--tol-s must be >= 0")
        if args.showcase_max_s <= 0 or args.explainer_max_s <= 0:
            raise InputLaw("class ceilings must be > 0")
        if args.min_chapter_s < 0:
            raise InputLaw("--min-chapter-s must be >= 0")
        if not args.root and not args.manifest:
            raise InputLaw("pass --root and/or --manifest")

        repo = Path(__file__).resolve().parent.parent
        w183, w513 = load_delegates(repo)

        roots = [Path(r) for r in args.root]
        for root in roots:
            if not root.is_dir():
                raise InputLaw("--root is not a directory: %s" % root)
        explicit = [Path(p) for p in args.manifest]
        for path in explicit:
            if not path.is_file():
                raise InputLaw("--manifest is not a file: %s" % path)
        sources = sorted(set(p for root in roots for p in w513.discover(root))
                         | set(explicit), key=lambda p: p.as_posix())
        if not sources:
            raise InputLaw("zero *.json sources under %s"
                           % (", ".join(r.as_posix() for r in roots)
                              or "the given paths"))

        for out_path in (args.md_out, args.json_out):
            if not out_path:
                continue
            candidate = Path(out_path).resolve()
            for root in roots:
                if root.resolve() in candidate.parents:
                    raise InputLaw("output path inside the scanned root %s: "
                                   "%s" % (root, out_path))

        payload = build_payload(
            roots, sources, explicit=explicit, tol_s=args.tol_s,
            min_chapter_s=args.min_chapter_s,
            showcase_max_s=args.showcase_max_s,
            explainer_max_s=args.explainer_max_s, w183=w183, w513=w513)
        if payload["n_manifests"] == 0:
            raise InputLaw("zero chapter manifests among %d source(s)"
                           % payload["n_sources"])
    except InputLaw as exc:
        print("input law: %s" % exc, file=sys.stderr)
        return 2

    blob = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    if args.json_out:
        Path(args.json_out).write_text(blob, encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(payload), encoding="utf-8")
    if not args.quiet:
        sys.stdout.write(blob if args.json else render_md(payload))
    if payload["findings_total"]:
        return 1
    if args.strict_advisories and payload["advisories_total"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
