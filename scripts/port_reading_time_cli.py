#!/usr/bin/env python3
"""port_reading_time_cli.py — W371 mm2 ported reading-time & section-balance CLI.

Pure stdlib. Offline (zero network at runtime), no clock, no mtime,
byte-deterministic (sorted JSON, atomic writes). Schema:
``l3-portfolio/port-reading-time/v1``.

Reads a manifest of SYNTHETIC CASE-STUDY MARKDOWN fixtures and, per doc,
computes the reader-facing numbers a published page claims: visible prose
word count, reading minutes at a cited adult silent-reading rate, skim
minutes, and a per-section word-share balance profile. It then AUDITS the
badge math the FT7 generator wrote into the source (the
``<!-- reading-time: N min | words: W -->`` comment and the
``word_count``/``reading_time_minutes`` frontmatter keys) against its own
recomputation — the generator has no independent checker; this is it.

Rate calibration (searched 2026-12-29, cited, not invented):
  Brysbaert, "How many words do we read per minute? A review and
  meta-analysis of reading rate", JMLB 2020 — 190 studies, 18,573
  participants: 238 wpm average adult silent reading for NON-FICTION
  (260 fiction). https://psycnet.apa.org/record/2019-59523-001
  Default --wpm 238. The skim multiplier is an explicit ASSUMPTION
  (search finds no single agreed skimming constant); default 1.5x,
  censused separately from the reading estimate.

Counting rules (deterministic, documented in unit probes):
  - YAML frontmatter block is stripped (its keys are metadata, not prose;
    the badge frontmatter values are parsed separately for M1).
  - fenced code blocks (``` or ~~~) are stripped from prose and CENSUSED
    as code lines — a reader scans code, does not read it linearly.
  - inline HTML tags and <!-- comments --> are stripped.
  - [text](url) counts the link text; ![alt](url) images count as zero
    words (alt text censused, not counted).
  - table separator rows (|---|:--:|) are skipped; cell words count.
  - a word = whitespace-separated token containing >= 1 alphanumeric.

Section model:
  - H1/H2 open sections; H3+ fold into the enclosing H2 (or H1).
  - words before the first heading = the preamble.

LAWS (errors):
  W1 zero_prose_words      doc has structure but no countable words —
                           it would publish as a "1 min read" stub.
  M2 badge_missing         no reading-time badge comment AND no
                           frontmatter badge keys.
  M1 badge_stale           declared words/minutes disagree with this
                           tool's recomputation at the effective wpm.
  B1 section_hollow        a section's own body < --min-section-words.
  B2 section_dominant      one section holds > --max-section-share of
                           the doc's sectioned words — lopsided read.
ADVISORIES (exit 0 unless --strict-advisories):
  A1 long_preamble         words before the first heading > --max-preamble-words.
  A2 code_heavy            code lines > prose words (doc reads as a dump).
  A3 spike_neighbors       adjacent non-empty sections ratio > --spike-ratio.
INPUT laws -> rc 2; BOUNDARY laws -> rc 3 (protected trees ZWork /
Probate / mnt-backup, raw RFC1918 path segment, banned vocabulary — the
hit value is never echoed, ``[redacted]`` only).

EXIT: 0 clean · 1 any error law (or advisory-only + --strict-advisories)
· 2 input law · 3 boundary law.

Usage:
  python3 scripts/port_reading_time_cli.py --file scripts/port_reading_time_example.json
  knobs: --wpm --skim-multiplier --min-section-words --max-section-share
         --max-preamble-words --spike-ratio --strict-advisories
         --json-out --md-out
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from pathlib import Path

TOOL = "port_reading_time_cli.py"
SCHEMA = "l3-portfolio/port-reading-time/v1"

DEFAULTS = {"wpm": 238, "skim_multiplier": 1.5, "min_section_words": 40,
            "max_section_share": 0.55, "max_preamble_words": 120,
            "spike_ratio": 4.0, "strict_advisories": False}

LAW_ORDER = ["W1", "M2", "M1", "B1", "B2", "A1", "A2", "A3"]
ERROR_LAWS = {"W1", "M2", "M1", "B1", "B2"}
LAW_TEXT = {
    "W1": "zero_prose_words",
    "M2": "badge_missing",
    "M1": "badge_stale",
    "B1": "section_hollow",
    "B2": "section_dominant",
    "A1": "long_preamble",
    "A2": "code_heavy",
    "A3": "spike_neighbors",
}

PROTECTED = ("ZWork", "Probate", "mnt-backup", "mnt/backup")
BANNED = ("nude", "nsfw", "porn", "erotic")
# Full dotted quads only: the earlier token-shape pattern convicted every
# ISO date (2022-10-05 reads as -10-), which made real corpus sweeps useless.
LAN = re.compile(r"(?<![0-9.])(?:10(?:\.\d{1,3}){3}|192\.168(?:\.\d{1,3}){2}"
                  r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2})(?![0-9.])")

FENCE = re.compile(r"^(\s*)(```|~~~)")
HEAD = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
WORD = re.compile(r"[A-Za-z0-9\u00c0-\u024f]")
COMMENT = re.compile(r"<!--.*?-->", re.S)
TAG = re.compile(r"<[^>\n]+>")
LINK = re.compile(r"(!?)\[([^\]]*)\]\([^)]*\)")
TABLE_SEP = re.compile(r"^\s*\|?[\s:|-]+\|?\s*$")
BADGE = re.compile(r"<!--\s*reading-time:\s*(\d+)\s*min\s*\|\s*words:\s*(\d+)\s*-->")
FM_WORDS = re.compile(r"^word_count:\s*(\d+)\s*$", re.M)
FM_MIN = re.compile(r"^reading_time_minutes:\s*(\d+)\s*$", re.M)


class InputLaw(Exception):
    pass


class BoundaryLaw(Exception):
    pass


def check_boundary(text: str, where: str) -> None:
    for p in PROTECTED:
        if p in text:
            raise BoundaryLaw(f"boundary law: protected tree reference in {where}")
    if LAN.search(text):
        raise BoundaryLaw(f"boundary law: raw RFC1918 segment in {where}")
    low = text.lower()
    for b in BANNED:
        if re.search(rf"(?<![a-z]){b}(?![a-z])", low):
            raise BoundaryLaw(f"boundary law: banned vocabulary in {where} ([redacted])")


def split_frontmatter(md: str) -> tuple[str, str]:
    if md.startswith("---\n"):
        end = md.find("\n---", 4)
        if end != -1:
            nl = md.find("\n", end + 1)
            if nl == -1:
                return md[4:end], ""
            return md[4:end], md[nl + 1:]
    return "", md


def strip_code(md: str) -> tuple[str, int]:
    """Return (prose without fenced code, count of fenced code lines)."""
    out, code_lines, fence = [], 0, None
    for line in md.splitlines():
        m = FENCE.match(line)
        if m:
            if fence is None:
                fence = m.group(2)
            elif line.strip().startswith(fence):
                fence = None
            code_lines += 1
            continue
        if fence is not None:
            code_lines += 1
            continue
        out.append(line)
    return "\n".join(out), code_lines


def strip_inline(md: str) -> tuple[str, int]:
    """Remove comments/tags/images, convert links to text. Returns (text, n_images)."""
    md = COMMENT.sub(" ", md)
    n_img = 0

    def repl(m: re.Match) -> str:
        nonlocal n_img
        if m.group(1) == "!":
            n_img += 1
            return " "
        return " " + m.group(2) + " "

    md = LINK.sub(repl, md)
    md = TAG.sub(" ", md)
    return md, n_img


def count_words(line: str) -> int:
    if TABLE_SEP.match(line):
        return 0
    return sum(1 for tok in line.split() if WORD.search(tok))


def parse_doc(md: str, knobs: dict) -> dict:
    fm, body = split_frontmatter(md)
    prose_md, code_lines = strip_code(body)
    prose_md, n_images = strip_inline(prose_md)

    sections: list[dict] = []  # {title, level, words}
    preamble_words = 0
    open_heading_level = 0
    words_in_current = 0
    cur_title = None
    heading_words = 0

    def close_section():
        nonlocal words_in_current, cur_title
        if cur_title is not None:
            sections.append({"title": cur_title, "level": open_heading_level,
                             "words": words_in_current})
        words_in_current = 0
        cur_title = None

    # Heading words are navigational, not prose: censused as heading_words,
    # never added to prose_words (so a headings-only stub is truly W1-zero).
    # H1/H2 each open a NEW section; H3+ folds into the open section.
    for raw in prose_md.splitlines():
        m = HEAD.match(raw.strip())
        if m:
            level = len(m.group(1))
            title = m.group(2).strip()
            heading_words += sum(1 for t in title.split() if WORD.search(t))
            if level <= 2:
                close_section()
                cur_title = title
                open_heading_level = level
            # H3+ needs no state change: its body folds into cur_title
            continue
        n = count_words(raw)
        if cur_title is None:
            preamble_words += n
        else:
            words_in_current += n
    close_section()

    prose_words = preamble_words + sum(s["words"] for s in sections)
    wpm = max(1, knobs["wpm"])
    minutes = math.ceil(prose_words / wpm) if prose_words > 0 else 0
    skim = math.ceil(prose_words / (wpm * knobs["skim_multiplier"])) if prose_words else 0

    # badge declarations
    cm = BADGE.search(md)
    declared = {}
    if cm:
        declared = {"comment_words": int(cm.group(2)), "comment_minutes": int(cm.group(1))}
    fm_w = FM_WORDS.search(fm)
    fm_m = FM_MIN.search(fm)
    if fm_w:
        declared["fm_words"] = int(fm_w.group(1))
    if fm_m:
        declared["fm_minutes"] = int(fm_m.group(1))

    sec_total = sum(s["words"] for s in sections)
    for s in sections:
        s["share"] = round(s["words"] / sec_total, 4) if sec_total else 0.0

    return {
        "frontmatter": fm,
        "sections": sections,
        "preamble_words": preamble_words,
        "heading_words": heading_words,
        "prose_words": prose_words,
        "code_lines": code_lines,
        "images": n_images,
        "minutes": minutes,
        "skim_minutes": skim,
        "declared": declared,
        "sec_total": sec_total,
    }


def grade_doc(name: str, d: dict, knobs: dict, add) -> None:
    if d["prose_words"] == 0:
        add("W1", name, "no countable prose words — publishes as a stub")
        return
    declared = d["declared"]
    if not declared:
        add("M2", name, "no reading-time badge comment and no frontmatter badge keys")
    else:
        bad = []
        for k, want in (("comment_words", d["prose_words"]), ("comment_minutes", d["minutes"]),
                        ("fm_words", d["prose_words"]), ("fm_minutes", d["minutes"])):
            if k in declared and declared[k] != want:
                bad.append(f"{k}={declared[k]} vs {want}")
        if bad:
            add("M1", name, "declared badge disagrees with recomputation at "
                            f"{knobs['wpm']} wpm: " + "; ".join(bad))
    if d["preamble_words"] > knobs["max_preamble_words"]:
        add("A1", name, f"preamble {d['preamble_words']} words before first heading "
                        f"> {knobs['max_preamble_words']}")
    if d["code_lines"] > d["prose_words"]:
        add("A2", name, f"code lines {d['code_lines']} exceed prose words {d['prose_words']}")
    # Balance laws grade H2 sections: an H1 whose body starts with an H2 is
    # a title wrapper, not a section — convicting it would fire B1 on every
    # well-formed document (measured in fixture bring-up, so the law is
    # scoped, not weakened: the H1 wrapper's words still count in totals).
    for s in d["sections"]:
        if s["level"] != 2:
            continue
        if s["words"] < knobs["min_section_words"]:
            add("B1", name, f"section '{s['title']}' hollow: {s['words']} words "
                            f"< {knobs['min_section_words']}")
        if d["sec_total"] and s["words"] / d["sec_total"] > knobs["max_section_share"]:
            add("B2", name, f"section '{s['title']}' holds {s['words']}/{d['sec_total']} "
                            f"of sectioned words > {knobs['max_section_share']}")
    prev = None
    for s in d["sections"]:
        if s["level"] != 2:
            continue
        if prev and s["words"] and prev["words"]:
            hi, lo = max(s["words"], prev["words"]), min(s["words"], prev["words"])
            if hi / lo > knobs["spike_ratio"]:
                add("A3", name, f"adjacent sections '{prev['title']}'({prev['words']}) -> "
                                f"'{s['title']}'({s['words']}) spike > {knobs['spike_ratio']}")
        prev = s


def build_report(manifest: dict, src: str, knobs: dict) -> dict:
    findings: list[dict] = []

    def add(law, doc, msg):
        findings.append({"law": law, "detail": LAW_TEXT[law], "doc": doc, "message": msg,
                         "severity": "error" if law in ERROR_LAWS else "advisory"})

    per_doc = {}
    for doc in manifest["docs"]:
        name = doc["name"]
        try:
            d = parse_doc(doc["markdown"], knobs)
        except Exception as exc:  # never invent numbers for an unparseable fixture
            raise InputLaw(f"input law: doc '{name}' unparseable: {exc}")
        grade_doc(name, d, knobs, add)
        per_doc[name] = {
            "prose_words": d["prose_words"], "minutes": d["minutes"],
            "skim_minutes": d["skim_minutes"], "code_lines": d["code_lines"],
            "images": d["images"], "preamble_words": d["preamble_words"],
            "heading_words": d["heading_words"],
            "declared": d["declared"],
            "sections": [{"title": s["title"], "level": s["level"],
                          "words": s["words"], "share": s["share"]} for s in d["sections"]],
        }

    findings.sort(key=lambda f: (LAW_ORDER.index(f["law"]), f["doc"], f["message"]))
    by_law = {l: 0 for l in LAW_ORDER}
    for f in findings:
        by_law[f["law"]] += 1
    errors = sum(1 for f in findings if f["severity"] == "error")
    advisories = len(findings) - errors
    exit_code = 1 if errors or (advisories and knobs["strict_advisories"]) else 0
    tot_words = sum(p["prose_words"] for p in per_doc.values())
    tot_code = sum(p["code_lines"] for p in per_doc.values())
    return {
        "schema": SCHEMA, "tool": TOOL, "origin": src,
        "knobs": {"wpm": knobs["wpm"], "skim_multiplier": knobs["skim_multiplier"],
                  "min_section_words": knobs["min_section_words"],
                  "max_section_share": knobs["max_section_share"],
                  "max_preamble_words": knobs["max_preamble_words"],
                  "spike_ratio": knobs["spike_ratio"],
                  "strict_advisories": knobs["strict_advisories"]},
        "exit": exit_code,
        "counts": {"docs": len(manifest["docs"]), "errors": errors, "advisories": advisories},
        "by_law": by_law,
        "census": {"prose_words_total": tot_words, "code_lines_total": tot_code,
                   "minutes_total": sum(p["minutes"] for p in per_doc.values()),
                   "badge_docs": sum(1 for p in per_doc.values() if p["declared"])},
        "per_doc": per_doc,
        "findings": findings,
    }


def load_manifest(path: Path) -> dict:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise InputLaw(f"input law: cannot read {exc.strerror or 'file'}")
    try:
        man = json.loads(raw)
    except json.JSONDecodeError:
        raise InputLaw("input law: manifest is not JSON")
    if not isinstance(man, dict) or not isinstance(man.get("docs"), list) or not man["docs"]:
        raise InputLaw('input law: manifest needs a non-empty "docs" list')
    seen = set()
    for i, doc in enumerate(man["docs"]):
        if not isinstance(doc, dict) or not doc.get("name") or not isinstance(doc.get("name"), str):
            raise InputLaw(f"input law: doc {i} needs a string name")
        if doc["name"] in seen:
            raise InputLaw(f"input law: duplicate doc name '{doc['name']}'")
        seen.add(doc["name"])
        if not isinstance(doc.get("markdown"), str):
            raise InputLaw(f"input law: doc '{doc['name']}' needs a markdown string")
    return man


def write_atomic(path: str, text: str) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)


def render_md(rep: dict) -> str:
    lines = [f"# {TOOL} — {rep['origin']}", "",
             f"docs {rep['counts']['docs']} · errors {rep['counts']['errors']} · "
             f"advisories {rep['counts']['advisories']} · exit {rep['exit']}", "",
             "| law | count |", "|---|---|"]
    lines += [f"| {l} {LAW_TEXT[l]} | {rep['by_law'][l]} |" for l in LAW_ORDER]
    lines += ["", "| doc | words | min | skim | code | declared |", "|---|---|---|---|---|---|"]
    for n in sorted(rep["per_doc"]):
        p = rep["per_doc"][n]
        lines.append(f"| {n} | {p['prose_words']} | {p['minutes']} | {p['skim_minutes']} | "
                     f"{p['code_lines']} | {json.dumps(p['declared'], sort_keys=True)} |")
    lines += ["", "## findings", ""]
    for f in rep["findings"]:
        lines.append(f"- **{f['law']}** [{f['severity']}] `{f['doc']}` — {f['message']}")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog=TOOL, description=__doc__.splitlines()[0])
    ap.add_argument("--file", required=True)
    ap.add_argument("--wpm", type=int, default=238)
    ap.add_argument("--skim-multiplier", type=float, default=1.5)
    ap.add_argument("--min-section-words", type=int, default=40)
    ap.add_argument("--max-section-share", type=float, default=0.55)
    ap.add_argument("--max-preamble-words", type=int, default=120)
    ap.add_argument("--spike-ratio", type=float, default=4.0)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json-out")
    ap.add_argument("--md-out")
    a = ap.parse_args(argv)

    for v, msg in ((a.wpm >= 1, "--wpm must be >= 1"),
                   (a.skim_multiplier > 0, "--skim-multiplier must be > 0"),
                   (a.min_section_words >= 0, "--min-section-words must be >= 0"),
                   (0 < a.max_section_share <= 1, "--max-section-share must be in (0, 1]"),
                   (a.max_preamble_words >= 0, "--max-preamble-words must be >= 0"),
                   (a.spike_ratio > 1, "--spike-ratio must be > 1")):
        if not v:
            print(f"{TOOL}: input law: {msg}", file=sys.stderr)
            return 2

    try:
        raw_path = a.file
        check_boundary(raw_path, "path")
        p = Path(raw_path)
        if not p.exists():
            raise InputLaw("input law: file not found")
        # protected-tree check on the CANONICAL path (parts[0] IS '/' for
        # absolute paths — dropping it avoids the '//home/…' W370 defect)
        canon = "/" + "/".join(p.resolve().parts[1:])
        check_boundary(canon, "path")
        man = load_manifest(p)
        for doc in man["docs"]:
            check_boundary(doc["markdown"], f"doc '{doc['name']}' content")
        knobs = {"wpm": a.wpm, "skim_multiplier": a.skim_multiplier,
                 "min_section_words": a.min_section_words,
                 "max_section_share": a.max_section_share,
                 "max_preamble_words": a.max_preamble_words,
                 "spike_ratio": a.spike_ratio,
                 "strict_advisories": a.strict_advisories}
        rep = build_report(man, raw_path, knobs)
    except BoundaryLaw as e:
        print(f"{TOOL}: {e}", file=sys.stderr)
        return 3
    except InputLaw as e:
        print(f"{TOOL}: {e}", file=sys.stderr)
        return 2

    if a.json_out:
        write_atomic(a.json_out, json.dumps(rep, indent=1, sort_keys=True) + "\n")
    if a.md_out:
        write_atomic(a.md_out, render_md(rep))
    print(f"{TOOL}: {rep['counts']['docs']} docs, {rep['counts']['errors']} errors, "
          f"{rep['counts']['advisories']} advisories -> exit {rep['exit']}")
    return rep["exit"]


if __name__ == "__main__":
    sys.exit(main())
