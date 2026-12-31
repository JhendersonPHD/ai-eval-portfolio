#!/usr/bin/env python3
"""port_font_subset_cli.py — webfont weight/subset, preload, fallback-stack audit.

Wave 539 (mm4_ci_portfolio; PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md: the
explainer renders and Deep Dive panels ship caption/subtitle typography — every
extra weight that leaks into a subset is kilobytes on the LCP path, every
missing preload is a swap flash on the intro showcase). This CLI audits a
DECLARED font-usage model (a JSON fixture or emitted tool report) against the
three failure families that silently cost performance:

1. WEIGHT/SUBSET DRIFT — CSS uses font-weight: 650 but only 400/700 faces
   were subsetted (browser synthesises faux-bold: blurry, non-reproducible);
   or faces are shipped that no rule ever uses (bytes on every load);
   or a variable font ships a weight_range AND static faces for the same
   axis (double payload).
2. PRELOAD CONTRACT — web.dev/articles/preload-critical-assets: a font
   preload MUST carry `as="font"` AND `crossorigin` (fonts are fetched in
   anonymous-CORS mode; a preload without crossorigin is a SECOND,
   unmatched fetch — the classic 2x font download); at most 1-2 preloads per
   family (above-the-fold only); an orphan preload (href matches no shipped
   face) preloads bytes nothing renders with.
3. FALLBACK STACK COMPLETENESS — web.dev/articles/font-best-practices: a
   webfont stack must terminate in a generic family (sans-serif/serif/
   monospace/...) and carry a local fallback before the generic (system
   face with similar metrics cuts CLS from the swap). A stack referencing a
   family that is not declared in the model names a font nobody ships.

Incumbent tools do NOT cover this: W203 (font-og-print lab, report text)
checks @font-face/preload PARITY in live CSS; there is no offline CLI that
takes a declared font model and judges weight coverage, preload
correctness, and stack completeness with exit codes — needed because the
video-overhaul typography spec changes weights per render, and a synthetic-
fixture gate can run in CI with zero site mutation (strict L2/L3 air-gap).

GROUNDING (fetched/verified 2026-12-30):
- web.dev/articles/preload-critical-assets — "rel=preload for fonts must be
  paired with crossorigin; without it the browser makes a second request".
- web.dev/articles/font-best-practices — subset to used weights; fallback
  stacks with size-adjust/metrics to reduce swap CLS; font-display swap.
- developer.mozilla.org/en-US/docs/Web/CSS/@font-face/font-display.

SCHEMA `l3-portfolio/font-usage-subset/v1`. Pure stdlib, offline, read-only,
deterministic (no clock, no paths scanned — input is ONE JSON document),
no network, no browser.

FIXTURE SHAPE (all keys optional except ids noted):
  {"fonts":    [{"family" (required, str),
                 "kind": "web"|"variable"|"system"   (default "web"),
                 "faces": [{"weight": num, "style": "normal"|"italic",
                            "file": str} ...],       (variable: faces MAY
                 "weight_range": [lo, hi]}],         be empty
   "used_weights": [num ...],                        # font-weight values
   "preloads": [{"href": str (required), "as": str, "crossorigin": bool,
                 "type": str}],                      # link rel=preload rows
   "stacks":   [{"name": str (required — the CSS custom prop / selector),
                 "list": [str ...],                  # font-family items
                 "font_display": str}],              # if known
   "pages":    [{"stack_refs": [str ...]}]}          # stacks used per page

LAWS.

ERRORS (move the exit code):
``W1 used_weight_without_face``   used weight has no static face and no
                                  variable range covering it (faux synthesis);
                                  only fires when a webfont is declared.
``W2 shipped_face_never_used``    static face weight outside used_weights and
                                  outside every variable range (subset waste).
``W3 variable_plus_static_overlap`` family is variable with weight_range AND
                                  ships static faces whose weights the range
                                  already covers (double payload on one axis).
``P1 preload_as_not_font``        preload row with as != "font" (browser
                                  mis-prioritises / second fetch).
``P2 preload_missing_crossorigin`` font preload without crossorigin: fonts
                                  second unmatched download (web.dev law).
``P3 orphan_preload``             preload href matches no shipped face file.
``P4 duplicate_preload``          two preload rows share one href.
``P5 preload_over_budget``        >2 preloads reference one family (above-the-
                                  fold budget exhausted; rest should be CSS).
``S1 stack_missing_generic``      font-family list has no generic terminal.
``S2 stack_no_local_fallback``    generic is immediately preceded only by the
                                  webfont itself (no local system face).
``S3 stack_undeclared_family``    list names a declared-looking family that is
                                  not in fonts[] (nobody ships it).

ADVISORIES (--strict moves the exit code):
``A1 weight_uncovered_but_face_adjacent``  used weight within 100 of a shipped
                                  static weight (likely a typo'd weight).
``A2 preload_type_mismatch``      declared type/extension disagrees with the
                                  matched face file extension.
``A3 font_display_blocking``      preloaded webfont whose stack declares
                                  font-display: block/auto (swap/fallback
                                  preferred with preload).

RC contract: 0 clean, 1 findings (or advisories with --strict), 2 usage /
unreadable / invalid JSON.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/font-usage-subset/v1"

GENERICS = {
    "serif", "sans-serif", "monospace", "cursive", "fantasy",
    "system-ui", "ui-serif", "ui-sans-serif", "ui-monospace", "ui-rounded",
    "emoji", "math", "fangsong",
}
# Local/system families that count as metric fallbacks even though they are
# named fonts, not generics (web.dev font-best-practices fallback examples).
LOCAL_FALLBACKS = {
    "-apple-system", "blinkmacsystemfont", "segoe ui", "roboto", "helvetica",
    "helvetica neue", "arial", "menlo", "sfmono-regular", "sf mono", "consolas",
    "liberation sans", "dejavu sans", "carlito", "garamond", "times new roman",
    "inter var",
}


def _law(level: str, code: str, target: str, detail: str) -> Dict[str, str]:
    return {"level": level, "law": code, "target": target, "detail": detail}


def _norm(name: str) -> str:
    return name.strip().strip("'\"").lower()


def load_model(path: Path) -> Dict[str, Any]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("fixture root must be a JSON object")
    return raw


def audit(model: Dict[str, Any]) -> Tuple[List[Dict[str, str]], Dict[str, Any]]:
    findings: List[Dict[str, str]] = []
    fonts: List[Dict[str, Any]] = model.get("fonts") or []
    by_family: Dict[str, Dict[str, Any]] = {}
    for f in fonts:
        fam = f.get("family")
        if not isinstance(fam, str) or not fam.strip():
            findings.append(_law("E", "S3", "<fonts>", "font entry without family"))
            continue
        key = _norm(fam)
        if key in by_family:
            findings.append(_law("E", "S3", key, "family declared twice in fonts[]"))
        by_family[key] = f
    used = [w for w in (model.get("used_weights") or []) if isinstance(w, (int, float))]
    preloads: List[Dict[str, Any]] = model.get("preloads") or []
    stacks: List[Dict[str, Any]] = model.get("stacks") or []
    pages: List[Dict[str, Any]] = model.get("pages") or []

    def covered(w: float) -> bool:
        for fam, f in by_family.items():
            if f.get("kind") == "system":
                continue
            lo_hi = f.get("weight_range")
            if isinstance(lo_hi, (list, tuple)) and len(lo_hi) == 2:
                if isinstance(lo_hi[0], (int, float)) and lo_hi[0] <= w <= lo_hi[1]:
                    return True
            for face in f.get("faces") or []:
                if isinstance(face, dict) and face.get("weight") == w:
                    return True
        return False

    # ---- W1/W2 weight/subset drift -------------------------------------
    # Weight coverage is a webfont law only: with zero declared webfonts the
    # stack resolves to system faces, which serve every CSS weight natively
    # (the site's zero-CDN -apple-system case).
    has_webfont = any(f.get("kind") != "system" for f in by_family.values())
    for w in sorted(set(used)):
        if has_webfont and not covered(w):
            findings.append(_law("E", "W1", str(w), "no static face and no variable weight_range covers this used weight; browser faux-synthesises"))
    face_weights = {}  # family -> [weights]
    face_files = {}    # href-lower -> (family, weight, ext)
    for fam, f in by_family.items():
        if f.get("kind") == "system":
            continue
        ws = []
        rng = f.get("weight_range")
        for face in f.get("faces") or []:
            if not isinstance(face, dict):
                continue
            wt = face.get("weight")
            ws.append(wt)
            fn = face.get("file")
            if isinstance(fn, str):
                face_files[_norm(fn)] = (fam, wt, Path(fn).suffix.lstrip(".").lower())
        for wt in ws:
            if isinstance(wt, (int, float)) and wt not in used and not (
                isinstance(rng, (list, tuple)) and len(rng) == 2
                and isinstance(rng[0], (int, float)) and rng[0] <= wt <= rng[1]):
                findings.append(_law("E", "W2", f"{fam}:{wt}", "shipped face weight never used by any CSS rule; subset waste"))
        face_weights[fam] = ws
        if f.get("kind") == "variable" and isinstance(rng, (list, tuple)) and len(rng) == 2:
            lo, hi = rng[0], rng[1]
            if isinstance(lo, (int, float)) and isinstance(hi, (int, float)):
                for wt in ws:
                    if isinstance(wt, (int, float)) and lo <= wt <= hi:
                        findings.append(_law("E", "W3", f"{fam}:{wt}", "static face inside the variable weight_range; double payload on one axis"))
    # A1: near-miss weight typos
    if used and has_webfont:
        shipped_nums = {wt for ws in face_weights.values() for wt in ws if isinstance(wt, (int, float))}
        for w in sorted(set(used)):
            if covered(w):
                continue
            near = [s for s in shipped_nums if 0 < abs(s - w) <= 100]
            if near:
                findings.append(_law("A", "A1", str(w), f"weight uncovered but adjacent to shipped {sorted(near)}; likely a stale weight in CSS or a missing subset face"))

    # ---- preload laws ---------------------------------------------------
    seen_href: Dict[str, int] = {}
    fam_preload_count: Dict[str, int] = {}
    for pr in preloads:
        href = pr.get("href")
        if not isinstance(href, str) or not href.strip():
            findings.append(_law("E", "P3", "<preload>", "preload row without href"))
            continue
        hn = _norm(href)
        seen_href[hn] = seen_href.get(hn, 0) + 1
        asv = (pr.get("as") or "").lower()
        if asv != "font":
            findings.append(_law("E", "P1", href, f"preload as=\"{pr.get('as') or ''}\" — font preloads need as=\"font\""))
        if not pr.get("crossorigin"):
            findings.append(_law("E", "P2", href, "missing crossorigin: fonts fetch in anonymous-CORS mode, so this preload is a second unmatched download"))
        match = face_files.get(hn) or face_files.get(_norm(Path(hn).name))
        if match is None:
            findings.append(_law("E", "P3", href, "orphan preload: href matches no shipped face file"))
        else:
            fam = match[0]
            fam_preload_count[fam] = fam_preload_count.get(fam, 0) + 1
            declared = (pr.get("type") or "").lower()
            if declared:
                ext = match[2]
                token = declared.split("/")[-1].lstrip("x-")
                if token and token != ext:
                    findings.append(_law("A", "A2", href, f"declared type {pr['type']} disagrees with face extension .{ext}"))
    for hn, n in seen_href.items():
        if n > 1:
            findings.append(_law("E", "P4", hn, f"preload href repeated {n}x"))
    for fam, n in fam_preload_count.items():
        if n > 2:
            findings.append(_law("E", "P5", fam, f"{n} preloads for one family; above-the-fold budget is 1-2 (web.dev), move the rest to stylesheet order"))
    # A3: blocking font-display on a preloaded family
    preloaded_fams = set(fam_preload_count)
    st_by_name = {}
    for st in stacks:
        name = st.get("name")
        if isinstance(name, str):
            st_by_name[_norm(name)] = st
    for st in stacks:
        fd = (st.get("font_display") or "").lower()
        if fd in ("block", "auto"):
            fams = {_norm(x) for x in (st.get("list") or []) if _norm(x) in preloaded_fams}
            if fams:
                findings.append(_law("A", "A3", st.get("name", "?"), f"font-display:{fd} on a preloaded webfont ({sorted(fams)}); swap/fallback paired with preload avoids invisible-text delay"))

    # ---- stack laws -----------------------------------------------------
    ref_counts: Dict[str, int] = {}
    for pg in pages:
        for r in (pg.get("stack_refs") or []):
            ref_counts[_norm(str(r))] = ref_counts.get(_norm(str(r)), 0) + 1
    for st in stacks:
        name = st.get("name")
        lst = [str(x) for x in (st.get("list") or [])]
        low = [_norm(x) for x in lst]
        tgt = name if isinstance(name, str) else "<stack>"
        if not lst:
            findings.append(_law("E", "S1", tgt, "empty font-family list"))
            continue
        has_generic = low[-1] in GENERICS
        if not has_generic:
            findings.append(_law("E", "S1", tgt, f"stack does not terminate in a generic family (ends {lst[-1]!r}); if every named face is absent, the browser's default is unpredictable"))
        named = [x for x in low if x not in GENERICS and x not in LOCAL_FALLBACKS]
        web_named = [x for x in named if x in by_family]
        unknown = [x for x in named if x not in by_family and x not in LOCAL_FALLBACKS]
        # families that are neither declared nor recognised local fallbacks:
        for x in unknown:
            # only blame it when SOME family in the stack is a declared webfont
            # (a pure system stack like Menlo,monospace must stay clean)
            if web_named:
                findings.append(_law("E", "S3", f"{tgt}:{x}", "stack references a font family nobody declares/ships"))
        if has_generic and web_named:
            pre_generic = low[:-1]
            has_local = any(x in LOCAL_FALLBACKS or (x in by_family and by_family[x].get("kind") == "system") for x in pre_generic)
            if not has_local:
                findings.append(_law("E", "S2", tgt, "no local/system fallback before the generic keyword; the swap lands straight on the generic face (large CLS risk per web.dev)"))
        # case-mismatch advisory would land here in future; S4 reserved
        ref = ref_counts.get(_norm(str(tgt)), 0)
        if ref == 0 and (pages or []):
            pass  # unreferenced stack is not a law; pages[] may be partial

    stats = {
        "fonts": len(fonts),
        "faces": sum(len(f.get("faces") or []) for f in fonts),
        "used_weights": len(set(used)),
        "preloads": len(preloads),
        "stacks": len(stacks),
        "pages": len(pages),
        "errors": sum(1 for x in findings if x["level"] == "E"),
        "advisories": sum(1 for x in findings if x["level"] == "A"),
    }
    return findings, stats


def render_md(findings: List[Dict[str, str]], stats: Dict[str, Any], src: str) -> str:
    out = [f"# port font-subset audit — {src}", "",
           f"schema `{SCHEMA}` | fonts {stats['fonts']} | faces {stats['faces']} | "
           f"used weights {stats['used_weights']} | preloads {stats['preloads']} | "
           f"stacks {stats['stacks']} | errors {stats['errors']} | advisories {stats['advisories']}", ""]
    if not findings:
        out.append("PASS — weights covered, preload contract clean, stacks complete.")
    for lv in ("E", "A"):
        rows = [x for x in findings if x["level"] == lv]
        if not rows:
            continue
        out.append(f"## {'Errors' if lv == 'E' else 'Advisories'} ({len(rows)})")
        for x in rows:
            out.append(f"- `{x['law']}` **{x['target']}** — {x['detail']}")
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fixture", required=True, help="path to the font-usage JSON model")
    ap.add_argument("--json", action="store_true", help="print JSON payload")
    ap.add_argument("--out", default=None, help="write Markdown report to this path")
    ap.add_argument("--strict", action="store_true", help="advisories move the exit code")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    src = Path(args.fixture)
    try:
        model = load_model(src)
    except (OSError, ValueError, json.JSONDecodeError) as e:
        print(f"error: cannot load fixture: {e}", file=sys.stderr)
        return 2

    findings, stats = audit(model)
    payload = {"schema": SCHEMA, "fixture": str(src), "stats": stats,
               "findings": [x for x in findings if x["level"] == "E"],
               "advisories": [x for x in findings if x["level"] == "A"]}

    md = render_md(findings, stats, src.name)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(md, encoding="utf-8")
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    elif not args.quiet:
        print(md)

    if payload["findings"] or (args.strict and payload["advisories"]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
