#!/usr/bin/env python3
"""CSP header directive hardening checker — Wave 209 (neon_1_ci_portfolio lane).

Pure Python stdlib CLI. Scores synthetic Content-Security-Policy strings
(one policy per TXT file, semicolon-separated directives) and writes
Markdown plus optional JSON.

Laws (findings; PER FILE — one finding per law, detail lists every directive
that triggered it):
  F1_unsafe_inline            'unsafe-inline' in any directive source list
  F2_unsafe_eval              'unsafe-eval' in any directive source list
  F3_wildcard_source          bare '*' source in any directive
  F4_missing_frame_ancestors  policy carries no frame-ancestors directive
Advisories (never move the exit code):
  A1_missing_default_src      no default-src fallback directive
  A2_subdomain_wildcard       '*.host' source (broad but bounded)

Score = 100 - 20*F1 - 20*F2 - 15*F3 - 25*F4, floor 0.
Grades: A >= 90, B >= 75, C >= 50, D < 50.

Structural error: a file with zero directives -> CspError -> rc 1.
Exit codes: 0 = no findings, 2 = at least one finding, 1 = structural error.

Divergence: build_atom_reader_html.py audits renderability of Atom cards;
check_feed_validity.py (W208) audits feed XML; check_css_tokens.py (W207)
audits CSS tokens. None parses CSP header strings.
Schema: l3-portfolio/csp-hardening-score/v1
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

SCHEMA = "l3-portfolio/csp-hardening-score/v1"
TOOL_NAME = "tools/check_csp_hardening.py"

F1 = "F1_unsafe_inline"
F2 = "F2_unsafe_eval"
F3 = "F3_wildcard_source"
F4 = "F4_missing_frame_ancestors"
A1 = "A1_missing_default_src"
A2 = "A2_subdomain_wildcard"

FINDING_LAWS = (F1, F2, F3, F4)
ADVISORY_LAWS = (A1, A2)

DEDUCTIONS = {F1: 20, F2: 20, F3: 15, F4: 25}


class CspError(Exception):
    """Structural error: empty or directive-less policy."""


def parse_policy(text: str) -> list:
    """Split a CSP header value into [(directive_name, [source, ...]), ...].

    Directive names are lowercased (CSP keywords are case-insensitive).
    Sources keep their case; one layer of surrounding quotes is stripped so
    keyword checks see bare tokens ('unsafe-inline' -> unsafe-inline).
    """
    directives = []
    for chunk in text.split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        parts = chunk.split()
        name = parts[0].lower()
        sources = []
        for p in parts[1:]:
            if len(p) > 1 and p[0] in "'\"" and p[-1] == p[0]:
                p = p[1:-1]
            sources.append(p)
        directives.append((name, sources))
    return directives


def grade(score: int) -> str:
    if score >= 90:
        return "A"
    if score >= 75:
        return "B"
    if score >= 50:
        return "C"
    return "D"


def score_of(laws) -> int:
    """Deterministic score from a list of finding laws; floor 0."""
    return max(0, 100 - sum(DEDUCTIONS[law] for law in laws))


def check_policy(text: str) -> dict:
    """Score one policy. Raises CspError when there are no directives."""
    directives = parse_policy(text)
    if not directives:
        raise CspError("policy has no directives")
    names = {name for name, _ in directives}

    findings = []
    advisories = []

    def hit(law: str, triggered: list, detail: str) -> None:
        findings.append({"law": law, "directives": triggered,
                         "detail": detail})

    inline_dirs = [n for n, srcs in directives
                   if any(s.lower() == "unsafe-inline" for s in srcs)]
    eval_dirs = [n for n, srcs in directives
                 if any(s.lower() == "unsafe-eval" for s in srcs)]
    star_dirs = [n for n, srcs in directives if any(s == "*" for s in srcs)]
    sub_dirs = [n for n, srcs in directives
                if any(s.startswith("*.") for s in srcs)]

    if inline_dirs:
        hit(F1, inline_dirs,
            "'unsafe-inline' in " + ", ".join(inline_dirs))
    if eval_dirs:
        hit(F2, eval_dirs,
            "'unsafe-eval' in " + ", ".join(eval_dirs))
    if star_dirs:
        hit(F3, star_dirs,
            "bare '*' source in " + ", ".join(star_dirs))
    if "frame-ancestors" not in names:
        hit(F4, [],
            "no frame-ancestors directive (frame/clickjacking policy absent)")
    if "default-src" not in names:
        advisories.append({"law": A1, "directives": [],
                           "detail": "no default-src fallback directive"})
    if sub_dirs:
        advisories.append({"law": A2, "directives": sub_dirs,
                           "detail": "subdomain wildcard '*.host' in "
                           + ", ".join(sub_dirs)})

    fl = [f["law"] for f in findings]
    score = score_of(fl)
    return {
        "directive_count": len(directives),
        "directive_names": sorted(names),
        "findings": findings,
        "advisories": advisories,
        "score": score,
        "grade": grade(score),
    }


def audit(paths) -> dict:
    """Audit a list of file paths. Returns the environment dict."""
    files = []
    all_findings = []
    all_advisories = []
    structural = False
    for p in paths:
        path = Path(p)
        entry = {"path": str(path)}
        try:
            result = check_policy(path.read_text(encoding="utf-8"))
        except (CspError, OSError) as exc:
            entry["status"] = "structural_error"
            entry["detail"] = str(exc)
            files.append(entry)
            structural = True
            continue
        entry["status"] = "ok"
        entry["score"] = result["score"]
        entry["grade"] = result["grade"]
        entry["counts"] = {
            "directives": result["directive_count"],
            "findings": len(result["findings"]),
            "advisories": len(result["advisories"]),
        }
        entry["directive_names"] = result["directive_names"]
        for f in result["findings"]:
            f = dict(f, path=str(path))
            all_findings.append(f)
        for a in result["advisories"]:
            a = dict(a, path=str(path))
            all_advisories.append(a)
        files.append(entry)

    scores = [f["score"] for f in files if f.get("status") == "ok"]
    env = {
        "schema": SCHEMA,
        "tool": TOOL_NAME,
        "title": "CSP hardening audit",
        "counts": {
            "files": len(files),
            "policies": len(files),
            "findings": len(all_findings),
            "advisories": len(all_advisories),
        },
        "score_summary": {
            "min": min(scores) if scores else None,
            "max": max(scores) if scores else None,
            "mean": round(sum(scores) / len(scores), 2) if scores else None,
        },
        "structural_errors": structural,
        "files": files,
        "findings": all_findings,
        "advisories": all_advisories,
    }
    return env


def audit_text(root, name: str, text: str) -> dict:
    """Write text to root/name then audit it (test helper path)."""
    p = Path(root) / name
    p.write_text(text, encoding="utf-8")
    return audit([str(p)])


def render_markdown(env: dict) -> str:
    c = env["counts"]
    lines = ["# " + env["title"], ""]
    lines += [
        "Schema `%s` · tool `%s` · files %d · policies %d · "
        "findings **%d** · advisories %d" % (
            env["schema"], env["tool"], c["files"], c["policies"],
            c["findings"], c["advisories"]),
        "",
        "## Score table",
        "",
        "| File | Score | Grade | Findings | Advisories | Directives |",
        "|---|---|---|---|---|---|",
    ]
    for f in env["files"]:
        if f.get("status") == "structural_error":
            lines.append("| `%s` | — | — | — | — | structural error |"
                         % f["path"])
        else:
            lines.append("| `%s` | %d | %s | %d | %d | %d |" % (
                f["path"], f["score"], f["grade"],
                f["counts"]["findings"], f["counts"]["advisories"],
                f["counts"]["directives"]))
    lines.append("")
    ss = env["score_summary"]
    if ss["min"] is not None:
        lines.append("Score range: %d–%d (mean %.2f)."
                     % (ss["min"], ss["max"], ss["mean"]))
        lines.append("")
    for law in FINDING_LAWS + ADVISORY_LAWS:
        rows = [r for r in env["findings"] + env["advisories"]
                if r["law"] == law]
        if not rows:
            continue
        lines += ["## " + law, ""]
        for r in rows:
            lines.append("- `%s` — %s" % (r["path"], r["detail"]))
        lines.append("")
    lines += [
        "---",
        "Generated by `%s` · schema `%s` · laws are per file (one finding "
        "per law, detail lists every triggering directive); advisories never "
        "move the exit code." % (env["tool"], env["schema"]),
        "",
    ]
    return "\n".join(lines)


def _write_atomic(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp-csp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*", help="CSP .txt files to audit")
    ap.add_argument("--root", action="append", default=[],
                    help="directory of *.txt policies (repeatable, sorted, "
                    "non-recursive)")
    ap.add_argument("--json", action="store_true",
                    help="print the JSON environment to stdout")
    ap.add_argument("--md", action="store_true",
                    help="print the Markdown report to stdout")
    ap.add_argument("--out", help="write Markdown here (JSON sidecar: "
                    "same stem, .json)")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--title", default="CSP hardening audit")
    args = ap.parse_args(argv)

    paths = list(args.files)
    for root in args.root:
        paths.extend(sorted(str(p) for p in Path(root).glob("*.txt")))

    env = audit(paths)
    env["title"] = args.title
    if not paths:
        env["title"] = args.title

    rc = 0
    if env["structural_errors"]:
        rc = 1
    elif env["counts"]["findings"]:
        rc = 2

    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        _write_atomic(out, render_markdown(env))
        _write_atomic(out.with_suffix(".json"),
                      json.dumps(env, indent=2, sort_keys=True) + "\n")
    if args.json:
        print(json.dumps(env, indent=2, sort_keys=True))
    elif args.md:
        print(render_markdown(env))
    elif not args.quiet and not args.out:
        for f in env["files"]:
            if f.get("status") == "structural_error":
                print("%s: STRUCTURAL ERROR (%s)" % (f["path"], f["detail"]))
            else:
                print("%s: score %d (%s) — %d findings, %d advisories"
                      % (f["path"], f["score"], f["grade"],
                         f["counts"]["findings"], f["counts"]["advisories"]))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())