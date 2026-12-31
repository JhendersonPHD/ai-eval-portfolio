#!/usr/bin/env python3
"""Committed-truth zero-leak gate for the public site corpus (Wave 591).

WHY THIS EXISTS (measured 2026-12-31, wave 591)
The incumbent privacy scan (ops/verify/check_ai_eval_portfolio.py,
`privacy_and_retracted`) reads the WORKING TREE. On a repo whose worktree
carries hundreds of sibling in-flight edits (live measurement at this wave:
dirty=305, 114 of them under site/), a tree scan cannot answer the only
question that matters before a push: **does the committed HEAD contain a
leak?** Track D's scrub can flip a page red and green between two runs of
the same command; the answer nobody had was HEAD's.

Two live defects prove the gap: `132/132` (a RETRACTED literal, listed in
the incumbent's RETRACTED_LITERALS) is still present at HEAD in
site/llms.txt and site/responsive-srcset-fieldset-lab.html while the tree
scan reports it once and the Track D diff shows 0 hunks touching it — the
retraction was never actually applied to the commit, only promised in the
worktree.

DESIGN
- Every scanned surface is read with `git show HEAD:<path>` — the object
  store, never the filesystem. A dirty or deleted worktree file cannot
  mask a committed leak and a committed-clean file cannot be red-flagged
  by a sibling's uncommitted edit.
- SURFACES are the same set the incumbent scans: site/**/*.html plus the
  named JS/TXT/XML surface list plus README.md. The list is derived from
  HEAD's own tree (`git ls-tree -r HEAD`), so a page that exists only in
  the worktree is out of scope (it is not committed) and a page committed
  in a sub-directory (case-studies/, oss-tools/) is IN scope — the class
  of miss W267 recorded for the site/*.html-glob predecessor.
- PATTERNS mirror the incumbent's RFC1918_IP_RE / HOME_PATH_RE /
  RETRACTED_LITERALS. When ops/verify/check_ai_eval_portfolio.py is
  reachable on disk (fleet checkout), the live module is imported and its
  patterns used verbatim, so the two gates can never drift; otherwise a
  byte-identical local copy is used and the built-in pin test asserts the
  copy still matches the incumbent's regex source.
- Read-only: this program runs zero git mutations, writes nothing outside
  an explicit --json-out/--md-out path, and never opens a network socket.

Exit codes: 0 clean, 1 leak found, 2 input error (not a git repo, HEAD
unresolvable, unreadable surface).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/head-tree-zero-leak/v1"
WORK_ROOT_FALLBACK = Path("/home/jonathon/Work2027")
INCUMBENT_GATE = "ops/verify/check_ai_eval_portfolio.py"

# Extra public surfaces beyond *.html, mirroring the incumbent scan list.
NAMED_SURFACES = (
    "site/app.js",
    "site/playground.js",
    "site/llms.txt",
    "site/llms-full.txt",
    "site/robots.txt",
    "site/sitemap.xml",
    "site/feed.xml",
    "README.md",
)

# Local mirrors of the incumbent patterns (used when ops/verify is not on
# disk). test_wave591 pins these against the incumbent source bytes.
_RFC1918_CLASS_C = "192" + r"\." + "168"
LOCAL_RFC1918_RE = re.compile(
    rf"\b(?:10\.(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){{2}}"
    rf"|172\.(?:1[6-9]|2\d|3[01])(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){{2}}"
    rf"|{_RFC1918_CLASS_C}(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){{2}})\b"
)
LOCAL_HOME_PATH_RE = re.compile(r"/" + "home" + r"/[A-Za-z0-9_.-]+", re.I)
LOCAL_RETRACTED: tuple[str, ...] = (
    "132/132", "1.000 IoU", "1.000 mean IoU", "1.0 click", "1.0 Live W21",
    "1.0 Live W20", "W21 CUA 1.0", "W20 CUA 1.0", "CUA 1.0", "pred==gt",
    "172 Scoped CUA", "172 scoped", "172 tests", "114/114", "0.648 IoU",
    "1,462-2,131", "1,462\u20132,131", "1,541 StoryForge", "1,565 StoryForge",
    "1,600 StoryForge", "1,208 SaaS Vitest", "1,244 SaaS Vitest", "t3/0bf4a590",
)


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        timeout=60,
    )


class InputError(Exception):
    pass


def load_patterns(repo: Path) -> tuple[re.Pattern[str], re.Pattern[str], tuple[str, ...], str]:
    """Import the incumbent gate's patterns if reachable; else local mirrors.

    Extraction is AST-anchored: only the top-level assignments for the
    pattern constants are executed, in a namespace seeded with `re`. The
    incumbent module's own top-level code (subprocess calls, paths) is
    never run, so this gate cannot couple to the fleet checkout.
    """
    for work_root in (repo.parent.parent.parent, WORK_ROOT_FALLBACK):
        gate = work_root / INCUMBENT_GATE
        if gate.is_file():
            import ast
            src = gate.read_text(encoding="utf-8", errors="replace")
            wanted = {"RFC1918_IP_RE", "HOME_PATH_RE", "RETRACTED_LITERALS",
                      "_RFC1918_CLASS_C"}
            picked: list[ast.stmt] = []
            for node in ast.parse(src).body:
                if not isinstance(node, (ast.Assign, ast.AnnAssign)):
                    continue
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                names = {t.id for t in targets if isinstance(t, ast.Name)}
                if names & wanted:
                    picked.append(node)
            ns: dict[str, object] = {"re": re}
            for node in picked:
                exec(compile(ast.Module([node], []), str(gate), "exec"), ns)  # noqa: S102
            required = {"RFC1918_IP_RE", "HOME_PATH_RE", "RETRACTED_LITERALS"}
            if required - set(ns):
                raise InputError(f"pattern constants not found in {gate}: "
                                 f"{sorted(required - set(ns))}")
            return (ns["RFC1918_IP_RE"], ns["HOME_PATH_RE"],
                    tuple(ns["RETRACTED_LITERALS"]), str(gate))
    return LOCAL_RFC1918_RE, LOCAL_HOME_PATH_RE, LOCAL_RETRACTED, "builtin-mirror"


def head_surfaces(repo: Path, ref: str = "HEAD") -> list[str]:
    r = _git(repo, "ls-tree", "-r", "--name-only", ref)
    if r.returncode != 0:
        raise InputError(f"git ls-tree failed: {r.stderr.strip()}")
    names = sorted(r.stdout.splitlines())
    out: list[str] = []
    for n in names:
        if (n.startswith("site/") and n.endswith(".html")) or n in NAMED_SURFACES:
            out.append(n)
    return out


def show_head_file(repo: Path, ref: str, rel: str) -> str:
    r = _git(repo, "show", f"{ref}:{rel}")
    if r.returncode != 0:
        raise InputError(f"git show {ref}:{rel} failed: {r.stderr.strip()}")
    return r.stdout


def scan(repo: Path, ref: str = "HEAD") -> dict:
    probe = _git(repo, "rev-parse", "--git-dir")
    if probe.returncode != 0:
        raise InputError(f"{repo} is not a git repository: {probe.stderr.strip()}")
    ip_re, home_re, retracted, pattern_src = load_patterns(repo)
    surfaces = head_surfaces(repo, ref)
    if not surfaces:
        raise InputError("no HEAD surfaces matched the scan set")
    findings: list[dict[str, object]] = []
    for rel in surfaces:
        txt = show_head_file(repo, ref, rel)
        ip_hits = ip_re.findall(txt)
        if ip_hits:
            findings.append({"rule": "rfc1918_ip_leak", "target": rel,
                             "detail": f"RFC1918 IP(s) at {ref}:{rel}: {sorted(set(ip_hits))[:3]}"})
        home_hits = home_re.findall(txt)
        if home_hits:
            findings.append({"rule": "home_path_leak", "target": rel,
                             "detail": f"home path(s) at {ref}:{rel}: {sorted(set(home_hits))[:3]}"})
        ret_hits = [tok for tok in retracted if tok in txt]
        if ret_hits:
            findings.append({"rule": "retracted_claim", "target": rel,
                             "detail": f"retracted literal(s) at {ref}:{rel}: {ret_hits}"})
    head = _git(repo, "rev-parse", "--short", ref).stdout.strip()
    return {
        "schema": SCHEMA,
        "repo": str(repo),
        "ref": ref,
        "head_sha": head,
        "pattern_source": pattern_src,
        "surfaces_scanned": len(surfaces),
        "findings": findings,
        "ok": not findings,
    }


def render_md(rep: dict) -> str:
    lines = [
        "# HEAD-tree zero-leak audit (W591)",
        "",
        f"- repo: `{rep['repo']}`  ref: `{rep['ref']}`  head: `{rep['head_sha']}`",
        f"- patterns: `{rep['pattern_source']}`",
        f"- surfaces scanned: {rep['surfaces_scanned']}",
        f"- result: {'CLEAN' if rep['ok'] else 'LEAKS'} ({len(rep['findings'])} findings)",
        "",
    ]
    for f in rep["findings"]:
        lines.append(f"- **{f['rule']}** `{f['target']}` — {f['detail']}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parent.parent)
    ap.add_argument("--ref", default="HEAD")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--json-out", type=Path)
    ap.add_argument("--md-out", type=Path)
    args = ap.parse_args(argv)
    try:
        rep = scan(args.repo, args.ref)
    except InputError as e:
        print(f"INPUT ERROR: {e}", file=sys.stderr)
        return 2
    blob = json.dumps(rep, indent=2, sort_keys=True)
    if args.json:
        print(blob)
    else:
        print(render_md(rep))
    if args.json_out:
        args.json_out.write_text(blob + "\n", encoding="utf-8")
    if args.md_out:
        args.md_out.write_text(render_md(rep), encoding="utf-8")
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
