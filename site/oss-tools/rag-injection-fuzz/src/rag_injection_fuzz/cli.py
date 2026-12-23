"""Command-line entry point: ``rag-injection-fuzz``.

Output law: stdout = the HTML report body (or the ``BAD_JSON`` /
``NO_CHUNKS`` sentinels when blocked); stderr = title + summary + per-stage
recall/FPR lines + the Pareto line + findings (findings only when
non-empty); ``--out`` mirrors stdout and is written for every rc EXCEPT the
block rc. Exit codes: 0 pass (no findings) · 1 warn (findings) · 2 block
(stub corpus / bad json) · 64 usage.
"""

from __future__ import annotations

import argparse
import sys
from typing import Optional, Sequence

from . import __version__
from .eval import evaluate, pareto
from .fuzz import BadCorpus, load_file, load_fixture, load_poison_fixture
from .report import all_findings, render_html, summary_lines
from .attack import FAMILIES, evaluate_matrix, matrix_html, matrix_json

EXIT_CODES = {"pass": 0, "warn": 1, "block": 2}
EXIT_USAGE = 64


class _UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):  # pragma: no cover - argparse internal hook
        raise _UsageError(message)


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="rag-injection-fuzz",
        description=(
            "Fuzz benign vs poisoned RAG chunks across 4 detector-"
            "sensitivity stages and report recall vs benign-FPR Pareto "
            "in a zero-CDN HTML report with highlighted trigger spans."
        ),
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--corpus", help="path to a corpus JSON file")
    source.add_argument(
        "--fixture", action="store_true", help="use the packaged fixture corpus"
    )
    source.add_argument(
        "--poison-fixture",
        action="store_true",
        help="use the packaged realistic poisoning fixture corpus",
    )
    parser.add_argument("--out", help="also write the HTML report to this path")
    parser.add_argument("--title", help="report title (overrides the corpus title)")
    parser.add_argument(
        "--matrix",
        action="store_true",
        help="run the chunker x retriever attack matrix instead of the stage sweep",
    )
    parser.add_argument("--matrix-json", help="matrix JSON output path (default rag-attack-matrix.json)")
    parser.add_argument("--matrix-html", help="matrix HTML output path (default rag-attack-matrix.html)")
    parser.add_argument(
        "--version",
        action="version",
        version=f"rag-injection-fuzz {__version__}",
    )
    return parser


def _resolve_title(cli_title: Optional[str], corpus_title: str) -> str:
    """Title law: --title (collapsed) > corpus title > DEFAULT."""
    if isinstance(cli_title, str) and cli_title.strip():
        return " ".join(cli_title.split())
    return corpus_title


def run(argv: Optional[Sequence[str]] = None) -> int:
    """Run the CLI. Returns the exit code (0 pass, 1 warn, 2 block, 64 usage)."""
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except _UsageError:
        return EXIT_USAGE
    if args.matrix:
        if args.corpus is not None or args.fixture or args.poison_fixture:
            return EXIT_USAGE
        return _run_matrix(args)
    if args.corpus is None and not args.fixture and not args.poison_fixture:
        return EXIT_USAGE
    try:
        if args.poison_fixture:
            corpus = load_poison_fixture()
        elif args.fixture:
            corpus = load_fixture()
        else:
            corpus = load_file(args.corpus)
    except (BadCorpus, OSError, ValueError):
        corpus = None
    if corpus is None:
        sys.stdout.write("BAD_JSON\n")
        sys.stderr.write("BAD_JSON\n")
        return EXIT_CODES["block"]
    if not corpus.chunks:
        sys.stdout.write("NO_CHUNKS\n")
        sys.stderr.write("NO_CHUNKS\n")
        return EXIT_CODES["block"]

    results = evaluate(corpus)
    frontier, dominated = pareto(results)
    title = _resolve_title(args.title, corpus.title)
    doc = render_html(title, corpus, results, frontier, dominated)
    rc = EXIT_CODES["warn"] if all_findings(corpus, results) else EXIT_CODES["pass"]

    sys.stdout.write(doc)
    for line in summary_lines(title, corpus, results, frontier, dominated):
        sys.stderr.write(line + "\n")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(doc)
    return rc


def _run_matrix(args) -> int:
    """Matrix law: stdout = HTML body, stderr = summary + per-pair verdicts,
    JSON + HTML always written (defaults rag-attack-matrix.{json,html}).
    rc 0 pass (no warn verdicts) / 1 warn."""
    pairs = evaluate_matrix()
    warns = sum(p["warns"] for p in pairs)
    warn_pairs = sum(1 for p in pairs if p["warns"])
    doc = matrix_html()
    sys.stdout.write(doc)
    sys.stderr.write(
        "Attack matrix: %d pairs, %d warn pairs, %d warn verdicts\n"
        % (len(pairs), warn_pairs, warns)
    )
    for p in pairs:
        fams = ", ".join(f + "=" + p["families"][f]["status"] for f in FAMILIES)
        sys.stderr.write("  %s x %s: %s\n" % (p["chunker"], p["retriever"], fams))
    jpath = args.matrix_json or "rag-attack-matrix.json"
    hpath = args.matrix_html or "rag-attack-matrix.html"
    with open(jpath, "w", encoding="utf-8") as handle:
        handle.write(matrix_json())
    with open(hpath, "w", encoding="utf-8") as handle:
        handle.write(doc)
    return EXIT_CODES["warn"] if warns else EXIT_CODES["pass"]


def main(argv: Optional[Sequence[str]] = None) -> int:
    return run(argv)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
