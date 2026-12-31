#!/usr/bin/env python3
"""chapter_manifest_sweep_cli.py — chapter-JSON manifest CORPUS auditor.

Schema: ``l3-portfolio/chapter-manifest-sweep/v1``

Read-only, pure stdlib, offline, deterministic (no clock, no mtime, no RNG,
no network; sources sorted by path; JSON via ``json.dumps(sort_keys=True)``
so two runs over one tree are byte-identical).

WHAT IT ANSWERS
  Across every chapter-timeline JSON manifest under ``--root``: which ones
  leave the tail of their declared clip uncovered, which ones blow the
  PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md clip-class budget (90s
  showcase vs 30s explainer), which ones declare a class their own duration
  contradicts, and which ones reuse a chapter ``id`` — the value the spec's
  ``index.html?chapter=chN`` deep links resolve against.

WHY THIS AXIS — incumbency census (docstrings + sources read 2026-12-29;
every incumbent below stays in force and none of their axes is re-judged):
  * ``scripts/check_chapter_cue_sheet.py`` (W183) owns the interval algebra
    — G1 gap, O1 overlap, M1 non-monotonic start, N1 nonpositive duration,
    D1 out-of-bounds, X1 malformed — over ONE ``{clip_duration_s, chapters:
    [{start_s, end_s, title}]}`` file. It has no sweep (``main`` takes a
    single path), no clip-class law, and no tail law: a plan whose last
    chapter ends at 27.0s of a 30.0s clip reports CLEAN, because D1 only
    fires when an end EXCEEDS the clip. This CLI DELEGATES the algebra to
    W183 (single source of truth) and adds the three axes it cannot see.
  * ``scripts/port_intro_chapter_timeline_cli.py`` (W458) owns the INTRO
    timeline only (strict monotonic starts, 6.5s presenter boundary,
    declared-vs-measured duration, sum reconciliation). One ``--timeline``
    path, no corpus, no explainer class. Its S2 ``duration_sum_mismatch``
    and S1 ``declared_duration_lies`` DO see an uncovered tail — but only
    by reconciling a sum against a declared per-chapter ``duration_s``,
    which a manifest without that key fail-closes as X1. T1 below is the
    MEASURED form: it reads ``end_s`` off the last chapter, so it judges
    any start+end sheet, declared durations or not.
  * ``scripts/check_chapter_cue_audit.py`` / ``check_vtt_chapters.py``
    (W322/W331) own WEBVTT text; ``tools/check_chapter_timestamp_laws.py``
    owns START-ONLY marker lists. Neither reads a start+end JSON manifest,
    so a manifest missing ``end_s`` is W183's fail-closed X1 here — this CLI
    never infers an end from the next start.
  * ``scripts/check_flagship_explainer_coverage.py`` C1-C7 and
    ``scripts/check_vtt_registry_parity.py`` (W334) judge the SHIPPED
    registry (``site/video-chapters.js``) against the manifest. Different
    artifact: authored chapter JSON, not rendered beats.
  * ``scripts/narration_pacing_cli.py`` owns ``shot_list[].window_s``
    tiling over storyboard JSON — a different key, a different artifact.

LAWS — findings (rc 1):
  T1 tail_uncovered        the last chapter ends more than ``--tol-s``
                           before the declared clip duration. Carries the
                           dead-air seconds. Measured from ``end_s``, so it
                           needs no declared per-chapter ``duration_s``
                           (W183 G1 covers the HEAD only; W458 S1/S2 catch
                           a tail only when those declared durations exist).
  B1 class_budget_overrun  the declared clip duration exceeds the ceiling of
                           the clip class it is JUDGED against: a declared
                           ``clip_class``/``kind``/``class`` label owns its
                           own ceiling (showcase ``--showcase-max-s``
                           default 90.0, explainer ``--explainer-max-s``
                           default 30.0), else the duration-implied bucket.
                           Carries the overrun seconds.
  B2 class_mismatch        a declared class label disagrees with the class
                           the duration itself implies (a 33s clip labelled
                           ``explainer-30s`` is BOTH B1 and B2).
  I1 duplicate_chapter_id  the same non-empty chapter ``id`` (alias
                           ``chapter_id``) on two chapters — the spec's
                           ``?chapter=chN`` link then has two targets.
  W183 delegated           G1 / O1 / M1 / N1 / D1 / X1, surfaced verbatim
                           under their own law ids.
Advisories (rc-neutral unless ``--strict-advisories``):
  K1 class_undecidable     no class label, so the bucket is inferred from the
                           duration alone.
  I2 chapter_id_missing    a chapter carries no non-empty ``id``.
  W183 delegated           A1 title_missing / A2 duplicate_title /
                           A3 short_chapter.
Fail-closed input law (rc 2): zero manifest sources, an explicit
``--manifest`` that is not a chapter manifest, an unreadable/unparsable
source, a missing W183 delegate, ``--tol-s`` < 0, a non-positive class
ceiling, or an output path inside a scanned root.

A JSON file is a manifest only when its top level is an object AND
``chapters`` is a LIST; W183 report payloads (where ``chapters`` is an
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

SCHEMA = "l3-portfolio/chapter-manifest-sweep/v1"
DELEGATE_REL = "scripts/check_chapter_cue_sheet.py"
DURATION_KEYS = ("clip_duration_s", "duration_s", "clip_duration")
CLASS_KEYS = ("clip_class", "kind", "class")
ID_KEYS = ("id", "chapter_id")
SHOWCASE_MAX_S = 90.0
EXPLAINER_MAX_S = 30.0
SHOWCASE_WORDS = ("showcase", "intro", "90")
EXPLAINER_WORDS = ("explainer", "30")


class InputLaw(Exception):
    """Fail-closed usage/IO defect (rc 2)."""


# --------------------------------------------------------------- delegate

def load_delegate(repo: Path):
    """Import W183's law engine; fail closed when it is absent."""
    path = repo / DELEGATE_REL
    if not path.is_file():
        raise InputLaw("missing W183 delegate: %s" % path)
    spec = importlib.util.spec_from_file_location("w183_cue_sheet", path)
    if spec is None or spec.loader is None:
        raise InputLaw("cannot load W183 delegate: %s" % path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "validate"):
        raise InputLaw("W183 delegate exposes no validate(): %s" % path)
    return mod


# --------------------------------------------------------------- helpers

def _num(value: Any) -> Optional[float]:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    out = float(value)
    if out != out or out in (float("inf"), float("-inf")):
        return None
    return out


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def resolve_duration(doc: Dict[str, Any]) -> Optional[float]:
    for key in DURATION_KEYS:
        if key in doc:
            num = _num(doc.get(key))
            if num is not None:
                return num
    return None


def declared_class(doc: Dict[str, Any]) -> Optional[str]:
    for key in CLASS_KEYS:
        raw = _text(doc.get(key)).lower()
        if not raw:
            continue
        if any(word in raw for word in SHOWCASE_WORDS):
            return "showcase"
        if any(word in raw for word in EXPLAINER_WORDS):
            return "explainer"
    return None


def bucket_class(duration: float, explainer_max_s: float) -> str:
    return "explainer" if duration <= explainer_max_s else "showcase"


def is_manifest(doc: Any) -> bool:
    return isinstance(doc, dict) and isinstance(doc.get("chapters"), list)


def discover(root: Path) -> List[Path]:
    return sorted(p for p in root.rglob("*.json")
                  if p.is_file() and ".git" not in p.relative_to(root).parts)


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
              delegate) -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    chapters = doc["chapters"]
    duration = resolve_duration(doc)

    # W183 owns the interval algebra; a duration it cannot read is its X1.
    delegated = delegate.validate(
        duration if duration is not None else 0.0,
        chapters, tol_s, min_chapter_s)
    for item in delegated["findings"]:
        findings.append(dict(item, origin="w183"))
    for item in delegated["advisories"]:
        advisories.append(dict(item, origin="w183"))
    rows = delegated["rows"]

    if duration is None or duration <= 0:
        # Unjudgeable: W183 already emitted X1. Report no derived law.
        return {
            "class": None, "declared_class": declared_class(doc),
            "ceiling_s": None, "duration_s": duration,
            "chapters": len(chapters), "rows": len(rows),
            "covered_s": None, "uncovered_s": None,
            "findings": findings, "advisories": advisories,
        }

    label = declared_class(doc)
    bucket = bucket_class(duration, explainer_max_s)
    # A DECLARED class owns its own ceiling: an explainer labelled 33s is over
    # budget, not a short showcase. B2 separately reports the disagreement
    # between that label and the bucket the duration implies.
    judged = label if label is not None else bucket
    ceiling = showcase_max_s if judged == "showcase" else explainer_max_s

    if label is None:
        advisories.append({"law": "K1", "index": -1, "origin": "sweep",
                           "detail": "no clip_class/kind/class label; bucket "
                                     "'%s' inferred from duration %.3f"
                                     % (bucket, duration)})
    elif label != bucket:
        findings.append({"law": "B2", "index": -1, "origin": "sweep",
                         "seconds": round(duration - ceiling, 6),
                         "detail": "declared class '%s' but duration %.3f "
                                   "implies '%s' (ceiling %.3f)"
                                   % (label, duration, bucket, ceiling)})

    if duration > ceiling + tol_s:
        findings.append({"law": "B1", "index": -1, "origin": "sweep",
                         "seconds": round(duration - ceiling, 6),
                         "detail": "duration %.3f exceeds the %s ceiling %.3f"
                                   % (duration, bucket, ceiling)})

    if rows:
        last_end = max(row["end_s"] for row in rows)
        first_start = min(row["start_s"] for row in rows)
        tail = duration - last_end
        if tail > tol_s:
            findings.append({"law": "T1", "index": len(rows) - 1,
                             "origin": "sweep", "seconds": round(tail, 6),
                             "detail": "last chapter ends at %.3f, leaving "
                                       "%.3fs of a %.3fs clip uncovered"
                                       % (last_end, tail, duration)})
        covered = round(last_end - first_start, 6)
        uncovered = round(duration - covered, 6)
    else:
        covered = None
        uncovered = None

    seen: Dict[str, int] = {}
    for index, raw in enumerate(chapters):
        if not isinstance(raw, dict):
            continue
        ident = ""
        for key in ID_KEYS:
            ident = _text(raw.get(key))
            if ident:
                break
        if not ident:
            advisories.append({"law": "I2", "index": index, "origin": "sweep",
                               "detail": "chapter carries no non-empty id"})
            continue
        if ident in seen:
            findings.append({"law": "I1", "index": index, "origin": "sweep",
                             "seconds": 0.0,
                             "detail": "chapter id '%s' already used by "
                                       "chapter %d" % (ident, seen[ident])})
        else:
            seen[ident] = index

    return {
        "class": bucket, "declared_class": label, "ceiling_s": ceiling,
        "duration_s": duration, "chapters": len(chapters), "rows": len(rows),
        "covered_s": covered, "uncovered_s": uncovered,
        "findings": findings, "advisories": advisories,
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
    if not is_manifest(doc):
        if explicit:
            raise InputLaw("not a chapter manifest (top level must be an "
                           "object with a chapters LIST): %s" % path)
        return None, "no chapters list"
    result = audit_doc(doc, **kwargs)
    result["path"] = _rel(path, roots)
    return result, None


# --------------------------------------------------------------- payload

def build_payload(roots: List[Path], sources: List[Path], *,
                  explicit: List[Path], **kwargs) -> Dict[str, Any]:
    files: List[Dict[str, Any]] = []
    skipped: List[Dict[str, str]] = []
    for path in sources:
        result, reason = audit_file(path, roots=roots,
                                    explicit=path in explicit, **kwargs)
        if result is None:
            skipped.append({"path": _rel(path, roots), "reason": reason or ""})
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
    out.append("# Chapter manifest sweep — %s"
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
    out.append("| manifest | class | duration_s | chapters | findings | advisories |")
    out.append("|---|---|---|---|---|---|")
    for entry in payload["files"]:
        out.append("| `%s` | %s | %s | %d | %d | %d |"
                   % (entry["path"], entry["class"] or "-",
                      "n/a" if entry["duration_s"] is None
                      else "%.3f" % entry["duration_s"],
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
                          item.get("origin", "sweep"), item.get("detail", "")))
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
        description="Chapter-JSON manifest corpus auditor: tail coverage, "
                    "spec clip-class budget, class mismatch, duplicate "
                    "chapter ids; W183 interval algebra delegated.")
    ap.add_argument("--root", action="append", default=[],
                    help="directory to sweep for **/*.json manifests "
                         "(repeatable; scanned trees are never written to)")
    ap.add_argument("--manifest", action="append", default=[],
                    help="explicit manifest path (repeatable)")
    ap.add_argument("--tol-s", type=float, default=0.0,
                    help="tail/budget tolerance in seconds (default 0.0)")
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
        delegate = load_delegate(repo)

        roots = [Path(r) for r in args.root]
        for root in roots:
            if not root.is_dir():
                raise InputLaw("--root is not a directory: %s" % root)
        explicit = [Path(p) for p in args.manifest]
        for path in explicit:
            if not path.is_file():
                raise InputLaw("--manifest is not a file: %s" % path)
        sources = sorted(set(p for root in roots for p in discover(root))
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
            explainer_max_s=args.explainer_max_s, delegate=delegate)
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
