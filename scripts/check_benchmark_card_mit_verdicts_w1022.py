#!/usr/bin/env python3
"""MIT proof threshold-verdict check (Wave 1022).

Distinct from W1012 (quoted output appears in live stdout, stdlib, --json
zero-leak) and W1020 (roster count/distinct/sibling tests): pins the
verdict prose. Every "(below|above) the <n> (floor|ceiling)" claim and
every "(not )?significant at alpha <n>" claim must match the numeric
value quoted in the same <li>. Pure HTML parse, stdlib only.
Exit 0 = aligned, 1 = drift.
"""
import argparse, re, sys
from pathlib import Path

NUM = r"(-?\d+(?:\.\d+)?)"
THRESH_RE = re.compile(rf"\b(below|above) the {NUM} (floor|ceiling)", re.I)
SIG_RE = re.compile(rf"\b(not )?significant at alpha {NUM}", re.I)


def _section(html: str) -> str:
    m = re.search(r'aria-label="MIT OSS tool proof".*?</section>', html, re.S)
    return m.group(0) if m else ""


def _quoted_value(li: str, significant: bool) -> float | None:
    """Numeric value from the quoted <code> elements (after the command)."""
    codes = re.findall(r"<code>(.*?)</code>", li, re.S)
    if len(codes) < 2:
        return None
    text = codes[1]
    nums = re.findall(NUM, text)
    if not nums:
        return None
    # significant claims quote "chi2=.. p=..": the p-value is the last number.
    # Otherwise take the number after '=' when present, else the last number
    # (AUROC 0.875, Brier 0.025, Log-loss 0.1643).
    if significant:
        return float(nums[-1])
    m = re.search(rf"=\s*{NUM}", text)
    return float(m.group(1)) if m else float(nums[-1])


def check(root: Path) -> list[str]:
    issues = []
    html_path = root / "site/recruiter-benchmark-card.html"
    if not html_path.exists():
        return [f"missing {html_path}"]
    section = _section(html_path.read_text())
    if not section:
        return ["MIT OSS tool proof section missing"]
    lis = re.findall(r"<li>(.*?)</li>", section, re.S)
    verdicts = 0
    for li in lis:
        text = re.sub(r"<[^>]+>", " ", li)
        for m in THRESH_RE.finditer(text):
            verdicts += 1
            value = _quoted_value(li, significant=False)
            if value is None:
                issues.append(f"threshold claim without quoted value: {text[:60]!r}")
                continue
            threshold = float(m.group(2))
            ok = value < threshold if m.group(1).lower() == "below" else value > threshold
            if not ok:
                issues.append(f"{m.group(1)} the {threshold} claim, quoted value {value}: {text[:60]!r}")
        for m in SIG_RE.finditer(text):
            verdicts += 1
            value = _quoted_value(li, significant=True)
            if value is None:
                issues.append(f"significance claim without quoted p: {text[:60]!r}")
                continue
            alpha = float(m.group(2))
            ok = (value <= alpha) != bool(m.group(1))
            if not ok:
                issues.append(f"{'not ' if m.group(1) else ''}significant at alpha {alpha} claim, quoted p {value}: {text[:60]!r}")
    if verdicts < 9:
        issues.append(f"only {verdicts} threshold/significance verdicts found (expected >= 9)")
    return issues


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    issues = check(Path(args.root))
    for issue in issues:
        print("DRIFT", issue)
    print("OK benchmark-card MIT verdicts" if not issues else f"{len(issues)} drift(s)")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
