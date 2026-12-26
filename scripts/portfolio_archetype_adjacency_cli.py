#!/usr/bin/env python3
"""Portfolio diverse-archetype ADJACENCY checker (read-only, pure stdlib).

Lints a video/hook manifest DRAFT (or the archetype map parsed straight out
of docs/PORTFOLIO-DIVERSE-H3-VIDEO-UPGRADE-2026-12-26.md) against the
adjacency law in that spec:

  §3  "No Two Adjacent Cards Alike" — display order is manifest order;
      adjacency lint = archetypes[i].id != archetypes[i-1] and
      != archetypes[i+1].
  §6.1 gate 1 — the same law over videos/manifest.json order AND
      hooks.json order, each section independently.
  §2  variant rule — A5 is motion-graphics only (no H3 render), so an
      H3/hook section may never carry A5.
  §3  the draft's own declared sequence + distribution are cross-checked
      against the table it ships (a declared census that does not match
      its own rows is a finding, not a footnote).

Zero site writes, zero page.html edits, zero network, zero GPU, zero
secrets, zero hostnames/IPs. Offline $0.00.

    python3 portfolio_archetype_adjacency_cli.py --spec <draft.md>
    python3 portfolio_archetype_adjacency_cli.py --manifest <draft.json>
    python3 portfolio_archetype_adjacency_cli.py - --json      # stdin
    python3 portfolio_archetype_adjacency_cli.py --builtin --selfcheck

Exit codes: 0 clean (advisories only), 1 findings, 2 shape/IO error.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

MARKER = "PORTFOLIO_ARCHETYPE_ADJACENCY"
JSON_SCHEMA = "w2027.l3.archetype_adjacency.v1"

# Frozen archetype universe, spec §2 (A1..A8).
ARCHETYPES = tuple(f"A{i}" for i in range(1, 9))
# Spec §2 variant rule: motion-graphics only, never an H3 render.
H3_BANNED = ("A5",)
# Section names that are H3-rendered (spec §3 hook-clip map + §4 H3 recipe).
H3_SECTION_HINTS = ("hook", "h3")
# Canonical section order for deterministic faces.
SECTION_ORDER = ("videos", "hooks")

SEVERITY = {
    "adjacent_repeat": "SEVERE",
    "unknown_archetype": "SEVERE",
    "missing_archetype": "SEVERE",
    "duplicate_slug": "SEVERE",
    "h3_banned_archetype": "SEVERE",
    "declared_sequence_mismatch": "SEVERE",
    "declared_distribution_mismatch": "MILD",
    "empty_section": "ADVISORY",
}
VIOLATING = ("SEVERE", "MILD")
CODES = tuple(SEVERITY)

SLUG_RE = re.compile(r"`([^`]+)`")
ARCH_RE = re.compile(r"\bA[1-9]\b")
DECLARED_SEQ_RE = re.compile(r"sequence\)?:\*\*\s*([A-Za-z0-9,\s]+)")
DECLARED_DIST_RE = re.compile(r"Distribution:\s*([^\n]+)")
DIST_PAIR_RE = re.compile(r"(A[1-9])\s*[x×]\s*(\d+)")

ZERO_STATE = "No clips in section — nothing to compare for adjacency."


class InputError(Exception):
    """Shape/IO error -> rc 2, one stderr line."""


def is_h3_section(name: str) -> bool:
    low = name.lower()
    return any(h in low for h in H3_SECTION_HINTS)


def parse_manifest(payload: object) -> Dict[str, List[Any]]:
    """JSON draft -> {section: [clip, ...]}. Fail-closed on shape."""
    if not isinstance(payload, dict):
        raise InputError("payload must be a JSON object")
    sections: Dict[str, List[Any]] = {}
    for key in sorted(payload):
        if key in ("declared_sequence", "declared_distribution"):
            continue
        val = payload[key]
        if not isinstance(val, list):
            raise InputError(f"section {key!r} must be a list")
        sections[key] = val
    if not sections:
        raise InputError("payload declares no sections")
    return sections


def parse_spec(text: str) -> Tuple[Dict[str, List[Dict[str, str]]], Dict[str, Any]]:
    """Spec markdown -> (sections, declared). Only §3 tables are read: the
    video table (numbered rows) and the hook-clip map (2-column rows).
    Other tables (archetype catalogue §2, matrix §5) are never scanned."""
    sections: Dict[str, List[Dict[str, str]]] = {}
    current: Optional[str] = None
    in_section3 = False
    for line in text.splitlines():
        if line.startswith("## "):
            in_section3 = line[3:].lstrip().startswith("3.")
            current = None
            continue
        if not in_section3 or not line.lstrip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not cells:
            continue
        head = cells[0].lower()
        if head in ("#", "hook slug") or "slug" in head:
            current = "videos" if head == "#" else "hooks"
            sections.setdefault(current, [])
            continue
        if set("".join(cells)) <= set("-: "):          # separator row
            continue
        if current is None:
            continue
        slug_cell = next((c for c in cells if SLUG_RE.search(c)), "")
        m = SLUG_RE.search(slug_cell)
        if not m:
            continue
        arch = ARCH_RE.search(" ".join(cells[1:]) if current == "videos"
                              else " ".join(cells))
        sections[current].append({"slug": m.group(1),
                                  "archetype": arch.group(0) if arch else ""})
    declared: Dict[str, Any] = {}
    seq = DECLARED_SEQ_RE.search(text)
    if seq:
        declared["sequence"] = ARCH_RE.findall(seq.group(1))
    dist = DECLARED_DIST_RE.search(text)
    if dist:
        declared["distribution"] = {a: int(n) for a, n
                                    in DIST_PAIR_RE.findall(dist.group(1))}
    if not sections:
        raise InputError("no §3 archetype tables parsed from spec")
    return sections, declared


def audit_section(name: str, clips: List[Any]) -> Dict[str, Any]:
    """Adjacency + content laws for ONE section, in display order."""
    findings: List[Dict[str, str]] = []
    seen: Dict[str, int] = {}
    rows: List[Dict[str, Any]] = []
    for pos, clip in enumerate(clips):
        if not isinstance(clip, dict):
            raise InputError(f"{name}[{pos}] must be an object")
        slug = clip.get("slug")
        if not isinstance(slug, str) or not slug.strip():
            raise InputError(f"{name}[{pos}] needs a non-empty slug")
        slug = slug.strip()
        arch = clip.get("archetype")
        arch = arch.strip() if isinstance(arch, str) else ""
        if slug in seen:
            findings.append({"code": "duplicate_slug", "section": name,
                             "detail": f"{name}[{pos}] {slug!r} duplicates "
                                       f"position {seen[slug]}"})
        else:
            seen[slug] = pos
        if not arch:
            findings.append({"code": "missing_archetype", "section": name,
                             "detail": f"{name}[{pos}] {slug!r} declares no "
                                       "archetype"})
        elif arch not in ARCHETYPES:
            findings.append({"code": "unknown_archetype", "section": name,
                             "detail": f"{name}[{pos}] {slug!r} archetype "
                                       f"{arch!r} outside A1..A8"})
        elif is_h3_section(name) and arch in H3_BANNED:
            findings.append({"code": "h3_banned_archetype", "section": name,
                             "detail": f"{name}[{pos}] {slug!r} uses {arch} — "
                                       "motion-graphics only, never an H3 "
                                       "render (spec §2)"})
        rows.append({"slug": slug, "archetype": arch or None})

    pairs = 0
    repeats = 0
    max_run = 0
    run = 0
    for i in range(1, len(rows)):
        pairs += 1
        prev, cur = rows[i - 1], rows[i]
        if prev["archetype"] and prev["archetype"] == cur["archetype"]:
            repeats += 1
            findings.append({
                "code": "adjacent_repeat", "section": name,
                "detail": f"{name}[{i-1}] {prev['slug']!r} and {name}[{i}] "
                          f"{cur['slug']!r} are adjacent and share "
                          f"{cur['archetype']}"})
    prev_arch: Optional[str] = None
    for row in rows:
        cur = row["archetype"]
        if cur and cur == prev_arch:
            run += 1
        else:
            run = 1
        prev_arch = cur
        max_run = max(max_run, run)

    census = {a: sum(1 for r in rows if r["archetype"] == a)
              for a in ARCHETYPES}
    if not rows:
        findings.append({"code": "empty_section", "section": name,
                         "detail": f"{name}: {ZERO_STATE}"})
    return {"section": name, "h3": is_h3_section(name), "clips": len(rows),
            "rows": rows, "adjacent_pairs": pairs, "adjacent_repeats": repeats,
            "max_run": max_run, "census": census, "findings": findings}


def build(sections: Dict[str, List[Any]],
          declared: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Audit every section + cross-check the draft's declared claims."""
    order = [s for s in SECTION_ORDER if s in sections]
    order += [s for s in sorted(sections) if s not in SECTION_ORDER]
    results = [audit_section(name, sections[name]) for name in order]
    findings = [f for r in results for f in r["findings"]]

    if declared:
        videos = next((r for r in results if r["section"] == "videos"), None)
        if videos is not None:
            derived = [r["archetype"] for r in videos["rows"]]
            if "sequence" in declared:
                want = declared["sequence"]
                if want != derived:
                    bad = next((i for i, (a, b) in enumerate(zip(want, derived))
                                if a != b), min(len(want), len(derived)))
                    findings.append({
                        "code": "declared_sequence_mismatch",
                        "section": "videos",
                        "detail": f"declared sequence {len(want)} entries vs "
                                  f"{len(derived)} table rows; first drift at "
                                  f"position {bad} (declared "
                                  f"{want[bad] if bad < len(want) else '—'} vs "
                                  f"table {derived[bad] if bad < len(derived) else '—'})"})
            if "distribution" in declared:
                want = declared["distribution"]
                got = {a: n for a, n in videos["census"].items() if n}
                if want != got:
                    diff = sorted(set(want) | set(got))
                    detail = ", ".join(
                        f"{a} declared {want.get(a, 0)} vs table "
                        f"{got.get(a, 0)}"
                        for a in diff if want.get(a, 0) != got.get(a, 0))
                    findings.append({
                        "code": "declared_distribution_mismatch",
                        "section": "videos",
                        "detail": f"declared distribution disagrees with its "
                                  f"own rows: {detail}"})

    counts = {f"code_{c}": sum(1 for f in findings if f["code"] == c)
              for c in CODES}
    counts["findings_total"] = len(findings)
    counts["violators"] = sum(1 for f in findings
                              if SEVERITY[f["code"]] in VIOLATING)
    counts["clips_total"] = sum(r["clips"] for r in results)
    counts["adjacent_pairs"] = sum(r["adjacent_pairs"] for r in results)
    counts["adjacent_repeats"] = sum(r["adjacent_repeats"] for r in results)
    return {"sections": results, "findings": findings, "counts": counts,
            "declared": declared or {}, "clean": counts["violators"] == 0,
            "exit_code": 1 if counts["violators"] else 0}


def render_markdown(res: Dict[str, Any]) -> str:
    out: List[str] = ["# Portfolio Archetype Adjacency (spec §3 / §6.1)", ""]
    out.append(f"- marker: `{MARKER}` · schema: `{JSON_SCHEMA}`")
    out.append(f"- archetype universe: {', '.join(ARCHETYPES)} · "
               f"H3-banned: {', '.join(H3_BANNED)} (spec §2)")
    c = res["counts"]
    out.append(f"- clips: {c['clips_total']} · adjacent pairs: "
               f"{c['adjacent_pairs']} · adjacent repeats: "
               f"{c['adjacent_repeats']} · findings: {c['findings_total']} "
               f"· verdict: {'CLEAN' if res['clean'] else 'VIOLATIONS'}")
    out.append("")
    for s in res["sections"]:
        out.append(f"## Section `{s['section']}`"
                   f"{' (H3-rendered)' if s['h3'] else ''}")
        out.append("")
        if not s["rows"]:
            out.append(ZERO_STATE)
            out.append("")
            continue
        out.append("| # | slug | archetype |")
        out.append("|---|---|---|")
        for i, r in enumerate(s["rows"], start=1):
            out.append(f"| {i} | {r['slug']} | {r['archetype'] or '—'} |")
        out.append("")
        out.append(f"- adjacent pairs: {s['adjacent_pairs']} · repeats: "
                   f"{s['adjacent_repeats']} · longest same-archetype run: "
                   f"{s['max_run']}")
        out.append("- census: " + (", ".join(
            f"{a}×{n}" for a, n in s["census"].items() if n) or "(none)"))
        out.append("")
    out.append("## Findings")
    out.append("")
    for f in res["findings"]:
        out.append(f"- [{SEVERITY[f['code']]}] {f['detail']}")
    if not res["findings"]:
        out.append("- (none)")
    out.append("")
    out.append("## Zero-write")
    out.append("")
    out.append("Read-only audit: zero site/page.html bytes written, zero "
               "network, zero GPU, zero hostnames or credentials in output.")
    out.append("")
    return "\n".join(out)


def render_json(res: Dict[str, Any]) -> str:
    face = dict(res)
    face["marker"] = MARKER
    face["schema"] = JSON_SCHEMA
    face["archetypes"] = list(ARCHETYPES)
    face["h3_banned"] = list(H3_BANNED)
    face["severity"] = dict(SEVERITY)
    return json.dumps(face, indent=2)


# FROZEN SYNTHETIC BUILTIN (hand-computed):
#   videos: v1 A1, v2 A4, v3 A4, v4 A2, v5 A9 (unknown), v1 A6 (duplicate)
#     -> 6 clips, 5 adjacent pairs, 1 adjacent repeat (v2|v3),
#        max_run 2, census A1×1 A2×1 A4×2 A6×1 (A9 not counted),
#        1 unknown_archetype, 1 duplicate_slug.
#   hooks: h1 A3, h2 A6 -> 2 clips, 1 pair, 0 repeats, max_run 1.
#   findings 3, violators 3, rc 1.
BUILTIN = {"videos": [
    {"slug": "v1", "archetype": "A1"},
    {"slug": "v2", "archetype": "A4"},
    {"slug": "v3", "archetype": "A4"},
    {"slug": "v4", "archetype": "A2"},
    {"slug": "v5", "archetype": "A9"},
    {"slug": "v1", "archetype": "A6"},
], "hooks": [
    {"slug": "h1", "archetype": "A3"},
    {"slug": "h2", "archetype": "A6"},
]}


def read_source(args: argparse.Namespace) -> Tuple[Dict[str, List[Any]],
                                                   Dict[str, Any], str]:
    if args.builtin:
        return parse_manifest(json.loads(json.dumps(BUILTIN))), {}, "builtin"
    if args.spec:
        path = Path(args.spec)
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise InputError(str(exc)) from exc
        sections, declared = parse_spec(text)
        return sections, declared, f"spec:{path.name}"
    raw = sys.stdin.read() if args.manifest == "-" else Path(
        args.manifest).read_text(encoding="utf-8")
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise InputError(f"invalid JSON: {exc}") from exc
    declared = {}
    if isinstance(payload, dict):
        if isinstance(payload.get("declared_sequence"), list):
            declared["sequence"] = [str(x) for x in
                                    payload["declared_sequence"]]
        if isinstance(payload.get("declared_distribution"), dict):
            declared["distribution"] = {str(k): int(v) for k, v in
                                        payload["declared_distribution"].items()}
    return parse_manifest(payload), declared, f"manifest:{args.manifest}"


def selfcheck() -> bool:
    problems: List[str] = []
    res = build(parse_manifest(BUILTIN))
    v = next(s for s in res["sections"] if s["section"] == "videos")
    h = next(s for s in res["sections"] if s["section"] == "hooks")
    if (v["clips"], v["adjacent_pairs"], v["adjacent_repeats"], v["max_run"]) \
            != (6, 5, 1, 2):
        problems.append(f"videos shape {v['clips']}/{v['adjacent_pairs']}/"
                        f"{v['adjacent_repeats']}/{v['max_run']}")
    if v["census"] != {"A1": 1, "A2": 1, "A3": 0, "A4": 2, "A5": 0, "A6": 1,
                       "A7": 0, "A8": 0}:
        problems.append(f"videos census {v['census']}")
    if (h["clips"], h["adjacent_pairs"], h["adjacent_repeats"]) != (2, 1, 0):
        problems.append("hooks shape drifted")
    if res["counts"]["code_adjacent_repeat"] != 1:
        problems.append("adjacent_repeat count != 1")
    if res["counts"]["code_unknown_archetype"] != 1:
        problems.append("unknown_archetype count != 1")
    if res["counts"]["code_duplicate_slug"] != 1:
        problems.append("duplicate_slug count != 1")
    if res["counts"]["violators"] != 3 or res["exit_code"] != 1:
        problems.append("builtin must be 3 violators / rc 1")
    # A5 in an H3 section is SEVERE; in a non-H3 section it is legal.
    h3 = build({"hooks": [{"slug": "x", "archetype": "A5"}]})
    if h3["counts"]["code_h3_banned_archetype"] != 1:
        problems.append("A5 H3 ban not enforced")
    if build({"videos": [{"slug": "x", "archetype": "A5"}]})["clean"]:
        pass
    else:
        problems.append("A5 must be legal outside H3 sections")
    # clean deck -> rc 0
    clean = build({"videos": [{"slug": "a", "archetype": "A1"},
                              {"slug": "b", "archetype": "A2"}]})
    if not clean["clean"] or clean["exit_code"] != 0:
        problems.append("clean deck must exit 0")
    # section isolation: same archetype ACROSS sections is not adjacency
    iso = build({"videos": [{"slug": "a", "archetype": "A1"}],
                 "hooks": [{"slug": "b", "archetype": "A1"}]})
    if iso["counts"]["adjacent_repeats"] != 0:
        problems.append("cross-section adjacency must not fire")
    # declared cross-check fires on drift
    drift = build({"videos": [{"slug": "a", "archetype": "A1"},
                              {"slug": "b", "archetype": "A2"}]},
                  {"sequence": ["A1", "A3"],
                   "distribution": {"A1": 2}})
    if drift["counts"]["code_declared_sequence_mismatch"] != 1 or \
            drift["counts"]["code_declared_distribution_mismatch"] != 1:
        problems.append("declared cross-check did not fire")
    if build(parse_manifest(BUILTIN)) != res:
        problems.append("build not deterministic")
    for p in problems:
        print(f"SELFCHECK PROBLEM: {p}", file=sys.stderr)
    ok = not problems
    print(f"selfcheck: {'OK' if ok else f'{len(problems)} problem(s)'}")
    return ok


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="portfolio_archetype_adjacency_cli.py",
        description="Adjacency lint for the diverse-archetype manifest drafts "
                    "(spec §3 / §6.1) — read-only, offline, stdlib only.")
    ap.add_argument("--manifest", help="draft JSON path, or '-' for stdin")
    ap.add_argument("--spec", help="spec markdown to parse §3 tables from")
    ap.add_argument("--builtin", action="store_true",
                    help="use the frozen hand-computed builtin deck")
    ap.add_argument("--selfcheck", action="store_true",
                    help="run the frozen-law probes")
    ap.add_argument("--json", action="store_true",
                    help="render the JSON face instead of Markdown")
    ap.add_argument("--out", default="", help="write the face to this path")
    args = ap.parse_args(argv)

    if args.selfcheck:
        return 0 if selfcheck() else 2
    if not (args.manifest or args.spec or args.builtin):
        print(f"{MARKER}: one of --manifest / --spec / --builtin is required",
              file=sys.stderr)
        return 2
    try:
        sections, declared, source = read_source(args)
        res = build(sections, declared)
        res["source"] = source
        rendered = render_json(res) if args.json else render_markdown(res)
    except InputError as exc:
        print(f"{MARKER}: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"{MARKER}: {exc}", file=sys.stderr)
        return 2
    if args.out:
        Path(args.out).write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return res["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
