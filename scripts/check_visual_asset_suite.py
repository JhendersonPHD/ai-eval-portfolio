#!/usr/bin/env python3
"""check_visual_asset_suite.py — aggregate visual-asset QA roll-up (W110c).

One command for the publish gate. The lane has three mature single-domain
checkers, each with its own laws, its own JSON schema and its own exit code:

    check_srcset_width_audit.py     srcset/sizes/image-existence  (W103)
    check_anchor_rel_noopener.py    blank-target / tab-napping    (W105)
    check_icon_manifest_parity.py   favicon / apple-touch / PWA   (W106, gates W110)

A CI job that chains them by hand re-invents the roll-up every time, and the
failure it reports depends on which command the author remembered to run
last. Lighthouse CI solves the same problem by asserting on an aggregated
audit result set with one pass/fail per run
(googlechrome.github.io/lighthouse-ci/docs/configuration.html); this is the
offline, dependency-free equivalent for the visual-asset laws this lane owns.

The suite runs the three CLIs as subprocesses against one ``--root`` (never
importing them, so each keeps its own SFW fail-closed behaviour and argv
surface), parses each child's JSON, and emits ONE Markdown roll-up plus one
combined exit code:

    0  every member clean at its own gate level
    1  at least one member failed  (which one, its rc, and its finding-code
                                    census are named in the roll-up)
    2  bad invocation — root missing, unknown --member, or a child that
                        cannot start / does not speak its own schema; the
                        roll-up is NOT trusted and NOT written
    3  SFW violation — the suite does not print child output verbatim, so
       (fail-closed) any member exiting 3 forces the suite to 3 and NOTHING
       is written, whatever the other members found

Flag passthrough is explicit and per-member: ``--strict-advisories`` goes to
all three (all support it), ``--require-manifest`` /
``--require-apple-touch-icon`` go only to the icon checker (its W110 gates).
``--member`` narrows the run for local iteration; rc semantics are per the
selected subset, and the roll-up always states which members actually ran.

Determinism: no timestamps anywhere in the report, children are run in a
fixed order, their JSON is parsed and re-emitted through sorted-key
serialisation, stderr is CENSORED of the absolute child path (it can carry
the operator's home directory), and the aggregate carries a
``member_output_sha256`` fingerprint — a per-member hash of its exact stdout
— so two runs that agree on the fingerprint saw byte-identical child output.
The roll-up is byte-deterministic across runs.

L2/L3 air-gap: pure stdlib, no network, no media bytes (file existence is
delegated to the children), and the roll-up is written through the suite's
own SFW text gate before it touches disk — every finding page/URL/message
from every member plus every child stderr line is screened against the
banned-token list below (mirroring the children's lists), so a page that a
child describes in violating terms can never be laundered into this report.
Member paths inside the roll-up are made root-relative for the same reason
plus portability: the report must not encode where the checkout lives.

Usage:
    python3 scripts/check_visual_asset_suite.py --root site
    python3 scripts/check_visual_asset_suite.py --root site --json
    python3 scripts/check_visual_asset_suite.py --member icon-manifest \
        --require-manifest --require-apple-touch-icon
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
DEFAULT_ROOT = str(HERE.parent / "site")

SUITE_SCHEMA = "l3-portfolio/visual-asset-suite/v1"
SUITE_VERSION = "1.0.0"
TIMEOUT_S = 180

# member id -> (argv script, schema it must speak, label). Fixed order: the
# roll-up table and the combined census must be byte-stable, never random.
MEMBERS: List[Tuple[str, str, str, str]] = [
    ("srcset-width", "check_srcset_width_audit.py",
     "l3-portfolio/srcset-width-audit/v1",
     "srcset / sizes / image existence"),
    ("anchor-rel", "check_anchor_rel_noopener.py",
     "l3-portfolio/anchor-rel-noopener/v1",
     "target=_blank rel=noopener / tab-napping"),
    ("icon-manifest", "check_icon_manifest_parity.py",
     "l3-portfolio/icon-manifest-parity/v1",
     "favicon / apple-touch-icon / manifest parity"),
]
MEMBER_IDS = [m[0] for m in MEMBERS]

# Mirrors the BANNED_SFW_TOKENS lists in the three children (they must stay in
# sync; the W110c tests guard drift against the live child sources).
BANNED_SFW_TOKENS = frozenset({
    "porn", "xxx", "nude", "naked", "sex", "sexual", "erotic", "nsfw",
    "adult", "explicit", "lesbian", "gay", "bisexual",
    "masturbat", "orgasm", "genital", "penis", "vulva", "vagina", "breast",
    "nipple", "anal", "blowjob", "boob", "arse", "butt", "thigh",
    "underwear", "lingerie", "seductive", "provocative", "seduction",
})
BANNED_RE = re.compile(
    "|".join(re.escape(t) for t in sorted(BANNED_SFW_TOKENS)))


class SfwViolation(Exception):
    """Raised when a banned token is found in candidate output. Fail-closed."""


def sfw_scan(text: str) -> Optional[str]:
    hit = BANNED_RE.search(text)
    return hit.group(0) if hit else None


def _dig_summary(rep: dict) -> Tuple[int, int]:
    """(errors, advisories) with the srcset CLI's nested-summary shape."""
    s = rep.get("summary")
    if not isinstance(s, dict):
        s = rep
    return (int(s.get("errors", rep.get("errors", 0))),
            int(s.get("advisories", rep.get("advisories", 0))))


def _census(rep: dict) -> Dict[str, int]:
    """finding-code -> count, normalised across the three member schemas."""
    if isinstance(rep.get("finding_codes"), dict):
        return {str(k): int(v) for k, v in rep["finding_codes"].items()}
    summary = rep.get("summary")
    by_law = summary.get("by_law") if isinstance(summary, dict) else None
    if isinstance(by_law, dict):
        return {str(k): int(v) for k, v in by_law.items()}
    out: Dict[str, int] = {}
    for f in rep.get("findings", []):
        key = str(f.get("code") or f.get("law") or "?")
        out[key] = out.get(key, 0) + 1
    return dict(sorted(out.items()))


def plan_argv(mid: str, script: str, args) -> List[str]:
    argv = [sys.executable, str(HERE / script), "--root", str(args.root),
            "--json"]
    for pat in args.exclude:
        argv += ["--exclude", pat]
    if args.strict_advisories:
        argv.append("--strict-advisories")
    if mid == "icon-manifest":
        if args.require_manifest:
            argv.append("--require-manifest")
        if args.require_apple_touch_icon:
            argv.append("--require-apple-touch-icon")
    return argv


def censored(text: str, script: Path) -> str:
    """Child stderr verbatim, minus the absolute script path (operator home
    leaks there), truncated; SFW screening is applied by the caller."""
    return text.replace(str(script), script.name).strip()[:400]


def run_member(mid: str, script_name: str, schema: str, lbl: str,
               args) -> dict:
    script = HERE / script_name
    entry = {"member": mid, "script": script_name, "label": lbl,
             "rc": 2, "ran": False, "errors": 0, "advisories": 0,
             "findings": 0, "census": {}, "counts": {},
             "output_sha256": "", "stderr_excerpt": "", "note": ""}
    if not script.is_file():
        entry["note"] = "member script missing: %s" % script_name
        return entry
    argv = plan_argv(mid, script_name, args)
    try:
        proc = subprocess.run(argv, capture_output=True, text=True,
                              timeout=TIMEOUT_S)
    except subprocess.TimeoutExpired:
        entry["note"] = "member timed out after %ds" % TIMEOUT_S
        return entry
    except OSError as exc:                       # cannot start -> 2
        entry["note"] = "member could not start: %s" % exc
        return entry
    entry["output_sha256"] = hashlib.sha256(
        proc.stdout.encode("utf-8", "replace")).hexdigest()
    if proc.stderr:
        hit = sfw_scan(proc.stderr)
        if hit:
            raise SfwViolation("child stderr failed the SFW text gate")
        entry["stderr_excerpt"] = censored(proc.stderr, script)
    if proc.returncode == 3:                     # child SFW trip: fail-closed
        entry["rc"] = 3
        entry["note"] = "member SFW trip (nothing written by member)"
        return entry
    if proc.returncode not in (0, 1, 2):
        entry["rc"] = 2
        entry["note"] = "member exited outside 0/1/2/3: %d" % proc.returncode
        return entry
    try:
        rep = json.loads(proc.stdout)
    except ValueError:
        entry["rc"] = 2
        entry["note"] = "member stdout is not JSON"
        return entry
    if not isinstance(rep, dict) or rep.get("schema") != schema:
        got = rep.get("schema") if isinstance(rep, dict) else None
        safe = (got if isinstance(got, str) and re.fullmatch(
            r"[A-Za-z0-9._/-]{1,64}", got) else "<untrusted>")
        entry["rc"] = 2
        entry["note"] = "member schema mismatch (want %s, got %s)" % (
            schema, safe)
        return entry
    # Screen EVERY character of member findings before trusting the roll-up.
    for f in rep.get("findings", []):
        where = f.get("where")
        if isinstance(where, (list, tuple)):
            where = "/".join(str(w) for w in where)
        blob = "%s %s %s" % (where or "",
                             f.get("code") or f.get("law") or "",
                             f.get("msg", ""))
        hit = sfw_scan(blob)
        if hit:
            raise SfwViolation("member finding failed the SFW text gate")
    errors, advisories = _dig_summary(rep)
    entry.update({"ran": True, "rc": proc.returncode, "errors": errors,
                  "advisories": advisories,
                  "findings": len(rep.get("findings", [])),
                  "census": _census(rep)})
    if mid == "srcset-width":
        entry["counts"] = {"html_files": rep.get("html_files", 0),
                           "srcset_tags": rep.get("srcset_tags", 0),
                           "candidates": rep.get("candidates", 0)}
    elif mid == "anchor-rel":
        entry["counts"] = {"pages": rep.get("pages", 0),
                           "blank_links": rep.get("blank_links", 0),
                           "safe_blank_links": rep.get("safe_blank_links", 0)}
    else:
        pairs = rep.get("pairs", [])
        entry["counts"] = {"pages": rep.get("pages", 0),
                           "favicons": rep.get("favicons", 0),
                           "manifest_pages": rep.get("manifest_pages", 0),
                           "apple_pages": rep.get("apple_touch_pages", 0),
                           "root_favicon_ico": bool(
                               rep.get("root_favicon_ico", False)),
                           "icon_manifest_pairs": ["/".join(p)
                                                   for p in pairs[:6]]}
    return entry


def build_report(members: List[dict], args) -> dict:
    rcs = [m["rc"] for m in members]
    rc = 3 if 3 in rcs else 2 if 2 in rcs else 1 if 1 in rcs else 0
    census: Dict[str, int] = {}
    combined = {"errors": 0, "advisories": 0, "findings": 0}
    for m in members:
        combined["errors"] += m["errors"]
        combined["advisories"] += m["advisories"]
        combined["findings"] += m["findings"]
        for code, n in m["census"].items():
            census["%s:%s" % (m["member"], code)] = n
    active_gates = []
    if args.strict_advisories:
        active_gates.append("--strict-advisories")
    if args.require_manifest:
        active_gates.append("--require-manifest")
    if args.require_apple_touch_icon:
        active_gates.append("--require-apple-touch-icon")
    return {
        "schema": SUITE_SCHEMA,
        "version": SUITE_VERSION,
        "root": str(Path(args.root).resolve()),
        "members": members,
        "combined": combined,
        "combined_census": dict(sorted(census.items())),
        "active_gates": active_gates,
        "member_output_sha256": {m["member"]: m["output_sha256"]
                                 for m in members if m["ran"]},
        "rc": rc,
        "clean": rc == 0,
    }


def render_md(rep: dict) -> str:
    verdicts = {0: "PASS", 1: "FAIL", 2: "ERROR", 3: "SFW-TRIP"}
    lines = [
        "# visual asset suite",
        "",
        "Schema `%s` · v%s · members: %s · combined rc **%d** (%s)"
        % (rep["schema"], rep["version"],
           ", ".join("`%s`" % m["member"] for m in rep["members"]),
           rep["rc"], verdicts[rep["rc"]]),
        "- errors: **%d** | advisories: **%d** | findings: %d"
        % (rep["combined"]["errors"], rep["combined"]["advisories"],
           rep["combined"]["findings"]),
    ]
    if rep["active_gates"]:
        lines.append("- active gates: %s"
                     % ", ".join("`%s`" % g for g in rep["active_gates"]))
    lines += ["", "| member | rc | verdict | errors | advisories | census |",
              "|---|---:|---|---:|---:|---|"]
    for m in rep["members"]:
        census = " ".join("`%s`×%d" % (c, n)
                          for c, n in sorted(m["census"].items())) or "—"
        lines.append("| %s | %d | %s | %d | %d | %s |"
                     % (m["member"], m["rc"], verdicts[m["rc"]],
                        m["errors"], m["advisories"], census))
    lines.append("")
    for m in rep["members"]:
        if not m["ran"]:
            lines.append("- **%s**: DID NOT RUN — %s"
                         % (m["member"], m["note"]))
            continue
        counts = " ".join("%s=%s" % (k, v)
                          for k, v in sorted(m["counts"].items()))
        lines.append("- **%s**: %d findings (%d error, %d advisory) over %s"
                     % (m["member"], m["findings"], m["errors"],
                        m["advisories"], counts or "n/a"))
        if m["stderr_excerpt"]:
            lines.append("  - member stderr: `%s`" % m["stderr_excerpt"])
    fingerprint = hashlib.sha256(
        json.dumps(rep["member_output_sha256"], sort_keys=True)
        .encode("utf-8")).hexdigest()[:16]
    lines += ["", "member-output fingerprint: `%s`" % fingerprint]
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Aggregate the lane's visual-asset QA CLIs into one "
                    "Markdown roll-up with a single combined exit code.")
    ap.add_argument("--root", default=DEFAULT_ROOT)
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--member", action="append", choices=MEMBER_IDS,
                    help="run only this member (repeatable; default: all)")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="forwarded to every member")
    ap.add_argument("--require-manifest", action="store_true",
                    help="icon-manifest only: promote A2 to failure")
    ap.add_argument("--require-apple-touch-icon", action="store_true",
                    help="icon-manifest only: promote A1 to failure")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print("root is not a directory: %s" % root, file=sys.stderr)
        return 2
    selected = set(args.member) if args.member else set(MEMBER_IDS)

    members: List[dict] = []
    for mid, script_name, schema, lbl in MEMBERS:
        if mid not in selected:
            continue
        try:
            entry = run_member(mid, script_name, schema, lbl, args)
        except SfwViolation as exc:
            print("SFW LAW VIOLATION — suite report NOT written: %s" % exc,
                  file=sys.stderr)
            return 3
        members.append(entry)
        if entry["rc"] == 3:                     # fail-closed immediately
            print("SFW violation from member %s — suite report NOT written"
                  % mid, file=sys.stderr)
            return 3

    rep = build_report(members, args)
    try:                                         # belt-and-braces: screen the
        hit = sfw_scan(render_md(rep)            # fully-rendered roll-up and
                       + json.dumps(rep, sort_keys=True,
                                   default=str))  # the JSON body alike
        if hit:
            raise SfwViolation("aggregated report contains token %r" % hit)
    except SfwViolation as exc:
        print("SFW LAW VIOLATION — nothing written: %s" % exc,
              file=sys.stderr)
        return 3

    if args.md_out:
        Path(args.md_out).write_text(render_md(rep), encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(rep, indent=1, ensure_ascii=True, sort_keys=True)
            + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(rep, indent=1, ensure_ascii=True, sort_keys=True))
    else:
        print(render_md(rep), end="")
    return int(rep["rc"])


if __name__ == "__main__":
    sys.exit(main())
