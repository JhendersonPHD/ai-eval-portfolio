#!/usr/bin/env python3
"""Benchmark-card gate (MIT-licensed, ft7 Wave 424, L3 Portfolio).

Validates that site/recruiter-benchmark-card.json stays aligned with
site/recruiter-benchmark-card.html: heading outline, the 3 commands,
air-gap (no L2/consulting/SOW leakage), metric-footnote arithmetic, and
MIT OSS tool proof on disk. Stdlib only. Exit 0 pass, 1 fail, 2 usage/IO.
"""
from __future__ import annotations

import argparse
import json
import re
import html as _html
import sys
from pathlib import Path

LEAKS = ("Gla\u0073sThorn", "192.168.", "10.0.", "172.16.", "consulting", "SOW", "statement of work")
_HEADING_RE = re.compile(r"<h([12])[^>]*>(.*?)</h\1>", re.S | re.I)
_TAG_RE = re.compile(r"<[^>]+>")


def _kind(v: object) -> str:
    """JSON type name of v.

    W598 zero-leak law: a validation error reports the TYPE of the offending
    field, never its value (CWE-209), so a malformed card can never echo its
    content into a CI log.
    """
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, int):
        return "int"
    if isinstance(v, float):
        return "float"
    if isinstance(v, str):
        return "str"
    if isinstance(v, list):
        return "list"
    if isinstance(v, dict):
        return "dict"
    return type(v).__name__


def _load(path: str, what: str) -> str:
    """Read a text input without echoing its path or content (CWE-209)."""
    try:
        return Path(path).read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise ValueError(f"{what} file is not valid UTF-8 text") from None
    except OSError:
        raise ValueError(f"{what} file could not be read") from None


def _load_json(path: str, what: str) -> object:
    try:
        return json.loads(_load(path, what))
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"{what} file is not valid JSON (line {exc.lineno}, column {exc.colno})"
        ) from None
    except RecursionError:
        raise ValueError(f"{what} JSON is nested too deeply") from None


class _ArgParser(argparse.ArgumentParser):
    """ArgumentParser whose errors never quote an argv token (CWE-209)."""

    def error(self, message: str):
        self.print_usage(sys.stderr)
        print(f"{self.prog}: error: invalid command line (argument value withheld)",
              file=sys.stderr)
        raise SystemExit(2)


def extract_headings(html: str) -> list[dict]:
    out = []
    for level, inner in _HEADING_RE.findall(html):
        text = re.sub(r"\s+", " ", _TAG_RE.sub("", inner)).strip()
        if text:
            out.append({"level": int(level), "text": text})
    return out


def check_card(card: object, html: str, root: Path) -> dict:
    errors: list[str] = []
    if not isinstance(card, dict):
        return {"passes": False, "errors": ["card is not a JSON object"], "checks": {}}
    html = _html.unescape(html)
    outline = extract_headings(html)
    if card.get("heading_outline") != outline:
        errors.append("heading_outline does not match HTML h1/h2 outline")
    for i, cmd in enumerate(card.get("commands", [])):
        if cmd not in html:
            errors.append(f"commands[{i}] missing from HTML")
    if not card.get("commands") or len(card["commands"]) != 3:
        errors.append("expected exactly 3 commands")
    leaks_found = card.get("air_gap_leaks")
    if leaks_found:
        errors.append(
            f"air_gap_leaks must be empty; got {_kind(leaks_found)} "
            f"with {len(leaks_found) if hasattr(leaks_found, '__len__') else '?'} entries"
        )
    for leak in LEAKS:
        if leak in html:
            errors.append(f"air-gap leak in HTML: {leak}")
    fn = card.get("footnote", {})
    if fn.get("total_collected") != fn.get("tests_collected", -1) + fn.get("matcher_bench_collected", -2):
        errors.append("footnote total_collected != tests_collected + matcher_bench_collected")
    pinned = card.get("pinned_subset", {})
    if not (0 < pinned.get("passed", 0) <= fn.get("tests_collected", 0)):
        errors.append("pinned_subset.passed must be in (0, tests_collected]")
    proof = root / "site" / "oss-tools" / "token_f1_gate.py"
    if not proof.exists() or "MIT" not in proof.read_text(encoding="utf-8", errors="replace"):
        errors.append("MIT proof missing: token_f1_gate.py without MIT header")
    licenses = list((root / "site" / "oss-tools").glob("*/LICENSE"))
    if not licenses or not any("MIT" in p.read_text(encoding="utf-8", errors="replace") for p in licenses):
        errors.append("no MIT LICENSE file under site/oss-tools/*/")
    return {"passes": not errors, "errors": errors,
            "checks": {"headings": len(outline), "commands": len(card.get("commands", [])),
                       "mit_licenses": len(licenses)}}


def demo_data() -> tuple[dict, str]:
    """Synthetic card + HTML pair (no file IO): outline, 3 commands,
    footnote 15 = 10 + 5, pinned 3, no leaks. Caller supplies a temp root."""
    html = (
        "<h1>Recruiter Benchmark Card</h1><h2>In 15 seconds</h2>"
        "<pre>python3 run_all_benchmarks.py --summary\n"
        "pytest -q &amp;&amp; pytest -q matcher-bench/tests\n"
        "python3 ../build/preflight_publish_audit.py --dry-run</pre>"
    )
    card = {
        "heading_outline": [{"level": 1, "text": "Recruiter Benchmark Card"},
                            {"level": 2, "text": "In 15 seconds"}],
        "commands": ["python3 run_all_benchmarks.py --summary",
                     "pytest -q && pytest -q matcher-bench/tests",
                     "python3 ../build/preflight_publish_audit.py --dry-run"],
        "air_gap_leaks": [],
        "footnote": {"tests_collected": 10, "matcher_bench_collected": 5,
                     "total_collected": 15},
        "pinned_subset": {"passed": 3},
    }
    return card, html


def main(argv=None) -> int:
    ap = _ArgParser(description="Recruiter benchmark card gate")
    ap.add_argument("--demo", action="store_true",
                    help="check a synthetic in-memory card (no files read)")
    ap.add_argument("--html", default="site/recruiter-benchmark-card.html")
    ap.add_argument("--json", dest="json_file", default="site/recruiter-benchmark-card.json")
    ap.add_argument("--root", default=".")
    ap.add_argument("--as-json", action="store_true")
    args = ap.parse_args(argv)
    if args.demo:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "site/oss-tools/demo").mkdir(parents=True)
            (root / "site/oss-tools/token_f1_gate.py").write_text('"""MIT-licensed."""')
            (root / "site/oss-tools/demo/LICENSE").write_text("MIT License")
            card, html = demo_data()
            result = check_card(card, html, root)
    else:
        try:
            html = _load(args.html, "html")
            card = _load_json(args.json_file, "card")
            result = check_card(card, html, Path(args.root))
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
    if args.as_json:
        print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    else:
        print("PASS" if result["passes"] else "FAIL")
        for e in result["errors"]:
            print(f"  - {e}")
    return 0 if result["passes"] else 1


if __name__ == "__main__":
    sys.exit(main())
