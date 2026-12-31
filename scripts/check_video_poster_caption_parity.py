#!/usr/bin/env python3
"""check_video_poster_caption_parity.py - video/poster 16:9 aspect parity &
captions coverage audit over a video metadata manifest (JSON -> MD).

Wave 179 (2026-12-22, mm4_ci_portfolio,
PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md).

Scope: a video metadata manifest (default ``site/media/videos/manifest.json``;
the spec's "manifest matches every <video> and poster on disk" chain). This
tool audits the manifest's OWN DECLARED METADATA - it never decodes media, so
it is pure stdlib, read-only and deterministic. Disk-level truths stay with
their owners: poster bytes/canvas in check_poster_budgets.py (W324), moov
faststart + real mvhd duration in audit_video_manifest_faststart.py (W318).

Entry fields read (all optional except ``slug``):
  ``width`` / ``height``                encoded video frame size
  ``poster_width`` / ``poster_height``  poster canvas size
  ``captions``                          WebVTT path relative to the manifest dir
  ``captions_kind``                     declared <track kind> value (advisory)

 LAWS (findings move the exit code; the advisory never does - the W262
 warning-vs-violation split):

 V1 ``video_aspect_off_16x9``      declared video w/h deviates from 16:9 by
    more than --aspect-rel-tol (default 0.01, the W324 tolerance).
 V2 ``poster_aspect_off_16x9``     declared poster w/h deviates from 16:9.
 V3 ``poster_video_aspect_mismatch`` poster and video ratios disagree by more
    than the tolerance (a 16:9 poster on a non-16:9 encode letterboxes).
 V4 ``dims_missing``               a side declares no usable (positive int)
    dimensions, so parity cannot be established - unverifiable is a defect.
 C1 ``captions_field_missing``     no ``captions`` reference on the entry.
 C2 ``captions_file_missing``      the referenced WebVTT file is absent
    (spec: zero 404s).
 C3 ``captions_unusable``          the file exists but carries no ``WEBVTT``
    header or zero cues - captions present in name only.
 Advisory ``captions_kind_not_captions`` - declared ``captions_kind`` is not
    ``captions``; WCAG 1.2.2 needs captions (sound effects + speaker id), and
    a ``subtitles``-only track does not satisfy it. Never moves rc.

 Fail-closed (rc=2, NO report): ``manifest_unreadable``, ``malformed_manifest``
 (not a list, or an entry that is not an object with a string ``slug``),
 ``no_entries`` (empty list).

Exit codes (the video-manifest family convention, W318/W324):
  0 clean | 2 findings | 2 fail-closed or usage error.

CLI:
  check_video_poster_caption_parity.py [--manifest PATH]
      [--aspect-rel-tol F] [--json] [--md] [--quiet]
    --json   machine payload on stdout (schema
             l3-portfolio/video-poster-caption-parity/v1)
    --md     write reports/video-poster-caption-parity.{md,json} under the
             repo root, print the md path
    --quiet  suppress the human stdout line

Deterministic: no timestamps, findings/advisories/rows sorted by slug+rule.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/video-poster-caption-parity/v1"
FINDINGS = (
    "video_aspect_off_16x9",
    "poster_aspect_off_16x9",
    "poster_video_aspect_mismatch",
    "dims_missing",
    "captions_field_missing",
    "captions_file_missing",
    "captions_unusable",
)
ADVISORIES = ("captions_kind_not_captions",)
RULE_KEYS = FINDINGS + ADVISORIES
FAIL_CLOSED = ("manifest_unreadable", "malformed_manifest", "no_entries")

ASPECT_16X9 = 16.0 / 9.0
DEFAULT_ASPECT_REL_TOL = 0.01  # W324 tolerance
DEFAULT_MANIFEST = "site/media/videos/manifest.json"

CUE_RE = re.compile(r"-->")
CAPTIONS_KIND_OK = "captions"


class ManifestError(ValueError):
    """Fail-closed manifest problem (carries the rule name)."""

    def __init__(self, rule: str, detail: str) -> None:
        super().__init__(f"{rule}: {detail}")
        self.rule = rule
        self.detail = detail


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _dims(entry: dict, wkey: str, hkey: str, label: str):
    """Return ((w, h), "") or (None, reason) for one side of an entry."""
    w, h = entry.get(wkey), entry.get(hkey)
    if w is None or h is None:
        return None, f"{label} {wkey}/{hkey} not declared"
    if not _is_int(w) or not _is_int(h) or w <= 0 or h <= 0:
        return (None, f"{label} {wkey}/{hkey} not positive integers "
                      f"({wkey}={w!r}, {hkey}={h!r})")
    return (int(w), int(h)), ""


def _rel_dev(ratio: float, target: float) -> float:
    return abs(ratio / target - 1.0)


def vtt_cue_count(text: str) -> int:
    """Count WebVTT cue timing lines (``00:00.000 --> 00:02.000``)."""
    return sum(1 for line in text.splitlines() if CUE_RE.search(line))


def has_webvtt_header(text: str) -> bool:
    """True when the first line is the WebVTT header.

    W3C WebVTT: the file header is ``WEBVTT`` optionally followed by a space
    or tab and any text - ``WEBVTTX`` is NOT a header (prefix match would
    accept it).
    """
    first = text.lstrip("\ufeff").lstrip().splitlines()[:1]
    if not first:
        return False
    line = first[0]
    return line == "WEBVTT" or line.startswith("WEBVTT ") \
        or line.startswith("WEBVTT\t")


def load_manifest(path: Path) -> list:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ManifestError("manifest_unreadable", f"{path}: {exc}") from exc
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ManifestError("malformed_manifest", f"invalid JSON: {exc}") from exc
    if not isinstance(data, list):
        raise ManifestError("malformed_manifest",
                            f"top level is {type(data).__name__}, expected list")
    for i, entry in enumerate(data):
        if not isinstance(entry, dict) or not isinstance(entry.get("slug"), str) \
                or not entry["slug"]:
            raise ManifestError(
                "malformed_manifest",
                f"entry {i} is not an object with a non-empty string slug")
    if not data:
        raise ManifestError("no_entries", "manifest has zero entries")
    return data


def audit_entry(entry: dict, manifest_dir: Path, tol: float):
    """Return (findings, advisories, row) for one manifest entry."""
    slug = entry["slug"]
    findings: list[dict] = []
    advisories: list[dict] = []

    def add(bucket: list, rule: str, detail: str) -> None:
        bucket.append({"slug": slug, "rule": rule, "detail": detail})

    video, why_v = _dims(entry, "width", "height", "video")
    poster, why_p = _dims(entry, "poster_width", "poster_height", "poster")
    if video is None:
        add(findings, "dims_missing", why_v)
    if poster is None:
        add(findings, "dims_missing", why_p)
    rv = ASPECT_16X9 if video is None else video[0] / video[1]
    rp = ASPECT_16X9 if poster is None else poster[0] / poster[1]
    if video is not None:
        dev = _rel_dev(rv, ASPECT_16X9)
        if dev > tol:
            add(findings, "video_aspect_off_16x9",
                f"{video[0]}x{video[1]} ratio {rv:.4f} deviates "
                f"{dev * 100:.2f}% from 16:9 (tol {tol * 100:.2f}%)")
    if poster is not None:
        dev = _rel_dev(rp, ASPECT_16X9)
        if dev > tol:
            add(findings, "poster_aspect_off_16x9",
                f"{poster[0]}x{poster[1]} ratio {rp:.4f} deviates "
                f"{dev * 100:.2f}% from 16:9 (tol {tol * 100:.2f}%)")
    if video is not None and poster is not None:
        dev = _rel_dev(rp, rv)
        if dev > tol:
            add(findings, "poster_video_aspect_mismatch",
                f"poster {poster[0]}x{poster[1]} ({rp:.4f}) vs video "
                f"{video[0]}x{video[1]} ({rv:.4f}) differ {dev * 100:.2f}% "
                f"(tol {tol * 100:.2f}%)")

    caps = entry.get("captions")
    caps_state = "absent"
    caps_ref = None
    if caps is None or (isinstance(caps, str) and not caps.strip()):
        add(findings, "captions_field_missing", "no captions reference declared")
    elif not isinstance(caps, str):
        add(findings, "captions_field_missing",
            f"captions is {type(caps).__name__}, expected a path string")
    else:
        caps_ref = caps
        path = manifest_dir / caps
        if not path.is_file():
            caps_state = "missing_file"
            add(findings, "captions_file_missing", f"{caps} not found")
        else:
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError as exc:
                caps_state = "unusable"
                add(findings, "captions_unusable", f"{caps} unreadable: {exc}")
            else:
                if not has_webvtt_header(text):
                    caps_state = "unusable"
                    add(findings, "captions_unusable",
                        f"{caps} has no WEBVTT header")
                else:
                    cues = vtt_cue_count(text)
                    if cues == 0:
                        caps_state = "unusable"
                        add(findings, "captions_unusable",
                            f"{caps} declares zero cues")
                    else:
                        caps_state = "ok"
    kind = entry.get("captions_kind")
    if isinstance(kind, str) and kind and kind != CAPTIONS_KIND_OK:
        add(advisories, "captions_kind_not_captions",
            f"captions_kind={kind!r}; WCAG 1.2.2 needs kind=captions "
            f"(subtitles alone omit sound effects and speaker id)")

    row = {
        "slug": slug,
        "video": None if video is None else f"{video[0]}x{video[1]}",
        "poster": None if poster is None else f"{poster[0]}x{poster[1]}",
        "captions": caps_ref,
        "captions_state": caps_state,
    }
    return findings, advisories, row


def build_report(manifest: Path, tol: float) -> dict:
    entries = load_manifest(manifest)
    findings: list[dict] = []
    advisories: list[dict] = []
    rows: list[dict] = []
    for entry in entries:
        f, a, row = audit_entry(entry, manifest.parent, tol)
        findings += f
        advisories += a
        rows.append(row)
    key = lambda r: (r["slug"], r["rule"], r["detail"])
    findings.sort(key=key)
    advisories.sort(key=key)
    rows.sort(key=lambda r: r["slug"])
    counts = {rule: 0 for rule in RULE_KEYS}
    for row in findings + advisories:
        counts[row["rule"]] += 1
    return {
        "schema": SCHEMA,
        "manifest": str(manifest),
        "aspect_rel_tol": tol,
        "entries": len(entries),
        "counts": counts,
        "findings": findings,
        "advisories": advisories,
        "rows": rows,
    }


def render_md(report: dict) -> str:
    counts = report.get("counts", {})
    lines = [
        "# Video/poster 16:9 aspect parity & captions audit",
        "",
        f"- schema: `{report['schema']}`",
        f"- manifest: `{report['manifest']}`",
        f"- entries: {report['entries']}",
        f"- aspect tolerance: {report['aspect_rel_tol'] * 100:.2f}% relative",
        f"- findings: {len(report['findings'])} ("
        + ", ".join(f"{k}={counts.get(k, 0)}" for k in FINDINGS) + ")",
        f"- advisories: {len(report['advisories'])} ("
        + ", ".join(f"{k}={counts.get(k, 0)}" for k in ADVISORIES) + ")",
        "",
        "## Entries",
        "",
        "| slug | video | poster | captions | state |",
        "|---|---|---|---|---|",
    ]
    for row in report["rows"]:
        lines.append(f"| `{row['slug']}` | {row['video'] or '-'} | "
                     f"{row['poster'] or '-'} | "
                     f"{row['captions'] or '-'} | {row['captions_state']} |")
    lines.append("")
    if report["findings"]:
        lines += ["## Findings", ""]
        for f in report["findings"]:
            lines.append(f"- `{f['slug']}` **{f['rule']}** - {f['detail']}")
        lines.append("")
    if report["advisories"]:
        lines += ["## Advisories (never move rc)", ""]
        for a in report["advisories"]:
            lines.append(f"- `{a['slug']}` {a['rule']} - {a['detail']}")
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    repo = Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--manifest", default=DEFAULT_MANIFEST)
    ap.add_argument("--aspect-rel-tol", type=float, default=DEFAULT_ASPECT_REL_TOL)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    manifest = Path(args.manifest)
    if args.aspect_rel_tol < 0:
        print("aspect-rel-tol must be >= 0", file=sys.stderr)
        return 2
    try:
        report = build_report(manifest, args.aspect_rel_tol)
    except ManifestError as exc:
        print(f"{exc.rule}: {exc.detail}", file=sys.stderr)
        return 2
    rc = 2 if report["findings"] else 0
    if args.json:
        print(json.dumps(report, indent=1, sort_keys=False))
    if args.md:
        outdir = repo / "reports"
        outdir.mkdir(parents=True, exist_ok=True)
        md_path = outdir / "video-poster-caption-parity.md"
        md_path.write_text(render_md(report), encoding="utf-8")
        (outdir / "video-poster-caption-parity.json").write_text(
            json.dumps(report, indent=1) + "\n", encoding="utf-8")
        if not args.quiet:
            print(md_path)
    elif not args.json and not args.quiet:
        print(f"entries={report['entries']} findings={len(report['findings'])} "
              f"advisories={len(report['advisories'])} rc={rc}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
