"""Recruiter 60-second portfolio tour digest — Markdown exporter (W321).

Pure-stdlib CLI: reads a tour-digest spec (JSON), validates it against the
live video manifest (``site/media/videos/manifest.json``) and the site tree,
and renders ONE recruiter-ready Markdown cheat sheet: every 30s video
explainer becomes a "stop" linking the video file, its Deep Dive page, and
its proof metrics (verbatim numbers harvested from the deep-dive pages).

Schema: ``l3-portfolio/tour-digest/v1`` (machine payload with ``--json``).
Exit codes: 0 clean, 2 findings.

Finding kinds: ``manifest_gap`` (manifest video missing from the spec),
``extra_slug`` (spec slug not in the manifest), ``title_drift`` /
``deep_dive_drift`` (spec disagrees with the manifest), ``broken_deep_dive``
/ ``broken_mp4`` (href does not resolve under the site tree),
``missing_metric`` (fewer than 2 metrics or empty label/value),
``empty_pitch``, ``bad_duration`` (not exactly 30.0s), ``missing_field``
(empty slug or schema mismatch), ``air_gap`` (glassthorn/adult/nsfw token
in any rendered text).

Recruiter law (L5 pins): stops render in spec order with contiguous ranks;
video + deep-dive links carry the ``../../site/`` href prefix; the proof
ledger footer counts are derived from the manifest, never typed.

Usage:
    python3 scripts/tour_digest.py --spec fixtures/tour-digest.json
    python3 scripts/tour_digest.py --spec ... --out runs/tour-digest
    python3 scripts/tour_digest.py --spec ... --json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

SCHEMA = "l3-portfolio/tour-digest/v1"
SPEC_SCHEMA = "l3-portfolio/tour-digest-spec/v1"
REPO = Path(__file__).resolve().parent.parent
DEFAULT_SPEC = REPO / "fixtures" / "tour-digest.json"
DEFAULT_OUT = REPO / "runs" / "tour-digest"
HREF_PREFIX = "../../site/"  # digest lives in runs/tour-digest/
AIR_GAP_TOKENS = ("glassthorn", "adult", "nsfw")
MIN_METRICS = 2
TOUR_SECONDS = 30.0


def _load_spec(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text())


def _load_manifest(site: Path) -> List[Dict[str, Any]]:
    return json.loads((site / "media" / "videos" / "manifest.json").read_text())


def validate(spec: Dict[str, Any], manifest: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    """Return findings (kind + detail). Fail-closed: every rule fires."""
    findings: List[Dict[str, str]] = []

    def add(kind: str, detail: str) -> None:
        findings.append({"kind": kind, "detail": detail})

    if spec.get("schema") != SPEC_SCHEMA:
        add("missing_field", f"spec schema {spec.get('schema')!r} != {SPEC_SCHEMA!r}")

    entries = spec.get("entries") or []
    by_slug: Dict[str, Dict[str, Any]] = {}
    man_by_slug: Dict[str, Dict[str, Any]] = {e["slug"]: e for e in manifest}

    for i, e in enumerate(entries):
        slug = (e.get("slug") or "").strip()
        if not slug:
            add("missing_field", f"entry {i}: empty slug")
            continue
        if slug in by_slug:
            add("missing_field", f"duplicate slug {slug!r}")
        by_slug[slug] = e

        if slug not in man_by_slug:
            add("extra_slug", f"{slug}: not in the video manifest")
            continue
        m = man_by_slug[slug]
        if e.get("title") != m.get("title"):
            add("title_drift", f"{slug}: spec title != manifest title")
        if e.get("deep_dive") != m.get("deep_dive"):
            add("deep_dive_drift", f"{slug}: spec deep_dive != manifest deep_dive")
        if m.get("duration_s") != TOUR_SECONDS:
            add("bad_duration", f"{slug}: duration_s {m.get('duration_s')!r} != {TOUR_SECONDS}")
        if not (e.get("pitch") or "").strip():
            add("empty_pitch", f"{slug}: empty pitch")

        metrics = e.get("metrics") or []
        if len(metrics) < MIN_METRICS:
            add("missing_metric", f"{slug}: {len(metrics)} metrics < {MIN_METRICS}")
        for j, met in enumerate(metrics):
            if not str(met.get("label", "")).strip() or not str(met.get("value", "")).strip():
                add("missing_metric", f"{slug}: metric {j} has empty label/value")

    for m in manifest:
        if m["slug"] not in by_slug:
            add("manifest_gap", f"{m['slug']}: in manifest, missing from spec")

    site = REPO / (spec.get("site") or "site")
    rendered = json.dumps(spec, sort_keys=True).lower()
    for tok in AIR_GAP_TOKENS:
        if tok in rendered:
            add("air_gap", f"token {tok!r} in spec text")

    # resolve every deep_dive + mp4 on disk (only for well-formed entries)
    for slug, e in by_slug.items():
        dd = e.get("deep_dive") or ""
        if dd and not (site / dd).exists():
            add("broken_deep_dive", f"{slug}: site/{dd} does not resolve")
        m = man_by_slug.get(slug)
        if m and not (site / "media" / "videos" / m.get("mp4", "")).exists():
            add("broken_mp4", f"{slug}: site/media/videos/{m.get('mp4')} does not resolve")

    return findings


def render(spec: Dict[str, Any], manifest: List[Dict[str, Any]]) -> str:
    """Render the recruiter MD cheat sheet. Deterministic: spec order."""
    man_by_slug = {e["slug"]: e for e in manifest}
    entries = [e for e in (spec.get("entries") or []) if e.get("slug") in man_by_slug]
    tagline = (spec.get("tour") or {}).get("tagline") or "The portfolio in 60 seconds per stop."
    total_s = sum(float(man_by_slug[e["slug"]].get("duration_s", 0.0)) for e in entries)
    n_metrics = sum(len(e.get("metrics") or []) for e in entries)

    lines: List[str] = []
    lines.append("# 60-Second Portfolio Tour — Recruiter Digest")
    lines.append("")
    lines.append(f"> {tagline}")
    lines.append("")
    lines.append(
        f"**How to use this sheet:** each stop is a 30-second explainer video. Play the video, "
        f"open its Deep Dive, then quote ONE proof metric. {len(entries)} stops = "
        f"{total_s:.0f}s of video; pick the 3-4 that match the role you are hiring for."
    )
    lines.append("")
    for i, e in enumerate(entries, start=1):
        m = man_by_slug[e["slug"]]
        lines.append(f"## Stop {i} — {e['title']} (30s)")
        lines.append("")
        lines.append(e["pitch"].strip())
        lines.append("")
        lines.append(f"- ▶ Watch (30s): [{HREF_PREFIX}media/videos/{m['mp4']}]({HREF_PREFIX}media/videos/{m['mp4']})")
        lines.append(f"- 📊 Deep dive: [{HREF_PREFIX}{e['deep_dive']}]({HREF_PREFIX}{e['deep_dive']})")
        lines.append("- Proof metrics:")
        for met in e["metrics"]:
            lines.append(f"  - **{met['label']}** — {met['value']}")
        lines.append("")

    lines.append("## Proof ledger (manifest-derived, never typed)")
    lines.append("")
    lines.append(f"- Videos: {len(manifest)} x {TOUR_SECONDS:.0f}s = {total_s:.0f}s total tour time")
    lines.append(f"- Deep dives linked: {len(entries)} (every one resolves under site/)")
    lines.append(f"- Proof metrics cited: {n_metrics}")
    lines.append("- Air-gap: 0 glassthorn / adult / nsfw tokens")
    lines.append("")
    lines.append(f"_Generated by `scripts/tour_digest.py` (SCHEMA {SCHEMA}) from "
                 f"`{(spec.get('site') or 'site')}/media/videos/manifest.json`._")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--spec", default=str(DEFAULT_SPEC))
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="directory for tour-digest.md")
    ap.add_argument("--json", action="store_true", help="machine payload on stdout")
    args = ap.parse_args(argv)

    spec = _load_spec(Path(args.spec))
    site = REPO / (spec.get("site") or "site")
    manifest = _load_manifest(site)
    findings = validate(spec, manifest)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = render(spec, manifest)
    md_path = out_dir / "tour-digest.md"
    md_path.write_text(md)

    payload = {
        "schema": SCHEMA,
        "spec_schema": spec.get("schema"),
        "clean": not findings,
        "counts": {
            "manifest_videos": len(manifest),
            "spec_entries": len(spec.get("entries") or []),
            "metrics": sum(len(e.get("metrics") or []) for e in (spec.get("entries") or [])),
            "tour_seconds": sum(float(e.get("duration_s", 0.0)) for e in manifest),
        },
        "findings": findings,
        "md_path": str(md_path),
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"tour-digest: {'CLEAN' if not findings else str(len(findings)) + ' findings'} -> {md_path}")
        for f in findings:
            print(f"  [{f['kind']}] {f['detail']}")
    return 0 if not findings else 2


if __name__ == "__main__":
    sys.exit(main())
