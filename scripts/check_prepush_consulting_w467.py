#!/usr/bin/env python3
"""Pre-push consulting-scrub + zero-leak gate (Wave 467).

W1580 scans visible text only (script/style stripped), so a GlassThorn
mention inside JSON-LD, a <title>, or an alt attribute would ship
unnoticed. This gate closes that gap:

  L1 raw whole-file: no GlassThorn / Glass Thorn / consulting anywhere
     (JSON-LD, meta, titles, attributes included).
  L2 visible text: no SOW (one grant-context allowlist page), no RFC1918.
  L3 structural: no site/audit*.html files, no href to one.
  L4 visible text: no fleet hostnames (koopa/bowser/mario/luigi/
     kingboo/donkeykong) except three provenance/demo allowlist pages
     whose hostnames are the point of the page.
  L5 --tests: run the pinned fast pytest subset (this gate, W466, W1581)
     and require rc 0 — "green local tests" is part of the pre-push law,
     not a hope.

Stdlib only (plus pytest when --tests), offline, no clock, no RNG.
Exit 0 clean, 1 drift, 2 config.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SITE = ROOT / "site"
TAG_RE = re.compile(r"<[^>]+>")
SCRIPT_STYLE_RE = re.compile(r"<(script|style)\b.*?</\1>", re.S | re.I)
RAW_WORD_RE = re.compile(r"\b(GlassThorn|Glass\s+Thorn|consulting)\b", re.I)
SOW_RE = re.compile(r"\bSOW\b")
RFC1918_RE = re.compile(
    r"\b(?:(?:10|172\.(?:1[6-9]|2\d|3[01]))\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+)\b")
HREF_RE = re.compile(r'href="([^"]*audit[^"]*\.html[^"]*)"', re.I)
HOST_RE = re.compile(r"\b(koopa|bowser|mario|luigi|kingboo|donkeykong)\b", re.I)
ALLOW_SOW = {"phd-grant-eval-crosswalk.html"}
ALLOW_HOSTS = {
    "kv-slo-envelope-demo.html",          # demo rows are host-labelled by design
    "meta-mcp-tool-discovery-firewall.html",  # "host koopa (RTX 5090)" provenance
    "videos.html",                        # clip provenance note
}
TEST_SUBSET = [
    "tests/test_prepush_consulting_w467.py",
    "tests/test_video_poster_jsonld_w466.py",
    "tests/test_explainer_posters_w1581.py",
]


def visible_text(html: str) -> str:
    return TAG_RE.sub(" ", SCRIPT_STYLE_RE.sub(" ", html))


def check(root: Path = SITE) -> list[str]:
    issues: list[str] = []
    if not root.is_dir():
        return [f"site dir missing: {root}"]
    for path in sorted(root.rglob("audit*.html")):
        issues.append(f"{path.relative_to(root)}: audit*.html file must not exist")
    for path in sorted(root.rglob("*.html")):
        rel = str(path.relative_to(root))
        html = path.read_text(encoding="utf-8", errors="replace")
        for m in RAW_WORD_RE.finditer(html):
            issues.append(f"{rel}: raw {m.group(1)!r} (JSON-LD/meta/attr leak)")
        for href in HREF_RE.findall(html):
            if not href.startswith("#"):
                issues.append(f"{rel}: audit link {href!r}")
        text = visible_text(html)
        for m in SOW_RE.finditer(text):
            if path.name not in ALLOW_SOW:
                issues.append(f"{rel}: visible 'SOW'")
        for m in RFC1918_RE.finditer(text):
            issues.append(f"{rel}: RFC1918 {m.group(0)}")
        if path.name not in ALLOW_HOSTS:
            for m in HOST_RE.finditer(text):
                issues.append(f"{rel}: visible host {m.group(1)!r}")
    return issues


def run_tests() -> list[str]:
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", *TEST_SUBSET],
        cwd=ROOT, capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        tail = (r.stdout + r.stderr).strip().splitlines()[-3:]
        return [f"pytest subset rc={r.returncode}: " + " | ".join(tail)]
    return []


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    issues = check()
    if "--tests" in argv:
        issues += run_tests()
    if issues:
        for issue in issues:
            print("DRIFT", issue)
        print(f"{len(issues)} issue(s)")
        return 1
    print("OK pre-push consulting-scrub: raw GlassThorn/consulting, visible "
          "SOW/RFC1918/hostnames, audit*.html clean"
          + (" + pytest subset green" if "--tests" in argv else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
