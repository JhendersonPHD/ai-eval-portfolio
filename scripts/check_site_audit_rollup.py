#!/usr/bin/env python3
"""check_site_audit_rollup.py — aggregate the lane's site-audit CLIs.

Read-only, stdlib-only runner that chains the existing site QA scripts
(internal links, heading skips, XML feeds, feed/site parity, robots/sitemap
alignment, case-study word budget) into ONE Markdown roll-up plus a single
combined exit code. Each member runs as a subprocess against its own CLI so
the roll-up never imports (and never mutates) audit state; no member is
passed a flag that writes repo files (check_heading_skip_links.py needs a
--json PATH, so its payload lands in a private scratch dir that is removed
on exit; --md is never forwarded anywhere).

Suite exit code (rollup convention, distinct from the members' own):
  0  every member ran and passed
  1  every member ran; at least one audit FAILED (findings/violations)
  2  at least one member could not run (missing script, timeout, bad
     stdout, schema mismatch, child exit outside 0/1/2)
Member-fail vs member-error is derived per child from its own rc convention,
never guessed. Output is byte-stable: fixed member order, sorted census
keys, sha256 fingerprint of every member payload.

Schema: l3-portfolio/site-audit-rollup/v1
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
DEFAULT_ROOT = REPO / "site"
SUITE_SCHEMA = "l3-portfolio/site-audit-rollup/v1"
SUITE_VERSION = "1.0"
TIMEOUT_S = 150

# member id -> (script, expected schema or None, one-line label)
MEMBERS: List[Tuple[str, str, Optional[str], str]] = [
    ("internal-links", "check_internal_links.py", None,
     "in-page href/src resolution across site/*.html"),
    ("heading-skip", "check_heading_skip_links.py",
     "l3-portfolio/heading-skip-links/v1",
     "anchor targets that skip heading levels (S1/S2/S3)"),
    ("xml-feeds", "check_xml_feeds.py", None,
     "well-formedness of XML/atom/rss payloads"),
    ("feed-parity", "check_feed_site_parity.py",
     "l3-portfolio/feed-site-parity-audit/v1",
     "feed URLs vs pages on disk (coverage / orphans)"),
    ("robots-sitemap", "check_robots_sitemap_alignment.py",
     "l3-portfolio/robots-sitemap-alignment/v1",
     "robots groups vs sitemap-announced URLs"),
    ("word-budget", "check_case_study_word_budget.py",
     "l3-portfolio/word-budget-reading-time/v1",
     "case-study reading time vs word budget"),
]
MEMBER_IDS = [m[0] for m in MEMBERS]

# children whose exit 2 means "audit found failures" (all six do; recorded
# per member so a future convention change is explicit, not silent)
FAIL_RC = {mid: 2 for mid in MEMBER_IDS}
FAIL_RC["word-budget"] = 2


def plan_argv(mid: str, script_name: str, args, scratch: Path) -> List[str]:
    """Child argv, honouring each CLI's own flags; never a repo-writing flag.

    Root differs per member: word-budget's own default is the repo (its glob
    is repo-relative `site/case-studies/*.html`), while heading-skip's --json
    takes a PATH (its payload never lands on stdout) and gets no extra flag.
    """
    argv = [sys.executable, str(HERE / script_name)]
    if mid == "internal-links":
        argv += ["--site", str(args.root), "--json"]   # its flag is --site
    elif mid == "heading-skip":
        argv += ["--root", str(args.root), "--quiet",
                 "--json", str(scratch / "heading-skip.json")]
    elif mid == "word-budget":
        argv += ["--root", str(REPO), "--json"]
    else:
        argv += ["--root", str(args.root), "--json"]
    return argv


def censored(text: str, script: Path) -> str:
    """Child stderr verbatim minus the absolute script path, truncated."""
    return text.replace(str(script), script.name).strip()[:400]


def _dig(rep: dict, mid: str) -> Tuple[int, int, Dict[str, int], Dict[str, object]]:
    """(failed_items, advisories, census, counts) normalised per member."""
    if mid == "internal-links":
        broken = rep.get("broken") or []
        return (len(broken), 0,
                {"broken": len(broken)},
                {"pages": rep.get("pages", 0),
                 "refs_checked": rep.get("refs_checked", 0),
                 "refs_total": rep.get("refs_total", 0)})
    if mid == "heading-skip":
        by = {str(k): int(v) for k, v in (rep.get("by_law") or {}).items()}
        n = sum(by.values()) or len(rep.get("findings") or [])
        return (n, 0, dict(sorted(by.items())),
                {"pages": len(rep.get("pages") or []),
                 "scanned": rep.get("scanned", 0)})
    if mid == "xml-feeds":
        by = {str(k): int(v) for k, v in (rep.get("by_kind") or {}).items()}
        n = len(rep.get("violations") or [])
        return (n, 0, dict(sorted(by.items())),
                {"files": rep.get("files", 0),
                 "entries": rep.get("entries", 0)})
    counts = rep.get("counts") or {}
    if mid == "feed-parity":
        by: Dict[str, int] = {}
        by.update({str(k): int(v)
                   for k, v in (counts.get("by_kind") or {}).items()})
        by.update({str(k): int(v) for k, v in
                   (counts.get("advisories_by_kind") or {}).items()})
        errs = int(counts.get("findings", 0)) + int(counts.get("structural", 0))
        return (errs, int(counts.get("advisories", 0)), dict(sorted(by.items())),
                {"documents": len(rep.get("files") or []),
                 "pages_covered": counts.get("pages_covered", 0),
                 "pages_on_disk": counts.get("pages_on_disk", 0)})
    if mid == "robots-sitemap":
        by = {str(k): int(v) for k, v in counts.items()
              if k != "advisories" and int(v) > 0}
        return (sum(by.values()), int(counts.get("advisories", 0)),
                dict(sorted(by.items())),
                {"declared_sitemaps": len(rep.get("declared_sitemaps") or []),
                 "documents": len(rep.get("documents") or [])})
    # word-budget
    by = {}
    by.update({str(k): int(v) for k, v in (rep.get("law_counts") or {}).items()})
    by.update({str(k): int(v)
               for k, v in (rep.get("advisory_counts") or {}).items()})
    return (len(rep.get("findings") or []), len(rep.get("advisories") or []),
            dict(sorted(by.items())),
            {"pages": len(rep.get("per_page") or []),
             "prose_words": (rep.get("totals") or {}).get("prose_words", 0)})


def run_member(mid: str, script_name: str, schema: Optional[str], lbl: str,
               args, scratch: Path) -> dict:
    script = HERE / script_name
    entry = {"member": mid, "script": script_name, "label": lbl,
             "rc": 2, "ran": False, "failed": 0, "advisories": 0,
             "census": {}, "counts": {}, "output_sha256": "",
             "stderr_excerpt": "", "note": ""}
    if not script.is_file():
        entry["note"] = "member script missing: %s" % script_name
        return entry
    argv = plan_argv(mid, script_name, args, scratch)
    try:
        proc = subprocess.run(argv, capture_output=True, text=True,
                              timeout=TIMEOUT_S)
    except subprocess.TimeoutExpired:
        entry["note"] = "member timed out after %ds" % TIMEOUT_S
        return entry
    except OSError as exc:
        entry["note"] = "member could not start: %s" % exc
        return entry
    if proc.stderr:
        entry["stderr_excerpt"] = censored(proc.stderr, script)
    if proc.returncode not in (0, 1, 2):
        entry["rc"] = 2
        entry["note"] = "member exited outside 0/1/2: %d" % proc.returncode
        return entry
    if proc.returncode == 1:
        entry["rc"] = 2
        entry["note"] = "member could not run its audit (exit 1)"
        return entry
    # payload: stdout for most; heading-skip writes its --json file
    try:
        if mid == "heading-skip":
            raw = (scratch / "heading-skip.json").read_text(encoding="utf-8")
        else:
            raw = proc.stdout
        rep = json.loads(raw)
    except (ValueError, OSError):
        entry["rc"] = 2
        entry["note"] = "member payload is not readable JSON"
        return entry
    entry["output_sha256"] = hashlib.sha256(
        raw.encode("utf-8", "replace")).hexdigest()
    if not isinstance(rep, dict) or (schema and rep.get("schema") != schema):
        got = rep.get("schema") if isinstance(rep, dict) else None
        safe = (got if isinstance(got, str) and re.fullmatch(
            r"[A-Za-z0-9._/-]{1,64}", got) else "<none>")
        entry["rc"] = 2
        entry["note"] = "member schema mismatch (want %s, got %s)" % (
            schema, safe)
        return entry
    failed, advisories, census, counts = _dig(rep, mid)
    expect = FAIL_RC[mid] if failed else 0
    if proc.returncode != expect:
        entry["rc"] = 2
        entry["note"] = ("member rc %d disagrees with payload (expected %d)"
                         % (proc.returncode, expect))
        return entry
    entry.update({"ran": True,
                  "rc": 1 if failed else 0,     # suite-level verdict
                  "failed": failed, "advisories": advisories,
                  "census": census, "counts": counts})
    return entry


def build_report(members: List[dict], args) -> dict:
    rcs = [m["rc"] for m in members]
    rc = 2 if 2 in rcs else 1 if 1 in rcs else 0
    census: Dict[str, int] = {}
    combined = {"failed": 0, "advisories": 0}
    for m in members:
        combined["failed"] += m["failed"]
        combined["advisories"] += m["advisories"]
        for code, n in m["census"].items():
            census["%s:%s" % (m["member"], code)] = n
    return {
        "schema": SUITE_SCHEMA,
        "version": SUITE_VERSION,
        "root": str(Path(args.root).resolve()),
        "members": members,
        "combined": combined,
        "combined_census": dict(sorted(census.items())),
        "member_output_sha256": {m["member"]: m["output_sha256"]
                                 for m in members if m["ran"]},
        "rc": rc,
        "clean": rc == 0,
    }


def render_md(rep: dict) -> str:
    verdicts = {0: "PASS", 1: "FAIL", 2: "ERROR"}
    lines = [
        "# site audit rollup",
        "",
        "Schema `%s` · v%s · members: %s · combined rc **%d** (%s)"
        % (rep["schema"], rep["version"],
           ", ".join("`%s`" % m["member"] for m in rep["members"]),
           rep["rc"], verdicts[rep["rc"]]),
        "- failed items: **%d** | advisories: %d"
        % (rep["combined"]["failed"], rep["combined"]["advisories"]),
        "",
        "| member | verdict | failed | advisories | census |",
        "|---|---|---:|---:|---|",
    ]
    for m in rep["members"]:
        census = " ".join("`%s`×%d" % (c, n)
                          for c, n in sorted(m["census"].items())) or "—"
        lines.append("| %s | %s | %d | %d | %s |"
                     % (m["member"], verdicts[m["rc"]], m["failed"],
                        m["advisories"], census))
    lines.append("")
    for m in rep["members"]:
        if not m["ran"]:
            lines.append("- **%s**: DID NOT RUN — %s"
                         % (m["member"], m["note"]))
            continue
        counts = " ".join("%s=%s" % (k, v)
                          for k, v in sorted(m["counts"].items()))
        lines.append("- **%s**: %d failed, %d advisories over %s"
                     % (m["member"], m["failed"], m["advisories"],
                        counts or "n/a"))
        if m["stderr_excerpt"]:
            lines.append("  - member stderr: `%s`" % m["stderr_excerpt"])
    fingerprint = hashlib.sha256(
        json.dumps(rep["member_output_sha256"], sort_keys=True)
        .encode("utf-8")).hexdigest()[:16]
    lines += ["", "member-output fingerprint: `%s`" % fingerprint]
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Run the lane's site-audit CLIs read-only and roll them "
                    "up into one Markdown summary with a combined exit code.")
    ap.add_argument("--root", default=str(DEFAULT_ROOT),
                    help="site root handed to every member (default: site/)")
    ap.add_argument("--member", action="append", choices=MEMBER_IDS,
                    help="run only this member (repeatable; default: all)")
    ap.add_argument("--json", action="store_true",
                    help="print the rollup JSON payload instead of Markdown")
    ap.add_argument("--md-out", help="also write the Markdown rollup here")
    ap.add_argument("--json-out", help="also write the JSON payload here")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the stdout rollup (out files still write)")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print("root is not a directory: %s" % root, file=sys.stderr)
        return 2
    selected = set(args.member) if args.member else set(MEMBER_IDS)
    scratch = Path(tempfile.mkdtemp(prefix="site-audit-rollup-"))
    try:
        members = [run_member(mid, script, schema, lbl, args, scratch)
                   for mid, script, schema, lbl in MEMBERS if mid in selected]
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    rep = build_report(members, args)
    text = json.dumps(rep, indent=1, ensure_ascii=True, sort_keys=True)
    if args.md_out:
        Path(args.md_out).write_text(render_md(rep), encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(text + "\n", encoding="utf-8")
    if not args.quiet:
        if args.json:
            print(text)
        else:
            sys.stdout.write(render_md(rep))
    return int(rep["rc"])


if __name__ == "__main__":
    sys.exit(main())
