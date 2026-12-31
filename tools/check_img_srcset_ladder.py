#!/usr/bin/env python3
"""Wave 220 (mm2, 2026-12-26) — portfolio image srcset WIDTH-LADDER checker CLI.

Read-only, pure-stdlib. Walks HTML under ``--root`` (repeatable, plus
``--file``), parses every ``<img>`` / ``<source>`` start tag, treats the
ascending ``NNw`` descriptors of one srcset as a LADDER of rungs, and
audits the GEOMETRY of that ladder plus the sizes pairing the mission
names: breakpoint gaps, duplicate/absent rungs, a bottom rung too wide
for small slots, and the missing ``sizes`` attribute.

Pre-flight census (why this file is not a second implementation):
  - tools/srcset_width_auditor.py (W63)  — ascending/duplicate ORDER,
    w-requires-sizes presence, intrinsic-aspect, bare-URL descriptors.
    Judges monotonicity only; never measures the SIZE of a step.
  - tools/check_srcset.py (W355) — ascending, sizes GRAMMAR,
    srcset_without_sizes. Again order + syntax, no gap ratio.
  - scripts/check_srcset_width_audit.py (W104) — X2 descriptor
    validity/mixing, X3 widths_not_ascending, X4 srcset_without_sizes,
    X5 sizes grammar. Intra-attribute syntax axis.
  - scripts/check_img_srcset_descriptor_cli.py (W211) — sizes<->srcset
    PAIRING: unreachable conditions, missing default, top-rung below
    sizes demand. One boolean ceiling check; no inter-rung geometry.
  - scripts/image_srcset_coverage_cli.py (W117) — presence coverage.
  - scripts/responsive_srcset_sizes_cli.py (W197) — sizes declared vs
    rendered-slot demand.
Nobody on any sibling owns: the RATIO between consecutive rungs (what a
browser must overfetch when no rung fits), a ladder whose first rung is
above typical small demands, per-(viewport, dpr) worst-case overfetch
computed by first-match-wins evaluation of the parsed sizes list, or
duplicate widths as a ZERO-gap rung (W63 lumps them into
non-ascending; here they split out so a fixer sees WHICH rung to drop).

Laws (schema ``l3-portfolio/img-srcset-ladder/v1``), findings:
  L1 srcset_without_sizes      srcset carries >=1 w descriptor and no
                               sizes attribute. WHATWG img/sizes + MDN:
                               "When the srcset attribute has any image
                               candidate string with a width descriptor,
                               the sizes attribute must also be
                               specified"; without it the UA assumes
                               100vw and mis-picks on narrow slots.
                               (The mission names this law explicitly;
                               W63/W355/W104 each own a copy — this CLI
                               reports it as part of the ladder
                               completeness set, so a single report
                               answers both mission asks.)
  L2 step_gap_excessive        ratio of consecutive ASCENDING rungs
                               (next / prev) exceeds --max-step-ratio
                               (default 2.0). The image-picking
                               algorithm walks candidates and the UA
                               practically takes the SMALLEST rung
                               >= required px (cloudfour.com/thinks/
                               responsive-images-101-part-4): a gap of
                               >2x means some viewport/dpr pair between
                               the rungs downloads >2x the pixels it
                               needs, or upscalates on the other side.
  L3 bottom_rung_too_wide      smallest rung exceeds --max-bottom-w
                               (default 640): the ladder has no step a
                               320-640 px slot at dpr 1 can use without
                               downscaling >=2x the delivered bytes.
  L4 duplicate_rung            the same width descriptor appears twice
                               in one srcset (a zero-gap rung: the
                               picker cannot choose between them).

Advisories (rc-neutral unless --strict):
  A1 single_rung_srcset        exactly one w candidate — a "ladder" of
                               one rung always resolves to it; the
                               srcset is decoration.
  A2 unparsable_width          a w descriptor whose number is missing,
                               <= 0, or fractional — excluded from
                               ladder math and CENSUSED, never guessed.
  A3 sizes_unmodelable         sizes parses but contains units/queries
                               this model refuses to evaluate (calc(),
                               unknown unit, ...): the overfetch table
                               skips the tag rather than inventing a
                               demand.

Census/report per tag: rungs, max_gap_ratio, worst (viewport, dpr,
required px, picked rung, overfetch ratio) from the sampling model:
for each --viewports x --dprs pair, first-match-wins picks the src-size
item whose (min-width/max-width) conjunction holds, demand = length x
dpr (px fixed; vw = viewport x wv/100), the pick = smallest rung >=
demand else the top rung, overfetch = pick / demand when pick > demand.

Exit codes: 0 clean (no L1-L4, no strict-advisory), 1 findings, 2 input
law (missing root / no HTML / unreadable / bad knob). Deterministic:
files sorted, tags in source order, JSON keys fixed, no mtime paths.
Never writes except --json-out/--md-out; never fetches; never edits
site HTML. Banned-tree gate refuses roots under ZWork / Probate /
koopa backup mounts.

Usage:
  check_img_srcset_ladder.py --root site [--file x.html] [--json-out r.json]
      [--md-out r.md] [--max-step-ratio 2.0] [--max-bottom-w 640]
      [--viewports 375,768,1024,1440] [--dprs 1,2] [--strict] [--quiet]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple, TypedDict

SCHEMA = "l3-portfolio/img-srcset-ladder/v1"
VERSION = "1.0.0"


class Pred(TypedDict):
    kind: str
    px: float


Item = Tuple[Optional[List[Pred]], Optional[Tuple[float, str]], str]

LAWS = ("L1_srcset_without_sizes", "L2_step_gap_excessive",
        "L3_bottom_rung_too_wide", "L4_duplicate_rung")
ADVISORIES = ("A1_single_rung_srcset", "A2_unparsable_width",
              "A3_sizes_unmodelable")

# /home/jonathon/ZWork is the historical record; Probate and the koopa
# backup mount are owner-only. A walk rooted anywhere inside them is a
# hard error, not a skip.
BANNED_ROOTS = ("/home/jonathon/ZWork", "/home/jonathon/Probate",
                "/mnt/backup")

MEDIA_QUERY_RE = re.compile(
    r"^\(\s*(min-width|max-width|width)\s*:\s*([0-9]*\.?[0-9]+)(px|em|rem)\s*\)$",
    re.I)
LEN_RE = re.compile(r"^([0-9]*\.?[0-9]+)(px|vw|em|rem|%)$", re.I)

VIEWPORTS: List[int] = [375, 768, 1024, 1440]
DPRS: List[float] = [1.0, 2.0]


class _Tagger(HTMLParser):
    """Collect img/source start tags with source position + raw attrs."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.tags: List[Tuple[int, Dict[str, Optional[str]]]] = []

    def handle_starttag(self, tag, attrs):  # noqa: ANN001
        if tag in ("img", "source"):
            self.tags.append((self.getpos()[0], dict(attrs)))


def parse_srcset_widths(value: str) -> Tuple[List[int], List[str], int]:
    """(rung widths in source order, unparsable descriptors, x_count).

    A candidate string is ``url [desc]``; descriptors ending in ``w``
    feed the ladder, ``x`` ones are counted, anything else is a bare
    url or an unparsable width and lands in the returned problem list.
    """
    widths: List[int] = []
    bad: List[str] = []
    x_count = 0
    for entry in value.split(","):
        entry = entry.strip()
        if not entry:
            continue
        parts = entry.split()
        desc = parts[-1] if len(parts) > 1 else ""
        if desc.endswith("w"):
            num = desc[:-1]
            if re.fullmatch(r"[0-9]+", num) and int(num) > 0:
                widths.append(int(num))
            else:
                bad.append(desc)
        elif desc.endswith("x"):
            x_count += 1
        else:
            bad.append(desc or "<bare-url>")
    return widths, bad, x_count


def first_srcset_url(value: str) -> str:
    """URL of the first candidate in a srcset, for labelling rows.

    A ``<source>`` element carries no ``src`` attribute, so without this a
    finding would name the media condition as if it were the image file.
    """
    for entry in value.split(","):
        parts = entry.split()
        if parts:
            return parts[0]
    return ""


def split_sizes(value: str) -> List[str]:
    """Split a source-size list on commas outside parentheses."""
    items: List[str] = []
    depth = 0
    cur: List[str] = []
    for ch in value:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            items.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    items.append("".join(cur).strip())
    return [i for i in items if i]


def parse_item(item: str) -> Tuple[Optional[str], Optional[str]]:
    """(media-condition text or None, src-size token or None).

    The source-size list item grammar puts the length last; everything
    before it is the condition. A space split is safe because a length
    token never contains whitespace, while a query does
    (``(max-width: 600px)``) — that is why the condition is returned as
    TEXT and re-parsed with a findall below rather than tokenised.
    """
    toks = item.split()
    if not toks:
        return None, None
    last = toks[-1]
    if LEN_RE.match(last):
        conds = " ".join(toks[:-1]).strip()
        return (conds if conds else None), last
    return None, None  # no trailing length -> unmodelable


def model_items(sizes: str) -> Optional[List[Item]]:
    """[(pred or None for default, len-spec, raw)] or None when unmodelable.

    len-spec: (value, unit) for px/vw/em/rem/%; pred: list of
    {kind, px} conjunctions. calc(), unit-less or unknown everything ->
    None (caller records A3, never guesses a demand).
    """
    out: List[Item] = []
    items = split_sizes(sizes)
    if not items:
        return None
    for item in items:
        conds, length = parse_item(item)
        if length is None:
            return None
        preds: List[Pred] = []
        if conds is not None:
            queries = MEDIA_QUERY_RE.findall(conds)
            stripped = MEDIA_QUERY_RE.sub("", conds)
            stripped = re.sub(r"\band\b|and", "", stripped, flags=re.I).strip()
            if queries and stripped:
                return None  # unrecognised query syntax: never guessed
            for kind, num, unit in queries:
                kind = kind.lower()
                px = float(num) * 16.0 if unit.lower() in ("em", "rem") \
                    else float(num)
                preds.append({"kind": kind, "px": px})
        lm = LEN_RE.match(length)
        if not lm:
            return None  # calc(...) lands here: never evaluated
        out.append((preds if conds is not None else None,
                    (float(lm.group(1)), lm.group(2).lower()), length))
    if out and out[-1][0] is not None:
        # last item still a condition: spec falls back to 100vw — model
        # that explicitly so the demand is real, not invented.
        out.append((None, (100.0, "vw"), "100vw (implicit)"))
    return out


def _matches(preds: Sequence[Pred], vw: float) -> bool:
    for p in preds:
        if p["kind"] == "min-width" and vw < p["px"]:
            return False
        if p["kind"] == "max-width" and vw > p["px"]:
            return False
        if p["kind"] == "width" and abs(vw - p["px"]) > 0.0001:
            return False
    return True


def demand_px(model: Sequence[Item],
              viewport: float, dpr: float) -> Optional[float]:
    """First-match-wins src-size -> device pixels, or None if unmodelable."""
    for preds, length, _raw in model:
        if preds is not None and not _matches(preds, viewport):
            continue
        if length is None:
            return None
        val, unit = length
        if unit == "px":
            css = val
        elif unit in ("vw", "%"):
            css = viewport * val / 100.0
        elif unit in ("em", "rem"):
            css = val * 16.0
        else:
            return None
        return css * dpr
    return None


def pick_rung(rungs: Sequence[int], need: float) -> int:
    """Smallest rung >= need, else the top rung (browser behaviour)."""
    for w in sorted(rungs):
        if w >= need:
            return w
    return max(rungs)


def audit_html(text: str, name: str, *, max_step_ratio: float,
               max_bottom_w: int) -> Dict[str, object]:
    tagger = _Tagger()
    tagger.feed(text)
    tagger.close()

    findings: List[Dict[str, object]] = []
    advisories: List[Dict[str, object]] = []
    evals: List[Dict[str, object]] = []
    srcset_images = 0
    w_srcsets = 0

    def add(dst: List[Dict[str, object]], line: int, tag: str, law: str,
            detail: str, **extra: object) -> None:
        row: Dict[str, object] = {"file": name, "line": line, "tag": tag,
                                  "law": law, "detail": detail}
        row.update(extra)
        dst.append(row)

    for (line, attrs) in tagger.tags:
        srcset = attrs.get("srcset")
        if srcset is None or not srcset.strip():
            continue
        srcset_images += 1
        tag = "w"
        widths, bad, _x = parse_srcset_widths(srcset)
        if bad:
            add(advisories, line, tag, "A2_unparsable_width",
                "descriptor(s) %s excluded from ladder math"
                % ", ".join(sorted(bad)))
        if not widths:
            continue  # x-only or wholly unparsable: no width ladder exists
        w_srcsets += 1
        sizes = attrs.get("sizes")
        src = attrs.get("src") or ""
        if not src:
            # <source>: name the image it serves, keep the condition visible.
            src = first_srcset_url(srcset)
            media = attrs.get("media")
            if media:
                src = "%s [%s]" % (src, media.strip())
        src = src[:60]

        if sizes is None or not sizes.strip():
            add(findings, line, tag, "L1_srcset_without_sizes",
                "srcset with w descriptors and no sizes attribute "
                "(UA assumes 100vw)", src=src)

        seen: Dict[int, int] = {}
        for w in widths:
            seen[w] = seen.get(w, 0) + 1
        dupes = sorted(w for w, n in seen.items() if n > 1)
        if dupes:
            add(findings, line, tag, "L4_duplicate_rung",
                "width descriptor(s) %s repeated — a zero-gap rung the "
                "picker cannot choose between"
                % ", ".join(str(d) for d in dupes), src=src)
        rungs = sorted(seen)

        if len(rungs) == 1:
            add(advisories, line, tag, "A1_single_rung_srcset",
                "only rung is %dw — srcset always resolves to it" % rungs[0],
                src=src)
        else:
            gaps = [(a, b, b / a) for a, b in zip(rungs, rungs[1:])]
            for a, b, r in gaps:
                if r > max_step_ratio + 1e-9:
                    add(findings, line, tag, "L2_step_gap_excessive",
                        "%dw -> %dw is a %.2fx step (> %.2fx cap): viewports "
                        "needing %d..%dpx overshoot or upscale"
                        % (a, b, r, max_step_ratio, a + 1, b - 1), src=src)
            if rungs[0] > max_bottom_w:
                add(findings, line, tag, "L3_bottom_rung_too_wide",
                    "smallest rung %dw exceeds %dw: no step for small "
                    "slots at dpr 1" % (rungs[0], max_bottom_w), src=src)

        # overfetch sampling
        model: Optional[List[Item]] = None
        unmodelable = False
        if sizes and sizes.strip():
            model = model_items(sizes)
            if model is None:
                unmodelable = True
                add(advisories, line, tag, "A3_sizes_unmodelable",
                    "sizes '%s' uses constructs this model refuses to "
                    "guess; overfetch table skips this tag" % sizes[:40],
                    src=src)
        worst: Optional[Dict[str, object]] = None
        worst_raw = 0.0
        if model is not None:
            for vw in VIEWPORTS:
                for dpr in DPRS:
                    need = demand_px(model, float(vw), float(dpr))
                    if need is None or need <= 0:
                        continue
                    p = pick_rung(rungs, need)
                    if p > need:
                        ratio = p / need
                        # compare RAW ratios: the stored value is rounded,
                        # and 1.5625 > 1.562 made a tie replace its own
                        # earlier winner. First-wins in scan order.
                        if ratio > worst_raw + 1e-12:
                            worst_raw = ratio
                            worst = {"viewport_px": vw, "dpr": dpr,
                                     "required_px": round(need, 1),
                                     "picked_rung_w": p,
                                     "overfetch_ratio": round(ratio, 3)}
        max_gap = max((b / a for a, b in zip(rungs, rungs[1:])), default=1.0)
        evals.append({"line": line, "src": src, "rungs": rungs,
                      "max_gap_ratio": round(max_gap, 3),
                      "sizes": sizes, "unmodelable": unmodelable,
                      "worst_overfetch": worst})

    law_counts = {k: sum(1 for f in findings if f["law"] == k) for k in LAWS}
    adv_counts = {k: sum(1 for a in advisories if a["law"] == k)
                  for k in ADVISORIES}
    return {"file": name, "srcset_images": srcset_images,
            "width_srcsets": w_srcsets, "findings": findings,
            "advisories": advisories, "ladder_evals": evals,
            "laws": law_counts, "advisory_counts": adv_counts}


def _md(rep: Dict[str, object], depth: int = 0) -> str:
    lines = ["#" * (depth + 2) + " %s" % rep["file"]]
    lines.append("- srcset images: %s (width ladders: %s)"
                 % (rep["srcset_images"], rep["width_srcsets"]))
    for law, n in rep["laws"].items():  # type: ignore[union-attr]
        if n:
            lines.append("- %s: %d" % (law, n))
    for f in rep["findings"]:  # type: ignore[union-attr]
        lines.append("  - **%s** %s:%s `%s` — %s"
                     % (f["law"], f["file"], f["line"], f["src"], f["detail"]))
    for a in rep["advisories"]:  # type: ignore[union-attr]
        lines.append("  - _%s_ %s:%s — %s"
                     % (a["law"], a["file"], a["line"], a["detail"]))
    return "\n".join(lines)


def _banned(path: Path) -> bool:
    try:
        rp = str(path.resolve())
    except OSError:
        rp = str(path)
    return any(rp == b or rp.startswith(b + "/") for b in BANNED_ROOTS)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="portfolio image srcset width-ladder checker (%s)" % SCHEMA)
    ap.add_argument("--file", action="append", type=Path, default=[],
                    help="an HTML file (repeatable)")
    ap.add_argument("--root", type=Path, default=None,
                    help="every *.html under this directory")
    ap.add_argument("--max-step-ratio", type=float, default=2.0,
                    help="largest tolerated consecutive rung ratio")
    ap.add_argument("--max-bottom-w", type=int, default=640,
                    help="largest tolerated smallest rung, px")
    ap.add_argument("--viewports", default="375,768,1024,1440")
    ap.add_argument("--dprs", default="1,2")
    ap.add_argument("--json-out", type=Path, default=None)
    ap.add_argument("--md-out", type=Path, default=None)
    ap.add_argument("--strict", action="store_true",
                    help="advisories also move the exit code")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    global VIEWPORTS, DPRS
    try:
        VIEWPORTS = [int(v) for v in args.viewports.split(",") if v.strip()]
        DPRS = [float(d) for d in args.dprs.split(",") if d.strip()]
    except ValueError as exc:
        print("bad sampling knob: %s" % exc, file=sys.stderr)
        return 2
    if not VIEWPORTS or not DPRS:
        print("viewports/dprs must be non-empty", file=sys.stderr)
        return 2
    if args.max_step_ratio <= 1.0:
        print("--max-step-ratio must exceed 1", file=sys.stderr)
        return 2

    files: List[Path] = list(args.file)
    if args.root is not None:
        if not args.root.is_dir():
            print("root is not a directory: %s" % args.root, file=sys.stderr)
            return 2
        if _banned(args.root):
            print("refusing banned root: %s" % args.root, file=sys.stderr)
            return 2
        files.extend(sorted(args.root.rglob("*.html")))
    files = [f for f in files if f.suffix.lower() in (".html", ".htm")]
    files = [f for f in files if not _banned(f)]
    if not files:
        print("no HTML files: pass --file or --root", file=sys.stderr)
        return 2

    reports: List[Dict[str, object]] = []
    for f in files:
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            print("unreadable: %s (%s)" % (f, exc), file=sys.stderr)
            return 2
        reports.append(audit_html(text, str(f),
                                  max_step_ratio=args.max_step_ratio,
                                  max_bottom_w=args.max_bottom_w))

    total_laws: Dict[str, int] = {}
    total_adv: Dict[str, int] = {}
    for r in reports:
        for k, v in r["laws"].items():  # type: ignore[union-attr]
            total_laws[k] = total_laws.get(k, 0) + v
        for k, v in r["advisory_counts"].items():  # type: ignore[union-attr]
            total_adv[k] = total_adv.get(k, 0) + v

    payload = {
        "schema": SCHEMA,
        "version": VERSION,
        "knobs": {"max_step_ratio": args.max_step_ratio,
                  "max_bottom_w": args.max_bottom_w,
                  "viewports": VIEWPORTS, "dprs": DPRS,
                  "strict": args.strict},
        "files_audited": len(reports),
        "srcset_images": sum(r["srcset_images"] for r in reports),  # type: ignore[union-attr]
        "width_srcsets": sum(r["width_srcsets"] for r in reports),  # type: ignore[union-attr]
        "law_counts": total_laws,
        "advisory_counts": total_adv,
        "reports": reports,
    }
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(payload, indent=1) + "\n",
                                 encoding="utf-8")
    if args.md_out:
        args.md_out.parent.mkdir(parents=True, exist_ok=True)
        bad = [r for r in reports if r["findings"] or r["advisories"]]  # type: ignore[union-attr]
        body = "\n\n".join(_md(r) for r in bad) if bad else (
            "No findings, no advisories: %d files audited, %d width ladders."
            % (payload["files_audited"], payload["width_srcsets"]))
        args.md_out.write_text(
            "## Img srcset width-ladder audit (%s)\n\n" % SCHEMA
            + body + "\n", encoding="utf-8")

    print(json.dumps(payload, indent=1, sort_keys=True))
    if not args.quiet:
        print("%s: %d files, %d srcset tags, %d width ladders; laws %s; adv %s"
              % (SCHEMA, payload["files_audited"], payload["srcset_images"],
                 payload["width_srcsets"],
                 {k: v for k, v in total_laws.items() if v},
                 {k: v for k, v in total_adv.items() if v}), file=sys.stderr)

    has_findings = any(v for v in total_laws.values())
    has_adv = any(v for v in total_adv.values())
    if has_findings or (args.strict and has_adv):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
