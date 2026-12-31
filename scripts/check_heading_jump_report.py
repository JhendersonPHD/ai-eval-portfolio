#!/usr/bin/env python3
"""check_heading_jump_report.py — W335 corpus-level heading JUMP report.

Read-only, stdlib-only, deterministic, offline. Scans ``site/*.html`` and
summarises skipped h1-h6 levels as one Markdown table plus a JSON payload.

Scope split (no duplicated ownership):
  * scripts/check_a11y_headings.py (W177) owns per-page heading findings
    (`h1_missing`, `h1_multiple`, `heading_skip`, landmarks).
  * scripts/check_heading_skip_links.py (W171) owns skip-link resolution.
  * scripts/heading_outline_depth_cli.py (W118) owns outline DEPTH budget.
  * this CLI owns the axis none of them answers: which jump PAIRS the corpus
    actually contains, how often, in which files, and which heading levels a
    page never uses at all. It re-derives W177's skip law verbatim so the
    report is self-contained and its jump set is provably identical to
    W177's `heading_skip` findings (parity is a test, not a claim).

Laws (exit 0 clean / 2 jumps found / 1 usage or IO error):
  J1 jump        — in document order a heading is >= 2 levels deeper than its
                   predecessor (h2 -> h4). Rises and same-level steps are
                   legal. A page with NO <h1> has an unresolvable outline
                   root, so its jumps are census-only (`no_h1`), exactly as
                   W177 defers them — never double-flagged, never silent.
  L1 level census — per page, which of h1..h6 appear and which are absent;
                   corpus-wide usage counts per level.

Content inside <script>/<style>/comments never counts (html.parser CDATA).
No network, no browser, no writes except --out/--json-out.

Schema: l3-portfolio/heading-jump-report/v1
Importable: parse_headings, page_report, audit, render_md, main.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/heading-jump-report/v1"
VERSION = "1.0.0"

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
DEFAULT_ROOT = REPO / "site"

_HEADING_LEVELS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}
ALL_LEVELS = (1, 2, 3, 4, 5, 6)
_WS_RE = re.compile(r"\s+")


class _OutlineParser(HTMLParser):
    """Collect (level, line, text) for every heading in document order."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.headings: List[Tuple[int, int, str]] = []
        self._open: Optional[int] = None
        self._buf: List[str] = []

    def handle_starttag(self, tag, attrs) -> None:
        level = _HEADING_LEVELS.get(tag)
        if level is None:
            return
        self._flush()
        self._open = level
        self._buf = []
        self.headings.append((level, self.getpos()[0], ""))

    def handle_startendtag(self, tag, attrs) -> None:
        level = _HEADING_LEVELS.get(tag)
        if level is not None:
            self._flush()
            self.headings.append((level, self.getpos()[0], ""))

    def handle_data(self, data) -> None:
        if self._open is not None:
            self._buf.append(data)

    def handle_endtag(self, tag) -> None:
        if _HEADING_LEVELS.get(tag) is not None:
            self._flush()

    def _flush(self) -> None:
        if self._open is None or not self.headings:
            self._open = None
            self._buf = []
            return
        text = _WS_RE.sub(" ", "".join(self._buf)).strip()
        level, line, _ = self.headings[-1]
        self.headings[-1] = (level, line, text)
        self._open = None
        self._buf = []

    def close(self) -> None:  # noqa: D102 - flush a document-truncated heading
        super().close()
        self._flush()


def parse_headings(text: str) -> List[Tuple[int, int, str]]:
    """-> [(level, line, text)] in document order."""
    p = _OutlineParser()
    p.feed(text)
    p.close()
    return p.headings


def page_report(headings: List[Tuple[int, int, str]]) -> Dict[str, Any]:
    """One page -> {no_h1, jumps, levels_used, levels_absent, max_level}."""
    levels = [lv for lv, _, _ in headings]
    used = sorted(set(levels))
    jumps: List[Dict[str, Any]] = []
    no_h1 = 1 not in levels
    if not no_h1:
        prev = levels[0]
        for level, line, text in headings[1:]:
            if level > prev + 1:
                jumps.append({"from": prev, "to": level, "line": line,
                              "text": text[:80]})
            prev = level
    return {
        "no_h1": no_h1,
        "headings": len(headings),
        "jumps": jumps,
        "levels_used": used,
        "levels_absent": [lv for lv in ALL_LEVELS if lv not in used],
        "max_level": max(levels) if levels else 0,
    }


def collect_targets(root: Path,
                    files: Optional[List[Path]] = None) -> List[Path]:
    """Explicit --files win; otherwise rglob root/*.html, hidden dirs skipped."""
    if files:
        return sorted(p for p in files if p.is_file())
    if not root.is_dir():
        raise NotADirectoryError(f"root dir not found: {root}")
    return sorted(
        p for p in root.rglob("*.html")
        if not any(part.startswith(".") for part in p.relative_to(root).parts)
    )


def _label(path: Path, root: Path, explicit: bool) -> str:
    if explicit:
        return path.name
    try:
        return str(path.relative_to(root))
    except ValueError:
        return path.name


def audit(root: Path, files: Optional[List[Path]] = None) -> Dict[str, Any]:
    """Audit every target -> the full report payload (no clock, no I/O side
    effects beyond reading)."""
    targets = collect_targets(root, files)
    explicit = bool(files)
    pages: List[Dict[str, Any]] = []
    pairs: Dict[str, Dict[str, Any]] = {}
    usage = {lv: 0 for lv in ALL_LEVELS}
    no_h1_files: List[str] = []
    jump_total = 0

    for path in targets:
        text = path.read_text(encoding="utf-8", errors="replace")
        rep = page_report(parse_headings(text))
        label = _label(path, root, explicit)
        if rep["no_h1"]:
            no_h1_files.append(label)
        for lv in rep["levels_used"]:
            usage[lv] += 1
        for j in rep["jumps"]:
            jump_total += 1
            pair = f"h{j['from']}->h{j['to']}"
            slot = pairs.setdefault(pair, {"pair": pair, "count": 0,
                                           "files": []})
            slot["count"] += 1
            if label not in slot["files"]:
                slot["files"].append(label)
        pages.append({"file": label, **rep})

    pair_list = sorted(pairs.values(),
                       key=lambda v: (-v["count"], v["pair"]))
    for slot in pair_list:
        slot["files"] = sorted(slot["files"])
    pages.sort(key=lambda v: (-len(v["jumps"]), v["file"]))

    return {
        "schema": SCHEMA,
        "version": VERSION,
        "root": str(root),
        "meta": {
            "files": len(targets),
            "files_with_jumps": sum(1 for p in pages if p["jumps"]),
            "jumps": jump_total,
            "no_h1_files": len(no_h1_files),
            "levels_never_used": [lv for lv in ALL_LEVELS if usage[lv] == 0],
        },
        "jump_pairs": pair_list,
        "level_usage": {f"h{lv}": usage[lv] for lv in ALL_LEVELS},
        "no_h1": sorted(no_h1_files),
        "files": pages,
    }


def _md(text: str) -> str:
    """Escape a value for a Markdown table cell."""
    return text.replace("\\", "\\\\").replace("|", "\\|").replace(
        "\n", " ").replace("\r", " ")


def render_md(rep: Dict[str, Any]) -> str:
    m = rep["meta"]
    out: List[str] = [
        "# Heading jump report",
        "",
        f"- schema: `{rep['schema']}`",
        f"- root: `{rep['root']}`",
        f"- files: {m['files']}, with jumps: {m['files_with_jumps']}, "
        f"jumps: {m['jumps']}, files without h1: {m['no_h1_files']}",
        f"- levels never used anywhere: "
        f"{', '.join('h%d' % lv for lv in m['levels_never_used']) or 'none'}",
        "",
        "## Jump pairs",
        "",
    ]
    if rep["jump_pairs"]:
        out += ["| Pair | Count | Files |", "| :--- | ---: | :--- |"]
        for slot in rep["jump_pairs"]:
            files = ", ".join(slot["files"])
            out.append(f"| {slot['pair']} | {slot['count']} | {_md(files)} |")
    else:
        out.append("_No level jumps._")
    out += ["", "## Level usage (files containing each level)", "",
            "| Level | Files |", "| :--- | ---: |"]
    for lv in ALL_LEVELS:
        out.append(f"| h{lv} | {rep['level_usage'][f'h{lv}']} |")
    out += ["", "## Pages by jump count", ""]
    if any(p["jumps"] for p in rep["files"]):
        out += ["| File | Jumps | Headings | Absent levels | Detail |",
                "| :--- | ---: | ---: | :--- | :--- |"]
        for p in rep["files"]:
            if not p["jumps"]:
                continue
            detail = "; ".join(
                f"{j['from']}->{j['to']} L{j['line']}"
                + (f" “{j['text']}”" if j["text"] else "")
                for j in p["jumps"])
            absent = ", ".join(f"h{lv}" for lv in p["levels_absent"]) or "none"
            out.append(f"| {_md(p['file'])} | {len(p['jumps'])} | "
                       f"{p['headings']} | {absent} | {_md(detail)} |")
    else:
        out.append("_No page contains a level jump._")
    if rep["no_h1"]:
        out += ["", "## Files without h1 (jumps census-only)", ""]
        out += [f"- `{_md(f)}`" for f in rep["no_h1"]]
    return "\n".join(out) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Corpus-level h1-h6 heading jump report (offline, "
                    "read-only, stdlib).")
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT,
                    help="directory scanned recursively for *.html")
    ap.add_argument("--files", type=Path, nargs="*", default=None,
                    help="explicit files instead of --root")
    ap.add_argument("--out", type=Path, default=None,
                    help="write the Markdown report here")
    ap.add_argument("--json-out", type=Path, default=None,
                    help="write the JSON payload here")
    ap.add_argument("--json", action="store_true",
                    help="print JSON instead of Markdown")
    args = ap.parse_args(argv)

    try:
        rep = audit(args.root, args.files)
    except (NotADirectoryError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    md = render_md(rep)
    if args.out:
        args.out.write_text(md, encoding="utf-8")
    if args.json_out:
        args.json_out.write_text(
            json.dumps(rep, indent=2, ensure_ascii=False,
                       sort_keys=False) + "\n", encoding="utf-8")
    print(json.dumps(rep, indent=2, ensure_ascii=False) if args.json else md,
          end="" if args.json else "\n")
    return 2 if rep["meta"]["jumps"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
