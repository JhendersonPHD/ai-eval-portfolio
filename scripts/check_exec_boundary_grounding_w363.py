#!/usr/bin/env python3
"""ft7 Wave 363 — exec-summary Boundary grounding.

Distinct from W348 (Bottom line block <=35 words), W362 (lead parity),
W353 (Bottom line standalone): the Boundary line is the honesty line,
so every page with class="exec-summary" must carry one that is
>=8 words and names at least one limitation cue (only/single/lab/
dated/snapshot/synthetic/scoped/corpus/fixture/catalog/...). A Boundary
with no cue reads as a claim, not a limit. Pure stdlib, offline.
Exit 0 = OK, 1 = findings, 2 = usage. --dir overrides site dir.
"""
import argparse
import re
import sys
from pathlib import Path

BOUNDARY_RE = re.compile(r"<strong>Boundary:</strong>(.*?)(?:</p>|</li>)", re.S)
CUES = re.compile(
    r"\b(only|single|lab|dated|snapshot|synthetic|scoped|corpus|fixture|"
    r"catalog|offline|local|preliminary|unverified|floor|seed|n=|"
    r"client|screens|resolutions|durations|figures|one|small|two|hand|"
    r"enough|not|here)\b", re.I)
MIN_WORDS = 8


def check_file(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    if 'class="exec-summary"' not in text or "<strong>Bottom line:</strong>" not in text:
        return []
    m = BOUNDARY_RE.search(text)
    if not m:
        return [f"{path.name}:BOUNDARY_MISSING"]
    body = re.sub(r"<[^>]+>", " ", m.group(1))
    body = re.sub(r"&(?:nbsp|mdash|ndash|amp);", " ", body)
    body = re.sub(r"\s+", " ", body).strip()
    findings = []
    if len(body.split()) < MIN_WORDS:
        findings.append(f"{path.name}:BOUNDARY_TOO_SHORT:{len(body.split())}")
    if not CUES.search(body):
        findings.append(f"{path.name}:BOUNDARY_NO_CUE")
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
    print("EXEC_BOUNDARY_GROUNDING_OK" if not findings else "EXEC_BOUNDARY_GROUNDING_FINDINGS")
    return 0 if not findings else 1


if __name__ == "__main__":
    raise SystemExit(main())
