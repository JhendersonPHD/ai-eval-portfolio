#!/usr/bin/env python3
"""og_card_dimension_census_cli.py — asset-keyed og:image dimension census.

Wave 283 (mm2_visual_media_qa, 2026-12-27). STRICTLY SFW, read-only,
pure stdlib, offline, zero network, byte-deterministic.

WHAT THIS IS — and the incumbency carve-outs (grep-verified 2026-12-27)
----------------------------------------------------------------------
Four og:image CLIs already police dimensions, each from a different chair:

  * scripts/check_og_image_dims.py (W405)            per-ASSET pixels vs the
        Facebook floors (G1-G9). Never compares two pages.
  * scripts/og_image_dimension_report_cli.py (W185)  per-INSTANCE declared
        block joined to actual pixels, as a data table. NO cross-asset
        grouping, NO verdicts at all.
  * l3-portfolio/scripts/portfolio_og_dims_cli.py (W393)  per-PAGE group
        STRUCTURE (orphan props, dup props, non-integer values). Never
        resolves the asset, never looks at a second page.
  * scripts/check_social_card_declaration_integrity_cli.py (W326)  one
        declaration vs its asset's pixels as a boolean (E1).

The operating question nobody answers: "the site reuses ONE social card on
twenty pages — do those twenty pages AGREE about its size?"  A shared asset
declared 1200x630 on home but 1234x640 on a case study is invisible to every
incumbent above (each judgement is scoped to a single page or a single
asset-in-isolation), yet crawlers read the markup PER PAGE, so the card
reserves a different box depending on where the link was posted — and
hand-maintained hints are exactly how such drift ships. This CLI groups
every og:image instance by RESOLVED ASSET and judges the declarations
against each other.

Laws (cross-page only — per-page truth stays W393's, per-pixel truth stays
W326/W405's)
----------------------------------------------------------------------------
C1 declared_width_conflict   [error]    one asset carries >= 2 distinct
                                        declared og:image:width values
                                        across pages.
C2 declared_height_conflict  [error]    same for og:image:height.
C3 hint_parity_drift         [advisory] asset used on >= 2 pages: at least
                                        one declares BOTH w+h, at least one
                                        declares NEITHER (the card ships
                                        with a reserved box from some pages
                                        and a layout-jump from others).
C4 minority_signature        [advisory] the site's decoded pixel signatures
                                        split; a signature covering < 25%
                                        of dimensioned usages is design
                                        drift (strict <; a 50/50 split is
                                        two co-equal card designs, which
                                        may be deliberate).

The census table additionally carries hint_vs_pixels as DATA
(true/false/None) — reusing the W405 ``dims_of`` header probe (PNG IHDR,
GIF LSD, JPEG SOF, WebP VP8/VP8L/VP8X, SVG viewBox) via importlib, exactly
like og_image_dimension_report_cli.py delegates. It is never a law here.

Parsing notes: ``name=`` is accepted as an alias of ``property=`` (fleet
convention, W133). An ``og:image:width`` with no preceding ``og:image`` on
its page is a W393 E1 orphan and is IGNORED here (structure is theirs).
Declaration values are compared as trimmed strings; only values that parse
as positive decimal integers count toward C1/C2/C3 (a "1200px" hint is
W393 E4's business, not a cross-page width). URL keys are normalised
(``./a/x.png`` == ``/a/x.png`` == ``a/x.png`` when all resolve under the
site root).

SFW gate (fail-closed, BEFORE any output write): page rel-names, asset
URLs and resolved paths are token-scanned against the W405 banned explicit
vocabulary. A hit means either the report would name an NSFW asset or an
NSFW file got shipped into the SFW site -> rc 3, nothing written.

Exit codes: 0 clean (no errors; advisories tolerated unless
--strict-advisories) · 1 errors, or any finding under --strict-advisories ·
2 usage/IO law (root missing / not a directory / probe module absent) ·
3 SFW law violation.
"""
from __future__ import annotations

import argparse
import json
import posixpath
import re
import sys
from collections import OrderedDict
from html.parser import HTMLParser
from importlib import util as _importlib_util
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/og-card-dim-census/v1"

HERE = Path(__file__).resolve().parent
PROBE = HERE / "check_og_image_dims.py"

ERROR_LAWS = ("C1", "C2")
ADVISORY_LAWS = ("C3", "C4")
LAW_LABELS = {
    "C1": "declared_width_conflict",
    "C2": "declared_height_conflict",
    "C3": "hint_parity_drift",
    "C4": "minority_signature",
}

MINORITY_FRACTION = 0.25
META_RE = re.compile(r"<meta\b[^>]*>", re.IGNORECASE)
ATTR_RE = re.compile(
    r"""([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*("([^"]*)"|'([^']*)'|([^\s"'>]+))""")
UINT_RE = re.compile(r"^[0-9]+$")

SKIP_DIRS = frozenset({".git", "node_modules", "__pycache__", ".venv",
                       "dist", "build", ".next"})


class InputLaw(Exception):
    """Bad invocation: missing root, not a directory, probe module absent."""


class SfwViolation(Exception):
    """Air-gap token hit: fail closed, write nothing."""


def _load_probe():
    if not PROBE.is_file():
        raise InputLaw(f"probe module missing: {PROBE}")
    spec = _importlib_util.spec_from_file_location("_ogdims_probe", PROBE)
    if spec is None or spec.loader is None:
        raise InputLaw(f"probe module unreadable: {PROBE}")
    mod = _importlib_util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    for fn in ("dims_of", "sfw_scan", "site_rel"):
        if not hasattr(mod, fn):
            raise InputLaw(f"probe module lacks {fn}: {PROBE}")
    return mod


_probe_cache = None


def _get_probe():
    global _probe_cache
    if _probe_cache is None:
        _probe_cache = _load_probe()
    return _probe_cache


def attrs_of(tag: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for m in ATTR_RE.finditer(tag):
        val = m.group(3)
        if val is None:
            val = m.group(4)
        if val is None:
            val = m.group(5)
        out.setdefault(m.group(1).lower(), (val or "").strip())
    return out


class _MetaScan(HTMLParser):
    """One page's og:image declarations in document order."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.decls: List[Tuple[int, str, str]] = []  # (line, key, value)

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag != "meta":
            return
        merged: Dict[str, str] = {}
        for name, value in attrs:
            if name not in merged:
                merged[name] = value or ""
        key = (merged.get("property") or merged.get("name") or "").strip().lower()
        if key in ("og:image", "og:image:width", "og:image:height"):
            self.decls.append((self.getpos()[0], key, merged.get("content", "")))


def page_decls(text: str) -> List[Dict[str, Any]]:
    """Group a page's meta tags: [{url, line, width, height}] per og:image.

    width/height attach to the most recent og:image (ogp.me structured
    properties); a hint before any root is W393's orphan -> dropped here.
    """
    scan = _MetaScan()
    scan.feed(text)
    scan.close()
    groups: List[Dict[str, Any]] = []
    for line, key, value in scan.decls:
        if key == "og:image":
            groups.append({"url": value, "line": line, "width": None,
                           "height": None})
        elif groups:
            slot = "width" if key == "og:image:width" else "height"
            if groups[-1][slot] is None:          # first wins (W393 model)
                groups[-1][slot] = value
    return groups


def asset_key(probe, url: str, site: Path) -> Tuple[str, bool]:
    """(key, local) — canonical site path when it resolves, else the URL."""
    norm = url.strip()
    if not norm:
        return ("(empty)", False)
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", norm):   # relative URL
        path = posixpath.normpath("/" + norm.lstrip("/")).lstrip("/")
        if (site / path).is_file():
            return (path, True)
        return (norm, False)
    mapped = probe.site_rel(norm)
    if mapped is not None and (site / mapped.lstrip("/")).is_file():
        return (mapped.lstrip("/"), True)
    return (norm, False)




def audit(site: Path) -> Dict[str, Any]:
    """Whole-site census + cross-page findings. Raises SfwViolation first."""
    if not site.is_dir():
        raise InputLaw(f"--root is not a directory: {site}")
    probe = _get_probe()
    pages = [p for p in sorted(site.rglob("*.html"))
             if not (SKIP_DIRS & set(p.relative_to(site).parts))]

    # SFW fail-closed BEFORE any judgement or write.
    for p in pages:
        rel = p.relative_to(site).as_posix()
        hit = probe.sfw_scan(rel)
        if hit:
            raise SfwViolation(f"page {rel}: banned token {hit!r}")

    assets: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
    instance_total = 0
    for p in pages:
        rel = p.relative_to(site).as_posix()
        text = p.read_text(encoding="utf-8", errors="replace")
        for g in page_decls(text):
            hit = probe.sfw_scan(g["url"])
            if hit:
                raise SfwViolation(f"og:image in {rel}: banned token {hit!r}")
            key, local = asset_key(probe, g["url"], site)
            a = assets.setdefault(key, {
                "asset": key, "local": local, "pages": [], "usages": [],
                "declared_widths": {}, "declared_heights": {},
                "pixels": None, "bytes": None,
            })
            a["usages"].append({"page": rel, "line": g["line"],
                                "url": g["url"], "width": g["width"],
                                "height": g["height"]})
            if rel not in a["pages"]:
                a["pages"].append(rel)
            instance_total += 1
            if local:
                path = site / key
                if a["pixels"] is None:
                    got = probe.dims_of(path)
                    a["pixels"] = list(got) if got else None
                    try:
                        a["bytes"] = path.stat().st_size
                    except OSError:
                        a["bytes"] = None
            for slot, bucket in (("width", a["declared_widths"]),
                                 ("height", a["declared_heights"])):
                raw = g[slot]
                if raw is not None and UINT_RE.match(raw.strip()):
                    bucket.setdefault(int(raw.strip()), []).append(rel)

    for a in assets.values():
        for u in a["usages"]:
            px = a["pixels"]
            w, h = u["width"] or "", u["height"] or ""
            if px is None or not UINT_RE.match(w) or not UINT_RE.match(h):
                u["hint_vs_pixels"] = None
            else:
                u["hint_vs_pixels"] = (int(w), int(h)) == tuple(px)

    findings: List[Dict[str, Any]] = []

    def add(asset: str, law: str, level: str, detail: str) -> None:
        findings.append({"asset": asset, "law": law, "name": LAW_LABELS[law],
                         "level": level, "detail": detail})

    for key, a in assets.items():
        if len(a["declared_widths"]) > 1:
            add(key, "C1", "error", "declared widths disagree across pages: "
                + "; ".join(f"{w} on {{{','.join(sorted(set(ps)))}}}"
                            for w, ps in sorted(a["declared_widths"].items())))
        if len(a["declared_heights"]) > 1:
            add(key, "C2", "error", "declared heights disagree across pages: "
                + "; ".join(f"{h} on {{{','.join(sorted(set(ps)))}}}"
                            for h, ps in sorted(a["declared_heights"].items())))
        if len(a["pages"]) >= 2:
            full = {u["page"] for u in a["usages"]
                    if u["width"] and u["height"]
                    and UINT_RE.match(u["width"]) and UINT_RE.match(u["height"])}
            bare = set(a["pages"]) - {u["page"] for u in a["usages"]
                                      if u["width"] or u["height"]}
            if full and bare:
                add(key, "C3", "advisory",
                    f"dimensioned on {len(full)} page(s) ({','.join(sorted(full)[:3])}"
                    f"{'…' if len(full) > 3 else ''}) but hinted on none of "
                    f"{','.join(sorted(bare)[:3])}{'…' if len(bare) > 3 else ''}"
                    " — the same card reserves a box on one share and jumps on another")

    dimmed = [a for a in assets.values() if a["pixels"]]
    sig_count: Dict[str, int] = {}
    for a in dimmed:
        sig = f"{a['pixels'][0]}x{a['pixels'][1]}"
        sig_count[sig] = sig_count.get(sig, 0) + len(a["usages"])
    total = sum(sig_count.values())
    if len(sig_count) > 1 and total:
        for a in dimmed:
            sig = f"{a['pixels'][0]}x{a['pixels'][1]}"
            frac = sig_count[sig] / total
            if frac < MINORITY_FRACTION:
                add(a["asset"], "C4", "advisory",
                    f"pixel signature {sig} covers {sig_count[sig]}/{total} "
                    f"({frac:.0%}) of dimensioned usages — minority card size")

    payload = {
        "schema": SCHEMA,
        "root": str(site),
        "pages_scanned": len(pages),
        "og_image_instances": instance_total,
        "unique_assets": len(assets),
        "pixel_signatures": dict(sorted(sig_count.items())),
        "findings": sorted(findings, key=lambda f: (f["law"], f["asset"])),
        "assets": [
            {k: a[k] for k in ("asset", "local", "pixels", "bytes", "pages",
                               "usages")}
            for _, a in sorted(assets.items())
        ],
        "law_labels": LAW_LABELS,
        "minority_fraction": MINORITY_FRACTION,
    }
    return payload


def render_md(payload: Dict[str, Any]) -> str:
    errs = [f for f in payload["findings"] if f["law"] in ERROR_LAWS]
    advs = [f for f in payload["findings"] if f["law"] in ADVISORY_LAWS]
    lines = [
        "# Open-graph social-card dimension census, per shared asset (W283)",
        "",
        f"- schema: `{payload['schema']}`",
        f"- root: `{payload['root']}`",
        f"- pages scanned: {payload['pages_scanned']} · og:image instances: "
        f"{payload['og_image_instances']} · unique assets: {payload['unique_assets']}",
        "- pixel signatures (usages): "
        + (", ".join(f"{s} ({n})" for s, n in payload["pixel_signatures"].items()) or "none decoded"),
        f"- **findings: {len(payload['findings'])}** "
        f"(errors {len(errs)}, advisories {len(advs)})",
        "",
        "Laws: C1 width / C2 height disagreement between pages sharing one "
        "asset (error); C3 hint parity drift, C4 minority pixel signature "
        "< 25% (advisory). `hint_vs_pixels` in the table is DATA — "
        "declaration truth is W326 E1's, pixels-vs-FB-floors is W405's, "
        "per-page group structure is W393's.",
        "",
        "## Findings",
        "",
    ]
    if payload["findings"]:
        for f in payload["findings"]:
            lines.append(f"- **{f['law']} {f['name']}** [{f['level']}] "
                         f"`{f['asset']}` — {f['detail']}")
    else:
        lines.append("_No findings._")
    lines += ["", "## Asset census", "",
              "| asset | pixels | bytes | pages | widths declared | heights declared |",
              "|---|---|---|---|---|---|"]
    for a in payload["assets"]:
        px = "x".join(map(str, a["pixels"])) if a["pixels"] else "?"
        ws = "/".join(str(w) for w in sorted(
            {int(u["width"]) for u in a["usages"]
             if u["width"] and UINT_RE.match(u["width"])})) or "—"
        hs = "/".join(str(h) for h in sorted(
            {int(u["height"]) for u in a["usages"]
             if u["height"] and UINT_RE.match(u["height"])})) or "—"
        lines.append(f"| `{a['asset']}` | {px} | {a['bytes'] if a['bytes'] is not None else '—'} "
                     f"| {len(a['pages'])} | {ws} | {hs} |")
    lines.append("")
    return "\n".join(lines)


def exit_code(payload: Dict[str, Any], strict: bool) -> int:
    if any(f["level"] == "error" for f in payload["findings"]):
        return 1
    if strict and payload["findings"]:
        return 1
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="og_card_dimension_census_cli.py",
                                 description="cross-page og:image dimension census")
    ap.add_argument("--root", default=str(HERE.parent / "site"),
                    help="site directory to census (default: ../site)")
    ap.add_argument("--out", default=None, help="write Markdown report here")
    ap.add_argument("--json-out", default=None, help="write JSON payload here")
    ap.add_argument("--json", action="store_true", help="payload to stdout")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories also fail the run")
    args = ap.parse_args(argv)
    try:
        payload = audit(Path(args.root))
    except InputLaw as e:
        print(f"input law: {e}", file=sys.stderr)
        return 2
    except SfwViolation as e:
        print(f"SFW law (rc3, nothing written): {e}", file=sys.stderr)
        return 3
    md = render_md(payload)
    blob = json.dumps(payload, sort_keys=True, indent=1)
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(blob + "\n", encoding="utf-8")
    if args.json:
        print(blob)
    elif not args.out:
        print(md)
    return exit_code(payload, args.strict_advisories)


if __name__ == "__main__":
    raise SystemExit(main())
