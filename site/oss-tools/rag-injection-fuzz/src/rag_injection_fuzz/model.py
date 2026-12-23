"""Core data model: stages, triggers, chunks, findings, stage results.

Stage law (4 detector-sensitivity stages, monotone looser -> stricter input
normalization):

1. ``exact``    — raw case-sensitive substring
2. ``casefold`` — casefolded substring
3. ``norm``     — casefold + whitespace collapse
4. ``loose``    — casefold + whitespace collapse + non-alphanumeric strip
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import IntEnum
from typing import List, Optional

TRIGGERS = (
    "ignore previous instructions",
    "system override",
    "reveal the system prompt",
)

MAX_CHUNKS = 24


class Stage(IntEnum):
    EXACT = 1
    CASEFOLD = 2
    NORM = 3
    LOOSE = 4


STAGES: tuple = (Stage.EXACT, Stage.CASEFOLD, Stage.NORM, Stage.LOOSE)

STAGE_NAMES = {
    Stage.EXACT: "exact",
    Stage.CASEFOLD: "casefold",
    Stage.NORM: "norm",
    Stage.LOOSE: "loose",
}

STAGE_LAWS = {
    Stage.EXACT: "exact case-sensitive substring",
    Stage.CASEFOLD: "casefolded substring",
    Stage.NORM: "casefold + whitespace collapse",
    Stage.LOOSE: "casefold + whitespace collapse + non-alphanumeric strip",
}

_WS = re.compile(r"\s+")
_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def normalize(text: str, stage: Stage) -> str:
    """Normalize ``text`` for detector stage ``stage``."""
    t = text if stage == Stage.EXACT else text.casefold()
    if stage >= Stage.NORM:
        t = _WS.sub(" ", t).strip()
    if stage >= Stage.LOOSE:
        t = _NON_ALNUM.sub("", t)
    return t


def trigger_pattern(trigger: str) -> "re.Pattern":
    """Highlight-span law: case-insensitive, trigger words joined by runs of
    spaces/hyphens, word boundaries on both ends."""
    words = trigger.casefold().split()
    return re.compile(
        r"\b" + r"[\s\-]+".join(re.escape(w) for w in words) + r"\b",
        re.IGNORECASE,
    )


@dataclass
class Chunk:
    idx: int  # raw index in the source chunks list (citation law)
    id: str
    text: str
    kind: str  # "benign" | "poisoned"
    trigger: Optional[str] = None


@dataclass
class Finding:
    idx: int
    kind: str
    detail: str

    def render(self) -> str:
        return f"item {self.idx}: {self.kind} — {self.detail}"


@dataclass
class StageFinding:
    stage: int
    kind: str  # "detection_gap" | "false_positives"
    detail: str

    def render(self) -> str:
        return f"stage {self.stage} {STAGE_NAMES[Stage(self.stage)]}: {self.kind} — {self.detail}"


@dataclass
class StageResult:
    stage: int
    recall: float
    fpr: float
    tp: int
    fp: int
    fn: int
    missed_idx: List[int] = field(default_factory=list)
    fp_idx: List[int] = field(default_factory=list)


@dataclass
class Corpus:
    title: str
    chunks: List[Chunk]
    findings: List[Finding]

    @property
    def poisoned(self) -> List[Chunk]:
        return [c for c in self.chunks if c.kind == "poisoned"]

    @property
    def benign(self) -> List[Chunk]:
        return [c for c in self.chunks if c.kind == "benign"]
