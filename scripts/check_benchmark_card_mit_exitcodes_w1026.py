#!/usr/bin/env python3
"""MIT proof exit-code parity (Wave 1026, ft5).

Distinct from W1012 (quoted output appears in live stdout), W1020
(roster census) and W1022 (threshold verdict vs quoted value): runs
each proof command and pins its exit code to the verdict prose —
below a floor, above a ceiling, not significant, or an OVER quote
means rc 1; above a floor, below a ceiling, significant, or a plain
CI quote means rc 0. Stdlib only. Exit 0 = aligned, 1 = drift.
"""
import argparse, re, subprocess, sys
from pathlib import Path

NUM = r"(-?\d+(?:\.\d+)?)"
THRESH_RE = re.compile(rf"\b(below|above) the {NUM} (floor|ceiling)", re.I)
SIG_RE = re.compile(rf"\b(not )?significant at alpha {NUM}", re.I)


def _section(html: str) -> str:
    m = re.search(r'aria-label="MIT OSS tool proof".*?</section>', html, re.S)
    return m.group(0) if m else ""


def expected_rc(li: str) -> int | None:
    text = re.sub(r"<[^>]+>", " ", li)
    for m in THRESH_RE.finditer(text):
        return 1 if (m.group(1).lower() == "below") == (m.group(3).lower() == "floor") else 0
    for m in SIG_RE.finditer(text):
        return 1 if m.group(1) else 0
    if re.search(r"\bOVER\b", text):
        return 1
    return 0


def check(root: Path) -> list[str]:
    html_path = root / "site/recruiter-benchmark-card.html"
    if not html_path.exists():
        return [f"missing {html_path}"]
    section = _section(html_path.read_text())
    if not section:
        return ["MIT OSS tool proof section missing"]
    issues, checked = [], 0
    for li in re.findall(r"<li>(.*?)</li>", section, re.S):
        codes = re.findall(r"<code>(.*?)</code>", li, re.S)
        if not codes or not codes[0].startswith("python3 site/oss-tools/"):
            continue
        checked += 1
        want = expected_rc(li)
        try:
            r = subprocess.run(codes[0].split(), cwd=root, capture_output=True,
                               text=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired) as exc:
            issues.append(f"{codes[0]}: could not run ({exc})")
            continue
        if r.returncode != want:
            issues.append(f"{codes[0]}: rc {r.returncode}, verdict prose expects {want}")
    if checked < 12:
        issues.append(f"only {checked} proof commands checked (expected >= 12)")
    return issues


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    issues = check(Path(args.root))
    for issue in issues:
        print("DRIFT", issue)
    print("OK benchmark-card MIT exit codes" if not issues else f"{len(issues)} drift(s)")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
