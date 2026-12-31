#!/usr/bin/env python3
"""check_card_expect_scope_w581.py — Expect-line x command attribution gate.

Schema `l3-portfolio/card-expect-scope/v1`. Pure stdlib, offline, read-only,
byte-deterministic (no clock, no subprocess). rc 0 clean · 1 findings ·
2 input error · 3 boundary hit.

WHAT A RECRUITER SEES ON THE FIVE AUDIT-90s CARRIERS: three commands in a
copy-all payload, one `Expect:` line per command, and a footnote reconciling
`498 passed` as only the pinned offline-check subset while bare `pytest -q`
`collects more (6,3xx in tests/ + 5 in matcher-bench/tests, measured D)`.

INCUMBENTS (probed 2026-12-31; none relates an Expect token to the COMMAND
it claims to show):
  * W950 five-way: Expect tokens WITHIN 1200 CHARS of the command sequence —
    proximity only; a 3rd-command Expect printed under the 1st command passes.
  * W553 footnote scope: the reconciliation SENTENCE exists on every page and
    is identical — existence only; never checks which number the Expect lines
    show nor which command they are paired with.
  * W311 arithmetic / W926 collect / W923 snippet-passed / W920 + W327 JSON
    parity: footnote-vs-live and page-vs-page agreement of the DENOMINATOR;
    none reads the Expect line's own count or its command pairing.
  * W437 static-pin currency: TEST-file literals vs live census, not page copy.

PAIRING (shared contract): expect tokens = the `Expect:`-bearing blocks in
document order (one `<code>` token per block on the merged-card pages, bare
text per block on recruiter-pack); commands = the multi-command copy-all
payload split on newlines. Equal lengths zip positionally (the reading order
the recruiter follows); unequal lengths pair by kind. A `passed` token
therefore lands on the pytest command, a `SUMMARY:` token on
run_all_benchmarks, `PREFLIGHT` on the preflight script.

LAWS:
  E1 expect_count_unattributed  ERROR   a paired `N passed` token, where N is
      neither the footnote denominator (tests_collected, nor tests+matcher,
      exact) nor a count the page declares as a pinned subset
      (`N is the pinned offline-check subset`). The paste output contradicts
      the card with no reconciliation on the page.
  E2 subset_reconciliation_incomplete  ERROR  E1's escape was taken: the page
      declares the subset but never discloses the larger bare-collect
      denominator in the footnote form `collects more (X in tests/ + Y in
      matcher-bench/tests...)` — a recruiter pasting and seeing 6,3xx reads
      the card as broken.
  E3 expect_command_mispair  ADVISORY  an Expect token's signature belongs to
      a different command kind than the command it is paired with; --strict
      escalates. Positional drift keeps the page green under W950 while the
      reconciliation chain points at the wrong paste.

--root is the ai-eval-portfolio repo root; PAGES fixed. `--json-out PATH`
writes the envelope; `--strict` escalates E3.
Industry shape: docsdrift-ci re-runs only OPT-IN doc examples so an
output claim fails CI, not the reader (github.com/lizhong0525/docsdrift-ci);
Sphinx's doctest extension exists for exactly "ensure the documentation
stays up-to-date with the code". This gate audits the CLAIM-vs-paste pair
statically — no suite run — so CI budget stays ~0.3s and the law holds even
where the collect census drifts mid-wave.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/card-expect-scope/v1"
PAGES = ("site/recruiter-benchmark-card.html", "site/index.html",
         "site/proof-matrix.html", "site/recruiter-pack.html",
         "site/eval-reproduction-guide.html")
BANNED_PREFIXES = ("/home/jonathon/ZWork", "/home/jonathon/Probate")
BANNED_NEEDLES = ("/mnt/backup",)

COPY_ATTR_RE = re.compile(r'data-copy-cmd="([^"]*)"')
DENOM_RE = re.compile(r"\(([\d,]+) in tests/ \+ (\d+) in matcher-bench/tests")
SUBSET_RE = re.compile(r"(\d[\d,]*) is the pinned offline-check subset")
PASSED_RE = re.compile(r"\b([\d,]+) passed\b")
EXPECT_RE = re.compile(r"Expect:\s*(.{0,400}?)</(?:p|div)>", re.S)
CODE_BODY_RE = re.compile(r"<code>(.*?)</code>", re.S)


class InputLaw(Exception):
    """Bad invocation / unreadable page -> rc 2."""


class BoundaryHit(Exception):
    """Root inside a banned legacy tree -> rc 3."""


def _boundary(root: Path) -> None:
    s = str(root.resolve())
    if any(s.startswith(p) for p in BANNED_PREFIXES) or any(n in s for n in BANNED_NEEDLES):
        raise BoundaryHit(s)


def _kind(tok: str) -> str:
    if "SUMMARY:" in tok:
        return "summary"
    if "PREFLIGHT" in tok:
        return "preflight"
    if PASSED_RE.search(tok):
        return "pytest"
    return "other"


def _cmd_kind(cmd: str) -> str:
    if "run_all_benchmarks" in cmd:
        return "summary"
    if "preflight_publish_audit" in cmd:
        return "preflight"
    if "pytest" in cmd:
        return "pytest"
    return "other"


def analyze(text: str) -> dict:
    """text: HTML-UNESCAPED page source. Pure; returns the per-page fact sheet."""
    flat = html.unescape(text)
    attrs = COPY_ATTR_RE.findall(flat)
    if not attrs:
        raise InputLaw("no data-copy-cmd attribute")
    payload = max((a for a in attrs), key=lambda a: a.count("\n"))
    cmds = [c.strip() for c in payload.split("\n") if c.strip()]
    if len(cmds) < 2:
        raise InputLaw(f"copy-all payload has {len(cmds)} command(s), expected 3")
    toks: list[str] = []
    for block in EXPECT_RE.finditer(flat):
        bodies = [re.sub(r"\s+", " ", b).strip() for b in CODE_BODY_RE.findall(block.group(1))]
        toks.extend(bodies if bodies else [re.sub(r"\s+", " ", block.group(1)).strip()])
    denoms = {(int(a.replace(",", "")), int(b)) for a, b in DENOM_RE.findall(flat)}
    subsets = {int(s.replace(",", "")) for s in SUBSET_RE.findall(flat)}
    discloses_more = "collects more" in flat and bool(denoms)
    pairs: list[tuple[int, str]] = []
    if len(toks) == len(cmds):
        pairs = list(enumerate(toks))
        cmd_of = {i: cmds[i] for i in range(len(toks))}
    else:  # kind fallback: each token finds its command family
        cmd_of = {}
        for i, t in enumerate(toks):
            k = _kind(t)
            ci = next((j for j, c in enumerate(cmds) if _cmd_kind(c) == k), -1)
            cmd_of[i] = cmds[ci] if ci >= 0 else ""
        pairs = list(enumerate(toks))
    findings: list[dict] = []
    advisories: list[dict] = []
    for i, tok in pairs:
        cmd = cmd_of[i]
        tk, ck = _kind(tok), _cmd_kind(cmd)
        if tk != "other" and ck != "other" and tk != ck:
            advisories.append({"rule": "E3", "expect_index": i,
                               "detail": f"Expect '{tok[:44]}' (kind {tk}) paired with "
                                         f"'{cmd[:44]}' (kind {ck})"})
        pm = PASSED_RE.search(tok)
        if not pm:
            continue
        n = int(pm.group(1).replace(",", ""))
        if any(n == t or n == t + m for t, m in denoms):
            continue  # the Expect equals what the paste actually prints
        if n in subsets:
            if not discloses_more:
                findings.append({"rule": "E2", "count": n, "expect_index": i,
                                 "detail": f"Expect '{n} passed' is declared the pinned "
                                           "subset, but the page never discloses the "
                                           "larger bare-collect denominator — the paste "
                                           "output contradicts the card with no explanation"})
            continue
        findings.append({"rule": "E1", "count": n, "expect_index": i,
                         "denominators": sorted(denoms), "subsets": sorted(subsets),
                         "detail": f"Expect '{n} passed' paired with '{cmd[:48]}' matches "
                                   "no footnote denominator and is declared as no pinned subset"})
    return {"commands": cmds, "tokens": toks, "pairs": [[i, cmd_of[i]] for i in range(len(toks))],
            "denominators": sorted(denoms), "subsets": sorted(subsets),
            "discloses_more": discloses_more,
            "findings": findings, "advisories": advisories}


def check_page(path: Path) -> dict:
    out = analyze(path.read_text(encoding="utf-8"))
    out["page"] = str(path)
    return out


def check(root: Path, strict: bool = False) -> dict:
    _boundary(root)
    pages = []
    for name in PAGES:
        p = root / name
        if not p.is_file():
            raise InputLaw(f"missing page {name}")
        try:
            pages.append(check_page(p))
        except InputLaw as e:
            raise InputLaw(f"{name}: {e}") from e
    findings = [dict(f, page=Path(pg["page"]).name) for pg in pages for f in pg["findings"]]
    advisories = [dict(a, page=Path(pg["page"]).name) for pg in pages for a in pg["advisories"]]
    escalated = 0
    if strict and advisories:
        findings.extend({"rule": a["rule"] + "!", "page": a["page"], "detail": a["detail"]}
                        for a in advisories)
        escalated = len(advisories)
        advisories = []
    return {"schema": SCHEMA, "root": str(root), "pages_checked": len(pages),
            "strict": strict, "escalated": escalated, "pages": pages,
            "findings": findings, "advisories": advisories}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=".")
    ap.add_argument("--json-out")
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args(argv)
    try:
        report = check(Path(a.root), a.strict)
    except BoundaryHit as e:
        print(f"BOUNDARY {e}", file=sys.stderr)
        return 3
    except InputLaw as e:
        print(f"INPUT {e}", file=sys.stderr)
        return 2
    blob = json.dumps(report, indent=1, sort_keys=True)
    if a.json_out:
        Path(a.json_out).write_text(blob + "\n", encoding="utf-8")
    print(f"card-expect-scope: {report['pages_checked']} pages, "
          f"{len(report['findings'])} findings, {len(report['advisories'])} advisories")
    for f in report["findings"]:
        print(f"  {f['rule']} {f['page']}: {f['detail']}")
    for x in report["advisories"]:
        print(f"  A {x['rule']} {x['page']}: {x['detail']}")
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
