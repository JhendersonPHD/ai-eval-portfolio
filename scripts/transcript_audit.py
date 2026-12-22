#!/usr/bin/env python3
"""W323 — Transcript keyword-density audit CLI (VTT/TXT -> MD).

Pure-stdlib auditor for the 30-second portfolio explainer transcripts:
keyword density, filler-word rate, clarity statistics, and reading-time
slot fit, rendered to ONE Markdown report. Manifest-driven, fail-closed.

SCHEMA  l3-portfolio/transcript-audit/v1
EXIT    0 = clean, 2 = findings
USAGE   transcript_audit.py MANIFEST.json [--out REPORT.md] [--json]
        [--max-filler-per-100 N] [--slot-tolerance-s N]
        [--max-avg-sentence-words N] [--wpm 130,150,180]

Manifest entries: {slug, title, source, target_keywords[], slot_s}.
Source paths resolve against CWD first, then the manifest directory.
Outputs carry NO timestamps: byte-identical re-runs are a pinned law.

Method (cited in the wave report): speaking rate = words/minutes with
pauses on the clock; filler rate per 100 words; top-N keyword census
after stopword filtering; Flesch-style ease from a vowel-group syllable
heuristic (stdlib-only, no external libraries).
"""
import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/transcript-audit/v1"

FILLERS = (
    "um", "uh", "er", "ah", "like", "basically", "actually", "literally",
    "just", "really", "so", "you know", "sort of", "kind of", "i mean",
)
FILLER_PHRASES = frozenset(f for f in FILLERS if " " in f)

STOPWORDS = frozenset(
    """a about after all also an and any are as at be because been before
    being but by can could did do does doing down during for from had has
    have having he her here hers herself him himself his how i if in into
    is it its itself me more most my no nor not now of off on once only
    or other our ours out over own she should so some such than that the
    their theirs them themselves then there these they this those through
    to too under until up very was we were what when where which while
    who whom why will with would you your yours every each another much
    many little""".split()
)

TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9'-]*")
TAG_RE = re.compile(r"<[^>]*>")
TS_RE = re.compile(
    r"^(?:(?P<h1>\d{1,3}):)?(?P<m1>\d{1,2}):(?P<s1>\d{1,2})(?:[.,](?P<f1>\d{1,3}))?"
    r"\s*-->\s*"
    r"(?:(?P<h2>\d{1,3}):)?(?P<m2>\d{1,2}):(?P<s2>\d{1,2})(?:[.,](?P<f2>\d{1,3}))?"
)
VOWEL_RE = re.compile(r"[aeiouy]+")


def ts_seconds(h, m, s, f):
    return ((int(h) * 3600 if h else 0) + int(m) * 60 + int(s)
            + (int(f) / 10 ** len(f) if f else 0.0))


def parse_transcript(path):
    """Return (text, parse_findings) for a .vtt or plain-text source."""
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return "", ["unreadable_source"]
    if path.suffix.lower() != ".vtt":
        return raw, []
    lines = raw.splitlines()
    if not lines or not lines[0].strip().upper().startswith("WEBVTT"):
        return "", ["missing_header"]
    body = "\n".join(lines[1:])
    text_parts, saw_cue = [], False
    for block in re.split(r"\n\s*\n", body):
        block_lines = [ln for ln in block.splitlines() if ln.strip()]
        if not block_lines:
            continue
        timing_idx = next((i for i, ln in enumerate(block_lines)
                           if TS_RE.match(ln.strip())), None)
        if timing_idx is None:
            return "", ["malformed_cue"]
        saw_cue = True
        for ln in block_lines[timing_idx + 1:]:
            st = ln.strip()
            if TS_RE.match(st):
                continue  # packed cue: a new timing line opens the next sub-cue
            if st:
                text_parts.append(TAG_RE.sub("", st))
    if not saw_cue:
        return "", ["no_cues"]
    return "\n".join(text_parts), []


def count_syllables(word):
    return max(1, len(VOWEL_RE.findall(word)))


def audit_entry(entry, args):
    slug = str(entry.get("slug", ""))
    src = str(entry.get("source", ""))
    path = Path(src)
    if not path.is_absolute():
        candidates = [Path.cwd() / src, Path(entry["_manifest_dir"]) / src]
        path = next((c for c in candidates if c.exists()), candidates[0])
    text, findings = parse_transcript(path)
    words = TOKEN_RE.findall(text.lower())
    word_count = len(words)
    norm = re.sub(r"\s+", " ", text.lower())

    filler_census = {}
    filler_total = 0
    for filler in FILLERS:
        if filler in FILLER_PHRASES:
            n = len(re.findall(r"\b" + re.escape(filler) + r"\b", norm))
        else:
            n = sum(1 for w in words if w == filler)
        if n:
            filler_census[filler] = n
            filler_total += n
    filler_rate = round(filler_total / word_count * 100, 2) if word_count else 0.0

    keyword_census = {}
    for w in words:
        if w not in STOPWORDS and len(w) > 2:
            keyword_census[w] = keyword_census.get(w, 0) + 1
    top_keywords = sorted(keyword_census.items(),
                          key=lambda kv: (-kv[1], kv[0]))[:10]
    density = {w: round(c / word_count * 100, 2) for w, c in top_keywords}

    targets = [str(t).lower() for t in entry.get("target_keywords", [])]
    target_hits = [t for t in targets if keyword_census.get(t, 0) > 0]
    targets_missing = [t for t in targets if t not in target_hits]

    sentences = [s for s in re.split(r"[.!?]+", text) if TOKEN_RE.search(s)]
    sent_lens = [len(TOKEN_RE.findall(s.lower())) for s in sentences]
    avg_sentence = round(word_count / len(sentences), 2) if sentences else 0.0
    longest_sentence = max(sent_lens) if sent_lens else 0
    syllables = sum(count_syllables(w) for w in words)
    long_word_ratio = (round(sum(1 for w in words if count_syllables(w) >= 3)
                             / word_count, 3) if word_count else 0.0)
    flesch = (round(206.835 - 1.015 * avg_sentence
                    - 84.6 * (syllables / word_count), 1)
              if sentences and word_count else 0.0)

    reading = {wpm: round(word_count / wpm * 60, 1) for wpm in args.wpm}
    slot_s = float(entry.get("slot_s", 30.0))
    ref_wpm = args.wpm[len(args.wpm) // 2]
    est = round(word_count / ref_wpm * 60, 1) if word_count else 0.0
    slot_fits = est <= slot_s + args.slot_tolerance_s

    entry_findings = list(findings)
    if not entry_findings and word_count == 0:
        entry_findings.append("empty_transcript")
    if not entry_findings and targets and not target_hits:
        entry_findings.append("no_targets_hit")
    if word_count and filler_rate > args.max_filler_per_100:
        entry_findings.append("filler_high")
    if not slot_fits:
        entry_findings.append("slot_overrun")
    if avg_sentence > args.max_avg_sentence_words:
        entry_findings.append("sentence_long")

    return {
        "slug": slug,
        "title": str(entry.get("title", "")),
        "source": src,
        "words": word_count,
        "sentences": len(sentences),
        "avg_sentence_words": avg_sentence,
        "longest_sentence_words": longest_sentence,
        "long_word_ratio": long_word_ratio,
        "flesch_ease": flesch,
        "filler_total": filler_total,
        "filler_rate_per_100w": filler_rate,
        "filler_census": filler_census,
        "top_keywords": [{"word": w, "count": c,
                          "density_per_100w": density[w]}
                         for w, c in top_keywords],
        "target_hits": target_hits,
        "targets_missing": targets_missing,
        "reading_time_s": reading,
        "slot_s": slot_s,
        "est_seconds_at_ref_wpm": est,
        "ref_wpm": ref_wpm,
        "slot_fits": slot_fits,
        "findings": entry_findings,
    }


def build_payload(results, args, rc):
    by_kind = {}
    for r in results:
        for k in r["findings"]:
            by_kind[k] = by_kind.get(k, 0) + 1
    return {
        "schema": SCHEMA,
        "ok": rc == 0,
        "ref_wpm": args.wpm[len(args.wpm) // 2],
        "thresholds": {
            "max_filler_per_100w": args.max_filler_per_100,
            "slot_tolerance_s": args.slot_tolerance_s,
            "max_avg_sentence_words": args.max_avg_sentence_words,
            "wpm_speeds": list(args.wpm),
        },
        "entries": results,
        "summary": {
            "transcripts": len(results),
            "words_total": sum(r["words"] for r in results),
            "findings_total": sum(len(r["findings"]) for r in results),
            "by_kind": by_kind,
        },
    }


def render_md(results, args):
    ref_wpm = args.wpm[len(args.wpm) // 2]
    total_words = sum(r["words"] for r in results)
    total_findings = sum(len(r["findings"]) for r in results)
    lines = []
    lines.append("# Transcript keyword-density audit")
    lines.append("")
    lines.append("%d explainer transcripts | %d words total | %d findings | "
                 "slot fit at %d wpm (tolerance %.1fs)"
                 % (len(results), total_words, total_findings, ref_wpm,
                    args.slot_tolerance_s))
    lines.append("")
    lines.append("| slug | words | filler/100w | top keyword | est @%dwpm | "
                 "slot_s | verdict |" % ref_wpm)
    lines.append("|---|---|---|---|---|---|---|")
    for r in results:
        top = r["top_keywords"][0]["word"] if r["top_keywords"] else "-"
        verdict = ",".join(r["findings"]) if r["findings"] else "CLEAN"
        lines.append("| %s | %d | %.2f | %s | %.1f | %.1f | %s |"
                     % (r["slug"], r["words"], r["filler_rate_per_100w"], top,
                        r["est_seconds_at_ref_wpm"], r["slot_s"], verdict))
    for r in results:
        lines.append("")
        lines.append("## %s — %s" % (r["slug"], r["title"]))
        lines.append("- source: %s" % r["source"])
        lines.append("- words: %d | sentences: %d | avg sentence: %.2f words | "
                     "longest sentence: %d words"
                     % (r["words"], r["sentences"], r["avg_sentence_words"],
                        r["longest_sentence_words"]))
        reading = " ".join("%dwpm=%.1fs" % (wpm, r["reading_time_s"][wpm])
                           for wpm in args.wpm)
        lines.append("- reading time: %s | slot %.1fs -> %s (est %.1fs at %dwpm)"
                     % (reading, r["slot_s"],
                        "FITS" if r["slot_fits"] else "OVERRUN",
                        r["est_seconds_at_ref_wpm"], ref_wpm))
        census = r["filler_census"]
        census_s = (", ".join("%s x%d" % (k, v) for k, v in census.items())
                    if census else "none")
        lines.append("- fillers: %d total = %.2f per 100w | census: %s"
                     % (r["filler_total"], r["filler_rate_per_100w"], census_s))
        if r["top_keywords"]:
            kw = ", ".join("%s x%d (%.2f%%)"
                           % (k["word"], k["count"], k["density_per_100w"])
                           for k in r["top_keywords"])
            lines.append("- keyword density (top %d): %s"
                         % (len(r["top_keywords"]), kw))
        else:
            lines.append("- keyword density (top 0): none")
        missing = (", missing: %s" % ", ".join(r["targets_missing"])
                   if r["targets_missing"] else "")
        lines.append("- target keywords: %d/%d hit%s"
                     % (len(r["target_hits"]),
                        len(r["target_hits"]) + len(r["targets_missing"]),
                        missing))
        lines.append("- clarity: long-word ratio %.3f | Flesch ease ~%.1f"
                     % (r["long_word_ratio"], r["flesch_ease"]))
        lines.append("- findings: %s"
                     % (", ".join(r["findings"]) if r["findings"] else "CLEAN"))
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Transcript keyword-density audit (VTT/TXT -> MD).")
    ap.add_argument("manifest")
    ap.add_argument("--out")
    ap.add_argument("--json", action="store_true",
                    help="emit the machine payload instead of Markdown")
    ap.add_argument("--max-filler-per-100", type=float, default=5.0)
    ap.add_argument("--slot-tolerance-s", type=float, default=2.0)
    ap.add_argument("--max-avg-sentence-words", type=float, default=18.0)
    ap.add_argument("--wpm", default="130,150,180")
    args = ap.parse_args(argv)

    speeds = sorted({int(x) for x in args.wpm.split(",") if x.strip()})
    if not speeds:
        print("transcript_audit: --wpm needs at least one speed",
              file=sys.stderr)
        return 2
    args.wpm = speeds

    manifest_path = Path(args.manifest)
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        print("transcript_audit: unreadable or malformed manifest: %s"
              % manifest_path, file=sys.stderr)
        return 2
    entries = list(manifest.get("entries", []))
    manifest_dir = str(manifest_path.parent)
    results = []
    for e in entries:
        e = dict(e)
        e["_manifest_dir"] = manifest_dir
        results.append(audit_entry(e, args))

    if not entries:
        print("transcript_audit: empty manifest (no entries)", file=sys.stderr)
        rc = 2
    else:
        rc = 2 if any(r["findings"] for r in results) else 0

    payload = build_payload(results, args, rc)
    if args.json:
        primary = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    else:
        primary = render_md(results, args)
    if args.out:
        Path(args.out).write_text(primary, encoding="utf-8")
    print(primary, end="")
    return rc


if __name__ == "__main__":
    sys.exit(main())