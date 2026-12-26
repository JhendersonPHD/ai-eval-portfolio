#!/usr/bin/env python3
"""W197 (mm2, 2026-12-25) — responsive srcset/sizes PAIRING + ``auto`` gate.

Read-only stdlib CLI. Walks HTML under ``--root`` (default ``site``), parses
every ``<img>`` / ``<source>`` with ``html.parser`` **keeping the parent
chain**, and audits the two axes no sibling auditor owns:

1. **sizes-without-width-descriptors.** W104's ``X2`` fires only for a
   *descriptor-less* candidate while ``sizes`` is present. A ``srcset`` whose
   candidates carry **density** descriptors plus a ``sizes`` attribute is the
   same spec violation — "If an element has a ``sizes`` attribute present,
   all image candidate strings for that element must have the width
   descriptor specified" (html.spec.whatwg.org/multipage/images.html) — but
   W104 only emits the rc-neutral ``Y1 density_only_srcset`` advisory for it,
   so a density+sizes pair ships clean. Live probe 2026-12-25 on
   ``srcset="a.png 1x, b.png 2x" sizes="100vw"``: W104 reports advisory Y1
   and **no error**.
2. **``sizes="auto"`` preconditions.** W104's ``sizes_error`` accepts the
   bare ``auto`` keyword unconditionally (its only ``auto`` branch is
   ``if rest == "auto": continue``). The spec allows ``auto`` only when
   *the element is a ``source`` whose parent is a ``picture``, or an
   ``img``*, **and** *the ``img`` element referenced allows auto-sizes* —
   which requires ``loading="lazy"`` and an ``img`` ``sizes`` value that is
   exactly ``auto`` or starts ``auto,`` with no whitespace before or
   directly after ``auto``. ``<source sizes="(min-width: 0px) auto">`` is
   rejected by the WPT suite and falls back to ``100vw``.

Laws (schema ``l3-portfolio/responsive-srcset-sizes/v1``).

Errors (rc 1):

R1 sizes_without_width_descriptors  ``sizes`` present while at least one
                                    candidate carries a density descriptor
                                    or no descriptor at all.
R2 sizes_auto_without_lazy          a ``sizes`` value using ``auto`` whose
                                    owning ``img`` has no ``loading="lazy"``.
R3 sizes_auto_not_leading           ``auto`` appears in ``sizes`` but the
                                    raw value is not exactly ``auto`` nor
                                    ``auto,``-prefixed (no whitespace before
                                    or directly after ``auto``; a media
                                    condition before ``auto`` is invalid).
R4 picture_img_sizes_not_auto       a ``<picture>`` whose ``<source>`` uses
                                    ``auto`` while the sibling ``<img>`` has
                                    no ``sizes`` or a non-``auto``-led one.

Advisory (rc-neutral):

R5 sizes_auto_without_dimensions    ``sizes="auto"`` with no ``width`` and
                                    no ``height`` attribute: the spec's
                                    Rendering section implies
                                    ``contain-intrinsic-size: 300px 150px``,
                                    so the image lays out at 300x150.

**Deliberately NOT re-owned.** Strictly-ascending ``w`` descriptors
(W104 ``X3``), ``srcset``-without-``sizes`` (W104 ``X4``), ``sizes`` grammar
(W104 ``X5``) and candidate file existence (W104 ``X1``/``X7``) stay with
W104. This CLI imports W104's ``parse_srcset`` and ``sizes_error`` rather
than re-implementing them, and reports the delegated counts under
``delegated_to_w104`` so the operator can see what this run did not judge.

SFW fail-closed: every page path, candidate URL and ``sizes`` value is
tokenized against W104's banned vocabulary; a hit aborts BEFORE any report
is produced — rc 3, nothing written.

rc law: 0 clean (advisories allowed unless --strict-advisories), 1 errors,
2 bad invocation or missing W104 module, 3 SFW violation.

Usage:
    responsive_srcset_sizes_cli.py [--root DIR] [--exclude GLOB]...
        [--strict-advisories] [--json] [--md-out FILE] [--json-out FILE]

Verification (W197):
    python3 scripts/responsive_srcset_sizes_cli.py --root site --json
    python3 -m pytest tests/test_wave197_responsive_srcset_sizes.py -q
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/responsive-srcset-sizes/v1"
DEFAULT_ROOT = "site"
W104_PATH = Path(__file__).with_name("check_srcset_width_audit.py")

LAWS: Dict[str, str] = {
    "R1": "sizes_without_width_descriptors",
    "R2": "sizes_auto_without_lazy",
    "R3": "sizes_auto_not_leading",
    "R4": "picture_img_sizes_not_auto",
    "R5": "sizes_auto_without_dimensions",
}

_WIDTH_RE = re.compile(r"^(\d+)w$")
_DENSITY_RE = re.compile(r"^(\d+(?:\.\d+)?)x$")
# Spec: the value must be exactly "auto" or start with "auto," with no
# comments or whitespace before or directly after `auto` (ASCII
# case-insensitive). Anchored on the RAW attribute value, unstripped.
_AUTO_LEADING_RE = re.compile(r"^auto(?:,|$)", re.I)
_AUTO_TOKEN_RE = re.compile(r"(?:^|[\s,)])auto(?:$|[\s,)])", re.I)
_VOID = frozenset({"img", "source", "br", "hr", "input", "meta", "link",
                   "area", "base", "col", "embed", "param", "track", "wbr"})


class SfwViolation(Exception):
    """Raised before any report is produced when a banned token is found."""


def _load_w104():
    """Import the W104 sibling. Hard dependency — no fallback parser."""
    if not W104_PATH.is_file():
        raise ImportError(f"W104 module not found at {W104_PATH}")
    spec = importlib.util.spec_from_file_location("_w104_srcset", W104_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load W104 module from {W104_PATH}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for name in ("parse_srcset", "sizes_error", "sfw_scan"):
        if not hasattr(mod, name):
            raise ImportError(f"W104 module lacks {name}()")
    return mod


class Collector(HTMLParser):
    """Tag collector keeping the parent chain W104 discards."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: List[dict] = []
        self._stack: List[str] = []

    def _add(self, tag: str, attrs: list) -> None:
        a = {k.lower(): (v or "") for k, v in attrs}
        parent = self._stack[-1] if self._stack else None
        if tag in ("img", "source"):
            self.tags.append({"tag": tag, "attrs": a, "parent": parent,
                              "line": self.getpos()[0]})
        if tag not in _VOID:
            self._stack.append(tag)

    def handle_starttag(self, tag: str, attrs: list) -> None:
        self._add(tag, attrs)

    def handle_startendtag(self, tag: str, attrs: list) -> None:
        self._add(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag in _VOID:
            return
        for idx in range(len(self._stack) - 1, -1, -1):
            if self._stack[idx] == tag:
                del self._stack[idx:]
                return


def _short(text: str, n: int = 96) -> str:
    return text if len(text) <= n else text[:n] + f"...(+{len(text) - n} chars)"


def uses_auto(sizes: str) -> bool:
    """True when the ``auto`` keyword appears anywhere in the value."""
    return bool(_AUTO_TOKEN_RE.search(sizes))


def _candidate_widths(w104, srcset: str) -> Tuple[List[int], int, bool]:
    """(widths, non_width_count, parse_failed) for one srcset value."""
    widths: List[int] = []
    non_width = 0
    try:
        cands = w104.parse_srcset(srcset)
    except Exception:
        return [], 0, True
    for _url, desc in cands:
        mw = _WIDTH_RE.match(desc)
        if mw:
            widths.append(int(mw.group(1)))
        elif _DENSITY_RE.match(desc) or not desc:
            non_width += 1
        else:
            non_width += 1
    return widths, non_width, False


def judge_root(root: Path, w104, excludes: Tuple[str, ...] = ()) -> dict:
    if not root.is_dir():
        raise FileNotFoundError(f"root {root} is not a directory")
    pages: List[Path] = []
    for path in sorted(root.rglob("*.html")):
        rel = path.relative_to(root).as_posix()
        if any(Path(rel).match(g) for g in excludes):
            continue
        pages.append(path)
    if not pages:
        raise FileNotFoundError(f"no html files under {root}")

    findings: List[dict] = []
    delegated = {"X3_widths_not_ascending": 0, "X4_srcset_without_sizes": 0,
                 "X5_sizes_invalid": 0}
    n_tags = n_srcset = n_sizes = n_auto = 0

    def fire(where: str, law: str, detail: str, severity: str = "error") -> None:
        findings.append({"where": where, "law": law,
                         "name": LAWS[law], "severity": severity,
                         "detail": detail})

    for page in pages:
        rel = page.relative_to(root).as_posix()
        if w104.sfw_scan(rel):
            raise SfwViolation(f"page path {rel!r}")
        text = page.read_text(encoding="utf-8", errors="replace")
        col = Collector()
        col.feed(text)
        col.close()

        # First pass: index every <img> inside each <picture> so a <source>
        # can be judged against the img the spec actually references.
        picture_imgs: Dict[int, List[dict]] = {}
        for tag in col.tags:
            if tag["tag"] == "img":
                picture_imgs.setdefault(id(tag), []).append(tag)
        img_by_parent: Dict[Optional[str], List[dict]] = {}
        for tag in col.tags:
            if tag["tag"] == "img":
                img_by_parent.setdefault(tag["parent"], []).append(tag)

        for tag in col.tags:
            a = tag["attrs"]
            where = f"{rel}:{tag['line']}"
            srcset = a.get("srcset", "")
            sizes = a.get("sizes")
            n_tags += 1
            if srcset:
                n_srcset += 1
            if sizes is not None:
                n_sizes += 1
            for value, label in ((srcset, "srcset"), (sizes, "sizes")):
                if value and w104.sfw_scan(value):
                    raise SfwViolation(f"{label} value {_short(value)!r} "
                                       f"on {where}")

            if srcset:
                widths, non_width, failed = _candidate_widths(w104, srcset)
                if failed:
                    fire(where, "R1", "srcset did not parse as an image "
                         "candidate list")
                elif sizes is not None and non_width:
                    fire(where, "R1",
                         f"sizes is present but {non_width} of "
                         f"{len(widths) + non_width} candidate(s) carry no "
                         "width descriptor (density or bare) — the spec "
                         "requires every candidate to specify one")
                # Delegated-to-W104 tallies, informational only.
                if widths and any(b <= a2 for a2, b in zip(widths,
                                                           widths[1:])):
                    delegated["X3_widths_not_ascending"] += 1
                if widths and sizes is None:
                    delegated["X4_srcset_without_sizes"] += 1
            if sizes is not None and w104.sizes_error(sizes):
                delegated["X5_sizes_invalid"] += 1

            if sizes is None or not uses_auto(sizes):
                continue
            n_auto += 1

            if tag["tag"] == "source" and tag["parent"] != "picture":
                fire(where, "R3", "auto is only allowed on a <source> whose "
                     f"parent is <picture> (parent is <{tag['parent']}>)")
                continue
            if not _AUTO_LEADING_RE.match(sizes):
                fire(where, "R3",
                     f"sizes {_short(sizes)!r} uses auto but is not exactly "
                     "'auto' nor 'auto,'-prefixed with no whitespace before "
                     "or directly after auto")
            if tag["tag"] == "img":
                owner = tag
            else:
                siblings = img_by_parent.get("picture", [])
                owner = siblings[0] if siblings else None
            if owner is None:
                fire(where, "R4", "<source> uses auto but its <picture> has "
                     "no <img> to reference")
            else:
                if owner["attrs"].get("loading", "").lower() != "lazy":
                    fire(where, "R2", "auto requires the referenced <img> to "
                         f"be lazy-loaded (loading="
                         f"{owner['attrs'].get('loading', '') or 'absent'!r})")
                if tag["tag"] == "source":
                    owner_sizes = owner["attrs"].get("sizes")
                    if owner_sizes is None or not _AUTO_LEADING_RE.match(
                            owner_sizes):
                        fire(where, "R4", "<source> uses auto so the <img>'s "
                             "sizes must be exactly 'auto' or start 'auto,' "
                             f"(found {owner_sizes!r})")
            if not a.get("width") and not a.get("height"):
                fire(where, "R5", "sizes=auto with no width/height implies "
                     "contain-intrinsic-size: 300px 150px", "advisory")

    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    errors = sum(1 for f in findings if f["severity"] == "error")
    return {
        "schema": SCHEMA,
        "root": str(root),
        "html_files": len(pages),
        "img_source_tags": n_tags,
        "srcset_tags": n_srcset,
        "sizes_tags": n_sizes,
        "auto_sizes_tags": n_auto,
        "delegated_to_w104": delegated,
        "findings": findings,
        "summary": {"errors": errors, "advisories": len(findings) - errors,
                    "by_law": dict(sorted(by_law.items()))},
        "clean": errors == 0,
        "clean_strict": not findings,
    }


def render_md(rep: dict) -> str:
    s = rep["summary"]
    d = rep["delegated_to_w104"]
    head = (f"# responsive srcset/sizes pairing + auto gate — `{rep['root']}`"
            f"\n\nSchema `{rep['schema']}` · {rep['html_files']} html files · "
            f"{rep['img_source_tags']} img/source tags · "
            f"{rep['srcset_tags']} with srcset · {rep['sizes_tags']} with "
            f"sizes · {rep['auto_sizes_tags']} using auto\n\n"
            f"Delegated to W104 (not judged here): "
            f"X3 widths_not_ascending {d['X3_widths_not_ascending']} · "
            f"X4 srcset_without_sizes {d['X4_srcset_without_sizes']} · "
            f"X5 sizes_invalid {d['X5_sizes_invalid']}\n\n")
    if not rep["findings"]:
        return head + ("**Clean** — every `sizes` is paired with width "
                       "descriptors and every `auto` meets its "
                       "preconditions.\n")
    lines = [head, f"**{s['errors']} errors, {s['advisories']} advisories.**\n",
             "| where | law | name | severity | detail |",
             "|---|---|---|---|---|"]
    for f in rep["findings"]:
        lines.append(f"| `{f['where']}` | {f['law']} | {f['name']} | "
                     f"{f['severity']} | {f['detail']} |")
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=DEFAULT_ROOT)
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)

    try:
        w104 = _load_w104()
    except ImportError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    root = Path(args.root)
    if not root.is_dir():
        print(f"error: --root {root} is not a directory", file=sys.stderr)
        return 2
    try:
        rep = judge_root(root, w104, tuple(args.exclude))
    except SfwViolation as exc:
        print(f"SFW violation: {exc}", file=sys.stderr)
        return 3
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(rep, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(rep), encoding="utf-8")
    if args.json:
        print(json.dumps(rep, indent=2, sort_keys=True))
    else:
        print(render_md(rep), end="")
    if not rep["clean"]:
        return 1
    if args.strict_advisories and rep["findings"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
