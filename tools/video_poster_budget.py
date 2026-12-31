#!/usr/bin/env python3
"""W347 (2026-12-23) — video-poster codec & file-size budget CLI (JSON->MD).

Pure-stdlib CLI checking SYNTHETIC 30s-explainer MP4/poster metadata records
against the budgets grounded in ``PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md``
(lines 39/42/75: ``1280x720``, H.264 ``yuv420p``, ``+faststart``, WebP poster,
target ``< 1.2 MB`` each under ``site/media/videos/<slug>-30s.mp4`` + ``.webp``,
duration ``30.0s``) plus bitrate-headroom and near-budget advisory laws.
Bitrate-budget grounding: ffmpeg-cookbook.com/en/articles/compress-video
(CRF/bitrate guide — smaller payloads need an explicit ceiling, not just a
size cap). Sibling to ``tools/video_asset_validator.py`` (W350 manifest<->disk
zero-404s): that tool proves the files EXIST and match the manifest; this one
proves their METADATA fits the delivery budgets. NO dogfood path: the manifest
is synthetic JSON input (``tools/video_poster_budget_example.json`` ships as
the reference fixture), not a site scan.

Manifest schema ``l3-portfolio/video-poster-budget/v1``::

    {"videos": [
      {"id": "<slug>",
       "mp4":   {"file": "...", "codec": "h264", "pix_fmt": "yuv420p",
                 "width": 1280, "height": 720, "duration_s": 30.0,
                 "bytes": 657137, "faststart": true},
       "poster": {"file": "...", "codec": "webp",
                  "width": 1280, "height": 720, "bytes": 31400}}]}

Laws (each finding names id + law + kind + detail; sorted by
``(id, law, kind, detail)`` — deterministic):

  B1 dimensions      mp4 MUST be exactly 1280x720 (spec line 39); the poster
                     MUST match the mp4 dimensions (kinds
                     ``dim_mp4_unexpected`` / ``dim_poster_mismatch``).
  B2 codec           mp4 codec MUST be ``h264`` with ``pix_fmt`` ``yuv420p``;
                     poster codec MUST be ``webp`` (kinds ``codec_unexpected``
                     / ``pixfmt_unexpected`` / ``poster_codec_unexpected``).
  B3 faststart       mp4 ``faststart`` MUST be true (moov-atom-first law,
                     spec lines 30/75: zero-wait playback).
  B4 duration        ``duration_s`` MUST be 30.0 +/- 0.5 (explainer law).
  B5 size budget     mp4 ``bytes`` MUST be < 1,258,292 (1.2 MiB, spec line 39
                     "< 1.2 MB"); poster ``bytes`` MUST be <= 65,536 (64 KiB
                     lane law — live posters census ~31 KB).
  B6 bitrate         effective bitrate ``bytes*8/duration_s`` MUST be <=
                     640,000 bps (0.64 Mbps ceiling; live census ~175 kbps,
                     ~3.6x headroom — catches a fat file hiding under the
                     size cap via a short duration).
  A1 near-budget     ADVISORY (rc-neutral, W262 split): bytes >= 90% of a
                     budget, or bitrate >= 90% of the ceiling.
  E0 entry_incomplete: a video record missing a required key (fail-closed).
  R0 manifest errors: unreadable path / bad JSON / wrong top-level shape -> rc 2.

Exit-code law (fail-closed, W259/W262 convention): ``0`` clean ·
``1`` violations found · ``2`` usage or IO error.

``--md`` emits ``reports/video-poster-budget-audit.{md,json}``.

Usage::

    python3 tools/video_poster_budget.py --manifest tools/video_poster_budget_example.json
    python3 tools/video_poster_budget.py --manifest m.json --json
    python3 tools/video_poster_budget.py --manifest m.json --md
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

REPO = Path(__file__).resolve().parent.parent
SCHEMA = "l3-portfolio/video-poster-budget/v1"

# ---------------------------------------------------------------------------
# Budgets (grounded in PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md).
# ---------------------------------------------------------------------------
WIDTH = 1280
HEIGHT = 720
CODEC = "h264"
PIX_FMT = "yuv420p"
POSTER_CODEC = "webp"
DURATION_S = 30.0
DURATION_TOL_S = 0.5
MP4_BUDGET_BYTES = 1_258_292        # < 1.2 MiB (spec: "< 1.2 MB")
POSTER_BUDGET_BYTES = 65_536        # 64 KiB lane law
BITRATE_CAP_BPS = 640_000           # 0.64 Mbps ceiling (B6)
NEAR_BUDGET_RATIO = 0.90            # A1 advisory threshold

MP4_REQUIRED = ("file", "codec", "pix_fmt", "width", "height",
                "duration_s", "bytes", "faststart")
POSTER_REQUIRED = ("file", "codec", "width", "height", "bytes")
VIDEO_REQUIRED = ("id", "mp4", "poster")


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def audit_manifest(manifest: Dict[str, Any]) -> Dict[str, Any]:
    videos = manifest.get("videos")
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    entries_seen = 0

    def add(out: List[Dict[str, Any]], vid: str, law: str, kind: str,
            detail: str) -> None:
        out.append({"id": vid, "law": law, "kind": kind, "detail": detail})

    if not isinstance(videos, list):
        return {"schema": SCHEMA, "entries_seen": 0, "findings": findings,
                "advisories": advisories,
                "error": "manifest.videos is not a list"}

    for i, entry in enumerate(videos):
        vid = f"videos[{i}]"
        if not isinstance(entry, dict):
            add(findings, vid, "E0", "entry_incomplete",
                f"record is {type(entry).__name__}, not an object")
            continue
        vid = str(entry.get("id") or vid)
        for key in VIDEO_REQUIRED:
            if key not in entry:
                add(findings, vid, "E0", "entry_incomplete",
                    f"missing required key {key!r}")
        mp4 = entry.get("mp4")
        poster = entry.get("poster")
        if not isinstance(mp4, dict) or not isinstance(poster, dict):
            continue  # E0 already recorded the missing key
        entries_seen += 1

        for key in MP4_REQUIRED:
            if key not in mp4:
                add(findings, vid, "E0", "entry_incomplete",
                    f"mp4 missing required key {key!r}")
        for key in POSTER_REQUIRED:
            if key not in poster:
                add(findings, vid, "E0", "entry_incomplete",
                    f"poster missing required key {key!r}")

        # -- B1 dimensions --------------------------------------------------
        w, h = mp4.get("width"), mp4.get("height")
        if _is_num(w) and _is_num(h):
            if (w, h) != (WIDTH, HEIGHT):
                add(findings, vid, "B1", "dim_mp4_unexpected",
                    f"mp4 {w}x{h}, budget {WIDTH}x{HEIGHT}")
            pw, ph = poster.get("width"), poster.get("height")
            if _is_num(pw) and _is_num(ph) and (pw, ph) != (w, h):
                add(findings, vid, "B1", "dim_poster_mismatch",
                    f"poster {pw}x{ph} != mp4 {w}x{h}")

        # -- B2 codec / pixel format -----------------------------------------
        if mp4.get("codec") != CODEC:
            add(findings, vid, "B2", "codec_unexpected",
                f"mp4 codec {mp4.get('codec')!r}, budget {CODEC!r}")
        if mp4.get("pix_fmt") != PIX_FMT:
            add(findings, vid, "B2", "pixfmt_unexpected",
                f"mp4 pix_fmt {mp4.get('pix_fmt')!r}, budget {PIX_FMT!r}")
        if poster.get("codec") != POSTER_CODEC:
            add(findings, vid, "B2", "poster_codec_unexpected",
                f"poster codec {poster.get('codec')!r}, budget "
                f"{POSTER_CODEC!r}")

        # -- B3 faststart ----------------------------------------------------
        if mp4.get("faststart") is not True:
            add(findings, vid, "B3", "faststart_missing",
                f"mp4 faststart {mp4.get('faststart')!r}, budget True "
                "(moov-atom-first)")

        # -- B4 duration -----------------------------------------------------
        dur = mp4.get("duration_s")
        if _is_num(dur):
            if abs(dur - DURATION_S) > DURATION_TOL_S:
                add(findings, vid, "B4", "duration_off_budget",
                    f"duration {dur}s, budget {DURATION_S} +/- "
                    f"{DURATION_TOL_S}s")

            # -- B6 bitrate (needs a positive duration) ----------------------
            nbytes = mp4.get("bytes")
            if _is_num(nbytes) and dur > 0:
                bps = nbytes * 8.0 / dur
                if bps > BITRATE_CAP_BPS:
                    add(findings, vid, "B6", "bitrate_over_budget",
                        f"effective bitrate {bps:.0f} bps > cap "
                        f"{BITRATE_CAP_BPS} bps")
                elif bps >= NEAR_BUDGET_RATIO * BITRATE_CAP_BPS:
                    add(advisories, vid, "A1", "near_budget",
                        f"bitrate {bps:.0f} bps >= "
                        f"{NEAR_BUDGET_RATIO:.0%} of cap")

        # -- B5 size budgets (+ A1 near-budget) -------------------------------
        for label, rec, budget in (("mp4", mp4, MP4_BUDGET_BYTES),
                                   ("poster", poster, POSTER_BUDGET_BYTES)):
            nbytes = rec.get("bytes")
            if not _is_num(nbytes):
                continue
            if label == "mp4":
                over = nbytes >= budget      # spec: "< 1.2 MB" (strict)
            else:
                over = nbytes > budget       # poster: <= 64 KiB
            if over:
                add(findings, vid, "B5", "size_over_budget",
                    f"{label} {nbytes} bytes vs budget {budget} "
                    f"({'<' if label == 'mp4' else '<='} law, delta "
                    f"{nbytes - budget:+d})")
            elif nbytes >= NEAR_BUDGET_RATIO * budget:
                add(advisories, vid, "A1", "near_budget",
                    f"{label} {nbytes} bytes >= "
                    f"{NEAR_BUDGET_RATIO:.0%} of budget {budget}")

    findings.sort(key=lambda f: (f["id"], f["law"], f["kind"], f["detail"]))
    advisories.sort(key=lambda a: (a["id"], a["law"], a["kind"], a["detail"]))
    kinds: Dict[str, int] = {}
    for f in findings:
        kinds[f["kind"]] = kinds.get(f["kind"], 0) + 1
    return {"schema": SCHEMA, "entries_seen": entries_seen,
            "findings": findings, "advisories": advisories,
            "finding_kinds": dict(sorted(kinds.items())),
            "error": None}


def _render_md(report: Dict[str, Any], manifest_path: str) -> str:
    lines = [
        "# Video-poster codec & size budget audit (W347)",
        "",
        f"- schema: `{report['schema']}`",
        f"- manifest: `{manifest_path}`",
        f"- entries checked: {report['entries_seen']}",
        f"- **findings: {len(report['findings'])}**"
        + (f" ({', '.join(f'{k} x{v}' for k, v in report['finding_kinds'].items())})"
           if report["finding_kinds"] else ""),
        f"- A1 near-budget advisories (rc-neutral): "
        f"{len(report['advisories'])}",
        "",
        "Budgets: 1280x720 · h264/yuv420p · +faststart · 30.0s +/-0.5 · "
        "mp4 < 1.2 MiB · poster <= 64 KiB · bitrate <= 640 kbps "
        "(PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md lines 39/75 + "
        "ffmpeg-cookbook.com/en/articles/compress-video).",
        "",
        "## Findings",
        "",
    ]
    if report["findings"]:
        lines.append("| id | law | kind | detail |")
        lines.append("|---|---|---|---|")
        for f in report["findings"]:
            lines.append(f"| `{f['id']}` | {f['law']} | `{f['kind']}` "
                         f"| {f['detail']} |")
    else:
        lines.append("_No findings._")
    if report["advisories"]:
        lines += ["", "## Advisories (rc-neutral)", ""]
        for a in report["advisories"]:
            lines.append(f"- `{a['id']}` [{a['law']}] {a['kind']}: "
                         f"{a['detail']}")
    return "\n".join(lines) + "\n"


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--manifest", required=True,
                    help="path to the video-poster budget manifest JSON")
    ap.add_argument("--json", action="store_true",
                    help="print the machine report on stdout")
    ap.add_argument("--md", action="store_true",
                    help="emit reports/video-poster-budget-audit.{md,json}")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the human summary")
    args = ap.parse_args(argv)

    mpath = Path(args.manifest)
    if not mpath.is_file():
        print(f"video-poster-budget: manifest not found: {mpath}",
              file=sys.stderr)
        return 2
    try:
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        print(f"video-poster-budget: bad manifest: {exc}", file=sys.stderr)
        return 2
    if not isinstance(manifest, dict):
        print("video-poster-budget: manifest top level is not an object",
              file=sys.stderr)
        return 2

    report = audit_manifest(manifest)
    if report["error"]:
        print(f"video-poster-budget: {report['error']}", file=sys.stderr)
        return 2

    if args.md:
        out = REPO / "reports"
        out.mkdir(parents=True, exist_ok=True)
        (out / "video-poster-budget-audit.md").write_text(
            _render_md(report, str(mpath)), encoding="utf-8")
        (out / "video-poster-budget-audit.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    elif not args.quiet:
        print(f"entries={report['entries_seen']} "
              f"findings={len(report['findings'])} "
              f"advisories={len(report['advisories'])}")
        for f in report["findings"][:40]:
            print(f"  [{f['law']}] {f['id']} {f['kind']}: {f['detail']}")
        if len(report["findings"]) > 40:
            print(f"  ... {len(report['findings']) - 40} more")

    return 1 if report["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())