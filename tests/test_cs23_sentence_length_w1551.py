"""W451: CS 23 (zero-flicker) prose sentences stay inside the R1 budget.

check_case_study_readability's R1 law flags visible-text sentences longer
than --long-sentence-words (default 40). Four prose blocks on this page were
41-59 words of genuine copy (a sandbox pointer paragraph and three Limitations
list items) — the reader, not the extractor, is the victim there. The rest of
the page's R1 hits are joins the gate produces across <pre>/nav boundaries
(headings fused with command blocks, 141-405 "words"); those are gate-precision
work, logged for the next wave, and must not be "fixed" by gaming this test.

This test therefore pins the four real sentences element-by-element: it
extracts each edited block's own visible text, runs the gate's own splitter,
and asserts no sentence exceeds the default budget. If the prose grows back,
the gate's own library says so here first.
"""
import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "site" / "case-studies" / "zero-flicker-viseme-motion-graph-avatar.html"
LONG_WORDS = 40  # scripts/check_case_study_readability.py --long-sentence-words default

_spec = importlib.util.spec_from_file_location(
    "check_case_study_readability_w451", ROOT / "scripts" / "check_case_study_readability.py")
gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate)

# the four blocks split in W451, keyed by a stable phrase in each
BLOCKS = (
    "Enter any utterance",
    "V1 Cold-Path Baseline",
    "Wave 7 Audit Boundaries",
    "Phrase-Bank Vocabulary Ceiling",
)


def _visible(fragment: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment)).strip()


def _block(key: str) -> str:
    html = PAGE.read_text(encoding="utf-8")
    hits = [m for m in re.finditer(r"<(p|li)\b[^>]*>.*?</\1>", html, re.S) if key in m.group(0)]
    assert len(hits) == 1, f"{key!r} is not a unique block anchor ({len(hits)} hits)"
    return hits[0].group(0)


def test_each_split_block_is_within_the_r1_budget():
    for key in BLOCKS:
        frag = _block(key)
        # drop the <strong> label: the gate measures the sentence prose
        body = _visible(re.sub(r"<strong>.*?</strong>", "", frag))
        sentences = gate.split_sentences(body)
        assert sentences, key
        worst = max(len(s.split()) for s in sentences)
        assert worst <= LONG_WORDS, f"{key!r}: {worst}-word sentence still over R1"
