#!/usr/bin/env python3
"""check_og_image_dimensions.py — declared og:image dims vs asset HEADER truth, over METADATA FIXTURES.

Wave 363 (mm4_ci_portfolio, 2026-12-26). Pure stdlib, read-only, offline,
deterministic, zero clock. Never writes to any fixture; reports to stdout /
``--md-out`` / ``--json-out`` only.

WHY THIS EXISTS (the incumbency carve-out, grep- and read-proven 2026-12-26)
---------------------------------------------------------------------------
Four incumbents already police og:image dimensions, and ALL of them sweep
PRODUCTION HTML under site/:

  * scripts/check_og_image_dims.py (W405)       G1-G9 actual pixels vs FB
        floors/ceilings per page tag.
  * scripts/open_graph_image_dims_cli.py        H1-H4 actual pixels vs the
        1200x630 guideline page-census.
  * scripts/social_card_declaration_integrity_cli.py (W326) E1 declared
        og:image:width/height hint vs actual pixels — over site/ pages only.
  * scripts/og_image_dimension_report_cli.py (W185) inventory JOIN report,
        no verdicts.

NONE of them reads the lane's METADATA FIXTURES: the JSON manifests that
GENERATE or CONTRACT-TEST the cards (site/media/hooks/hooks.json ships
width/height/poster per hook and feeds the card builders; fixtures/og_parity/
ships HTML pages whose og:image tags the parity suites consume). When a
fixture declares 1280x720 for a poster that is actually 832x480, every site
checker passes (they never open the fixture) and the drift ships the moment a
builder trusts the fixture. This CLI is the fixture-side gate: declared width
and height must EQUAL the file-header-decoded dimensions of the asset the
fixture names. The header probes themselves are DELEGATED to
scripts/check_og_image_dims.py via importlib (the W405-reuse precedent set by
open_graph_image_dims_cli.py and video_poster_dims_cli.py) — one probe
implementation, zero divergence.

Grounding for the hint tags (already fleet-cited, logged so it is not
re-searched): ogp.me makes og:image:width/height OPTIONAL hints whose whole
purpose is letting a crawler lay out the card before fetching the image, so a
wrong hint reserves space for the wrong box (opengraph.to/articles/
missing-image-dimensions, cited by W326); FB card convention 1200x630 /
1.91:1 (developers.facebook.com/documentation/sharing/webmasters/images/).
Pixels-vs-guideline is NOT re-judged here — that is W405/H-cli ownership.
This module judges exactly one thing: DECLARATION TRUTH over fixtures.

Inputs (repeatable ``--fixture``; also auto-globbed under ``--root``)
--------------------------------------------------------------------
  *.html  page fixtures: ``<meta property="og:image" content="...">`` plus
          optional ``og:image:width`` / ``og:image:height``. Property match
          is case-insensitive and accepts ``name=`` aliases; comments are
          dropped by HTMLParser; ``og:image:secure_url``/``:type``/``:alt``
          are NOT og:image. Hint tags before the first og:image are orphan
          hints (W326 E2 owns that defect) — counted in census, not judged.
          Multiple og:image tags pair positionally: each hint binds to the
          LAST og:image seen before it; duplicate hints: first wins, dupes
          counted.
  *.json  manifest fixtures: a top-level LIST of records (hooks.json shape),
          or a DICT whose values are dicts, or a dict carrying one of
          'hooks'/'entries'/'images'/'records'/'assets' -> list. Per record
          the asset key is the first present of poster/og_image/image/file/
          path (also 'og:image'); declared dims are the first present of
          width/'og:image:width'/og_image_width/image_width/declared_width
          (height analog). A record with no asset key is counted, not judged.

Asset resolution (shared law, fail-closed)
------------------------------------------
URL/path -> strip scheme+host for absolute http(s), drop query+fragment,
percent-decode; candidates tried in order: [fixture's own directory] +
``--asset-root`` bases, joined to the URL path (leading '/' removed); the
FIRST existing regular file wins. A '..' segment escaping every base, or no
hit at all, is F1 (never a silent skip).

Laws (finding kinds)
--------------------
  F1 asset_unresolved      declared asset names no file under any base.
  F2 dims_undecodable      asset resolves; no header probe decodes it.
  F3 hint_incomplete       width XOR height declared (the pair is all or
                           nothing for crawlers).
  F4 width_mismatch        declared width != header width.
  F5 height_mismatch       declared height != header height.
  F6 hint_invalid          declared dim present but not a positive integer
                           (bool, float, non-numeric, zero, negative). A
                           numeric STRING is accepted (Google ships numeric
                           fields in string form; W362 false-positive lesson).
Advisory (rc-neutral unless --strict-advisories):
  A1 hint_absent           asset decodable, NEITHER dim declared — the
                           crawler must fetch to lay out. Presence itself is
                           incumbent-owned (W249 B1 / W365 I2); this is the
                           fixture-side census.

Exit codes: 0 clean | 1 findings (advisories only with --strict-advisories) |
2 InputLaw (--root missing/not a dir, zero fixtures after selection, fixture
path not a file, unknown fixture extension, unparsable JSON manifest, probe
module missing, negative --max-... none). Deterministic: fixtures in argument
order (globbed roots sorted by path), records in document order; byte-identical
output across reruns.

Report schema id: l3-portfolio/og-image-dimension-check/v1
"""

from __future__ import annotations

import argparse
import html
import importlib.util
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/og-image-dimension-check/v1"

REPO_ROOT = Path(__file__).resolve().parent.parent
PROBE_PATH = REPO_ROOT / "scripts" / "check_og_image_dims.py"

ASSET_KEYS = ("poster", "og:image", "og_image", "image", "file", "path")
W_KEYS = ("width", "og:image:width", "og_image_width", "image_width", "declared_width")
H_KEYS = ("height", "og:image:height", "og_image_height", "image_height", "declared_height")
LIST_KEYS = ("hooks", "entries", "images", "records", "assets")

FINDING_KINDS = (
    "asset_unresolved",
    "dims_undecodable",
    "hint_incomplete",
    "width_mismatch",
    "height_mismatch",
    "hint_invalid",
)
ADVISORY_KINDS = ("hint_absent",)

_probe_dims_of: Optional[object] = None


class InputLawError(Exception):
    """rc 2: the invocation itself is invalid, no report is written."""


def load_probe() -> callable:
    """Intrinsic dims delegate: importlib-load W405 probes (module-level
    lazy, same precedent as open_graph_image_dims_cli.py)."""
    global _probe_dims_of
    if _probe_dims_of is None:
        if not PROBE_PATH.is_file():
            raise InputLawError(f"probe module missing: {PROBE_PATH}")
        spec = importlib.util.spec_from_file_location("_og_dims_probe_w363", PROBE_PATH)
        if spec is None or spec.loader is None:
            raise InputLawError(f"cannot load probe module: {PROBE_PATH}")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _probe_dims_of = mod.dims_of
    return _probe_dims_of  # type: ignore[return-value]


# ------------------------------------------------------------- resolution

_ABS_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*://[^/]*")


def resolve_asset(raw: str, own_dir: Path, extra_roots: List[Path]) -> Optional[Path]:
    """First existing regular file among [own_dir] + extra_roots joined to the
    cleaned URL path; '..' escapes are refused (fail-closed). None if no hit."""
    url = html.unescape(raw.strip())
    url = _ABS_RE.sub("", url)
    url = url.split("?", 1)[0].split("#", 1)[0]
    from urllib.parse import unquote

    url = unquote(url)
    rel = url.lstrip("/")
    if not rel:
        return None
    for base in [own_dir] + extra_roots:
        candidate = (base / rel).resolve()
        try:
            candidate.relative_to(base.resolve())
        except ValueError:
            continue
        if candidate.is_file():
            return candidate
    return None


def positive_int(value: object) -> Optional[int]:
    """Declared-dim coercion: int>0 kept; numeric string accepted (W362
    lesson); bool/float/non-numeric/zero/negative -> None (F6)."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    if isinstance(value, str):
        s = value.strip()
        if re.fullmatch(r"\+?\d+", s):
            n = int(s)
            return n if n > 0 else None
        return None
    return None


def dim_presence(record: Dict[str, object], keys: Tuple[str, ...]) -> Tuple[bool, object]:
    """(declared?, raw value) using the key-precedence list."""
    for k in keys:
        if k in record:
            return True, record[k]
    return False, None


# ------------------------------------------------------------ html parser

class _OgImageCollector(HTMLParser):
    """Collect og:image occurrences plus their width/height hints in document
    order. property= preferred, name= alias accepted (check_og_image_dims.py
    law); values may legitimately be None (attribute-less tag)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.images: List[Dict[str, object]] = []      # {url, width?, height?, dup_w, dup_h}
        self.orphan_hints = 0

    def handle_starttag(self, tag: str, attrs: List) -> None:  # noqa: ANN401
        if tag != "meta":
            return
        merged: Dict[str, Optional[str]] = {}
        for name, value in attrs:
            if name not in merged:
                merged[name] = value
        prop = (merged.get("property") or merged.get("name") or "").strip().lower()
        content = merged.get("content")
        if prop == "og:image":
            self.images.append(
                {"url": (content or "").strip(), "dup_w": 0, "dup_h": 0}
            )
            return
        if prop in ("og:image:width", "og:image:height") and self.images:
            key = "width" if prop.endswith("width") else "height"
            last = self.images[-1]
            if key in last:
                last["dup_w" if key == "width" else "dup_h"] = 1
            else:
                last[key] = content
        elif prop in ("og:image:width", "og:image:height"):
            self.orphan_hints += 1


def parse_html_fixture(path: Path) -> Tuple[List[Dict[str, object]], Dict[str, int]]:
    text = path.read_text(encoding="utf-8", errors="replace")
    collector = _OgImageCollector()
    collector.feed(text)
    census = {
        "records": len(collector.images),
        "skipped_no_asset": sum(1 for im in collector.images if not im["url"]),
        "orphan_hints": collector.orphan_hints,
        "duplicate_hints": sum(int(im["dup_w"]) + int(im["dup_h"]) for im in collector.images),
    }
    records: List[Dict[str, object]] = []
    for idx, im in enumerate(collector.images, 1):
        if not im["url"]:
            continue
        rec: Dict[str, object] = {
            "fixture": str(path),
            "kind": "html",
            "subject": f"{path.name}#{idx}",
            "asset_url": im["url"],
            "declared_width_raw": im.get("width", "__ABSENT__"),
            "declared_height_raw": im.get("height", "__ABSENT__"),
            "_width_declared": "width" in im,
            "_height_declared": "height" in im,
        }
        records.append(rec)
    return records, census


# ---------------------------------------------------------- json manifests

def _iter_manifest_records(doc: object, src: Path) -> List[Tuple[str, Dict[str, object]]]:
    if isinstance(doc, list):
        return [
            (f"[{i}]", r) for i, r in enumerate(doc) if isinstance(r, dict)
        ]
    if isinstance(doc, dict):
        for lk in LIST_KEYS:
            val = doc.get(lk)
            if isinstance(val, list):
                return [
                    (f"{lk}[{i}]", r) for i, r in enumerate(val) if isinstance(r, dict)
                ]
        out: List[Tuple[str, Dict[str, object]]] = []
        for key, val in doc.items():
            if isinstance(val, dict):
                out.append((key, val))
        return out
    raise InputLawError(f"manifest root is neither list nor dict: {src}")


def parse_json_fixture(path: Path) -> Tuple[List[Dict[str, object]], Dict[str, int]]:
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise InputLawError(f"unparsable JSON manifest {path}: {exc}") from exc
    pairs = _iter_manifest_records(doc, path)
    records: List[Dict[str, object]] = []
    skipped_no_asset = 0
    for label, rec in pairs:
        asset_key, asset_val = (None, None)
        for k in ASSET_KEYS:
            if isinstance(rec.get(k), str) and rec.get(k).strip():
                asset_key, asset_val = k, rec[k]
                break
        if asset_val is None:
            skipped_no_asset += 1
            continue
        w_present, w_raw = dim_presence(rec, W_KEYS)
        h_present, h_raw = dim_presence(rec, H_KEYS)
        subject = str(rec.get("slug") or rec.get("id") or rec.get("title") or label)
        records.append(
            {
                "fixture": str(path),
                "kind": "manifest",
                "subject": subject,
                "asset_key": asset_key,
                "asset_url": str(asset_val),
                "declared_width_raw": w_raw if w_present else "__ABSENT__",
                "declared_height_raw": h_raw if h_present else "__ABSENT__",
                "_width_declared": w_present,
                "_height_declared": h_present,
            }
        )
    census = {
        "records": len(pairs),
        "skipped_no_asset": skipped_no_asset,
        "orphan_hints": 0,
        "duplicate_hints": 0,
    }
    return records, census


# ------------------------------------------------------------- evaluation

def evaluate_record(rec: Dict[str, object], extra_roots: List[Path]) -> Dict[str, object]:
    dims_of = load_probe()
    fixture_dir = Path(str(rec["fixture"])).parent
    findings: List[str] = []
    advisories: List[str] = []
    detail: List[str] = []

    resolved = resolve_asset(str(rec["asset_url"]), fixture_dir, extra_roots)
    actual: Optional[Tuple[int, int]] = None
    if resolved is None:
        findings.append("asset_unresolved")
        detail.append(f"no file for '{rec['asset_url']}' under {[str(fixture_dir)] + [str(b) for b in extra_roots]}")
    else:
        actual = dims_of(resolved)  # type: ignore[operator]
        if actual is None:
            findings.append("dims_undecodable")
            detail.append(f"header probes decode nothing for {resolved.name}")

    w_present = bool(rec["_width_declared"])
    h_present = bool(rec["_height_declared"])
    declared_w: Optional[int] = None
    declared_h: Optional[int] = None
    if w_present and not h_present:
        findings.append("hint_incomplete")
        detail.append("og:image:width declared without height")
    elif h_present and not w_present:
        findings.append("hint_incomplete")
        detail.append("og:image:height declared without width")

    if w_present:
        declared_w = positive_int(rec["declared_width_raw"])
        if declared_w is None:
            findings.append("hint_invalid")
            detail.append(f"width not a positive integer: {rec['declared_width_raw']!r}")
    if h_present:
        declared_h = positive_int(rec["declared_height_raw"])
        if declared_h is None:
            findings.append("hint_invalid")
            detail.append(f"height not a positive integer: {rec['declared_height_raw']!r}")

    if actual is not None:
        if declared_w is not None and declared_w != actual[0]:
            findings.append("width_mismatch")
            detail.append(f"declared {declared_w} vs header {actual[0]}")
        if declared_h is not None and declared_h != actual[1]:
            findings.append("height_mismatch")
            detail.append(f"declared {declared_h} vs header {actual[1]}")
    if (
        resolved is not None
        and actual is not None
        and not w_present
        and not h_present
    ):
        advisories.append("hint_absent")
        detail.append("asset decodable; no dimensions declared")

    return {
        "fixture": rec["fixture"],
        "kind": rec["kind"],
        "subject": rec["subject"],
        "asset_url": rec["asset_url"],
        "resolved": str(resolved) if resolved else None,
        "declared_width": declared_w,
        "declared_height": declared_h,
        "declared_width_raw": None if rec["declared_width_raw"] == "__ABSENT__" else rec["declared_width_raw"],
        "declared_height_raw": None if rec["declared_height_raw"] == "__ABSENT__" else rec["declared_height_raw"],
        "actual_width": actual[0] if actual else None,
        "actual_height": actual[1] if actual else None,
        "findings": sorted(set(findings)),
        "advisories": sorted(set(advisories)),
        "detail": "; ".join(detail),
    }


def check_fixtures(fixture_paths: List[Path], extra_roots: List[Path]) -> Dict[str, object]:
    all_records: List[Dict[str, object]] = []
    census: Dict[str, int] = {
        "fixtures": len(fixture_paths),
        "records": 0,
        "skipped_no_asset": 0,
        "orphan_hints": 0,
        "duplicate_hints": 0,
    }
    for fp in fixture_paths:
        if fp.suffix.lower() == ".html" or fp.suffix.lower() == ".htm":
            records, c = parse_html_fixture(fp)
        else:
            records, c = parse_json_fixture(fp)
        census["records"] += c["records"]
        census["skipped_no_asset"] += c["skipped_no_asset"]
        census["orphan_hints"] += c["orphan_hints"]
        census["duplicate_hints"] += c["duplicate_hints"]
        all_records.extend(records)
    evaluated = [evaluate_record(r, extra_roots) for r in all_records]
    finding_rows = [r for r in evaluated if r["findings"]]
    counts: Dict[str, int] = {}
    for r in evaluated:
        for k in r["findings"]:  # type: ignore[union-attr]
            counts[k] = counts.get(k, 0) + 1
    return {
        "schema": SCHEMA,
        "census": census,
        "findings_total": sum(len(r["findings"]) for r in evaluated),  # type: ignore
        "findings_by_kind": dict(sorted(counts.items())),
        "advisories_total": sum(len(r["advisories"]) for r in evaluated),  # type: ignore
        "clean": not finding_rows,
        "records": evaluated,
    }


# --------------------------------------------------------------- reporting

def render_md(report: Dict[str, object]) -> str:
    census = report["census"]
    lines = [
        "# OG image dimension check — declared hints vs asset headers",
        "",
        f"Schema: `{report['schema']}` (wave 363, fixtures-side gate; site-side",
        "verdicts remain W405 `check_og_image_dims.py` / W326",
        "`social_card_declaration_integrity_cli.py` ownership).",
        "",
        f"- fixtures parsed: **{census['fixtures']}**",
        f"- metadata records: **{census['records']}** "
        f"(skipped, no asset key: {census['skipped_no_asset']}; "
        f"orphan hints: {census['orphan_hints']}; duplicate hints: {census['duplicate_hints']})",
        f"- findings: **{report['findings_total']}** | advisories: **{report['advisories_total']}**",
        f"- verdict: **{'CLEAN' if report['clean'] else 'FINDINGS'}**",
        "",
    ]
    by_kind = report["findings_by_kind"]
    if by_kind:
        lines += ["## Findings by kind", ""]
        lines += [f"- `{k}` x {v}" for k, v in by_kind.items()]  # type: ignore[union-attr]
        lines.append("")
    rows = [r for r in report["records"] if r["findings"]]  # type: ignore[index]
    if rows:
        lines += [
            "## Findings",
            "",
            "| fixture | subject | asset | declared WxH | header WxH | kinds |",
            "|---|---|---|---|---|---|",
        ]
        for r in rows:
            dw = "—" if r["declared_width_raw"] is None else r["declared_width_raw"]
            dh = "—" if r["declared_height_raw"] is None else r["declared_height_raw"]
            actual = (
                f"{r['actual_width']}x{r['actual_height']}"
                if r["actual_width"] is not None
                else "undecodable"
            )
            asset = Path(str(r["asset_url"])).name
            lines.append(
                f"| {Path(str(r['fixture'])).name} | {r['subject']} | {asset} "
                f"| {dw}x{dh} | {actual} | {', '.join(r['findings'])} |"
            )
        lines.append("")
    adv = [r for r in report["records"] if not r["findings"] and r["advisories"]]  # type: ignore[index]
    if adv:
        lines += ["## Advisories (rc-neutral unless --strict-advisories)", ""]
        for r in adv:
            lines.append(
                f"- {Path(str(r['fixture'])).name} {r['subject']}: "
                f"{'/'.join(r['advisories'])} — header says "
                f"{r['actual_width']}x{r['actual_height']}, nothing declared"
            )
        lines.append("")
    ok = [r for r in report["records"] if not r["findings"] and not r["advisories"]]  # type: ignore[index]
    if ok:
        lines += ["## Passing declarations", ""]
        for r in ok:
            lines.append(
                f"- {Path(str(r['fixture'])).name} {r['subject']}: "
                f"{r['declared_width']}x{r['declared_height']} == header"
            )
        lines.append("")
    return "\n".join(lines)


# -------------------------------------------------------------------- CLI

def collect_fixtures(args: argparse.Namespace) -> List[Path]:
    fixtures: List[Path] = [Path(f) for f in args.fixture]
    for root in args.root:
        rp = Path(root)
        if not rp.is_dir():
            raise InputLawError(f"--root is not a directory: {rp}")
        fixtures.extend(
            sorted(p for p in rp.rglob("*") if p.is_file() and p.suffix.lower() in (".html", ".htm", ".json"))
        )
    seen: set[str] = set()
    out: List[Path] = []
    for fp in fixtures:
        key = str(fp.resolve())
        if key in seen:
            continue
        seen.add(key)
        if not fp.is_file():
            raise InputLawError(f"fixture is not a file: {fp}")
        if fp.suffix.lower() not in (".html", ".htm", ".json"):
            raise InputLawError(f"unknown fixture extension: {fp}")
        out.append(fp)
    if not out:
        raise InputLawError("zero fixtures selected (pass --fixture or --root)")
    return out


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="check_og_image_dimensions.py",
        description="Fixture-side og:image dimension truth: declared width/height vs file headers.",
    )
    ap.add_argument("--fixture", action="append", default=[], metavar="PATH",
                    help="HTML or JSON metadata fixture (repeatable)")
    ap.add_argument("--root", action="append", default=[], metavar="DIR",
                    help="directory to glob for .html/.json fixtures (repeatable)")
    ap.add_argument("--asset-root", action="append", default=[], metavar="DIR",
                    help="extra base for resolving absolute asset URLs (repeatable)")
    ap.add_argument("--json-out", metavar="PATH", help="also write the full JSON report here")
    ap.add_argument("--md-out", metavar="PATH", help="write Markdown here instead of stdout")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories also move rc to 1")
    return ap


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        fixtures = collect_fixtures(args)
        extra_roots = [Path(r) for r in args.asset_root]
        for r in extra_roots:
            if not r.is_dir():
                raise InputLawError(f"--asset-root is not a directory: {r}")
        load_probe()  # fail closed before any output
        report = check_fixtures(fixtures, extra_roots)
    except InputLawError as exc:
        print(f"input-law: {exc}", file=sys.stderr)
        return 2

    md = render_md(report)
    if args.md_out:
        Path(args.md_out).write_text(md + "\n", encoding="utf-8")
    else:
        print(md)
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

    if report["findings_total"]:
        return 1
    if args.strict_advisories and report["advisories_total"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
