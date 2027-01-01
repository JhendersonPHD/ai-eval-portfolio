"""image_lazy_attr_chk.py — image/iframe loading-attribute CI gate (mm2 W550).

Pure stdlib, offline, deterministic (no clock, no filesystem, no network).
Input markup -> JSON report ``{"schema": "l3-portfolio/image-lazy-attr-chk/v1",
"imgs": N, "findings": [{"code","severity","line","element","id","message"}],
"counts": {...}, "ok": bool}`` — the ``*_chk`` shape the lane's CI consumes
(same as ``font_weight_pair_chk`` / ``svg_aria_label_chk``), where ``ok``
means zero ERROR-severity findings.

WHY A NEW MODULE (incumbents read first; all stay in force). The lane ships
four image-loading auditors under ``scripts/``, and every *single-page,
single-axis* law is owned there:

  * ``check_img_lazy_cls.py``       — below-fold lazy + box PRESENCE only.
  * ``check_img_lazy_loading.py``   — strict below-fold lazy + async-decode.
  * ``check_img_loading_attrs.py``  — attribute VALUE legality + box truth
    against real raster bytes.
  * ``check_img_lazy_policy.py``    — eager below-fold BYTE-DEBT budgets.

None of them encode the CONTEXT laws that decide what "below the fold"
means without a browser, and none cross-check the loading attribute family
against each other. This gate owns exactly those, in the JSON shape the
other four (text/MD CLIs) do not emit:

  1. HERO AWARENESS — the first ``<img>`` inside a ``<header>``/``<figure>``/
     element whose class contains ``hero``/``lcp`` is an above-the-fold
     candidate regardless of document position: lazy-loading the LCP
     resource delays LCP (Chrome modern-web-guidance
     https://developer.chrome.com/docs/modern-web-guidance/guides/performance/optimize-image-priority
     "Never use loading='lazy' on the LCP image"; Lighthouse
     ``lcp-lazy-loaded``). A count-fold rule alone misses a hero that
     renders at position 4.
  2. PRIORITY CONTRADICTION — ``loading="lazy"`` together with
     ``fetchpriority="high"`` is self-conflicting: the attribute defers the
     request while the hint asks to prioritise it. MDN fetch-priority:
     hinting high on a lazy resource is pointless at best
     https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/fetchpriority
     and web.dev recommends ``fetchpriority="high"`` only on eager
     above-fold images https://web.dev/articles/fetchpriority.
  3. LAZY-BUT-UNRESERVED — every ``loading="lazy"`` image MUST still ship
     numeric width+height: lazy images enter layout at scroll time, so an
     unreserved box shifts content exactly when the user scrolls (CLS).
     web.dev: https://web.dev/articles/optimize-cls and
     https://web.dev/articles/prevent-layout-shift.
  4. LAZY-EMPTY-SRC — ``loading="lazy"`` on an image with an empty/missing
     ``src`` (and no ``srcset``) is dead markup: nothing to defer, and
     lazy skips the browser's 1px-transparent placeholder logic.
  5. IFRAME POLICY — ``<iframe>`` also takes ``loading`` (MDN
     https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/iframe#loading)
     but ONLY accepts ``lazy``/``eager``/empty(auto) — ``lazy`` is
     ignored on iframes that are in the critical path per-frame, and,
     unlike ``<img>``, no width/height CLS law is checked here because
     embeds usually size via CSS; the gate only flags missing-value and
     illegal-value cases for iframes.
  6. VALUE LEGALITY (kept minimal to avoid duplicating W113):
     ``loading`` keyword set is exactly {eager, lazy, ""} per HTML
     https://html.spec.whatwg.org/multipage/urls-and-fetching.html#lazy-loading-attributes;
     anything else (``"LAZY "`` with bad case is fine — keyword-matched
     ASCII case-insensitively — but ``"defer"``/``"true"`` is a typo and
     silently falls back to eager). Typo values are ERROR, not warning.

Fold model (documented limitation, same stance as W100): static and
deterministic — no browser, no computed layout. ABOVE-the-fold = the first
``fold_imgs`` ``<img>`` elements per page (default 3, the lane convention)
UNION every hero-context image (law 1). Everything else is below. Height
estimation is deliberately absent: it needs layout and would make results
irreproducible offline.

API (pure functions; the CI caller owns file traversal):
  * ``scan_media(markup)``          -> element records in document order
  * ``findings_for_media(records,*,fold_imgs,census_only)`` -> findings
  * ``check_images(markup,*,source,fold_imgs)`` -> full report dict
  * ``check_html(html, **kw)``      -> script/style-blanked check_images
  * ``format_findings(report)``     -> CI log lines
"""

from __future__ import annotations

import html
import json
import re
from html.parser import HTMLParser

SCHEMA = "l3-portfolio/image-lazy-attr-chk/v1"

#: codes whose severity is "error"; anything absent is a warning.
ERROR_CODES = frozenset({
    "IL01_below_fold_missing_lazy",
    "IL02_lazy_on_hero",
    "IL03_priority_contradiction",
    "IL04_lazy_unreserved",
    "IL05_bad_loading_value",
    "IL06_lazy_empty_src",
})

#: <img> loading keyword set, HTML spec (case-insensitive).
IMG_LOADING_KEYWORDS = frozenset({"eager", "lazy", ""})
#: <iframe> loading keyword set, same spec; iframe has no 'eager is
#: default-by-attribute-missing' distinction we police.
IFRAME_LOADING_KEYWORDS = frozenset({"lazy", "eager", ""})
#: fetchpriority keyword set (MDN).
FETCH_PRIORITY_KEYWORDS = frozenset({"high", "low", "auto", ""})

#: class/id tokens that mark an element as above-the-fold context.
_HERO_TOKEN_RE = re.compile(r"(?:^|[\s_-])(hero|lcp|above[-_]?the[-_]?fold|banner)(?:$|[\s_-])",
                            re.IGNORECASE)

# numeric dimension per HTML: optional sign-free integer/float, optional
# px unit. Percentages/reserved words are NOT dimensions for CLS law.
_DIM_RE = re.compile(r"^\d+(?:\.\d+)?(?:px)?$", re.IGNORECASE)

# width/height can also be *implied* by an inline style attribute.
_STYLE_DIM_RE = re.compile(
    r"(?<![-a-z])(width|height)\s*:\s*([^;\"']+)")


def _num(value: str | None) -> float | None:
    """Parse a dimension value to float px, or None if not numeric."""
    if value is None:
        return None
    v = value.strip()
    if not _DIM_RE.match(v):
        return None
    return float(v[:-2] if v.lower().endswith("px") else v)


def _style_dims(style: str | None) -> tuple[float | None, float | None]:
    """width/height from an inline style attribute (first wins)."""
    w = h = None
    if not style:
        return None, None
    for m in _STYLE_DIM_RE.finditer(style):
        val = _num(m.group(2))
        if m.group(1).lower() == "width" and w is None:
            w = val
        elif m.group(1).lower() == "height" and h is None:
            h = val
    return w, h


class _MediaCollector(HTMLParser):
    """Collect <img> / <iframe> elements with hero-context + fold position.

    Tracks a small ancestor context stack so ``class`` on <header> /
    <figure> / hero-named containers marks descendant imgs as above-fold.
    Void elements never push. <script>/<style> bodies are skipped here too
    (blanking lives in check_html for line fidelity; this is defence in
    depth against direct check_images calls on raw pages).
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.records: list[dict] = []
        self._stack: list[tuple[str, bool]] = []  # (tag, in_hero_context)
        self._skip_depth = 0
        self._img_seq = 0

    def _in_hero(self) -> bool:
        return any(flag for _, flag in self._stack)

    @staticmethod
    def _is_hero(attrs: dict) -> bool:
        blob = f" {attrs.get('class') or ''} {attrs.get('id') or ''} "
        return bool(_HERO_TOKEN_RE.search(blob))

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style") and self._skip_depth == 0:
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        adict = {k.lower(): ("" if v is None else v) for k, v in attrs}
        hero_here = tag == "header" or self._is_hero(adict)
        if tag in ("img", "iframe"):
            self._img_seq += 1
            self.records.append({
                "element": tag,
                "line": self.getpos()[0],
                "index": self._img_seq - 1,
                "attrs": adict,
                "hero": hero_here or self._in_hero(),
            })
            # img/iframe are void in HTML; never push onto the stack
        elif tag not in _VOID:
            self._stack.append((tag, hero_here))

    def handle_startendtag(self, tag, attrs):
        if self._skip_depth:
            return
        adict = {k.lower(): ("" if v is None else v) for k, v in attrs}
        if tag in ("img", "iframe"):
            self._img_seq += 1
            self.records.append({
                "element": tag,
                "line": self.getpos()[0],
                "index": self._img_seq - 1,
                "attrs": adict,
                "hero": tag == "header" or self._is_hero(adict)
                or self._in_hero(),
            })

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._skip_depth = max(0, self._skip_depth - 1)
            return
        if self._skip_depth:
            return
        if tag in _VOID:
            return
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i][0] == tag:
                del self._stack[i:]
                break


_VOID = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
})


def scan_media(markup: str) -> list[dict]:
    """All <img>/<iframe> elements in document order with context flags.

    ``index`` counts media elements only (not tags generally); ``hero`` is
    True when the element or an ancestor is <header> or carries a
    hero/lcp/banner/above-the-fold class or id token (law 1).
    """
    collector = _MediaCollector()
    collector.feed(markup)
    collector.close()
    return collector.records


def _sev(code: str) -> str:
    return "error" if code in ERROR_CODES else "warning"


def _finding(code: str, rec: dict, element_id: str, message: str) -> dict:
    return {"_k": (rec["index"], code), "code": code,
            "severity": _sev(code), "line": rec["line"],
            "element": rec["element"], "id": element_id, "message": message}


def findings_for_media(records: list[dict], *, fold_imgs: int = 3,
                       census_only: bool = False) -> list[dict]:
    """Loading-attribute law findings over pre-scanned media records.

    Above-the-fold = first ``fold_imgs`` images per document order UNION
    every ``hero`` image; ``<iframe>`` never consumes a fold slot (embeds
    are not LCP candidates for this static model). ``census_only`` keeps
    law 5 (illegal loading values, which are never layout, only bugs)
    while dropping laws 1-4/6 (all fold-dependent or CLS-dependent).
    """
    findings: list[dict] = []
    img_seen = 0
    n = 0
    for rec in records:
        attrs = rec["attrs"]
        tag = rec["element"]
        raw_id = attrs.get("id") or attrs.get("src") or ""
        element_id = (html.unescape(raw_id).strip() or f"{tag}#{n}")[:80]
        n += 1
        loading = attrs.get("loading")
        low = loading.lower().strip() if loading is not None else None
        is_img = tag == "img"
        if is_img:
            above = rec["hero"] or img_seen < fold_imgs
            img_seen += 1
        else:
            above = rec["hero"]

        # law 5 first: value legality is context-free and always kept.
        if loading is not None:
            ok_words = (IMG_LOADING_KEYWORDS if is_img
                        else IFRAME_LOADING_KEYWORDS)
            if low not in ok_words:
                findings.append(_finding(
                    "IL05_bad_loading_value", rec, element_id,
                    f'loading="{loading}" is not a valid {tag} keyword '
                    f"({', '.join(sorted(w or 'auto(empty)' for w in ok_words))})"
                    " — the browser falls back to auto/eager and the "
                    "author intent is silently lost"))
                low = None  # typo value is treated as missing below

        if census_only:
            continue

        # law 2: lazy on hero (img or iframe embed in header both hurt LCP).
        if low == "lazy" and rec["hero"]:
            findings.append(_finding(
                "IL02_lazy_on_hero", rec, element_id,
                'loading="lazy" on a hero/header-context image delays the '
                "LCP resource (Chrome modern-web-guidance: never lazy-load "
                "the LCP image); drop the attribute or use fetchpriority="
                '"high"'))

        # law 1: below-fold img without explicit lazy. data: URIs are
        # already inside the document bytes — nothing to defer — so lazy
        # on them buys no bandwidth (exempt; IL04 still guards the box).
        if is_img and not above:
            src0 = html.unescape(attrs.get("src") or "").strip().lower()
            if not src0.startswith("data:") and (low is None
                                                 or low == "eager"):
                cause = (f"declares loading={loading!r}" if low == "eager"
                         else "has no loading attribute")
                findings.append(_finding(
                    "IL01_below_fold_missing_lazy", rec, element_id,
                    f"below-fold img (position {img_seen}, "
                    f"fold={fold_imgs}) {cause}; set loading=\"lazy\" so "
                    "the browser defers the off-screen fetch"))

        # law 3: lazy + fetchpriority=high contradiction.
        fp = attrs.get("fetchpriority")
        if low == "lazy" and fp is not None \
                and fp.lower().strip() == "high":
            findings.append(_finding(
                "IL03_priority_contradiction", rec, element_id,
                'loading="lazy" with fetchpriority="high" contradicts '
                "itself: lazy defers the request, the hint asks to rank it "
                "first; high is only meaningful on eager above-fold images"))

        # law 4: lazy img must still reserve width+height (attribute or
        # inline style both count; percentage width without height does not).
        if is_img and low == "lazy":
            w = _num(attrs.get("width"))
            h = _num(attrs.get("height"))
            sw, sh = _style_dims(attrs.get("style"))
            if w is None:
                w = sw
            if h is None:
                h = sh
            if w is None or h is None:
                missing = " and ".join(
                    nm for nm, val in (("width", w), ("height", h))
                    if val is None)
                findings.append(_finding(
                    "IL04_lazy_unreserved", rec, element_id,
                    f'loading="lazy" without numeric {missing}: the lazy '
                    "box has no reserved size, so content shifts exactly "
                    "when the image enters layout at scroll time (CLS); "
                    "set width+height attributes (web.dev: prevent-layout-"
                    "shift)"))

        # law 6: lazy on empty src with no srcset is dead markup.
        if is_img and low == "lazy":
            src = html.unescape(attrs.get("src") or "").strip()
            srcset = html.unescape(attrs.get("srcset") or "").strip()
            if not src and not srcset:
                findings.append(_finding(
                    "IL06_lazy_empty_src", rec, element_id,
                    'loading="lazy" on an img with no src and no srcset '
                    "defers nothing; drop the attribute or fill in the "
                    "source (empty src also reloads the page URL in "
                    "WebKit)"))

    findings.sort(key=lambda f: f["_k"])
    for f in findings:
        del f["_k"]
    return findings


def check_images(markup: str, *, source: str = "<page>",
                 fold_imgs: int = 3, census_only: bool = False) -> dict:
    """Full report: media census + loading-attribute findings + counts.

    ``ok`` is errors-only; warnings never block CI. Deterministic: no
    clock, no filesystem.
    """
    records = scan_media(markup)
    findings = findings_for_media(records, fold_imgs=fold_imgs,
                                  census_only=census_only)
    errors = sum(1 for f in findings if f["severity"] == "error")
    imgs = sum(1 for r in records if r["element"] == "img")
    return {
        "schema": SCHEMA,
        "source": source,
        "imgs": imgs,
        "iframes": len(records) - imgs,
        "heroes": sum(1 for r in records if r["hero"]),
        "fold_imgs": fold_imgs,
        "census_only": census_only,
        "census": [{"element": r["element"], "line": r["line"],
                    "id": (r["attrs"].get("id")
                           or r["attrs"].get("src") or "")[:80],
                    "loading": r["attrs"].get("loading"),
                    "hero": r["hero"]} for r in records],
        "findings": findings,
        "counts": {"imgs": imgs, "iframes": len(records) - imgs,
                   "errors": errors,
                   "warnings": len(findings) - errors},
        "ok": errors == 0,
    }


_BLANK_BLOCK_RE = re.compile(
    r"<(script|style)\b[^>]*>.*?</\1\s*>", re.IGNORECASE | re.DOTALL)


def _blank(m: "re.Match[str]") -> str:
    return "\n" * m.group(0).count("\n")


def check_html(html: str, *, source: str = "<page>",
               fold_imgs: int = 3, census_only: bool = False) -> dict:
    """check_images over a full page with <script>/<style> bodies blanked.

    An ``<img ...>`` inside a JS template string is not a real element
    until the script runs (same law as svg_aria_label_chk W549); newlines
    are preserved so census lines stay true.
    """
    markup = _BLANK_BLOCK_RE.sub(_blank, html)
    return check_images(markup, source=source, fold_imgs=fold_imgs,
                        census_only=census_only)


def format_findings(report: dict) -> list[str]:
    """One line per finding, in report order (CI log shape)."""
    return [
        f"{f['element']} L{f['line']} {f['code']} [{f['severity']}] "
        f"{f['id']}: {f['message']}"
        for f in report["findings"]
    ]


__all__ = ["SCHEMA", "ERROR_CODES", "IMG_LOADING_KEYWORDS",
           "IFRAME_LOADING_KEYWORDS", "scan_media", "findings_for_media",
           "check_images", "check_html", "format_findings"]


if __name__ == "__main__":  # pragma: no cover - convenience only
    import argparse
    from pathlib import Path

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--path", required=True, type=Path)
    ap.add_argument("--fold-imgs", type=int, default=3)
    ap.add_argument("--census-only", action="store_true")
    args = ap.parse_args()
    rep = check_html(args.path.read_text(encoding="utf-8",
                                         errors="replace"),
                     source=str(args.path), fold_imgs=args.fold_imgs,
                     census_only=args.census_only)
    for line in format_findings(rep):
        print(line)
    print(json.dumps({k: rep[k] for k in ("schema", "source", "counts",
                                          "ok")}))
    raise SystemExit(0 if rep["ok"] else 1)
