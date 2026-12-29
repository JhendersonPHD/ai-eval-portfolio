#!/usr/bin/env python3
"""narration_pacing_cli.py — 30s explainer narration word-count & beat-pacing
validator (storyboard JSON -> MD/JSON).

Schema: ``l3-portfolio/narration-pacing/v1``

Read-only, pure stdlib, offline, deterministic (no clock, no mtime, no
network; every list sorted; JSON via ``json.dumps(sort_keys=True)`` so two
runs are byte-identical).

WHAT IT ANSWERS
  For every storyboard in a ``l3-portfolio/video-storyboards-30s/v1`` file:
  can the declared narration actually be SPOKEN inside the declared
  runtime, does the declared word count match the script it claims to
  count, and do the shot windows tile the runtime at the pacing the file's
  own convention promises?

WHY THIS AXIS — incumbency census (docstrings + sources read 2026-12-29;
all stay in force, this CLI re-judges none of their axes):
  * ``tools/storyboard_html.py`` (W279) is the closest neighbour and owns
    the PER-SCENE CAPTION timing badge: est = len(caption.split())/2.5 must
    fit the scene's own window. It reads ``scenes[].caption`` in
    ``storyboard-html/v1``; the shipped storyboards have NO ``scenes`` key
    at all — they carry ``narration.script`` plus ``shot_list[].window_s``
    strings — so it cannot open them, and it never compares a declared
    ``word_count`` or ``wpm_target`` with anything. Its badge is advisory
    render text, never an exit code.
  * ``scripts/check_chapter_cue_sheet.py`` (W183) and
    ``scripts/check_chapter_cue_audit.py`` (W322/W331) own gap / overlap /
    monotonic / duration / budget laws over numeric ``start_s``+``end_s``
    cue sheets and ``.vtt`` files. Neither parses a ``"0.0-6.0"`` window
    string, and neither knows a word count exists.
  * ``scripts/port_intro_chapter_timeline_cli.py`` (W458) owns the 96.7s
    INTRO timeline (monotonic starts, 6.5s presenter boundary, chapter sum
    vs clip duration). Different artifact, no narration.
  * ``scripts/check_case_study_word_budget.py`` (W252) and
    ``scripts/case_study_badge_reconcile_cli.py`` (D1 declared-vs-recomputed
    word_count) count words in rendered HTML pages. A narration script is
    JSON text, not a page; neither opens a storyboard.
  * ``scripts/build_h3_clip_showcase_data.py`` and
    ``scripts/build_video_chapters.py`` CONSUME storyboards/manifests to
    emit site data. They never validate narration or pacing.

So the failure this tool is named for is invisible to all of them: a
storyboard that declares ``word_count: 61`` over a 96-word script, or a
script that needs 41s at the declared 150 wpm inside a 30.0s clip, or shot
windows that stop at 27.0s and leave three seconds of the runtime to
nobody. Every consumer still renders; the voiceover simply does not fit.

LAWS
  N1 word_count_drift   ERROR     declared narration.word_count != the
                                   recomputed word count of the script
  N2 runtime_overrun    ERROR     words / (wpm/60) exceeds duration_s by
                                   more than --tolerance seconds (default
                                   0.5) — the script cannot be spoken in
                                   the runtime it declares
  N3 wpm_drift          ERROR     declared narration.wpm_target disagrees
                                   with the file's narration_convention
                                   wpm_target (when the convention
                                   declares one)
  N4 duration_drift     ERROR     storyboard duration_s disagrees with the
                                   file's narration_convention duration_s
  W1 window_unparseable ERROR     a shot window_s is not ``<float>-<float>``
  W2 window_coverage    ERROR     the shot windows do not tile
                                   [0, duration_s]: a gap, an overlap, a
                                   non-zero first start, or a last end
                                   that misses the runtime
  R1 role_missing       ERROR     a role required by the file's
                                   narration_convention pattern is absent
                                   from the shot_list roles
  A1 budget_out_of_band ADVISORY  recomputed words fall outside the
                                   convention's declared word budget band
  A2 script_empty       ADVISORY  the script has zero words
  A3 duplicate_id       ADVISORY  one storyboard id appears more than once
                                   in a file

Word counting is a whitespace split of the script (``len(script.split())``)
— deliberately the same rule the live corpus used to produce its declared
``word_count`` values, so N1 measures DRIFT rather than re-litigating a
tokenizer. A number is a word; a hyphenated compound is one word.

rc  0 clean (advisories allowed) / 1 any ERROR (or any advisory under
--strict-advisories) / 2 input law (unreadable file, bad JSON, not an
object, no ``storyboards`` list, zero storyboards).

Stdlib only, offline, clockless.
"""

from __future__ import annotations

import argparse
import json
import re
import sys

SCHEMA = "l3-portfolio/narration-pacing/v1"
STORYBOARD_SCHEMA = "l3-portfolio/video-storyboards-30s/v1"

WINDOW_RE = re.compile(r"^\s*(-?[0-9]*\.?[0-9]+)\s*-\s*(-?[0-9]*\.?[0-9]+)\s*$")
BUDGET_RE = re.compile(r"(\d+)\s*(?:-|–|to)\s*(\d+)\s*words", re.I)

DEFAULT_WPM = 150.0
DEFAULT_DURATION = 30.0
DEFAULT_BUDGET = (60, 95)
ROLE_SPLIT_RE = re.compile(r"\s*(?:->|→|>|,|;)\s*")

LAWS = {
    "N1": "word_count_drift - declared narration.word_count != recomputed script words",
    "N2": "runtime_overrun - script cannot be spoken inside duration_s at the declared wpm",
    "N3": "wpm_drift - declared wpm_target disagrees with the file's narration_convention",
    "N4": "duration_drift - storyboard duration_s disagrees with the convention duration_s",
    "W1": "window_unparseable - a shot window_s is not <float>-<float>",
    "W2": "window_coverage - shot windows do not tile [0, duration_s]",
    "R1": "role_missing - a convention pattern role is absent from the shot_list",
    "A1": "budget_out_of_band - words outside the convention word budget",
    "A2": "script_empty - the script has zero words",
    "A3": "duplicate_id - one storyboard id appears more than once in a file",
}


class InputLaw(Exception):
    """rc 2."""


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def count_words(script):
    return len((script or "").split())


def parse_window(raw):
    """Return ``(start, end)`` or ``None``."""
    if not isinstance(raw, str):
        return None
    m = WINDOW_RE.match(raw)
    if not m:
        return None
    try:
        return float(m.group(1)), float(m.group(2))
    except ValueError:
        return None


def parse_budget(raw):
    """Return ``(lo, hi)`` from a free-text convention string, else None."""
    if not isinstance(raw, str):
        return None
    m = BUDGET_RE.search(raw)
    if not m:
        return None
    lo, hi = int(m.group(1)), int(m.group(2))
    return (lo, hi) if lo <= hi else (hi, lo)


def parse_roles(raw):
    """Split a convention pattern into ordered role ALTERNATIVES.

    ``"hook/problem -> mechanism -> measured impact -> proof close"`` yields
    ``[["hook", "problem"], ["mechanism"], ["measured impact"],
    ["proof close"]]`` — a ``/`` inside one beat is an alternation (the beat
    may be authored as either role), NOT one literal role name. Treating it
    as a literal made every live storyboard a false R1.
    """
    if not isinstance(raw, str):
        return []
    beats = []
    for beat in ROLE_SPLIT_RE.split(raw):
        alts = [a.strip().lower() for a in beat.split("/")]
        alts = [a for a in alts if a]
        if alts:
            beats.append(alts)
    return beats


def load(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        raise InputLaw("cannot read %s: %s" % (path, exc.strerror or exc))
    try:
        d = json.loads(text)
    except ValueError as exc:
        raise InputLaw("not valid JSON: %s (%s)" % (path, exc))
    if not isinstance(d, dict):
        raise InputLaw("top level is not an object: %s" % path)
    sbs = d.get("storyboards")
    if not isinstance(sbs, list) or not sbs:
        raise InputLaw("no non-empty 'storyboards' list in %s" % path)
    for i, sb in enumerate(sbs):
        if not isinstance(sb, dict):
            raise InputLaw("storyboards[%d] is not an object in %s" % (i, path))
    return d


def analyse(path, tolerance=0.5, strict_advisories=False):
    d = load(path)
    conv = d.get("narration_convention")
    conv = conv if isinstance(conv, dict) else {}

    conv_wpm = conv.get("wpm_target")
    conv_wpm = float(conv_wpm) if is_num(conv_wpm) and conv_wpm > 0 else None
    conv_dur = conv.get("duration_s")
    conv_dur = float(conv_dur) if is_num(conv_dur) and conv_dur > 0 else None
    budget = parse_budget(conv.get("word_budget")) or DEFAULT_BUDGET
    roles_required = parse_roles(conv.get("pattern"))

    findings = []
    seen_ids = {}
    boards = []

    for idx, sb in enumerate(d["storyboards"]):
        sid = sb.get("id")
        sid = str(sid) if sid is not None else "storyboards[%d]" % idx
        findings_before = len(findings)

        def add(law, detail, grade="ERROR"):
            findings.append({
                "law": law,
                "grade": grade,
                "file": path,
                "id": sid,
                "detail": detail,
            })

        if sid in seen_ids:
            add("A3", "id %r also used by storyboards[%d]" % (sid, seen_ids[sid]),
                "ADVISORY")
        else:
            seen_ids[sid] = idx

        narr = sb.get("narration")
        narr = narr if isinstance(narr, dict) else {}
        script = narr.get("script")
        script = script if isinstance(script, str) else ""
        words = count_words(script)

        duration = sb.get("duration_s")
        duration = float(duration) if is_num(duration) and duration > 0 else None
        if duration is None:
            duration = conv_dur if conv_dur is not None else DEFAULT_DURATION

        wpm = narr.get("wpm_target")
        wpm = float(wpm) if is_num(wpm) and wpm > 0 else None

        # N4 duration vs convention
        if conv_dur is not None and is_num(sb.get("duration_s")) and sb["duration_s"] > 0:
            if abs(float(sb["duration_s"]) - conv_dur) > 1e-9:
                add("N4", "duration_s %s disagrees with convention duration_s %s"
                    % (sb["duration_s"], conv_dur))

        # N3 wpm vs convention
        if conv_wpm is not None and wpm is not None and abs(wpm - conv_wpm) > 1e-9:
            add("N3", "wpm_target %s disagrees with convention wpm_target %s"
                % (narr.get("wpm_target"), conv_wpm))

        # N1 declared vs recomputed word count
        declared = narr.get("word_count")
        if is_num(declared) and int(declared) != words:
            add("N1", "declared word_count %d but the script has %d words "
                     "(delta %+d)" % (int(declared), words, words - int(declared)))

        # N2 runtime feasibility
        eff_wpm = wpm if wpm is not None else (conv_wpm or DEFAULT_WPM)
        spoken_s = words / (eff_wpm / 60.0)
        overrun = spoken_s - duration
        if overrun > tolerance:
            add("N2", "%d words at %.0f wpm needs %.2fs but duration_s is %.2fs "
                     "(over by %.2fs, tolerance %.2fs)"
                % (words, eff_wpm, spoken_s, duration, overrun, tolerance))

        # A1 budget band
        if words and not (budget[0] <= words <= budget[1]):
            add("A1", "%d words outside the convention budget %d-%d words"
                % (words, budget[0], budget[1]), "ADVISORY")

        # A2 empty script
        if not words:
            add("A2", "narration.script has zero words", "ADVISORY")

        # W1/W2 shot windows
        shots = sb.get("shot_list")
        shots = shots if isinstance(shots, list) else []
        windows = []
        for si, shot in enumerate(shots):
            raw = shot.get("window_s") if isinstance(shot, dict) else None
            w = parse_window(raw)
            if w is None:
                add("W1", "shot_list[%d].window_s %r is not <float>-<float>"
                    % (si, raw))
            else:
                windows.append((si, w[0], w[1]))

        if windows:
            first_start = windows[0][1]
            last_end = windows[-1][2]
            if abs(first_start) > 1e-9:
                add("W2", "first shot window starts at %.3fs, not 0.0 "
                         "(%.3fs of runtime unowned)" % (first_start, first_start))
            if abs(last_end - duration) > 1e-6:
                add("W2", "last shot window ends at %.3fs but duration_s is %.3fs "
                         "(%.3fs of runtime unowned)"
                    % (last_end, duration, duration - last_end))
            for (pi, ps, pe), (ni, ns, ne) in zip(windows, windows[1:]):
                if ns - pe > 1e-9:
                    add("W2", "gap of %.3fs between shot_list[%d] (ends %.3fs) "
                             "and shot_list[%d] (starts %.3fs)"
                        % (ns - pe, pi, pe, ni, ns))
                elif pe - ns > 1e-9:
                    add("W2", "overlap of %.3fs between shot_list[%d] (ends %.3fs) "
                             "and shot_list[%d] (starts %.3fs)"
                        % (pe - ns, pi, pe, ni, ns))
            for si, s, e in windows:
                if e - s <= 0:
                    add("W2", "shot_list[%d] window %.3f-%.3f has non-positive "
                             "length %.3fs" % (si, s, e, e - s))

        # R1 convention beats present (each beat is a set of alternatives)
        if roles_required:
            present = set()
            for shot in shots:
                if isinstance(shot, dict):
                    r = shot.get("role")
                    if isinstance(r, str):
                        present.add(r.strip().lower())
            missing = [b for b in roles_required
                       if not any(alt in present for alt in b)]
            if missing:
                add("R1", "convention pattern requires %s but shot_list roles "
                         "are missing %s (present: %s)"
                    % (conv.get("pattern"),
                       " / ".join("|".join(b) for b in missing),
                       ", ".join(sorted(present)) or "none"))

        boards.append({
            "file": path,
            "id": sid,
            "index": idx,
            "slug": sb.get("slug"),
            "title": sb.get("title"),
            "case_study_page": sb.get("case_study_page"),
            "duration_s": round(duration, 6),
            "declared_duration_s": sb.get("duration_s") if is_num(sb.get("duration_s")) else None,
            "wpm_target": wpm,
            "effective_wpm": eff_wpm,
            "declared_word_count": int(declared) if is_num(declared) else None,
            "recomputed_words": words,
            "spoken_s": round(spoken_s, 4),
            "runtime_slack_s": round(duration - spoken_s, 4),
            "shots": len(shots),
            "windows_parsed": len(windows),
            "window_span_s": round(windows[-1][2] - windows[0][1], 6) if windows else 0.0,
            "findings": len(findings) - findings_before,
        })

    findings.sort(key=lambda f: (f["file"], f["id"], f["law"], f["detail"]))
    errors = sum(1 for f in findings if f["grade"] == "ERROR")
    advisories = sum(1 for f in findings if f["grade"] == "ADVISORY")
    rc = 1 if (errors or (strict_advisories and advisories)) else 0
    return {
        "schema": SCHEMA,
        "input_schema": d.get("schema"),
        "files": [path],
        "tolerance": tolerance,
        "strict_advisories": strict_advisories,
        "rc": rc,
        "convention": {
            "wpm_target": conv_wpm,
            "duration_s": conv_dur,
            "word_budget": list(budget),
            "pattern": conv.get("pattern"),
            "roles_required": roles_required,
        },
        "census": {
            "storyboards": len(boards),
            "words_total": sum(b["recomputed_words"] for b in boards),
            "words_min": min((b["recomputed_words"] for b in boards), default=0),
            "words_max": max((b["recomputed_words"] for b in boards), default=0),
            "shots_total": sum(b["shots"] for b in boards),
            "windows_unparsed": sum(b["shots"] - b["windows_parsed"] for b in boards),
            "errors": errors,
            "advisories": advisories,
        },
        "storyboards": sorted(boards, key=lambda b: (b["file"], b["index"])),
        "findings": findings,
        "laws": LAWS,
    }


def merge(results):
    if len(results) == 1:
        return results[0]
    base = dict(results[0])
    base["files"] = sorted({f for r in results for f in r["files"]})
    base["storyboards"] = sorted(
        [b for r in results for b in r["storyboards"]],
        key=lambda b: (b["file"], b["index"]))
    base["findings"] = sorted(
        [f for r in results for f in r["findings"]],
        key=lambda f: (f["file"], f["id"], f["law"], f["detail"]))
    boards = base["storyboards"]
    errors = sum(1 for f in base["findings"] if f["grade"] == "ERROR")
    advisories = sum(1 for f in base["findings"] if f["grade"] == "ADVISORY")
    base["census"] = {
        "storyboards": len(boards),
        "words_total": sum(b["recomputed_words"] for b in boards),
        "words_min": min((b["recomputed_words"] for b in boards), default=0),
        "words_max": max((b["recomputed_words"] for b in boards), default=0),
        "shots_total": sum(b["shots"] for b in boards),
        "windows_unparsed": sum(b["shots"] - b["windows_parsed"] for b in boards),
        "errors": errors,
        "advisories": advisories,
    }
    base["rc"] = 1 if (errors or (base["strict_advisories"] and advisories)) else 0
    return base


def render_md(d):
    out = []
    out.append("# Narration word-count & beat pacing — `%s`" % d["schema"])
    out.append("")
    out.append("Files: %s" % ", ".join("`%s`" % f for f in d["files"]))
    out.append("")
    out.append("rc: %d · tolerance: %.2fs · strict advisories: %s"
               % (d["rc"], d["tolerance"], d["strict_advisories"]))
    out.append("")
    c = d["convention"]
    out.append("Convention: wpm %s · duration %s · budget %d-%d words · pattern %s"
               % (c["wpm_target"], c["duration_s"], c["word_budget"][0],
                  c["word_budget"][1], c["pattern"]))
    out.append("")
    out.append("|census|value|")
    out.append("|---|---:|")
    for k in sorted(d["census"]):
        out.append("| %s | %d |" % (k, d["census"][k]))
    out.append("")
    out.append("## Storyboards")
    out.append("")
    out.append("|id|words (declared/recomputed)|wpm|spoken_s|slack_s|shots|windows|findings|")
    out.append("|---|---|---|---|---|---|---|---|")
    for b in d["storyboards"]:
        out.append("| %s | %s / %d | %s | %.2f | %+.2f | %d | %d | %d |"
                   % (b["id"], b["declared_word_count"], b["recomputed_words"],
                      b["wpm_target"], b["spoken_s"], b["runtime_slack_s"],
                      b["shots"], b["windows_parsed"], b["findings"]))
    out.append("")
    errs = [f for f in d["findings"] if f["grade"] == "ERROR"]
    advs = [f for f in d["findings"] if f["grade"] == "ADVISORY"]
    for title, rows in (("Errors", errs), ("Advisories", advs)):
        out.append("## %s (%d)" % (title, len(rows)))
        out.append("")
        out.append("|id|law|detail|")
        out.append("|---|---|---|")
        if rows:
            for f in rows:
                out.append("| %s | %s | %s |" % (f["id"], f["law"], f["detail"]))
        else:
            out.append("| — | — | none |")
        out.append("")
    out.append("Laws: " + " · ".join("%s %s" % (k, v.split(" - ")[0])
                                     for k, v in sorted(LAWS.items())) + ".")
    return "\n".join(out) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(
        prog="narration_pacing_cli.py",
        description="Validate 30s explainer narration word counts, spoken "
                    "runtime feasibility and shot-window pacing.")
    p.add_argument("files", nargs="+", help="storyboard JSON files")
    p.add_argument("--tolerance", type=float, default=0.5,
                   help="seconds of allowed spoken-runtime overrun (default 0.5)")
    p.add_argument("--json-out", default=None)
    p.add_argument("--md-out", default=None)
    p.add_argument("--strict-advisories", action="store_true")
    p.add_argument("--quiet", action="store_true")
    args = p.parse_args(argv)

    if args.tolerance < 0:
        print("narration_pacing_cli: --tolerance must be >= 0", file=sys.stderr)
        return 2
    results = []
    try:
        for f in args.files:
            results.append(analyse(f, args.tolerance, args.strict_advisories))
    except InputLaw as exc:
        print("narration_pacing_cli: %s" % exc, file=sys.stderr)
        return 2
    d = merge(results)

    md = render_md(d)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(d, fh, indent=2, sort_keys=True)
            fh.write("\n")
    if args.md_out:
        with open(args.md_out, "w", encoding="utf-8") as fh:
            fh.write(md)
    if not args.quiet:
        sys.stdout.write(md)
    return d["rc"]


if __name__ == "__main__":
    sys.exit(main())
