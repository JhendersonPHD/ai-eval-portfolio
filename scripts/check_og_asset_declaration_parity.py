#!/usr/bin/env python3
"""check_og_asset_declaration_parity.py — per-ASSET og:image declaration parity.

Wave 204 (mm2_visual_media_qa, 2026-12-26). STRICTLY SFW, read-only, pure
stdlib, deterministic, offline, zero network.

THE UNOWNED AXIS (incumbency grep-verified 2026-12-26)
------------------------------------------------------
Seven incumbents police og:image, every one of them PER-PAGE or PER-INSTANCE:

  * W405 scripts/check_og_image_dims.py            G1-G9 pixels vs FB floors.
  * W?   scripts/open_graph_image_dims_cli.py      H1-H4 pixels vs 1200x630.
  * W249 scripts/check_social_card_image_assets.py A1-A8/B1-B5 asset bytes/
        format/ratio vs twitter:card type (format only as SVG-unsupported).
  * W326 scripts/social_card_declaration_integrity_cli.py E1 per-page hint
        vs reality, E2 dangling hints.
  * W185 scripts/og_image_dimension_report_cli.py  lawless inventory: it
        REPORTS the og:image:type column but judges nothing.
  * W258/W327/W293/W343/W248/W170 presence/parity on the URL string.

Two real axes sit in NOBODY's law set:

  1. DECLARED MIME TRUTH.  ``og:image:type`` is an Open Graph property whose
     value is the image's Internet media type (https://ogp.me/ — og:image:type
     "The MIME type of the image"; MDN media types
     https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/MIME_types).
     Crawlers read it BEFORE fetching to pre-layout the card. The sibling
     axes ARE owned for other surfaces — icons by
     scripts/check_icon_manifest_parity.py I4 (declared ``type`` vs bytes),
     video by scripts/check_video_meta_parity.py og_video_type_mismatch —
     but NOTHING ever compares an og:image:type against the file's actual
     magic bytes. W249 A4 only asks "is it SVG/unknown", never "is the
     declared type true".
  2. SHARED-ASSET HINT DRIFT.  The live site maps 142 og:image instances
     onto 97 distinct assets (W185 run 2026-12-26) — reuse is the norm.
     An asset has ONE truth for pixels and format; per-page checkers can
     each pass (or each fail in different ways) while two pages declare
     DIFFERENT hints/types for the SAME file. No incumbent groups by asset.

This CLI owns exactly those two axes and censuses (never re-judges) the
owners' territory: instance counts, resolved/missing/external, decodable
dims, declared-pair coverage — W163 discipline.

LAWS
----
  E1 ``declared_type_mismatch`` [error]
        A page declares og:image + og:image:type; the asset resolves to a
        local file whose magic bytes decode to a KNOWN image type; the
        normalized declared MIME differs from the sniffed type. (Parameter
        and case stripped: "IMAGE/PNG " == image/png.) Unknown sniff ->
        undecidable, never judged.
  E2 ``shared_asset_hint_conflict`` [error]
        Two or more pages reference the SAME resolved local asset with
        COMPLETE og:image:width+og:image:height pairs that differ (or with
        declared og:image:type values that differ). Anchored once per asset,
        disagreeing pages listed. A wrong-but-agreeing hint is W326 E1's
        case; this law catches pages DISAGREEING with each other.
  A1 ``shared_asset_hint_split`` [advisory]
        An asset referenced by >=2 pages carries a complete declared hint
        pair on SOME but not ALL of them (W249 B1 owns per-page absence;
        the per-asset inconsistency — one crawler pre-layouts, another
        fetches — is nobody's until now). A2 same for og:image:type.
        Advisory: never moves rc unless --strict-advisories.

Exit codes: 0 clean (no errors) · 1 errors, or any finding under
--strict-advisories · 2 usage/IO input law (missing root / zero pages /
probe module absent / negative top) · 3 SFW law violation (fail-closed
BEFORE any output write; shared BANNED_SFW_TOKENS from
check_srcset_width_audit, word-boundary, names reported, text NEVER echoed).

site/page.html is EXCLUDED at walk time (owner directive: never read).

CLI:
    --root PATH        HTML root (default: repo ``site/``)
    --md-out PATH      write Markdown here (default: stdout)
    --json-out PATH    also write the JSON payload
    --strict-advisories  promote A1/A2 to rc-1 findings
    --top N            per-asset table depth (default 40, >=1)
    --quiet            suppress the stdout one-line summary
Importable: sniff_type, norm_mime, harvest, audit, build_asset_groups,
render_json, render_md.
Schema: l3-portfolio/og-image-asset-parity/v1. No clock, no randomness:
byte-deterministic JSON across runs.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from importlib import util as _ilu
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote, urlparse

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from check_srcset_width_audit import BANNED_SFW_TOKENS  # shared gate, no copy

EXCLUDED_NAME = "page.html"  # owner directive: never read
SCHEMA = "l3-portfolio/og-image-asset-parity/v1"


# ---------------------------------------------------------------- probes
def _load_probe():
    """dims_of from the W405 module (importlib reuse, W185 precedent)."""
    sibling = HERE / "check_og_image_dims.py"
    if not sibling.is_file():
        raise FileNotFoundError(f"probe module missing: {sibling}")
    spec = _ilu.spec_from_file_location("_og_asset_parity_probe", sibling)
    if spec is None or spec.loader is None:
        raise FileNotFoundError(f"probe spec unloadable: {sibling}")
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.dims_of


_MAGIC: List[Tuple[bytes, int, str]] = [
    (b"\x89PNG\r\n\x1a\n", 0, "image/png"),
    (b"\xff\xd8\xff", 0, "image/jpeg"),
    (b"GIF87a", 0, "image/gif"),
    (b"GIF89a", 0, "image/gif"),
    (b"BM", 0, "image/bmp"),
    (b"II*\x00", 0, "image/tiff"),
    (b"MM\x00*", 0, "image/tiff"),
]


def sniff_type(path: Path) -> Optional[str]:
    """Magic-byte image type; None when unknown/not an image.

    WebP needs the RIFF+WEBP two-offset check; SVG is text-sniffed on its
    first non-whitespace bytes. Never raises.
    """
    try:
        head = path.read_bytes()[:64]
    except OSError:
        return None
    if head.startswith(b"RIFF") and head[8:12] == b"WEBP":
        return "image/webp"
    for magic, off, mime in _MAGIC:
        if head[off:off + len(magic)] == magic:
            return mime
    stripped = head.lstrip(b" \t\r\n\xef\xbb\xbf")
    if stripped.startswith(b"<svg") or (
        stripped.startswith(b"<?xml") and b"<svg" in head
    ):
        return "image/svg+xml"
    return None


def norm_mime(value: str) -> str:
    """'IMAGE/PNG; charset=x' -> 'image/png' (parameters stripped)."""
    return value.split(";", 1)[0].strip().lower()


# ---------------------------------------------------------------- collect
class _OGCollector(HTMLParser):
    """Exact-property og:* collector; tolerant of unquoted attributes."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.props: List[Tuple[str, str, int]] = []  # (prop, content, line)

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag.lower() != "meta":
            return
        key = None
        val = ""
        for name, v in attrs:
            if name.lower() in ("property", "name") and v is not None:
                key = v.strip().lower()
            elif name.lower() == "content" and v is not None:
                val = v
        if key and key.startswith("og:image"):
            self.props.append((key, val, self.getpos()[0]))


def harvest(html_text: str) -> Dict[str, Any]:
    """{url, type, w, h, url_line} first og:image + companion hints."""
    col = _OGCollector()
    col.feed(html_text)
    out: Dict[str, Any] = {"url": None, "type": None, "w": None, "h": None,
                           "url_line": None}
    for prop, val, line in col.props:
        if prop == "og:image" and out["url"] is None and val.strip():
            out["url"] = val.strip()
            out["url_line"] = line
        elif prop == "og:image:type" and out["type"] is None and val.strip():
            out["type"] = val.strip()
        elif prop == "og:image:width" and out["w"] is None:
            m = re.fullmatch(r"\s*(\d+)\s*", val)
            if m:
                out["w"] = int(m.group(1))
        elif prop == "og:image:height" and out["h"] is None:
            m = re.fullmatch(r"\s*(\d+)\s*", val)
            if m:
                out["h"] = int(m.group(1))
    return out


def resolve_asset(url: str, root: Path) -> Tuple[Optional[Path], bool]:
    """(local Path or None, external_flag). Absolute URLs map under root."""
    if url.startswith("data:"):
        return None, False
    parsed = urlparse(url)
    if parsed.scheme in ("http", "https"):
        rest = unquote(parsed.path).lstrip("/")
    elif parsed.scheme:
        return None, True
    else:
        rest = unquote(parsed.path or url).lstrip("/")
    if not rest:
        return None, parsed.scheme in ("http", "https")
    cand = root / rest
    try:
        cand.resolve().relative_to(root.resolve())
    except (ValueError, OSError):
        return None, True
    if cand.is_file():
        return cand, False
    return None, parsed.scheme in ("http", "https")


def sfw_hit(text: str) -> Optional[str]:
    low = text.lower()
    for tok in BANNED_SFW_TOKENS:
        if re.search(r"(?<![a-z0-9])%s(?![a-z0-9])" % re.escape(tok), low):
            return tok
    return None


# ---------------------------------------------------------------- audit
def audit(root: Path) -> Dict[str, Any]:
    """One pass: harvest every page, group instances by resolved asset."""
    dims_of = _load_probe()
    pages = sorted(
        p for p in root.rglob("*.html")
        if p.is_file() and p.name != EXCLUDED_NAME
    )
    if not pages:
        raise ValueError(f"zero HTML pages under {root}")

    instances = 0
    external = 0
    missing = 0
    with_type_decl = 0
    with_hint_pair = 0
    undecodable_assets = set()
    e1_findings: List[Dict[str, Any]] = []
    groups: Dict[str, Dict[str, Any]] = {}

    for page in pages:
        rel = page.relative_to(root).as_posix()
        try:
            text = page.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        meta = harvest(text)
        url = meta["url"]
        if url is None:
            continue
        instances += 1
        path, is_ext = resolve_asset(url, root)
        if path is None:
            if is_ext:
                external += 1
            else:
                missing += 1
            continue
        key = path.relative_to(root).as_posix()
        g = groups.setdefault(key, {
            "asset": key, "pages": [], "pairs": {}, "types": {},
            "n_no_pair": 0, "n_no_type": 0, "dims": None, "sniff": None,
            "bytes": path.stat().st_size,
        })
        g["pages"].append(rel)
        if meta["w"] and meta["h"]:
            g["pairs"].setdefault((meta["w"], meta["h"]), []).append(rel)
            with_hint_pair += 1
        else:
            g["n_no_pair"] += 1
        if meta["type"]:
            with_type_decl += 1
            declared = norm_mime(meta["type"])
            g["types"].setdefault(declared, []).append(rel)
            if g["sniff"] is None:
                g["sniff"] = sniff_type(path)
            if g["sniff"] and declared != g["sniff"]:
                e1_findings.append({
                    "law": "E1", "kind": "declared_type_mismatch",
                    "asset": key, "anchor": rel,
                    "detail": f"{rel}: og:image:type declares {declared}, "
                              f"asset {key} magic bytes are {g['sniff']}"})
        else:
            g["n_no_type"] += 1
        if g["dims"] is None and key not in undecodable_assets:
            d = dims_of(path)
            if d is None:
                undecodable_assets.add(key)
            else:
                g["dims"] = list(d)

    return {
        "pages": len(pages), "instances": instances, "external": external,
        "missing": missing, "with_type_decl": with_type_decl,
        "with_hint_pair": with_hint_pair, "groups": groups,
        "undecodable": sorted(undecodable_assets), "e1": e1_findings,
    }


def build_asset_groups(groups: Dict[str, Dict[str, Any]]
                       ) -> Tuple[List[Dict[str, Any]], List[str]]:
    """E2/A1/A2 over per-asset groups. Returns (findings, reused_keys)."""
    out: List[Dict[str, Any]] = []
    reused: List[str] = []
    for key in sorted(groups):
        g = groups[key]
        n = len(g["pages"])
        if n < 2:
            continue
        reused.append(key)
        if len(g["pairs"]) > 1:
            listed = "; ".join(
                f"{w}x{h} on {', '.join(sorted(ps))}"
                for (w, h), ps in sorted(g["pairs"].items()))
            out.append({"law": "E2", "kind": "shared_asset_hint_conflict",
                        "asset": key, "anchor": key,
                        "detail": f"{n} pages, disagreeing declared pairs: "
                                  f"{listed}"})
        if len(g["types"]) > 1:
            listed = "; ".join(
                f"{t} on {', '.join(sorted(ps))}"
                for t, ps in sorted(g["types"].items()))
            out.append({"law": "E2", "kind": "shared_asset_hint_conflict",
                        "asset": key, "anchor": key,
                        "detail": f"{n} pages, disagreeing declared types: "
                                  f"{listed}"})
        if g["pairs"] and g["n_no_pair"]:
            declared = sum(len(v) for v in g["pairs"].values())
            out.append({"law": "A1", "kind": "shared_asset_hint_split",
                        "asset": key, "anchor": key,
                        "detail": f"{n} pages, {declared} declare a hint "
                                  f"pair, {g['n_no_pair']} do not"})
        if g["types"] and g["n_no_type"]:
            declared = sum(len(v) for v in g["types"].values())
            out.append({"law": "A2", "kind": "shared_asset_type_split",
                        "asset": key, "anchor": key,
                        "detail": f"{n} pages, {declared} declare "
                                  f"og:image:type, {g['n_no_type']} do not"})
    return out, reused


def render_json(res: Dict[str, Any], extra: List[Dict[str, Any]],
                reused: List[str], strict: bool) -> Dict[str, Any]:
    all_findings = res["e1"] + extra
    errors = [f for f in all_findings if f["law"].startswith("E")]
    a_findings = [f for f in all_findings if f["law"].startswith("A")]
    advisories = [] if strict else a_findings
    by_law: Dict[str, int] = {}
    for f in errors + (a_findings if strict else advisories):
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    rc = 1 if (errors or (strict and a_findings)) else 0
    return {
        "assets": {
            "total_local": len(res["groups"]),
            "reused_ge2_pages": len(reused),
            "with_decoded_dims": sum(1 for g in res["groups"].values()
                                     if g["dims"]),
            "undecodable_dims": res["undecodable"],
            "sniff_known": sum(1 for g in res["groups"].values()
                               if g["sniff"]),
        },
        "advisories": sorted(advisories,
                             key=lambda f: (f["law"], f["anchor"])),
        "by_law": dict(sorted(by_law.items())),
        "census": {
            "declared_hint_pairs_total": res["with_hint_pair"],
            "declared_type_total": res["with_type_decl"],
            "og_image_instances": res["instances"],
            "page_html_excluded": True,
            "pages_scanned": res["pages"],
            "instances_external": res["external"],
            "instances_missing_local": res["missing"],
        },
        "findings": sorted(errors, key=lambda f: (f["law"], f["anchor"])),
        "rc": rc,
        "schema": SCHEMA,
        "strict_advisories": strict,
    }


def render_md(payload: Dict[str, Any], res: Dict[str, Any],
              reused: List[str], top: int) -> str:
    c = payload["census"]
    a = payload["assets"]
    lines = [
        "# OG:image per-asset declaration parity (W204)",
        "",
        f"Schema `{SCHEMA}` · read-only, stdlib, deterministic, strictly SFW."
        " Per-asset grouping + declared-MIME truth; pixel floors, ratio bands,"
        " bytes and per-page hint-vs-reality stay with their owners"
        " (G1-G9, H1-H4, A1-A8/B1, W326 E1 — docstring carve-out).",
        "",
        "## Summary",
        "",
        "| metric | value |",
        "|---|---|",
        f"| pages scanned | {c['pages_scanned']} |",
        f"| og:image instances | {c['og_image_instances']} |",
        f"| distinct local assets | {a['total_local']} |",
        f"| assets reused by >=2 pages | {a['reused_ge2_pages']} |",
        f"| instances external | {c['instances_external']} |",
        f"| instances missing locally | {c['instances_missing_local']} |",
        f"| declared og:image:type total | {c['declared_type_total']} |",
        f"| declared w+h pairs total | {c['declared_hint_pairs_total']} |",
        f"| assets with decoded dims | {a['with_decoded_dims']} |",
        f"| assets magic-sniffed | {a['sniff_known']} |",
        f"| findings (errors) | {len(payload['findings'])} |",
        f"| advisories | {len(payload['advisories'])} |",
        "",
        "## Findings",
        "",
    ]
    all_f = payload["findings"] + payload["advisories"]
    if not all_f:
        lines.append("None. Every declared og:image:type matches the asset's"
                     " magic bytes; no shared asset carries disagreeing or"
                     " split declarations.")
    else:
        lines.append("| law | kind | anchor | detail |")
        lines.append("|---|---|---|---|")
        for f in all_f:
            lines.append(f"| {f['law']} | `{f['kind']}` | `{f['anchor']}` |"
                         f" {f['detail']} |")
    lines += ["", "## Reused assets (>=2 pages)", ""]
    if not reused:
        lines.append("No asset is referenced by two or more pages.")
    else:
        lines.append("| asset | pages | pair declarations | type declarations |")
        lines.append("|---|---|---|---|")
        for key in reused[:top]:
            g = res["groups"][key]
            pairs = "; ".join(f"{w}x{h}x{len(ps)}"
                              for (w, h), ps in sorted(g["pairs"].items())) \
                or "-"
            if g["n_no_pair"]:
                pairs += f"; none x{g['n_no_pair']}"
            types = "; ".join(f"{t}x{len(ps)}"
                              for t, ps in sorted(g["types"].items())) or "-"
            if g["n_no_type"]:
                types += f"; none x{g['n_no_type']}"
            lines.append(f"| `{key}` | {len(g['pages'])} | {pairs} | {types} |")
        if len(reused) > top:
            lines.append(f"| … {len(reused) - top} more (raise --top) | | | |")
    lines += ["",
              "Owner cross-refs: pixels-vs-FB-floors `check_og_image_dims.py`"
              " (W405 G1-G9); pixels-vs-1200x630 `open_graph_image_dims_cli.py`"
              " (H1-H4); bytes/format-vs-card-type"
              " `check_social_card_image_assets.py` (W249 A1-A8/B1);"
              " per-page hint-vs-reality"
              " `social_card_declaration_integrity_cli.py` (W326 E1);"
              " instance inventory `og_image_dimension_report_cli.py` (W185).",
              ""]
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="per-asset og:image declaration parity (W204)")
    ap.add_argument("--root", default=str(REPO / "site"))
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--top", type=int, default=40)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print(f"rc2: root missing/not a directory: {root}", file=sys.stderr)
        return 2
    if args.top < 1:
        print("rc2: --top must be >= 1", file=sys.stderr)
        return 2
    try:
        _probe = _load_probe()  # input law: probe module present
        del _probe
    except FileNotFoundError as exc:
        print(f"rc2: {exc}", file=sys.stderr)
        return 2

    try:
        res = audit(root)
    except ValueError as exc:
        print(f"rc2: {exc}", file=sys.stderr)
        return 2

    extra, reused = build_asset_groups(res["groups"])
    payload = render_json(res, extra, reused, args.strict_advisories)

    sfw_text = "\n".join(
        list(res["groups"])
        + [f["detail"] for f in payload["findings"] + payload["advisories"]])
    if sfw_hit(sfw_text):
        print("rc3: SFW token in asset names/findings; nothing written",
              file=sys.stderr)
        return 3

    md = render_md(payload, res, reused, args.top)
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    else:
        print(md)
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1, sort_keys=True, ensure_ascii=True)
            + "\n", encoding="utf-8")
    if not args.quiet:
        n = payload["census"]
        print(f"pages={n['pages_scanned']} instances={n['og_image_instances']}"
              f" assets={payload['assets']['total_local']}"
              f" reused={payload['assets']['reused_ge2_pages']}"
              f" findings={len(payload['findings'])}"
              f" advisories={len(payload['advisories'])}"
              f" by_law={json.dumps(payload['by_law'], sort_keys=True)}")
    return payload["rc"]


if __name__ == "__main__":
    raise SystemExit(main())
