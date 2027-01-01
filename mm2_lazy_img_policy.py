"""mm2_lazy_img_policy.py — above-fold image loading POLICY audit (mm2 W556).

Pure stdlib, offline, deterministic (no clock, no filesystem in the law
functions, no network). Input markup -> JSON report
``{"schema": "l3-portfolio/mm2-lazy-img-policy/v1", "source", "imgs",
"roles", "findings": [{"code","severity","line","element","id","message"}],
"counts": {...}, "policy": {"hero_eager_ok","thumbs_lazy_ok"}, "ok": bool}``
where ``ok`` means zero ERROR-severity findings.

WHY A NEW MODULE (incumbents read first; all stay in force). The lane ships
seven image-loading auditors and every *per-element attribute* law is owned
there:

  * ``image_lazy_attr_chk.py`` (W550)   — IL01-IL06 context laws: hero lazy,
    below-fold missing lazy, lazy+fp contradiction, unreserved lazy box,
    bad value, lazy-empty-src.
  * ``tools/check_image_hints.py`` (W360) — I1 hero lazy, I2 missing
    decoding=async, I3 hero fetchpriority=high missing.
  * ``scripts/check_img_fetchpriority_w958.py`` — at most ONE
    fetchpriority="high" per page.
  * ``tools/portfolio_lazy_img_cli.py`` (W387) — does the declared hint
    actually reach the browser (hint validity/reachability).
  * ``scripts/check_img_lazy_cls.py`` / ``check_img_lazy_loading.py``
    (W100) / ``check_img_loading_attrs.py`` (W113) /
    ``check_img_lazy_policy.py`` — legacy fold-count laws + byte-debt.

None of them ask the ROLE question the mission names — "hero images stay
eager while OFFSCREEN THUMBS use lazy loading" — as one reconciled policy.
The incumbents treat "above the fold" as a pure count rule (first N <img>
per page). That count rule misclassifies the two shapes the portfolio
actually ships: a thumbnail strip/gallery that sits at document position 1-3
(audit grids put them there) is counted "above fold" so its lazy attribute
is invisible to the fold laws, and a hero declared at position 4+ inside a
``<header>`` is only rescued per-law, never reported as a page-level policy
verdict. THIS module owns exactly:

  1. ROLE CLASSIFICATION — every <img> is hero (self or ancestor carries a
     hero/lcp/banner/above-the-fold token, or sits in <header>), thumb
     (self or ancestor carries a thumb/thumbnail/preview/gallery/carousel/
     avatar/mini token), or content. Hero wins ties: a preview rendered
     inside the LCP banner is above the fold whatever its class says.
  2. MM01_lazy_hero (ERROR) — a hero-role img declares loading="lazy";
     the LCP resource must load eagerly (Chrome modern-web-guidance:
     https://developer.chrome.com/docs/modern-web-guidance/guides/performance/optimize-image-priority
     "Never use loading='lazy' on the LCP image"; Lighthouse
     ``lcp-lazy-loaded``).
  3. MM02_offscreen_thumb_not_lazy (ERROR) — a thumb-role img PAST the
     count-fold declares no lazy loading while having a deferrable URL:
     offscreen thumbs are the canonical lazy case (web.dev
     https://web.dev/articles/design-loading-attribute-lazy-images;
     HTML spec lazy-loading attribute
     https://html.spec.whatwg.org/multipage/urls-and-fetching.html#lazy-loading-attributes).
     data: URIs and src-less/placeholder imgs are exempt (nothing to
     defer; same exemption stance as sibling IL01).
  4. MM03_fold_thumb_not_lazy (WARNING) — a thumb-role img INSIDE the
     count-fold without lazy: the count model claims it is visible, but
     role+count disagree and only the author can settle it (e.g. the
     first tile of a hero gallery genuinely is above the fold).
  5. MM04_explicit_eager_offscreen (WARNING) — a content img below the
     fold declaring loading="eager" ON PURPOSE: eager is the attribute
     *default*, so writing it forces the fetch the author could defer
     (MDN https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/loading).
     Oversights (attribute simply missing) stay owned by sibling IL01;
     this law is only the deliberate anti-pattern.
  6. MM05_unmarked_hero_page (WARNING) — the page ships images but no
     element or container carries a hero token, so hero vs thumb
     reconciliation falls back to the count model alone (every fold-aware
     law becomes a guess for this page).
  7. MM06_bad_loading_value (ERROR) — loading outside {eager, lazy,
    ""} silently falls back to eager/auto; the author's intent is lost.
    Complements sibling IL05 (which gates the attribute family
    cross-checks) — here an invalid value is also *treated as missing*
    for the MM02-MM04 laws so a typo cannot mask a policy hole.

Fold model: static and deterministic, same convention as every sibling —
no browser, no computed layout; above-fold = first ``fold_imgs`` <img>
elements in document order UNION every hero-role img. Height estimation is
deliberately absent; it needs layout and would make results irreproducible.

API (pure functions; the CI caller owns file traversal):
  * ``scan_images(markup)``                -> role-classed img records
  * ``policy_findings(records,*,fold_imgs)`` -> findings, document order
  * ``check_html(markup,*,source,fold_imgs)`` -> full report dict
  * ``format_report(report)``              -> CI log lines
"""

from __future__ import annotations

import html
import json
import re
import sys
from html.parser import HTMLParser

SCHEMA = "l3-portfolio/mm2-lazy-img-policy/v1"

#: lane convention: the first N <img> elements are counted above the fold.
DEFAULT_FOLD_IMGS = 3

#: codes whose severity is "error"; anything absent is a warning.
ERROR_CODES = frozenset({
    "MM01_lazy_hero",
    "MM02_offscreen_thumb_not_lazy",
    "MM06_bad_loading_value",
})

#: <img> loading keyword set, HTML spec (ASCII case-insensitive).
LOADING_KEYWORDS = frozenset({"eager", "lazy", ""})

#: class/id tokens that mark an element as the LCP hero region.
_HERO_RE = re.compile(
    r"(?:^|[\s_-])(hero|lcp|banner|above[-_]?the[-_]?fold)(?:$|[\s_-])",
    re.IGNORECASE)

#: class/id tokens that mark an element as a thumbnail / gallery region.
_THUMB_RE = re.compile(
    r"(?:^|[\s_-])(thumbs?|thumbnails?|previews?|gallery|carousel"
    r"|avatars?|minis?)(?:$|[\s_-])",
    re.IGNORECASE)

_VOID = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
})


class LazyPolicyError(ValueError):
    pass


def _blob(attrs: dict) -> str:
    return f" {attrs.get('class') or ''} {attrs.get('id') or ''} "


def _primary_url(attrs: dict) -> str:
    """The URL whose fetch the loading attribute would defer ('' if none)."""
    src = html.unescape(attrs.get("src") or "").strip().lower()
    if src:
        return src
    srcset = html.unescape(attrs.get("srcset") or "").strip()
    if not srcset:
        return ""
    first = srcset.split(",")[0].strip()
    return first.split()[0].lower() if first else ""


class _ImgCollector:
    """HTMLParser walk collecting <img> records with role classification.

    html.parser runs in CDATA mode inside <script>/<style>, so tags written
    in JS strings never fire here. The ancestor stack carries hero/thumb
    flags so a wrapper's class reaches its imgs.
    """

    def __init__(self) -> None:
        self.parser = _Parser(self)
        self.records: list[dict] = []
        self._stack: list[tuple[str, bool, bool]] = []
        self._seq = 0

    def _anc(self) -> tuple[bool, bool]:
        hero = any(h for _, h, _ in self._stack)
        thumb = any(t for _, _, t in self._stack)
        return hero, thumb

    def _emit(self, tag: str, attrs: list) -> None:
        adict = {k.lower(): ("" if v is None else v) for k, v in attrs}
        blob = _blob(adict)
        self_hero = tag == "header" or bool(_HERO_RE.search(blob))
        self_thumb = bool(_THUMB_RE.search(blob))
        anc_hero, anc_thumb = self._anc()
        hero = self_hero or anc_hero
        role = "hero" if hero else ("thumb" if (self_thumb or anc_thumb)
                                    else "content")
        raw = adict.get("loading")
        low = raw.lower().strip() if raw is not None else None
        url = _primary_url(adict)
        line = self.parser.getpos()[0]
        self.records.append({
            "element": "img",
            "line": line,
            "index": self._seq,
            "attrs": adict,
            "role": role,
            "raw_loading": raw,
            "loading": low,
            "url": url,
            "deferrable": bool(url) and not url.startswith("data:"),
            "id": (html.unescape(adict.get("id") or adict.get("src") or "")
                   .strip() or f"img#{self._seq}")[:80],
        })
        self._seq += 1

    def start(self, tag, attrs, selfclosing: bool) -> None:
        if tag == "img":
            self._emit(tag, attrs)
            return
        if tag in _VOID or selfclosing:
            return
        adict = {k.lower(): ("" if v is None else v) for k, v in attrs}
        blob = _blob(adict)
        self._stack.append((tag, tag == "header" or bool(_HERO_RE.search(blob)),
                            bool(_THUMB_RE.search(blob))))

    def end(self, tag: str) -> None:
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i][0] == tag:
                del self._stack[i:]
                break


class _Parser(HTMLParser):
    """Thin bridge: forwards tag events into the collector."""

    def __init__(self, collector: "_ImgCollector") -> None:
        super().__init__(convert_charrefs=True)
        self._c = collector

    def handle_starttag(self, tag, attrs):
        self._c.start(tag, attrs, False)

    def handle_startendtag(self, tag, attrs):
        self._c.start(tag, attrs, True)

    def handle_endtag(self, tag):
        self._c.end(tag)


def scan_images(markup: str) -> list[dict]:
    """Every <img> in document order: {index,line,attrs,role,loading,...}.

    ``role`` is "hero" | "thumb" | "content" per the classification law in
    the module docstring; ``deferrable`` means there is a real (non-data:)
    URL whose fetch lazy loading could postpone.
    """
    if not isinstance(markup, str):
        raise TypeError(f"markup must be str, got {type(markup).__name__}")
    collector = _ImgCollector()
    collector.parser.feed(markup)
    collector.parser.close()
    return collector.records


def _finding(code: str, rec: dict, message: str) -> dict:
    return {"_k": (rec["index"], code), "code": code,
            "severity": "error" if code in ERROR_CODES else "warning",
            "line": rec["line"], "element": rec["element"],
            "id": rec["id"], "message": message}


def policy_findings(records: list[dict], *,
                    fold_imgs: int = DEFAULT_FOLD_IMGS) -> list[dict]:
    """Role-reconciled loading-policy findings over pre-scanned records.

    Laws MM01-MM04/MM06 are per-image; MM05 is page-level (attached at
    line 0 when any image exists yet no record is role "hero"). An invalid
    loading value raises MM06 and is then treated as MISSING so the thumb
    and eager laws still see the element's effective behaviour.
    """
    if isinstance(fold_imgs, bool) or not isinstance(fold_imgs, int) \
            or fold_imgs < 1:
        raise LazyPolicyError(f"fold_imgs must be an int >= 1, got {fold_imgs!r}")
    findings: list[dict] = []
    for rec in records:
        code_raw = rec["raw_loading"]
        loading = rec["loading"]
        if code_raw is not None and loading not in LOADING_KEYWORDS:
            findings.append(_finding(
                "MM06_bad_loading_value", rec,
                f'loading="{code_raw}" is not a valid <img> keyword '
                "(eager, lazy, or empty/auto) — the browser silently falls "
                "back to eager/auto and the declared intent is lost"))
            loading = None  # effective behaviour for the laws below
        role = rec["role"]
        offscreen = rec["index"] >= fold_imgs

        if role == "hero" and loading == "lazy":
            findings.append(_finding(
                "MM01_lazy_hero", rec,
                'loading="lazy" on a hero-role image defers the LCP '
                "resource (Chrome: never lazy-load the LCP image); drop "
                'the attribute and consider fetchpriority="high"'))
        elif role == "thumb" and loading != "lazy" and rec["deferrable"]:
            if offscreen:
                findings.append(_finding(
                    "MM02_offscreen_thumb_not_lazy", rec,
                    f'offscreen thumb (position {rec["index"]}, '
                    f"fold={fold_imgs}) has no loading=\"lazy\"; the "
                    "browser fetches an image nobody has scrolled to yet"))
            else:
                findings.append(_finding(
                    "MM03_fold_thumb_not_lazy", rec,
                    f'thumb-role image inside the count fold (position '
                    f"{rec['index']} of fold={fold_imgs}) declares no "
                    'loading attribute; the count model cannot tell '
                    "whether this tile is actually visible — declare "
                    "eager or lazy explicitly"))
        elif role == "content" and loading == "eager" and offscreen:
            findings.append(_finding(
                "MM04_explicit_eager_offscreen", rec,
                'loading="eager" written on purpose below the fold forces '
                "the fetch the attribute exists to defer; remove it (the "
                "default) or set loading=\"lazy\""))

    if records and not any(r["role"] == "hero" for r in records):
        findings.append({
            "_k": (len(records), "MM05_unmarked_hero_page"),
            "code": "MM05_unmarked_hero_page", "severity": "warning",
            "line": 0, "element": "page", "id": "page",
            "message": "page ships images but no element or container "
            "carries a hero/lcp/banner token — hero-vs-thumb reconciliation "
            "falls back to the first-N count model alone",
        })
    findings.sort(key=lambda f: f["_k"])
    for f in findings:
        f.pop("_k")
    return findings


def check_html(markup: str, *, source: str = "",
               fold_imgs: int = DEFAULT_FOLD_IMGS) -> dict:
    """Full policy report for one HTML document (pure, deterministic)."""
    records = scan_images(markup)
    findings = policy_findings(records, fold_imgs=fold_imgs)
    errors = sum(1 for f in findings if f["severity"] == "error")
    warnings = len(findings) - errors
    by_code: dict[str, int] = {}
    for f in findings:
        by_code[f["code"]] = by_code.get(f["code"], 0) + 1
    roles = {"hero": 0, "thumb": 0, "content": 0}
    for rec in records:
        roles[rec["role"]] += 1
    offscreen_thumbs = sum(
        1 for rec in records if rec["role"] == "thumb"
        and rec["index"] >= fold_imgs)
    return {
        "schema": SCHEMA,
        "source": source,
        "imgs": len(records),
        "roles": roles,
        "offscreen_thumbs": offscreen_thumbs,
        "findings": findings,
        "counts": {"errors": errors, "warnings": warnings, "by_code": by_code},
        "policy": {
            "hero_eager_ok": not any(
                f["code"] == "MM01_lazy_hero" for f in findings),
            "thumbs_lazy_ok": not any(
                f["code"] in ("MM02_offscreen_thumb_not_lazy",
                              "MM03_fold_thumb_not_lazy") for f in findings),
        },
        "ok": errors == 0,
    }


def format_report(report: dict) -> str:
    """Human-readable CI log lines for one report (no clock, sorted input)."""
    lines = [
        f"mm2 lazy-img policy: {report['source'] or '<inline>'} — "
        f"{report['imgs']} img "
        f"(hero {report['roles']['hero']}, thumb {report['roles']['thumb']}, "
        f"content {report['roles']['content']}, "
        f"offscreen thumbs {report['offscreen_thumbs']})",
    ]
    for f in report["findings"]:
        where = f"line {f['line']}" if f["line"] else "page"
        lines.append(f"  [{f['severity'].upper()}] {f['code']} ({where}, "
                     f"{f['id']}): {f['message']}")
    if not report["findings"]:
        lines.append("  no findings")
    verdict = "PASS" if report["ok"] else "FAIL"
    lines.append(
        f"  policy: hero_eager_ok={report['policy']['hero_eager_ok']} "
        f"thumbs_lazy_ok={report['policy']['thumbs_lazy_ok']} -> {verdict} "
        f"({report['counts']['errors']} error"
        f"{'' if report['counts']['errors'] == 1 else 's'}, "
        f"{report['counts']['warnings']} warning"
        f"{'' if report['counts']['warnings'] == 1 else 's'})")
    return "\n".join(lines)


def check_files(paths: list[str], *,
                fold_imgs: int = DEFAULT_FOLD_IMGS) -> list[dict]:
    """Read files and run check_html on each (caller handles OSError)."""
    reports = []
    for path in paths:
        with open(path, encoding="utf-8", errors="replace") as fh:
            reports.append(check_html(fh.read(), source=path,
                                       fold_imgs=fold_imgs))
    return reports


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(
        prog="mm2_lazy_img_policy",
        description="Above-fold image loading policy audit "
                    "(hero eager, offscreen thumbs lazy).")
    ap.add_argument("--file", action="append", default=[], metavar="HTML",
                    help="HTML file to audit (repeatable)")
    ap.add_argument("--fold-imgs", type=int, default=DEFAULT_FOLD_IMGS,
                    metavar="N", help="count-fold size (default "
                    f"{DEFAULT_FOLD_IMGS})")
    ap.add_argument("--json", action="store_true", help="emit JSON reports")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress per-file report text")
    args = ap.parse_args(argv)
    if not args.file:
        print("error: at least one --file is required", file=sys.stderr)
        return 2
    if args.fold_imgs < 1:
        print("error: --fold-imgs must be >= 1", file=sys.stderr)
        return 2
    try:
        reports = check_files(args.file, fold_imgs=args.fold_imgs)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(reports, sort_keys=True, indent=1))
    elif not args.quiet:
        for rep in reports:
            print(format_report(rep))
    return 0 if all(rep["ok"] for rep in reports) else 1


if __name__ == "__main__":
    raise SystemExit(main())
