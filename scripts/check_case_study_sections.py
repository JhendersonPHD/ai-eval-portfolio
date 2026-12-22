#!/usr/bin/env python3
"""check_case_study_sections.py — fail any case-study page that is missing a
mandatory evidence section, or whose sections are hollow.

THE LAW
-------
Every `site/case-studies/*.html` must carry, inside one
`<!-- cs-evidence:start -->` … `<!-- cs-evidence:end -->` block, all four
sections marked `data-cs-section`:

    method        ordered list, >= MIN_METHOD_CHARS characters of prose
    results       a chart (`data-cs-chart`) whose every `data-cs-value` string
                  appears verbatim in the page outside the block
    limitations   >= 1 list item, each >= MIN_ITEM_CHARS characters
    reproduce     a `<pre><code>` command, a declared
                  `data-cs-repro-scope`, and — when the scope is
                  `artifact-only` — the disclosure sentence

Each rule below exists because a section can be present and still empty of
evidence, which is worse than missing: it looks compliant.

    block_missing            no cs-evidence block at all
    block_duplicated         more than one block (two templates disagreeing)
    block_unterminated       a start marker with no end marker
    section_missing          one of the four sections is absent
    section_empty            section has no prose at all
    method_too_thin          method prose under the floor
    method_not_ordered       method steps are not an ordered list
    results_chart_missing    no `data-cs-chart` element in the results section
    results_value_untraceable a chart value that the page's own text never states
    limitations_too_few      no list item
    limitations_item_too_thin an item under the character floor
    reproduce_command_missing no `<pre><code>` in the reproduce section
    reproduce_command_empty  the command block is blank
    reproduce_scope_missing  no `data-cs-repro-scope` declaration
    reproduce_scope_unknown  a scope outside {artifact-only, full}
    reproduce_scope_undisclosed
                             `artifact-only` without the sentence saying what
                             cannot be re-derived
    reproduce_path_missing   a repo-relative path in the command that is not
                             on disk — a copy-paste command that fails
    block_outside_main       the block escaped `<main>`, so it is not in the
                             page's landmark

EXIT CODES
----------
    0  every page passes
    1  at least one violation
    2  usage error

OFFLINE: stdlib only, no network, reads the site tree and nothing else.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_DIR = REPO / "site" / "case-studies"

START = "<!-- cs-evidence:start -->"
END = "<!-- cs-evidence:end -->"

REQUIRED = ("method", "results", "limitations", "reproduce")
SCOPES = ("artifact-only", "full")
MIN_METHOD_CHARS = 120
MIN_ITEM_CHARS = 20
DISCLOSURE = "cannot be re-derived here"

RULES = (
    "block_missing", "block_duplicated", "block_unterminated",
    "section_missing", "section_empty",
    "method_too_thin", "method_not_ordered",
    "results_chart_missing", "results_value_untraceable",
    "limitations_too_few", "limitations_item_too_thin",
    "reproduce_command_missing", "reproduce_command_empty",
    "reproduce_scope_missing", "reproduce_scope_unknown",
    "reproduce_scope_undisclosed", "reproduce_path_missing",
    "block_outside_main",
)


def _text(fragment: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment)).strip()


def _sections(block: str) -> dict[str, str]:
    """Map `data-cs-section` value -> that section's HTML."""
    out: dict[str, str] = {}
    for m in re.finditer(r'<section\b([^>]*)data-cs-section="([^"]+)"([^>]*)>', block):
        name = m.group(2)
        depth = 0
        pos = m.start()
        # The tag pattern must consume the closing `>`, or the slice ends on a
        # dangling `</section` that survives tag-stripping as stray text and
        # makes an empty section look non-empty.
        for tag in re.finditer(r"</?section\b[^>]*>", block[pos:]):
            depth += 1 if tag.group(0).startswith("<section") else -1
            if depth == 0:
                out[name] = block[pos:pos + tag.end()]
                break
        else:
            out[name] = block[pos:]
    return out


def check_page(path: Path, repo: Path = REPO) -> list[dict]:
    """Every violation on one page, as `{file, rule, detail}` dicts."""
    rel = str(path)
    try:
        page = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [{"file": rel, "rule": "block_missing", "detail": str(exc)[:120]}]

    out: list[dict] = []

    def add(rule: str, detail: str) -> None:
        out.append({"file": rel, "rule": rule, "detail": detail})

    n_start = page.count(START)
    n_end = page.count(END)
    if n_start == 0:
        add("block_missing", "no cs-evidence block")
        return out
    if n_start > 1 or n_end > 1:
        add("block_duplicated", f"{n_start} start / {n_end} end markers")
        return out
    if n_end != 1:
        add("block_unterminated", "start marker without an end marker")
        return out

    head, rest = page.split(START, 1)
    block, tail = rest.split(END, 1)
    # The block is inside the main landmark only if the opening tag precedes it
    # and the closing tag follows it.
    if not re.search(r"<main\b", head) or "</main>" not in tail:
        add("block_outside_main", "block does not sit inside <main>")

    # The page's own prose, with the block removed: what the chart must agree with.
    outside = _text(head + tail)
    secs = _sections(block)

    for name in REQUIRED:
        if name not in secs:
            add("section_missing", f"data-cs-section=\"{name}\"")
    if any(v["rule"] == "section_missing" for v in out):
        return out

    for name in REQUIRED:
        if not _text(secs[name]):
            add("section_empty", name)

    # ---- method
    method = secs["method"]
    if len(_text(method)) < MIN_METHOD_CHARS:
        add("method_too_thin",
            f"{len(_text(method))} chars < {MIN_METHOD_CHARS}")
    if "<ol" not in method or "<li" not in method:
        add("method_not_ordered", "method must be an ordered list of steps")

    # ---- results
    results = secs["results"]
    if 'data-cs-chart="' not in results:
        add("results_chart_missing", "no data-cs-chart element")
    else:
        for value in re.findall(r'data-cs-value="([^"]*)"', results):
            probe = value.replace("&amp;", "&")
            if probe not in outside:
                add("results_value_untraceable",
                    f"chart value {value!r} is not stated anywhere in the page text")

    # ---- limitations
    limits = secs["limitations"]
    items = re.findall(r"<li[^>]*>(.*?)</li>", limits, re.S)
    if not items:
        add("limitations_too_few", "no list item")
    for item in items:
        if len(_text(item)) < MIN_ITEM_CHARS:
            add("limitations_item_too_thin",
                f"{len(_text(item))} chars < {MIN_ITEM_CHARS}: {_text(item)[:40]!r}")

    # ---- reproduce
    repro = secs["reproduce"]
    code = re.search(r"<pre[^>]*>\s*<code[^>]*>(.*?)</code>", repro, re.S)
    if not code:
        add("reproduce_command_missing", "no <pre><code> command")
    else:
        command = (code.group(1).replace("&amp;", "&").replace("&lt;", "<")
                   .replace("&gt;", ">").replace("&quot;", '"'))
        if not command.strip():
            add("reproduce_command_empty", "the command block is blank")
        else:
            for token in command.split():
                if not token.startswith(("scripts/", "tools/", "site/", "python3")):
                    continue
                if token.startswith("python3"):
                    continue
                if not (repo / token).exists():
                    add("reproduce_path_missing", f"{token} is not on disk")

    m = re.search(r'data-cs-repro-scope="([^"]*)"', repro)
    if not m:
        add("reproduce_scope_missing", "no data-cs-repro-scope declaration")
    else:
        scope = m.group(1)
        if scope not in SCOPES:
            add("reproduce_scope_unknown", f"{scope!r} not in {SCOPES}")
        elif scope == "artifact-only" and DISCLOSURE not in _text(repro):
            add("reproduce_scope_undisclosed",
                f"artifact-only without the {DISCLOSURE!r} disclosure")
    return out


def check_all(directory: Path = DEFAULT_DIR, repo: Path = REPO) -> list[dict]:
    out: list[dict] = []
    for page in sorted(directory.glob("*.html")):
        out.extend(check_page(page, repo))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Fail any case-study page missing a mandatory evidence section.")
    ap.add_argument("--files", nargs="*", default=None,
                    help="explicit page paths (default: every site/case-studies/*.html)")
    ap.add_argument("--dir", default=str(DEFAULT_DIR), help="case-study directory")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--list-rules", action="store_true", help="print rule codes and exit")
    args = ap.parse_args(argv)

    if args.list_rules:
        for rule in RULES:
            print(f"  {rule}")
        return 0

    if args.files:
        pages = [Path(f) for f in args.files]
        missing = [str(p) for p in pages if not p.is_file()]
        if missing:
            print(f"usage error: no such file: {', '.join(missing)}", file=sys.stderr)
            return 2
        violations = [v for p in pages for v in check_page(p)]
    else:
        directory = Path(args.dir)
        if not directory.is_dir():
            print(f"usage error: no such directory: {directory}", file=sys.stderr)
            return 2
        violations = check_all(directory)

    if args.json:
        print(json.dumps({"violations": violations}, indent=2, sort_keys=True))
    else:
        for v in violations:
            print(f"{v['file']}: {v['rule']}: {v['detail']}")
        pages = len(args.files) if args.files else len(list(Path(args.dir).glob("*.html")))
        print(f"\nSUMMARY: {pages} page(s) checked · {len(violations)} violation(s)")
    return 1 if violations else 0


if __name__ == "__main__":
    raise SystemExit(main())
