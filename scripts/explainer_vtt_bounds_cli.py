#!/usr/bin/env python3
"""explainer_vtt_bounds_cli.py — explainer VTT cue-overlap consequence +
duration-bound + caption-readability validator (VTT -> MD/JSON).

Schema: ``l3-portfolio/explainer-vtt-bounds/v1``

Read-only, stdlib only, OFFLINE (no network, no clock, no mtime, no RNG),
byte-deterministic (outputs sorted by (file,line,law); JSON via
``json.dumps(sort_keys=True)``). Refuses protected paths
(``/home/jonathon/ZWork``, ``/home/jonathon/Probate``) at rc 3 BEFORE the
existence check.

QUESTION IT ANSWERS
  For every 30-second explainer caption track: does any cue (a) run past a
  declared duration bound, (b) make the track overrun the overhaul spec's
  30 s budget, (c) stack payload with an overlapping neighbour so the screen
  is unreadable, (d) demand more characters-per-second than a viewer can
  read, (e) flash too briefly, overflow its line budget, or drop to silence
  mid-sentence — each finding carrying MEASURED SECONDS / CHARS, never a
  bare boolean.

WHY THIS AXIS — incumbency census (docstrings + sources read 2026-12-29;
every sibling stays in force; this CLI re-judges none of their axes):
  ``scripts/caption_cue_overlap_cli.py`` owns OVL/INV: it measures the
  overlap in SECONDS between two cue windows and stops there. It never
  reads cue TEXT, so it cannot say whether an overlap actually destroys
  readability (a 0.2 s overlap of two short cues is cosmetically fine;
  a 4 s overlap of two full two-line cues is a screen nobody can read).
  This CLI converts every overlap into its CONSEQUENCE: the stacked
  payload's effective characters-per-second over the union window (X1),
  and files the readable ones as an advisory instead of re-punishing the
  same defect the incumbent already owns.
  ``scripts/video_caption_sync_cli.py`` owns S1/S2 (cue past a MANIFEST
  duration) — the POST-PUBLISH gate: it needs a manifest row to exist.
  A freshly rendered explainer has none yet. This CLI is the PRE-MANIFEST
  render-QA gate: pass ``--duration-s`` from the probe output and the same
  bound law runs against the .vtt alone. When ``--manifest`` IS supplied,
  the bound join happens here too, but caption-file-existence laws
  (missing/absent files) stay the incumbent's; this tool never re-reports
  basename parity or file presence.
  ``scripts/check_vtt_chapters.py`` owns the CHAPTER budget: PER-CUE
  duration max (default 90 s) and chained monotonic non-overlap for
  chapter files — a different artifact (chapter track, not captions).
  Nobody owns a WHOLE-TRACK budget: the overhaul spec says every case
  study explainer is <=30 s; a 33 s caption track silently breaks the
  spec the moment it ships. That is law B3 here, judged against
  ``--budget-s`` (default 30.0).
  ``tools/check_vtt_syntax.py`` (W?) owns syntactic well-formedness;
  ``scripts/narration_pacing_cli.py`` owns storyboard word counts against
  windows (JSON artifact, never opens a .vtt). Neither computes CPS of
  rendered payload text.
  No sibling strips WebVTT inline tags, counts payload characters, or
  measures reading speed at all (grep of every caption tool above: no
  'cps', no per-second char math, no line-count law over cue text).

LAWS (ERRORs unless marked ADVISORY)
  F1 missing_header     no WEBVTT header line (fail-closed, spec §3.2).
  F2 zero_cues          header present, no PARSED cue.
  F3 bad_timing         a timing line that does not parse (never silently
                        skipped; line number carried).
  B1 cue_end_past_bound a cue ends after the effective bound
                        (--duration-s, or --manifest entry duration, +
                        --tolerance-s default 0.05). SEVERE: the player
                        truncates the cue; the sentence loses its tail.
  B2 cue_start_past_bound a cue STARTS at/after the bound: it can never
                        appear at all.
  B3 track_overruns_budget last cue end > --budget-s (spec 30 s). Carries
                        the measured overrun. Budget law is INDEPENDENT of
                        any manifest: it is the product spec, not metadata.
  R1 reading_speed_over a cue whose stripped payload exceeds --max-cps
                        characters per second of its window (default 17.0,
                        the Netflix adult-content cap; 13.0 for children
                        via the flag). Carries chars, duration_s, cps.
  R2 line_overflow      explicit line breaks > --max-lines-1, or any line
                        > --max-line-chars (default 42), or total stripped
                        chars > max-lines*max-line-chars (auto-wrap budget).
  R4 cue_flash          cue window shorter than --min-cue-s (default 0.5;
                        style guides push 1.0): unreadable at any speed.
  X1 stacked_payload_cps two cues whose windows overlap (start < running
                        max end, tolerance-excluded) combine their
                        payloads over the UNION window; effective
                        stacked_cps > --max-cps. This is the readability
                        CONSEQUENCE of an overlap — the incumbent OVL law
                        says HOW MUCH they overlap; this law says whether
                        anyone can read the screen while it happens.
  G1 gap_dropout        ADVISORY blank-screen gap > --max-gap-s between
                        consecutive cues (default 5.0 s) while narration
                        continues.
  H1 head_gap           ADVISORY first cue starts > --max-head-gap-s after
                        0 (default 1.0 s): the opening hook is spoken
                        before captioning begins.
  U1 track_underfills   ADVISORY (only with --min-track-s > 0) last cue
                        ends before --min-track-s: captions stop while
                        the explainer keeps playing.

TIMESTAMP PARSING (W3C WebVTT, https://www.w3.org/TR/webvtt1/)
  ``hh:mm:ss.mmm --> hh:mm:ss.mmm`` hours optional, 1-3 fractional digits
  optional (default .000); SRT comma decimals accepted leniently; cue
  settings after the end timestamp (line:, position:, align:) ignored;
  NOTE/STYLE/REGION blocks skipped; cue ids (the non-timing line before a
  timing line) captured. FILE ORDER is truth (no resorting).

CHARACTER COUNTING (style-guide semantics)
  Inline tags ``<c.xxx>`` ``<v Name>`` ``<b>`` ``<i>`` ``<u>`` ``<ruby>``
  etc. are stripped (the spec's cue text model renders them as their inner
  text); ``\\n``-separated payload lines ARE explicit breaks (a <br> is
  one line); whitespace runs collapse to one space for the character
  count. Spaces COUNT toward CPS (Netflix/BB-OPS convention: characters
  including spacing).

EXIT CODES
  0  no ERROR findings (advisories alone move rc only under
     --strict-advisories)
  1  >=1 ERROR, or any advisory under --strict-advisories
  2  input law: --root missing / not a dir / zero .vtt sources, unreadable
     file text, malformed --manifest, negative/zero --budget-s, unparseable
     --duration-s
  3  protected path refused (ZWork / Probate prefix match BEFORE any
     existence check; fail-closed)

USAGE
  python3 scripts/explainer_vtt_bounds_cli.py --root . [--files a.vtt ...]
      [--duration-s 30.0 | --manifest m.json] [--budget-s 30.0]
      [--max-cps 17.0] [--min-cue-s 0.5] [--max-gap-s 5.0]
      [--max-head-gap-s 1.0] [--min-track-s 0.0] [--max-lines 2]
      [--max-line-chars 42] [--tolerance-s 0.05] [--strict-advisories]
      [--json-out OUT --md-out OUT] [--quiet]

GROUNDING (protocol/style primary sources; cited in wave record)
  https://www.w3.org/TR/webvtt1/  (cue text, inline tags, NOTE/STYLE,
  header, timing grammar)
  https://partnerhelp.netflixstudios.com/hc/en-us/articles/217350977
  (English-USA Timed Text Style Guide: max 2 lines, 42 chars/line,
  reading speed caps)
  https://sublingo.cc/guides/subtitle-reading-speed  (Netflix adult 17
  CPS / children 13 CPS survey, 2026-12 web_search verified)
  https://www.sitemaps.org-style pipeline analog N/A; PORTFOLIO-VIDEO-
  OVERHAUL-SPEC-2026-12-22.md (lane spec: 30 s explainer budget) is the
  --budget-s default's source of truth.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/explainer-vtt-bounds/v1"
PROTECTED_PREFIXES = ("/home/jonathon/ZWork", "/home/jonathon/Probate")

_TS_RE = re.compile(
    r"^(?:(\d{1,3}):)?(\d{1,2}):(\d{1,2})(?:[.,](\d{1,3}))?$"
)
_TIMING_SPLIT_RE = re.compile(r"^(.*?)\s*-->\s*(.*)$")
_INLINE_TAG_RE = re.compile(r"<[^>]+>")
_BLOCK_START_RE = re.compile(r"^(?:NOTE|STYLE|REGION)(?:\s|$)")
_LAW_ORDER = ["F1", "F2", "F3", "B1", "B2", "B3", "R1", "R2", "R4",
              "X1", "X2", "G1", "H1", "U1"]


def _parse_ts(raw: str):
    m = _TS_RE.match((raw or "").strip())
    if m is None:
        return None
    hh = int(m.group(1) or 0)
    mm, ss = int(m.group(2)), int(m.group(3))
    frac = m.group(4) or "0"
    return hh * 3600.0 + mm * 60.0 + ss + float("0." + frac)


def _protected(path: str) -> bool:
    p = str(Path(path).resolve()) if Path(path).is_absolute() else path
    return any(p == pre or p.startswith(pre + "/") for pre in PROTECTED_PREFIXES)


def parse_vtt(text: str):
    """Return (header_ok, cues). cue dict: id, start_s, end_s, line_no,
    bad_timing, lines (list of raw payload lines). File order preserved."""
    lines = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    n = len(lines)
    i = 0
    while i < n and not lines[i].strip():
        i += 1
    header_ok = i < n and lines[i].strip().upper().startswith("WEBVTT")
    i += 1 if i < n else 0
    cues = []
    while i < n:
        stripped = lines[i].strip()
        if not stripped:
            i += 1
            continue
        if _BLOCK_START_RE.match(stripped):
            i += 1
            while i < n and lines[i].strip():
                i += 1
            continue
        m = _TIMING_SPLIT_RE.match(stripped)
        if m is None:
            # an orphan non-blank, non-timing line between blocks: cue id
            # for the timing line that follows, else skipped by the scan
            if i + 1 < n and _TIMING_SPLIT_RE.match(lines[i + 1].strip()):
                cid = stripped
                i += 1
                m = _TIMING_SPLIT_RE.match(lines[i].strip())
            else:
                i += 1
                continue
        else:
            cid = None
        if m is None:
            i += 1
            continue
        left = m.group(1).strip()
        right_parts = m.group(2).split()
        right = right_parts[0] if right_parts else ""
        if cid is None and left and _parse_ts(left) is None:
            cid = left
            left_ts = None
        else:
            left_ts = _parse_ts(left)
        start_s = left_ts
        end_s = _parse_ts(right)
        line_no = i + 1
        i += 1
        payload = []
        while i < n and lines[i].strip():
            if _TIMING_SPLIT_RE.match(lines[i].strip()):
                break
            payload.append(lines[i].rstrip())
            i += 1
        if start_s is None or end_s is None:
            cues.append({"id": cid, "start_s": None, "end_s": None,
                         "line_no": line_no, "bad_timing": True,
                         "lines": payload})
        else:
            cues.append({"id": cid, "start_s": start_s, "end_s": end_s,
                         "line_no": line_no, "bad_timing": False,
                         "lines": payload})
    return header_ok, cues


def strip_tags(payload_lines):
    """Return (render_lines, total_chars): inline WebVTT tags stripped,
    whitespace runs collapsed per line; blank render lines dropped."""
    render = []
    for ln in payload_lines:
        t = _INLINE_TAG_RE.sub("", ln)
        t = re.sub(r"[ \t\u00a0]+", " ", t).strip()
        if t:
            render.append(t)
    joined = " ".join(render)
    return render, len(joined)


def load_bound(args):
    """Return (bound_s or None, bound_source, error_or_None).
    --duration-s beats --manifest entry."""
    if args.duration_s is not None:
        return args.duration_s, "--duration-s", None
    if args.manifest is not None:
        try:
            data = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError) as exc:
            return None, None, f"manifest unreadable: {exc}"
        except json.JSONDecodeError as exc:
            return None, None, f"manifest malformed JSON: {exc}"
        entries = data if isinstance(data, list) else (
            data.get("entries") if isinstance(data, dict) else None)
        if not isinstance(entries, list) or not entries:
            return None, None, "manifest carries no entries list"
        durations = []
        for ent in entries:
            if not isinstance(ent, dict):
                continue
            for key in ("duration_s", "slot_s"):
                val = ent.get(key)
                if isinstance(val, (int, float)) and not isinstance(val, bool) \
                        and val > 0:
                    durations.append(float(val))
                    break
        if not durations:
            return None, None, "no entry declares a positive duration_s/slot_s"
        return max(durations), "--manifest max entry duration", None
    return None, None, None


def audit_file(path: Path, cfg) -> dict:
    findings = []
    rel = cfg["rel"](path)
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        findings.append({"law": "F3", "severity": "ERROR", "line": 0,
                         "file": rel, "detail": "unreadable file"})
        return {"file": rel, "cues": 0, "parsed_cues": 0,
                "findings": findings, "measurable": False}
    header_ok, cues = parse_vtt(text)
    parsed = [c for c in cues if not c["bad_timing"]]
    if not header_ok:
        findings.append({"law": "F1", "severity": "ERROR", "line": 1,
                         "file": rel,
                         "detail": "missing WEBVTT header"})
    for c in cues:
        if c["bad_timing"]:
            findings.append({"law": "F3", "severity": "ERROR",
                             "line": c["line_no"], "file": rel,
                             "detail": "unparseable timing line"})
    if header_ok and not cues:
        findings.append({"law": "F2", "severity": "ERROR", "line": 0,
                         "file": rel, "detail": "zero cues"})
    if header_ok and cues and not parsed:
        findings.append({"law": "F2", "severity": "ERROR", "line": 0,
                         "file": rel,
                         "detail": "no parsed cue (only bad timing lines)"})

    bound = cfg["bound_s"]
    last_end = None
    max_end = None
    prev_cue = None
    prev_chars = 0
    for idx, c in enumerate(parsed):
        dur = c["end_s"] - c["start_s"]
        render, chars = strip_tags(c["lines"])
        # B1/B2 duration bound
        if bound is not None:
            if c["end_s"] > bound + cfg["tol"]:
                findings.append({
                    "law": "B1", "severity": "ERROR", "line": c["line_no"],
                    "file": rel,
                    "detail": f"cue ends {c['end_s']:.3f}s past bound "
                              f"{bound:.3f}s by "
                              f"{c['end_s'] - bound:.3f}s",
                    "seconds": round(c["end_s"] - bound, 3)})
            if c["start_s"] >= bound - cfg["tol"]:
                findings.append({
                    "law": "B2", "severity": "ERROR", "line": c["line_no"],
                    "file": rel,
                    "detail": f"cue starts {c['start_s']:.3f}s at/after "
                              f"bound {bound:.3f}s: never rendered",
                    "seconds": round(bound - c["start_s"], 3)})
        # R4 flash
        if dur < cfg["min_cue_s"] - 1e-9:
            findings.append({
                "law": "R4", "severity": "ERROR", "line": c["line_no"],
                "file": rel,
                "detail": f"cue window {dur:.3f}s < min-cue-s "
                          f"{cfg['min_cue_s']:.3f}s: unreadable flash",
                "seconds": round(dur, 3), "chars": chars})
        # R1 reading speed
        elif dur > 1e-9 and chars > 0:
            cps = chars / dur
            if cps > cfg["max_cps"] + 1e-9:
                findings.append({
                    "law": "R1", "severity": "ERROR", "line": c["line_no"],
                    "file": rel,
                    "detail": f"{chars} chars over {dur:.3f}s = "
                              f"{cps:.1f} cps > cap {cfg['max_cps']:.1f}",
                    "cps": round(cps, 2), "chars": chars,
                    "seconds": round(dur, 3)})
        # R2 line overflow (explicit breaks are checked before stripping
        # blank lines; a trailing <br>-less single line never trips)
        explicit_lines = [ln for ln in c["lines"] if ln.strip()]
        if len(explicit_lines) > cfg["max_lines"]:
            findings.append({
                "law": "R2", "severity": "ERROR", "line": c["line_no"],
                "file": rel,
                "detail": f"{len(explicit_lines)} explicit payload lines > "
                          f"max-lines {cfg['max_lines']}"})
        else:
            for ln in render:
                if len(ln) > cfg["max_line_chars"]:
                    findings.append({
                        "law": "R2", "severity": "ERROR",
                        "line": c["line_no"], "file": rel,
                        "detail": f"rendered line {len(ln)} chars > "
                                  f"max-line-chars {cfg['max_line_chars']}"})
                    break
            budget = cfg["max_lines"] * cfg["max_line_chars"]
            if chars > budget:
                findings.append({
                    "law": "R2", "severity": "ERROR", "line": c["line_no"],
                    "file": rel,
                    "detail": f"{chars} stripped chars exceed the "
                              f"{budget}-char wrap budget "
                              f"({cfg['max_lines']}\u00d7{cfg['max_line_chars']})"})
        # X1 stacked payload + X2 advisory; G1 gap
        if max_end is not None:
            if c["start_s"] < max_end - cfg["tol"]:
                ov = max_end - c["start_s"]
                union_s = (min(prev_cue["start_s"], c["start_s"]),
                           max(prev_cue["end_s"], c["end_s"]))
                u_dur = union_s[1] - union_s[0]
                stack_chars = prev_chars + chars
                stack_cps = (stack_chars / u_dur) if u_dur > 1e-9 else 0.0
                if stack_cps > cfg["max_cps"] + 1e-9:
                    findings.append({
                        "law": "X1", "severity": "ERROR",
                        "line": c["line_no"], "file": rel,
                        "detail": f"cues overlap {ov:.3f}s; stacked payload "
                                  f"{stack_chars} chars over union "
                                  f"{u_dur:.3f}s = {stack_cps:.1f} cps > "
                                  f"cap {cfg['max_cps']:.1f}",
                        "cps": round(stack_cps, 2),
                        "seconds": round(ov, 3)})
                else:
                    findings.append({
                        "law": "X2", "severity": "ADVISORY",
                        "line": c["line_no"], "file": rel,
                        "detail": f"cues overlap {ov:.3f}s; stacked "
                                  f"{stack_chars} chars over union "
                                  f"{u_dur:.3f}s = {stack_cps:.1f} cps "
                                  f"readable",
                        "seconds": round(ov, 3)})
            elif c["start_s"] > max_end + cfg["max_gap_s"] + 1e-9:
                findings.append({
                    "law": "G1", "severity": "ADVISORY", "line": c["line_no"],
                    "file": rel,
                    "detail": f"blank gap {c['start_s'] - max_end:.3f}s > "
                              f"max-gap-s {cfg['max_gap_s']:.1f}s",
                    "seconds": round(c["start_s"] - max_end, 3)})
        else:
            if c["start_s"] > cfg["max_head_gap_s"] + 1e-9:
                findings.append({
                    "law": "H1", "severity": "ADVISORY", "line": c["line_no"],
                    "file": rel,
                    "detail": f"first cue starts {c['start_s']:.3f}s > "
                              f"max-head-gap-s {cfg['max_head_gap_s']:.1f}s",
                    "seconds": round(c["start_s"], 3)})
        prev_cue = c
        prev_chars = chars
        max_end = c["end_s"] if max_end is None else max(max_end, c["end_s"])
        last_end = c["end_s"] if last_end is None else max(last_end, c["end_s"])

    # B3 track budget
    if last_end is not None and last_end > cfg["budget_s"] + cfg["tol"]:
        findings.append({
            "law": "B3", "severity": "ERROR", "line": 0, "file": rel,
            "detail": f"track ends {last_end:.3f}s past budget "
                      f"{cfg['budget_s']:.1f}s by "
                      f"{last_end - cfg['budget_s']:.3f}s",
            "seconds": round(last_end - cfg["budget_s"], 3)})
    if cfg["min_track_s"] > 0 and last_end is not None \
            and last_end < cfg["min_track_s"] - cfg["tol"]:
        findings.append({
            "law": "U1", "severity": "ADVISORY", "line": 0, "file": rel,
            "detail": f"track ends {last_end:.3f}s before min-track-s "
                      f"{cfg['min_track_s']:.1f}s",
            "seconds": round(cfg["min_track_s"] - last_end, 3)})

    findings.sort(key=lambda f: (f["line"], _LAW_ORDER.index(f["law"])))
    return {"file": rel, "cues": len(cues), "parsed_cues": len(parsed),
            "last_end_s": round(last_end, 3) if last_end is not None else None,
            "findings": findings, "measurable": True}


def render_md(doc: dict) -> str:
    out = [f"# Explainer VTT bounds audit — `{doc['generated_with']}`",
           "",
           f"Schema `{doc['schema']}` · root `{doc['root']}` · "
           f"bound {doc['bound_display']} · budget {doc['budget_s']}s · "
           f"max-cps {doc['max_cps']} · files {doc['file_count']} · "
           f"cues {doc['cue_count']} · errors {doc['error_count']} · "
           f"advisories {doc['advisory_count']}",
           "",
           "| law | severity | file | line | detail |",
           "|---|---|---|---|---|"]
    for f in doc["findings"]:
        out.append(f"| {f['law']} | {f['severity']} | {f['file']} | "
                   f"{f['line']} | {f['detail']} |")
    if not doc["findings"]:
        out.append("| — | — | — | — | clean |")
    out += ["", "## Per-file census", ""]
    for s in doc["files"]:
        out.append(f"- `{s['file']}`: {s['parsed_cues']}/{s['cues']} cues"
                   + (f", ends {s['last_end_s']}s"
                      if s.get("last_end_s") is not None else ""))
    out.append("")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="explainer_vtt_bounds_cli.py",
        description="Offline explainer VTT overlap-consequence + "
                    "duration-bound + caption-readability validator.")
    ap.add_argument("--root", default=None)
    ap.add_argument("--files", nargs="*", action="append", default=None)
    ap.add_argument("--duration-s", type=float, default=None)
    ap.add_argument("--manifest", default=None)
    ap.add_argument("--budget-s", type=float, default=30.0)
    ap.add_argument("--max-cps", type=float, default=17.0)
    ap.add_argument("--min-cue-s", type=float, default=0.5)
    ap.add_argument("--max-gap-s", type=float, default=5.0)
    ap.add_argument("--max-head-gap-s", type=float, default=1.0)
    ap.add_argument("--min-track-s", type=float, default=0.0)
    ap.add_argument("--max-lines", type=int, default=2)
    ap.add_argument("--max-line-chars", type=int, default=42)
    ap.add_argument("--tolerance-s", type=float, default=0.05)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    file_args = [f for group in (args.files or []) for f in group]
    for probe in ([args.root] if args.root else []) \
            + ([args.manifest] if args.manifest else []) + file_args:
        if probe and _protected(probe):
            print(f"rc 3: protected path refused: {probe}", file=sys.stderr)
            return 3

    if args.budget_s <= 0:
        print("rc 2: --budget-s must be positive", file=sys.stderr)
        return 2
    if args.max_cps <= 0 or args.min_cue_s < 0 or args.tolerance_s < 0:
        print("rc 2: non-positive --max-cps or negative caps",
              file=sys.stderr)
        return 2
    if args.duration_s is not None and args.duration_s <= 0:
        print("rc 2: --duration-s must be positive", file=sys.stderr)
        return 2

    if file_args:
        sources = [Path(f) for f in file_args]
    else:
        if not args.root:
            print("rc 2: --root or --files required", file=sys.stderr)
            return 2
        root = Path(args.root)
        if _protected(str(root)):
            print("rc 3: protected root refused", file=sys.stderr)
            return 3
        if not root.is_dir():
            print(f"rc 2: --root is not a directory: {root}", file=sys.stderr)
            return 2
        sources = sorted(root.rglob("*.vtt"))
    sources = [p for p in sources if p.name.endswith(".vtt")]
    if not sources:
        print("rc 2: zero .vtt sources", file=sys.stderr)
        return 2
    missing = [str(p) for p in sources if not p.is_file()]
    if missing:
        print(f"rc 2: source files missing: {', '.join(sorted(missing))}",
              file=sys.stderr)
        return 2

    bound_s, bound_src, m_err = load_bound(args)
    if m_err:
        print(f"rc 2: {m_err}", file=sys.stderr)
        return 2

    root_for_rel = Path(args.root).resolve() if args.root \
        else sources[0].resolve().parent
    repo_root = Path(__file__).resolve().parent.parent

    def rel(p: Path) -> str:
        rp = p.resolve()
        try:
            return str(rp.relative_to(root_for_rel))
        except ValueError:
            pass
        try:
            return str(rp.relative_to(repo_root))
        except ValueError:
            return str(rp)

    cfg = {"rel": rel, "bound_s": bound_s, "budget_s": args.budget_s,
           "max_cps": args.max_cps, "min_cue_s": args.min_cue_s,
           "max_gap_s": args.max_gap_s,
           "max_head_gap_s": args.max_head_gap_s,
           "min_track_s": args.min_track_s, "max_lines": args.max_lines,
           "max_line_chars": args.max_line_chars,
           "tol": args.tolerance_s}

    file_reports = [audit_file(p, cfg) for p in sources]
    all_findings = [f for r in file_reports for f in r["findings"]]
    errors = [f for f in all_findings if f["severity"] == "ERROR"]
    advisories = [f for f in all_findings if f["severity"] == "ADVISORY"]
    law_counts = {law: sum(1 for f in all_findings if f["law"] == law)
                  for law in _LAW_ORDER + ["X2"]}
    law_counts = {k: v for k, v in law_counts.items() if v}

    doc = {
        "schema": SCHEMA,
        "generated_with": "explainer_vtt_bounds_cli.py",
        "root": str(root_for_rel),
        "bound_s": bound_s,
        "bound_display": (f"{bound_s:.3f}s ({bound_src})" if bound_s
                          else "none (budget-only mode)"),
        "budget_s": args.budget_s,
        "max_cps": args.max_cps,
        "min_cue_s": args.min_cue_s,
        "max_gap_s": args.max_gap_s,
        "max_head_gap_s": args.max_head_gap_s,
        "min_track_s": args.min_track_s,
        "max_lines": args.max_lines,
        "max_line_chars": args.max_line_chars,
        "tolerance_s": args.tolerance_s,
        "strict_advisories": args.strict_advisories,
        "file_count": len(sources),
        "cue_count": sum(r["parsed_cues"] for r in file_reports),
        "error_count": len(errors),
        "advisory_count": len(advisories),
        "law_counts": law_counts,
        "files": sorted(file_reports, key=lambda r: r["file"]),
        "findings": sorted(
            all_findings,
            key=lambda f: (f["file"], f["line"], _LAW_ORDER.index(f["law"]))),
    }
    js = json.dumps(doc, sort_keys=True, indent=2, ensure_ascii=True)
    md = render_md(doc)
    if args.json_out:
        Path(args.json_out).write_text(js + "\n", encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if not args.quiet:
        print(f"explainer-vtt-bounds: {doc['file_count']} files, "
              f"{doc['cue_count']} cues, {doc['error_count']} errors, "
              f"{doc['advisory_count']} advisories; "
              f"bound={doc['bound_display']} budget={args.budget_s}s")
        for f in doc["findings"]:
            print(f"  [{f['law']}/{f['severity']}] {f['file']}:{f['line']} "
                  f"{f['detail']}")
    rc = 1 if (errors or (args.strict_advisories and advisories)) else 0
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
