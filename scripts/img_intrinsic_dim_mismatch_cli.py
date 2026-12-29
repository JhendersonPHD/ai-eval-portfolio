#!/usr/bin/env python3
"""img_intrinsic_dim_mismatch_cli.py — dimension CLAIMS vs decoded PIXELS (W487).

Schema ``l3-portfolio/img-intrinsic-dim-mismatch/v1``. Pure-stdlib, read-only,
offline: walk local HTML, decode each local image asset's header, and audit
every dimension claim the markup makes about it.

THE GAP (measured against the incumbents, not implied). This lane already owns
four adjacent axes and NONE of them opens the file:

* ``scripts/check_html_media.py`` (W58) R4 is the only declared-vs-intrinsic
  comparison in 130+ scripts — and it compares the RATIO of the ``width``/
  ``height`` ATTRIBUTE PAIR only. ``<img src="p.png" width="1200" height="600">``
  over a 600x300 asset has ratio 2.0 == 2.0: R4 PASSES while the browser
  upscales 2x. R8 (asset unresolved) covers ``src`` alone; a missing
  ``srcset`` candidate is invisible to it.
* ``scripts/check_img_srcset_descriptor_cli.py`` (W211) owns the INTRA-attribute
  pairing laws — descriptor grammar, first-match-wins reachability, ascending
  widths. It never decodes a byte: a syntactically perfect ``big.png 4000w``
  over a 1200 px file scores PASS.
* ``scripts/image_srcset_coverage_cli.py`` (W117) owns PRESENCE (which images
  have a srcset at all), ``tools/cls_dimension_lint.py`` (ft5 W350) owns the
  missing-attribute half-pair. Neither reads pixels.
* ``scripts/check_og_image_dims.py`` (G4) decodes dims, but for ``og:image``
  metadata only — a different attribute graph.

So the claim-vs-pixel axis for content images was unowned: live, a ``w``
descriptor IS a promise about the file's intrinsic width (html.spec.whatwg.org
"pixel width descriptor": a non-negative integer giving the intrinsic width in
pixels), and the UA's density choice is derived entirely from it — an
overstated descriptor makes the browser pick an asset too small for the slot
(blurry upscale, the exact failure web.dev/largest-imagewarning and MDN
"Responsive images" warn about), while candidates of DIFFERENT aspect ratios
in one ``srcset`` render distorted because the UA takes ONE layout width and
derives height from the chosen file (MDN img/width: without a ``height``
matching the aspect ratio the browser cannot reserve space — layout shift).
This CLI measures all of it offline, no browser, no network.

``avif``/``heif`` ``ispe`` boxes are decoded here and not in the imported
decoder (``check_html_media.intrinsic_size`` covers png/gif/jpeg/webp/svg):
``site/assets`` ships ``.avif`` files, so without it they would fall into N5
"undecodable" and their descriptors would go unjudged.

LAWS (severity; advisories never move rc unless ``--strict-advisories``):

  N1 descriptor_vs_intrinsic   ERROR   a ``w`` descriptor disagrees with the
                                       decoded intrinsic width of the local
                                       candidate by more than
                                       ``--width-tolerance`` (default 0.02,
                                       the W58 R4 drift convention). Signed
                                       ``delta_pct``: > 0 = OVERSTATED (browser
                                       under-delivers, blurry upscale); < 0 =
                                       UNDERSTATED (the asset is never picked
                                       for slots it would fit — dead bytes
                                       authored for nothing).
  N2 candidate_aspect_split    ERROR   two decodable candidates of one srcset
                                       whose intrinsic aspect ratios differ by
                                       more than ``--aspect-tolerance``: the UA
                                       applies one layout width, so whichever
                                       candidate loads gets the other's height
                                       -> distortion or a reflow on swap.
  N3 srcset_asset_unresolved   ADVISORY local candidate URL with no file on
                                       disk -> N1/N2 unjudgeable (R8 for the
                                       srcset axis).
  N4 declared_width_upscale    ADVISORY (ERROR under ``--strict-advisories``)
                                       an integer ``width`` attribute larger
                                       than the decoded intrinsic width of the
                                       largest RASTER asset in play by more
                                       than the tolerance: the element
                                       upscales and blurs. RATIO-INVARIANT, so
                                       structurally outside W58 R4. Vector
                                       candidates (svg/svgz) are exempt.
  N5 asset_undecodable         ADVISORY file exists, header is not one of the
                                       supported formats -> counted, never
                                       silently passed.
  N6 density_pair_undersupply  ADVISORY an ``Nx`` (N>1) candidate delivering no
                                       more intrinsic width than the ``1x``
                                       baseline of the same srcset: the high
                                       density buys nothing, it only costs
                                       bytes.

Input law: ``--root`` missing / not a directory, or zero HTML pages found ->
rc 2 on stderr, no traceback. Exit codes: 0 clean, 1 error-severity findings
(+advisories under ``--strict-advisories``), 2 input law. Pure functions
(``parse_srcset``, ``intrinsic_size_ext``, ``audit_tag``, ``audit``) are
importable for the pytest pins. Deterministic: every collection sorted, no
clock, no network.

Usage:
  python3 scripts/img_intrinsic_dim_mismatch_cli.py --root site
  python3 scripts/img_intrinsic_dim_mismatch_cli.py --root site --json-out r.json
"""
from __future__ import annotations

import argparse
import json
import re
import struct
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_html_media import intrinsic_size as _intrinsic_base  # noqa: E402

SCHEMA = "l3-portfolio/img-intrinsic-dim-mismatch/v1"
SKIP_TAGS = {"script", "style", "textarea", "noscript"}


# --------------------------------------------------------------------- decode

def _ispe_size(b: bytes) -> Optional[Tuple[float, float]]:
    """AVIF/HEIF/HEIC intrinsic size: walk ISO-BMFF boxes to the `ispe` box."""
    if len(b) < 12 or b[4:8] != b"ftyp" or b"avif" not in b[:32] and b"hei" not in b[:32]:
        return None

    def walk(buf: bytes, depth: int) -> Optional[Tuple[float, float]]:
        i, n = 0, len(buf)
        while i + 8 <= n:
            size = int.from_bytes(buf[i:i + 4], "big")
            typ = buf[i + 4:i + 8]
            head = 8
            if size == 1:
                if i + 16 > n:
                    return None
                size = int.from_bytes(buf[i + 8:i + 16], "big")
                head = 16
            elif size == 0:
                size = n - i
            if size < head or i + size > n:
                return None
            body = buf[i + head:i + size]
            if typ == b"ispe" and len(body) >= 12:
                w, h = struct.unpack(">II", body[4:12])
                if w and h:
                    return (float(w), float(h))
            if typ in (b"meta", b"iprp", b"ipco", b"iinf") and depth < 6:
                # meta carries an fhver predecessor: 4 bytes version/flags
                sub = body[4:] if typ == b"meta" else body
                got = walk(sub, depth + 1)
                if got:
                    return got
            i += size
        return None

    return walk(b, 0)


def intrinsic_size_ext(path: Path) -> Optional[Tuple[float, float]]:
    """Intrinsic (w, h) for png/gif/jpeg/webp/svg (imported decoder) + avif/heif."""
    if path.suffix.lower() in (".avif", ".heif", ".heic"):
        try:
            head = path.read_bytes()[:262144]
        except OSError:
            return None
        return _ispe_size(head)
    return _intrinsic_base(path)


_VECTOR = (".svg", ".svgz")


def _vector(path: Path) -> bool:
    """True for formats the UA re-renders at layout size (no upscale harm)."""
    return path.suffix.lower() in _VECTOR


# -------------------------------------------------------------------- srcset

_NUM = re.compile(r"^(\d+(?:\.\d+)?)([wx])$")


def parse_srcset(value: str) -> List[Dict[str, object]]:
    """WHATWG image candidate strings -> [{"url", "w"?, "d"?, "raw"}].

    Implements the spec's srcset parsing algorithm (html.spec.whatwg.org
    "split a string on commas", images.html#parsing-srcset-attributes): the
    URL runs to the first ASCII whitespace; if it ENDS with a comma the comma
    terminates the candidate (a URL with an internal comma needs no escaping);
    otherwise the descriptor runs to the next comma outside parentheses. A
    repeated descriptor takes the LAST occurrence; a malformed one is dropped,
    not fatal (W211 owns the grammar axis).
    """
    out: List[Dict[str, object]] = []
    i, n = 0, len(value)
    while i < n:
        while i < n and (value[i].isspace() or value[i] == ","):
            i += 1
        if i >= n:
            break
        j = i
        while j < n and not value[j].isspace():
            j += 1
        url = value[i:j]
        if url.endswith(","):
            out.append(_candidate(url[:-1], ""))
            i = j
            continue
        k, depth, desc = j, 0, []
        while k < n:
            ch = value[k]
            if ch in "()":
                depth += 1 if ch == "(" else -1
            elif ch == "," and depth <= 0:
                break
            desc.append(ch)
            k += 1
        out.append(_candidate(url, "".join(desc)))
        i = k + 1
    return out


def _candidate(url: str, rest: str) -> Dict[str, object]:
    w: Optional[int] = None
    d: Optional[float] = None
    for tok in rest.split():
        m = _NUM.match(tok)
        if not m:
            continue
        if m.group(2) == "w":
            w = int(float(m.group(1)))
        else:
            d = float(m.group(1))
    return {"url": url, "w": w, "d": d, "raw": (url + " " + rest).strip()}


# ---------------------------------------------------------------------- scan

class _Imgs(HTMLParser):
    """Collect <img>/<source> start tags with line numbers, skipping inert subtrees."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: List[Dict[str, object]] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag in SKIP_TAGS:
            self._skip += 1
            return
        if self._skip or tag not in ("img", "source"):
            return
        a = {k.lower(): (v if v is not None else "") for k, v in attrs}
        if "srcset" in a or (tag == "img" and "width" in a):
            self.tags.append({"tag": tag, "attrs": a, "line": self.getpos()[0]})

    def handle_endtag(self, tag: str) -> None:
        if tag in SKIP_TAGS and self._skip:
            self._skip -= 1


_REMOTE = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//)", re.I)


def _local(url: str) -> bool:
    return bool(url) and not _REMOTE.match(url) and not url.startswith("data:")


def _rel_page(base: Path, page: Path) -> str:
    """Repo-relative page path for stable, cwd-independent reports."""
    try:
        return page.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return page.name


def _num_attr(raw: str) -> Optional[float]:
    """Bare pixel width/height attribute only; %, auto and junk return None."""
    s = raw.strip()
    return float(s) if re.fullmatch(r"\d+(?:\.\d+)?", s) else None


def audit_tag(page: Path, rec: Dict[str, object], rel_page: str,
              tol_w: float, tol_a: float) -> Tuple[List[Dict[str, object]], Dict[str, int]]:
    """All N1..N6 findings for one <img>/<source>, plus decode census counters."""
    findings: List[Dict[str, object]] = []
    census = {"checked": 0, "decoded": 0, "missing": 0, "undecodable": 0}
    a: Dict[str, str] = rec["attrs"]
    line = rec["line"]

    def add(law: str, sev: str, detail: str, **kw: object) -> None:
        findings.append({"law": law, "severity": sev, "page": rel_page,
                         "element": rec["tag"], "line": line, "detail": detail, **kw})

    srcset = (a.get("srcset") or "").strip()
    cands = parse_srcset(srcset) if srcset else []
    dims: List[Tuple[Dict[str, object], Optional[Tuple[float, float]], Path]] = []
    for c in cands:
        url = str(c["url"])
        if not _local(url):
            continue
        asset = (page.parent / url.split("?")[0].split("#")[0]).resolve()
        if not asset.is_file():
            census["missing"] += 1
            add("N3", "advisory", f"srcset candidate resolves to no file: {url}",
                url=url)
            continue
        size = intrinsic_size_ext(asset)
        census["checked"] += 1
        if size is None:
            census["undecodable"] += 1
            add("N5", "advisory",
                f"header undecodable ({asset.suffix.lower().lstrip('.')}): {url}", url=url)
        else:
            census["decoded"] += 1
        dims.append((c, size, asset))

    # N1 descriptor vs decoded pixels
    for c, size, asset in dims:
        if c["w"] is None or size is None:
            continue
        iw = float(size[0])
        if iw <= 0:
            continue
        delta = (float(c["w"]) - iw) / iw
        if abs(delta) > tol_w:
            add("N1", "error",
                f"w descriptor {c['w']} vs intrinsic {int(iw)} "
                f"({delta * 100:+.1f}% {'overstated' if delta > 0 else 'understated'}): "
                f"{c['url']}",
                url=str(c["url"]), descriptor=int(c["w"]), intrinsic_width=int(iw),
                intrinsic_height=int(size[1]), delta_pct=round(delta * 100, 2),
                direction="overstated" if delta > 0 else "understated")

    # N2 aspect split across candidates
    dec = [(c, s) for c, s, _ in dims if s is not None and s[1]]
    for i in range(len(dec)):
        for j in range(i + 1, len(dec)):
            r1, r2 = dec[i][1][0] / dec[i][1][1], dec[j][1][0] / dec[j][1][1]
            spread = abs(r1 - r2) / max(r1, r2)
            if spread > tol_a:
                add("N2", "error",
                    f"candidate aspect split {r1:.4f} vs {r2:.4f} "
                    f"({spread * 100:.1f}% apart): {dec[i][0]['url']} | {dec[j][0]['url']}",
                    url=str(dec[i][0]["url"]), other=str(dec[j][0]["url"]),
                    aspect_a=round(r1, 4), aspect_b=round(r2, 4),
                    spread_pct=round(spread * 100, 2))

    # N6 density pair undersupply
    dens = [(c, s) for c, s, _ in dims if c["d"] and s is not None and float(c["d"]) > 1]
    base = [s for c, s, _ in dims if s is not None and (c["d"] is None or float(c["d"]) <= 1)]
    if dens and base:
        bw = max(float(s[0]) for s in base)
        for c, s in dens:
            if float(s[0]) < bw * float(c["d"]) * (1 - tol_w):
                add("N6", "advisory",
                    f"{c['d']} candidate is {int(s[0])}px vs {bw:.0f}px baseline "
                    f"(needs ~{bw * float(c['d']):.0f}px): {c['url']}",
                    url=str(c["url"]), density=float(c["d"]),
                    intrinsic_width=int(s[0]), baseline_width=int(bw))

    # N4 absolute width attribute vs the pixels actually available. With a
    # srcset the browser loads a CANDIDATE, not src; flag only when the
    # declared width exceeds the largest decodable candidate (upscale is then
    # guaranteed whichever candidate the UA picks). Without srcset, src owns.
    # VECTOR assets are exempt: the UA re-renders them at the laid-out size,
    # so a larger width attribute costs no pixels and blurs nothing.
    if rec["tag"] == "img" and a.get("width"):
        aw = _num_attr(a["width"])
        avail: List[Tuple[float, bool]] = []
        for _, s, asset in dims:
            if s is not None:
                avail.append((s[0], _vector(asset)))
        if not avail and a.get("src") and _local(a["src"]):
            p = (page.parent / a["src"].split("?")[0].split("#")[0]).resolve()
            if p.is_file():
                t = intrinsic_size_ext(p)
                if t:
                    avail = [(t[0], _vector(p))]
        raster = [w for w, vec in avail if not vec]
        turl = str(cands[0]["url"]) if raster and cands else (a.get("src") or "")
        if aw and raster and max(raster) > 0:
            over = (aw - max(raster)) / max(raster)
            if over > tol_w:
                add("N4", "advisory",
                    f"width attr {int(aw)} over the largest {int(max(raster))}px raster asset "
                    f"({aw / max(raster):.2f}x upscale): {turl}",
                    url=turl, declared_width=int(aw), intrinsic_width=int(max(raster)),
                    upscale=round(aw / max(raster), 3))
    return findings, census



def audit(roots: List[str], base: Path, tol_w: float, tol_a: float,
          allow: List[re.Pattern]) -> Dict[str, object]:
    pages: List[Path] = []
    for r in roots:
        pages.extend(sorted((base / r).rglob("*.html")))
    findings: List[Dict[str, object]] = []
    census = {"imgs": 0, "candidates": 0, "checked": 0, "decoded": 0,
              "missing": 0, "undecodable": 0, "pages_with_srcset": 0}
    for page in pages:
        try:
            text = page.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        p = _Imgs()
        try:
            p.feed(text)
            p.close()
        except Exception:  # malformed markup is not fatal: judge what parsed
            pass
        got = False
        for rec in p.tags:
            census["imgs"] += 1
            if (rec["attrs"].get("srcset") or "").strip():
                got = True
                census["candidates"] += len(parse_srcset(rec["attrs"]["srcset"]))
            f, c = audit_tag(page, rec, _rel_page(base, page), tol_w, tol_a)
            for k in ("checked", "decoded", "missing", "undecodable"):
                census[k] += c[k]
            findings.extend(f)
        if got:
            census["pages_with_srcset"] += 1
    for rx in allow:
        findings = [f for f in findings if not rx.search(str(f.get("url", "")))]
    findings.sort(key=lambda f: (str(f["page"]), int(f["line"]), str(f["law"]),
                                 str(f.get("url", "")), str(f.get("other", ""))))
    by_law = {k: sum(1 for f in findings if f["law"] == k)
              for k in ("N1", "N2", "N3", "N4", "N5", "N6")}
    fail = sorted({str(f["page"]) for f in findings if f["severity"] == "error"})
    return {"schema": SCHEMA, "roots": sorted(roots), "tolerances": {
                "width": tol_w, "aspect": tol_a},
            "summary": {"pages_scanned": len(pages), "fail_pages": len(fail),
                        "fail_page_list": fail, "by_law": by_law,
                        "errors": sum(1 for f in findings if f["severity"] == "error"),
                        "advisories": sum(1 for f in findings if f["severity"] == "advisory"),
                        **census},
            "findings": findings}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="img intrinsic-dimension mismatch auditor (W487)")
    ap.add_argument("--root", action="append", default=None,
                    help="directory to scan, repeatable (default: site)")
    ap.add_argument("--base", default=None, help="repo root (default: parent of scripts/)")
    ap.add_argument("--width-tolerance", type=float, default=0.02)
    ap.add_argument("--aspect-tolerance", type=float, default=0.02)
    ap.add_argument("--allow", action="append", default=[],
                    help="regex safelist matched against the candidate url, repeatable")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories also drive the exit code")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--json-out")
    ap.add_argument("--md-out")
    args = ap.parse_args(argv)

    base = Path(args.base).resolve() if args.base else Path(__file__).resolve().parent.parent
    roots = args.root or ["site"]
    for r in roots:
        d = base / r
        if not d.is_dir():
            print(f"input law: --root not a directory: {d}", file=sys.stderr)
            return 2
    pgs = [f for r in roots for f in (base / r).rglob("*.html")]
    if not pgs:
        print(f"input law: no *.html under roots {roots}", file=sys.stderr)
        return 2
    try:
        rx = [re.compile(p) for p in args.allow]
    except re.error as e:
        print(f"input law: bad --allow regex: {e}", file=sys.stderr)
        return 2

    rep = audit(roots, base, args.width_tolerance, args.aspect_tolerance, rx)
    s = rep["summary"]
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")
    if args.md_out:
        lines = [f"# img intrinsic-dimension mismatch ({SCHEMA})", "",
                 f"pages {s['pages_scanned']} · srcset-bearing pages {s['pages_with_srcset']}"
                 f" · candidates {s['candidates']} · decoded {s['decoded']}"
                 f" · errors {s['errors']} · advisories {s['advisories']}", "",
                 "|law|page|line|url|detail|", "|-|-|-|-|-|"]
        lines += [f"|{f['law']}|{f['page']}|{f['line']}|{f.get('url','')}|{f['detail']}|"
                  for f in rep["findings"]]
        Path(args.md_out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(rep, indent=1))
    else:
        print(f"{s['pages_scanned']} pages, {s['imgs']} img/source-with-claims, "
              f"{s['candidates']} candidates, {s['decoded']} decoded, "
              f"{s['missing']} missing, {s['undecodable']} undecodable")
        counts = "  ".join(f"{k}={v}" for k, v in s["by_law"].items() if v)
        print(f"findings: {counts}" if counts else "findings: none")
        for f in rep["findings"][:40]:
            print(f"  {f['law']} [{f['severity']}] {f['page']}:{f['line']} {f['detail']}")
        if len(rep["findings"]) > 40:
            print(f"  … {len(rep['findings']) - 40} more")
        print(f"{s['fail_pages']} error pages of {s['pages_scanned']}")
    rc = 1 if s["errors"] or (args.strict_advisories and s["advisories"]) else 0
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
