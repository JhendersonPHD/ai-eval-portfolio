#!/usr/bin/env python3
"""poster_thumbnail_parity_cli.py — VideoObject thumbnailUrl PARITY auditor (W523).

Wave 523 (mm4_ci_portfolio, PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md:
"synthetic showcase posters" for the 90s intro + 30s explainers). Schema
``l3-portfolio/poster-thumbnail-parity/v1``. Pure stdlib, read-only, OFFLINE
(no network, no clock, no mtime, no RNG, no image decoder), byte-deterministic
(findings sorted by (law, origin, detail); JSON via ``json.dumps(sort_keys=True)``).

QUESTION IT ANSWERS
  Every showcase/hero/explainer video ships THREE thumbnail claims that must
  agree: (1) the ``VideoObject.thumbnailUrl`` inside JSON-LD on each page,
  (2) the synthetic poster declaration in the poster spec JSONL (width,
  height, format, file), and (3) the real bytes of the poster file on disk.
  Agents author (1) and (2) by hand; only (3) is ground truth. Google's
  video documentation makes each agreement a hard requirement:

  - "Video thumbnail specifications" (developers.google.com/search/docs/
    appearance/video): supported formats BMP, GIF, JPEG, PNG, WebP, SVG,
    AVIF; minimum 60x30 pixels; the thumbnail must be "consistently
    available at a stable URL" (i.e. the file must exist where it claims).
  - "make sure you're using the same thumbnail URL per video across all
    metadata" — JSON-LD thumbnailUrl, the ``<video>`` element's ``poster``
    attribute, and the page's og:image must resolve to the SAME file for
    one video, or Google picks a different frame and the rich result drifts.
  - "Make sure to provide unique information in the thumbnailUrl, name, and
    description properties for each video on your site" — two distinct
    videos sharing one thumbnailUrl is an eligibility violation.

  A dimension lie in (2) matters because every downstream crop budget
  (W352 envelope, W512 aspect parity, W520 ratio gate) reads the DECLARED
  dims; when declared != intrinsic, those gates grade a fiction.

WHY THIS AXIS — incumbency census (docstrings read 2026-12-29):
  scripts/poster_aspect_parity_cli.py (W512) grades manifest-vs-manifest
    16:9 targets; never opens HTML, never reads JSON-LD.
  scripts/showcase_poster_envelope_cli.py (W352) grades declared dims vs
    envelope rules; never joins to thumbnailUrl strings or page metadata.
  scripts/video_poster_dims_cli.py reads ``<video poster>`` intrinsic dims
    vs DECLARED ratio attrs; never touches JSON-LD or the poster spec.
  scripts/check_videoobject_jsonld.py (V7) only checks thumbnailUrl is an
    absolute http(s) URL; never resolves it, never compares sources.
  scripts/explainer_poster_ratio_cli.py (W520) case-card layout ratio.
  None of them (a) resolves a thumbnailUrl to a file on disk, (b) compares
  declared vs intrinsic poster dims, (c) cross-checks JSON-LD vs
  ``<video poster>`` vs og:image per page, or (d) enforces cross-video
  thumbnail uniqueness. That join is W523.

LAWS (findings -> exit 1):
  Q1 thumbnail_file_missing   local thumbnail target absent on disk
  Q2 declared_dims_mismatch   poster spec width/height != file intrinsic
  Q3 unsupported_format       extension outside Google's supported set
  Q4 below_minimum_dims       real (or declared fallback) dims under 60x30
  Q5 cross_source_mismatch    JSON-LD thumbnail != <video poster> / og:image
                              for the same video identity on the same page
  Q6 duplicate_thumbnail      two distinct video names share one thumbnailUrl
ADVISORIES (never fail the run):
  A1 off_recommended_aspect   ratio not ~16:9, 4:3 or 1:1 (Google docs
                              example ships 1x1/4x3/16x9 variants)
  A2 node_without_spec        JSON-LD video has no poster-spec entry
  A3 spec_not_referenced      poster-spec file used by no page metadata

EXIT: 0 no findings · 1 findings · 2 bad input (missing roots, output path
inside scanned tree, unparseable flags).

Usage:
  python3 scripts/poster_thumbnail_parity_cli.py \
      --page-root site --poster-spec fixtures/showcase-poster-envelope/site-posters.jsonl \
      [--media-root site] [--json] [--md-out X.md] [--json-out X.json] [--quiet]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

TOOL_VERSION = "1.0.0"
SCHEMA = "l3-portfolio/poster-thumbnail-parity/v1"

PROTECTED = (
    Path("/home/jonathon/ZWork"),
    Path("/home/jonathon/Probate"),
)

# developers.google.com/search/docs/appearance/video, "Video thumbnail
# specifications": BMP, GIF, JPEG, PNG, WebP, SVG, AVIF.
SUPPORTED_EXT = {"bmp", "gif", "jpg", "jpeg", "png", "webp", "svg", "avif"}
# same table: "Minimum 60x30 pixels, larger preferred."
MIN_W, MIN_H = 60, 30

LD_RE = re.compile(
    r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>",
    re.IGNORECASE | re.DOTALL,
)
VIDEO_TAG_RE = re.compile(r"<video\b[^>]*>", re.IGNORECASE | re.DOTALL)
ATTR_RE = re.compile(r"""(\w[\w-]*)\s*=\s*["']([^"']*)["']""")
OG_IMAGE_RE = re.compile(
    r"<meta[^>]+property=[\"']og:image[\"'][^>]+content=[\"']([^\"']+)[\"']"
    r"|<meta[^>]+content=[\"']([^\"']+)[\"'][^>]+property=[\"']og:image[\"']",
    re.IGNORECASE,
)

ASPECTS: Tuple[Tuple[str, float], ...] = (
    ("16:9", 16.0 / 9.0),
    ("4:3", 4.0 / 3.0),
    ("1:1", 1.0),
)
ASPECT_TOL = 0.01


def _fmt(v: float) -> str:
    return f"{v:.3f}".rstrip("0").rstrip(".")


def rel_to_base(path: Path, base: Path) -> str:
    try:
        return path.relative_to(base).as_posix()
    except ValueError:
        return path.as_posix()


def identity_from_url(value: str) -> Optional[str]:
    """Basename minus extension and query — the token metadata share."""
    if not value:
        return None
    head = value.split("?", 1)[0].split("#", 1)[0]
    name = head.rsplit("/", 1)[-1]
    if not name or "." not in name:
        return None
    stem = name.rsplit(".", 1)[0].strip().lower()
    return stem or None


def strip_ext(value: str) -> Optional[str]:
    head = value.split("?", 1)[0].split("#", 1)[0]
    name = head.rsplit("/", 1)[-1].lower()
    if "." not in name:
        return None
    return name.rsplit(".", 1)[-1]


def local_path(url: str, page: Optional[Path], media_root: Path) -> Optional[Path]:
    """Resolve a (possibly absolute-URL) thumbnail to a file under media_root."""
    head = url.split("?", 1)[0].split("#", 1)[0]
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", head):
        # absolute site URL -> take path component
        m = re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://[^/]*(/.*)$", head)
        if not m:
            return None
        head = m.group(1)
    if not head:
        return None
    if head.startswith("/"):
        cand = media_root / head.lstrip("/")
        if not cand.exists():
            cand = media_root / "media" / head.lstrip("/").removeprefix("media/")
        return cand if cand.exists() else media_root / head.lstrip("/")
    return (page.parent / head) if page is not None else media_root / head


def probe_dims(path: Path) -> Optional[Tuple[int, int]]:
    """Intrinsic dims from file headers only: PNG IHDR / JPEG SOFn / WebP."""
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if len(data) < 16:
        return None
    if data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
        return (
            int.from_bytes(data[16:20], "big"),
            int.from_bytes(data[20:24], "big"),
        )
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        pos = 12
        while pos + 8 <= len(data):
            tag = data[pos : pos + 4]
            size = int.from_bytes(data[pos + 4 : pos + 8], "little")
            body = pos + 8
            if tag == b"VP8X" and size >= 10:
                w = 1 + int.from_bytes(data[body + 4 : body + 7], "little")
                h = 1 + int.from_bytes(data[body + 7 : body + 10], "little")
                return (w, h)
            if tag == b"VP8 " and size >= 10:
                w = int.from_bytes(data[body + 6 : body + 8], "little") & 0x3FFF
                h = int.from_bytes(data[body + 8 : body + 10], "little") & 0x3FFF
                return (w, h)
            if tag == b"VP8L" and size >= 5:
                bits = int.from_bytes(data[body + 1 : body + 5], "little")
                return (1 + (bits & 0x3FFF), 1 + ((bits >> 14) & 0x3FFF))
            pos = body + size + (size % 2)
        return None
    if data[:2] == b"\xff\xd8":
        pos = 2
        while pos + 9 <= len(data):
            if data[pos] != 0xFF:
                pos += 1
                continue
            marker = data[pos + 1]
            if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
                pos += 2
                continue
            seg = int.from_bytes(data[pos + 2 : pos + 4], "big")
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                return (
                    int.from_bytes(data[pos + 7 : pos + 9], "big"),
                    int.from_bytes(data[pos + 5 : pos + 7], "big"),
                )
            pos += 2 + seg
        return None
    return None


def types_of(node: Dict[str, Any]) -> List[str]:
    raw = node.get("@type")
    if isinstance(raw, str):
        return [raw]
    if isinstance(raw, list):
        return [x for x in raw if isinstance(x, str)]
    return []


def urls_of(value: Any) -> List[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [v for v in value if isinstance(v, str)]
    return []


class PageRec:
    __slots__ = ("path", "nodes", "video_posters", "og_images")

    def __init__(self, path: Path) -> None:
        self.path = path
        self.nodes: List[Dict[str, Any]] = []
        self.video_posters: List[str] = []
        self.og_images: List[str] = []


def collect_nodes(doc: Any, page: PageRec) -> None:
    stack = [doc]
    while stack:
        cur = stack.pop()
        if isinstance(cur, list):
            stack.extend(cur)
            continue
        if not isinstance(cur, dict):
            continue
        if any("videoobject" in t.lower() for t in types_of(cur)):
            rec: Dict[str, Any] = {
                "name": cur.get("name") if isinstance(cur.get("name"), str) else None,
                "thumbnails": urls_of(cur.get("thumbnailUrl")),
                "content": urls_of(cur.get("contentUrl")),
                "embed": urls_of(cur.get("embedUrl")),
            }
            page.nodes.append(rec)
        for val in cur.values():
            if isinstance(val, (dict, list)):
                stack.append(val)


def parse_page(path: Path) -> PageRec:
    rec = PageRec(path)
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return rec
    for block in LD_RE.finditer(raw):
        try:
            doc = json.loads(block.group(1))
        except (json.JSONDecodeError, ValueError):
            continue
        collect_nodes(doc, rec)
    for tag in VIDEO_TAG_RE.finditer(raw):
        attrs = dict(ATTR_RE.findall(tag.group(0)))
        poster = attrs.get("poster")
        if poster:
            rec.video_posters.append(poster)
    for m in OG_IMAGE_RE.finditer(raw):
        rec.og_images.append(m.group(1) or m.group(2))
    return rec


def load_spec(path: Path) -> Tuple[List[Dict[str, Any]], List[str]]:
    entries: List[Dict[str, Any]] = []
    errors: List[str] = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            obj = json.loads(line)
        except (json.JSONDecodeError, ValueError):
            errors.append(f"{path.name}:{lineno} unparseable JSONL line")
            continue
        if isinstance(obj, dict) and obj.get("file"):
            entries.append(obj)
    return entries, errors


def walk_html(root: Path) -> List[Path]:
    return sorted(p for p in root.rglob("*.html") if p.is_file())


def audit(
    page_root: Path, spec_path: Path, media_root: Path
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []

    def emit(law: str, kind: str, origin: str, detail: str) -> None:
        row = {"law": law, "kind": kind, "origin": origin, "detail": detail}
        (findings if kind == "finding" else advisories).append(row)

    pages = [parse_page(p) for p in walk_html(page_root)]
    spec_entries, spec_errors = load_spec(spec_path)
    for err in spec_errors:
        emit("Q0 spec_unparseable", "finding", err.split(":", 1)[0], err)

    spec_by_stem: Dict[str, Dict[str, Any]] = {}
    for ent in spec_entries:
        stem = identity_from_url(str(ent["file"]))
        if stem:
            spec_by_stem[stem] = ent

    def canon(url: str, page: Optional[Path]) -> Optional[str]:
        # Q5 asks whether two metadata sources name the SAME file, so compare
        # normalised targets. A case-study page writes its poster relatively
        # (``../media/videos/x.webp`` from ``site/case-studies/``) while JSON-LD
        # writes the absolute site URL; both resolve to one file, yet the
        # un-normalised strings differed and every case-study page read as a
        # false Q5 (measured 2026-12-29, W531). ``resolve()`` collapses ``..``
        # and follows symlinks; it is non-strict, so a missing file still
        # normalises and Q1 keeps owning existence.
        t = local_path(url, page, media_root)
        if t is None:
            return None
        return rel_to_base(t.resolve(), media_root.resolve())

    used_spec_stems: set = set()
    thumb_to_vids: Dict[str, set] = {}

    for page in pages:
        origin = rel_to_base(page.path, page_root)
        # Q6: one thumbnailUrl may not serve two DISTINCT videos (docs:
        # "unique information in the thumbnailUrl ... for each video")
        for node in page.nodes:
            vid = None
            for cu in node["content"] + node["embed"]:
                vid = identity_from_url(cu)
                if vid:
                    break
            if vid is None and node.get("name"):
                vid = node["name"].strip().lower()
            for url in node["thumbnails"]:
                if vid:
                    thumb_to_vids.setdefault(url, set()).add(vid)
        # Q1/Q3/Q4 + Q5 per node
        ld_all = {u for n in page.nodes for u in n["thumbnails"]}
        page_idents: Dict[str, str] = {}
        for url in ld_all:
            stem = identity_from_url(url)
            if stem:
                page_idents[stem] = url
        vp_idents: Dict[str, str] = {}
        for poster in page.video_posters:
            stem = identity_from_url(poster)
            if stem:
                vp_idents[stem] = poster
        for node in page.nodes:
            for url in node["thumbnails"]:
                stem = identity_from_url(url)
                if stem is None:
                    continue
                used_spec_stems.add(stem)
                ext = strip_ext(url)
                if ext is not None and ext not in SUPPORTED_EXT:
                    emit(
                        "Q3 unsupported_format",
                        "finding",
                        origin,
                        f"thumbnailUrl '{url}' ext '{ext}' outside supported "
                        f"{sorted(SUPPORTED_EXT)}",
                    )
                target = local_path(url, page.path, media_root)
                real_dims: Optional[Tuple[int, int]] = None
                if target is not None and not target.exists():
                    emit(
                        "Q1 thumbnail_file_missing",
                        "finding",
                        origin,
                        f"thumbnailUrl '{url}' resolves to "
                        f"'{rel_to_base(target, page_root)}' which is not on disk",
                    )
                    target = None
                if target is not None and target.exists():
                    real_dims = probe_dims(target)
                ent = spec_by_stem.get(stem)
                if ent is not None:
                    dw, dh = ent.get("width"), ent.get("height")
                    if (
                        isinstance(dw, int)
                        and isinstance(dh, int)
                        and real_dims is not None
                        and (dw, dh) != real_dims
                    ):
                        emit(
                            "Q2 declared_dims_mismatch",
                            "finding",
                            origin,
                            f"poster spec declares {dw}x{dh} for '{stem}' but "
                            f"file header says {real_dims[0]}x{real_dims[1]}",
                        )
                    dims = real_dims or (
                        (dw, dh)
                        if isinstance(dw, int) and isinstance(dh, int)
                        else None
                    )
                else:
                    dims = real_dims
                    emit(
                        "A2 node_without_spec",
                        "advisory",
                        origin,
                        f"video '{node.get('name') or stem}' thumbnail "
                        f"'{stem}' has no poster-spec entry",
                    )
                if dims is not None:
                    w, h = dims
                    if w < MIN_W or h < MIN_H:
                        emit(
                            "Q4 below_minimum_dims",
                            "finding",
                            origin,
                            f"thumbnail '{stem}' is {w}x{h}, under the "
                            f"{MIN_W}x{MIN_H} minimum",
                        )
                    if h > 0:
                        ratio = w / h
                        if not any(
                            abs(ratio - a) <= max(ASPECT_TOL, a * ASPECT_TOL)
                            for _, a in ASPECTS
                        ):
                            emit(
                                "A1 off_recommended_aspect",
                                "advisory",
                                origin,
                                f"thumbnail '{stem}' ratio {_fmt(ratio)} is "
                                "not ~16:9 / 4:3 / 1:1",
                            )
                # Q5: same stem, different canonical target across sources
                vp = vp_idents.get(stem)
                if vp is not None and canon(vp, page.path) != canon(url, page.path):
                    emit(
                        "Q5 cross_source_mismatch",
                        "finding",
                        origin,
                        f"video '{stem}': JSON-LD thumbnail '{url}' resolves "
                        f"differently from <video poster> '{vp}'",
                    )
        og_idents: Dict[str, str] = {}
        for og in page.og_images:
            stem = identity_from_url(og)
            if stem:
                og_idents[stem] = og
        for stem, url in sorted(page_idents.items()):
            og = og_idents.get(stem)
            if og is not None and canon(og, page.path) != canon(url, page.path):
                emit(
                    "Q5 cross_source_mismatch",
                    "finding",
                    origin,
                    f"video '{stem}': JSON-LD thumbnail '{url}' resolves "
                    f"differently from og:image '{og}'",
                )

    for url, vids in sorted(thumb_to_vids.items()):
        if len(vids) > 1:
            owners = "; ".join(sorted(vids))
            emit(
                "Q6 duplicate_thumbnail",
                "finding",
                "cross-page",
                f"thumbnailUrl '{url}' is used by {len(vids)} distinct "
                f"videos: {owners}",
            )
    for stem, ent in sorted(spec_by_stem.items()):
        if stem not in used_spec_stems:
            emit(
                "A3 spec_not_referenced",
                "advisory",
                "poster-spec",
                f"poster '{stem}' declared in spec but referenced by no "
                "JSON-LD thumbnailUrl on any scanned page",
            )

    order = {
        "Q0 spec_unparseable": 0,
        "Q1 thumbnail_file_missing": 1,
        "Q2 declared_dims_mismatch": 2,
        "Q3 unsupported_format": 3,
        "Q4 below_minimum_dims": 4,
        "Q5 cross_source_mismatch": 5,
        "Q6 duplicate_thumbnail": 6,
    }
    findings.sort(key=lambda r: (order.get(r["law"], 9), r["origin"], r["detail"]))
    advisories.sort(key=lambda r: (r["law"], r["origin"], r["detail"]))
    stats = {
        "pages_scanned": len(pages),
        "video_nodes": sum(len(p.nodes) for p in pages),
        "spec_entries": len(spec_entries),
        "thumbnail_stems_referenced": len(used_spec_stems),
    }
    return findings, advisories, stats


def build_payload(
    page_root: Path, spec_path: Path, media_root: Path, repo_root: Path
) -> Dict[str, Any]:
    findings, advisories, stats = audit(page_root, spec_path, media_root)
    return {
        "schema": SCHEMA,
        "tool_version": TOOL_VERSION,
        "inputs": {
            "page_root": rel_to_base(page_root, repo_root),
            "poster_spec": rel_to_base(spec_path, repo_root),
            "media_root": rel_to_base(media_root, repo_root),
        },
        "stats": stats,
        "counts": {
            "findings": len(findings),
            "advisories": len(advisories),
            "by_law": _by_law(findings),
        },
        "findings": findings,
        "advisories": advisories,
        "exit_code": 1 if findings else 0,
    }


def _by_law(rows: List[Dict[str, Any]]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for row in rows:
        out[row["law"]] = out.get(row["law"], 0) + 1
    return out


def render_md(payload: Dict[str, Any]) -> str:
    lines = [
        f"# Poster/Thumbnail Parity — {payload['schema']}",
        "",
        f"- page root: `{payload['inputs']['page_root']}`",
        f"- poster spec: `{payload['inputs']['poster_spec']}`",
        f"- media root: `{payload['inputs']['media_root']}`",
        f"- pages: {payload['stats']['pages_scanned']} · VideoObject nodes: "
        f"{payload['stats']['video_nodes']} · spec entries: "
        f"{payload['stats']['spec_entries']} (referenced "
        f"{payload['stats']['thumbnail_stems_referenced']})",
        f"- findings: {payload['counts']['findings']} · advisories: "
        f"{payload['counts']['advisories']} · exit: {payload['exit_code']}",
        "",
    ]
    if payload["counts"]["by_law"]:
        lines.append("| law | count |")
        lines.append("|---|---|")
        for law, n in sorted(payload["counts"]["by_law"].items()):
            lines.append(f"| {law} | {n} |")
        lines.append("")
    for row in payload["findings"]:
        lines.append(f"- **{row['law']}** [{row['origin']}] {row['detail']}")
    if payload["advisories"]:
        lines.append("")
        lines.append("Advisories:")
        for row in payload["advisories"]:
            lines.append(f"- {row['law']} [{row['origin']}] {row['detail']}")
    lines.append("")
    return "\n".join(lines)


def _input_error(msg: str) -> int:
    print(f"poster_thumbnail_parity_cli: INPUT ERROR: {msg}", file=sys.stderr)
    return 2


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--page-root", default="site")
    ap.add_argument(
        "--poster-spec",
        default="fixtures/showcase-poster-envelope/site-posters.jsonl",
    )
    ap.add_argument("--media-root", default=None)
    ap.add_argument("--json", action="store_true", dest="as_json")
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    repo_root = Path(__file__).resolve().parent.parent
    page_root = (Path.cwd() / args.page_root).resolve()
    spec_path = (Path.cwd() / args.poster_spec).resolve()
    media_root = (
        (Path.cwd() / args.media_root).resolve()
        if args.media_root
        else page_root
    )
    for label, p in (
        ("page-root", page_root),
        ("poster-spec", spec_path),
        ("media-root", media_root),
    ):
        if not p.exists():
            return _input_error(f"--{label} '{p}' does not exist")
        if any(p == pr or pr in p.parents for pr in PROTECTED):
            return _input_error(f"--{label} '{p}' is inside a protected tree")
    if not page_root.is_dir() or not media_root.is_dir():
        return _input_error("page-root and media-root must be directories")
    if not spec_path.is_file():
        return _input_error("poster-spec must be a file")

    payload = build_payload(page_root, spec_path, media_root, repo_root)

    for out_arg, body in (
        (args.md_out, lambda: render_md(payload)),
        (args.json_out, lambda: json.dumps(payload, sort_keys=True, indent=2) + "\n"),
    ):
        if out_arg:
            out = (Path.cwd() / out_arg).resolve()
            if page_root in out.parents or page_root == out:
                return _input_error(
                    f"output '{out_arg}' is inside the scanned page-root"
                )
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(body(), encoding="utf-8")
    if not args.quiet:
        print(
            render_md(payload) if not args.as_json
            else json.dumps(payload, sort_keys=True, indent=2)
        )
    return int(payload["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
