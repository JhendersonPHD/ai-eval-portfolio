#!/usr/bin/env python3
"""W356 (ft5, 2026-12-23) — reduced-motion CSS media-query linter CLI (CSS->MD).

Verifies synthetic animation/transition CSS rules have matching
prefers-reduced-motion fallbacks.

Laws (schema ``l3-portfolio/reduced-motion/v1``; verified against live
sources 2026-12-23 via ops/research/search_hub.py --mode web):

  R1 animation_without_reduced_motion  a rule declaring animation motion
         has no reduced-motion fallback: no @media
         (prefers-reduced-motion: reduce) rule resetting that selector's
         animation family to none, and no universal "*" animation reset
         (MDN developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-
         reduced-motion — the media feature detects the user's
         reduced-motion setting; authors supply the fallback)
  R2 transition_without_reduced_motion the same law for transition
         motion; resets are property-family specific — a universal
         "* { animation: none }" does NOT cover transitions (MDN
         developer.mozilla.org/en-US/docs/Web/CSS/Guides/Media_queries/
         Using_for_accessibility — prefers-reduced-motion provides an
         experience with fewer animations AND transitions;
         blog.openreplay.com/prefers-reduced-motion-accessible-animation/
         — OS-level setting with values reduce/no-preference)
  R3 reduced_motion_query_malformed    an @media query mentioning
         prefers-reduced-motion that is not exactly the canonical
         "(prefers-reduced-motion: reduce)" form (missing colon, wrong
         value) — it parses as a media block but provides no coverage
  A1 keyframes_unreferenced            @keyframes never referenced by
         any animation value (advisory, rc-neutral)

Coverage model: a motion rule is covered when a VALID reduced-motion
block contains either (a) a rule for the same normalized selector
resetting the same property family to none, or (b) a universal "*"
rule resetting that family. !important is stripped before value
comparison; "none" values declare no motion. Selectors match on the
normalized (whitespace-collapsed, lowercased) selector string.

Counters: rules_seen (every style rule, media-inner included),
motion_rules (rules declaring animation/transition motion),
reduced_blocks (valid canonical reduced-motion media blocks),
keyframes_seen (@keyframes blocks; steps are never rules).

Exit codes: 0 = clean, 1 = findings, 2 = read error (read errors win).

Verification (W356):
  python3 tools/check_reduced_motion.py \\
      tools/check_reduced_motion_example.css --json --quiet; echo $?
      # 1 — fixture has 4 findings
  python3 -m pytest test_check_reduced_motion.py -q   # 16 passed
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCHEMA = "l3-portfolio/reduced-motion/v1"

LAW_KINDS = {
    "R1": "animation_without_reduced_motion",
    "R2": "transition_without_reduced_motion",
    "R3": "reduced_motion_query_malformed",
}
ADVISORY_KINDS = {"A1": "keyframes_unreferenced"}

COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
REF_TOKEN_RE = re.compile(r"[^\s,]+")
KEYFRAMES_RE = re.compile(r"^@(-[a-z0-9]+-)?keyframes\b", re.I)


def _line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def _norm_sel(sel: str) -> str:
    return re.sub(r"\s+", " ", sel).strip().lower()


def _norm_query(q: str) -> str:
    return re.sub(r"\s+", "", q).lower()


def _reset_value(val: str) -> str:
    return val.replace("!important", "").strip().lower()


def _motion_of(decls) -> dict:
    """Which property families declare motion (value != none)."""
    out = {"animation": False, "transition": False}
    for prop, val in decls:
        if _reset_value(val) == "none":
            continue
        if prop.startswith("animation"):
            out["animation"] = True
        elif prop.startswith("transition"):
            out["transition"] = True
    return out


def _resets_of(decls) -> dict:
    """Which property families are reset to none."""
    out = {"animation": False, "transition": False}
    for prop, val in decls:
        if _reset_value(val) != "none":
            continue
        if prop.startswith("animation"):
            out["animation"] = True
        elif prop.startswith("transition"):
            out["transition"] = True
    return out


def _parse(text: str) -> list:
    """Brace-matched CSS block parser; deterministic, stdlib only.

    Nodes: rule {kind,selector,line,decls} · media {kind,query,line,
    children} · keyframes {kind,name,line} (steps consumed whole — never
    rules) · other {kind,head,line,children} for remaining at-rules.
    """
    nodes = []
    i = 0
    n = len(text)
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
            break  # unbalanced braces — stop
        raw_head = text[i:b]
        head = raw_head.strip()
        line = _line_of(text, i + (len(raw_head) - len(head)))
        body = text[b + 1:j]
        i = j + 1
        low = head.lower()
        if low.startswith("@media"):
            nodes.append({"kind": "media", "query": head[6:].strip(),
                          "line": line, "children": _parse(body)})
        elif KEYFRAMES_RE.match(low):
            name = re.sub(r"^@(-[a-z0-9]+-)?keyframes\s*", "", head,
                          flags=re.I).strip()
            nodes.append({"kind": "keyframes", "name": name, "line": line})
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


def audit_text(name: str, text: str) -> dict:
    stripped = COMMENT_RE.sub(
        lambda m: "".join("\n" if c == "\n" else " " for c in m.group(0)),
        text)
    nodes = _parse(stripped)

    findings: list[dict] = []
    advisories: list[dict] = []
    by_law = {law: 0 for law in LAW_KINDS}
    adv_by_law = {law: 0 for law in ADVISORY_KINDS}
    rules_seen = 0
    motion_rules = 0
    reduced_blocks = 0
    keyframes_seen = 0
    motion_nodes: list[tuple[dict, dict]] = []
    kf_order: list[tuple[str, int]] = []
    kf_seen: set[str] = set()
    referenced: set[str] = set()
    reduced_sels: dict[str, dict] = {}
    universal = {"animation": False, "transition": False}
    malformed: list[tuple[int, str, str]] = []

    def walk(ns) -> None:
        nonlocal rules_seen, motion_rules, reduced_blocks, keyframes_seen
        for nd in ns:
            k = nd["kind"]
            if k == "rule":
                rules_seen += 1
                for prop, val in nd["decls"]:
                    if prop.startswith("animation"):
                        referenced.update(
                            t for t in
                            REF_TOKEN_RE.findall(_reset_value(val))
                            if t != "none")
                fams = _motion_of(nd["decls"])
                if fams["animation"] or fams["transition"]:
                    motion_rules += 1
                    motion_nodes.append((nd, fams))
            elif k == "keyframes":
                keyframes_seen += 1
                if nd["name"] and nd["name"] not in kf_seen:
                    kf_seen.add(nd["name"])
                    kf_order.append((nd["name"], nd["line"]))
            elif k == "media":
                qn = _norm_query(nd["query"])
                if "prefers-reduced-motion" not in qn:
                    walk(nd["children"])
                    continue
                if qn == "(prefers-reduced-motion:reduce)":
                    reduced_blocks += 1
                    walk(nd["children"])
                    for child in nd["children"]:
                        if child["kind"] != "rule":
                            continue
                        resets = _resets_of(child["decls"])
                        sel = _norm_sel(child["selector"])
                        if sel == "*":
                            if resets["animation"]:
                                universal["animation"] = True
                            if resets["transition"]:
                                universal["transition"] = True
                        else:
                            e = reduced_sels.setdefault(
                                sel, {"animation": False, "transition": False})
                            e["animation"] = (e["animation"]
                                              or resets["animation"])
                            e["transition"] = (e["transition"]
                                               or resets["transition"])
                else:
                    q = re.sub(r"\s+", " ", nd["query"]).strip()
                    reason = ("no (feature: value) colon" if ":" not in q
                              else "value is not 'reduce'")
                    malformed.append((nd["line"], q, reason))
                    walk(nd["children"])
            else:
                walk(nd["children"])

    walk(nodes)

    def fire(law: str, line: int, detail: str) -> None:
        findings.append({"file": name, "line": line, "law": law,
                         "kind": LAW_KINDS[law], "detail": detail})
        by_law[law] += 1

    for nd, fams in motion_nodes:
        sel = _norm_sel(nd["selector"])
        line = nd["line"]
        if fams["animation"] and not (
                reduced_sels.get(sel, {}).get("animation")
                or universal["animation"]):
            fire("R1", line,
                 'selector "%s" declares animation motion with no '
                 "reduced-motion fallback (selector match or universal "
                 '"*" animation reset)' % nd["selector"].strip())
        if fams["transition"] and not (
                reduced_sels.get(sel, {}).get("transition")
                or universal["transition"]):
            fire("R2", line,
                 'selector "%s" declares transition motion with no '
                 "reduced-motion fallback (selector match or universal "
                 '"*" transition reset)' % nd["selector"].strip())
    for line, q, reason in malformed:
        fire("R3", line,
             'media query "%s" mentions prefers-reduced-motion but is not '
             'the canonical "(prefers-reduced-motion: reduce)" form (%s); '
             "provides no coverage" % (q, reason))
    for kf, kf_line in kf_order:
        if kf not in referenced:
            advisories.append({
                "file": name, "line": kf_line, "law": "A1",
                "kind": ADVISORY_KINDS["A1"],
                "detail": '@keyframes "%s" is never referenced by any '
                          "animation value" % kf})
            adv_by_law["A1"] += 1

    findings.sort(key=lambda f: (f["file"], f["line"], f["law"]))
    advisories.sort(key=lambda a: (a["file"], a["line"], a["law"]))
    return {
        "schema": SCHEMA,
        "file": name,
        "rules_seen": rules_seen,
        "motion_rules": motion_rules,
        "reduced_blocks": reduced_blocks,
        "keyframes_seen": keyframes_seen,
        "by_law": by_law,
        "advisory_by_law": adv_by_law,
        "findings": findings,
        "advisories": advisories,
        "error": None,
    }


def _render_md(report: dict) -> str:
    fired = {k: v for k, v in report["by_law"].items() if v}
    lines = [
        "# Reduced-motion media-query audit (W356)",
        "",
        f"- schema: `{report['schema']}`",
        f"- file: `{report['file']}`",
        f"- rules seen: {report['rules_seen']} · motion rules: "
        f"{report['motion_rules']} · reduced-motion blocks: "
        f"{report['reduced_blocks']} · keyframes: "
        f"{report['keyframes_seen']}",
        f"- **findings: {len(report['findings'])}**"
        + (f" ({', '.join(f'{k} x{v}' for k, v in fired.items())})"
           if fired else ""),
        f"- A1 unreferenced-keyframes advisories (rc-neutral): "
        f"{sum(report['advisory_by_law'].values())}",
        "",
        "Laws: animation motion needs a prefers-reduced-motion fallback "
        "(R1; developer.mozilla.org/en-US/docs/Web/CSS/@media/"
        "prefers-reduced-motion) · transition motion needs its own "
        "fallback — resets are property-family specific (R2; MDN "
        "Using_for_accessibility) · only the canonical "
        "\"(prefers-reduced-motion: reduce)\" query counts (R3).",
        "",
        "## Findings",
        "",
    ]
    if report["findings"]:
        lines += ["| line | law | kind | detail |", "|---|---|---|---|"]
        for f in report["findings"]:
            lines.append(f"| {f['line']} | {f['law']} | `{f['kind']}` "
                         f"| {f['detail']} |")
    else:
        lines.append("_No findings._")
    if report["advisories"]:
        lines += ["", "## Advisories (rc-neutral)", ""]
        for a in report["advisories"]:
            lines.append(f"- [{a['law']}] line {a['line']}: {a['detail']}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("css", help="path to the synthetic animation CSS file")
    ap.add_argument("--json", action="store_true",
                    help="print the machine report on stdout")
    ap.add_argument("--md", action="store_true",
                    help="emit reports/reduced-motion-audit.{md,json}")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the human summary")
    args = ap.parse_args(argv)

    cpath = Path(args.css)
    if not cpath.is_file():
        print(f"reduced-motion: file not found: {cpath}", file=sys.stderr)
        return 2
    try:
        text = cpath.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"reduced-motion: bad read: {exc}", file=sys.stderr)
        return 2

    report = audit_text(str(cpath), text)

    if args.md:
        out = REPO / "reports"
        out.mkdir(parents=True, exist_ok=True)
        (out / "reduced-motion-audit.md").write_text(
            _render_md(report), encoding="utf-8")
        (out / "reduced-motion-audit.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    elif not args.quiet:
        print(f"rules={report['rules_seen']} "
              f"motion_rules={report['motion_rules']} "
              f"findings={len(report['findings'])} "
              f"advisories={len(report['advisories'])}")
        for f in report["findings"][:40]:
            print(f"  [{f['law']}] line {f['line']} {f['kind']}: {f['detail']}")

    return 1 if report["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
