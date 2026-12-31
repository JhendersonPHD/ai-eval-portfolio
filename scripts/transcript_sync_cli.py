#!/usr/bin/env python3
"""transcript_sync_cli.py — 30s explainer TRANSCRIPT JSON sync auditor.

Schema: ``l3-portfolio/transcript-sync/v1``

Read-only, pure stdlib, OFFLINE (no network, no clock, no mtime, no RNG),
byte-deterministic (findings sorted by (file, cue, law); JSON via
``json.dumps(sort_keys=True)``). Refuses the protected trees
(``/home/jonathon/ZWork``, ``/home/jonathon/Probate``, ``koopa:/mnt/backup``)
at rc 3 BEFORE any read.

QUESTION IT ANSWERS
  The portfolio's 30-second explainers are voiced from transcript JSON:
  cue text plus a ``words[]`` timing track (the layer ASR exports and the
  TTS renderer consumes). Two failure families live in that layer and in
  NOTHING else:

  (a) RATE SPIKES. A narration that averages 150 wpm but crams six words
      into 1.1 s (327 wpm) is not "fast", it is unintelligible at that
      moment — and every average-rate gate passes it. A single word given
      0.06 s for 9 characters (150 cps) is the same defect at word scale.

  (b) MISSING PUNCTUATION. An ASR export arrives unpunctuated and
      uncapitalised. Fed straight into TTS it yields one breathless
      monotone run (the narrator never pauses); shipped as captions it
      removes every clause boundary the viewer needs. A transcript whose
      30 s of speech contains zero terminal marks, or one 26-word clause
      with no internal pause, is unfinished text wearing a timing track.

WHY THIS AXIS — incumbency census (docstrings read 2026-12-29; no sibling
axis is re-judged here):
  ``scripts/caption_subcue_timing_cli.py`` (W366) owns the per-CUE sub-cue
    interval algebra over words[] (S1 gaps, S2 outside-cue, S3 zero-length,
    S4 dead air, S5 burst CPS over the cue's active union, S6 payload
    reconstruction). S5 is a CUE-LEVEL character rate: a cue displayed 3 s
    whose words all sit in 0.9 s fires. It never measures a single word's
    delivery speed, never slides a word window, and reads no punctuation
    law. T1/T2/P1/P2 are disjoint from S1-S8.
  ``scripts/transcript_audit.py`` (W323) owns keyword density, filler rate
    and whole-script reading-time slot fit over .vtt/.txt prose. One
    average wpm for the whole document; no word timings exist to it.
  ``scripts/narration_pacing_cli.py`` owns storyboard DECLARATION math
    (word_count drift N1, runtime overrun N2, shot windows W1/W2) on
    ``video-storyboards-30s/v1`` files that carry no words[] at all.
  ``scripts/explainer_vtt_bounds_cli.py`` (W508) owns VTT cue reading
    speed R1 — an average over the cue window, the exact number a burst
    hides behind.
  No incumbent computes chars-per-second for ONE word, a sliding
  words-per-minute window, or a terminal-punctuation census on a JSON
  transcript track (grep of scripts/ for a law on sentence-final marks
    in word-track JSON: zero owners, 2026-12-29).

TRACK SHAPE
  .json  ``{"cues"|"captions"|"segments"|"subtitles"|"transcript": [...]}``
         or a top-level list of cue objects. A cue is transcript-shaped
         when it carries a word list (words|word_timings|tokens|ktimes),
         a text key (text|content|caption|payload|line|t), or a numeric
         window. Punctuation laws (P1/P2) grade every cue's text; the
         rate laws (T1/T2) grade only cues that carry a word track. A
         JSON file that is not transcript-shaped is OUT OF SCOPE: counted
         in files_skipped, never a finding.
  Word timing keys: start = start_s|start|begin|from|t0; end = end_s|end|
  to|until|t1|end_t; or start + dur_s|duration_s|duration|len_s|length.
  Word text keys: text|word|w|t|value|v.

LAWS (ERRORs move rc; ADVISORYs move rc only with --strict-advisories)
  T1 word_cps_spike     (ERROR)  a word delivered faster than
       --max-word-cps (default 25.0 = 1.25x the Netflix adult 20 CPS
       delivery cap). chars/(end-start); a word given <= 0 duration is
       counted in zero_dur_words, never divided by (S3 owns degenerate
       windows).
  T2 window_wpm_spike   (ERROR)  the worst sliding --window-words (6)
       window inside one cue runs above --max-window-wpm (default 200.0;
       narrated-English guidance puts comfortable speech at 150-160 wpm
       and 170+ at the fast edge). wpm = 60*n/(last_end - first_start).
       One row per cue (the worst window), with the cue's median window
       rate beside it so the spike-vs-baseline gap is visible.
  P1 terminal_punct_missing (ERROR) a cue of >= --min-words-for-terminal
       (3) words whose text ends with no terminal mark (. ! ? : ... and
       trailing closing quotes/brackets allowed). A run of such cues is
       the unpunctuated-ASR signature.
  P2 unbroken_clause_run (ADVISORY) the file's joined cue text contains a
       >= --max-unpunctuated-words (25) word stretch with no internal
       comma/colon/terminal/dash break — longer than a comfortable
       breath group (thought-group guidance: short clusters, one pause
       per group). One row per file (the worst stretch), quoted.
  M1 malformed_word     (ERROR)  fail-closed: a word that is not an
       object, carries no text, or has no resolvable timing. Never a
       silent skip.

rc 0 clean / 1 findings (errors; with --strict-advisories, advisories too)
   / 2 input error / 3 protected path refused.

GROUNDING (live 2026-12-29, web_search + guides read this wave)
  * Narration baseline: "Professional English narration averages about 150
    words per minute, within a range of 140 to 160"; fiction baseline
    150-160 wpm, "push to 170+ for action"; ACX plans ~9,300 words per
    finished hour (~155 wpm).
    https://www.parlixa.com/blog/words-per-minute-voice-over
    https://synvoice.io/blog/audiobook-narration-tips
    https://clipeasy.app/answers/how-fast-do-audiobook-narrators-read-in-words-per-minute
  * Character-per-second delivery cap 20 (adult) / 17 (children): Netflix
    English (USA) Timed Text Style Guide I.14. T1's 25 CPS is that cap
    plus a 25% word-scale margin, NOT a licensed standard.
    https://partnerhelp.netflixstudios.com/hc/en-us/articles/217350977-English-USA-Timed-Text-Style-Guide
  * Punctuation: Netflix TTSG II.15 "Follow U.S. English punctuation
    norms and standards"; sentence-final marks are the viewer's clause
    boundary. Same article.
  * Thought groups: "short, meaningful clusters spoken together within a
    single breath ... pausing separates these phrases" — the basis for
    P2's breath-length ceiling (default 25 words, generous against the
    guidance).
    https://getspeakright.com/blog/how-to-use-thought-groups-in-english
    https://tfcs.baruch.cuny.edu/thought-groups/
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/transcript-sync/v1"
VERSION = "1.0.0"
PROTECTED_PREFIXES = ("/home/jonathon/ZWork", "/home/jonathon/Probate",
                      "koopa:/mnt/backup")

SEVERITY = {"T1": "error", "T2": "error", "P1": "error",
            "M1": "error", "P2": "advisory"}
NAMES = {"T1": "word_cps_spike", "T2": "window_wpm_spike",
         "P1": "terminal_punct_missing", "P2": "unbroken_clause_run",
         "M1": "malformed_word"}
LAW_ORDER = ["T1", "T2", "P1", "P2", "M1"]

TRACK_LIST_KEYS = ("cues", "captions", "segments", "subtitles", "transcript")
WORD_LIST_KEYS = ("words", "word_timings", "tokens", "ktimes")
CUE_TEXT_KEYS = ("text", "content", "caption", "payload", "line", "t")
WORD_TEXT_KEYS = ("text", "word", "w", "t", "value", "v")
W_START_KEYS = ("start_s", "start", "begin", "from", "t0")
W_END_KEYS = ("end_s", "end", "to", "until", "t1", "end_t")
W_DUR_KEYS = ("dur_s", "duration_s", "duration", "len_s", "length")
W_ANY_TIME_KEYS = set(W_START_KEYS) | set(W_END_KEYS) | set(W_DUR_KEYS)

# terminal: a sentence-final mark, optionally followed by closing
# quotes/brackets that trail it (U.S. convention: end punctuation sits
# INSIDE the quote, so the trailing marks are tolerated).
TERMINAL_RE = re.compile(r"[.!?\u2026:][\u201d\"\u2019')\u00bb\]]*\s*$")
# any break usable as an internal pause for P2
BREAK_RE = re.compile(r"[,;:.!?()\u2026\u2014\u2013\u201d\"]")


def parse_num(raw):
    """Seconds from int/float/numeric-string or ``hh:mm:ss(.mmm)``;
    None otherwise. Booleans are never times."""
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        v = float(raw)
        return v if v == v and abs(v) != float("inf") else None
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if ":" in s:
        m = re.match(r"^(?:(\d{1,3}):)?(\d{1,2}):(\d{1,2})"
                     r"(?:[.,](\d{1,3}))?$", s)
        if m is None:
            return None
        return (int(m.group(1) or 0) * 3600.0 + int(m.group(2)) * 60.0
                + int(m.group(3)) + float("0." + (m.group(4) or "0")))
    try:
        v = float(s)
    except ValueError:
        return None
    return v if v == v else None


def _num(node, keys):
    for k in keys:
        if k in node:
            v = parse_num(node[k])
            if v is not None:
                return v
    return None


def _protected(path):
    p = str(Path(path).resolve()) if Path(path).is_absolute() else str(path)
    return any(p == pre or p.startswith(pre + "/") for pre in PROTECTED_PREFIXES)


def fmt(v, nd=3):
    if not isinstance(v, float):
        return str(v)
    return f"{v:.{nd}f}".rstrip("0").rstrip(".")


def _q(s, n=48):
    s = str("" if s is None else s)
    return s if len(s) <= n else s[:n - 1] + "\u2026"


def _f(file, cue, law, detail, **metrics):
    return {"file": file, "cue": cue, "law": law, "name": NAMES[law],
            "severity": SEVERITY[law], "detail": detail,
            "metrics": {k: v for k, v in metrics.items() if v is not None}}


# ----------------------------------------------------------------- reading
def node_text(node):
    for k in CUE_TEXT_KEYS:
        if k in node and isinstance(node[k], (str, list)):
            v = node[k]
            return " ".join(str(x) for x in v) if isinstance(v, list) else v
    return None


def word_text(w):
    for k in WORD_TEXT_KEYS:
        if k in w and isinstance(w[k], str):
            return w[k]
    return None


def words_of(node):
    for k in WORD_LIST_KEYS:
        v = node.get(k)
        if isinstance(v, list):
            return k, v
    return None, None


def cue_shaped(node):
    return (words_of(node)[0] is not None
            or node_text(node) is not None
            or _num(node, W_START_KEYS) is not None
            or _num(node, W_END_KEYS) is not None)


def extract_tracks(doc):
    """Cue object list, or None when the document is not a transcript."""
    if isinstance(doc, list):
        objs = [x for x in doc if isinstance(x, dict) and cue_shaped(x)]
        return objs if objs and len(objs) == len(
            [x for x in doc if isinstance(x, dict)]) else None
    if not isinstance(doc, dict):
        return None
    for k in TRACK_LIST_KEYS:
        v = doc.get(k)
        if isinstance(v, list) and v:
            objs = [x for x in v if isinstance(x, dict)]
            if objs and any(cue_shaped(o) for o in objs):
                return objs
    return None


def word_window(w):
    start = _num(w, W_START_KEYS)
    end = _num(w, W_END_KEYS)
    if end is None:
        dur = _num(w, W_DUR_KEYS)
        if dur is not None and start is not None:
            end = start + dur
    return start, end


def grade_punctuation(rel, cues, cfg, findings):
    """P1 per cue (terminal mark), P2 per file (breath-length run on the
    joined text). Whitespace-only text is no text: a cue of nothing is
    skipped, not scolded."""
    joined_parts = []
    for idx, cue in enumerate(cues):
        text = (node_text(cue) or "").strip()
        if not text:
            continue
        joined_parts.append(text)
        words = text.split()
        if len(words) < cfg.min_words_for_terminal:
            continue
        if not TERMINAL_RE.search(text):
            findings.append(_f(rel, idx, "P1",
                f"cue ends with no terminal punctuation: '{_q(words[-1], 24)}'"
                f" ({len(words)} words) — an unpunctuated transcript breaks "
                "TTS prosody and every caption clause boundary",
                words=len(words), tail=_q(text, 60)))
    joined = " ".join(joined_parts)
    if joined:
        longest, longest_run = 0, ""
        for chunk in BREAK_RE.split(joined):
            run = chunk.split()
            if len(run) > longest:
                longest, longest_run = len(run), " ".join(run)
        if longest >= cfg.max_unpunctuated_words:
            findings.append(_f(rel, -1, "P2",
                f"{longest} consecutive words carry no comma, colon, dash or "
                f"terminal break (ceiling {cfg.max_unpunctuated_words}): "
                f"'{_q(longest_run, 72)}'",
                run_words=longest, run=_q(longest_run, 120)))
    return joined


def grade_rates(rel, cues, cfg, findings, stats):
    """T1 per word, T2 per cue worst sliding window. Windows never cross
    cue boundaries: the cue gap is a pause, and pooling across it would
    invent silence the speaker did not take."""
    for idx, cue in enumerate(cues):
        _, wlist = words_of(cue)
        if not wlist:
            continue
        timed = []
        for widx, w in enumerate(wlist):
            if not isinstance(w, dict):
                findings.append(_f(rel, idx, "M1",
                    f"word {widx} is a {_q(type(w).__name__, 16)}, not an "
                    "object"))
                stats["malformed"] += 1
                continue
            text = (word_text(w) or "").strip()
            start, end = word_window(w)
            if not text and start is None and end is None:
                findings.append(_f(rel, idx, "M1",
                    f"word {widx} has neither text nor any timing key"))
                stats["malformed"] += 1
                continue
            if start is None or end is None:
                findings.append(_f(rel, idx, "M1",
                    f"word {widx} '{_q(text or '?', 24)}' has no resolvable "
                    f"window (start={start!r} end={end!r})"))
                stats["malformed"] += 1
                continue
            timed.append({"start_s": start, "end_s": end,
                          "text": text, "n": widx})
        if not timed:
            continue
        stats["words"] += len(timed)
        for w in timed:
            dur = w["end_s"] - w["start_s"]
            if dur <= 0:
                stats["zero_dur_words"] += 1
                continue
            cps = len(w["text"]) / dur
            if cps > cfg.max_word_cps:
                findings.append(_f(rel, idx, "T1",
                    f"word '{_q(w['text'], 24)}' delivered in {fmt(dur)}s "
                    f"= {fmt(cps, 1)} cps (cap {fmt(cfg.max_word_cps)}); "
                    f"window {fmt(w['start_s'])} -> {fmt(w['end_s'])}",
                    cps=round(cps, 4), duration_s=round(dur, 6),
                    word=_q(w["text"], 24), word_index=w["n"]))
        n = cfg.window_words
        if len(timed) >= n:
            rates = []
            worst = None
            for a in range(0, len(timed) - n + 1):
                span = timed[a + n - 1]["end_s"] - timed[a]["start_s"]
                if span <= 0:
                    continue
                wpm = 60.0 * n / span
                rates.append(wpm)
                if worst is None or wpm > worst[0]:
                    worst = (wpm, timed[a], timed[a + n - 1])
            if worst is not None:
                wpm, first, last = worst
                median = statistics.median(rates)
                if wpm > cfg.max_window_wpm:
                    findings.append(_f(rel, idx, "T2",
                        f"worst {n}-word window '{_q(first['text'], 16)}"
                        f" .. {_q(last['text'], 16)}' spans {fmt(last['end_s'] - first['start_s'])}s "
                        f"= {fmt(wpm, 1)} wpm (cap {fmt(cfg.max_window_wpm)}; "
                        f"cue median {fmt(median, 1)} wpm)",
                        window_wpm=round(wpm, 4), median_wpm=round(median, 4),
                        span_s=round(last["end_s"] - first["start_s"], 6),
                        window_words=n,
                        first_word=_q(first["text"], 24),
                        last_word=_q(last["text"], 24)))


# ------------------------------------------------------------------- audit
def _skip_stat(rel, note):
    return ([], {"file": rel, "cues": 0, "cues_with_words": 0, "words": 0,
                 "zero_dur_words": 0, "malformed": 0, "skipped": True,
                 "note": note}, [note])


def audit_json(rel, text, cfg):
    try:
        doc = json.loads(text.lstrip("\ufeff"))
    except ValueError as exc:
        return _skip_stat(rel, f"not JSON: {exc}")
    cues = extract_tracks(doc)
    if cues is None:
        return _skip_stat(rel, "not transcript-shaped")
    with_words = [c for c in cues if words_of(c)[1]]
    stats = {"file": rel, "cues": len(cues), "cues_with_words": len(with_words),
             "words": 0, "zero_dur_words": 0, "malformed": 0,
             "skipped": False, "note": None}
    findings = []
    if not with_words:
        findings.append(_f(rel, -1, "M1",
            "transcript-shaped document carries no words[] track: rate "
            "spikes cannot be graded (fail-closed, not a silent skip)"))
        stats["malformed"] += 1
    grade_punctuation(rel, cues, cfg, findings)
    grade_rates(rel, cues, cfg, findings, stats)
    return findings, stats, []


def discover(roots, files):
    out, seen = [], set()
    for root in roots:
        rp = Path(root)
        if not rp.exists():
            continue
        cands = [rp] if rp.is_file() else list(rp.rglob("*"))
        for p in cands:
            if p.is_file() and p.suffix.lower() == ".json":
                k = str(p)
                if k not in seen:
                    seen.add(k)
                    out.append(p)
    for f in files:
        p = Path(f)
        k = str(p)
        if k not in seen:
            seen.add(k)
            out.append(p)
    return sorted(out, key=str)


def render_md(doc):
    t = doc["totals"]
    L = ["# W517 — MM4 transcript sync audit (JSON words[] rate spikes + "
         "punctuation)", ""]
    L += [f"Schema `{doc['schema']}`. Files audited {doc['files_audited']} "
          f"(non-transcript JSON skipped: {doc['files_skipped']}), cues "
          f"{t['cues']}, cues with a word track {t['cues_with_words']}, "
          f"words {t['words']}.", ""]
    c = doc["cfg"]
    L += [f"**Errors {doc['error_count']} | advisories "
          f"{doc['advisory_count']}**. Caps: word {fmt(c['max_word_cps'])} "
          f"cps (1.25x Netflix 20 CPS adult), window {fmt(c['max_window_wpm'])}"
          f" wpm over {c['window_words']} words, terminal required from "
          f"{c['min_words_for_terminal']} words, breath ceiling "
          f"{c['max_unpunctuated_words']} words.", ""]
    if not doc["findings"]:
        L += ["No sync defects were raised. A clean rc certifies only the "
              "files that actually carry a words[] track.", ""]
    else:
        L += ["| law | name | sev | file | cue | detail |",
              "|---|---|---|---|---|---|"]
        for f in doc["findings"]:
            detail = f["detail"].replace("|", "\\|")
            L.append(f"| {f['law']} | {f['name']} | {f['severity']} | "
                     f"{f['file']} | {f['cue']} | {detail} |")
        L.append("")
    rows = [r for r in doc["per_file"] if not r["skipped"]]
    if rows:
        L += ["## Files", "",
              "| file | cues | cues+words | words | zero-dur | malformed |",
              "|---|---|---|---|---|---|"]
        for r in rows:
            L.append(f"| {r['file']} | {r['cues']} | {r['cues_with_words']} | "
                     f"{r['words']} | {r['zero_dur_words']} | "
                     f"{r['malformed']} |")
        L.append("")
    if doc["notes"]:
        L += ["## Notes", ""] + [f"- {n}" for n in doc["notes"]] + [""]
    L += ["## Law index", ""]
    for law in LAW_ORDER:
        L.append(f"- **{law}** `{NAMES[law]}` — {SEVERITY[law]}")
    L += ["", "## Incumbency (delegated, not re-graded)", "",
          "- word interval algebra (gap/overlap/outside-cue/zero-length): "
          "caption_subcue_timing_cli.py W366 S1-S3",
          "- cue-level burst CPS over the active union: W366 S5; average "
          "cue rate: W508 R1; whole-script wpm: W323",
          "- storyboard declared-vs-recomputed word_count / runtime: "
          "narration_pacing_cli.py N1-N4", "",
          "## Grounding", ""]
    for url, why in doc["grounding"]:
        L.append(f"- {why}: {url}")
    L.append("")
    return "\n".join(L)


def build(argv=None):
    ap = argparse.ArgumentParser(
        prog="transcript_sync_cli", description=__doc__split())
    ap.add_argument("--root", action="append", default=[],
                    help="directory or .json file to scan (rglob *.json)")
    ap.add_argument("--files", action="append", nargs="*", default=[],
                    help="explicit transcript JSON paths")
    ap.add_argument("--out", help="write the Markdown report here")
    ap.add_argument("--json-out", help="write the JSON payload here")
    ap.add_argument("--json", action="store_true", help="print JSON payload")
    ap.add_argument("--quiet", action="store_true", help="suppress Markdown")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories also move rc")
    ap.add_argument("--max-word-cps", type=float, default=25.0)
    ap.add_argument("--max-window-wpm", type=float, default=200.0)
    ap.add_argument("--window-words", type=int, default=6)
    ap.add_argument("--min-words-for-terminal", type=int, default=3)
    ap.add_argument("--max-unpunctuated-words", type=int, default=25)
    args = ap.parse_args(argv)

    roots = list(args.root)
    files = [f for group in args.files for f in (group or [])]
    for p in roots + files:
        if _protected(p):
            print(f"transcript_sync: refusing protected path {p}",
                  file=sys.stderr)
            return 3, {"schema": SCHEMA, "error": "protected_path",
                       "path": str(p)}
    if not roots and not files:
        print("transcript_sync: pass --root and/or --files", file=sys.stderr)
        return 2, {"schema": SCHEMA, "error": "no_inputs"}

    cfg = args
    targets = discover(roots, files)
    missing = [str(p) for p in targets
               if not Path(p).exists() or Path(p).is_dir()]
    if missing:
        print("transcript_sync: unreadable inputs: " + ", ".join(missing),
              file=sys.stderr)
        return 2, {"schema": SCHEMA, "error": "unreadable",
                   "paths": sorted(missing)}

    findings, per_file, notes = [], [], []
    skipped = 0
    for p in targets:
        rel = str(p)
        try:
            text = Path(p).read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            notes.append(f"{rel}: unreadable ({exc.strerror})")
            skipped += 1
            per_file.append(_skip_stat(rel, f"unreadable: {exc.strerror}")[1])
            continue
        fs, stat, ns = audit_json(rel, text, cfg)
        findings.extend(fs)
        per_file.append(stat)
        notes.extend(ns)
        if stat["skipped"]:
            skipped += 1
    findings.sort(key=lambda f: (f["file"], f["cue"], f["law"]))
    errors = sum(1 for f in findings if f["severity"] == "error")
    advisories = len(findings) - errors
    rc = 1 if (errors or (advisories and args.strict_advisories)) else 0
    doc = {
        "schema": SCHEMA, "version": VERSION, "rc": rc,
        "files_audited": len([r for r in per_file if not r["skipped"]]),
        "files_skipped": skipped,
        "cfg": {"max_word_cps": cfg.max_word_cps,
                "max_window_wpm": cfg.max_window_wpm,
                "window_words": cfg.window_words,
                "min_words_for_terminal": cfg.min_words_for_terminal,
                "max_unpunctuated_words": cfg.max_unpunctuated_words},
        "totals": {"cues": sum(r["cues"] for r in per_file),
                   "cues_with_words": sum(r["cues_with_words"]
                                          for r in per_file),
                   "words": sum(r["words"] for r in per_file),
                   "zero_dur_words": sum(r["zero_dur_words"]
                                          for r in per_file),
                   "malformed": sum(r["malformed"] for r in per_file)},
        "error_count": errors, "advisory_count": advisories,
        "law_counts": {law: sum(1 for f in findings if f["law"] == law)
                       for law in LAW_ORDER},
        "findings": findings, "per_file": per_file, "notes": sorted(notes),
        "grounding": [
            ("https://www.parlixa.com/blog/words-per-minute-voice-over",
             "professional narration ~150 wpm, range 140-160"),
            ("https://synvoice.io/blog/audiobook-narration-tips",
             "baseline 150-160 wpm, 170+ only for action"),
            ("https://clipeasy.app/answers/how-fast-do-audiobook-narrators-read-in-words-per-minute",
             "ACX ~9,300 words per finished hour (~155 wpm)"),
            ("https://partnerhelp.netflixstudios.com/hc/en-us/articles/217350977-English-USA-Timed-Text-Style-Guide",
             "TTSG I.14 20 CPS adult cap (T1 = cap x 1.25 at word scale); "
             "TTSG II.15 U.S. punctuation norms"),
            ("https://getspeakright.com/blog/how-to-use-thought-groups-in-english",
             "thought groups = one breath cluster (P2 ceiling)"),
        ],
    }
    if args.out:
        Path(args.out).write_text(render_md(doc), encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(doc, sort_keys=True,
                                                 indent=1, ensure_ascii=False)
                                       + "\n", encoding="utf-8")
    if args.json and not args.quiet:
        print(json.dumps(doc, sort_keys=True, indent=1, ensure_ascii=False))
    elif not args.quiet:
        print(render_md(doc))
    return rc, doc


def __doc__split():
    """argparse help text: first paragraph of the module docstring."""
    return (__doc__ or "").split("\n\n")[0]


def main(argv=None):
    rc, _ = build(argv)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
