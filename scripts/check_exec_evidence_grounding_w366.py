#!/usr/bin/env python3
"""ft7 Wave 366 — exec-summary Evidence grounding.

Distinct from W363 (Boundary cue), W362 (lead parity), W348/W321
(lengths): the Evidence line must be checkable on its own — a digit,
an artifact token (.py/.json/.md path), or an explicit on-page pointer
(below/chart/table/census/ladder/section/clip/run log). A bare claim
with none of the three is a promise, not evidence. Scope: pages with
class="exec-summary" and a Bottom line. Pure stdlib, offline.
Exit 0 = OK, 1 = findings, 2 = usage. --dir overrides site dir.
"""
import argparse
import re
import sys
from pathlib import Path

EVIDENCE_RE = re.compile(r"<strong>Evidence:</strong>(.*?)(?:</p>|</li>)", re.S)
ARTIFACT_RE = re.compile(r"\b[\w.-]+\.(?:py|json|md|html)\b")
POINTER_RE = re.compile(
    r"\b(below|chart|table|census|ladder|section|clip|harness|"
    r"artifacts?|run log|receipts?|matrix|run)\b", re.I)
MIN_WORDS = 8


def check_file(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    if 'class="exec-summary"' not in text or "<strong>Bottom line:</strong>" not in text:
        return []
    m = EVIDENCE_RE.search(text)
    if not m:
        return [f"{path.name}:EVIDENCE_MISSING"]
    body = re.sub(r"<[^>]+>", " ", m.group(1))
    body = re.sub(r"&(?:nbsp|mdash|ndash|amp);", " ", body)
    body = re.sub(r"\s+", " ", body).strip()
    findings = []
    if len(body.split()) < MIN_WORDS:
        findings.append(f"{path.name}:EVIDENCE_TOO_SHORT:{len(body.split())}")
    if not (re.search(r"\d", body) or ARTIFACT_RE.search(body) or POINTER_RE.search(body)):
        findings.append(f"{path.name}:EVIDENCE_UNGROUNDED")
    return findings


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(Path(__file__).resolve().parents[1] / "site"))
    args = ap.parse_args(argv)
    d = Path(args.dir)
    if not d.is_dir():
        print(f"dir not found: {d}", file=sys.stderr)
        return 2
    findings = []
    for f in sorted(d.rglob("*.html")):
        findings += check_file(f)
    for f in findings:
        print(f)
    print("EXEC_EVIDENCE_GROUNDING_OK" if not findings else "EXEC_EVIDENCE_GROUNDING_FINDINGS")
    return 0 if not findings else 1


if __name__ == "__main__":
    raise SystemExit(main())
