#!/usr/bin/env python3
"""check_img_lazy_policy.py — SIGNAL-AWARE image fold auditor (fixtures + site).

Wave 365 (mm4_ci_portfolio; PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md): the
overhaul re-authors Deep Dive / explainer pages whose heroes live inside
``<section class="hero">`` wrappers, sometimes NOT as the first <img> of the
document (header logos, nav chips and chapter-strip thumbs precede them). The
lane's six image-priority auditors all decide the fold by ORDINAL POSITION and
read no semantics whatsoever:

  * ``scripts/check_img_lazy_loading.py`` (W100) L1-L5: first ``--fold-imgs``
    (3) imgs = above fold; below-fold must declare ``loading="lazy"``.
  * ``scripts/check_img_loading_attrs.py`` (W113) L1-L5: attribute VALUE
    legality + reserved-box truth, same ordinal fold.
  * ``scripts/check_img_lazy_policy.py`` (W200, NOTE: basename collision by
    directive — that CLI is the SITE byte-debt gate, this tools/ CLI is the
    fixture-side SIGNAL gate; disjoint schemas, see below) E1/E2: eager
    below-fold byte budget.
  * ``scripts/check_img_lazy_cls.py`` (FT5 w345) L1/L2, ``scripts/
    img_lazy_loading_audit_cli.py`` (W438): lazy/async presence, ordinal fold.
  * ``tools/check_image_hints.py`` (W360) I1-I3/A1: hero = FIRST <img> in
    document order only.

The gap all six leave open, measured 2026-12-26:

  * F1 The real hero is the img with the hero SIGNAL, not img #1. A
    ``<section class="hero">`` at ordinal 2-3 passes W360 I1 (not first) and
    W100 L1 (inside the ordinal fold) — so ``loading="lazy"`` on it fires NO
    gate at all while it delays the LCP render, the exact class I1 exists for.
  * F2 Conversely an ordinal-1 ``<img class="logo">`` or gallery thumb is
    exempted by every incumbent as "the hero" and by W360 I3 EXPECTED to carry
    fetchpriority=high: the positional model protects the wrong element and
    demands the wrong hints from it.
  * F3 Two imgs carry a hero signal on one page: both are treated as the fold
    exemption / both may declare eager+high; the browser has ONE LCP candidate
    and the double "hero" is a silent authoring bug none of the six sees.
  * F4 Priority-signal conflicts ON the hero element (``loading="eager"`` +
    ``fetchpriority="low"``, or ``decoding="sync"``): W113 L1/L2 only check
    each value's LEGALITY in isolation; a legal-but-contradictory hero stack
    (eager + low) passes every incumbent.
  * F5 A JS lazy-loader class (``lazyload``/``lazyloading``/``js-lazy`` —
    lazysizes/lozad/vanilla-lazy) combined with native ``loading="eager"``:
    two frameworks, opposite decisions; nobody cross-reads class vs loading.

Every law above is SIGNAL-based: it cannot be expressed in an ordinal model,
so no incumbent can adopt it without becoming this tool.

NOT OWNED here (stays with incumbents, never double-fired):
  below-fold LAZY PRESENCE (W100 L1 / W113 L3 / W345 L1 / W438) · attribute
  value legality (W113 L1/L2) · box reservation + header truth (W113 L4/L5,
  W345 L2, W100 L5) · eager BYTE debt (W200 E1/E2) · first-img I1-I3 +
  lazy∧fetchpriority=high (W360) · srcset descriptors (W104) · alt coverage +
  SFW token gate (W98/W99; this CLI never reads alt/src strings — no rc 3).

Input:
  --fixture PATH   an HTML file (repeatable, checked in argument order)
  --root DIR       directory globbed recursively for *.html/*.htm (repeatable)
At least one required; zero fixtures -> rc 2.

Laws (findings; each bumps exit code to 1)
------------------------------------------
  F1 hero_signal_lazy        hero-signalled img declares loading="lazy"
                             (own class/id or ancestor within --depth).
  F2 fold_signal_conflict    the ORDINAL hero (img #1) carries a BELOW-fold
                             signal (logo/thumb/gallery/...) AND no
                             hero-signalled img exists in the fold zone: the
                             positional model exempts/protects the wrong
                             element. Also fires inverse: a hero-signalled
                             img at ordinal >= fold+2 (outside every
                             incumbent's fold) — lazy or not, the fold model
                             disagrees with the author.
  F3 duplicate_hero_signal   >=2 imgs on one page resolve to hero (only one
                             element can be the LCP).
  F4 hero_priority_conflict  hero img: loading=eager + fetchpriority=low|auto,
                             or decoding=sync (legal values, contradictory
                             stack on the single most time-critical element).
  F5 lazy_framework_eager    JS lazy-loader class token + loading="eager".

Advisories (rc-neutral unless --strict-advisories)
--------------------------------------------------
  A1 hero_missing_fetchpriority  hero-signalled img (NOT necessarily ordinal
                             1; W360 I3 only watches img #1) without
                             fetchpriority="high".
  A2 no_signal_ordinal_fallback  page has imgs but zero hero signals: fold is
                             ordinal-only; add class="hero"/data attributes
                             so the overhaul's regenerated pages stay gated.
  A3 hero_signal_ancestor_only   hero resolved solely via ancestor (the img
                             itself carries no marker): survives CSS renames,
                             census only.

Exit codes: 0 clean | 1 findings (advisories too with --strict-advisories) |
2 InputLaw (--fixture not a file / wrong extension, --root not a dir, zero
fixtures selected). Deterministic: fixtures in argument order, globbed roots
sorted, tags in document order, sorted-key JSON, no clock; byte-identical
across reruns.

Fold parity constants: --fold-imgs default 3 == W100/W113/W200 convention;
scope exclusions mirror W100 (noscript/template/dialog subtrees, hidden /
aria-hidden="true", data:/blob: src, placeholder-only src-less lazy tags):
excluded imgs are counted in the census, never in any law.

Sources: MDN <img loading> (eager is the default; lazy defers off-screen
fetches) + fetchpriority (https://developer.mozilla.org/en-US/docs/Web/HTML/
Reference/Elements/img); Chrome modern-web-guidance "never lazy-load the LCP
image" (https://developer.chrome.com/docs/modern-web-guidance/guides/
performance/optimize-image-priority); web.dev fetch-priority
(https://web.dev/articles/fetch-priority); Lighthouse lcp-lazy-loaded audit.
All already cited in the incumbents W100/W113/W200/W360 verified 2026-12-24..
26; this wave added 1 web_search (logged in the wave report).

Report schema id: l3-portfolio/img-lazy-signal/v1
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

SCHEMA = "l3-portfolio/img-lazy-signal/v1"
FOLD_PARITY = 3          # == W100/W113/W200 --fold-imgs default
DEFAULT_DEPTH = 3        # ancestor hops a hero wrapper signal travels

# token sets matched on class/id tokens split by [-_ /space], ASCII lower
HERO_TOKENS: Set[str] = {
    "hero", "banner", "masthead", "jumbotron", "lcp",
    "above", "fold", "first", "screen", "feature", "featured",
    "showcase", "cover", "splash", "intro",
}
BELOW_TOKENS: Set[str] = {
    "logo", "brand", "thumb", "thumbnail", "gallery", "carousel", "avatar",
    "icon", "favicon", "footer", "nav", "navbar", "menu", "masonry",
    "grid", "lightbox", "mini", "chip", "badge", "sidebar", "aside",
    "related", "outbrain", "comments",
}
LAZY_CLASS_TOKENS: Set[str] = {"lazyload", "lazyloading", "lazyloaded",
                               "lozad", "lazy"}
HERO_DATA_ATTRS = ("data-hero", "data-lcp", "data-fold=above")
VOID_ELEMENTS = {"img", "br", "hr", "input", "meta", "link", "source",
                 "track", "wbr", "area", "base", "col", "embed", "param"}
NOLOAD_PARENTS = {"noscript", "template", "dialog"}
FINDING_KINDS = ["hero_signal_lazy", "fold_signal_conflict",
                 "duplicate_hero_signal", "hero_priority_conflict",
                 "lazy_framework_eager"]
ADVISORY_KINDS = ["hero_missing_fetchpriority", "no_signal_ordinal_fallback",
                  "hero_signal_ancestor_only"]


class InputLaw(Exception):
    """Bad CLI input: fixture missing/wrong extension, root not a dir."""


def _tokens(value: Optional[str]) -> List[str]:
    if not value:
        return []
    return [t for t in re.split(r"[-_/\s]+", value.strip().lower()) if t]


def _sig(value: Optional[str], data: Dict[str, Optional[str]]) -> str:
    """'hero' | 'below' | '' for one class/id + data-attr surface."""
    toks = set(_tokens(value))
    if any(k in toks for k in HERO_TOKENS):
        return "hero"
    if "data-hero" in data or "data-lcp" in data:
        return "hero"
    if data.get("data-fold") and data["data-fold"].strip().lower() == "above":
        return "hero"
    if any(k in toks for k in BELOW_TOKENS):
        return "below"
    return ""


class _Collector(HTMLParser):
    """img collector with ancestor signal stack + W100 scope exclusions."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: List[Tuple[str, str]] = []   # (tag, own signal)
        self.imgs: List[dict] = []               # document order

    def handle_starttag(self, tag: str, attrs) -> None:
        d: Dict[str, Optional[str]] = {}
        for name, value in attrs:
            d[name] = value
        if tag in NOLOAD_PARENTS and tag not in VOID_ELEMENTS:
            self.stack.append((tag, ""))
            return
        sig = _sig(d.get("class"), d) or _sig(d.get("id"), {})
        if tag == "img":
            self.imgs.append(self._record(d, sig))
            return
        if tag not in VOID_ELEMENTS:
            self.stack.append((tag, sig))

    def handle_startendtag(self, tag: str, attrs) -> None:
        if tag == "img":
            d: Dict[str, Optional[str]] = {}
            for name, value in attrs:
                d[name] = value
            self.imgs.append(self._record(d, _sig(d.get("class"), d)
                                          or _sig(d.get("id"), {})))

    def handle_endtag(self, tag: str) -> None:
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                return

    def _ancestor_signal(self, depth: int) -> Tuple[str, int]:
        hops = 0
        for _tag, sig in reversed(self.stack):
            hops += 1
            if hops > depth:
                break
            if sig:
                return sig, hops
        return "", 0

    def _record(self, d: Dict[str, Optional[str]], own_sig: str) -> dict:
        in_noload = any(t in NOLOAD_PARENTS for t, _s in self.stack)
        hidden = "hidden" in d or (
            (d.get("aria-hidden") or "").strip().lower() == "true")
        src = (d.get("src") or "").strip().lower()
        no_src_placeholder = not src and any(
            d.get(k) for k in ("data-src", "data-srcset", "data-original"))
        excluded = in_noload or hidden or src.startswith(("data:", "blob:")) \
            or no_src_placeholder
        a_sig, a_hops = self._ancestor_signal(DEFAULT_DEPTH)
        sig = own_sig or a_sig
        return {
            "line": self.getpos()[0],
            "attrs": d,
            "raw": self.get_starttag_text() or "",
            "sig": sig,
            "ancestor_only": bool(sig and not own_sig),
            "anc_hops": a_hops,
            "excluded": excluded,
        }


def lint_html(text: str, fixture: str, fold_imgs: int) -> Tuple[List[dict], List[dict], dict]:
    """Return (findings, advisories, census) for one HTML document."""
    col = _Collector()
    col.feed(text)
    col.close()

    findings: List[dict] = []
    advisories: List[dict] = []
    live = [r for r in col.imgs if not r["excluded"]]

    def add(kind: str, line: int, raw: str, detail: str,
            sink: List[dict]) -> None:
        sink.append({
            "kind": kind, "fixture": fixture, "line": line,
            "tag": raw if len(raw) <= 120 else raw[:117] + "...",
            "detail": detail,
        })

    def attr(r: dict, name: str) -> str:
        return (r["attrs"].get(name) or "").strip().lower()

    heroes: List[Tuple[int, dict]] = []
    for i, r in enumerate(live):
        if r["sig"] == "hero":
            heroes.append((i, r))
    heroes_at = {i for i, _ in heroes}

    for i, r in enumerate(live):
        d = r["attrs"]
        loading = attr(r, "loading")
        fp = attr(r, "fetchpriority")
        dec = attr(r, "decoding")
        cl_toks = set(_tokens(d.get("class"))) | set(_tokens(d.get("id")))
        hero = i in heroes_at

        # F5: JS lazy framework + native eager (any img)
        if cl_toks & LAZY_CLASS_TOKENS and loading == "eager":
            add("lazy_framework_eager", r["line"], r["raw"],
                f'class/id carries a JS lazy-loader token '
                f'({", ".join(sorted(cl_toks & LAZY_CLASS_TOKENS))}) while '
                f'loading="eager" forces the native fetch: the two frameworks '
                f'disagree, whichever runs first wins unpredictably', findings)

        if not hero:
            continue

        # F1: the semantic hero is lazy — LCP delayed no matter the ordinal
        if loading == "lazy":
            add("hero_signal_lazy", r["line"], r["raw"],
                f'hero-signalled img (ordinal {i + 1}, '
                f'{"ancestor" if r["ancestor_only"] else "own"} marker) '
                f'declares loading="lazy": the LCP element must load eagerly '
                f'(Chrome modern-web-guidance, Lighthouse lcp-lazy-loaded)',
                findings)
        # F4: contradictory priority stack on the hero
        if loading == "eager" and fp in ("low", "auto"):
            add("hero_priority_conflict", r["line"], r["raw"],
                f'hero loading="eager" with fetchpriority="{fp}": the most '
                f'time-critical request is demoted; eager+high is the '
                f'intended stack (web.dev fetch-priority)', findings)
        if dec == "sync":
            add("hero_priority_conflict", r["line"], r["raw"],
                f'hero declares decoding="sync": decode blocks the main '
                f'thread between fetch and paint of the LCP element', findings)
        # A1: hero without the high hint (ordinal-blind twin of W360 I3)
        if fp != "high" and loading != "lazy":
            add("hero_missing_fetchpriority", r["line"], r["raw"],
                f'hero-signalled img (ordinal {i + 1}) without '
                f'fetchpriority="high": browsers default images to Low, the '
                f'LCP starts late (advisory; ordinal-first case stays W360 I3)',
                advisories)
        if r["ancestor_only"]:
            add("hero_signal_ancestor_only", r["line"], r["raw"],
                f'hero resolved only via ancestor element '
                f'({r["anc_hops"]} hop(s) up): survives section renames poorly, '
                f'mark the img itself (census)', advisories)

    # F3: two heroes
    if len(heroes) > 1:
        shown = ", ".join(f"line {r['line']}" for _, r in heroes)
        add("duplicate_hero_signal", heroes[-1][1]["line"], heroes[-1][1]["raw"],
            f"{len(heroes)} imgs carry a hero signal ({shown}): the browser has "
            f"ONE LCP element; the second hero steals its bandwidth/priority",
            findings)

    # F2: ordinal-vs-signal disagreement, both directions
    if live:
        first = live[0]
        first_sig = first["sig"]
        heroes_in_fold = [i for i, _ in heroes if i < fold_imgs]
        if first_sig == "below" and not heroes_in_fold:
            hit = ((set(_tokens(first["attrs"].get("class")))
                    | set(_tokens(first["attrs"].get("id"))))
                   & BELOW_TOKENS)
            src = (", ".join(sorted(hit)) if hit
                   else f"ancestor marker {first['anc_hops']} hop(s) up")
            add("fold_signal_conflict", first["line"], first["raw"],
                f'ordinal-1 img carries a BELOW-fold signal ({src}): every '
                f'incumbent exempts img #1 as the hero and expects '
                f'fetchpriority=high on it while no hero-signalled img exists '
                f'in the fold zone — the fold model protects the wrong element',
                findings)
        deep_heroes = [(i, r) for i, r in heroes if i >= fold_imgs + 1]
        if deep_heroes and heroes_in_fold:
            i, r = deep_heroes[0]
            add("fold_signal_conflict", r["line"], r["raw"],
                f'hero-signalled img at ordinal {i + 1} sits past the '
                f'{fold_imgs}-img fold while a hero also exists inside it: '
                f'W100/W113/W200 will demand lazy from it (below the fold) '
                f'while the signal says load now — resolve the layout or the '
                f'markers', findings)
    if live and not heroes:
        add("no_signal_ordinal_fallback", live[0]["line"], live[0]["raw"],
            f"{len(live)} imgs, zero hero/below signals on the page: the fold "
            f"is purely ordinal (first {fold_imgs}); a regenerated Deep Dive "
            f"page should mark its hero explicitly (census)", advisories)

    census = {
        "imgs": len(col.imgs),
        "live": len(live),
        "excluded": len(col.imgs) - len(live),
        "heroes": len(heroes),
    }
    return findings, advisories, census


def check_fixture(path: Path, root: Path, fold_imgs: int
                  ) -> Tuple[List[dict], List[dict], dict]:
    """Return (findings, advisories, census) for one HTML fixture."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:  # unreadable fixture is an input law
        raise InputLaw(f"fixture unreadable: {path}: {exc}") from exc
    try:
        fixture = str(path.relative_to(root))
    except ValueError:
        fixture = path.name
    return lint_html(text, fixture, fold_imgs)


def collect_fixtures(args: argparse.Namespace) -> Tuple[List[Path], Path]:
    fixtures: List[Path] = []
    for f in args.fixture:
        p = Path(f)
        if not p.is_file():
            raise InputLaw(f"--fixture is not a file: {f}")
        if p.suffix.lower() not in (".html", ".htm"):
            raise InputLaw(f"--fixture has unknown extension: {f}")
        fixtures.append(p)
    bases = [Path(r).resolve() for r in args.root] or [Path.cwd()]
    for r in args.root:
        d = Path(r)
        if not d.is_dir():
            raise InputLaw(f"--root is not a directory: {r}")
        fixtures.extend(sorted(p for p in d.rglob("*.html") if p.is_file()))
        fixtures.extend(sorted(p for p in d.rglob("*.htm") if p.is_file()))
    if not fixtures:
        raise InputLaw("zero fixtures selected (pass --fixture or --root)")
    root = bases[0] if bases else Path.cwd()
    seen: Set[str] = set()
    out: List[Path] = []
    for p in fixtures:
        key = str(p.resolve())
        if key not in seen:
            seen.add(key)
            out.append(p)
    return out, root


def render_md(report: dict) -> str:
    lines = [
        "# Image lazy-load fold-policy check (signal-aware)",
        "",
        f'Schema: `{SCHEMA}` (wave 365; semantic hero/below signals vs the '
        "incumbents' ordinal fold. Presence laws stay W100 L1 / W113 L3 / W345 "
        "L1 / W438; value legality W113; byte debt W200; first-img hints W360).",
        "",
        f"- fixtures parsed: **{report['census']['fixtures']}**",
        f"- imgs total: **{report['census']['imgs']}** | in scope: "
        f"**{report['census']['live']}** | excluded (W100 parity): "
        f"**{report['census']['excluded']}**",
        f"- hero-signalled imgs: **{report['census']['heroes']}**",
        f"- findings: **{report['findings_total']}** | advisories: "
        f"**{report['advisories_total']}**",
        f"- verdict: **{'FINDINGS' if report['findings_total'] else ('ADVISORIES' if report['advisories_total'] else 'CLEAN')}**",
        "",
    ]
    if report["findings_total"]:
        lines += ["## Findings", "", "| fixture | line | kind | detail |",
                  "|---|---|---|---|"]
        for f in report["findings"]:
            lines.append(f"| {f['fixture']} | {f['line']} | `{f['kind']}` | {f['detail']} |")
        lines.append("")
    if report["advisories"]:
        lines += ["## Advisories (rc-neutral unless --strict-advisories)", ""]
        for a in report["advisories"]:
            lines.append(f"- {a['fixture']}:{a['line']} {a['kind']} — {a['detail']}")
        lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="check_img_lazy_policy.py",
        description="Signal-aware image fold audit: hero-signal lazy-load, "
                    "ordinal-vs-signal fold conflict, duplicate heroes, "
                    "contradictory hero priority stacks, JS-native lazy "
                    "framework clashes. Fold presence/value/bytes stay with "
                    "W100/W113/W200/W345/W438/W360.")
    ap.add_argument("--fixture", action="append", default=[], metavar="PATH",
                    help="HTML fixture (repeatable, argument order)")
    ap.add_argument("--root", action="append", default=[], metavar="DIR",
                    help="glob **/*.html recursively (repeatable, sorted)")
    ap.add_argument("--fold-imgs", type=int, default=FOLD_PARITY, metavar="N",
                    help="ordinal fold size, W100/W113 parity (default 3)")
    ap.add_argument("--json-out", metavar="PATH", help="write full JSON report")
    ap.add_argument("--md-out", metavar="PATH", help="write Markdown here instead of stdout")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories also move rc to 1")
    return ap


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if args.fold_imgs < 1:
        print("input-law: --fold-imgs must be >= 1", file=sys.stderr)
        return 2
    try:
        fixtures, root = collect_fixtures(args)
    except InputLaw as exc:
        print(f"input-law: {exc}", file=sys.stderr)
        return 2

    all_find: List[dict] = []
    all_adv: List[dict] = []
    cen = {"imgs": 0, "live": 0, "excluded": 0, "heroes": 0}
    for p in fixtures:
        findings, advisories, c = check_fixture(p, root, args.fold_imgs)
        all_find.extend(findings)
        all_adv.extend(advisories)
        for k in cen:
            cen[k] += c[k]

    report = {
        "schema": SCHEMA,
        "wave": 365,
        "fold_imgs": args.fold_imgs,
        "census": {"fixtures": len(fixtures), **cen},
        "findings_total": len(all_find),
        "advisories_total": len(all_adv),
        "finding_kinds": {k: sum(1 for f in all_find if f["kind"] == k)
                          for k in FINDING_KINDS},
        "advisory_kinds": {k: sum(1 for f in all_adv if f["kind"] == k)
                           for k in ADVISORY_KINDS},
        "findings": all_find,
        "advisories": all_adv,
    }
    md = render_md(report)
    if args.md_out:
        Path(args.md_out).write_text(md + "\n", encoding="utf-8")
    else:
        print(md)
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    if all_find:
        return 1
    if all_adv and args.strict_advisories:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
