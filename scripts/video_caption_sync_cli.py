#!/usr/bin/env python3
"""video_caption_sync_cli.py — VTT cue bounds vs manifest duration (VTT+JSON -> MD).

Read-only, stdlib-only, offline, no clock, no RNG, byte-deterministic.
Schema: ``l3-portfolio/video-caption-sync/v1``.

The question: does every caption cue in a track stay INSIDE the runtime of
the video its manifest entry declares? A cue that ends after the media ends
is silently dropped by the player, so the last sentence of an explainer
disappears with no error anywhere.

Why this tool and not another law on a sibling (measured overlap, 2026-12-26):
  scripts/caption_cue_overlap_cli.py — OVL/INV only: cue-vs-cue ordering
    within one file. It never opens a manifest and knows no duration, so a
    track whose cues all run past the end of the video is CLEAN to it.
  scripts/check_chapter_cue_audit.py / check_vtt_chapters.py — the CHAPTER
    beat registry (``{t, end, label}`` in ``site/video-chapters.js``), not
    caption ``.vtt`` files.
  scripts/check_flagship_explainer_coverage.py — C7 ``chapter_cue_end_mismatch``
    requires the last chapter cue to end EXACTLY at the manifest
    ``duration_s``. That is the opposite law on a different artifact: a
    caption track legitimately ends early (a 30 s clip captioned for the
    first 24 s is fine), and this CLI never demands an exact match.
  scripts/check_vtt_registry_parity.py — basename parity between cards, the
    chapter registry and the video manifest. Existence, not timing.
  scripts/video_duration_meta_cli.py — ISO-8601 ``VideoObject`` duration field
    laws on rendered pages. It never reads a cue.
  No sibling joins a caption ``.vtt`` timeline to a manifest duration.

Parsing is IMPORTED, never retyped: ``caption_cue_overlap_cli.parse_vtt``
(W3C WebVTT timestamp law, per-cue settings ignored, NOTE/STYLE skipped,
cues kept in FILE order, ``bad_timing`` cues reported rather than skipped)
and its fail-closed header law are the only VTT authority here.

Manifest law: a manifest is EITHER a JSON object carrying ``entries[]`` (as
``fixtures/transcripts/manifest.json`` does) OR a bare JSON array of entries
(as ``site/media/videos/manifest.json`` and ``site/media/hooks/hooks.json``
do). Each entry needs a non-empty ``slug`` and a duration under
``duration_s`` or ``slot_s`` (positive number); the caption file is
``source`` / ``vtt`` / ``captions``, resolved relative to the manifest's own
directory. Both repo shapes are accepted so the same law runs over the
transcript fixtures AND the shipped explainer manifests.

Laws:
  S1 cue_end_past_duration   SEVERE   a cue ends after the declared duration
                             (beyond --tolerance-s, default 0.05). Carries the
                             measured overshoot in seconds.
  S2 cue_start_past_duration SEVERE   a cue STARTS at or after the declared
                             duration: it can never be shown at all.
  S3 bad_timing              SEVERE   a timing line that does not parse
                             (inherited fail-closed; never silently skipped).
  S4 missing_header          SEVERE   no WEBVTT header.
  S5 zero_cues               SEVERE   a declared caption file with no PARSABLE
                             cue (zero cues, or only unparsable timing lines).
  S6 caption_missing         SEVERE   a declared caption file absent on disk.
  S7 duration_invalid        SEVERE   the entry declares no usable duration.
  A1 track_ends_early        ADVISORY the last cue ends before the declared
                             duration by more than --early-s (default 1.0):
                             captions stop while the video keeps playing.
  A2 entry_without_caption   ADVISORY an entry that declares no caption file.
  Cue-vs-cue overlap and inverted cues are deliberately NOT re-reported:
  ``caption_cue_overlap_cli`` owns OVL/INV and a double-punished cue would
  make one defect look like two.

Exit codes: 0 clean (advisories only), 1 findings, 2 usage/IO/shape error.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

# The VTT parser IS the timestamp law; import it, never retype it.
import caption_cue_overlap_cli as vtt_law  # noqa: E402

SCHEMA = "l3-portfolio/video-caption-sync/v1"
DEFAULT_MANIFEST = "fixtures/transcripts/manifest.json"
DURATION_KEYS = ("duration_s", "slot_s")
CAPTION_KEYS = ("source", "vtt", "captions")

SEVERITY = {
    "S1_cue_end_past_duration": "SEVERE",
    "S2_cue_start_past_duration": "SEVERE",
    "S3_bad_timing": "SEVERE",
    "S4_missing_header": "SEVERE",
    "S5_zero_cues": "SEVERE",
    "S6_caption_missing": "SEVERE",
    "S7_duration_invalid": "SEVERE",
    "A1_track_ends_early": "ADVISORY",
    "A2_entry_without_caption": "ADVISORY",
}
VIOLATING = ("SEVERE",)
CODES = tuple(SEVERITY)
ZERO_STATE = "No manifest entries — nothing to sync."


class InputError(Exception):
    """Usage/IO/shape error -> rc 2, one stderr line."""


def load_manifest(path: Path) -> Dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise InputError(str(exc)) from exc
    except json.JSONDecodeError as exc:
        raise InputError(f"{path.name}: not JSON: {exc}") from exc
    if isinstance(data, list):
        return {"dir": path.parent, "entries": data}
    if not isinstance(data, dict):
        raise InputError(f"{path.name}: manifest must be a JSON object or a "
                         "JSON array of entries")
    entries = data.get("entries")
    if not isinstance(entries, list):
        raise InputError(f"{path.name}: manifest.entries must be a list")
    return {"dir": path.parent, "entries": entries}


def _duration(entry: Dict[str, Any]) -> Optional[float]:
    for key in DURATION_KEYS:
        if key in entry:
            val = entry[key]
            if isinstance(val, bool) or not isinstance(val, (int, float)):
                return None
            return float(val)
    return None


def _caption(entry: Dict[str, Any]) -> Optional[str]:
    for key in CAPTION_KEYS:
        val = entry.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return None


def audit_entry(base: Path, entry: Any, pos: int, tolerance_s: float,
                early_s: float) -> Dict[str, Any]:
    if not isinstance(entry, dict):
        raise InputError(f"entries[{pos}] must be an object")
    slug = entry.get("slug")
    if not isinstance(slug, str) or not slug.strip():
        raise InputError(f"entries[{pos}] needs a non-empty slug")
    slug = slug.strip()
    findings: List[Dict[str, str]] = []
    duration = _duration(entry)
    caption = _caption(entry)

    if duration is None or duration <= 0:
        findings.append({"code": "S7_duration_invalid", "slug": slug,
                         "detail": f"{slug}: no usable duration under "
                                   f"{'/'.join(DURATION_KEYS)} "
                                   f"(got {duration!r})"})
        return {"slug": slug, "duration_s": duration, "caption": caption,
                "cues": 0, "max_start_s": None, "max_end_s": None,
                "overshoot_s": None, "findings": findings}
    if caption is None:
        findings.append({"code": "A2_entry_without_caption", "slug": slug,
                         "detail": f"{slug}: no caption file declared under "
                                   f"{'/'.join(CAPTION_KEYS)}"})
        return {"slug": slug, "duration_s": duration, "caption": None,
                "cues": 0, "max_start_s": None, "max_end_s": None,
                "overshoot_s": None, "findings": findings}

    path = base / caption
    if not path.is_file():
        findings.append({"code": "S6_caption_missing", "slug": slug,
                         "detail": f"{slug}: declared caption {caption} is "
                                   "absent on disk"})
        return {"slug": slug, "duration_s": duration, "caption": caption,
                "cues": 0, "max_start_s": None, "max_end_s": None,
                "overshoot_s": None, "findings": findings}

    header_ok, cues = vtt_law.parse_vtt(path.read_text(encoding="utf-8"))
    if not header_ok:
        findings.append({"code": "S4_missing_header", "slug": slug,
                         "detail": f"{slug}: {caption} has no WEBVTT header"})
    for cue in cues:
        if cue["bad_timing"]:
            findings.append({
                "code": "S3_bad_timing", "slug": slug,
                "detail": f"{slug}: {caption} line {cue['line_no']} timing "
                          "line does not parse"})
    good = [c for c in cues if not c["bad_timing"]]
    if not good:
        # fail closed: a track with no PARSABLE cue has nothing to display,
        # whether it declares zero cues or only unparsable timing lines.
        findings.append({"code": "S5_zero_cues", "slug": slug,
                         "detail": f"{slug}: {caption} yields no parsable cue "
                                   f"({len(cues)} timing line(s) seen)"})
    for cue in good:
        start, end = cue["start_s"], cue["end_s"]
        if start >= duration - tolerance_s:
            findings.append({
                "code": "S2_cue_start_past_duration", "slug": slug,
                "detail": f"{slug}: {caption} line {cue['line_no']} starts at "
                          f"{start:.3f}s, at or past the declared "
                          f"{duration:.3f}s — the cue can never be shown"})
        elif end > duration + tolerance_s:
            findings.append({
                "code": "S1_cue_end_past_duration", "slug": slug,
                "detail": f"{slug}: {caption} line {cue['line_no']} ends at "
                          f"{end:.3f}s, {end - duration:.3f}s past the "
                          f"declared {duration:.3f}s — the player drops the "
                          "tail silently"})

    max_start = max((c["start_s"] for c in good), default=None)
    max_end = max((c["end_s"] for c in good), default=None)
    if max_end is not None and duration - max_end > early_s:
        findings.append({
            "code": "A1_track_ends_early", "slug": slug,
            "detail": f"{slug}: captions end at {max_end:.3f}s while the "
                      f"video runs {duration:.3f}s "
                      f"({duration - max_end:.3f}s uncaptioned)"})
    overshoot = None if max_end is None else round(max_end - duration, 6)
    return {"slug": slug, "duration_s": duration, "caption": caption,
            "cues": len(cues), "max_start_s": max_start, "max_end_s": max_end,
            "overshoot_s": overshoot, "findings": findings}


def build(base: Path, entries: List[Any], tolerance_s: float,
          early_s: float) -> Dict[str, Any]:
    rows = [audit_entry(base, e, i, tolerance_s, early_s)
            for i, e in enumerate(entries)]
    findings = [f for r in rows for f in r["findings"]]
    counts = {f"code_{c}": sum(1 for f in findings if f["code"] == c)
              for c in CODES}
    counts["findings_total"] = len(findings)
    counts["violators"] = sum(1 for f in findings
                              if SEVERITY[f["code"]] in VIOLATING)
    counts["entries"] = len(rows)
    counts["cues_total"] = sum(r["cues"] for r in rows)
    if not rows:
        findings.append({"code": "A2_entry_without_caption", "slug": "-",
                         "detail": ZERO_STATE})
        counts["findings_total"] = len(findings)
        counts["code_A2_entry_without_caption"] = 1
    return {"rows": rows, "findings": findings, "counts": counts,
            "tolerance_s": tolerance_s, "early_s": early_s,
            "clean": counts["violators"] == 0,
            "exit_code": 1 if counts["violators"] else 0}


def render_markdown(res: Dict[str, Any]) -> str:
    c = res["counts"]
    out = ["# Video caption-sync audit (cue bounds vs manifest duration)", "",
           f"- schema: `{SCHEMA}` · parser: imported "
           "`caption_cue_overlap_cli.parse_vtt`",
           f"- tolerance: {res['tolerance_s']:g}s · early-track advisory "
           f"threshold: {res['early_s']:g}s",
           f"- entries: {c['entries']} · cues: {c['cues_total']} · findings: "
           f"{c['findings_total']} · verdict: "
           f"{'CLEAN' if res['clean'] else 'VIOLATIONS'}",
           ""]
    if res["rows"]:
        out += ["| slug | duration_s | caption | cues | max end | overshoot |",
                "|---|---:|---|---:|---:|---:|"]
        for r in res["rows"]:
            me = "—" if r["max_end_s"] is None else f"{r['max_end_s']:.3f}"
            ov = "—" if r["overshoot_s"] is None else f"{r['overshoot_s']:+.3f}"
            dur = "—" if not r["duration_s"] else f"{r['duration_s']:.3f}"
            out.append(f"| {r['slug']} | {dur} | {r['caption'] or '—'} | "
                       f"{r['cues']} | {me} | {ov} |")
        out.append("")
    else:
        out += [ZERO_STATE, ""]
    out += ["## Findings", ""]
    for f in res["findings"]:
        out.append(f"- [{SEVERITY[f['code']]}] {f['detail']}")
    if not res["findings"]:
        out.append("- (none)")
    out += ["", "## Zero-write", "",
            "Read-only audit: zero media/site bytes written, zero network, "
            "zero clock, zero hostnames or credentials in output.", ""]
    return "\n".join(out)


def render_json(res: Dict[str, Any]) -> str:
    face = dict(res)
    face["schema"] = SCHEMA
    face["severity"] = dict(SEVERITY)
    return json.dumps(face, indent=2)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="video_caption_sync_cli.py",
        description="Verify VTT cue bounds stay within manifest durations "
                    "(read-only, offline, stdlib).")
    ap.add_argument("--manifest", default="",
                    help=f"manifest JSON (default: <repo>/{DEFAULT_MANIFEST})")
    ap.add_argument("--tolerance-s", type=float, default=0.05)
    ap.add_argument("--early-s", type=float, default=1.0)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", default="")
    args = ap.parse_args(argv)

    if args.tolerance_s < 0 or args.early_s < 0:
        print(f"{SCHEMA}: tolerances must be non-negative", file=sys.stderr)
        return 2
    root = Path(__file__).resolve().parents[1]
    manifest_path = Path(args.manifest) if args.manifest else \
        root / DEFAULT_MANIFEST
    try:
        man = load_manifest(manifest_path)
        res = build(man["dir"], man["entries"], args.tolerance_s,
                    args.early_s)
        res["source"] = str(manifest_path.name)
        rendered = render_json(res) if args.json else render_markdown(res)
    except InputError as exc:
        print(f"{SCHEMA}: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"{SCHEMA}: {exc}", file=sys.stderr)
        return 2
    if args.out:
        Path(args.out).write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return res["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
