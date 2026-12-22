#!/usr/bin/env python3
"""W324 — responsive poster aspect & filesize budget auditor (JSON -> MD).

Pure-stdlib CLI (no Pillow, no network) auditing the synthetic/real WebP
poster byte budgets and 16:9 aspect compliance across every project card
entry in a video manifest (e.g. ``site/media/videos/manifest.json``).

Contract (SCHEMA ``l3-portfolio/poster-budget-audit/v1``):

- input: a JSON manifest — a list of card entries, each with at least
  ``slug`` + ``poster`` (bare filename relative to the manifest dir unless
  absolute) and optionally ``poster_bytes`` (the manifest's own claim about
  the poster's on-disk size, audited for staleness).
- per entry:
  * ``missing_poster``      — poster file absent on disk (spec: zero 404s).
  * ``unreadable_webp``     — not RIFF/WEBP, or no VP8X/VP8 /VP8L canvas.
  * ``aspect_off_16x9``     — |（w/h)/(16/9) - 1| > --aspect-rel-tol.
  * ``over_budget``         — file size > --max-poster-bytes.
  * ``manifest_bytes_stale``— entry ``poster_bytes`` != actual size.
- fail-closed (rc=2, no report): ``malformed_manifest`` (not a list, or an
  entry without a string ``slug``), ``no_entries`` (empty list),
  ``missing_media_dir`` (poster dir absent).
- exit codes: 0 = all entries clean, 2 = findings (or fail-closed).
- ``--json`` prints the machine payload; ``--out`` writes the Markdown
  report to a file; stdout always carries the Markdown report.
- deterministic: NO timestamps anywhere — byte-identical re-runs (pinned).
  VP8   — lossy: scan for the 3-byte VP8 start code (9D 01 2A) within the
          chunk's first 12 bytes (the fleet's encoders prepend 3 bytes
          before it); then w = LE16(data[i+3:i+5]) & 0x3FFF and
          h = LE16(data[i+5:i+7]) & 0x3FFF (stored values, not minus-1).
  VP8L  — lossless: bits = LE32 at data[1:5]; w = 1 + (bits & 0x3FFF),
          h = 1 + ((bits >> 14) & 0x3FFF).
  VP8   — lossy: 3-byte sync code at data[0:3]; w = LE16(data[3:5]) &
          0x3FFF; h = LE16(data[5:7]) & 0x3FFF (stored values, not minus-1).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/poster-budget-audit/v1"
FINDINGS = (
    "over_budget",
    "aspect_off_16x9",
    "missing_poster",
    "manifest_bytes_stale",
)
FAIL_CLOSED = (
    "malformed_manifest",
    "no_entries",
    "missing_media_dir",
    "unreadable_webp",
)
ASPECT_16X9 = 16.0 / 9.0
DEFAULT_MAX_POSTER_BYTES = 65536  # 64 KiB poster budget (LCP-friendly)
DEFAULT_ASPECT_REL_TOL = 0.01  # 1% relative aspect tolerance
DEFAULT_MANIFEST = "site/media/videos/manifest.json"


def _le16(b: bytes, off: int) -> int:
    return b[off] | (b[off + 1] << 8)


def _le24(b: bytes, off: int) -> int:
    return b[off] | (b[off + 1] << 8) | (b[off + 2] << 16)


def webp_canvas(data: bytes) -> tuple[int, int]:
    """Return (width, height) from RIFF/WEBP canvas chunks.

    Raises ValueError on bad signature or missing/short canvas chunks.
    """
    if len(data) < 20 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        raise ValueError("not a RIFF/WEBP container")
    off = 12
    n = len(data)
    while off + 8 <= n:
        fourcc = data[off : off + 4]
        size = int.from_bytes(data[off + 4 : off + 8], "little")
        dstart = off + 8
        dend = min(dstart + size, n)
        chunk = data[dstart:dend]
        if fourcc == b"VP8X":
            if len(chunk) < 10:
                raise ValueError("short VP8X chunk")
            return 1 + _le24(chunk, 4), 1 + _le24(chunk, 7)
        if fourcc == b"VP8L":
            if len(chunk) < 5:
                raise ValueError("short VP8L chunk")
            bits = int.from_bytes(chunk[1:5], "little")
            return 1 + (bits & 0x3FFF), 1 + ((bits >> 14) & 0x3FFF)
        if fourcc == b"VP8 ":
            if len(chunk) < 7:
                raise ValueError("short VP8 chunk")
            # Some encoders prepend 3 bytes before the VP8 start code; scan
            # for it so width/height always follow the frame header.
            i = chunk.find(b"\x9d\x01\x2a", 0, 12)
            if i < 0 or len(chunk) < i + 7:
                raise ValueError("VP8 start code not found")
            w = _le16(chunk, i + 3) & 0x3FFF
            h = _le16(chunk, i + 5) & 0x3FFF
            if w and h:
                return w, h
        off = dend + (size & 1)  # chunks are word-aligned
    raise ValueError("no canvas chunk (VP8X/VP8L/VP8 ) found")


def resolve_manifest(raw: str) -> Path:
    """cwd-first, then the script's repo root (W323 cwd-independence law)."""
    p = Path(raw)
    if p.is_absolute():
        return p
    candidates = [Path.cwd() / p]
    repo_root = Path(__file__).resolve().parent.parent
    candidates.append(repo_root / p)
    for c in candidates:
        if c.is_file():
            return c
    return candidates[0]


def resolve_source(media_dir: Path, poster: str) -> Path:
    """Bare filenames resolve inside media_dir; absolute paths pass through."""
    p = Path(poster)
    return p if p.is_absolute() else media_dir / p


def audit_entry(
    entry: dict,
    media_dir: Path,
    max_bytes: int,
    aspect_tol: float,
) -> dict:
    slug = entry.get("slug", "?")
    rec: dict = {
        "slug": slug,
        "poster": entry.get("poster"),
        "width": None,
        "height": None,
        "aspect_rel": None,
        "bytes": None,
        "budget_ok": None,
        "aspect_ok": None,
        "manifest_bytes": entry.get("poster_bytes"),
        "parity_ok": None,
        "findings": [],
    }
    poster = entry.get("poster")
    if not isinstance(poster, str) or not poster:
        rec["findings"].append("missing_poster")
        return rec
    path = resolve_source(media_dir, poster)
    if not path.is_file():
        rec["findings"].append("missing_poster")
        return rec
    data = path.read_bytes()
    rec["bytes"] = len(data)
    try:
        w, h = webp_canvas(data)
        rec["width"], rec["height"] = w, h
        if h > 0:
            rel = abs((w / h) / ASPECT_16X9 - 1.0)
            rec["aspect_rel"] = rel
            rec["aspect_ok"] = rel <= aspect_tol
            if not rec["aspect_ok"]:
                rec["findings"].append("aspect_off_16x9")
    except ValueError:
        rec["findings"].append("unreadable_webp")
    if rec["bytes"] is not None:
        rec["budget_ok"] = rec["bytes"] <= max_bytes
        if not rec["budget_ok"]:
            rec["findings"].append("over_budget")
        claimed = rec["manifest_bytes"]
        if isinstance(claimed, int):
            rec["parity_ok"] = claimed == rec["bytes"]
            if not rec["parity_ok"]:
                rec["findings"].append("manifest_bytes_stale")
    return rec


def audit_manifest(
    manifest_path: Path,
    max_bytes: int,
    aspect_tol: float,
    media_dir_override: str | None = None,
) -> tuple[list[dict], list[str], Path]:
    """Return (records, fatal_findings, media_dir)."""
    try:
        raw = json.loads(manifest_path.read_text())
    except (OSError, json.JSONDecodeError):
        return [], ["malformed_manifest"], manifest_path.parent
    if not isinstance(raw, list):
        return [], ["malformed_manifest"], manifest_path.parent
    media_dir = Path(media_dir_override) if media_dir_override else manifest_path.parent
    if not media_dir.is_dir():
        return [], ["missing_media_dir"], media_dir
    records: list[dict] = []
    for entry in raw:
        if not isinstance(entry, dict) or not isinstance(entry.get("slug"), str):
            return [], ["malformed_manifest"], media_dir
        records.append(audit_entry(entry, media_dir, max_bytes, aspect_tol))
    if not records:
        return [], ["no_entries"], media_dir
    return records, [], media_dir


def render_markdown(
    manifest_path: Path,
    media_dir: Path,
    records: list[dict],
    max_bytes: int,
    aspect_tol: float,
    fatal: list[str],
) -> str:
    lines: list[str] = []
    lines.append(f"# Poster budget audit — {SCHEMA}")
    lines.append("")
    lines.append(f"- manifest: {manifest_path}")
    lines.append(f"- media dir: {media_dir}")
    lines.append(f"- entries: {len(records)}")
    lines.append(f"- budget: {max_bytes} bytes per poster")
    lines.append(f"- aspect law: 16:9 within {aspect_tol:g} relative tolerance")
    if fatal:
        lines.append(f"- FATAL (fail-closed): {', '.join(fatal)}")
        lines.append("")
        return "\n".join(lines) + "\n"
    lines.append("")
    lines.append("| slug | poster | WxH | aspect rel | bytes | budget | findings |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for r in records:
        wh = f"{r['width']}x{r['height']}" if r["width"] is not None else "-"
        rel = f"{r['aspect_rel']:.4f}" if r["aspect_rel"] is not None else "-"
        by = str(r["bytes"]) if r["bytes"] is not None else "-"
        bud = "-" if r["budget_ok"] is None else ("ok" if r["budget_ok"] else "OVER")
        fnd = ", ".join(r["findings"]) or "-"
        lines.append(
            f"| {r['slug']} | {r['poster']} | {wh} | {rel} | {by} | {bud} | {fnd} |"
        )
    lines.append("")
    lines.append("## Findings")
    lines.append("")
    total = sum(len(r["findings"]) for r in records)
    if total == 0:
        lines.append("- none — every poster 16:9, within budget, manifest-fresh")
    else:
        for r in records:
            for f in r["findings"]:
                detail = ""
                if f == "over_budget":
                    detail = f" — {r['bytes']} B > {max_bytes} B"
                elif f == "aspect_off_16x9":
                    detail = f" — {r['width']}x{r['height']} rel {r['aspect_rel']:.4f}"
                elif f == "manifest_bytes_stale":
                    detail = f" — manifest {r['manifest_bytes']} B != disk {r['bytes']} B"
                elif f == "missing_poster":
                    detail = f" — {r['poster']} absent"
                elif f == "unreadable_webp":
                    detail = f" — {r['poster']} not parseable"
                lines.append(f"- {r['slug']}: {f}{detail}")
    lines.append("")
    within = sum(1 for r in records if r["budget_ok"])
    aspect = sum(1 for r in records if r["aspect_ok"])
    lines.append("## Summary")
    lines.append("")
    lines.append(f"- posters within budget: {within}/{len(records)}")
    lines.append(f"- posters 16:9-compliant: {aspect}/{len(records)}")
    lines.append(f"- total findings: {total}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Audit WebP poster byte budgets + 16:9 aspect compliance "
        "across project-card manifest entries (JSON -> MD)."
    )
    ap.add_argument("--manifest", default=DEFAULT_MANIFEST, help="card manifest JSON path")
    ap.add_argument("--media-dir", default=None, help="poster dir override (default: manifest dir)")
    ap.add_argument(
        "--max-poster-bytes",
        type=int,
        default=DEFAULT_MAX_POSTER_BYTES,
        help=f"per-poster byte budget (default {DEFAULT_MAX_POSTER_BYTES})",
    )
    ap.add_argument(
        "--aspect-rel-tol",
        type=float,
        default=DEFAULT_ASPECT_REL_TOL,
        help=f"relative |w/h / (16/9) - 1| tolerance (default {DEFAULT_ASPECT_REL_TOL})",
    )
    ap.add_argument("--json", action="store_true", help="print machine payload instead of MD")
    ap.add_argument("--out", default=None, help="also write the Markdown report to this file")
    args = ap.parse_args(argv)

    manifest_path = resolve_manifest(args.manifest)
    records, fatal, media_dir = audit_manifest(
        manifest_path, args.max_poster_bytes, args.aspect_rel_tol, args.media_dir
    )
    md = render_markdown(
        manifest_path, media_dir, records, args.max_poster_bytes, args.aspect_rel_tol, fatal
    )
    total = sum(len(r["findings"]) for r in records) + len(fatal)
    rc = 2 if total else 0

    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(md)
    if args.json:
        print(
            json.dumps(
                {
                    "schema": SCHEMA,
                    "manifest": str(manifest_path),
                    "media_dir": str(media_dir),
                    "max_poster_bytes": args.max_poster_bytes,
                    "aspect_rel_tol": args.aspect_rel_tol,
                    "entries": records,
                    "findings_total": total,
                    "fatal": fatal,
                    "rc": rc,
                },
                indent=2,
                sort_keys=True,
            )
        )
    else:
        sys.stdout.write(md)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
