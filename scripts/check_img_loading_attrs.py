#!/usr/bin/env python3
"""W113 (mm2, 2026-12-24) — image loading/decoding ATTRIBUTE + box-truth linter.

Read-only stdlib CLI over HTML under ``--root`` (default ``site``). It is the
third image-priority auditor in the lane and deliberately does NOT repeat
them:

* ``check_img_lazy_cls.py`` (FT5 w345) tests lazy/size PRESENCE only.
* ``check_img_lazy_loading.py`` (W100) is the strict below-fold lazy +
  async-decode gate.
* ``check_srcset_width_audit.py`` (W104) owns srcset descriptors.

This CLI adds the two axes none of them measure:

1. **Legality of the attribute VALUE.** ``loading=""`` is not "lazy" and not
   "eager" — per HTML, an empty/invalid/missing value falls to the
   ``auto`` (no-preference) state and the browser loads eagerly
   (https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img,
   fetched live 2026-12-24: eager "is the default value"). A template that
   renders ``loading=""`` therefore LOOKS annotated in grep and is silently
   un-lazy. Same for ``decoding="fast"`` (not a keyword: async|sync|auto).
2. **Truth of the reserved box.** Lighthouse-style CLS guidance says give
   images width/height so the box is reserved
   (https://web.dev/articles/optimize-cls). But a PRESENT-but-WRONG aspect
   ratio is worse than absent: the browser reserves a box, the user reads
   into it, and the real image re-flows the page AFTER decode. So every
   local raster whose intrinsic size is readable is compared against the
   reserved ``width``/``height`` attributes; a mismatch beyond
   ``--aspect-tol`` is an error, an unreadable/remote/srcset image is the
   A5/A6 advisory — never a guessed verdict.

Laws (schema ``l3-portfolio/img-loading-attrs/v1``), errors:

L1 loading_attr_invalid   ``loading`` present but the stripped-lowercased
                          value is not in {lazy, eager} — INCLUDING ""
                          (spec: empty/invalid -> auto, i.e. eager default).
                          Duplicate ``loading`` attributes are an error.
L2 decoding_attr_invalid  ``decoding`` present but not in {async, sync,
                          auto} after the same normalization, or duplicated.
L3 below_fold_missing_lazy img ordinal >= --fold-imgs (default 3, the
                          W100 convention: first N imgs per page are ABOVE
                          the fold) with no ``loading`` attribute at all.
                          Kept byte-comparable with the W100 L1 census.
L4 box_unreserved         below-fold image missing width and/or height
                          (attribute absent, empty, or not a positive
                          integer) and no inline ``aspect-ratio``. One
                          finding per image naming width/height/both.
L5 reserved_box_lies      local ``src`` raster readable on disk and the
                          attr aspect ratio deviates from the intrinsic
                          ratio by more than --aspect-tol (default 0.05).
                          This is the post-decode CLS shift the reservation
                          was supposed to prevent.

Advisories (never trip rc unless --strict-advisories):

A1 first_img_lazy_lcp_risk     the ordinal-0 image is loading=lazy: lazy
                               defers the LCP candidate
                               (https://developer.chrome.com/docs/learn/
                               lcp — via the lane's W100 L3 law).
A2 eager_far_below_fold        loading=eager on ordinal >= fold + 2.
A3 decoding_sync_below_fold    decoding=sync below the fold blocks the
                               main thread during paint.
A4 fetchpriority_with_lazy     fetchpriority=high combined with
                               loading=lazy — contradictory hints.
A5 intrinsic_unreadable        local src missing on disk, non-raster
                               extension, or unreadable header: no L5
                               verdict is possible (counted, never guessed).
A6 srcset_dims_unverified      srcset/picture present: the CHOSEN candidate
                               varies with viewport/DPR, so L5 cannot bind
                               even if src parses.

Parser notes: images inside <noscript>/<template>/<dialog>, under an
explicit ``hidden`` / ``aria-hidden=true`` / ``display:none`` ancestor, or
behind a ``data-src``-style placeholder (src absent AND data-src|data-lazy-
src present) are NOT counted as below-fold render candidates; fragments
without <html> are skipped and counted (mirror of W100). Line numbers are
1-based tag lines. The raster header parsers are IMPORTED from
``check_og_image_dims.py`` (``dims_of``) via importlib spec — no second
image-size implementation, same rule as W112's contrast import.

Exit codes: 0 clean (no errors; advisories allowed), 1 errors (or any
finding under --strict-advisories), 2 usage/IO fault (bad root, negative
knob), 3 SFW fail-closed — banned vocabulary in alt/src text: NOTHING is
written and the token is NEVER echoed. Deterministic: findings sorted by
(page, line, law, detail), sorted-key JSON, no timestamps.

CLI:
    --root PATH            HTML root (default: <repo>/site)
    --page REL             audit ONE page relative to --root
    --fold-imgs N          imgs per page ABOVE the fold (default 3)
    --aspect-tol F         L5 relative-ratio tolerance (default 0.05)
    --strict-advisories    advisories also trip rc 1
    --json                 machine payload on stdout (instead of Markdown)
    --md-out / --json-out  write artifacts (SFW screen runs BEFORE writing)

Importable: ImgCollector, judge_page, audit_site, render_md, main.
No git, no network, no writes outside --md-out/--json-out.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parent.parent
DEFAULT_ROOT = REPO / "site"
SCHEMA = "l3-portfolio/img-loading-attrs/v1"
VERSION = "1.0.0"
DEFAULT_FOLD_IMGS = 3
DEFAULT_ASPECT_TOL = 0.05

LOADING_OK = {"lazy", "eager"}          # spec: empty/invalid -> auto (eager-ish default)
DECODING_OK = {"async", "sync", "auto"}

BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})

_WORD_RE = re.compile(r"[a-z]+")
_INT_RE = re.compile(r"^\s*(\d+)\s*$")
_INLINE_HIDDEN_RE = re.compile(r"display\s*:\s*none", re.I)
_ASPECT_INLINE_RE = re.compile(r"aspect-ratio\s*:", re.I)
_PLACEHOLDER_ATTRS = ("data-src", "data-lazy-src", "data-original",
                      "data-srcset")
VOID_ELEMENTS = {"img", "br", "hr", "input", "meta", "link", "source",
                 "track", "wbr", "area", "base", "col", "embed", "param"}
NOLOAD_PARENTS = {"noscript", "template", "dialog"}

LAW_NOTE = ("L1/L2 are HTML attribute legality (MDN img loading/decoding, "
            "empty/invalid value -> auto state); L3 mirrors the W100 "
            "below-fold lazy law (first --fold-imgs imgs per page are above "
            "the fold); L4/L5 are the web.dev CLS reservation laws — L5 "
            "fires only when the on-disk intrinsic size proves the reserved "
            "box wrong, never on a guess.")


def sfw_scan(text: str) -> Optional[str]:
    for tok in _WORD_RE.findall((text or "").lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


class SfwViolation(RuntimeError):
    """Banned explicit vocabulary found; the report is NOT written."""


# --------------------------------------------------------------------------
# intrinsic size: imported, never re-implemented
# --------------------------------------------------------------------------

_DIMS_MOD: Optional[Any] = None


def _dims_module() -> Any:
    global _DIMS_MOD
    if _DIMS_MOD is None:
        path = REPO / "scripts" / "check_og_image_dims.py"
        spec = importlib.util.spec_from_file_location("og_dims_sibling", path)
        if spec is None or spec.loader is None:  # pragma: no cover
            raise RuntimeError(f"cannot load {path}")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _DIMS_MOD = mod
    return _DIMS_MOD


# --------------------------------------------------------------------------
# parsing
# --------------------------------------------------------------------------

class ImgCollector(HTMLParser):
    """Every rendered <img> with attrs, 1-based line, page-local ordinal.

    Duplicate attributes: first occurrence wins (matches the parse of a
    real HTML tokenizer); we additionally record the duplicate count so L1
    can flag a second ``loading`` attribute.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.imgs: List[Dict[str, Any]] = []
        self.has_html_tag = False
        self._stack: List[str] = []
        self._suppress_depth: Optional[int] = None

    def _suppressed(self) -> bool:
        return self._suppress_depth is not None

    def handle_starttag(self, tag: str,
                        attrs: List[Any]) -> None:
        merged: Dict[str, Any] = {}
        dupes: Counter = Counter()
        for name, value in attrs:
            dupes[name] += 1
            if name not in merged:
                merged[name] = value
        if tag == "img":
            if not self._suppressed():
                merged["_line"] = self.getpos()[0]
                merged["_ordinal"] = len(self.imgs)
                merged["_dupes"] = dupes
                self.imgs.append(merged)
            return
        if tag == "html":
            self.has_html_tag = True
        if tag in VOID_ELEMENTS:
            return
        self._stack.append(tag)
        hide_here = (tag in NOLOAD_PARENTS
                     or ("hidden" in merged)
                     or (merged.get("aria-hidden") or "").strip().lower()
                     == "true"
                     or bool(_INLINE_HIDDEN_RE.search(merged.get("style")
                                                      or "")))
        if hide_here and self._suppress_depth is None:
            self._suppress_depth = len(self._stack)

    def handle_startendtag(self, tag: str,
                           attrs: List[Any]) -> None:
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag in VOID_ELEMENTS:
            return
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i] == tag:
                del self._stack[i:]
                break
        if (self._suppress_depth is not None
                and len(self._stack) < self._suppress_depth):
            self._suppress_depth = None


def _positive_int_value(value: Optional[str]) -> int:
    m = _INT_RE.match(value or "")
    return int(m.group(1)) if m and int(m.group(1)) > 0 else 0


def _norm(value: Optional[str]) -> str:
    return (value or "").strip().lower()


def _local_src(url: Optional[str]) -> Optional[str]:
    """Return the bare path part of a same-directory local reference, or
    None for remote/data/protocol-relative URLs. Query/fragment stripped."""
    if not url:
        return None
    u = url.strip()
    low = u.lower()
    if (low.startswith("data:") or low.startswith("http:")
            or low.startswith("https:") or u.startswith("//")):
        return None
    return u.split("#")[0].split("?")[0]


def _src_short(src: str) -> str:
    return src if len(src) <= 48 else src[:45] + "..."


# --------------------------------------------------------------------------
# per-image judgement
# --------------------------------------------------------------------------

def judge_page(imgs: List[Dict[str, Any]], *, page_dir: Path, root: Path,
               fold_imgs: int, aspect_tol: float) -> List[Dict[str, Any]]:
    """Finding dicts {line, law, detail} for one page's rendered images."""
    out: List[Dict[str, Any]] = []

    def add(ordinal: int, line: int, law: str, detail: str) -> None:
        out.append({"ordinal": ordinal, "line": line, "law": law,
                    "detail": detail})

    dims = _dims_module()
    for img in imgs:
        ordinal = img["_ordinal"]
        line = img["_line"]
        dupes = img["_dupes"]
        src = img.get("src")
        label = _src_short(src or img.get("alt") or "?")
        loading_raw = img.get("loading")
        decoding_raw = img.get("decoding")
        is_placeholder = (src is None
                          and any(a in img for a in _PLACEHOLDER_ATTRS))
        below_fold = ordinal >= fold_imgs
        # mirror the W100 gate's exemptions so the L3 census is comparable:
        # data:/blob: bytes are already in-document (lazy is a no-op) and a
        # self-hidden img never reaches a rendered viewport.
        noop_src = (src or "").strip().lower().startswith(("data:", "blob:"))
        hidden_self = ("hidden" in img
                       or (img.get("aria-hidden") or "").strip().lower()
                       == "true")

        # --- L1/L2 attribute legality (value present => legality audited)
        if loading_raw is not None:
            val = _norm(loading_raw)
            if dupes.get("loading", 0) > 1:
                add(ordinal, line, "L1",
                    f"duplicate loading attributes on <img {label}>")
            elif val not in LOADING_OK:
                shown = repr(loading_raw)[:32]
                add(ordinal, line, "L1",
                    f'loading={shown} is not lazy|eager; spec state -> '
                    f'"auto" (browser may load eagerly) on <img {label}>')
        if decoding_raw is not None:
            val = _norm(decoding_raw)
            if dupes.get("decoding", 0) > 1:
                add(ordinal, line, "L2",
                    f"duplicate decoding attributes on <img {label}>")
            elif val not in DECODING_OK:
                add(ordinal, line, "L2",
                    f'decoding={repr(decoding_raw)[:32]} is not '
                    f'async|sync|auto on <img {label}>')

        # lazysizes-style placeholders (no src, a data-src pending) are not
        # fetched by the browser yet: no L3/A1/A2 verdict, box laws still bind.
        if not is_placeholder:
            # --- L3 below-fold missing lazy attribute entirely
            if (below_fold and loading_raw is None and not noop_src
                    and not hidden_self):
                add(ordinal, line, "L3",
                    f"below-fold <img {label}> (ordinal {ordinal}) has no "
                    f"loading attribute")
            # --- A1 hero lazy
            if ordinal == 0 and _norm(loading_raw) == "lazy":
                add(ordinal, line, "A1",
                    f"first <img {label}> is loading=lazy: defers the "
                    f"likely LCP candidate")
            if below_fold:
                if _norm(loading_raw) == "eager" and ordinal >= fold_imgs + 2:
                    add(ordinal, line, "A2",
                        f"<img {label}> ordinal {ordinal} loads eagerly "
                        f"far below the fold")
                if _norm(decoding_raw) == "sync":
                    add(ordinal, line, "A3",
                        f"<img {label}> decoding=sync below the fold blocks "
                        f"paint")
        if _norm(img.get("fetchpriority")) == "high" and _norm(
                loading_raw) == "lazy":
            add(ordinal, line, "A4",
                f"<img {label}> fetchpriority=high with loading=lazy "
                f"contradict each other")

        # --- L4 box reservation (presence axis)
        w, h = img.get("width"), img.get("height")
        inline_ar = bool(_ASPECT_INLINE_RE.search(img.get("style") or ""))
        have_w, have_h = _positive_int_value(w) > 0, _positive_int_value(h) > 0
        if not (have_w and have_h) and not inline_ar:
            missing = ("width and height" if not have_w and not have_h
                       else "height" if have_w else "width")
            add(ordinal, line, "L4",
                f"<img {label}> reserves no box: missing {missing} "
                f"(no inline aspect-ratio)")

        # --- L5 truth of the reservation (only when it can be PROVEN)
        if have_w and have_h and not is_placeholder:
            if img.get("srcset"):
                add(ordinal, line, "A6",
                    f"<img {label}> has srcset: the chosen candidate "
                    f"varies with viewport/DPR, box truth unverifiable")
            else:
                rel = _local_src(src)
                if rel is None:
                    add(ordinal, line, "A5",
                        f"<img {label}> is remote/data URI: intrinsic size "
                        f"unknown, no L5 verdict")
                else:
                    target = (page_dir / rel).resolve()
                    try:
                        within = target.is_relative_to(root)
                    except AttributeError:  # pragma: no cover
                        within = root in target.parents
                    if not within or not target.is_file():
                        add(ordinal, line, "A5",
                            f"<img {label}> local file not found: no L5 "
                            f"verdict")
                    else:
                        try:
                            pair = dims.dims_of(target)
                        except Exception:
                            pair = None
                        if pair is None:
                            add(ordinal, line, "A5",
                                f"<img {label}> intrinsic size unreadable: "
                                f"no L5 verdict")
                        else:
                            iw, ih = pair
                            aw, ah = _positive_int_value(w), _positive_int_value(h)
                            dev = abs((aw / ah) / (iw / ih) - 1.0)
                            if dev > aspect_tol:
                                add(ordinal, line, "L5",
                                    f"<img {label}> reserves {aw}x{ah} "
                                    f"(ratio {aw / ah:.3f}) but the file is "
                                    f"{iw}x{ih} (ratio {iw / ih:.3f}); "
                                    f"dev {dev * 100:.1f}% > "
                                    f"{aspect_tol * 100:.0f}% -> CLS after "
                                    f"decode")
    return out


# --------------------------------------------------------------------------
# sweep + payload
# --------------------------------------------------------------------------

def audit_site(root: Path, *, pages: Optional[List[Path]] = None,
               fold_imgs: int = DEFAULT_FOLD_IMGS,
               aspect_tol: float = DEFAULT_ASPECT_TOL,
               ) -> Dict[str, Any]:
    """Scan pages; raise SfwViolation before producing any payload text."""
    root = Path(root).resolve()
    if pages is None:
        pages = sorted(root.rglob("*.html"))
    error_rows: List[Dict[str, Any]] = []
    advisory_rows: List[Dict[str, Any]] = []
    imgs_seen = fragments = 0
    for page in pages:
        rel = page.relative_to(root).as_posix()
        text = page.read_text(encoding="utf-8", errors="replace")
        parser = ImgCollector()
        try:
            parser.feed(text)
            parser.close()
        except Exception:
            pass
        if not parser.has_html_tag:
            fragments += 1
            continue
        imgs_seen += len(parser.imgs)
        for img in parser.imgs:
            hit = sfw_scan(f"{img.get('alt') or ''} {img.get('src') or ''}")
            if hit:
                raise SfwViolation(f"{rel}: banned vocabulary in img alt/src")
        for f in judge_page(parser.imgs, page_dir=page.parent, root=root,
                            fold_imgs=fold_imgs, aspect_tol=aspect_tol):
            row = {"page": rel, "line": f["line"], "law": f["law"],
                   "detail": f["detail"]}
            if f["law"].startswith("L"):
                error_rows.append(row)
            else:
                advisory_rows.append(row)
    error_rows.sort(key=lambda f: (f["page"], f["line"], f["law"],
                                   f["detail"]))
    advisory_rows.sort(key=lambda f: (f["page"], f["line"], f["law"],
                                      f["detail"]))
    by_law = Counter([f["law"] for f in error_rows]
                     + [f["law"] for f in advisory_rows])
    return {
        "schema": SCHEMA,
        "version": VERSION,
        "root": root.name,
        "pages": len(pages),
        "fragments_skipped": fragments,
        "imgs": imgs_seen,
        "fold_imgs": fold_imgs,
        "aspect_tol": aspect_tol,
        "by_law": dict(sorted(by_law.items())),
        "errors": len(error_rows),
        "advisories": len(advisory_rows),
        "error_list": error_rows,
        "advisory_list": advisory_rows,
        "law_note": LAW_NOTE,
        "clean": not error_rows,
        "clean_strict": not error_rows and not advisory_rows,
    }


def render_md(payload: Dict[str, Any]) -> str:
    lines = [
        "# Image loading/decoding attribute + box-truth audit (mm2 W113)",
        "",
        f"Schema: `{payload['schema']}` · root `{payload['root']}` · pages "
        f"{payload['pages']} (fragments skipped: "
        f"{payload['fragments_skipped']}) · imgs {payload['imgs']} · fold "
        f"model: first {payload['fold_imgs']} imgs per page above the fold "
        f"· aspect tolerance {payload['aspect_tol']:.0%}",
        "",
        f"**Result: {payload['errors']} errors, {payload['advisories']} "
        f"advisories** — rc {0 if payload['clean'] else 1}"
        f"{' (clean under strict)' if payload['clean_strict'] else ''}.",
        "",
        "> " + payload["law_note"],
        "",
        "| law | count |",
        "|---|---|",
    ]
    for law, n in payload["by_law"].items():
        lines.append(f"| {law} | {n} |")
    if payload["error_list"]:
        lines += ["", "## Errors", ""]
        for f in payload["error_list"]:
            lines.append(f"- **{f['law']}** `{f['page']}:{f['line']}` — "
                         f"{f['detail']}")
    if payload["advisory_list"]:
        lines += ["", "## Advisories", ""]
        for f in payload["advisory_list"]:
            lines.append(f"- **{f['law']}** `{f['page']}:{f['line']}` — "
                         f"{f['detail']}")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="image loading/decoding attribute legality + reserved-"
                    "box truth linter (HTML -> Markdown/JSON)")
    ap.add_argument("--root", default=None,
                    help="site dir to sweep (default: <repo>/site)")
    ap.add_argument("--page", default=None,
                    help="audit ONE page relative to --root")
    ap.add_argument("--fold-imgs", type=int, default=DEFAULT_FOLD_IMGS,
                    help="images per page counted ABOVE the fold (default 3)")
    ap.add_argument("--aspect-tol", type=float, default=DEFAULT_ASPECT_TOL,
                    help="L5 relative aspect-ratio tolerance (default 0.05)")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories also trip rc 1")
    ap.add_argument("--json", action="store_true",
                    help="JSON payload on stdout instead of Markdown")
    ap.add_argument("--md-out", default=None,
                    help="write the Markdown report here")
    ap.add_argument("--json-out", default=None,
                    help="write the JSON payload here")
    args = ap.parse_args(argv)

    root = (Path(args.root) if args.root else DEFAULT_ROOT).resolve()
    try:
        if not root.is_dir():
            raise OSError(f"root not found: {root}")
        if args.fold_imgs < 0:
            raise OSError(f"--fold-imgs must be >= 0: {args.fold_imgs}")
        if not 0.0 < args.aspect_tol < 1.0:
            raise OSError(f"--aspect-tol must be in (0,1): {args.aspect_tol}")
        pages = None
        if args.page:
            target = root / args.page
            if not target.is_file():
                raise OSError(f"page not found: {target}")
            pages = [target]
        try:
            payload = audit_site(root, pages=pages,
                                 fold_imgs=args.fold_imgs,
                                 aspect_tol=args.aspect_tol)
        except SfwViolation as exc:
            # exc is token-free by construction (see audit_site); never echo
            # the offending word into the report, stdout or stderr.
            print(f"check_img_loading_attrs: SFW LAW VIOLATION — report NOT "
                  f"written: {exc}", file=sys.stderr)
            return 3
    except OSError as exc:
        print(f"IO error: {exc}", file=sys.stderr)
        return 2

    md = render_md(payload)
    body = json.dumps(payload, indent=1, sort_keys=True) + "\n"
    for blob in (md, body):
        for token in _WORD_RE.findall(blob.lower()):
            if token in BANNED_SFW_TOKENS:
                print("check_img_loading_attrs: SFW LAW VIOLATION in the "
                      "rendered report — NOTHING written", file=sys.stderr)
                return 3
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(body, encoding="utf-8")
    print(body if args.json else md)
    if args.strict_advisories:
        return 0 if payload["clean_strict"] else 1
    return 0 if payload["clean"] else 1


if __name__ == "__main__":
    sys.exit(main())
