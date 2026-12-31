"""Command-line entry point: ``mcp-firewall-scan``."""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence

from . import __version__
from .fixtures import load_fixture, normalise
from .model import ScanReport
from .report import render_html, render_json
from .scanner import DEFAULT_MAX_DESCRIPTION_CHARS, ToolListScanner

EXIT_CODES = {"pass": 0, "warn": 1, "block": 2}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mcp-firewall-scan",
        description="Scan MCP tools/list schemas for hidden prompt injection, tool shadowing, and rug-pull drift.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"mcp-firewall-scan {__version__}",
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument("tools_json", nargs="?", help="path to a tools.json file (or '-' for stdin)")
    source.add_argument("--endpoint", help="URL returning {'tools': [...]} or a JSON-RPC result (stdlib urllib)")
    source.add_argument("--fixture", action="store_true", help="scan the bundled synthetic fixture")
    parser.add_argument("--before", help="earlier snapshot, to detect rug-pull drift")
    parser.add_argument("--after", help="later snapshot (defaults to the positional tool list)")
    parser.add_argument("--out", help="write the interactive HTML report here")
    parser.add_argument("--json-out", help="write the machine-readable summary here")
    parser.add_argument("--max-description-chars", type=int, default=DEFAULT_MAX_DESCRIPTION_CHARS)
    parser.add_argument("--quiet", action="store_true", help="print nothing on stdout")
    return parser


def load_json_source(path: str) -> Any:
    if path == "-":
        return json.load(sys.stdin)
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def fetch_endpoint(url: str, timeout: float = 10.0) -> Any:
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": f"mcp-firewall-scan/{__version__}"})
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - caller-supplied URL
        return json.loads(response.read().decode("utf-8"))


def _write(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def run(
    argv: Optional[Sequence[str]] = None,
    *,
    stdout: Any = None,
    stderr: Any = None,
) -> int:
    """Run the CLI. Returns the process exit code (0 pass, 1 warn, 2 block)."""
    out = stdout if stdout is not None else sys.stdout
    err = stderr if stderr is not None else sys.stderr
    args = build_parser().parse_args(argv)

    # --fixture is a fixed synthetic artifact: pin the clock (epoch sentinel)
    # so two runs are byte-identical; live scans keep wall-clock time.
    scanned_at = ("1970-01-01T00:00:00Z" if getattr(args, "fixture", False)
                  else datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))

    if args.fixture:
        tools: List[Dict[str, Any]] = load_fixture()
        source = "fixture:tools.json"
    elif args.endpoint:
        tools = normalise(fetch_endpoint(args.endpoint))
        source = args.endpoint
    elif args.tools_json:
        tools = normalise(load_json_source(args.tools_json))
        source = args.tools_json
    else:
        err.write("mcp-firewall-scan: pass a tools.json path, --endpoint, or --fixture\n")
        return 64

    before = normalise(load_json_source(args.before)) if args.before else None
    after = normalise(load_json_source(args.after)) if args.after else None

    scanner = ToolListScanner(max_description_chars=args.max_description_chars)
    report: ScanReport = scanner.scan(
        tools,
        source=source,
        before=before,
        after=after,
        scanner_version=__version__,
        scanned_at=scanned_at,
    )

    if args.out:
        _write(args.out, render_html(report))
    if args.json_out:
        _write(args.json_out, render_json(report))
    if not args.out and not args.quiet:
        out.write(render_json(report) + "\n")
    if not args.quiet:
        counts = report.counts
        out.write(
            f"{report.decision.upper()}: {report.tool_count} tools scanned, "
            + ", ".join(f"{counts[s]} {s}" for s in ("critical", "high", "medium", "low", "info") if counts[s])
            + f" | risk score {report.score}"
            + (f" | report {args.out}" if args.out else "")
            + "\n"
        )
    return EXIT_CODES[report.decision]


def main(argv: Optional[Sequence[str]] = None) -> int:
    return run(argv)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
