#!/usr/bin/env python3
"""W221 — reduced-motion QUERY COVERAGE checker: animated rules vs effective
prefers-reduced-motion fallbacks, with corrected media-query semantics (CSS/JS
corpus -> MD/JSON).

Why this exists next to W356 (tools/check_reduced_motion.py, schema
reduced-motion/v1): W356 matches the reduced-motion media query by exact
normalized string and counts coverage only as value ``none`` on selector
``*`` or an exactly-matching selector. On the live corpus that misflags
MDN's own documented safe patterns: ``landing.css:1676``
``@media (prefers-reduced-motion: no-preference)`` (self-guarding by
design — motion applies only when the user did NOT ask for reduction)
fires R3, and ``a11y-landmark-motion-lab.css``'s reduce block using the
canonical duration-threshold reset ``*, *::before, *::after {
animation-duration: 0.01ms !important; transition-duration: 0.01ms
!important }`` (131 hits repo-wide) leaves five covered transitions
flagged R2. This checker owns query *recognition* and reset *effect*:

  Q  a reduce block is any @media whose query contains a recognized
     condition ``(prefers-reduced-motion: reduce)`` — comma-separated
     media lists, ``screen and`` / ``only`` qualifiers and the
     ``(-webkit-prefers-reduced-motion: reduce)`` legacy spelling all
     register; ``(prefers-reduced-motion: no-preference)`` and
     ``not all and (prefers-reduced-motion: reduce)`` mark the block as
     motion-GUARDING (motion inside is self-exempt, no coverage owed);
     any other value (``reduced``, ``true``) is an invalid mention.

Laws (schema ``l3-portfolio/reduced-motion-rules/v1``; verified against
developer.mozilla.org/en-US/docs/Web/CSS/Guides/Media_queries/
Using_for_accessibility — fetched live 2026-12-26 via
ops/research/search_hub.py --fetch-url: the feature has exactly two
values, ``reduce`` ("user prefers an interface that minimizes
non-essential motion") and ``no-preference``, and MDN's own safe reset
snippet is duration-based (0.01ms) — value-none-only coverage is too
narrow — and developer.mozilla.org/en-US/docs/Web/CSS/@media/
prefers-reduced-motion — authors supply the fallback for the user's OS
setting):

  M1 motion_rule_uncovered    a rule declaring animation motion
       (animation shorthand / animation-name != none) or transition
       motion (transition shorthand / transition-property /
       transition-duration > 0) outside any guarding or reduce block,
       with no EFFECTIVE reset of that family in any recognized reduce
       block: effective = same normalized selector (or one member of a
       comma selector list) or a universal ``*`` member, and the reset
       value is ``none`` / a duration <= --max-reset-seconds
       (default 0.011s, so MDN's 0.01ms passes) / iteration-count 1
       alone does NOT count (motion still runs once, duration-heavy).
       scroll-behavior is its own family: ``smooth`` owed an ``auto``
       (or initial/unset/revert) reset.
  M2 query_value_invalid      a @media query mentions
       prefers-reduced-motion (any spelling/prefix) but no comma part
       carries a valid condition value (reduce / no-preference, incl.
       the ``not``-inverted form) — the block matches nothing
       meaningful and its inner resets register as coverage for nothing.
  M3 reduce_block_empty_reset  a recognized reduce block exists and the
       file has motion rules, yet the block declares zero resets for
       every needed family — the author wrote a block that covers
       nothing (common when only hover styles were moved inside).
  A1 legacy_prefixed_coverage  advisory, rc-neutral: coverage was
       registered ONLY through the non-standard
       ``(-webkit-prefers-reduced-motion: ...)`` spelling.

Counters: files (scanned), rules_seen, motion_rules (outside guarding
blocks), guarding_blocks (no-preference / not-inverted), reduce_blocks
(valid reduce blocks), self_guarded_rules (motion inside a guarding
block — exempt by construction), covered (motion rules with effective
reset), families {animation, transition, scroll}: declared/reset.

Exit codes: 0 = clean, 1 = findings, 2 = read/usage error (errors win).
Deterministic: files sorted; findings sorted by (file, line, law).
Read-only. Never touches site/page.html; writes only --md targets.

Usage:
  python3 tools/check_reduced_motion_rules.py site/ --json | head
  python3 tools/check_reduced_motion_rules.py fixtures/x.css --md
  python3 tools/check_reduced_motion_rules.py d/ --strict  # none-only
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCHEMA = "l3-portfolio/reduced-motion-rules/v1"

LAW_KINDS = {
    "M1": "motion_rule_uncovered",
    "M2": "query_value_invalid",
    "M3": "reduce_block_empty_reset",
}
ADVISORY_KINDS = {"A1": "legacy_prefixed_coverage"}

COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
# one condition group inside a media query, e.g. (prefers-reduced-motion: reduce)
RM_COND_RE = re.compile(r"\(\s*(-webkit-)?prefers-reduced-motion\s*:\s*([^)]+?)\s*\)", re.I)
INV_RE = re.compile(r"\bnot\b[^,()]*\(\s*(?:-webkit-)?prefers-reduced-motion\s*:\s*reduce\b", re.I)
DURVAL_RE = re.compile(r"^([\d.]+)(ms|s)$")


def _line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def _norm_sel(sel: str) -> str:
    return re.sub(r"\s+", " ", sel).strip().lower()


def sel_members(sel: str) -> list[str]:
    """Normalized comma members of a selector list."""
    return [_norm_sel(p) for p in sel.split(",") if p.strip()]


def _val_reset(v: str) -> str:
    return v.replace("!important", "").strip().lower()


def _dur_seconds(val: str) -> float | None:
    """Seconds for the FIRST time token of a duration value, else None."""
    for tok in _val_reset(val).split():
        m = DURVAL_RE.match(tok)
        if m:
            return float(m.group(1)) * (0.001 if m.group(2) == "ms" else 1.0)
    return None


def _is_reset(d: float, strict: bool, max_reset_s: float) -> bool:
    """A duration counts as an effective motion kill: 0s always, or at or
    under max_reset_s (MDN's 0.01ms safe-reset snippet) unless --strict."""
    return d == 0 or (not strict and d <= max_reset_s)


def classify_query(query: str) -> dict:
    """Q-model: split on commas, inspect each part.

    Returns {reduce: bool, guarding: bool, invalid_mention: bool,
             legacy_only: bool, mentions: bool}
    """
    mentions = False
    reduce = False
    guarding = False
    invalid_part = False
    for part in query.split(","):
        if "prefers-reduced-motion" not in part.lower():
            continue
        mentions = True
        m = INV_RE.search(part)
        if m:
            guarding = True
            continue
        for mm in RM_COND_RE.finditer(part):
            val = _val_reset(mm.group(2))
            if val == "reduce":
                reduce = True
            elif val == "no-preference":
                guarding = True
            else:
                invalid_part = True
    info = {
        "mentions": mentions,
        "reduce": reduce,
        "guarding": guarding and not reduce,
        "invalid_mention": invalid_part and not (reduce or guarding),
        "legacy_only": False,
    }
    std = False
    leg = False
    if reduce:
        for part in query.split(","):
            for mm in RM_COND_RE.finditer(part):
                if _val_reset(mm.group(2)) == "reduce":
                    if mm.group(1):
                        leg = True
                    else:
                        std = True
    info["legacy_only"] = reduce and leg and not std
    return info


def _families_of(decls: list[tuple[str, str]], strict: bool,
                 max_reset_s: float) -> tuple[dict, dict]:
    """(motion, resets) per family for one rule body."""
    motion = {"animation": False, "transition": False, "scroll": False}
    resets = {"animation": False, "transition": False, "scroll": False}
    for prop, val in decls:
        v = _val_reset(val)
        if prop in ("animation", "animation-name"):
            if v != "none":
                motion["animation"] = True
            else:
                resets["animation"] = True
        elif prop == "animation-duration":
            d = _dur_seconds(val)
            if d is None:               # unknown (var) — assume motion
                motion["animation"] = True
            elif _is_reset(d, strict, max_reset_s):
                resets["animation"] = True
            elif d > 0:
                motion["animation"] = True
        elif prop in ("transition", "transition-property"):
            if v == "none":
                resets["transition"] = True
            else:
                motion["transition"] = True
        elif prop == "transition-duration":
            d = _dur_seconds(val)
            if d is None:
                motion["transition"] = True
            elif _is_reset(d, strict, max_reset_s):
                resets["transition"] = True
            elif d > 0:
                motion["transition"] = True
        elif prop == "scroll-behavior":
            if v == "smooth":
                motion["scroll"] = True
            elif v in ("auto", "initial", "unset", "revert", "revert-layer"):
                resets["scroll"] = True
        # animation-delay / transition-delay / iteration-count / timing alone
        # are neither motion nor a full reset (iteration-count 1 still plays).
    return motion, resets


def _parse(text: str) -> list:
    """Brace-matched CSS parse: rule / media / keyframes / other nodes."""
    nodes = []
    i, n = 0, len(text)
    while i < n:
        b = text.find("{", i)
        if b < 0:
            break
        depth = 0
        j = b
        while j < n:
            if text[j] == "{":
                depth += 1
            elif text[j] == "}":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        if j >= n:
            break
        raw_head = text[i:b]
        head = raw_head.strip()
        line = _line_of(text, i + (len(raw_head) - len(head)))
        body = text[b + 1:j]
        i = j + 1
        low = head.lower()
        if low.startswith("@media"):
            nodes.append({"kind": "media", "query": head[6:].strip(),
                          "line": line, "children": _parse(body)})
        elif re.match(r"^@(-[a-z0-9]+-)?keyframes\b", low):
            nodes.append({"kind": "keyframes", "line": line})
        elif low.startswith("@"):
            nodes.append({"kind": "other", "head": head, "line": line,
                          "children": _parse(body)})
        else:
            decls = []
            for chunk in body.split(";"):
                if ":" in chunk:
                    prop, _, val = chunk.partition(":")
                    decls.append((prop.strip().lower(), val.strip()))
            nodes.append({"kind": "rule", "selector": head, "line": line,
                          "decls": decls})
    return nodes


def audit_text(name: str, text: str, strict: bool = False,
               max_reset_s: float = 0.011) -> dict:
    stripped = COMMENT_RE.sub(
        lambda m: "".join("\n" if c == "\n" else " " for c in m.group(0)),
        text)
    nodes = _parse(stripped)

    findings: list[dict] = []
    advisories: list[dict] = []
    by_law = {law: 0 for law in LAW_KINDS}
    adv_by_law = {law: 0 for law in ADVISORY_KINDS}
    counters = {
        "rules_seen": 0, "motion_rules": 0, "self_guarded_rules": 0,
        "reduce_blocks": 0, "guarding_blocks": 0, "covered": 0,
        "families": {"animation": 0, "transition": 0, "scroll": 0},
        "resets": {"animation": 0, "transition": 0, "scroll": 0},
    }
    motion_nodes: list[tuple[dict, dict]] = []
    # coverage registry: family -> {"universal": bool, "sels": set[str]}
    cov: dict[str, dict] = {
        "animation": {"universal": False, "sels": set()},
        "transition": {"universal": False, "sels": set()},
        "scroll": {"universal": False, "sels": set()},
    }
    legacy_cov: dict[str, bool] = {"animation": False, "transition": False,
                                   "scroll": False}
    std_cov: dict[str, bool] = {"animation": False, "transition": False,
                                "scroll": False}
    any_reset_in_reduce = {"animation": False, "transition": False,
                           "scroll": False}

    def walk(ns: list, in_guard: bool, in_reduce: bool, legacy: bool) -> None:
        for nd in ns:
            k = nd["kind"]
            if k == "rule":
                counters["rules_seen"] += 1
                motion, resets = _families_of(nd["decls"], strict,
                                              max_reset_s)
                fams = [f for f in motion if motion[f]]
                if any(resets.values()) and in_reduce:
                    sel_list = sel_members(nd["selector"])
                    universal = "*" in sel_list
                    for f in ("animation", "transition", "scroll"):
                        if resets[f]:
                            any_reset_in_reduce[f] = True
                            if universal:
                                cov[f]["universal"] = True
                            else:
                                for s in sel_list:
                                    cov[f]["sels"].add(s)
                            (legacy_cov if legacy else std_cov)[f] = True
                if fams and in_guard:
                    counters["self_guarded_rules"] += 1
                elif fams and not in_reduce:
                    counters["motion_rules"] += 1
                    for f in fams:
                        counters["families"][f] += 1
                    motion_nodes.append((nd, motion))
            elif k == "media":
                info = classify_query(nd["query"])
                if info["invalid_mention"]:
                    findings.append({
                        "file": name, "line": nd["line"], "law": "M2",
                        "kind": LAW_KINDS["M2"],
                        "detail": 'media query "%s" mentions '
                                  "prefers-reduced-motion with an invalid "
                                  "value (only reduce / no-preference exist)"
                                  % re.sub(r"\s+", " ", nd["query"]).strip(),
                    })
                    by_law["M2"] += 1
                if info["reduce"]:
                    counters["reduce_blocks"] += 1
                    walk(nd["children"], False, True, info["legacy_only"])
                elif info["guarding"]:
                    counters["guarding_blocks"] += 1
                    walk(nd["children"], True, False, False)
                else:
                    walk(nd["children"], in_guard, in_reduce, legacy)
            elif k == "keyframes":
                pass
            else:
                walk(nd.get("children", []), in_guard, in_reduce, legacy)

    walk(nodes, False, False, False)

    def fire(law: str, line: int, detail: str) -> None:
        findings.append({"file": name, "line": line, "law": law,
                         "kind": LAW_KINDS[law], "detail": detail})
        by_law[law] += 1

    needed = set()
    for nd, motion in motion_nodes:
        sel = _norm_sel(nd["selector"])
        members = sel_members(nd["selector"])
        for f in ("animation", "transition", "scroll"):
            if not motion[f]:
                continue
            needed.add(f)
            hit = (cov[f]["universal"] or sel in cov[f]["sels"]
                   or any(m in cov[f]["sels"] for m in members))
            if hit:
                counters["covered"] += 1
                if not std_cov[f] and legacy_cov[f]:
                    advisories.append({
                        "file": name, "line": nd["line"], "law": "A1",
                        "kind": ADVISORY_KINDS["A1"],
                        "detail": "coverage for family %s registered only "
                                  "through -webkit-prefers-reduced-motion"
                                  % f})
                    adv_by_law["A1"] += 1
                continue
            fam_word = ("scroll-behavior smooth" if f == "scroll" else
                        "animation" if f == "animation" else "transition")
            fire("M1", nd["line"],
                 'selector "%s" declares %s motion with no effective '
                 "reset in any recognized reduce block (match a selector "
                 "member or universal * with none/0s/%gs duration)"
                 % (sel, fam_word, max_reset_s))
    for f in sorted(any_reset_in_reduce):
        counters["resets"][f] = any_reset_in_reduce[f]
    if motion_nodes and counters["reduce_blocks"] and not any(
            any_reset_in_reduce[f] for f in needed):
        fire("M3", min(nd["line"] for nd, _ in motion_nodes),
             "file has %d motion rule(s) and %d reduce block(s), but no "
             "reduce block resets any needed family (%s)"
             % (len(motion_nodes), counters["reduce_blocks"],
                ", ".join(sorted(needed))))

    findings.sort(key=lambda x: (x["file"], x["line"], x["law"]))
    advisories.sort(key=lambda x: (x["file"], x["line"], x["law"]))
    return {
        "schema": SCHEMA,
        "file": name,
        **counters,
        "by_law": by_law,
        "advisory_by_law": adv_by_law,
        "findings": findings,
        "advisories": advisories,
        "error": None,
    }


def collect_paths(arg: str) -> list[Path] | None:
    p = Path(arg)
    if p.is_dir():
        return sorted(p.glob("*.css"))
    if p.is_file():
        return [p]
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="reduced-motion query-coverage checker (W221)")
    ap.add_argument("path", help="CSS file or directory of *.css")
    ap.add_argument("--json", action="store_true", help="machine report")
    ap.add_argument("--md", action="store_true",
                    help="write reports/reduced-motion-rules.{md,json}")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--strict", action="store_true",
                    help="only value none / 0s counts as a reset (reject "
                         "MDN 0.01ms duration-threshold resets)")
    ap.add_argument("--max-reset-seconds", type=float, default=0.011,
                    help="duration at or under which a duration reset "
                         "counts as effective (default 0.011s)")
    ap.add_argument("--fail-on-advisory", action="store_true")
    args = ap.parse_args(argv)

    paths = collect_paths(args.path)
    if paths is None:
        print("rm-rules: path not found: %s" % args.path, file=sys.stderr)
        return 2

    reports = []
    errors = 0
    for fp in paths:
        try:
            text = fp.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            errors += 1
            reports.append({"schema": SCHEMA, "file": str(fp),
                            "error": str(exc), "findings": [],
                            "advisories": []})
            continue
        reports.append(audit_text(str(fp), text, args.strict,
                                  args.max_reset_seconds))

    total_find = sum(len(r["findings"]) for r in reports)
    total_adv = sum(len(r.get("advisories", [])) for r in reports)
    summary = {
        "schema": SCHEMA,
        "path": args.path,
        "files": len(reports),
        "read_errors": errors,
        "findings": total_find,
        "advisories": total_adv,
        "by_law": {law: sum(r["by_law"][law] for r in reports
                            if "by_law" in r) for law in LAW_KINDS},
        "counters": {
            "rules_seen": sum(r.get("rules_seen", 0) for r in reports),
            "motion_rules": sum(r.get("motion_rules", 0) for r in reports),
            "self_guarded_rules": sum(r.get("self_guarded_rules", 0)
                                      for r in reports),
            "reduce_blocks": sum(r.get("reduce_blocks", 0) for r in reports),
            "guarding_blocks": sum(r.get("guarding_blocks", 0)
                                   for r in reports),
            "covered": sum(r.get("covered", 0) for r in reports),
        },
        "reports": reports,
    }

    if args.md:
        out = REPO / "reports"
        out.mkdir(parents=True, exist_ok=True)
        (out / "reduced-motion-rules.md").write_text(
            _render_md(summary), encoding="utf-8")
        (out / "reduced-motion-rules.json").write_text(
            json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")

    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    elif not args.quiet:
        print("files=%d rules=%d motion=%d self_guarded=%d covered=%d "
              "findings=%d advisories=%d"
              % (summary["files"], summary["counters"]["rules_seen"],
                 summary["counters"]["motion_rules"],
                 summary["counters"]["self_guarded_rules"],
                 summary["counters"]["covered"], total_find, total_adv))
        for r in reports:
            for f in r["findings"][:40]:
                print("  [%s] %s:%d %s" % (f["law"], f["file"], f["line"],
                                           f["kind"]))

    if errors:
        return 2
    if total_find:
        return 1
    if total_adv and args.fail_on_advisory:
        return 1
    return 0


def _render_md(summary: dict) -> str:
    c = summary["counters"]
    lines = [
        "# Reduced-motion query-coverage audit (W221)",
        "",
        "- schema: `%s`" % summary["schema"],
        "- path: `%s`" % summary["path"],
        "- files: %d · rules seen: %d · motion rules: %d · self-guarded "
        "(no-preference/not) : %d · reduce blocks: %d · covered: %d"
        % (summary["files"], c["rules_seen"], c["motion_rules"],
           c["self_guarded_rules"], c["reduce_blocks"], c["covered"]),
        "- **findings: %d** (%s)" % (
            summary["findings"],
            ", ".join("%s x%d" % (k, v) for k, v in summary["by_law"].items()
                      if v) or "none"),
        "- advisories (rc-neutral): %d" % summary["advisories"],
        "",
        "Laws: M1 animated rule without an effective reset in a recognized "
        "reduce block (developer.mozilla.org/en-US/docs/Web/CSS/Guides/"
        "Media_queries/Using_for_accessibility — MDN's own safe reset is "
        "duration-based 0.01ms; a universal compound `*, *::before, "
        "*::after` counts universal) · M2 query mentions the feature with "
        "an invalid value (only reduce / no-preference exist) · M3 reduce "
        "block resets no needed family despite file motion. `no-preference` "
        "and `not ... reduce` blocks are motion-guarding by construction: "
        "inner motion is self-exempt, not unflagged.",
        "",
        "## Findings",
        "",
    ]
    any_f = False
    for r in summary["reports"]:
        if r.get("error"):
            lines.append("- read error: `%s`: %s" % (r["file"], r["error"]))
            any_f = True
        for f in r["findings"]:
            lines.append("- [%s] `%s:%d` %s — %s"
                         % (f["law"], f["file"], f["line"], f["kind"],
                            f["detail"]))
            any_f = True
    if not any_f:
        lines.append("_No findings._")
    adv = [a for r in summary["reports"] for a in r.get("advisories", [])]
    if adv:
        lines += ["", "## Advisories (rc-neutral)", ""]
        for a in adv[:80]:
            lines.append("- [%s] `%s:%d` %s" % (a["law"], a["file"],
                                                a["line"], a["kind"]))
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.exit(main())
