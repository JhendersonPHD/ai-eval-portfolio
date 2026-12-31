#!/usr/bin/env python3
"""ft7 Wave 362 — exec-summary lead parity (Bottom line vs So what).

Distinct from check_exec_bottom_line_length.py (whole Bottom line block
<=35 words), check_exec_first_sentence.py (first sentence <=35, digit
within 3 sentences) and W328 So-what distinctness (Jaccard vs whole
Bottom line block): here the two LEADS must read as a pair. Every
site/case-studies/ page must have both, each lead (first sentence) must
be 5-35 words, the two lead lengths must differ by <=8 words, and the
leads must not be near-duplicates (content-word Jaccard < 0.5).
Pure stdlib, offline. Exit 0 = OK, 1 = findings, 2 = usage.
--dir overrides case-studies dir.
"""
import argparse
import re
import sys
from pathlib import Path

LEAD_RE = re.compile(
    r"<strong>(Bottom line|So what):</strong>(.*?)(?:</p>|</li>)", re.S)
MIN_WORDS, MAX_WORDS, MAX_DIFF = 5, 35, 8


def _lead_text(html: str) -> str:
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"&(?:nbsp|times|amp|lt|gt|quot);", " ", text)
    text = re.sub(r"&#?\w+;", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return re.split(r"(?<=[.!?])\s+", text)[0] if text else ""


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{4,}", text.lower())}


def check_file(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    leads = {}
    for m in LEAD_RE.finditer(text):
        leads.setdefault(m.group(1), _lead_text(m.group(2)))
    findings = []
    for kind in ("Bottom line", "So what"):
        if kind not in leads:
            findings.append(f"{path.name}:MISSING_{kind.replace(' ', '_').upper()}")
    if len(leads) < 2:
        return findings
    counts = {}
    for kind, lead in leads.items():
        n = len(lead.split())
        counts[kind] = n
        if n < MIN_WORDS:
            findings.append(f"{path.name}:{kind}_LEAD_TOO_SHORT:{n}")
        if n > MAX_WORDS:
            findings.append(f"{path.name}:{kind}_LEAD_TOO_LONG:{n}")
    if abs(counts["Bottom line"] - counts["So what"]) > MAX_DIFF:
        findings.append(
            f"{path.name}:LEAD_LENGTH_DIFF:{counts['Bottom line']} vs {counts['So what']}")
    a, b = _words(leads["Bottom line"]), _words(leads["So what"])
    if a and b and len(a & b) / len(a | b) >= 0.5:
        findings.append(f"{path.name}:LEADS_NEAR_DUPLICATE")
    return findings


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(
        Path(__file__).resolve().parents[1] / "site" / "case-studies"))
    args = ap.parse_args(argv)
    d = Path(args.dir)
    if not d.is_dir():
        print(f"dir not found: {d}", file=sys.stderr)
        return 2
    findings = []
    for f in sorted(d.glob("*.html")):
        findings += check_file(f)
    for f in findings:
        print(f)
    print("EXEC_LEAD_PARITY_OK" if not findings else "EXEC_LEAD_PARITY_FINDINGS")
    return 0 if not findings else 1


if __name__ == "__main__":
    raise SystemExit(main())
