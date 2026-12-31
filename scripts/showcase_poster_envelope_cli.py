#!/usr/bin/env python3
"""showcase_poster_envelope_cli.py — multi-surface poster ENVELOPE checker.

Wave 352 (mm2_visual_media_qa, 2026-12-28). Schema
``l3-portfolio/showcase-poster-envelope/v1``. Pure stdlib, read-only, offline:
no clock, no RNG, no network, no image decoder, byte-deterministic.

THE QUESTION
------------
One poster file is consumed by SEVERAL surfaces at once: the ``<video poster>``
frame (16:9), the ``og:image`` card (1.91:1), the ``twitter:image`` card (2:1),
a GitHub social preview (2:1, PNG/JPG/GIF, < 1 MB), a gallery thumbnail. Each
surface crops the SAME pixels to its own ratio and refuses the file above its
own byte cap. Every incumbent judges one surface at a time, so the file that
satisfies each surface individually can still lose a sixth of its art on the
tightest one — and nobody ever states the box that survives ALL of them.

THE AXIS, and the incumbency carve (read- and grep-proven 2026-12-28)
---------------------------------------------------------------------
* ``scripts/check_poster_budgets.py`` (W324) — ONE manifest's .webp bytes and a
  single 16:9 law. Never opens a second surface.
* ``tools/video_poster_budget.py`` (W347) — synthetic MP4+poster metadata vs
  the repo's own 1280x720 / < 1.2 MB budget. One surface (the video).
* ``tools/og_image_budget.py`` (W353) — ONE og ratio (1200:630) + ONE byte cap.
* ``scripts/og_card_bounds_cli.py`` (W472) S2 — crop-safe margin for ``<text>``
  boxes inside SVG ARTBOARDS. Raster posters, pixel envelopes: not covered.
* ``scripts/check_image_crop_fit.py`` (W173) — declared CSS box vs intrinsic
  ratio on an HTML page. The client's crop is not a CSS box.
* ``scripts/og_card_dimension_census_cli.py`` (W283) / ``check_og_image_dims.py``
  / ``img_intrinsic_dim_mismatch_cli.py`` (W487) — per-surface declaration or
  per-asset pixel truth; never a cross-surface INTERSECTION.
* ``scripts/asset_budget_linter.py`` (W253) — bytes vs the repo budget only.
=> the cross-surface envelope (tightest byte cap, worst crop, surviving safe
box, format intersection) over a declared asset list was unowned, and no
incumbent reads JSONL (grep: every poster tool parses JSON manifests).

INPUT — JSONL, one record per line (blank lines and ``#`` comments ignored)::

    {"id": "hero-project-overview-30s",
     "file": "site/media/videos/hero-project-overview-30s.webp",
     "format": "webp", "width": 1280, "height": 720, "bytes": 31400,
     "surfaces": ["video_poster", "og_image", "twitter_large_image"],
     "budget_bytes": 65536}          # optional per-record owner budget

``file`` is a label for the report; this tool NEVER opens it (no decoder, no
disk read) — the record's ``width``/``height``/``bytes`` are the declared
truth, exactly as a build manifest publishes it.

SURFACES (name -> published envelope; every row cited, see SOURCES)
-------------------------------------------------------------------
video_poster          ratio 16:9 (this repo's own pipeline, spec line 39),
                      no platform minimum, no platform byte cap.
og_image              Meta: hard min 200x200; >= 600x315 for the large
                      preview; >= 1200x630 best; keep close to 1.91:1 to avoid
                      Feed cropping; file must not exceed 8 MB.
linkedin_image        LinkedIn: min 1200x627; recommended 1.91:1; max 5 MB;
                      under 401 px wide renders as a thumbnail.
twitter_large_image   X ``summary_large_image``: 2:1; min 300x157; max
                      4096x4096; under 5 MB; JPG/PNG/WEBP/GIF — SVG is not
                      supported. LAST PUBLISHED RULES (X retired the card
                      docs; the figures come from the archived page).
github_social_preview GitHub: PNG, JPG or GIF; under 1 MB; at least 640x320,
                      1280x640 for best display (2:1) — a recommendation, the
                      page states no hard minimum.
gallery_thumb         repo-local thumbnail; no platform law at all (the
                      record's own ``budget_bytes`` still applies).

LAWS (F = finding -> rc 1; A = advisory, ``--strict`` promotes)
---------------------------------------------------------------
E1 F below_hard_min          a consuming surface's HARD minimum not met
                             (og_image 200x200, linkedin 1200x627,
                             twitter 300x157, video_poster none, github none)
E2 A below_recommended       under a surface's recommended size (og_image
                             1200x630, og_image large-preview floor 600x315,
                             github 1280x640)
E3 F crop_loss_over_tol      cover-cropping the asset to a consuming
                             surface's ratio discards more than
                             ``--max-crop`` of one axis (detail names the
                             axis, the px lost and the fraction)
E4 F above_max_dims          over a surface's maximum canvas (twitter 4096^2)
E5 F bytes_over_platform_cap bytes over the TIGHTEST byte cap among the
                             consuming surfaces (a client refuses the file)
E6 F bytes_over_owner_budget bytes over ``budget_bytes`` (record) or
                             ``--budget-bytes`` (default 65536, the W324
                             poster budget): the repo's own LCP budget
E7 F format_unsupported      ``format`` is not in the allow-list of a
                             consuming surface that documents one (twitter:
                             no SVG; github: PNG/JPG/GIF only, so a .webp
                             poster is refused there)
A1 A crop_loss_minor         crop loss > 0 and <= ``--max-crop``: intentional,
                             reported with the px
A2 A bytes_near_cap          bytes within ``--near-frac`` of the tightest
                             applicable cap (headroom about to vanish)
A3 A thumbnail_width         linkedin_image under 401 px wide -> thumbnail

Always computed per record (never a law): ``tightest_cap_bytes`` (min over
the consuming surfaces' platform caps and the owner budget) and ``safe_box``
— the centred box, in asset pixels, that survives EVERY consuming surface's
crop, with its x/y margins. That box is the answer the fleet cannot get from
any single-surface tool.

NOT HERE (owned elsewhere): file existence / header decode (W253, W487),
manifest<->disk bytes drift (W253 D3, W324), og:tag presence and parity
(W326/W327/W434), card TEXT budgets (W472), CSS box vs intrinsic ratio
(W173), video codec/faststart/duration (W347).

SOURCES (live-verified 2026-12-28)
----------------------------------
https://developers.facebook.com/docs/sharing/webmasters/images
https://www.linkedin.com/help/linkedin/answer/a521928
https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/customizing-your-repositorys-social-media-preview
https://web.archive.org/web/20250531182428/https://developer.x.com/en/docs/x-for-websites/cards/overview/summary-card-with-large-image
    (X card docs retired; archived 2025-05-31 copy is the last published set)
PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md line 39 (1280x720, WebP poster)

USAGE
-----
    showcase_poster_envelope_cli.py --jsonl assets.jsonl [--jsonl more.jsonl]
        [--budget-bytes N] [--max-crop F] [--near-frac F] [--top N]
        [--strict] [--json] [--json-out FILE] [--out FILE]

EXIT CODES: 0 clean · 1 >= 1 finding (or any finding with --strict) ·
2 input law (bad JSONL, missing/dup id, unknown surface, bad knob) ·
3 boundary fail-closed (protected tree or RFC1918 literal in the input).
Nothing is written on rc 2 / rc 3.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/showcase-poster-envelope/v1"
TOOL_VERSION = "1.0.0"

MB = 1_000_000  # platforms publish decimal MB; kept literal, not 2**20

# name -> envelope. ratio None = the surface crops nothing of its own accord.
SURFACES: dict[str, dict] = {
    "video_poster": {
        "ratio": 16 / 9,
        "ratio_label": "16:9",
        "hard_min": None,
        "recommended": None,
        "max_dims": None,
        "byte_cap": None,
        "formats": None,
        "note": "repo pipeline frame (spec line 39); no platform law",
    },
    "og_image": {
        "ratio": 1.91,
        "ratio_label": "1.91:1",
        "hard_min": (200, 200),
        "recommended": (1200, 630),
        "max_dims": None,
        "byte_cap": 8 * MB,
        "formats": None,
        "note": "Meta: min 200x200, >=600x315 large preview, 8 MB max",
    },
    "linkedin_image": {
        "ratio": 1.91,
        "ratio_label": "1.91:1",
        "hard_min": (1200, 627),
        "recommended": None,
        "max_dims": None,
        "byte_cap": 5 * MB,
        "formats": None,
        "note": "LinkedIn: min 1200x627, 5 MB max, <401px wide = thumbnail",
    },
    "twitter_large_image": {
        "ratio": 2.0,
        "ratio_label": "2:1",
        "hard_min": (300, 157),
        "recommended": None,
        "max_dims": (4096, 4096),
        "byte_cap": 5 * MB,
        "formats": ("jpg", "jpeg", "png", "webp", "gif"),
        "note": "X summary_large_image (archived rules); SVG unsupported",
    },
    "github_social_preview": {
        "ratio": 2.0,
        "ratio_label": "2:1",
        "hard_min": None,
        "recommended": (1280, 640),
        "max_dims": None,
        "byte_cap": 1 * MB,
        "formats": ("png", "jpg", "jpeg", "gif"),
        "note": "GitHub: PNG/JPG/GIF under 1 MB, 1280x640 for best display",
    },
    "gallery_thumb": {
        "ratio": None,
        "ratio_label": "none",
        "hard_min": None,
        "recommended": None,
        "max_dims": None,
        "byte_cap": None,
        "formats": None,
        "note": "repo-local thumbnail; owner budget only",
    },
}

OG_LARGE_PREVIEW_FLOOR = (600, 315)  # Meta: below this the card renders small
LINKEDIN_THUMB_WIDTH = 401

ERROR_LAWS = (
    "E1",
    "E3",
    "E4",
    "E5",
    "E6",
    "E7",
)
ADVISORY_LAWS = ("A1", "A2", "A3")
LAW_NAMES = {
    "E1": "below_hard_min",
    "E2": "below_recommended",
    "E3": "crop_loss_over_tol",
    "E4": "above_max_dims",
    "E5": "bytes_over_platform_cap",
    "E6": "bytes_over_owner_budget",
    "E7": "format_unsupported",
    "A1": "crop_loss_minor",
    "A2": "bytes_near_cap",
    "A3": "thumbnail_width",
}

DEFAULT_BUDGET_BYTES = 65536  # W324 poster budget (LCP-friendly)
DEFAULT_MAX_CROP = 0.05
DEFAULT_NEAR_FRAC = 0.10

PROTECTED_PREFIXES = (
    "/home/jonathon/ZWork",
    "/home/jonathon/Probate",
    "koopa:/mnt/backup",
)
# Strict RFC1918 only; loopback is legal documentation content in this corpus.
LAN_RE = re.compile(
    r"\b(?:10(?:\.\d{1,3}){3}"
    r"|192\.168(?:\.\d{1,3}){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2})\b"
)

SOURCES = (
    "https://developers.facebook.com/docs/sharing/webmasters/images",
    "https://www.linkedin.com/help/linkedin/answer/a521928",
    "https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/customizing-your-repositorys-social-media-preview",
    "https://web.archive.org/web/20250531182428/https://developer.x.com/en/docs/x-for-websites/cards/overview/summary-card-with-large-image",
    "PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md:39",
)


class InputLaw(Exception):
    """rc 2 — the input cannot be judged at all."""


class Boundary(Exception):
    """rc 3 — the input names a protected tree or a private LAN literal."""


def _guard_text(text: str, label: str) -> None:
    for prefix in PROTECTED_PREFIXES:
        if prefix in text:
            # Name only: never echo the surrounding content.
            raise Boundary(f"protected tree named in {label}: {prefix}")
    if LAN_RE.search(text):
        raise Boundary(f"RFC1918 literal in {label}")


def _is_pos_int(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v > 0


def _is_nonneg_int(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def parse_records(paths: list[str]) -> list[dict]:
    """Read JSONL records. Raises InputLaw / Boundary; never returns partial."""
    records: list[dict] = []
    seen: set[str] = set()
    for raw_path in paths:
        path = Path(raw_path)
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise InputLaw(f"unreadable jsonl {raw_path}: {exc.strerror}") from None
        _guard_text(text, path.name)
        for lineno, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            try:
                obj = json.loads(stripped)
            except ValueError as exc:
                raise InputLaw(f"{path.name}:{lineno}: not JSON ({exc.args[0]})") from None
            if not isinstance(obj, dict):
                raise InputLaw(f"{path.name}:{lineno}: record is not an object")
            rid = obj.get("id")
            if not isinstance(rid, str) or not rid.strip():
                raise InputLaw(f"{path.name}:{lineno}: missing non-empty string id")
            if rid in seen:
                raise InputLaw(f"{path.name}:{lineno}: duplicate id {rid!r}")
            seen.add(rid)
            surfaces = obj.get("surfaces")
            if not isinstance(surfaces, list) or not surfaces:
                raise InputLaw(f"{path.name}:{lineno}: {rid}: surfaces must be a non-empty list")
            for s in surfaces:
                if not isinstance(s, str) or s not in SURFACES:
                    raise InputLaw(
                        f"{path.name}:{lineno}: {rid}: unknown surface {s!r}"
                    )
            if len(set(surfaces)) != len(surfaces):
                raise InputLaw(f"{path.name}:{lineno}: {rid}: duplicate surface")
            if not _is_pos_int(obj.get("width")) or not _is_pos_int(obj.get("height")):
                raise InputLaw(f"{path.name}:{lineno}: {rid}: width/height must be positive ints")
            if not _is_nonneg_int(obj.get("bytes")):
                raise InputLaw(f"{path.name}:{lineno}: {rid}: bytes must be a non-negative int")
            fmt = obj.get("format")
            if not isinstance(fmt, str) or not fmt.strip():
                raise InputLaw(f"{path.name}:{lineno}: {rid}: format must be a non-empty string")
            budget = obj.get("budget_bytes")
            if budget is not None and not _is_pos_int(budget):
                raise InputLaw(f"{path.name}:{lineno}: {rid}: budget_bytes must be a positive int")
            records.append(
                {
                    "id": rid,
                    "file": obj.get("file") if isinstance(obj.get("file"), str) else "",
                    "format": fmt.strip().lower().lstrip("."),
                    "width": obj["width"],
                    "height": obj["height"],
                    "bytes": obj["bytes"],
                    "surfaces": list(surfaces),
                    "budget_bytes": budget,
                    "source": f"{path.name}:{lineno}",
                }
            )
    if not records:
        raise InputLaw("no records: input is vacuous")
    return records


def cover_crop(w: int, h: int, ratio: float) -> dict:
    """Cover-crop a w x h asset to ``ratio``; return the surviving box.

    ``loss_frac`` is the fraction of ONE axis discarded (the axis named in
    ``loss_axis``); ``visible_*`` is the centred box that survives.
    """
    asset_ratio = w / h
    if abs(asset_ratio - ratio) < 1e-12:
        return {
            "loss_axis": "none",
            "lost_px": 0,
            "loss_frac": 0.0,
            "visible_w": w,
            "visible_h": h,
        }
    if asset_ratio > ratio:  # source wider than the box -> WIDTH is cut
        visible_w = h * ratio
        lost = w - visible_w
        return {
            "loss_axis": "width",
            "lost_px": lost,
            "loss_frac": lost / w,
            "visible_w": visible_w,
            "visible_h": float(h),
        }
    visible_h = w / ratio  # source taller than the box -> HEIGHT is cut
    lost = h - visible_h
    return {
        "loss_axis": "height",
        "lost_px": lost,
        "loss_frac": lost / h,
        "visible_w": float(w),
        "visible_h": visible_h,
    }


def judge_record(rec: dict, budget_bytes: int, max_crop: float, near_frac: float) -> dict:
    w, h, size = rec["width"], rec["height"], rec["bytes"]
    owner_budget = rec["budget_bytes"] if rec["budget_bytes"] is not None else budget_bytes
    findings: list[dict] = []

    def add(law: str, surface: str, detail: dict) -> None:
        findings.append(
            {
                "id": rec["id"],
                "law": law,
                "name": LAW_NAMES[law],
                "kind": "error" if law in ERROR_LAWS else "advisory",
                "surface": surface,
                "detail": detail,
            }
        )

    platform_caps: list[tuple[str, int]] = []
    safe_w, safe_h = float(w), float(h)
    crop_rows: list[dict] = []

    for name in rec["surfaces"]:
        env = SURFACES[name]
        hard = env["hard_min"]
        if hard and (w < hard[0] or h < hard[1]):
            add("E1", name, {"measured": [w, h], "hard_min": list(hard)})
        rec_size = env["recommended"]
        if rec_size and (w < rec_size[0] or h < rec_size[1]):
            add("E2", name, {"measured": [w, h], "recommended": list(rec_size)})
        if name == "og_image" and (w < OG_LARGE_PREVIEW_FLOOR[0] or h < OG_LARGE_PREVIEW_FLOOR[1]):
            add(
                "E2",
                name,
                {"measured": [w, h], "recommended": list(OG_LARGE_PREVIEW_FLOOR), "why": "large-preview floor"},
            )
        maxd = env["max_dims"]
        if maxd and (w > maxd[0] or h > maxd[1]):
            add("E4", name, {"measured": [w, h], "max_dims": list(maxd)})
        if env["byte_cap"] is not None:
            platform_caps.append((name, env["byte_cap"]))
            if size > env["byte_cap"]:
                add("E5", name, {"bytes": size, "cap": env["byte_cap"], "over_by": size - env["byte_cap"]})
        fmts = env["formats"]
        if fmts and rec["format"] not in fmts:
            add("E7", name, {"format": rec["format"], "allowed": list(fmts)})
        if name == "linkedin_image" and w < LINKEDIN_THUMB_WIDTH:
            add("A3", name, {"width": w, "thumb_below": LINKEDIN_THUMB_WIDTH})
        ratio = env["ratio"]
        if ratio is not None:
            crop = cover_crop(w, h, ratio)
            crop["surface"] = name
            crop["ratio_label"] = env["ratio_label"]
            crop_rows.append(crop)
            if crop["loss_frac"] > max_crop:
                add(
                    "E3",
                    name,
                    {
                        "loss_axis": crop["loss_axis"],
                        "lost_px": round(crop["lost_px"], 1),
                        "loss_frac": round(crop["loss_frac"], 4),
                        "tol": max_crop,
                        "ratio": env["ratio_label"],
                    },
                )
            elif crop["loss_frac"] > 0:
                add(
                    "A1",
                    name,
                    {
                        "loss_axis": crop["loss_axis"],
                        "lost_px": round(crop["lost_px"], 1),
                        "loss_frac": round(crop["loss_frac"], 4),
                        "ratio": env["ratio_label"],
                    },
                )
            safe_w = min(safe_w, crop["visible_w"])
            safe_h = min(safe_h, crop["visible_h"])

    if size > owner_budget:
        add("E6", "owner_budget", {"bytes": size, "budget": owner_budget, "over_by": size - owner_budget})

    caps = [c for _, c in platform_caps] + [owner_budget]
    tightest = min(caps)
    if size <= tightest and size >= tightest * (1 - near_frac):
        add("A2", "tightest_cap", {"bytes": size, "cap": tightest, "headroom": tightest - size})

    safe = {
        "width": int(safe_w // 1),
        "height": int(safe_h // 1),
        "margin_x": round((w - safe_w) / 2, 1),
        "margin_y": round((h - safe_h) / 2, 1),
        "retained_frac": round((safe_w * safe_h) / (w * h), 4),
    }
    return {
        "id": rec["id"],
        "file": rec["file"],
        "format": rec["format"],
        "width": w,
        "height": h,
        "bytes": size,
        "surfaces": rec["surfaces"],
        "owner_budget_bytes": owner_budget,
        "tightest_cap_bytes": tightest,
        "platform_caps": [{"surface": n, "cap": c} for n, c in platform_caps],
        "crops": [
            {
                "surface": c["surface"],
                "ratio_label": c["ratio_label"],
                "loss_axis": c["loss_axis"],
                "lost_px": round(c["lost_px"], 1),
                "loss_frac": round(c["loss_frac"], 4),
            }
            for c in crop_rows
        ],
        "safe_box": safe,
        "findings": findings,
    }


def build_payload(records: list[dict], args: argparse.Namespace) -> dict:
    rows = [judge_record(r, args.budget_bytes, args.max_crop, args.near_frac) for r in records]
    rows.sort(key=lambda r: r["id"])
    all_findings = [f for row in rows for f in row["findings"]]
    all_findings.sort(key=lambda f: (f["id"], f["law"], f["surface"], json.dumps(f["detail"], sort_keys=True)))
    by_law: dict[str, int] = {}
    for f in all_findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    errors = sum(1 for f in all_findings if f["kind"] == "error")
    advisories = sum(1 for f in all_findings if f["kind"] == "advisory")
    return {
        "schema": SCHEMA,
        "tool_version": TOOL_VERSION,
        "knobs": {
            "budget_bytes": args.budget_bytes,
            "max_crop": args.max_crop,
            "near_frac": args.near_frac,
            "strict": bool(args.strict),
        },
        "records": rows,
        "findings": all_findings,
        "totals": {
            "records": len(rows),
            "errors": errors,
            "advisories": advisories,
            "by_law": {k: by_law[k] for k in sorted(by_law)},
        },
        "surfaces": {
            name: {
                "ratio_label": env["ratio_label"],
                "hard_min": list(env["hard_min"]) if env["hard_min"] else None,
                "recommended": list(env["recommended"]) if env["recommended"] else None,
                "max_dims": list(env["max_dims"]) if env["max_dims"] else None,
                "byte_cap": env["byte_cap"],
                "formats": list(env["formats"]) if env["formats"] else None,
                "note": env["note"],
            }
            for name, env in sorted(SURFACES.items())
        },
        "sources": list(SOURCES),
    }


def render_markdown(payload: dict) -> str:
    t = payload["totals"]
    out: list[str] = []
    out.append("# Showcase poster envelope audit")
    out.append("")
    out.append(f"Schema `{payload['schema']}` · tool {payload['tool_version']} · deterministic (no clock).")
    out.append("")
    out.append(
        f"**{t['records']} records · {t['errors']} errors · {t['advisories']} advisories** "
        f"· by_law `{json.dumps(t['by_law'], sort_keys=True)}`"
    )
    out.append("")
    out.append("## Records")
    out.append("")
    out.append("| id | dims | bytes | surfaces | tightest cap | safe box (px) | margins x/y | retained |")
    out.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for r in payload["records"]:
        sb = r["safe_box"]
        out.append(
            f"| `{r['id']}` | {r['width']}x{r['height']} {r['format']} | {r['bytes']} | "
            f"{', '.join(r['surfaces'])} | {r['tightest_cap_bytes']} | "
            f"{sb['width']}x{sb['height']} | {sb['margin_x']}/{sb['margin_y']} | {sb['retained_frac']} |"
        )
    out.append("")
    out.append("## Findings")
    out.append("")
    if not payload["findings"]:
        out.append("None.")
    else:
        out.append("| id | law | kind | surface | detail |")
        out.append("| --- | --- | --- | --- | --- |")
        for f in payload["findings"]:
            out.append(
                f"| `{f['id']}` | {f['law']} {f['name']} | {f['kind']} | {f['surface']} | "
                f"`{json.dumps(f['detail'], sort_keys=True)}` |"
            )
    out.append("")
    out.append("## Surface envelopes")
    out.append("")
    out.append("| surface | ratio | hard min | recommended | max dims | byte cap | formats | note |")
    out.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for name, env in payload["surfaces"].items():
        out.append(
            f"| {name} | {env['ratio_label']} | {env['hard_min'] or '—'} | {env['recommended'] or '—'} | "
            f"{env['max_dims'] or '—'} | {env['byte_cap'] if env['byte_cap'] is not None else '—'} | "
            f"{', '.join(env['formats']) if env['formats'] else '—'} | {env['note']} |"
        )
    out.append("")
    out.append("## Sources")
    out.append("")
    for s in payload["sources"]:
        out.append(f"- {s}")
    out.append("")
    return "\n".join(out)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="showcase_poster_envelope_cli.py",
        description="Cross-surface poster dimension & byte-budget envelope checker (JSONL -> MD/JSON).",
    )
    p.add_argument("--jsonl", action="append", required=True, metavar="FILE", help="JSONL asset records (repeatable)")
    p.add_argument("--budget-bytes", type=int, default=DEFAULT_BUDGET_BYTES, help=f"owner poster budget (default {DEFAULT_BUDGET_BYTES})")
    p.add_argument("--max-crop", type=float, default=DEFAULT_MAX_CROP, help=f"max tolerated crop of one axis (default {DEFAULT_MAX_CROP})")
    p.add_argument("--near-frac", type=float, default=DEFAULT_NEAR_FRAC, help=f"headroom advisory band (default {DEFAULT_NEAR_FRAC})")
    p.add_argument("--top", type=int, default=0, help="show only the first N findings in the report (0 = all)")
    p.add_argument("--strict", action="store_true", help="advisories move the exit code too")
    p.add_argument("--json", action="store_true", help="print the JSON payload instead of Markdown")
    p.add_argument("--json-out", metavar="FILE", help="also write the JSON payload to FILE")
    p.add_argument("--out", metavar="FILE", help="also write the Markdown report to FILE")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.budget_bytes < 1:
        print("input law: --budget-bytes must be >= 1", file=sys.stderr)
        return 2
    if not 0.0 <= args.max_crop < 1.0:
        print("input law: --max-crop must be in [0, 1)", file=sys.stderr)
        return 2
    if not 0.0 <= args.near_frac < 1.0:
        print("input law: --near-frac must be in [0, 1)", file=sys.stderr)
        return 2
    if args.top < 0:
        print("input law: --top must be >= 0", file=sys.stderr)
        return 2

    try:
        records = parse_records(args.jsonl)
    except InputLaw as exc:
        print(f"input law: {exc}", file=sys.stderr)
        return 2
    except Boundary as exc:
        print(f"boundary: {exc}", file=sys.stderr)
        return 3

    payload = build_payload(records, args)
    if args.top:
        payload["findings"] = payload["findings"][: args.top]

    blob = json.dumps(payload, sort_keys=True, indent=2) + "\n"
    md = render_markdown(payload)
    if args.json_out:
        Path(args.json_out).write_text(blob, encoding="utf-8")
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
    sys.stdout.write(blob if args.json else md)

    t = payload["totals"]
    if t["errors"]:
        return 1
    if args.strict and t["advisories"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
