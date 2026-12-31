#!/usr/bin/env python3
"""poster_aspect_parity_cli.py — explainer poster/manifest 16:9 PARITY + fallback auditor.

Wave 512 (mm4_ci_portfolio, PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md:
"30s visual explainers for ALL 6 case studies + flagship projects"; every
explainer card ships a poster, a 16:9 target, and needs a non-WebP fallback).
Schema ``l3-portfolio/poster-aspect-parity/v1``.

Pure stdlib, read-only, offline: no clock, no network, no image library,
byte-deterministic output (entries sorted by slug, JSON sort_keys).

THE AXIS, and the incumbency census (docstrings read 2026-12-29)
---------------------------------------------------------------
The poster-vs-video canvas join exists — but never on the manifest. The live
manifest (site/media/videos/manifest.json, 24 cards, keys audited 2026-12-29)
carries NO width/height for the mp4 it names, so:
  * check_poster_budgets.py (W324) judges the poster vs the NUMBER 16/9,
    WebP-only, and NEVER OPENS the mp4 — a 1280x720 poster over a 1280x704
    encode (the H3 prompt_spec ships 704-height frames) reads clean.
  * check_video_poster_caption_parity.py (W179) has poster_video_aspect_
    mismatch (V3) but from DECLARED side dims — with no declared mp4 dims in
    the manifest, V3 is unverifiable from disk truth.
  * audit_video_manifest_faststart.py (W318) opens the mp4 but reads only
    mvhd duration + moov-before-mdat; never tkhd width/height.
  * poster_ratio_src_cli.py (W490) DOES read tkhd and has poster_vs_mp4_
    ratio — but per HTML <video> ELEMENT, never the manifest; a card whose
    deployed element is fine can still have an unmeasured manifest pair.
  * video_poster_dims_cli.py (W405) parses intrinsic dims of <video poster>
    tags vs DECLARED width/height/style aspect-ratio; no manifest, no mp4.
  * media_poster_paths_cli.py (W474) owns path/deploy-safety/byte-claim
    parity, not ratios. showcase_poster_envelope_cli.py (W352) owns
    multi-surface crop envelopes for HTML surfaces, not manifest cards.
This CLI is the manifest x tkhd intersection: it parses the mp4 the manifest
names (moov/trak/tkhd, stdlib struct) and joins poster-ratio to VIDEO-ratio
on the card itself — that join is P4.
Fallback assets: grep-verified 2026-12-29 — no tool checks whether a card
ships a non-WebP sibling fallback (media/PORTFOLIO-INTRO-VIDEO-2026-12-10
established the convention: .webp + .jpg pair for the very surfaces where
WebP decode support is the risk).

LAWS (rc-affecting unless marked ADVISORY; pinned by
tests/test_wave512_poster_aspect_parity_cli.py)
  P1 poster_missing        poster key absent/empty/non-string, the name escapes
                           the media dir (absolute / ..), or the file is not on
                           disk (spec: zero 404s).
  P2 poster_aspect_off     |poster_ratio / target - 1| > tol (target 16:9).
  P3 video_aspect_off      video file present and decodable but its canvas is
                           off-target by the same test.
  P4 poster_video_mismatch |poster_ratio / video_ratio - 1| > tol — the parity
                           law W324 cannot express: poster and video are both
                           on disk yet front different canvases.
  F1 fallback_missing      the poster resolves, yet nothing is declared
                           (poster_fallback / fallbacks) AND no same-stem
                           .jpg/.jpeg/.png sibling exists on disk.
  F2 fallback_unresolvable  a declared fallback escapes the media dir or has no
                           file on disk (a promise that 404s).
  F3 fallback_aspect_off   a resolvable fallback's ratio deviates from the
                           POSTER's beyond tol (a codec-swap would re-crop).
  A1 video_dims_undecidable mp4 absent/unparseable -> P3/P4 cannot run.
  A2 fallback_identical    fallback is byte-identical to the poster (sha256):
                           a same-bytes "fallback" buys nothing.
  A3 poster_format_narrow  every resolvable image (poster + fallbacks) is
                           WebP — no second format ships at all (card census).
  A4 fallback_undecodable  fallback file exists but dims are unparseable.
  A5 poster_dims_undecodable poster file exists but no header probe yields
                           dims (P2/P4/F3 cannot run against it).

InputLaw (exit 2): manifest unreadable/malformed/non-list/empty, entry without
a string slug, media dir missing, bad --target, --aspect-rel-tol outside
[0,1), manifest not found.

Exit codes (W343/W259 fail-closed convention): 0 = clean, 1 = findings,
2 = InputLaw. --strict-advisories escalates advisories to rc 1 as well.

Usage::

    python3 scripts/poster_aspect_parity_cli.py                  # summary
    python3 scripts/poster_aspect_parity_cli.py --json           # JSON
    python3 scripts/poster_aspect_parity_cli.py --manifest fixtures/posters/manifest.json
    python3 scripts/poster_aspect_parity_cli.py --md-out r.md --json-out r.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from importlib import util
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

SCHEMA = "l3-portfolio/poster-aspect-parity/v1"
TOOL_VERSION = "1.0.0"
DEFAULT_MANIFEST = "site/media/videos/manifest.json"
DEFAULT_TARGET = "16:9"
DEFAULT_REL_TOL = 0.01  # same pinned tolerance as W324's aspect law
FALLBACK_EXTS = (".jpg", ".jpeg", ".png")

_dims_of = None  # lazy importlib delegate (W405/W511 precedent)


def _probe_dims(path: Path) -> Optional[Tuple[int, int]]:
    """Intrinsic dims via check_og_image_dims probes (png/gif/jpeg/webp/svg)."""
    global _dims_of
    if _dims_of is None:
        sibling = Path(__file__).resolve().parent / "check_og_image_dims.py"
        if not sibling.is_file():
            raise FileNotFoundError(f"probe module missing: {sibling}")
        spec = util.spec_from_file_location("_og_dims_probe_w512", sibling)
        mod = util.module_from_spec(spec)
        assert mod is not None and spec.loader is not None
        spec.loader.exec_module(mod)
        _dims_of = mod.dims_of
    return _dims_of(path)


def _safe_join(media_dir: Path, name: str) -> Optional[Path]:
    """media_dir-relative path, or None if absolute / escaping the dir."""
    p = Path(name)
    if p.is_absolute() or ".." in p.parts:
        return None
    return media_dir / p


def _ratio(dims: Optional[Tuple[int, int]]) -> Optional[float]:
    if not dims:
        return None
    w, h = dims
    return (w / h) if w > 0 and h > 0 else None


# ------------------------------------------------------------ mp4 container

def _iter_children(buf: bytes, want: Optional[bytes] = None):
    """Yield the payload of each top-level box in buf (matching fourcc)."""
    off = 0
    n = len(buf)
    while off + 8 <= n:
        size = struct.unpack(">I", buf[off:off + 4])[0]
        fourcc = buf[off + 4:off + 8]
        head = off + 8
        if size == 1:
            if off + 16 > n:
                return
            size = struct.unpack(">Q", buf[off + 8:off + 16])[0]
            head = off + 16
        elif size == 0:
            size = n - off
        if size < 8 or head + (size - 8) > n:
            return
        payload = buf[head:head + (size - 8)]
        if want is None or fourcc == want:
            yield payload
        off = head + (size - 8)


def _find_box(buf: bytes, fourcc: bytes) -> Optional[bytes]:
    for child in _iter_children(buf, fourcc):
        return child
    return None


def mp4_canvas_dims(path: Path) -> Optional[Tuple[int, int]]:
    """First trak with nonzero tkhd width/height -> (w, h), else None.

    tkhd stores canvas size as 16.16 fixed point in the LAST 8 bytes of the
    box payload; version 0/1 differ only in the earlier timestamp fields, so
    the tail read is version-agnostic. Non-fragmented MP4 only (the site
    standard is +faststart, so moov is present); fragmented files simply
    return None and surface as A1.
    """
    try:
        data = path.read_bytes()[: 4 * 1024 * 1024]
    except OSError:
        return None
    moov = _find_box(data, b"moov")
    if moov is None:
        return None
    for trak in _iter_children(moov, b"trak"):
        tkhd = _find_box(trak, b"tkhd")
        if tkhd is None or len(tkhd) < 8:
            continue
        w, h = struct.unpack(">II", tkhd[-8:])
        w, h = w >> 16, h >> 16
        if w > 0 and h > 0:
            return (w, h)
    return None


# ---------------------------------------------------------------- helpers

def parse_target(raw: str) -> float:
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*[:/]\s*(\d+(?:\.\d+)?)\s*", raw)
    if not m:
        raise ValueError(f"bad --target {raw!r}; expected W:H like 16:9")
    w, h = float(m.group(1)), float(m.group(2))
    if w <= 0 or h <= 0:
        raise ValueError("target dimensions must be positive")
    return w / h


def rel_dev(ratio: float, against: float) -> float:
    return abs(ratio / against - 1.0)


def resolve_manifest(raw: str) -> Path:
    """cwd-first, then the script's repo root (W323 cwd-independence law)."""
    p = Path(raw)
    if p.is_absolute():
        return p
    candidates = [Path.cwd() / p]
    candidates.append(Path(__file__).resolve().parent.parent / p)
    for c in candidates:
        if c.is_file():
            return c
    return candidates[0]


def _fallback_declared(entry: dict) -> List[str]:
    names: List[str] = []
    pf = entry.get("poster_fallback")
    if isinstance(pf, str) and pf.strip():
        names.append(pf.strip())
    fb = entry.get("fallbacks")
    if isinstance(fb, list):
        for x in fb:
            if isinstance(x, str) and x.strip() and x.strip() not in names:
                names.append(x.strip())
    return names


def _sha(path: Path) -> Optional[str]:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


# ------------------------------------------------------------------ audit

def audit_entry(entry: dict, media_dir: Path, target: float,
                tol: float) -> Dict[str, Any]:
    rec: Dict[str, Any] = {
        "slug": entry.get("slug"),
        "poster": entry.get("poster") if isinstance(entry.get("poster"), str) else None,
        "poster_dims": None,
        "poster_ratio": None,
        "video": entry.get("mp4") if isinstance(entry.get("mp4"), str) else None,
        "video_dims": None,
        "video_ratio": None,
        "fallback_declared": _fallback_declared(entry),
        "fallback_resolved": [],
        "sibling_fallbacks": [],
        "fallback_dims": {},
        "findings": [],
        "advisories": [],
    }
    poster = rec["poster"]

    # poster side: P1 / P2 / A5
    poster_path: Optional[Path] = None
    if poster:
        joined = _safe_join(media_dir, poster)
        if joined is not None and joined.is_file():
            poster_path = joined
    if poster_path is None:
        rec["findings"].append("P1 poster_missing")
    else:
        dims = _probe_dims(poster_path)
        rec["poster_dims"] = list(dims) if dims else None
        rec["poster_ratio"] = _ratio(dims)
        if rec["poster_ratio"] is None:
            rec["advisories"].append("A5 poster_dims_undecodable")
        elif rel_dev(rec["poster_ratio"], target) > tol:
            rec["findings"].append("P2 poster_aspect_off")

    # video side: P3 / P4 / A1
    video = rec["video"]
    vj = _safe_join(media_dir, video) if video else None
    vpath = vj if (vj is not None and vj.is_file()) else None
    if vpath is not None:
        vd = mp4_canvas_dims(vpath)
        rec["video_dims"] = list(vd) if vd else None
        rec["video_ratio"] = _ratio(vd)
    if rec["video_ratio"] is None:
        rec["advisories"].append("A1 video_dims_undecidable")
    else:
        if rel_dev(rec["video_ratio"], target) > tol:
            rec["findings"].append("P3 video_aspect_off")
        if rec["poster_ratio"] is not None and \
                rel_dev(rec["poster_ratio"], rec["video_ratio"]) > tol:
            rec["findings"].append("P4 poster_video_mismatch")

    # fallback side: F1 / F2 / F3 / A2 / A3 / A4
    declared = rec["fallback_declared"]
    siblings: List[str] = []
    if poster:
        stem = Path(poster).stem
        for ext in FALLBACK_EXTS:
            cand = f"{stem}{ext}"
            cp = _safe_join(media_dir, cand)
            if cp is not None and cp.is_file():
                siblings.append(cand)
    resolved: List[str] = []
    for name in declared:
        jp = _safe_join(media_dir, name)
        fp = jp if (jp is not None and jp.is_file()) else None
        if fp is None:
            rec["findings"].append("F2 fallback_unresolvable")
            continue
        resolved.append(name)
        fdims = _probe_dims(fp)
        if fdims is None:
            rec["advisories"].append("A4 fallback_undecodable")
        else:
            rec["fallback_dims"][name] = list(fdims)
            if rec["poster_ratio"] is not None and \
                    rel_dev(fdims[0] / fdims[1], rec["poster_ratio"]) > tol:
                rec["findings"].append("F3 fallback_aspect_off")
        if poster_path is not None:
            ph = _sha(poster_path)
            if ph is not None and ph == _sha(fp):
                rec["advisories"].append("A2 fallback_identical")
    # F1 only where there IS a poster to fall back for; P1 already says the
    # card's primary asset is gone.
    if poster_path is not None and not declared and not siblings:
        rec["findings"].append("F1 fallback_missing")
    rec["fallback_resolved"] = sorted(resolved)
    rec["sibling_fallbacks"] = sorted(siblings)

    fmts: Set[str] = set()
    if poster_path is not None:
        fmts.add(poster_path.suffix.lower())
    for name in rec["fallback_resolved"] + rec["sibling_fallbacks"]:
        fmts.add(Path(name).suffix.lower())
    if fmts and fmts.issubset({".webp"}):
        rec["advisories"].append("A3 poster_format_narrow")

    rec["findings"] = sorted(set(rec["findings"]))
    rec["advisories"] = sorted(set(rec["advisories"]))
    return rec


def load_manifest(manifest_path: Path) -> List[dict]:
    """InputLaw: rc 2 on anything untrustworthy; returns validated entries."""
    try:
        raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        raise SystemExit(2)
    if not isinstance(raw, list) or not raw:
        raise SystemExit(2)
    for e in raw:
        if not isinstance(e, dict) or not isinstance(e.get("slug"), str) \
                or not e["slug"]:
            raise SystemExit(2)
    return raw


def build_report(manifest_path: Path, media_dir: Path, target: float,
                 tol: float, only: Optional[set] = None) -> Dict[str, Any]:
    entries = load_manifest(manifest_path)
    records = [audit_entry(e, media_dir, target, tol) for e in entries
               if only is None or e["slug"] in only]
    records.sort(key=lambda r: str(r["slug"]))
    law_counts: Dict[str, int] = {}
    adv_counts: Dict[str, int] = {}
    for r in records:
        for f in r["findings"]:
            k = f.split(" ", 1)[0]
            law_counts[k] = law_counts.get(k, 0) + 1
        for a in r["advisories"]:
            k = a.split(" ", 1)[0]
            adv_counts[k] = adv_counts.get(k, 0) + 1
    findings = sum(len(r["findings"]) for r in records)
    advisories = sum(len(r["advisories"]) for r in records)
    return {
        "schema": SCHEMA,
        "tool_version": TOOL_VERSION,
        "manifest": str(manifest_path),
        "media_dir": str(media_dir),
        "target_ratio": target,
        "rel_tol": tol,
        "cards": len(records),
        "findings": findings,
        "advisories": advisories,
        "finding_laws": dict(sorted(law_counts.items())),
        "advisory_laws": dict(sorted(adv_counts.items())),
        "entries": records,
    }


def render_markdown(rep: Dict[str, Any]) -> str:
    lines: List[str] = []
    lines.append(f"# Explainer poster aspect parity — {SCHEMA}")
    lines.append("")
    lines.append(f"- manifest: `{rep['manifest']}`")
    lines.append(f"- media dir: `{rep['media_dir']}`")
    lines.append(f"- cards: {rep['cards']}")
    lines.append(f"- target ratio: {rep['target_ratio']:.6f} "
                 f"± {rep['rel_tol']:g} relative")
    lines.append(f"- **findings: {rep['findings']}** · advisories: {rep['advisories']}")
    lines.append("")
    lines.append("| slug | poster dims | video dims | poster↔video dev | findings | advisories |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for r in rep["entries"]:
        pd = "x".join(map(str, r["poster_dims"])) if r["poster_dims"] else "—"
        vd = "x".join(map(str, r["video_dims"])) if r["video_dims"] else "—"
        dev = "—"
        if r["poster_ratio"] and r["video_ratio"]:
            dev = f"{rel_dev(r['poster_ratio'], r['video_ratio']):.4f}"
        lines.append(f"| {r['slug']} | {pd} | {vd} | {dev} | "
                     f"{'; '.join(r['findings']) or '—'} | "
                     f"{'; '.join(r['advisories']) or '—'} |")
    lines.append("")
    lines.append("## Laws")
    lines.append("")
    lines.append("P1 poster_missing · P2 poster_aspect_off · P3 video_aspect_off · "
                 "P4 poster_video_mismatch · F1 fallback_missing · "
                 "F2 fallback_unresolvable · F3 fallback_aspect_off · "
                 "A1 video_dims_undecidable · A2 fallback_identical · "
                 "A3 poster_format_narrow · A4 fallback_undecodable · "
                 "A5 poster_dims_undecodable")
    if rep["finding_laws"]:
        lines.append("")
        lines.append("Finding census: " + ", ".join(
            f"{k}={v}" for k, v in rep["finding_laws"].items()))
    if rep["advisory_laws"]:
        lines.append("Advisory census: " + ", ".join(
            f"{k}={v}" for k, v in rep["advisory_laws"].items()))
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--manifest", default=DEFAULT_MANIFEST)
    ap.add_argument("--media-dir", default=None,
                    help="override (default: the manifest's own directory)")
    ap.add_argument("--target", default=DEFAULT_TARGET)
    ap.add_argument("--aspect-rel-tol", type=float, default=DEFAULT_REL_TOL)
    ap.add_argument("--entry", action="append", dest="entries", metavar="SLUG",
                    help="restrict audit to this slug (repeatable)")
    ap.add_argument("--json", action="store_true", help="print JSON report")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    try:
        target = parse_target(args.target)
    except ValueError:
        print(f"InputLaw: {args.target!r} is not a W:H target ratio",
              file=sys.stderr)
        return 2
    if not (0.0 <= args.aspect_rel_tol < 1.0):
        print("InputLaw: --aspect-rel-tol must be in [0,1)", file=sys.stderr)
        return 2

    manifest_path = resolve_manifest(args.manifest)
    if not manifest_path.is_file():
        print(f"InputLaw: manifest not found: {manifest_path}", file=sys.stderr)
        return 2
    media_dir = Path(args.media_dir) if args.media_dir else manifest_path.parent
    if not media_dir.is_dir():
        print(f"InputLaw: media dir not found: {media_dir}", file=sys.stderr)
        return 2

    try:
        rep = build_report(manifest_path, media_dir, target,
                           args.aspect_rel_tol,
                           set(args.entries) if args.entries else None)
    except SystemExit:
        print("InputLaw: malformed manifest or entries without string slugs",
              file=sys.stderr)
        return 2

    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(rep, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_markdown(rep), encoding="utf-8")
    if args.json:
        print(json.dumps(rep, indent=1, sort_keys=True))
    elif not args.quiet:
        print(f"{SCHEMA}: {rep['cards']} cards, {rep['findings']} findings, "
              f"{rep['advisories']} advisories "
              f"(target {rep['target_ratio']:.4f} ± {rep['rel_tol']:g})")
        for r in rep["entries"]:
            if r["findings"] or r["advisories"]:
                print(f"  {r['slug']}: "
                      + ("; ".join(r["findings"]) or "clean")
                      + ((" | adv: " + "; ".join(r["advisories"]))
                         if r["advisories"] else ""))

    rc = 1 if rep["findings"] else 0
    if args.strict_advisories and rep["advisories"]:
        rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
