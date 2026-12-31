#!/usr/bin/env python3
"""W954: case-study exec honesty pair.

Distinct from W948 (6-part structure + Bottom-line <=40), W951
(paragraph/total budgets + Next link), W894 (table scroll regions):
structure and length do not prove honesty. The Evidence paragraph
must carry at least one measured number, and the Boundary paragraph
must carry an explicit limit marker (not / only / single / one /
lab / floor / session) so the claim is scoped, not absolute.
Stdlib only. Exit 0 = honest, 1 = drift.
"""
import argparse, html, re, sys
from pathlib import Path

CASE_STUDIES = sorted(
    p.name for p in (Path(__file__).resolve().parent.parent / "site" / "case-studies").glob("*.html")
)
EXEC_RE = re.compile(r'<section[^>]*class="[^"]*exec-summary[^"]*"[^>]*>(.*?)</section>', re.S)
PARA_RE = re.compile(r"<p[^>]*>(.*?)</p>", re.S)
NUMBER_RE = re.compile(r"\d[\d,]*\.?\d*")
LIMIT_WORDS = ("not ", "only", "single", "one ", "lab", "floor", "session",
               "not a", "never", "no ", "under ", "at most")


def _label(para):
    return html.unescape(re.sub(r"<[^>]+>", "", para)).strip().split(":", 1)[0].strip().lower()


def _text(para):
    return html.unescape(re.sub(r"<[^>]+>", " ", para))


def check_page(text):
    """Return issue list for one case-study page."""
    m = EXEC_RE.search(text)
    if not m:
        return ["no exec-summary section"]
    paras = {_label(p): p for p in PARA_RE.findall(m.group(1))}
    issues = []
    evidence = paras.get("evidence")
    if evidence is None:
        issues.append("no Evidence paragraph")
    elif not NUMBER_RE.search(_text(evidence)):
        issues.append("Evidence paragraph has no measured number")
    boundary = paras.get("boundary")
    if boundary is None:
        issues.append("no Boundary paragraph")
    elif not any(w in _text(boundary).casefold() for w in LIMIT_WORDS):
        issues.append("Boundary paragraph has no limit marker (not/only/single/one/lab/...)")
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = ap.parse_args(argv)
    root = Path(args.root) / "site" / "case-studies"
    rc = 0
    for name in CASE_STUDIES:
        p = root / name
        issues = check_page(p.read_text(encoding="utf-8")) if p.is_file() else ["page missing"]
        print(("OK  " if not issues else "DRIFT ") + f"site/case-studies/{name}" + ("" if not issues else ": " + "; ".join(issues)))
        rc = rc or bool(issues)
    return rc


if __name__ == "__main__":
    sys.exit(main())
