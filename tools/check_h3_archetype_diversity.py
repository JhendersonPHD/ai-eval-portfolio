#!/usr/bin/env python3
"""check_h3_archetype_diversity.py — W359 H3 visual archetype diversity linter.

Audits project video spec FILES (JSON: a list of clips, or an object of
named sections -> clip lists) against the diversity law of
docs/PORTFOLIO-DIVERSE-H3-VIDEO-UPGRADE-2026-12-26.md §6 automated lint
gates (1, 2, 5) plus the §2 palette-ownership and seed-block rules, so a
24-clip batch is rejected at authoring time before any GPU render:

  A1  clip declares no archetype                      -> finding
  A2  archetype outside A1..A8                        -> finding
  A3  gate 1 — two adjacent clips (display order =
      file order) share an archetype                  -> finding
  A4  A5 (motion-graphics-only) carried by a clip
      whose backend is an H3 render                   -> finding
  P1  no palette_id and no primary hex                -> finding
  P2  gate 2 — adjacent clips share a primary hex
      (case-insensitive)                              -> finding
  P3  same palette_id under two different archetypes
      (archetypes OWN their palettes — §2)            -> finding
  P4  identical bg/primary/accent triple under two
      different archetypes (shared palette family)    -> finding
  S1  seed missing or not an integer                  -> finding
  S2  gate 5 — duplicate seed across the batch        -> finding
  S3  seed inside the new archetype block family
      (761000..768999, i.e. 760000 + arch*1000 +
      clip) but the family disagrees with the
      declared archetype                              -> finding
  N1  seed sits in a legacy family (734xxx / 751xxx)  -> advisory
  N2  seed outside both the new block and legacy
      families                                        -> advisory

Global laws (S2, P3, P4) attribute the finding to the LATER clip in
(file, index) order, naming the first occurrence — deterministic.
Adjacent = same file, consecutive entries (per-section, spec §3).

Citations:
  PORTFOLIO-DIVERSE-H3-VIDEO-UPGRADE-2026-12-26.md §1.3 (fixed seed
    family 734001/751001 = the sameness symptom), §2 (one palette per
    archetype), §6 gate 1 adjacency, gate 2 "no two adjacent clips share
    primary hex; each clip declares palette_id", gate 5 "no duplicate
    noise_seed across the batch"; seed block
    `760000 + archetype_index*1000 + clip_index`.
  Dedup: scripts/portfolio_archetype_adjacency_cli.py lints the spec
    DRAFT (markdown §3 tables / draft JSON) for adjacency + variant rule;
    this tool lints SHIPPED/enriched clip spec JSON for adjacency PLUS
    palette + seed family law, which the draft linter never reads.

Exit-code law: 0 clean, 1 findings, 2 input/IO errors (read errors win).
Stdlib only. No clock. No network. Deterministic sort by
(file, index, law).
"""
import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/h3-archetype-diversity/v1"

_LAWS = ("A1", "A2", "A3", "A4", "P1", "P2", "P3", "P4", "S1", "S2", "S3")
_ADVS = ("N1", "N2")
_KINDS = {
    "A1": "archetype_missing",
    "A2": "archetype_unknown",
    "A3": "archetype_adjacent_repeat",
    "A4": "a5_on_h3_backend",
    "P1": "palette_decl_missing",
    "P2": "palette_primary_adjacent_repeat",
    "P3": "palette_id_cross_archetype",
    "P4": "palette_triple_cross_archetype",
    "S1": "seed_missing_or_not_int",
    "S2": "seed_duplicate",
    "S3": "seed_family_archetype_mismatch",
    "N1": "seed_legacy_family",
    "N2": "seed_outside_declared_families",
}

ARCHETYPES = tuple("A%d" % i for i in range(1, 9))
_H3_BACKEND_RE = re.compile(r"h3", re.I)
_HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_BLOCK_BASE = 760000
_LEGACY_FAMILIES = (734, 751)


def _seed_family(seed):
    return seed // 1000


def _family_archetype(seed):
    """Archetype index a block seed encodes, or None outside the block."""
    fam = _seed_family(seed)
    if _BLOCK_BASE + 1000 <= seed < _BLOCK_BASE + 9000:
        return fam - 760
    return None


def _is_bool_int(v):
    return isinstance(v, bool)


def _hex(v):
    """Normalize a declared hex; returns lowercase or None."""
    if isinstance(v, str) and _HEX_RE.match(v.strip()):
        return v.strip().lower()
    return None


def _clip_palette(clip):
    """(palette_id|None, bg, primary, accent) with hex normalization."""
    pid = clip.get("palette_id")
    pid = pid.strip() if isinstance(pid, str) and pid.strip() else None
    pal = clip.get("palette")
    bg = pr = ac = None
    if isinstance(pal, dict):
        bg, pr, ac = (_hex(pal.get("bg")), _hex(pal.get("primary")),
                      _hex(pal.get("accent")))
    if pr is None:
        pr = _hex(clip.get("primary"))
    return pid, bg, pr, ac


def _iter_clips(data):
    """Yield (section, index, clip) preserving file order. Fail closed."""
    if isinstance(data, list):
        sections = [("(list)", data)]
    elif isinstance(data, dict):
        sections = []
        for key in data:
            if not isinstance(data[key], list):
                raise ValueError("section %r must be a list" % key)
            sections.append((key, data[key]))
        if not sections:
            raise ValueError("payload declares no sections")
    else:
        raise ValueError("payload must be a JSON array or object")
    for name, clips in sections:
        for i, clip in enumerate(clips):
            if not isinstance(clip, dict):
                raise ValueError("%s[%d] must be an object" % (name, i))
            yield name, i, clip


def _slug(clip, section, i):
    s = clip.get("slug")
    return s if isinstance(s, str) and s.strip() else "%s[%d]" % (section, i)


def _audit_clip_local(section, i, clip, counts, findings, advisories):
    """Per-clip + adjacency laws; global family laws run in a 2nd pass."""
    def fire(law, detail):
        counts[law] += 1
        findings.append({"section": section, "index": i, "law": law,
                         "kind": _KINDS[law], "detail": detail})

    def adv(law, detail):
        counts[law] += 1
        advisories.append({"section": section, "index": i, "law": law,
                           "kind": _KINDS[law], "detail": detail})

    slug = _slug(clip, section, i)
    arch = clip.get("archetype")
    arch = arch.strip() if isinstance(arch, str) and arch.strip() else None
    arch_idx = None
    if arch is None:
        fire("A1", "%s declares no archetype" % slug)
    elif arch not in ARCHETYPES:
        fire("A2", "%s archetype %r outside A1..A8" % (slug, arch))
    else:
        arch_idx = int(arch[1:])
        backend = clip.get("backend_used") or clip.get("backend") or ""
        if arch == "A5" and _H3_BACKEND_RE.search(backend):
            fire("A4", "%s uses A5 (motion-graphics only) on H3 backend %r "
                       "(spec §2 variant rule)" % (slug, backend))

    pid, bg, pr, ac = _clip_palette(clip)
    if pid is None and pr is None:
        fire("P1", "%s declares neither palette_id nor a primary hex"
             % slug)

    seed = clip.get("seed", clip.get("noise_seed"))
    seed_ok = isinstance(seed, int) and not _is_bool_int(seed)
    if not seed_ok:
        fire("S1", "%s seed %r is missing or not an integer" % (slug, seed))
    else:
        fam = _seed_family(seed)
        fam_arch = _family_archetype(seed)
        if fam in _LEGACY_FAMILIES:
            adv("N1", "%s seed %d is in the legacy family %dxxx — migrate "
                      "to 760000+arch*1000+clip (spec §6)"
                % (slug, seed, fam))
        elif fam_arch is None:
            adv("N2", "%s seed %d sits outside the new archetype block "
                      "(761000..768999) and legacy families" % (slug, seed))
        elif arch_idx is not None and fam_arch != arch_idx:
            fire("S3", "%s seed %d encodes archetype family A%d but the "
                       "clip declares %s" % (slug, seed, fam_arch, arch))
    return {"slug": slug, "section": section, "index": i, "arch": arch,
            "arch_idx": arch_idx, "pid": pid, "primary": pr,
            "triple": (bg, pr, ac) if (bg and pr and ac) else None,
            "seed": seed if seed_ok else None}


def audit_json(name, text):
    """Audit one spec document; returns the per-file record."""
    findings = []
    advisories = []
    counts = {"clips_total": 0}
    counts.update({k: 0 for k in _LAWS + _ADVS})
    try:
        data = json.loads(text)
    except ValueError as exc:
        counts["J2"] = 1
        findings.append({"section": "(document)", "index": -1, "law": "J2",
                         "kind": "spec_json_parse_error",
                         "detail": "spec failed to parse as JSON: %s" % exc})
        return {"file": name, "counts": counts, "findings": findings,
                "advisories": advisories, "clips": []}

    rows = []
    try:
        for section, i, clip in _iter_clips(data):
            counts["clips_total"] += 1
            row = _audit_clip_local(section, i, clip, counts, findings,
                                    advisories)
            row["section"] = section
            row["file"] = name
            rows.append(row)
    except ValueError as exc:
        counts["J2"] = 1
        findings.append({"section": "(document)", "index": -1, "law": "J2",
                         "kind": "spec_json_shape_error",
                         "detail": "spec shape error: %s" % exc})
        return {"file": name, "counts": counts, "findings": findings,
                "advisories": advisories, "clips": len(rows)}

    # A3/P2 adjacency within each section, display order = file order.
    by_section = {}
    for row in rows:
        by_section.setdefault(row["section"], []).append(row)
    for section, sec_rows in by_section.items():
        for k in range(1, len(sec_rows)):
            prev, cur = sec_rows[k - 1], sec_rows[k]
            if cur["arch"] and prev["arch"] == cur["arch"]:
                counts["A3"] += 1
                findings.append({
                    "section": section, "index": cur["index"], "law": "A3",
                    "kind": _KINDS["A3"],
                    "detail": "%s[%d] %r and %s[%d] %r are adjacent and "
                              "share %s" % (section, prev["index"],
                                            prev["slug"], section,
                                            cur["index"], cur["slug"],
                                            cur["arch"])})
            if cur["primary"] and prev["primary"] == cur["primary"]:
                counts["P2"] += 1
                findings.append({
                    "section": section, "index": cur["index"], "law": "P2",
                    "kind": _KINDS["P2"],
                    "detail": "%s[%d] %r repeats primary hex %s from "
                              "adjacent %s[%d] %r (gate 2)"
                              % (section, prev["index"], prev["slug"],
                                 cur["primary"], section, cur["index"],
                                 cur["slug"])})
    findings.sort(key=lambda x: (x["index"], x["law"]))
    advisories.sort(key=lambda x: (x["index"], x["law"]))
    return {"file": name, "counts": counts, "findings": findings,
            "advisories": advisories, "clips": rows}


def _fire_global(rows, ref, law, detail):
    ref["counts"][law] += 1
    ref["findings"].append({"section": rows["section"],
                            "index": rows["index"], "law": law,
                            "kind": _KINDS[law], "detail": detail})


def audit_paths(paths):
    files = []
    for pth in paths:
        try:
            text = Path(pth).read_text(encoding="utf-8")
        except OSError as exc:
            files.append({"file": pth, "read_error": str(exc),
                          "counts": {k: 0 for k in
                                     ("clips_total",) + _LAWS + _ADVS},
                          "findings": [], "advisories": [], "clips": []})
            continue
        files.append(audit_json(pth, text))

    # Global batch laws across every file, in (file, index) order.
    first_seed, first_pid, first_triple = {}, {}, {}
    for f in files:
        if "read_error" in f or f["counts"].get("J2"):
            continue
        for row in f["clips"]:
            where = "%s %s[%d] %r" % (f["file"], row["section"],
                                      row["index"], row["slug"])
            if row["seed"] is not None:
                if row["seed"] in first_seed:
                    _fire_global(row, f, "S2",
                                 "%s duplicates seed %d first used at %s "
                                 "(gate 5)"
                                 % (where, row["seed"], first_seed[
                                     row["seed"]]))
                else:
                    first_seed[row["seed"]] = where
            if row["pid"]:
                key = row["pid"]
                if key in first_pid and row["arch"] and \
                        first_pid[key][0] != row["arch"]:
                    _fire_global(row, f, "P3",
                                 "%s reuses palette_id %r declared with "
                                 "archetype %s at %s (archetypes own their "
                                 "palettes, spec §2)"
                                 % (where, key, first_pid[key][0],
                                    first_pid[key][1]))
                elif key not in first_pid:
                    first_pid[key] = (row["arch"], where)
            if row["triple"]:
                hit = first_triple.get(row["triple"])
                if hit and row["arch"] and hit[0] != row["arch"]:
                    _fire_global(row, f, "P4",
                                 "%s shares the full palette triple %s with "
                                 "%s under archetype %s (distinct palette "
                                 "families required)"
                                 % (where, row["triple"], hit[1], hit[0]))
                elif hit is None:
                    first_triple[row["triple"]] = (row["arch"], where)

    all_findings, all_advisories = [], []
    for f in files:
        for x in f["findings"]:
            all_findings.append(dict(x, file=f["file"]))
        for x in f["advisories"]:
            all_advisories.append(dict(x, file=f["file"]))
    all_findings.sort(key=lambda x: (x["file"], x["index"], x["law"]))
    all_advisories.sort(key=lambda x: (x["file"], x["index"], x["law"]))

    return {"schema": SCHEMA, "files_scanned": len(files),
            "clips_total": sum(f["counts"]["clips_total"] for f in files),
            "by_law": {k: sum(f["counts"][k] for f in files) for k in _LAWS},
            "advisories": {k: sum(f["counts"][k] for f in files)
                           for k in _ADVS},
            "read_errors": sum(1 for f in files if "read_error" in f),
            "findings": all_findings, "advisories_list": all_advisories,
            "files": files}


def render_md(res):
    L = ["# h3-archetype-diversity audit", ""]
    L.append("schema: %s" % SCHEMA)
    L.append("")
    L.append("files_scanned: %d" % res["files_scanned"])
    L.append("clips_total: %d" % res["clips_total"])
    for k in _LAWS:
        L.append("%s %s: %d" % (k, _KINDS[k], res["by_law"][k]))
    for k in _ADVS:
        L.append("%s %s (advisory): %d" % (k, _KINDS[k],
                                           res["advisories"][k]))
    L.append("")
    for f in res["files"]:
        L.append("## %s" % f["file"])
        L.append("")
        if "read_error" in f:
            L.append("read error: %s" % f["read_error"])
            L.append("")
            continue
        L.append("clips: %d | findings: %d | advisories: %d"
                 % (f["counts"]["clips_total"], len(f["findings"]),
                    len(f["advisories"])))
        L.append("")
        if f["findings"]:
            L.append("### Findings")
            for x in f["findings"]:
                L.append("- %s: [%s] %s" % (_pos(x), x["law"], x["detail"]))
            L.append("")
        if f["advisories"]:
            L.append("### Advisories")
            for x in f["advisories"]:
                L.append("- %s: [%s] %s" % (_pos(x), x["law"], x["detail"]))
            L.append("")
    return "\n".join(L)


def _pos(x):
    return "(document)" if x["index"] < 0 else "%s[%d]" % (x["section"],
                                                           x["index"])


def main(argv):
    ap = argparse.ArgumentParser(
        prog="check_h3_archetype_diversity.py",
        description="H3 visual archetype diversity linter (W359, spec §6 "
                    "gates 1/2/5 + seed/palette family law).")
    ap.add_argument("paths", nargs="+", help="video spec JSON files")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    res = audit_paths(args.paths)
    if args.json:
        print(json.dumps(res, indent=2, sort_keys=True, default=str))
    elif args.md:
        print(render_md(res))
    elif not args.quiet:
        for x in res["findings"]:
            print("%s %s: [%s] %s" % (x["file"], _pos(x), x["law"],
                                      x["detail"]))
        for f in res["files"]:
            if "read_error" in f:
                print("%s: read error: %s" % (f["file"], f["read_error"]))
        if not res["findings"] and not res["read_errors"]:
            print("OK: %d clips in %d spec file(s), 0 findings"
                  % (res["clips_total"], res["files_scanned"]))
    if res["read_errors"]:
        return 2
    return 1 if res["findings"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
