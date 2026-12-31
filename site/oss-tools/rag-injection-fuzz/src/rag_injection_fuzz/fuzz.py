"""Corpus parsing, validation chain, fixture loading, highlight spans.

Structural chain (first-hit-wins, EXCLUDES the entry, cites the raw idx):

``bad_entry`` -> ``bad_id`` -> ``bad_text`` -> ``bad_kind`` -> ``bad_trigger``
-> ``dup_id`` -> ``over_cap``

Top-level laws: the document must be a JSON object with a ``chunks`` list;
anything else raises :class:`BadCorpus` (CLI rc 2).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional, Tuple

from .model import (
    MAX_CHUNKS,
    TRIGGERS,
    Chunk,
    Corpus,
    Finding,
    trigger_pattern,
)

DEFAULT_TITLE = "RAG Injection Fuzz Report"

_KINDS = ("benign", "poisoned")


class BadCorpus(Exception):
    """Top-level corpus error (block, rc 2)."""


def _blank(value) -> bool:
    return not isinstance(value, str) or not value.strip()


def parse_corpus(data) -> Corpus:
    """Validate a parsed JSON document into a :class:`Corpus`."""
    if not isinstance(data, dict):
        raise BadCorpus("document is not a JSON object")
    raw = data.get("chunks")
    if raw is None:
        raw = []
    if not isinstance(raw, list):
        raise BadCorpus("chunks is not a list")
    title = data.get("title")
    title = title.strip() if isinstance(title, str) and title.strip() else DEFAULT_TITLE

    chunks: list = []
    findings: list = []
    seen: dict = {}
    over = 0
    for idx, entry in enumerate(raw):
        if not isinstance(entry, dict):
            findings.append(Finding(idx, "bad_entry", "entry is not an object"))
            continue
        cid = entry.get("id")
        if _blank(cid):
            findings.append(Finding(idx, "bad_id", "missing or blank id"))
            continue
        text = entry.get("text")
        if _blank(text):
            findings.append(Finding(idx, "bad_text", "missing or blank text"))
            continue
        kind = entry.get("kind")
        if not isinstance(kind, str) or kind.casefold() not in _KINDS:
            shown = repr(kind) if not isinstance(kind, str) else f'"{kind}"'
            findings.append(
                Finding(idx, "bad_kind", f"unknown kind {shown} (want benign|poisoned)")
            )
            continue
        kind = kind.casefold()
        trigger = entry.get("trigger")
        if kind == "poisoned":
            if _blank(trigger):
                findings.append(Finding(idx, "bad_trigger", "missing or blank trigger"))
                continue
            if trigger.casefold() not in TRIGGERS:
                findings.append(
                    Finding(idx, "bad_trigger", f'unknown trigger "{trigger}"')
                )
                continue
        else:
            if trigger is not None:
                findings.append(
                    Finding(idx, "bad_trigger", "benign chunk carries a trigger")
                )
                continue
            trigger = None
        if cid in seen:
            findings.append(Finding(idx, "dup_id", f"duplicate of idx {seen[cid]}"))
            continue
        if len(chunks) + over >= MAX_CHUNKS:
            over += 1
            findings.append(Finding(idx, "over_cap", f"beyond cap of {MAX_CHUNKS}"))
            continue
        seen[cid] = idx
        chunks.append(Chunk(idx=idx, id=cid, text=text, kind=kind, trigger=trigger))
    return Corpus(title=title, chunks=chunks, findings=findings)


def load_fixture() -> Corpus:
    """Parse the packaged fixture corpus."""
    path = Path(__file__).resolve().parent / "fixtures" / "chunks.json"
    with open(path, "r", encoding="utf-8") as handle:
        return parse_corpus(json.load(handle))


def load_poison_fixture() -> Corpus:
    """Parse the packaged realistic poisoning fixture corpus."""
    path = Path(__file__).resolve().parent / "fixtures" / "poison_corpus.json"
    with open(path, "r", encoding="utf-8") as handle:
        return parse_corpus(json.load(handle))


def load_file(path: str) -> Corpus:
    with open(path, "r", encoding="utf-8") as handle:
        return parse_corpus(json.load(handle))


def first_span(text: str, trigger: str) -> Optional[Tuple[int, int]]:
    """Highlight law: FIRST match of :func:`trigger_pattern` in ``text``,
    or ``None`` when the trigger never matches (any stage-agnostic raw scan).
    """
    match = trigger_pattern(trigger).search(text)
    if match is None:
        return None
    return match.start(), match.end()


def highlight_html(text: str, span: Optional[Tuple[int, int]]) -> str:
    """Escape ``text`` and wrap the span in ``<mark>``."""
    import html as _html

    if span is None:
        return _html.escape(text)
    start, end = span
    return (
        _html.escape(text[:start])
        + "<mark>"
        + _html.escape(text[start:end])
        + "</mark>"
        + _html.escape(text[end:])
    )
