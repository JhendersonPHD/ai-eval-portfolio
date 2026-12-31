#!/usr/bin/env python3
"""Recruiter benchmark-card alignment check (Wave 216).

Verifies the four audit-90s cards (index, proof-matrix, recruiter-pack,
eval-reproduction-guide) stay in lockstep: identical collect-count
footnote, identical 3-command snippet in the visible <pre> and in the
Copy-All data-copy-cmd attribute, the live SUMMARY Expect line, and no
L2 air-gap leaks (GlassThorn / RFC1918) inside the card region.
Stdlib only. Exit 0 = aligned, 1 = drift (prints one line per issue).
"""
import argparse, html, json, re, subprocess, sys
from pathlib import Path

# card-coverage-exception: PAGES here is the four inline audit-90s cards;
# site/recruiter-benchmark-card.html has no id="audit-90s" region, so it is
# audited below via check_recruiter_benchmark_card (W546) instead of CARD_RE.
PAGES = ["site/index.html", "site/proof-matrix.html",
         "site/recruiter-pack.html", "site/eval-reproduction-guide.html"]
CARD_RE = re.compile(r'<(?:div|section) id="audit-90s".*?(?=<section|<main|</main>)', re.S)
COUNT_RE = re.compile(r"([\d,]+) in tests/ \+ (\d+) in matcher-bench/tests, measured (\d{4}-\d{2}-\d{2})")
PRE_RE = re.compile(r'<pre[^>]*>(.*?)</pre>', re.S)
EXPECTED_COMMANDS = (
    "python3 run_all_benchmarks.py --summary",
    "pytest -q && pytest -q matcher-bench/tests",
    "python3 ../build/preflight_publish_audit.py --dry-run",
)
COPY_RE = re.compile(r'data-copy-cmd="([^"]+)"')

def card_region(text):
    m = CARD_RE.search(text)
    return m.group(0) if m else ""

def footnote_zone(text):
    """(zone, card_start) for footnote/count lookups (W399). Normally the
    card region; the WHOLE page when CARD_RE truncated the card before its
    Footnote paragraph. W394 phantom: recruiter-pack's dated Footnote sits
    past an inner <section> boundary, so a region-scoped look reported a
    false 'no dated Footnote' DRIFT on an aligned card."""
    m = CARD_RE.search(text)
    if not m:
        return "", 0
    card = m.group(0)
    if COUNT_RE.search(card):
        return card, m.start()
    return text, m.start()

def check_page(text):
    issues, card = [], card_region(text)
    if not card:
        return ["no audit-90s card region found"]
    zone, card_start = footnote_zone(text)
    m = COUNT_RE.search(zone)
    if not m:
        issues.append("footnote collect-count (N in tests/ + M in tests/, measured DATE) missing")
    else:
        pinned = re.search(r"498 is the pinned offline-check subset verified (\d{4}-\d{2}-\d{2})", zone)
        if not pinned:
            issues.append("footnote pinned-subset verified date missing")
        elif pinned.group(1) != m.group(3):
            issues.append(f"pinned-subset verified date {pinned.group(1)} != collect measured date {m.group(3)}")
    pres = [html.unescape(re.sub(r'</?code>', '', p)).strip() for p in PRE_RE.findall(card)]
    copies = [html.unescape(c).strip() for c in COPY_RE.findall(card)]
    if not pres or not copies:
        issues.append("visible <pre> or data-copy-cmd missing")
    else:
        for idx, pre_text in enumerate(pres):
            if pre_text not in copies:
                issues.append(f"visible <pre> #{idx} commands not in any data-copy-cmd")
        combined = "\n".join(pres)
        if combined not in copies:
            issues.append("no data-copy-cmd joins all visible <pre> commands in order")
        # W899: reverse direction — every data-copy-cmd must be one of
        # the pinned 3 singles or the combined block. A stale extra
        # button (old --only snippet, renamed script) passed the
        # forward checks while copying a command the card never shows.
        allowed = set(EXPECTED_COMMANDS) | {combined}
        for copy in copies:
            if copy not in allowed:
                issues.append(f"data-copy-cmd not a pinned command or combined block: {copy!r}")
        cmd_lines = [ln for pre in pres for ln in pre.splitlines() if ln.strip()]
        if len(cmd_lines) != 3:
            issues.append(f"card claims 3 commands but has {len(cmd_lines)} command lines")
        elif cmd_lines != list(EXPECTED_COMMANDS):
            issues.append(f"card commands differ from the pinned 3: {cmd_lines}")
        if "3 Commands" not in card:
            issues.append("card heading '3 Commands' missing")
        if "all 3 verification commands" not in card:
            issues.append("Copy-All label 'all 3 verification commands' missing")
    if pres:
        pm0 = PRE_RE.search(card)
        ft = re.compile(r"Footnote:.*\d{4}-\d{2}-\d{2}", re.S)
        tail = card[pm0.end():pm0.end() + 8000]
        if not ft.search(tail) and zone is not card:
            pmz = PRE_RE.search(zone, card_start)
            if pmz:
                tail = zone[pmz.end():pmz.end() + 8000]
        if not ft.search(tail):
            issues.append("no dated Footnote within 8000 chars after first <pre> command block")
    for pm in PRE_RE.finditer(card):
        tail = card[pm.end():pm.end() + 1200]
        if not re.search(r"Expect:\s+(?:<code>[^<]|[^<])", tail):
            issues.append("no non-empty Expect line within 1200 chars after a <pre> command block")
    first_pre = PRE_RE.search(card)
    if first_pre and "SUMMARY:" not in card[first_pre.end():first_pre.end() + 1200]:
        issues.append("no SUMMARY Expect within 1200 chars after first <pre> command block")
    if "498 passed (0 failed, 0 network calls)" not in card:
        issues.append("Expect 498 passed line missing")
    # W901: pin the full Expect triplet's VALUES on all four pages, not
    # just SUMMARY presence. check_recruiter_benchmark_card.py pinned
    # "SUMMARY: 5 not-reproducible" but only for the standalone card;
    # the four audit-90s pages could drift 5->3 (or lose the preflight
    # Expect) while still passing. Separator between the two SUMMARY
    # halves varies (&middot; vs raw middot), so check halves separately.
    for expect in ("SUMMARY: 5 not-reproducible", "14 reproduced",
                   "PREFLIGHT AUDIT: findings listed"):
        if expect not in card:
            issues.append(f"Expect line missing: {expect}")
    # W373: each Expect must follow the <pre> block carrying its own
    # command, and Expect positions must increase in command order.
    # Presence alone let a swapped Expect pair pass while pairing the
    # pytest count with the benchmark summary.
    if pres:
        pairs = [("run_all_benchmarks.py", "SUMMARY:"),
                 ("pytest -q", "498 passed"),
                 ("preflight_publish_audit.py", "PREFLIGHT AUDIT:")]
        expect_positions = []
        for cmd, expect in pairs:
            cmd_pos = -1
            for pm in PRE_RE.finditer(card):
                if cmd in html.unescape(pm.group(1)):
                    cmd_pos = pm.end()
                    break
            pos = card.find(expect, cmd_pos) if cmd_pos != -1 else -1
            if pos == -1:
                issues.append(f"Expect {expect!r} not after its command {cmd!r}")
            expect_positions.append(pos)
        if -1 not in expect_positions and not (expect_positions[0] < expect_positions[1] < expect_positions[2]):
            issues.append(f"Expect segments out of command order: {expect_positions}")
    # W1532: 10.0.0.0/8 is all 10.*, 172.16.0.0/12 is 172.16-172.31 —
    # the old "10.0." / "172.16." literals missed 10.1.x and 172.20.x.
    for leak in ("GlassThorn", "192.168.", "10.", "172."):
        if leak == "172.":
            if re.search(r"172\.(1[6-9]|2\d|3[01])\.", card):
                issues.append("L2 air-gap leak in card: 172.16.0.0/12")
        elif leak in card:
            issues.append(f"L2 air-gap leak in card: {leak}")
    return issues, (m.groups() if m else None)


def check_commands(root):
    """Every command path in the card must exist: run_all_benchmarks.py in
    the repo root, preflight_publish_audit.py in ../build/ (the card's
    third command runs from ai-eval-portfolio/, script lives in ../build/)."""
    root = Path(root).resolve()  # a relative --root must not break the ../build check
    missing = []
    if not (root / "run_all_benchmarks.py").is_file():
        missing.append("run_all_benchmarks.py")
    if not (root.parent / "build" / "preflight_publish_audit.py").is_file():
        missing.append("../build/preflight_publish_audit.py")
    if not (root / "matcher-bench" / "tests").is_dir():
        missing.append("matcher-bench/tests")
    return missing

def _collect(root, target):
    """Live pytest collection count for one target (slow by nature: ~10-25s)."""
    r = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", target],
                       capture_output=True, text=True, cwd=str(root), timeout=300)
    m = re.search(r"(\d+) tests? collected", r.stdout)
    if not m:
        raise RuntimeError(f"cannot read collected count for {target}: {r.stdout[-200:]!r}")
    return int(m.group(1))

def live_counts(root):
    return _collect(root, "tests/"), _collect(root, "matcher-bench/tests")

def check_root(root, live=None):
    root, results = Path(root), {}
    counts = set()
    for page in PAGES:
        path = root / page
        if not path.exists():
            results[page] = ["file missing"]; continue
        out = check_page(path.read_text(encoding="utf-8"))
        issues = out[0] if isinstance(out, tuple) else out
        if isinstance(out, tuple) and out[1]:
            counts.add(out[1])
        results[page] = issues
    if len(counts) > 1:
        for page in results: results[page].append(f"collect-count footnote differs across cards: {sorted(counts)}")
    if live is not None:
        # Cross-page agreement is not truth: the stamped count rotted
        # 5,325 -> 5,362 -> 5,365 inside one day (W1352/W1364 re-stamps)
        # while every alignment gate stayed green. --live pins the footnote
        # against what the checkout actually collects.
        t, m = live
        want = (f"{t:,}", str(m))
        stale = sorted(c for c in counts if c[:2] != want)
        if stale:
            for page in results:
                results[page].append(f"footnote collect-count {stale} is stale: live collect is {want[0]} in tests/ + {want[1]} in matcher-bench/tests")
    standalone = root / "site/recruiter-benchmark-card.html"
    if standalone.exists():
        try:
            if str(Path(__file__).resolve().parent) not in sys.path:
                sys.path.insert(0, str(Path(__file__).resolve().parent))
            from check_recruiter_benchmark_card import check_page as check_standalone
            results["site/recruiter-benchmark-card.html"] = check_standalone(
                standalone.read_text(encoding="utf-8"),
                (root / "site/index.html").read_text(encoding="utf-8"))
        except ImportError:
            results["site/recruiter-benchmark-card.html"] = ["check_recruiter_benchmark_card import failed"]
        if live is not None:
            m = COUNT_RE.search(standalone.read_text(encoding="utf-8"))
            if m and m.groups()[:2] != (f"{live[0]:,}", str(live[1])):
                results["site/recruiter-benchmark-card.html"].append(
                    f"footnote collect-count {m.groups()[:2]} is stale: live collect is {live[0]:,} in tests/ + {live[1]} in matcher-bench/tests")
    else:
        results["site/recruiter-benchmark-card.html"] = ["file missing"]
    for rel in check_commands(root):
        for page in results:
            results[page].append(f"card command path missing: {rel}")
    return results

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=Path(__file__).resolve().parents[1])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--live", action="store_true",
                    help="also run pytest --collect-only (~25-45s) and fail if the stamped footnote count no longer matches this checkout")
    args = ap.parse_args(argv)
    results = check_root(args.root, live=live_counts(args.root) if args.live else None)
    ok = all(not v for v in results.values())
    if args.json:
        print(json.dumps({"ok": ok, "pages": results}, indent=1))
    else:
        for page, issues in results.items():
            print(f"{'OK ' if not issues else 'DRIFT'} {page}" + ("" if not issues else ": " + "; ".join(issues)))
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())
