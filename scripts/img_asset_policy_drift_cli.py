#!/usr/bin/env python3
"""img_asset_policy_drift_cli.py — ASSET-KEYED cross-occurrence policy drift
audit for ``<img>`` loading / decoding / box-reservation attributes.

Read-only, stdlib-only, offline, deterministic (no clock, no mtime in the
output; every list sorted; JSON emitted with ``sort_keys=True``).

WHY THIS TOOL EXISTS (incumbents read before writing; all stay in force).
The brief asked for "non-hero ``<img>`` must carry ``loading=lazy``,
``decoding=async`` and explicit ``width``/``height``". Every one of those
three presence laws is ALREADY OWNED, page-locally, by five auditors — and
re-implementing them is the W203 overreach trap:

  * ``check_img_lazy_cls.py`` (FT5 w345) — L1 below-fold lazy presence,
    L2 CLS box reservation (width+height OR inline aspect-ratio).
  * ``check_img_lazy_loading.py`` (W100) — below-fold lazy + async-decode
    errors, ``lcp_lazy_risk`` / ``hero_missing_fetchpriority`` advisories.
  * ``check_img_loading_attrs.py`` (W113) — attribute VALUE legality
    (``loading=""``/``decoding="fast"``), reserved-box LIES vs intrinsic
    raster ratio, duplicate-attribute detection.
  * ``img_lazy_loading_audit_cli.py`` (W438) — below-fold lazy + async gate
    with the ``eager`` + ``fetchpriority=high`` LCP exemption.
  * ``check_img_lazy_policy.py`` (W200) — eager below-fold BYTE debt.
  * ``tools/cls_dimension_lint.py`` (ft5 W350) — img/video/iframe missing +
    non-positive dimensions.

What NONE of them can see is the axis this CLI owns: **the same image file
appears in several pages (or several times in one page), and the loading /
decoding / box-reservation POLICY FOR THAT ASSET DRIFTS BETWEEN
OCCURRENCES.** Every incumbent walks page-by-page and judges each tag in
isolation, so a template that emits ``loading="eager" decoding="sync"`` for
a poster on one page and bare attributes on another page passes every
page-local law while the site ships two contradictory fetch policies for one
resource. That is a cross-page consistency defect, not a per-page one: the
browser's fetch scheduler sees the attribute of whichever tag it meets.

Keying: a "asset key" is the resolved relative path of the local ``src``
(``data:``/``blob:``/absolute/``//``/remote URLs are counted, never keyed —
two remote URLs sharing a path suffix are not the same resource). Query and
fragment are stripped; ``..`` is normalised against the page's directory.
Occurrences are ``(page, line, ordinal)``.

Laws (schema ``l3-portfolio/img-asset-policy-drift/v1``)
--------------------------------------------------------
F1 ``box_reservation_drift``  [error]   the asset's occurrences disagree on
   whether the box is reserved (width AND height present, or an inline
   ``aspect-ratio``). CLS is a property of the reserved box, so one page
   reserving it and another not means the same image shifts layout on one
   page and not on another.
F2 ``aspect_ratio_drift``     [error]   occurrences declare width AND height
   as positive integers whose aspect RATIOS differ by more than
   ``--ratio-tol`` (default 0.01). CLS is caused by a ratio mismatch — a
   reserved box whose shape disagrees with the image is the post-decode
   shift the reservation was supposed to prevent. A pure SCALE difference
   (1280x720 vs 640x360) reserves the SAME ratio and is NOT an error: it is
   advisory A6. F2 never fires when fewer than two occurrences carry numeric
   dims — an unverifiable ratio is advisory A7, never a guessed verdict.
F3 ``loading_policy_drift``   [error]   occurrences disagree on the
   normalised ``loading`` state (``lazy`` / ``eager`` / ``auto``-absent /
   ``invalid``). At most one state may be deliberate; two is a template bug.
F4 ``decoding_policy_drift``  [error]   same for ``decoding``
   (``async`` / ``sync`` / ``auto``-absent / ``invalid``).
A1 ``hero_zone_override``     [advisory] the asset has BOTH an occurrence in
   the above-fold zone of a page (ordinal < ``--fold-imgs``, default 3, the
   W100/W438 convention) and a below-fold occurrence: an ``eager`` state
   there is arguably the deliberate LCP carve-out the W438 R1 exemption
   encodes, so F3 is reported but this advisory names the legitimate
   explanation and the drift stays visible.
A2 ``drift_in_single_page``   [advisory] all conflicting occurrences of the
   asset live on ONE page — a same-page template loop bug rather than a
   cross-page one; strictly narrower blast radius.
A3 ``unresolvable_src``       [advisory] an ``<img>`` whose ``src`` is
   ``data:``/``blob:``/remote/absolute/empty: no key, so no drift verdict is
   possible. Counted, never guessed.
A4 ``single_occurrence_asset``[advisory] census only — how many keyed assets
   appear exactly once, i.e. the population where this axis is silent.
A5 ``read_error``             [advisory] an undecodable page is counted and
   skipped, never silently dropped.
A6 ``dimension_scale_drift``  [advisory] occurrences declare numeric dims
   whose RATIOS agree within ``--ratio-tol`` but whose sizes differ (e.g.
   1280x720 vs 640x360). Same reserved shape, different attribute scale:
   legal (CSS usually normalises it) but worth one look, and it is the
   reason F2 compares ratios rather than raw values.
A7 ``ratio_unverifiable``     [advisory] fewer than two occurrences of the
   asset carry numeric width AND height, so no ratio verdict is possible.
   Counted, never guessed.

Scope guard (deliberate): this CLI NEVER judges whether lazy / async /
width+height are present on any individual image — that is the incumbents'
law. It compares occurrences of one asset against each other. A corpus in
which every image is uniformly eager and box-less is CLEAN here; that is a
per-page verdict belonging to W100/W113/W345/W438.

rc: 0 clean · 1 findings (or advisories under ``--strict-advisories``) ·
2 input law (root missing / not a directory / zero HTML pages /
``fold-imgs < 0`` / ``max-occurrences < 2``) · 3 ``--max-occurrences``
budget exceeded. ``--json-out`` / ``--md-out`` write atomically (temp file +
``os.replace``); the ``--json`` stdout receipt never creates a directory.
Determinism: two runs are byte-identical.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/img-asset-policy-drift/v1"
DEFAULT_FOLD_IMGS = 3
DEFAULT_MAX_OCCURRENCES = 0  # 0 = unlimited
DEFAULT_RATIO_TOL = 0.01     # relative aspect-ratio tolerance for F2

NOLOAD_PARENTS = {"noscript", "template", "dialog"}
LOADING_OK = {"lazy", "eager"}
DECODING_OK = {"async", "sync", "auto"}
_ASPECT_INLINE_RE = re.compile(r"aspect-ratio\s*:", re.I)


class _ImgCollector(HTMLParser):
    """Every ``<img>`` in document order with 1-based line, attribute
    duplicate counts (first occurrence wins, as a real tokenizer does) and
    the no-render subtree state."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.imgs: List[Dict[str, Any]] = []
        self._suppress: List[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in NOLOAD_PARENTS:
            self._suppress.append(tag)
            return
        if tag != "img":
            return
        d: Dict[str, str] = {}
        dupes: Dict[str, int] = {}
        for k, v in attrs:
            key = (k or "").lower()
            dupes[key] = dupes.get(key, 0) + 1
            if key not in d:                    # duplicate attr: first wins
                d[key] = v if v is not None else ""
        line, _col = self.getpos()
        hidden = ("hidden" in d
                  or d.get("aria-hidden", "").strip().lower() == "true")
        self.imgs.append({
            "attrs": d, "dupes": dupes, "line": line,
            "hidden": hidden, "suppressed": bool(self._suppress),
        })

    def handle_endtag(self, tag: str) -> None:
        if tag in NOLOAD_PARENTS and self._suppress:
            for i in range(len(self._suppress) - 1, -1, -1):
                if self._suppress[i] == tag:
                    del self._suppress[i:]
                    break


def _norm(value: Optional[str]) -> str:
    return (value or "").strip().lower()


def _state(raw: Optional[str], allowed: set) -> str:
    """Attribute state per the HTML spec: absent -> 'auto' (no preference),
    a present-but-illegal value is NOT the same as absent — it is its own
    state, because a template emitting ``loading=""`` is a distinct bug from
    one emitting nothing."""
    if raw is None:
        return "auto"
    val = _norm(raw)
    return val if val in allowed else f"invalid:{val or '(empty)'}"


def _positive_int(value: Optional[str]) -> bool:
    if value is None:
        return False
    s = value.strip()
    return s.isdigit() and int(s) > 0


def _reserved(attrs: Dict[str, str]) -> bool:
    """Box reserved: width AND height positive integers, OR an inline
    ``aspect-ratio`` (the W345 L2 / W113 L4 definition)."""
    if _positive_int(attrs.get("width")) and _positive_int(attrs.get("height")):
        return True
    return bool(_ASPECT_INLINE_RE.search(attrs.get("style") or ""))


def _dims(attrs: Dict[str, str]) -> Tuple[str, str]:
    def one(name: str) -> str:
        v = attrs.get(name)
        if v is None:
            return "absent"
        s = v.strip()
        return s if s else "(empty)"
    return one("width"), one("height")


def _ratio(width: str, height: str) -> Optional[float]:
    """Declared aspect ratio, or None when either dim is not a positive
    integer (so no ratio verdict is possible)."""
    if not (_positive_int(width) and _positive_int(height)):
        return None
    return int(width.strip()) / int(height.strip())


def _ratios_agree(a: float, b: float, tol: float) -> bool:
    return abs(a - b) <= tol * max(a, b)


def _asset_key(src: Optional[str], page: Path, root: Path) -> Optional[str]:
    """Resolved local path key, or None when the src cannot be keyed."""
    s = (src or "").strip()
    if not s:
        return None
    low = s.lower()
    if low.startswith(("data:", "blob:", "//", "http:", "https:", "about:")):
        return None
    if s.startswith("/"):
        return None                     # absolute: root-relative, page-blind
    path = s.split("#", 1)[0].split("?", 1)[0]
    if not path:
        return None
    resolved = os.path.normpath(os.path.join(str(page.parent), path))
    try:
        rel = os.path.relpath(resolved, str(root))
    except ValueError:
        return None
    if rel.startswith(".."):
        return None                     # escapes the audited root
    return rel.replace(os.sep, "/")


def audit_page(page: Path, root: Path) -> Dict[str, Any]:
    """One page -> occurrence records (or a read_error record)."""
    rel_page = str(page.relative_to(root)).replace(os.sep, "/")
    collector = _ImgCollector()
    try:
        text = page.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return {"page": rel_page, "error": exc.strerror or str(exc),
                "imgs": []}
    collector.feed(text)
    collector.close()
    records: List[Dict[str, Any]] = []
    rendered = 0
    for img in collector.imgs:
        attrs = img["attrs"]
        src = attrs.get("src")
        rec: Dict[str, Any] = {
            "page": rel_page, "line": img["line"],
            "src": src, "key": _asset_key(src, page, root),
            "loading": _state(attrs.get("loading"), LOADING_OK),
            "decoding": _state(attrs.get("decoding"), DECODING_OK),
            "reserved": _reserved(attrs),
            "width": _dims(attrs)[0], "height": _dims(attrs)[1],
            "inline_aspect_ratio": bool(
                _ASPECT_INLINE_RE.search(attrs.get("style") or "")),
            "dup_attrs": sorted(k for k, n in img["dupes"].items() if n > 1),
            "hidden": img["hidden"], "suppressed": img["suppressed"],
        }
        if img["hidden"] or img["suppressed"]:
            rec["verdict"] = "exempt"    # never in a rendered viewport
            records.append(rec)
            continue
        rendered += 1
        rec["ordinal"] = rendered
        records.append(rec)
    return {"page": rel_page, "imgs": records, "rendered_imgs": rendered}


def summarize(root: Path, fold_imgs: int = DEFAULT_FOLD_IMGS,
              max_occurrences: int = DEFAULT_MAX_OCCURRENCES,
              ratio_tol: float = DEFAULT_RATIO_TOL
              ) -> Dict[str, Any]:
    pages = sorted(p for p in root.rglob("*.html") if p.is_file())
    results = [audit_page(p, root) for p in pages]

    by_key: Dict[str, List[Dict[str, Any]]] = {}
    unresolvable = 0
    imgs_total = 0
    rendered_total = 0
    for res in results:
        rendered_total += res.get("rendered_imgs", 0)
        for rec in res["imgs"]:
            imgs_total += 1
            if rec.get("verdict") == "exempt":
                continue
            if rec["key"] is None:
                unresolvable += 1
                continue
            by_key.setdefault(rec["key"], []).append(rec)

    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    single_occurrence = 0
    multi_occurrence = 0
    over_budget: List[Dict[str, Any]] = []

    for key in sorted(by_key):
        occ = by_key[key]
        if len(occ) == 1:
            single_occurrence += 1
            continue
        multi_occurrence += 1
        if max_occurrences and len(occ) > max_occurrences:
            over_budget.append({"key": key, "occurrences": len(occ)})

        def values(field: str) -> List[str]:
            return sorted({o[field] for o in occ})

        states: Dict[str, Any] = {
            "loading": values("loading"),
            "decoding": values("decoding"),
            "reserved": [str(v) for v in sorted({o["reserved"] for o in occ})],
            "dims": sorted({f"{o['width']}x{o['height']}" for o in occ}),
        }
        sites = sorted({o["page"] for o in occ})
        in_fold = [o for o in occ if o["ordinal"] <= fold_imgs]
        out_fold = [o for o in occ if o["ordinal"] > fold_imgs]
        ratios = [r for r in (_ratio(o["width"], o["height"]) for o in occ)
                  if r is not None]

        base = {
            "key": key, "occurrences": len(occ), "pages": sites,
            "states": states,
            "sites_detail": [
                {"page": o["page"], "line": o["line"], "ordinal": o["ordinal"],
                 "loading": o["loading"], "decoding": o["decoding"],
                 "reserved": o["reserved"], "width": o["width"],
                 "height": o["height"]}
                for o in sorted(occ, key=lambda o: (o["page"], o["line"],
                                                    o["ordinal"]))
            ],
        }
        if len(states["reserved"]) > 1:
            findings.append({"law": "F1", "kind": "box_reservation_drift",
                             **base})
        if len(ratios) >= 2 and not all(
                _ratios_agree(ratios[0], r, ratio_tol) for r in ratios[1:]):
            findings.append({"law": "F2", "kind": "aspect_ratio_drift",
                             "ratios": sorted(round(r, 6) for r in ratios),
                             **base})
        elif len(ratios) < 2 and len(states["dims"]) > 1:
            advisories.append({
                "law": "A7", "kind": "ratio_unverifiable", "key": key,
                "pages": sites, "count": len(occ),
                "detail": ("fewer than two occurrences carry numeric width "
                           "AND height, so no ratio verdict is possible "
                           "(counted, never guessed)"),
            })
        elif len(ratios) >= 2 and len(states["dims"]) > 1:
            advisories.append({
                "law": "A6", "kind": "dimension_scale_drift", "key": key,
                "pages": sites, "count": len(occ),
                "detail": (f"declared sizes differ but ratios agree within "
                           f"{ratio_tol:g}: same reserved shape, different "
                           f"attribute scale (F2 compares ratios, not raw "
                           f"values)"),
            })
        if len(states["loading"]) > 1:
            findings.append({"law": "F3", "kind": "loading_policy_drift",
                             **base})
        if len(states["decoding"]) > 1:
            findings.append({"law": "F4", "kind": "decoding_policy_drift",
                             **base})
        if in_fold and out_fold and (len(states["loading"]) > 1
                                     or len(states["decoding"]) > 1):
            advisories.append({
                "law": "A1", "kind": "hero_zone_override", "key": key,
                "pages": sites,
                "detail": ("asset occurs both inside and past the above-fold "
                           f"zone (fold-imgs={fold_imgs}); an eager state in "
                           "the hero zone is the deliberate LCP carve-out "
                           "W438 R1 encodes — verify the drift is intentional"),
            })
        ratio_drift = len(ratios) >= 2 and not all(
            _ratios_agree(ratios[0], r, ratio_tol) for r in ratios[1:])
        if len(sites) == 1 and (len(states["reserved"]) > 1
                                or len(states["dims"]) > 1
                                or ratio_drift
                                or len(states["loading"]) > 1
                                or len(states["decoding"]) > 1):
            advisories.append({
                "law": "A2", "kind": "drift_in_single_page", "key": key,
                "pages": sites,
                "detail": ("all conflicting occurrences live on one page — a "
                           "same-page template loop bug, narrower blast "
                           "radius than cross-page drift"),
            })

    if unresolvable:
        advisories.append({
            "law": "A3", "kind": "unresolvable_src", "key": None,
            "pages": [], "count": unresolvable,
            "detail": ("imgs whose src is data:/blob:/remote/absolute/empty: "
                       "no asset key, so no drift verdict is possible "
                       "(counted, never guessed)"),
        })
    if single_occurrence:
        advisories.append({
            "law": "A4", "kind": "single_occurrence_asset", "key": None,
            "pages": [], "count": single_occurrence,
            "detail": ("keyed assets occurring exactly once: this axis is "
                       "silent for them by construction"),
        })
    read_errors = [r["page"] for r in results if "error" in r]
    for page_name in read_errors:
        advisories.append({
            "law": "A5", "kind": "read_error", "key": None, "pages": [page_name],
            "detail": "page could not be read; counted and skipped",
        })

    findings.sort(key=lambda f: (f["key"], f["law"]))
    advisories.sort(key=lambda a: (a["law"], a["key"] or "", a["pages"]))
    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    adv_by_law: Dict[str, int] = {}
    for a in advisories:
        adv_by_law[a["law"]] = adv_by_law.get(a["law"], 0) + 1

    return {
        "schema": SCHEMA,
        "root": str(root),
        "fold_imgs": fold_imgs,
        "max_occurrences": max_occurrences,
        "ratio_tol": ratio_tol,
        "summary": {
            "pages": len(pages),
            "pages_read_error": len(read_errors),
            "imgs_checked": imgs_total,
            "rendered_imgs": rendered_total,
            "keyed_assets": len(by_key),
            "single_occurrence_assets": single_occurrence,
            "multi_occurrence_assets": multi_occurrence,
            "unresolvable_src_imgs": unresolvable,
            "over_budget_assets": len(over_budget),
            "findings": len(findings),
            "advisories": len(advisories),
            "by_law": dict(sorted(by_law.items())),
            "advisories_by_law": dict(sorted(adv_by_law.items())),
            "clean": not findings,
        },
        "findings": findings,
        "advisories": advisories,
        "over_budget": sorted(over_budget, key=lambda o: o["key"]),
        "ownership_note": (
            "This CLI compares occurrences of ONE asset against each other. It "
            "never judges whether loading=lazy / decoding=async / "
            "width+height are present on an individual image: that is owned by "
            "check_img_lazy_cls.py (W345), check_img_lazy_loading.py (W100), "
            "check_img_loading_attrs.py (W113), "
            "img_lazy_loading_audit_cli.py (W438), check_img_lazy_policy.py "
            "(W200) and tools/cls_dimension_lint.py (W350)."),
    }


def render_md(payload: Dict[str, Any], title: str) -> str:
    s = payload["summary"]
    lines = [f"# {title}", "",
             f"- schema: `{payload['schema']}`",
             f"- root: `{payload['root']}`  fold-imgs: {payload['fold_imgs']}"
             f"  max-occurrences: {payload['max_occurrences'] or 'unlimited'}"
             f"  ratio-tol: {payload['ratio_tol']:g}",
             f"- pages: {s['pages']} (read errors: {s['pages_read_error']})"
             f"  imgs checked: {s['imgs_checked']}"
             f"  rendered: {s['rendered_imgs']}",
             f"- keyed assets: {s['keyed_assets']}"
             f"  multi-occurrence: {s['multi_occurrence_assets']}"
             f"  single-occurrence: {s['single_occurrence_assets']}"
             f"  unresolvable src imgs: {s['unresolvable_src_imgs']}",
             f"- findings: {s['findings']}  by_law: "
             f"{json.dumps(s['by_law'], sort_keys=True)}",
             f"- advisories: {s['advisories']}  by_law: "
             f"{json.dumps(s['advisories_by_law'], sort_keys=True)}",
             f"- verdict: {'CLEAN' if s['clean'] else 'FINDINGS'}", ""]
    if payload["findings"]:
        lines += ["## Findings", "",
                  "|key|law|kind|occurrences|pages|states|",
                  "|---|---|---|---|---|---|"]
        for f in payload["findings"]:
            lines.append(
                f"|{f['key']}|{f['law']}|{f['kind']}|{f['occurrences']}"
                f"|{', '.join(f['pages'])}"
                f"|`{json.dumps(f['states'], sort_keys=True)}`|")
        lines.append("")
        lines += ["## Occurrence detail", ""]
        for f in payload["findings"]:
            lines.append(f"### {f['law']} {f['kind']} — `{f['key']}`")
            lines.append("")
            lines.append("|page|line|ordinal|loading|decoding|reserved|"
                         "width|height|")
            lines.append("|---|---|---|---|---|---|---|---|")
            for d in f["sites_detail"]:
                lines.append(
                    f"|{d['page']}|{d['line']}|{d['ordinal']}|{d['loading']}"
                    f"|{d['decoding']}|{d['reserved']}|{d['width']}"
                    f"|{d['height']}|")
            lines.append("")
    if payload["advisories"]:
        lines += ["## Advisories (rc-neutral)", "",
                  "|law|kind|key|pages|count|detail|", "|---|---|---|---|---|---|"]
        for a in payload["advisories"]:
            lines.append(
                f"|{a['law']}|{a['kind']}|{a.get('key') or '-'}"
                f"|{', '.join(a['pages']) or '-'}|{a.get('count', '-')}"
                f"|{a['detail']}|")
        lines.append("")
    if payload["over_budget"]:
        lines += ["## Over --max-occurrences budget", "",
                  "|key|occurrences|", "|---|---|---|"]
        for o in payload["over_budget"]:
            lines.append(f"|{o['key']}|{o['occurrences']}|")
        lines.append("")
    lines += [payload["ownership_note"], ""]
    return "\n".join(lines)


def _atomic_write(path: Path, text: str) -> None:
    # Never create a directory: a missing parent is an input law, not a
    # crash (the --json stdout receipt owns the "no dirs, ever" contract).
    if not path.parent.is_dir():
        raise OSError(f"output directory does not exist: {path.parent}")
    fd, tmp = tempfile.mkstemp(dir=str(path.parent),
                               prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, str(path))
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def _inputlaw(msg: str) -> int:
    print(f"img-asset-policy-drift InputLaw: {msg}", file=sys.stderr)
    return 2


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default="site",
                    help="HTML root to scan recursively (default: site)")
    ap.add_argument("--fold-imgs", type=int, default=DEFAULT_FOLD_IMGS,
                    help="rendered imgs per page treated as the above-fold "
                         "zone (default: 3, the W100/W438 convention)")
    ap.add_argument("--max-occurrences", type=int,
                    default=DEFAULT_MAX_OCCURRENCES,
                    help="rc 3 when an asset occurs more often than this "
                         "(default: 0 = unlimited)")
    ap.add_argument("--ratio-tol", type=float, default=DEFAULT_RATIO_TOL,
                    help="relative aspect-ratio tolerance for F2 "
                         "(default: 0.01)")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="promote advisories to rc 1")
    ap.add_argument("--md-out", default=None,
                    help="write the Markdown report here (default: stdout)")
    ap.add_argument("--json-out", default=None, help="write the JSON payload")
    ap.add_argument("--json", action="store_true",
                    help="print the JSON receipt to stdout instead of MD")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.exists():
        return _inputlaw(f"root missing: {root}")
    if not root.is_dir():
        return _inputlaw(f"root not a directory: {root}")
    if args.fold_imgs < 0:
        return _inputlaw(f"fold-imgs must be >= 0: {args.fold_imgs}")
    if not (0.0 <= args.ratio_tol < 1.0):
        return _inputlaw(f"ratio-tol must be in [0, 1): {args.ratio_tol}")
    if 0 < args.max_occurrences < 2:
        return _inputlaw("max-occurrences must be 0 (unlimited) or >= 2: "
                         f"{args.max_occurrences}")

    payload = summarize(root, args.fold_imgs, args.max_occurrences,
                        args.ratio_tol)
    if payload["summary"]["pages"] == 0:
        return _inputlaw(f"zero HTML pages under {root}")

    s = payload["summary"]
    md = render_md(payload, "Img asset-keyed policy drift audit")
    # Output dirs are NEVER created (a missing parent is an input law, rc 2).
    for flag, target in (("--md-out", args.md_out),
                         ("--json-out", args.json_out)):
        if target and not Path(target).parent.is_dir():
            return _inputlaw(f"{flag} directory does not exist: "
                             f"{Path(target).parent}")
    try:
        if args.json:
            print(json.dumps(payload, indent=1, sort_keys=True))
        elif args.md_out:
            _atomic_write(Path(args.md_out), md)
        else:
            print(md)
        if args.json_out:
            _atomic_write(Path(args.json_out),
                          json.dumps(payload, indent=1, sort_keys=True) + "\n")
    except OSError as exc:
        return _inputlaw(f"cannot write report: {exc}")

    # --json owns stdout: the human one-liner goes to stderr so a consumer
    # piping the receipt into json.load() never chokes on it.
    stream = sys.stderr if args.json else sys.stdout
    print(f"img-asset-policy-drift: pages={s['pages']} imgs={s['imgs_checked']}"
          f" keyed_assets={s['keyed_assets']}"
          f" multi={s['multi_occurrence_assets']}"
          f" findings={s['findings']}"
          f" by_law={json.dumps(s['by_law'], sort_keys=True)}"
          f" advisories={s['advisories']}", file=stream)
    if s["over_budget_assets"]:
        print(f"img-asset-policy-drift: {s['over_budget_assets']} asset(s) "
              f"over --max-occurrences={args.max_occurrences}", file=sys.stderr)
        return 3
    if s["findings"]:
        return 1
    if args.strict_advisories and s["advisories"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
