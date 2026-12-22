#!/usr/bin/env python3
"""screenshot_diff_region_card.py - visual-diff region summary card CLI (JSON -> HTML).

Part of the CUA grounding portfolio (l3-portfolio/ai-eval-portfolio).
Wave 236 (2026-12-22), pure Python stdlib, zero CDN, deterministic.

Reads synthetic screenshot-diff JSON:

    {"diff": {"reference": "...", "candidate": "...",
              "width": 800, "height": 600,
              "threshold": 0.05,
              "regions": [{"id": "r1", "x": 0, "y": 0,
                           "width": 800, "height": 60,
                           "changed_pixels": 4800}]}}

and renders a standalone zero-CDN HTML card: meta block, per-region
table with inline changed-pixel-ratio bars, alert rows highlighted,
footer schema stamp. `--json` prints a machine envelope (same census,
plus html_sha256); `--out` writes the card; `--fail-on-verdict` maps
FAIL to rc 4.

Laws (pinned in tools/test_screenshot_diff_region_card.py):
  1. ratio = changed_pixels / (region_width * region_height), rounded
     to 4 decimal places.
  2. ALERT iff ratio >= threshold (card-level field, default 0.05).
  3. VERDICT = PASS iff alerts == 0, else FAIL.
  4. A region must lie inside the canvas (x >= 0, y >= 0,
     x+width <= canvas width, y+height <= canvas height) and
     changed_pixels <= width*height; else the record is invalid (rc 2,
     never a verdict).
  5. census = {regions, alerts, total_changed_pixels, canvas_pixels,
     max_ratio, max_ratio_region_id, alert_ids}; rows keep input
     order; no timestamps (HTML + envelope are deterministic).
  6. rc: 0 PASS, 3 FAIL, 4 FAIL under --fail-on-verdict, 2 invalid.

Grounded via search_hub 2026-12-22:
  - screenshotrender.com/blog/visual-regression-testing-screenshot-api
  - bugbench.com high-DPI screenshot-diff measurement
  - framesprite.com/guides/sprite-regression-image-diff-thresholds
  - qatribe.in/playwright-visual-regression-testing
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import dataclass

PREFIX = "sdrc:"
SCHEMA = "l3-portfolio/screenshot-diff-region-card/v1"
DEFAULT_TITLE = "CUA screenshot diff region card"
DEFAULT_THRESHOLD = 0.05


class SdrcError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class Region:
    id: str
    x: int
    y: int
    width: int
    height: int
    changed_pixels: int

    @property
    def pixels(self) -> int:
        return self.width * self.height

    @property
    def ratio(self) -> float:
        return round(self.changed_pixels / self.pixels, 4)


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _text_field(rec: dict, key: str, code: str) -> str:
    val = rec.get(key)
    if not isinstance(val, str) or not val.strip():
        raise SdrcError(code, "%s: %s must be a non-empty string" % (rec.get("id", "?"), key))
    return val


def _int_field(rec: dict, key: str, code: str, minimum: int) -> int:
    val = rec.get(key)
    if not _is_int(val) or val < minimum:
        raise SdrcError(code, "%s: %s must be an int >= %d" % (rec.get("id", "?"), key, minimum))
    return val


def validate_diff(obj) -> dict:
    """Validate the diff record; returns the diff dict."""
    if not isinstance(obj, dict):
        raise SdrcError("bad_json", "record must be a JSON object")
    diff = obj.get("diff")
    if not isinstance(diff, dict):
        raise SdrcError("bad_record", "record must have a 'diff' object")
    width = diff.get("width")
    height = diff.get("height")
    if not _is_int(width) or not _is_int(height) or width < 1 or height < 1:
        raise SdrcError("bad_canvas", "canvas width/height must be ints >= 1")
    threshold = diff.get("threshold", DEFAULT_THRESHOLD)
    if not _is_number(threshold) or threshold < 0 or threshold > 1:
        raise SdrcError("bad_threshold", "threshold must be a number in [0, 1]")
    regions = diff.get("regions")
    if not isinstance(regions, list):
        raise SdrcError("bad_regions", "'regions' must be a list")
    if not regions:
        raise SdrcError("empty_regions", "'regions' must be non-empty")
    return diff


def parse_regions(diff: dict) -> list[Region]:
    canvas_w = diff["width"]
    canvas_h = diff["height"]
    seen: set[str] = set()
    out: list[Region] = []
    for raw in diff["regions"]:
        if not isinstance(raw, dict):
            raise SdrcError("bad_regions", "every region must be an object")
        rid = _text_field(raw, "id", "missing_id")
        if rid in seen:
            raise SdrcError("duplicate_id", "duplicate region id %s" % rid)
        seen.add(rid)
        x = _int_field(raw, "x", "bad_x", 0)
        y = _int_field(raw, "y", "bad_y", 0)
        w = _int_field(raw, "width", "bad_width", 1)
        h = _int_field(raw, "height", "bad_height", 1)
        changed = _int_field(raw, "changed_pixels", "bad_changed", 0)
        if x + w > canvas_w or y + h > canvas_h:
            raise SdrcError(
                "out_of_canvas",
                "region %s (%d,%d %dx%d) exceeds canvas %dx%d" % (rid, x, y, w, h, canvas_w, canvas_h),
            )
        if changed > w * h:
            raise SdrcError(
                "bad_changed",
                "region %s: changed_pixels %d exceeds region pixels %d" % (rid, changed, w * h),
            )
        out.append(Region(rid, x, y, w, h, changed))
    return out


def summarize(regions: list[Region], threshold: float) -> dict:
    """Census + alert list (input order). Pure."""
    alerts = [
        {"id": r.id, "ratio": r.ratio} for r in regions if r.ratio >= threshold
    ]
    max_ratio = max(r.ratio for r in regions)
    max_id = next(r.id for r in regions if r.ratio == max_ratio)
    return {
        "regions": len(regions),
        "alerts": len(alerts),
        "total_changed_pixels": sum(r.changed_pixels for r in regions),
        "canvas_pixels": None,  # filled by caller (needs canvas dims)
        "max_ratio": max_ratio,
        "max_ratio_region_id": max_id,
        "alert_ids": [a["id"] for a in alerts],
    }


def _esc(s: str) -> str:
    return (
        s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def render_html(title: str, diff: dict, regions: list[Region], census: dict, verdict: str) -> str:
    threshold = diff.get("threshold", DEFAULT_THRESHOLD)
    vclass = "verdict-pass" if verdict == "PASS" else "verdict-fail"
    L = [
        "<!doctype html>",
        '<html lang="en"><head><meta charset="utf-8">',
        "<title>%s</title>" % _esc(title),
        "<style>body{background:#11131a;color:#c0caf5;"
        "font:14px/1.5 system-ui,sans-serif;margin:2rem}"
        "h1{font-size:1.2rem}.meta{color:#565f89}"
        "table{border-collapse:collapse}"
        "th,td{border:1px solid #2a2f3d;padding:.35rem .6rem;text-align:left}"
        ".bar{background:#1f2330;border:1px solid #2a2f3d;height:10px;"
        "width:120px;display:inline-block}.bar>i{display:block;height:100%;background:#7aa2f7}"
        "tr.alert td{background:#2d1b22}tr.alert .bar>i{background:#f7768e}"
        ".verdict-pass{color:#9ece6a}.verdict-fail{color:#f7768e}"
        "footer{color:#565f89;margin-top:1.5rem;font-size:12px}</style>",
        "</head><body>",
        "<h1>%s</h1>" % _esc(title),
        '<p class="meta">reference %s &middot; candidate %s &middot; canvas %dx%d &middot; threshold %s</p>'
        % (
            _esc(str(diff.get("reference", "?"))),
            _esc(str(diff.get("candidate", "?"))),
            diff["width"], diff["height"], threshold,
        ),
        '<p class="%s">verdict: %s &middot; alerts %d/%d &middot; total changed %d px</p>'
        % (vclass, verdict, census["alerts"], census["regions"], census["total_changed_pixels"]),
        "<table><thead><tr><th>id</th><th>region</th><th>changed px</th>"
        "<th>ratio</th><th>bar</th></tr></thead><tbody>",
    ]
    for r in regions:
        alert = r.ratio >= threshold
        pct = min(100.0, r.ratio * 100)
        L.append(
            '<tr%s><td>%s</td><td>%d,%d %dx%d</td><td>%d</td><td>%.4f</td>'
            '<td><span class="bar"><i style="width:%.1f%%"></i></span></td></tr>'
            % (
                ' class="alert"' if alert else "",
                _esc(r.id), r.x, r.y, r.width, r.height,
                r.changed_pixels, r.ratio, pct,
            )
        )
    L.append("</tbody></table>")
    L.append(
        "<footer>%s &middot; %d regions &middot; %d alerts &middot; "
        "max ratio %.4f (%s)</footer>"
        % (SCHEMA, census["regions"], census["alerts"], census["max_ratio"], census["max_ratio_region_id"])
    )
    L.append("</body></html>")
    return "\n".join(L) + "\n"


def run(text: str, title: str | None = None) -> tuple[dict, str]:
    """Parse + summarize; returns (envelope, html). Raises SdrcError."""
    title = (title or DEFAULT_TITLE).strip() or DEFAULT_TITLE
    try:
        obj = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SdrcError("bad_json", "invalid JSON: %s" % exc) from exc
    diff = validate_diff(obj)
    regions = parse_regions(diff)
    threshold = diff.get("threshold", DEFAULT_THRESHOLD)
    census = summarize(regions, threshold)
    census["canvas_pixels"] = diff["width"] * diff["height"]
    verdict = "PASS" if census["alerts"] == 0 else "FAIL"
    html = render_html(title, diff, regions, census, verdict)
    env = {
        "schema": SCHEMA,
        "title": title,
        "census": census,
        "alerts": [a for a in census["alert_ids"]],
        "verdict": verdict,
        "html_sha256": hashlib.sha256(html.encode("utf-8")).hexdigest(),
    }
    return env, html


def parse_args(argv=None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="Visual-diff region summary card CLI (JSON -> zero-CDN HTML)."
    )
    ap.add_argument("json_path", help="path to the diff JSON record")
    ap.add_argument("--out", help="write the HTML card to this path")
    ap.add_argument("--json", action="store_true", help="print the JSON envelope")
    ap.add_argument("--title", help="card title (default: %s)" % DEFAULT_TITLE)
    ap.add_argument(
        "--fail-on-verdict",
        action="store_true",
        help="exit 4 instead of 3 when the verdict is FAIL",
    )
    return ap.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    try:
        with open(args.json_path, encoding="utf-8") as fh:
            text = fh.read()
        env, html = run(text, title=args.title)
    except FileNotFoundError as exc:
        print("%s not found: %s" % (PREFIX, exc.filename), file=sys.stderr)
        return 2
    except SdrcError as exc:
        print("%s %s: %s" % (PREFIX, exc.code, exc.message), file=sys.stderr)
        return 2
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(html)
    if args.json:
        print(json.dumps(env, indent=2))
    else:
        print("%s wrote %s (sha256 %s) verdict %s" % (PREFIX, args.out, env["html_sha256"][:12], env["verdict"]))
    if env["verdict"] == "FAIL":
        return 4 if args.fail_on_verdict else 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
