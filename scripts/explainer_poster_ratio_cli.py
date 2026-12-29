#!/usr/bin/env python3
"""explainer_poster_ratio_cli.py — poster-layout 16:9 + TEXT SAFE-ZONE gate (W520).

Wave 520 (mm4_ci_portfolio, PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md:
"30s visual explainers for ALL 6 case studies + flagship projects"; every
explainer ships a synthetic case-study poster whose manifest declares the
canvas AND the burned-in text layers — title bars, badges, captions).
Schema ``l3-portfolio/explainer-poster-ratio/v1``.

Pure stdlib, read-only, offline: no clock, no network, no image library,
byte-deterministic output (entries sorted by file+card, JSON sort_keys).

THE AXIS, and the incumbency census (docstrings read 2026-12-29)
---------------------------------------------------------------
Poster RATIOS are owned elsewhere; poster TEXT is owned by nobody:
  * check_poster_budgets.py (W324) and poster_aspect_parity_cli.py (W512,
    P1-P4/F1-F3) judge the poster IMAGE file ratio and fallbacks.
  * case_thumb_spec_cli.py (W518, K1) judges DECLARED card w/h pairs against
    a configurable ratio — but never looks INSIDE the layout: what is drawn,
    and where.
  * showcase_poster_envelope_cli.py (W352) owns multi-surface crop envelopes;
    video_poster_dims_cli.py (W405) / poster_ratio_src_cli.py (W490) own HTML
    <video> tag dims vs tkhd bytes.
  * W513/W514 own palette contrast of text COLORS, not text GEOMETRY.
  * grep 'safe zone' scripts/ tools/: the only hit is
    tools/check_webmanifest_consistency.py, and it means the maskable-ICON
    circle — nothing reads text_blocks/overlays/layers geometry in a poster
    manifest (grep 2026-12-29).
A 1280x720 poster whose title bar bleeds off the right edge, or whose two
captions overlap, passes every incumbent gate and ships unreadable. This CLI
owns the layout: canvas parity + title-safe containment + element overlap.

THE NUMBERS (live-verified 2026-12-29, cited per the fleet search mandate)
--------------------------------------------------------------------------
EBU R 95 (https://tech.ebu.ch/publications/r095 ,
https://tech.ebu.ch/docs/r/r095.pdf) and SMPTE ST 2046-1 define, for 16:9 HD
production, ACTION safe at 93% and GRAPHICS/TITLE safe at 90% of frame
width and height, centered (older 4:3 practice was 90%/80%,
https://postproduction.studio/en/tools/safe-areas ,
https://digitalsignage.com/digital_signage/docs/standards/safe-area-and-margins-for-signage-design/ ,
https://www.altftool.com/tools/all/title-safe-area-calculator — 1080p title
safe is the central 1728x972). The safe rect is inset by
(1 - pct/100) / 2 on EVERY side, so a box at exactly the boundary PASSES.
Why it matters for posters: explainers are re-cropped to 1.91:1 OG cards and
1:1 social tiles with no negotiation about where the pixels live; text that
touches the frame edge is the first thing those crops eat. 16:9 target and
tolerance follow W518 (rel deviation |ratio/target - 1| > --tol, 0.01).

INPUT SHAPES (unified gating — sweep and --files agree; W519 defect-2)
----------------------------------------------------------------------
A document is poster-SHAPED when it (or any card inside it) declares a
canvas — ``canvas``/``frame``/``size``/``dimensions`` as a {width,height}
dict, a [w,h] pair or a "1280x720" string, a direct width+height pair, or
poster_width/poster_height / video_width/video_height — OR carries at least
one TEXT element with geometry. A list element is judged only when it claims
to place text (non-empty string under text/content/caption/label/value/
title); a list entry that declares only color or geometry is a paint layer,
not text. A structural key (layers/elements/blocks) holding a list of bare
names is a legend or axis, not placements, and is ignored — live census
2026-12-29 found ``"layers": ["input_filter", ...]`` in a coverage-matrix
fixture and refused to invent five X1 errors from it. A canvas string that
is not a dimension pair (``"canvas": "bg"`` in
palette_contrast_repair_example.json) marks the card unshaped (skipped), not
X1: a color role is not a typo about size. Title/caption/subtitle/label/
badge/cta keys holding a geometry dict are always judged. An element box is
x/y/left/top + width/height/w/h, or a ``box``/``rect``/``bounds``
[x, y, w, h]. A shaped ROOT that is a LIST, or a dict wrapping ``cards``/
``posters``/``entries``/``items``, audits one CARD per element; otherwise the
doc itself is the single card. Non-shaped files count as skipped in sweep
mode; passed explicitly via --files they get one X1.

LAWS (pinned by tests/test_wave520_mm4_explainer_poster_ratio_cli.py)
  G1 canvas_ratio_off      |canvas_ratio / target - 1| > --tol (target 16:9;
                           pass --target-ratio to re-target, e.g. 1.91).
  G2 canvas_dims_unusable  some card in the file declares a usable canvas,
                           this card declares none or an unusable one — the
                           safe zone is undecidable for it (a manifest where
                           NO card declares dims gets file-level A1 instead:
                           house convention gap, not per-card defect).
  T1 text_outside_title_safe  an element box escapes the inner --title-safe-pct
                           rect beyond --tol-px; detail names the edge and,
                           when the box also leaves the CANVAS, "bleeds off".
  T3 text_overlap          two element boxes intersect by more than --tol-px
                           on BOTH axes (area > tol_px^2) — stacked burned-in
                           text is unreadable text.
  A1 canvas_undeclared     ADVISORY: no card in the file declares usable
                           canvas dims; G1/T1 undecidable, file-level once.
  A2 safe_zone_custom      ADVISORY: the doc declares its own title_safe /
                           action_safe percentages differing from the EBU R 95
                           90/93 defaults. The DECLARED values are honored —
                           an explicit tighter zone is a decision, not a bug.
  A3 element_degenerate    ADVISORY: element has non-positive width/height
                           (zero-area text cannot be judged, only reported).
  X1 malformed_layout      ERROR fail-closed: a card is not an object; an
                           element is not an object; geometry present but
                           non-finite (``"width": "wide"``); an element with
                           SOME coordinate keys but no complete resolvable
                           box; explicit --files doc that is not shaped.

Input law (rc 2): zero sources; an explicit --files entry that is not
readable/parsable JSON; --tol/--tol-px negative; --target-ratio or a safe
percent non-positive; title-safe greater than action-safe (zones inverted);
output inside a scanned root. Protected-path law (rc 3): any root, file, or
output under /home/jonathon/ZWork, /home/jonathon/Probate, koopa:/mnt/backup
is refused BEFORE reading. Exit codes: 0 clean / 1 findings / 2 input law /
3 protected path. Findings sort by (file, law, index). Deterministic: no
wall-clock field, no network, no writes into any scanned root.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/explainer-poster-ratio/v1"
DEFAULT_TARGET = 16.0 / 9.0
DEFAULT_TOL = 0.01
DEFAULT_TOL_PX = 0.5
DEFAULT_TITLE_SAFE = 90.0
DEFAULT_ACTION_SAFE = 93.0
PROTECTED_PREFIXES = ("/home/jonathon/ZWork", "/home/jonathon/Probate",
                      "koopa:/mnt/backup")

CANVAS_KEYS = ("canvas", "frame", "size", "dimensions")
PAIRS = (("width", "height"), ("poster_width", "poster_height"),
         ("video_width", "video_height"))
EL_KEYS = ("text_blocks", "overlays", "layers", "annotations", "elements",
           "blocks")
STRUCT_KEYS = ("layers", "elements", "blocks")
SOLO_KEYS = ("title", "caption", "subtitle", "label", "badge", "cta")
CARD_KEYS = ("cards", "posters", "entries", "items")
X_KEYS = ("x", "left", "pos_x")
Y_KEYS = ("y", "top", "pos_y")
W_KEYS = ("width", "w")
H_KEYS = ("height", "h")
BOX_KEYS = ("box", "rect", "bounds")
_WH_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*[xX*]\s*(\d+(?:\.\d+)?)\s*$")
TEXT_KEYS = ("text", "content", "caption", "label", "value", "title")
LABEL_KEYS = ("text", "value", "label", "id", "name", "role")
TS_KEYS = ("title_safe", "title_safe_pct", "graphics_safe",
           "graphics_safe_pct")
AS_KEYS = ("action_safe", "action_safe_pct")

NAMES = {
    "X1": "malformed_layout",
    "G1": "canvas_ratio_off",
    "G2": "canvas_dims_unusable",
    "T1": "text_outside_title_safe",
    "T3": "text_overlap",
    "A1": "canvas_undeclared",
    "A2": "safe_zone_custom",
    "A3": "element_degenerate",
}
LAW_ORDER = ("X1", "G1", "G2", "T1", "T3", "A1", "A2", "A3")


def _num(value: Any) -> Optional[float]:
    """Finite float or None; bools and numeric strings are rejected."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _finding(level: str, law: str, index: int, detail: str,
             **extra: Any) -> Dict[str, Any]:
    row: Dict[str, Any] = {"level": level, "law": law, "name": NAMES[law],
                           "index": index, "detail": detail}
    row.update(extra)
    return row


def _text(value: Any) -> str:
    return value if isinstance(value, str) else ""


def _label_of(item: Dict[str, Any]) -> str:
    for key in LABEL_KEYS:
        text = _text(item.get(key))
        if text:
            return text[:60]
    return "?"


def _pair_from_dict(item: Dict[str, Any],
                    keys: Tuple[Tuple[str, str], ...]) -> Optional[
            Tuple[float, float]]:
    """The first alias PAIR (both keys present) parsing to finite numbers."""
    for first, second in keys:
        if first in item and second in item:
            x = _num(item.get(first))
            y = _num(item.get(second))
            if x is not None and y is not None:
                return x, y
    return None


def canvas_of(card: Dict[str, Any]) -> Tuple[Optional[Tuple[float, float]],
                                             bool]:
    """(usable (w, h) | None, declared-but-unusable).

    A declared-but-unusable canvas is distinct from an absent one: the
    caller turns the former into X1 (a typo) and the latter into G2/A1.
    """
    for key in CANVAS_KEYS:
        if key not in card:
            continue
        value = card[key]
        if isinstance(value, dict):
            pair = _pair_from_dict(value, (("width", "height"), ("w", "h")))
            if pair is not None and pair[0] > 0 and pair[1] > 0:
                return pair, False
            return None, True
        if isinstance(value, (list, tuple)):
            if len(value) != 2:
                return None, True
            w = _num(value[0])
            h = _num(value[1])
            if w is not None and h is not None and w > 0 and h > 0:
                return (w, h), False
            return None, True
        if isinstance(value, str):
            match = _WH_RE.match(value.strip())
            if match:
                w = float(match.group(1))
                h = float(match.group(2))
                if w > 0 and h > 0:
                    return (w, h), False
            return None, False
        return None, True
    for first, second in PAIRS:
        if first in card and second in card:
            w = _num(card.get(first))
            h = _num(card.get(second))
            if w is None or h is None:
                return None, True
            if w > 0 and h > 0:
                return (w, h), False
            return None, True
    return None, False


def _element_box(item: Dict[str, Any]) -> Tuple[
        Optional[Tuple[float, float, float, float]], bool]:
    """((x, y, w, h) | None, saw_geometry_key).

    saw_geometry_key marks an element that TRIED to place itself but could
    not be resolved (X1), versus a list entry carrying no geometry at all
    (skipped: a layer with only color is not text placement).
    """
    for key in BOX_KEYS:
        if key in item:
            value = item[key]
            if (isinstance(value, (list, tuple)) and len(value) == 4
                    and all(_num(v) is not None for v in value)):
                return (float(value[0]), float(value[1]), float(value[2]),
                        float(value[3])), True
            return None, True
    has_any = any(k in item for grp in (X_KEYS, Y_KEYS, W_KEYS, H_KEYS)
                  for k in grp)
    if not has_any:
        return None, False
    x = next((_num(item[k]) for k in X_KEYS if k in item), None)
    y = next((_num(item[k]) for k in Y_KEYS if k in item), None)
    w = next((_num(item[k]) for k in W_KEYS if k in item), None)
    h = next((_num(item[k]) for k in H_KEYS if k in item), None)
    if None in (x, y, w, h):
        return None, True
    return (x, y, w, h), True


def is_text_entry(item: Any) -> bool:
    """True when a card element CLAIMS to place text.

    Only entries carrying a non-empty string under one of TEXT_KEYS are
    judged: a layer that declares only color/geometry is not text, so it
    can never be a safe-zone violation. Solo geometry keys (title/caption)
    are labelled by elements_of and so always qualify.
    """
    if not isinstance(item, dict):
        return False
    return any(_text(item.get(k)) for k in TEXT_KEYS)


def elements_of(card: Dict[str, Any]) -> List[Tuple[int, Any]]:
    """(position, element) pairs: list entries first, then solo geometry keys."""
    out: List[Tuple[int, Any]] = []
    for key in EL_KEYS:
        value = card.get(key)
        if not isinstance(value, list):
            continue
        if (key in STRUCT_KEYS and value
                and not any(isinstance(i, dict) for i in value)):
            continue  # a list of NAMES (legend/axis) is not a placement list
        for item in value:
            # non-dict entries stay: fail-closed X1, not silently dropped
            if not isinstance(item, dict) or is_text_entry(item):
                out.append((len(out), item))
    for key in SOLO_KEYS:
        value = card.get(key)
        if isinstance(value, dict):
            merged = dict(value)
            if not _text(merged.get("label")):
                merged["label"] = key
            out.append((len(out), merged))
    return out


def is_shaped(card: Dict[str, Any]) -> bool:
    canvas, broken = canvas_of(card)
    if canvas is not None or broken:
        return True
    for _, item in elements_of(card):
        if not isinstance(item, dict) or _element_box(item)[1]:
            return True
    return False


def cards_of(doc: Any) -> Tuple[Optional[List[Any]], bool]:
    """(cards list | None, root_is_dict). None => doc itself is one card."""
    if isinstance(doc, list):
        return doc, False
    if isinstance(doc, dict):
        for key in CARD_KEYS:
            value = doc.get(key)
            if isinstance(value, list) and value:
                return value, True
        return None, True
    return [], True


def safe_rect(w: float, h: float, pct: float) -> Tuple[float, float, float,
                                                       float]:
    inset = (1.0 - pct / 100.0) / 2.0
    mx = w * inset
    my = h * inset
    return mx, my, w - mx, h - my


def _declared_zone(card: Dict[str, Any], keys: Tuple[str, ...],
                   default: float) -> Tuple[Optional[float], bool, bool]:
    """(value | None, differs-from-default, key-present-but-non-numeric)."""
    for key in keys:
        if key in card:
            value = _num(card[key])
            if value is None:
                return None, False, True
            return value, abs(value - default) > 1e-9, False
    return None, False, False


def audit_card(index: int, card: Any, title_pct: float, tol_px: float,
               target: float, tol: float, any_usable: bool) -> \
        Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    facts: Dict[str, Any] = {"card": index}
    if not isinstance(card, dict):
        findings.append(_finding("error", "X1", index,
                                 "card %d is not an object" % index))
        return findings, facts
    label = (_text(card.get("slug")) or _text(card.get("id"))
             or _text(card.get("name")) or "")
    facts["label"] = label
    canvas, broken = canvas_of(card)
    if broken:
        findings.append(_finding(
            "error", "X1", index,
            "card %d declares a canvas whose dimensions are not usable "
            "positive numbers" % index))
    ratio = None
    if canvas is not None:
        w, h = canvas
        ratio = w / h
        facts["canvas"] = [w, h]
        facts["ratio"] = round(ratio, 6)
        dev = abs(ratio / target - 1.0)
        facts["dev"] = round(dev, 6)
        if dev > tol:
            findings.append(_finding(
                "error", "G1", index,
                "canvas %.0fx%.0f is %.4f:1, %.1f%% off the %.4f:1 target"
                % (w, h, ratio, dev * 100.0, target),
                canvas_w=w, canvas_h=h, dev_pct=round(dev * 100.0, 3)))
    elif any_usable:
        findings.append(_finding(
            "error", "G2", index,
            "card %d declares no usable canvas while the file ships one: "
            "ratio and safe zone undecidable for it" % index))
    els = elements_of(card)
    boxes: List[Tuple[int, float, float, float, float, str]] = []
    judged = 0
    for pos, item in els:
        eindex = 1000 * index + pos
        if not isinstance(item, dict):
            findings.append(_finding("error", "X1", eindex,
                                     "element %d of card %d is not an object"
                                     % (pos, index)))
            judged += 1
            continue
        box, saw = _element_box(item)
        if not saw:
            continue
        judged += 1
        name = _label_of(item)
        if box is None:
            findings.append(_finding(
                "error", "X1", eindex,
                "element %d (%s) has geometry keys that do not resolve to a "
                "complete finite x/y/w/h box" % (pos, name)))
            continue
        x, y, bw_, bh = box
        if bw_ <= 0.0 or bh <= 0.0:
            findings.append(_finding(
                "advisory", "A3", eindex,
                "element %d (%s) has non-positive area %.0fx%.0f" %
                (pos, name, bw_, bh), x=x, y=y, w=bw_, h=bh))
            continue
        boxes.append((pos, x, y, bw_, bh, name))
        if canvas is not None:
            cw, ch = canvas
            sl, st_, sr, sb = safe_rect(cw, ch, title_pct)
            edges = []
            if x < sl - tol_px:
                edges.append("left %.1f < %.1f" % (x, sl))
            if y < st_ - tol_px:
                edges.append("top %.1f < %.1f" % (y, st_))
            if x + bw_ > sr + tol_px:
                edges.append("right %.1f > %.1f" % (x + bw_, sr))
            if y + bh > sb + tol_px:
                edges.append("bottom %.1f > %.1f" % (y + bh, sb))
            if edges:
                bleed = (x < -tol_px or y < -tol_px
                         or x + bw_ > cw + tol_px or y + bh > ch + tol_px)
                findings.append(_finding(
                    "error", "T1", eindex,
                    "element %d (%s) escapes the %.0f%% title-safe rect: %s%s"
                    % (pos, name, title_pct, ", ".join(edges),
                       " (also bleeds off the %.0fx%.0f canvas)" % (cw, ch)
                       if bleed else ""),
                    x=x, y=y, w=bw_, h=bh))
    for i in range(len(boxes)):
        _, ax, ay, aw, ah, an = boxes[i]
        for j in range(i + 1, len(boxes)):
            jpos, bx_, by, bw2, bh2, bn = boxes[j]
            ox = min(ax + aw, bx_ + bw2) - max(ax, bx_)
            oy = min(ay + ah, by + bh2) - max(ay, by)
            if ox > tol_px and oy > tol_px:
                findings.append(_finding(
                    "error", "T3", 1000 * index + jpos,
                    "elements %d (%s) and %d (%s) overlap %.0fx%.0f px"
                    % (boxes[i][0], an, jpos, bn, ox, oy),
                    area=round(ox * oy, 3)))
    facts["elements"] = judged
    return findings, facts


def audit_doc(doc: Any, cfg: Dict[str, Any]) -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []
    cards, root_dict = cards_of(doc)
    if cards is None:
        cards = [doc]
    title_pct = cfg["title_safe_pct"]
    zone_notes: List[Tuple[str, float]] = []
    scope = ([doc] if root_dict and isinstance(doc, dict) else []) + [
        c for c in cards if isinstance(c, dict)]
    for cand in scope:
        for keys, default, label in ((TS_KEYS, DEFAULT_TITLE_SAFE, "title"),
                                     (AS_KEYS, DEFAULT_ACTION_SAFE,
                                      "action")):
            value, differs, bad = _declared_zone(cand, keys, default)
            if bad:
                findings.append(_finding(
                    "error", "X1", -1,
                    "%s safe zone declared but not a finite number" % label))
            elif differs and (label, value) not in zone_notes:
                zone_notes.append((label, value))
                if label == "title":
                    title_pct = value
    usable = False
    for cand in cards:
        if isinstance(cand, dict) and canvas_of(cand)[0] is not None:
            usable = True
    if isinstance(doc, dict) and canvas_of(doc)[0] is not None:
        usable = True
    entries: List[Dict[str, Any]] = []
    for index, card in enumerate(cards):
        card_findings, facts = audit_card(index, card, title_pct,
                                          cfg["tol_px"], cfg["target"],
                                          cfg["tol"], usable)
        findings.extend(card_findings)
        entries.append(facts)
    if not usable and cards:
        findings.append(_finding(
            "advisory", "A1", -1,
            "no card declares usable canvas dimensions: ratio parity and "
            "safe zones undecidable for this manifest"))
    for label, value in zone_notes:
        findings.append(_finding(
            "advisory", "A2", -1,
            "manifest declares its own %s safe zone at %.1f%%; EBU R 95 "
            "default %.1f%% not applied (declared value honored)"
            % (label, value, DEFAULT_TITLE_SAFE if label == "title"
               else DEFAULT_ACTION_SAFE)))
    return {"findings": findings, "cards": len(cards),
            "canvas_declared": usable, "entries": entries}


def _rel(path: Path, roots: List[Path]) -> str:
    for root in roots:
        try:
            return str(path.relative_to(root))
        except ValueError:
            continue
    return str(path)


def collect_files(roots: List[Path], files: List[Path]) -> \
        Tuple[List[Tuple[Path, bool]], List[str]]:
    """[(path, explicit)], notes."""
    seen: Dict[Path, bool] = {}
    notes: List[str] = []
    for root in roots:
        if not root.is_dir():
            notes.append("root is not a directory: %s" % root)
            continue
        for path in sorted(root.rglob("*.json")):
            if not path.is_file() or ".git" in path.parts:
                continue
            seen[path] = seen.get(path, False)
    for path in files:
        if path.is_file():
            seen[path] = True
        else:
            notes.append("explicit file missing: %s" % path)
    return sorted(seen.items(), key=lambda kv: str(kv[0])), notes


def file_is_shaped(doc: Any) -> bool:
    cards, root_dict = cards_of(doc)
    if cards is None:
        return isinstance(doc, dict) and is_shaped(doc)
    if root_dict and isinstance(doc, dict) and is_shaped(doc):
        return True
    return any(isinstance(c, dict) and is_shaped(c) for c in cards)


def build(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="explainer_poster_ratio_cli",
        description="Poster-layout 16:9 + text safe-zone gate (W520, "
                    "read-only).")
    ap.add_argument("--root", action="append", default=[],
                    help="directory to sweep for *.json (repeatable)")
    ap.add_argument("--files", action="append", nargs="*", default=[],
                    help="explicit poster manifest JSON (repeatable)")
    ap.add_argument("--target-ratio", type=float, default=DEFAULT_TARGET,
                    help="canvas ratio target (default 16:9)")
    ap.add_argument("--tol", type=float, default=DEFAULT_TOL,
                    help="relative ratio tolerance (default 0.01)")
    ap.add_argument("--tol-px", type=float, default=DEFAULT_TOL_PX,
                    help="pixel tolerance for containment/overlap "
                         "(default 0.5)")
    ap.add_argument("--title-safe-pct", type=float,
                    default=DEFAULT_TITLE_SAFE,
                    help="title-safe rect percent (EBU R 95: 90)")
    ap.add_argument("--action-safe-pct", type=float,
                    default=DEFAULT_ACTION_SAFE,
                    help="action-safe percent, sanity only (EBU R 95: 93)")
    ap.add_argument("--out", help="write the Markdown report here")
    ap.add_argument("--json-out", help="write the JSON payload here")
    ap.add_argument("--json", action="store_true", help="print JSON payload")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the per-card summary lines")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories move rc as well")
    args = ap.parse_args(argv)

    if args.tol < 0 or args.tol_px < 0:
        sys.stderr.write("explainer_poster_ratio: --tol/--tol-px must be "
                         ">= 0\n")
        return 2
    if args.target_ratio <= 0:
        sys.stderr.write("explainer_poster_ratio: --target-ratio must be "
                         "positive\n")
        return 2
    if not (0 < args.title_safe_pct <= 100) or not (
            0 < args.action_safe_pct <= 100):
        sys.stderr.write("explainer_poster_ratio: safe percents must be in "
                         "(0, 100]\n")
        return 2
    if args.title_safe_pct > args.action_safe_pct + 1e-9:
        sys.stderr.write("explainer_poster_ratio: title-safe %.1f%% exceeds "
                         "action-safe %.1f%%: zones inverted\n"
                         % (args.title_safe_pct, args.action_safe_pct))
        return 2

    roots = [Path(r).resolve() for r in args.root]
    explicit: List[Path] = []
    for group in args.files:
        for name in group:
            explicit.append(Path(name).resolve())
    if not roots and not explicit:
        sys.stderr.write("explainer_poster_ratio: pass --root and/or "
                         "--files\n")
        return 2

    outputs = [p for p in (args.out, args.json_out) if p]
    for probe in roots + explicit + [Path(p).resolve() for p in outputs]:
        text = str(probe)
        for prefix in PROTECTED_PREFIXES:
            if text == prefix or text.startswith(prefix.rstrip("/") + "/"):
                sys.stderr.write("explainer_poster_ratio: protected tree "
                                 "refused: %s\n" % text)
                return 3
    for out in outputs:
        target = Path(out).resolve()
        for root in roots:
            if target == root or root in target.parents:
                sys.stderr.write(
                    "explainer_poster_ratio: refusing output inside scanned "
                    "root: %s\n" % out)
                return 2

    pairs, notes = collect_files(roots, explicit)
    if not pairs:
        sys.stderr.write("explainer_poster_ratio: no JSON sources found\n")
        return 2

    cfg = {"target": args.target_ratio, "tol": args.tol,
           "tol_px": args.tol_px, "title_safe_pct": args.title_safe_pct,
           "action_safe_pct": args.action_safe_pct}
    entries: List[Dict[str, Any]] = []
    findings: List[Dict[str, Any]] = []
    audited = skipped = 0
    for path, is_explicit in pairs:
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            if is_explicit:
                sys.stderr.write("explainer_poster_ratio: unreadable %s: "
                                 "%s\n" % (path, exc))
                return 2
            skipped += 1
            continue
        rel = _rel(path, roots)
        if not file_is_shaped(doc):
            if is_explicit:
                audited += 1
                findings.append(_finding(
                    "error", "X1", -1,
                    "explicit file %s is not a poster-shaped manifest (no "
                    "canvas, no geometric text element)" % rel,
                    file=rel))
            else:
                skipped += 1
            continue
        audited += 1
        result = audit_doc(doc, cfg)
        for fact in result["entries"]:
            row = dict(fact)
            row["file"] = rel
            entries.append(row)
        for f in result["findings"]:
            findings.append(dict(f, file=rel))

    findings.sort(key=lambda f: (f["file"], LAW_ORDER.index(f["law"]),
                                 f["index"]))
    errors = sum(1 for f in findings if f["level"] == "error")
    advisories = len(findings) - errors
    payload = {
        "schema": SCHEMA,
        "config": {"target_ratio": round(args.target_ratio, 6),
                   "tol": args.tol, "tol_px": args.tol_px,
                   "title_safe_pct": args.title_safe_pct,
                   "action_safe_pct": args.action_safe_pct,
                   "strict_advisories": args.strict_advisories,
                   "roots": [str(r) for r in roots]},
        "sources": len(pairs), "audited": audited, "skipped": skipped,
        "entries": sorted(entries, key=lambda e: (e["file"], e["card"])),
        "findings": findings,
        "errors": errors, "advisories": advisories,
        "notes": sorted(set(notes))[:20],
    }
    payload["clean"] = not (errors or (advisories and args.strict_advisories))

    if args.out:
        Path(args.out).write_text(render_md(payload), encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, sort_keys=True, indent=1) + "\n",
            encoding="utf-8")
    if args.json or not (args.out or args.json_out):
        sys.stdout.write(json.dumps(payload, sort_keys=True, indent=1) + "\n")
    elif not args.quiet:
        for entry in payload["entries"]:
            bad = entry.get("ratio") is None or (
                entry.get("dev") is not None and entry["dev"] > args.tol)
            sys.stdout.write("%s %s card=%s canvas=%s els=%s\n" % (
                "FIND" if bad else "ok  ",
                entry["file"], entry.get("label") or entry["card"],
                "x".join("%.0f" % v for v in entry["canvas"])
                if entry.get("canvas") else "-",
                entry.get("elements", "-")))
    return 0 if payload["clean"] else 1


def render_md(payload: Dict[str, Any]) -> str:
    out = ["# Explainer poster ratio + text safe-zone audit (W520)", ""]
    cfg = payload["config"]
    out.append("- schema: `%s`" % payload["schema"])
    out.append("- target ratio: **%.4f:1** (+/-%g rel); title-safe "
               "**%.1f%%** (EBU R 95), action-safe %.1f%%; tol %.3g px; "
               "strict advisories: `%s`" % (
                   cfg["target_ratio"], cfg["tol"], cfg["title_safe_pct"],
                   cfg["action_safe_pct"], cfg["tol_px"],
                   cfg["strict_advisories"]))
    out.append("- sources swept: %d | manifests audited: %d | skipped: %d" % (
        payload["sources"], payload["audited"], payload["skipped"]))
    out.append("- verdict: **%s** (%d error, %d advisory)" % (
        "clean" if payload["clean"] else "FINDINGS", payload["errors"],
        payload["advisories"]))
    out.append("")
    out.append("## Findings")
    out.append("")
    if not payload["findings"]:
        out.append("No findings.")
        out.append("")
    else:
        out.append("| level | law | file | # | detail |")
        out.append("|---|---|---|---|---|")
        for f in payload["findings"]:
            out.append("| %s | %s %s | `%s` | %s | %s |" % (
                f["level"], f["law"], f["name"], f["file"],
                f["index"], f["detail"].replace("|", "\\|")))
        out.append("")
    out.append("## Cards")
    out.append("")
    out.append("| file | card | canvas | ratio | dev% | els |")
    out.append("|---|---|---|---|---|---|")
    for entry in payload["entries"]:
        out.append("| `%s` | %s | %s | %s | %s | %s |" % (
            entry["file"], entry.get("label") or entry["card"],
            "-" if not entry.get("canvas") else
            "x".join("%.0f" % v for v in entry["canvas"]),
            "-" if entry.get("ratio") is None else "%.4f" % entry["ratio"],
            "-" if entry.get("dev") is None else "%.1f" % (
                entry["dev"] * 100.0),
            entry.get("elements", "-")))
    out.append("")
    if payload["notes"]:
        out.append("## Notes")
        out.append("")
        for note in payload["notes"]:
            out.append("- %s" % note)
        out.append("")
    return "\n".join(out) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    return build(argv)


if __name__ == "__main__":
    raise SystemExit(main())
