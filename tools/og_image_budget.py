#!/usr/bin/env python3
"""W353 (2026-12-23) — open-graph social-preview aspect & byte-cap CLI (JSON->MD).

Validates a synthetic social-preview image manifest (PNG/JPG records with
declared width/height/format/bytes) against the open-graph card laws and
renders a Markdown audit. Pure stdlib; deterministic; NO CLOCK; fail-closed.

Manifest shape (l3-portfolio/og-image-budget/v1)::

    {"byte_cap": 5000000,            # optional manifest-wide cap (bytes)
     "images": [
       {"id": "...", "file": "...", "format": "png",
        "width": 1200, "height": 630, "bytes": 245760,
        "byte_cap": 100000}          # optional per-entry override
     ]}

Laws
----
G1 ``ratio_off_og``        — width/height must hit the open-graph ratio
                             1200:630 (1.9048:1, the "1.91:1" card standard)
                             within +/-1% relative deviation. 2:1 (1200x600)
                             deviates 5.0% and fires; 1180x620 deviates 0.08%
                             and passes. Zero/non-positive dims fire too.
G2 ``byte_cap_exceeded``   — bytes must be STRICTLY UNDER the cap. Cap
                             resolution: per-entry ``byte_cap`` > manifest
                             ``byte_cap`` > 5,000,000 (X card law: the image
                             file must be under 5 MB; the strictest major
                             platform limit — Facebook allows 8 MB).
G3 ``format_unsupported``  — social preview is PNG/JPG only; ``format``
                             (case-insensitive) must be png, jpg or jpeg.
                             webp/gif/bmp fire.
A1 ``near_cap``            — ADVISORY (rc-neutral): bytes >= 90% of the cap
                             but still under it (one byte of headroom left).
E0 ``entry_incomplete``    — a record that is not an object, or is missing a
                             required key (id/file/format/width/height/bytes).
R0                          — IO/parse fail-closed: manifest missing, bad
                             JSON, top level not an object, or ``images`` not
                             a list -> rc 2.

Exit codes: 0 clean (advisories do not affect rc) · 1 findings · 2 R0.

Grounding (search_hub web, 2026-12-23):
- ogdynamic.com/blog/og-image-size-guide — 1200x630 standard; X card docs:
  min 300x157, max 4096x4096, file under 5 MB.
- krumzi.com/blog/og-image-size-cheat-sheet-1200x630 — 1200x630 is the
  reliable cross-platform (FB/X/LinkedIn) choice.
- tool.teamzlab.com/seo/og-image-preview-validator — "ideal OG image size is
  1200 x 630 pixels with a 1.91:1 aspect ratio. Keep file size under 5 MB."
- kb.raramuridesign.com — 1200x630; min 600x315; avoid exceeding 4096x4096.

Usage::

    python3 tools/og_image_budget.py --manifest tools/og_image_budget_example.json
    python3 tools/og_image_budget.py --manifest M.json --json
    python3 tools/og_image_budget.py --manifest M.json --md   # writes
    #   reports/og-image-budget-audit.{md,json}
    python3 tools/og_image_budget.py --manifest M.json --quiet
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

REPO = Path(__file__).resolve().parent.parent
SCHEMA = "l3-portfolio/og-image-budget/v1"

# ---------------------------------------------------------------------------
# Budgets (grounded in the social-preview card laws above).
# ---------------------------------------------------------------------------
OG_WIDTH = 1200
OG_HEIGHT = 630
OG_RATIO = OG_WIDTH / OG_HEIGHT   # 1.904761... == the "1.91:1" card standard
RATIO_TOL_PCT = 1.0               # G1: relative deviation ceiling (%)
BYTE_CAP_BYTES = 5_000_000        # 5 MB — X card law "file under 5 MB"
FORMATS = ("png", "jpg", "jpeg")  # G3: social-preview PNG/JPG only
NEAR_CAP_RATIO = 0.90             # A1 advisory threshold

IMAGE_REQUIRED = ("id", "file", "format", "width", "height", "bytes")


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _resolve_cap(entry: Dict[str, Any], manifest: Dict[str, Any]) -> int:
    """Per-entry byte_cap > manifest byte_cap > lane default."""
    for rec in (entry, manifest):
        cap = rec.get("byte_cap")
        if _is_num(cap) and cap > 0:
            return int(cap)
    return BYTE_CAP_BYTES


def audit_manifest(manifest: Dict[str, Any]) -> Dict[str, Any]:
    images = manifest.get("images")
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    entries_seen = 0

    def add(out: List[Dict[str, Any]], iid: str, law: str, kind: str,
            detail: str) -> None:
        out.append({"id": iid, "law": law, "kind": kind, "detail": detail})

    if not isinstance(images, list):
        return {"schema": SCHEMA, "entries_seen": 0, "findings": findings,
                "advisories": advisories,
                "error": "manifest.images is not a list"}

    for i, entry in enumerate(images):
        iid = f"images[{i}]"
        if not isinstance(entry, dict):
            add(findings, iid, "E0", "entry_incomplete",
                f"record is {type(entry).__name__}, not an object")
            continue
        iid = str(entry.get("id") or iid)
        for key in IMAGE_REQUIRED:
            if key not in entry:
                add(findings, iid, "E0", "entry_incomplete",
                    f"missing required key {key!r}")
        entries_seen += 1

        # -- G1 open-graph ratio 1200:630 (+/- RATIO_TOL_PCT) ----------------
        w, h = entry.get("width"), entry.get("height")
        if _is_num(w) and _is_num(h):
            if w <= 0 or h <= 0:
                add(findings, iid, "G1", "ratio_off_og",
                    f"{w}x{h} non-positive dimensions, OG budget "
                    f"{OG_WIDTH}x{OG_HEIGHT}")
            else:
                ratio = w / h
                dev_pct = abs(ratio - OG_RATIO) / OG_RATIO * 100.0
                if dev_pct > RATIO_TOL_PCT:
                    add(findings, iid, "G1", "ratio_off_og",
                        f"{w}x{h} ratio {ratio:.4f}:1 deviates {dev_pct:.2f}% "
                        f"from OG {OG_RATIO:.4f}:1 (1200x630, tolerance "
                        f"{RATIO_TOL_PCT:g}%)")

        # -- G2 byte cap (strictly-under law) + A1 near-cap advisory ----------
        cap = _resolve_cap(entry, manifest)
        nbytes = entry.get("bytes")
        if _is_num(nbytes):
            if nbytes >= cap:
                add(findings, iid, "G2", "byte_cap_exceeded",
                    f"{nbytes} bytes >= cap {cap} (law: strictly under cap; "
                    f"delta {nbytes - cap:+d})")
            elif nbytes >= NEAR_CAP_RATIO * cap:
                add(advisories, iid, "A1", "near_cap",
                    f"{nbytes} bytes >= {NEAR_CAP_RATIO:.0%} of cap {cap} "
                    "(still under cap)")

        # -- G3 social-preview format law -------------------------------------
        fmt = entry.get("format")
        if not (isinstance(fmt, str) and fmt.lower() in FORMATS):
            add(findings, iid, "G3", "format_unsupported",
                f"format {fmt!r}, social preview allows "
                f"{'/'.join(FORMATS)}")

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
        "# Open-graph social-preview aspect & byte-cap audit (W353)",
        "",
        f"- schema: `{report['schema']}`",
        f"- manifest: `{manifest_path}`",
        f"- entries checked: {report['entries_seen']}",
        f"- **findings: {len(report['findings'])}**"
        + (f" ({', '.join(f'{k} x{v}' for k, v in report['finding_kinds'].items())})"
           if report["finding_kinds"] else ""),
        f"- A1 near-cap advisories (rc-neutral): "
        f"{len(report['advisories'])}",
        "",
        "Budgets: 1200x630 (1.91:1, +/-1% ratio tolerance) · file strictly "
        "under 5 MB (X-card law; entry > manifest > default cap resolution) · "
        "png/jpg/jpeg only (ogdynamic.com/blog/og-image-size-guide; "
        "krumzi.com/blog/og-image-size-cheat-sheet-1200x630; "
        "tool.teamzlab.com/seo/og-image-preview-validator).",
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
                    help="path to the social-preview image manifest JSON")
    ap.add_argument("--json", action="store_true",
                    help="print the machine report on stdout")
    ap.add_argument("--md", action="store_true",
                    help="emit reports/og-image-budget-audit.{md,json}")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the human summary")
    args = ap.parse_args(argv)

    mpath = Path(args.manifest)
    if not mpath.is_file():
        print(f"og-image-budget: manifest not found: {mpath}",
              file=sys.stderr)
        return 2
    try:
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        print(f"og-image-budget: bad manifest: {exc}", file=sys.stderr)
        return 2
    if not isinstance(manifest, dict):
        print("og-image-budget: manifest top level is not an object",
              file=sys.stderr)
        return 2

    report = audit_manifest(manifest)
    if report["error"]:
        print(f"og-image-budget: {report['error']}", file=sys.stderr)
        return 2

    if args.md:
        out = REPO / "reports"
        out.mkdir(parents=True, exist_ok=True)
        (out / "og-image-budget-audit.md").write_text(
            _render_md(report, str(mpath)), encoding="utf-8")
        (out / "og-image-budget-audit.json").write_text(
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
