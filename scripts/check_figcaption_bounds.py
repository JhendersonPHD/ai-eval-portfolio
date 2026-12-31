#!/usr/bin/env python3
"""W198 (mm2, 2026-12-25) — ``<figcaption>`` placement, clarity & length bounds.

Offline, read-only, stdlib-only. Walks HTML under ``--root`` (default
``site``), parses every ``<figure>`` / ``<figcaption>`` with ``html.parser``
**keeping the element stack and the text-chunk boundaries**, and audits the
three axes no sibling auditor owns.

Why this axis is unowned. ``portfolio_img_alt_quality_cli.py`` reads
``<figcaption>`` only to detect an ``alt`` that restates its own caption
(law ``A2_alt_duplicates_figcaption``); ``check_alt_text_quality.py`` names
``<figcaption>`` as a prose channel but never inspects one;
``check_walkthrough_hook_parity.py`` and ``build_architecture_map.py`` *emit*
captions. No script measures a caption's own placement, readability or
length. Live census 2026-12-25 over ``site``: 287 ``<figure>``, 286
``<figcaption>``, min 44 / p50 99 / p90 165 / max 495 characters.

**Placement** — the HTML content model for ``<figure>`` is *either* one
``<figcaption>`` followed by flow content, *or* flow content followed by one
``<figcaption>``, *or* flow content alone. So a caption that is neither the
first nor the last child, a second caption, or a caption whose parent is not
``<figure>`` is invalid (html.spec.whatwg.org/multipage/grouping-content.html;
developer.mozilla.org/docs/Web/HTML/Reference/Elements/figure). The live corpus
is clean on every placement law — 0 of 287 — so those laws are proven against
real markup, not only against fixtures.

**Clarity** — a caption built from adjacent inline elements with no
whitespace between them reads as one run-on token in ``textContent``, which is
what assistive technology announces. Live defect, 34 instances: e.g.
``site/agent-zombie-trace-walkthrough.html:109`` renders
``<span>…GenAI traces</span><span>12 s · 1280×720…</span>`` — the accessible
text is ``"…GenAI traces12 s · 1280×720 · H.264 · SFW"``. ``C1`` fires on any
alphanumeric-to-alphanumeric element boundary with no whitespace on either
side; a whitespace-padded boundary is clean.

**Length** — no specification or accessibility standard fixes a caption length
bound, so ``--max-chars`` / ``--min-chars`` are **editorial lane ceilings, not
spec law**, chosen against the live distribution above (default max 300, which
5 live captions exceed; default min 20, which 0 live captions breach). Both
are flags, and the report states the active bounds so a reader never mistakes
them for a standard.

Laws (schema ``l3-portfolio/figcaption-bounds/v1``).

Errors (rc 1):

F1 figcaption_outside_figure      the caption's parent element is not
                                  ``<figure>``.
F2 figure_multiple_captions       a ``<figure>`` with more than one caption.
F3 caption_not_first_or_last      a caption that is neither the first nor the
                                  last direct child of its ``<figure>``.
F4 caption_empty                  a caption whose normalised text is empty —
                                  a dead element.
C1 caption_glued_words            two adjacent text chunks (an element
                                  boundary) join alphanumeric to
                                  alphanumeric with no whitespace.
L1 caption_over_max_chars         normalised text longer than ``--max-chars``.

Advisories (rc-neutral):

A1 figure_without_caption         a ``<figure>`` with no caption. Legal, but
                                  the figure is then unnamed.
L2 caption_under_min_chars       normalised text shorter than
                                  ``--min-chars``.
C2 caption_text_duplicated_in_page  two captions on one page with identical
                                  normalised text.

SFW fail-closed: every page path and every caption text is tokenized against
the banned vocabulary **imported from** ``check_srcset_width_audit.py`` rather
than copied, so there is no third copy of the list. A hit aborts BEFORE any
report is produced — rc 3, nothing written.

rc law: 0 clean (advisories allowed unless ``--strict-advisories``), 1 errors,
2 bad invocation or missing sibling module, 3 SFW violation.

Usage:
    check_figcaption_bounds.py [--root DIR] [--exclude GLOB]...
        [--max-chars N] [--min-chars N] [--strict-advisories]
        [--json] [--md-out FILE] [--json-out FILE]

Verification (W198):
    python3 scripts/check_figcaption_bounds.py --root site --json
    python3 -m pytest tests/test_wave198_figcaption_bounds.py -q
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

SCHEMA = "l3-portfolio/figcaption-bounds/v1"
DEFAULT_ROOT = "site"
DEFAULT_MAX_CHARS = 300
DEFAULT_MIN_CHARS = 20
SIBLING_PATH = Path(__file__).with_name("check_srcset_width_audit.py")

LAWS: Dict[str, str] = {
    "F1": "figcaption_outside_figure",
    "F2": "figure_multiple_captions",
    "F3": "caption_not_first_or_last",
    "F4": "caption_empty",
    "C1": "caption_glued_words",
    "L1": "caption_over_max_chars",
    "A1": "figure_without_caption",
    "L2": "caption_under_min_chars",
    "C2": "caption_text_duplicated_in_page",
}

_VOID = frozenset({"img", "source", "br", "hr", "input", "meta", "link",
                   "area", "base", "col", "embed", "param", "track", "wbr"})
_WS_RE = re.compile(r"\s+")


class SfwViolation(Exception):
    """Raised before any report is produced when a banned token is found."""


def _load_sibling():
    """Import W104 for the banned-vocabulary list and its tokenizer."""
    if not SIBLING_PATH.is_file():
        raise ImportError(f"sibling module not found at {SIBLING_PATH}")
    spec = importlib.util.spec_from_file_location("_w104_vocab", SIBLING_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load sibling from {SIBLING_PATH}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "sfw_scan"):
        raise ImportError("sibling module lacks sfw_scan()")
    return mod


class Collector(HTMLParser):
    """Keeps the element stack AND the text-chunk boundaries of each caption.

    ``chunks`` holds the raw text nodes of one ``<figcaption>`` in document
    order, so an element boundary inside the caption is exactly a boundary
    between two chunks. That is what ``C1`` needs and what a flattened
    ``textContent`` would destroy.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: List[str] = []
        self.figures: List[dict] = []
        self.captions: List[dict] = []
        self._fig: Optional[dict] = None
        self._cap: Optional[dict] = None

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag == "figcaption":
            self._cap = {
                "line": self.getpos()[0],
                "parent": self.stack[-1] if self.stack else None,
                "chunks": [],
                "figure": self._fig,
                "index": (len(self._fig["kids"]) if self._fig else None),
                "n_kids": None,
            }
            if self._fig is not None:
                self._fig["captions"] += 1
        if tag == "figure":
            self._fig = {"line": self.getpos()[0], "kids": [], "captions": 0}
            self.figures.append(self._fig)
        if self._fig is not None and (not self.stack or self.stack[-1] == "figure"):
            self._fig["kids"].append(tag)
        if tag not in _VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag: str, attrs: list) -> None:
        if self._fig is not None and (not self.stack or self.stack[-1] == "figure"):
            self._fig["kids"].append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag == "figcaption" and self._cap is not None:
            self._cap["n_kids"] = (len(self._fig["kids"]) if self._fig else 0)
            self.captions.append(self._cap)
            self._cap = None
        for idx in range(len(self.stack) - 1, -1, -1):
            if self.stack[idx] == tag:
                if tag == "figure":
                    self._fig = None
                del self.stack[idx:]
                return

    def handle_data(self, data: str) -> None:
        if self._cap is not None:
            self._cap["chunks"].append(data)


def normalise(text: str) -> str:
    return _WS_RE.sub(" ", text).strip()


def glued_boundaries(chunks: List[str]) -> List[Tuple[str, str]]:
    """(left_tail, right_head) for each whitespace-free alphanumeric join."""
    out: List[Tuple[str, str]] = []
    for left, right in zip(chunks, chunks[1:]):
        if not left or not right:
            continue
        if left[-1].isspace() or right[0].isspace():
            continue
        if not (left[-1].isalnum() and right[0].isalnum()):
            continue
        out.append((left[-24:], right[:24]))
    return out


def _short(text: str, n: int = 96) -> str:
    return text if len(text) <= n else text[:n] + f"...(+{len(text) - n} chars)"


def judge_root(root: Path, vocab, excludes: Tuple[str, ...] = (),
               max_chars: int = DEFAULT_MAX_CHARS,
               min_chars: int = DEFAULT_MIN_CHARS) -> dict:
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
    if min_chars < 0 or max_chars < 1 or min_chars > max_chars:
        raise ValueError("require 0 <= --min-chars <= --max-chars")

    findings: List[dict] = []
    lengths: List[int] = []

    def fire(where: str, law: str, detail: str,
             severity: str = "error") -> None:
        findings.append({"where": where, "law": law, "name": LAWS[law],
                         "severity": severity, "detail": detail})

    n_figures = n_captions = 0
    for page in pages:
        rel = page.relative_to(root).as_posix()
        if vocab.sfw_scan(rel):
            raise SfwViolation(f"page path {rel!r}")
        col = Collector()
        col.feed(page.read_text(encoding="utf-8", errors="replace"))
        col.close()
        n_figures += len(col.figures)
        n_captions += len(col.captions)

        for fig in col.figures:
            if fig["captions"] == 0:
                fire(f"{rel}:{fig['line']}", "A1",
                     f"<figure> with {len(fig['kids'])} child element(s) "
                     "and no <figcaption> — legal but unnamed", "advisory")
            elif fig["captions"] > 1:
                fire(f"{rel}:{fig['line']}", "F2",
                     f"<figure> has {fig['captions']} <figcaption> children; "
                     "the content model allows at most one")

        seen_text: Dict[str, str] = {}
        for cap in col.captions:
            where = f"{rel}:{cap['line']}"
            text = normalise("".join(cap["chunks"]))
            if text and vocab.sfw_scan(text):
                raise SfwViolation(f"caption text {_short(text)!r} on {where}")
            lengths.append(len(text))

            if cap["parent"] != "figure":
                fire(where, "F1", "figcaption's parent is "
                     f"<{cap['parent']}> — it must be a child of <figure>")
            else:
                kids = cap["figure"]["kids"] if cap["figure"] else []
                idx = kids.index("figcaption") if "figcaption" in kids else -1
                if idx not in (0, len(kids) - 1):
                    fire(where, "F3", "figcaption is child "
                         f"{idx + 1} of {len(kids)} — it must be the first or "
                         "the last child")
            if not text:
                fire(where, "F4", "figcaption normalises to empty text")
            else:
                for left, right in glued_boundaries(cap["chunks"]):
                    fire(where, "C1", "adjacent elements join without "
                         f"whitespace: {left!r} + {right!r} reads as one "
                         "run-on token in textContent")
                if len(text) > max_chars:
                    fire(where, "L1", f"{len(text)} chars exceeds the "
                         f"--max-chars {max_chars} editorial ceiling: "
                         f"{_short(text)!r}")
                elif len(text) < min_chars:
                    fire(where, "L2", f"{len(text)} chars is under the "
                         f"--min-chars {min_chars} editorial floor: "
                         f"{_short(text)!r}", "advisory")
                if text in seen_text:
                    fire(where, "C2", "identical caption text to "
                         f"{seen_text[text]}", "advisory")
                else:
                    seen_text[text] = where

    findings.sort(key=lambda f: (f["where"], f["law"], f["detail"]))
    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    errors = sum(1 for f in findings if f["severity"] == "error")
    lengths.sort()
    return {
        "schema": SCHEMA,
        "root": str(root),
        "max_chars": max_chars,
        "min_chars": min_chars,
        "html_files": len(pages),
        "figures": n_figures,
        "captions": n_captions,
        "length": {
            "min": lengths[0] if lengths else 0,
            "p50": lengths[len(lengths) // 2] if lengths else 0,
            "p90": lengths[int(len(lengths) * 0.9)] if lengths else 0,
            "max": lengths[-1] if lengths else 0,
        },
        "findings": findings,
        "summary": {"errors": errors, "advisories": len(findings) - errors,
                    "by_law": dict(sorted(by_law.items()))},
        "clean": errors == 0,
        "clean_strict": not findings,
    }


def render_md(rep: dict) -> str:
    s = rep["summary"]
    ln = rep["length"]
    head = (f"# figcaption placement / clarity / length audit — "
            f"`{rep['root']}`\n\n"
            f"Schema `{rep['schema']}` · {rep['html_files']} html files · "
            f"{rep['figures']} <figure> · {rep['captions']} <figcaption> · "
            f"chars min {ln['min']} / p50 {ln['p50']} / p90 {ln['p90']} / "
            f"max {ln['max']}\n\n"
            f"Length bounds are **editorial lane ceilings, not spec law**: "
            f"`--max-chars {rep['max_chars']}`, "
            f"`--min-chars {rep['min_chars']}`. No standard fixes a caption "
            "length.\n\n")
    if not rep["findings"]:
        return head + ("**Clean** — every caption is a first-or-last child of "
                       "a `<figure>`, reads without glued words, and sits "
                       "inside the editorial bounds.\n")
    lines = [head, f"**{s['errors']} errors, {s['advisories']} advisories.**\n",
             "| where | law | name | severity | detail |",
             "|---|---|---|---|---|"]
    for f in rep["findings"]:
        lines.append(f"| `{f['where']}` | {f['law']} | {f['name']} | "
                     f"{f['severity']} | {f['detail'].replace('|', chr(92) + '|')} |")
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--root", default=DEFAULT_ROOT)
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--max-chars", type=int, default=DEFAULT_MAX_CHARS)
    ap.add_argument("--min-chars", type=int, default=DEFAULT_MIN_CHARS)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)

    try:
        vocab = _load_sibling()
    except ImportError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    root = Path(args.root)
    if not root.is_dir():
        print(f"error: --root {root} is not a directory", file=sys.stderr)
        return 2
    try:
        rep = judge_root(root, vocab, tuple(args.exclude), args.max_chars,
                         args.min_chars)
    except SfwViolation as exc:
        print(f"SFW violation: {exc}", file=sys.stderr)
        return 3
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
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
