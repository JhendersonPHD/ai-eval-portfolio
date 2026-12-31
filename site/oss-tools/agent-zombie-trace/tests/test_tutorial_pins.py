"""Tutorial-fidelity pins: docs/TUTORIAL.md must not drift from the code.

DB6 (wave 237): the tutorial's embedded JSONL block parses under the strict
loader, analyzes to exactly the verdicts/totals the document claims, and the
verified CLI summary, error messages, JSON-twin excerpt, and exit-code law
appear verbatim. Air-gap laws: no Work2027 mention, no raw RFC1918 LAN IPs.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from agent_zombie_trace import (  # noqa: E402
    analyze,
    parse_jsonl,
    span_families,
)

TUTORIAL = Path(__file__).resolve().parents[1] / "docs" / "TUTORIAL.md"

SUMMARY_LINE = (
    "ZOMBIE: 14 spans, 1 silent-zombie run(s), 1 retry run(s), 2100 wasted "
    "tokens [t-research-agent=zombie, t-flaky-sync=retry, t-quiet-success=clean]"
)
_RFC1918 = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
    r"|192\.168\.\d{1,3}\.\d{1,3}"
    r"|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b"
)


def _tutorial_text() -> str:
    return TUTORIAL.read_text(encoding="utf-8")


def _jsonl_blocks(text: str) -> list:
    return re.findall(r"```jsonl\n(.*?)```", text, re.DOTALL)


def test_t6_tutorial_exists_and_is_substantial():
    raw = _tutorial_text()
    assert len(raw) > 4000
    assert raw.startswith("# agent-zombie-trace")


def test_t6_exactly_one_jsonl_block():
    assert len(_jsonl_blocks(_tutorial_text())) == 1


def test_t6_tutorial_demo_block_parses_strictly():
    spans = parse_jsonl(_jsonl_blocks(_tutorial_text())[0])
    assert len(spans) == 14


def test_t6_tutorial_demo_analysis_laws():
    report = analyze(parse_jsonl(_jsonl_blocks(_tutorial_text())[0]))
    assert report.verdict == "zombie"
    assert report.span_count == 14
    assert (report.tokens_in, report.tokens_out) == (3180, 860)
    assert report.wasted_tokens == 2100
    assert (report.zombie_runs, report.retry_runs) == (1, 1)


def test_t6_tutorial_demo_per_trace_verdicts():
    report = analyze(parse_jsonl(_jsonl_blocks(_tutorial_text())[0]))
    assert [t.trace_id for t in report.traces] == [
        "t-research-agent", "t-flaky-sync", "t-quiet-success"]
    assert [t.verdict for t in report.traces] == ["zombie", "retry", "clean"]
    assert [t.wasted_tokens for t in report.traces] == [1920, 180, 0]


def test_t6_tutorial_demo_span_families():
    report = analyze(parse_jsonl(_jsonl_blocks(_tutorial_text())[0]))
    assert span_families(report) == {
        "ra-crawl-1": "zombie", "ra-crawl-2": "zombie", "ra-crawl-3": "zombie",
        "fs-post-1": "retry", "fs-post-2": "retry", "fs-post-3": "retry",
    }


def test_t6_summary_line_verbatim_in_tutorial():
    assert SUMMARY_LINE in _tutorial_text()


def test_t6_error_examples_verbatim_in_tutorial():
    text = _tutorial_text()
    assert "provide a JSONL source path, '-' for stdin, or --fixture" in text
    assert "give either --fixture or a source path, not both" in text
    assert "line 2: duplicate span_id 'y' in trace 'x'" in text


def test_t6_json_twin_totals_verbatim_in_tutorial():
    text = _tutorial_text()
    for needle in ('"tokens_in": 3180', '"tokens_out": 860',
                   '"wasted_tokens": 2100', '"spans": 14',
                   '"schema": "agent-zombie-trace/1.0"'):
        assert needle in text


def test_t6_exit_code_law_in_tutorial():
    assert "`0` clean, `1` retry, `2` zombie, `64` usage" in _tutorial_text()


def test_t6_no_rfc1918_lan_ips():
    assert not _RFC1918.search(_tutorial_text())


def test_t6_airgap_no_work2027_leak():
    assert "work2027" not in _tutorial_text().lower()
