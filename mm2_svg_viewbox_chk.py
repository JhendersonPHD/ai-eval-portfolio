"""mm2_svg_viewbox_chk.py - inline-SVG viewBox dimension + ratio gate.

Pure stdlib, offline, deterministic, no clock, no pixels, no CLI. Grades the
two questions every other SVG tool in this repo leaves open: are the declared
viewBox DIMENSIONS valid under the SVG 2 grammar, and does the declared box
RATIO actually match the user-space ratio the drawing was authored in.

Spec basis (fetched live 2027-01-01):
  * SVG 2 coords, https://www.w3.org/TR/SVG2/coords.html - viewBox is "a list
    of four numbers separated by whitespace and/or a comma"; "A negative value
    for <width> or <height> is an error: the viewBox attribute is invalid and
    must be treated as if it had not been specified, so no viewBox
    transformation is applied"; "A value of zero for <width> or <height>
    disables rendering of the element". Zero and negative are therefore TWO
    DIFFERENT failures, not one "invalid" bucket.
  * SVG 2 coords, preserveAspectRatio - <align> "must be one of the following
    strings" (case-sensitive keyword set), <meetOrSlice> is optional and must
    be meet or slice, and "if <align> is none, then the optional <meetOrSlice>
    value is ignored". An absent OR INVALID value resolves to the initial
    value xMidYMid meet.
  * SVG 2 coords, "Computing the equivalent transform of an SVG viewport" -
    the user-space viewport of an element is derived from its viewBox, its box
    and its effective preserveAspectRatio; a nested <svg> with absent or
    percentage width/height resolves against that parent user-space viewport,
    and a length on a nested <svg> is a length in PARENT USER UNITS (1 CSS px
    inside an SVG coordinate system == 1 user unit).
  * MDN viewBox / preserveAspectRatio reference pages (same laws, examples).

Laws (schema ``l3-portfolio/mm2-svg-viewbox-chk/v1``):

  VB01_missing_viewbox        error    rendering <svg> declares no viewBox
  VB02_malformed_viewbox      error    not four numbers / unit / non-finite
  VB03_zero_extent            error    width or height == 0: element is not
                                       rendered at all (spec: disables
                                       rendering)
  VB04_negative_extent        error    width or height < 0: attribute is
                                       invalid and treated as ABSENT, so the
                                       declared box silently renders unscaled
  VB05_duplicate_attribute    error    the same attribute declared twice on
                                       one element; an HTML parser keeps the
                                       FIRST and drops the rest, so the later
                                       declaration is dead markup
  VB06_ratio_distortion       error    box ratio disagrees with viewBox ratio
                                       beyond tol and the effective
                                       preserveAspectRatio is none: content is
                                       scaled NON-uniformly (text and strokes
                                       stretch)
  VB07_ratio_letterbox        error    same disagreement under meet (the
                                       default, and the fallback for an
                                       invalid value): the drawing shrinks
                                       inside its own frame and the remainder
                                       is dead space
  VB08_ratio_crop             warning  same disagreement under slice: the box
                                       is covered and the viewBox overflow is
                                       cropped - legitimate, flagged so the
                                       intent is confirmed
  VB09_bad_preserve_aspect_ratio error  align keyword outside the ten spec
                                       strings, a non-keyword meetOrSlice, or
                                       more than two tokens; the value falls
                                       back to xMidYMid meet
  VB10_meet_or_slice_ignored  warning  align none plus a meet/slice keyword:
                                       the keyword is ignored by the spec
  VB11_par_without_viewbox    warning  preserveAspectRatio on an element with
                                       no viewBox: ignored by the spec

Not gated, census only (each for a stated reason): relative boxes (%, em, rem,
vw, vh, auto - container dependent), boxes that cannot be resolved because an
ancestor's box is unknown, and non-positive absolute boxes (owned by
``scripts/check_svg_viewbox_aspect_cli.py`` F3).

Difference from the siblings (stated, not implied):
``scripts/check_svg_viewbox_aspect_cli.py`` grades attribute boxes only;
``scripts/svg_viewport_box_consistency_cli.py`` grades the RESOLVED CSS box;
``tools/svg_viewbox_chk_cli.py`` grades scale MAGNITUDE; ``svg_aria_label_chk.py``
grades the a11y triple and only asks whether a viewBox exists. THIS module
owns the viewBox grammar itself (zero vs negative vs malformed vs non-finite),
the preserveAspectRatio grammar and its fallback, duplicate declarations, and
the nested-SVG user-space viewport that the attribute-only graders cannot see.
Measured 2027-01-01: all three attribute readers return 0 findings on an
invalid ``preserveAspectRatio="xMidYmid meet"`` and on a duplicated viewBox.

Known limit (shared with the siblings): a raw ``>`` inside a quoted attribute
value of an opening tag is not escaped by ``html.parser``; real markup writes
``&gt;``.
"""
from __future__ import annotations

import math
import re
from html.parser import HTMLParser
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/mm2-svg-viewbox-chk/v1"

__all__ = [
    "SCHEMA", "DEFAULT_TOL", "VIEWBOX_TAGS", "ALIGN_KEYWORDS", "MEET_OR_SLICE",
    "ERROR_CODES", "WARNING_CODES", "ALL_CODES",
    "VB_MISSING", "VB_MALFORMED", "VB_ZERO", "VB_NEGATIVE", "VB_DUPLICATE",
    "VB_DISTORTION", "VB_LETTERBOX", "VB_CROP", "VB_BAD_PAR", "VB_MOS_IGNORED",
    "VB_PAR_NO_VIEWBOX",
    "parse_viewbox", "parse_par", "parse_length", "user_space_viewport",
    "scan_svgs", "check_svgs", "check_path", "format_findings",
]

DEFAULT_TOL = 0.02

VIEWBOX_TAGS = frozenset({"svg", "symbol", "marker", "pattern", "view"})
_RATIO_TAGS = frozenset({"svg"})

VB_MISSING = "VB01_missing_viewbox"
VB_MALFORMED = "VB02_malformed_viewbox"
VB_ZERO = "VB03_zero_extent"
VB_NEGATIVE = "VB04_negative_extent"
VB_DUPLICATE = "VB05_duplicate_attribute"
VB_DISTORTION = "VB06_ratio_distortion"
VB_LETTERBOX = "VB07_ratio_letterbox"
VB_CROP = "VB08_ratio_crop"
VB_BAD_PAR = "VB09_bad_preserve_aspect_ratio"
VB_MOS_IGNORED = "VB10_meet_or_slice_ignored"
VB_PAR_NO_VIEWBOX = "VB11_par_without_viewbox"

ERROR_CODES = frozenset({
    VB_MISSING, VB_MALFORMED, VB_ZERO, VB_NEGATIVE, VB_DUPLICATE,
    VB_DISTORTION, VB_LETTERBOX, VB_BAD_PAR,
})
WARNING_CODES = frozenset({VB_CROP, VB_MOS_IGNORED, VB_PAR_NO_VIEWBOX})
ALL_CODES = ERROR_CODES | WARNING_CODES

ALIGN_KEYWORDS = (
    "none", "xMinYMin", "xMidYMin", "xMaxYMin", "xMinYMid", "xMidYMid",
    "xMaxYMid", "xMinYMax", "xMidYMax", "xMaxYMax",
)
MEET_OR_SLICE = ("meet", "slice")

# SVG 2 number grammar: no units, no hex, no inf/nan spellings.
_NUM_RE = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?\Z")
_SEP_RE = re.compile(r"[\s,]+")
# SVG 2 separator law: whitespace and/or ONE comma between numbers.
_NUM = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
_SEP = r"(?:\s*,\s*|\s+)"
_VIEWBOX_RE = re.compile(r"\s*" + _NUM + _SEP + _NUM + _SEP + _NUM + _SEP
                         + _NUM + r"\s*\Z")
_LENGTH_RE = re.compile(r"([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)\s*([A-Za-z%]*)\Z")
_RELATIVE_UNITS = frozenset({
    "%", "em", "rem", "ex", "ch", "vw", "vh", "vmin", "vmax", "auto",
})
_ABSOLUTE_PX = {
    "": 1.0, "px": 1.0, "pt": 96.0 / 72.0, "pc": 16.0, "in": 96.0,
    "cm": 96.0 / 2.54, "mm": 96.0 / 25.4, "q": 96.0 / 101.6,
}
_ROUND = 6


def _r(value: float) -> float:
    """Round for report stability; -0.0 collapses to 0.0."""
    out = round(float(value), _ROUND)
    return 0.0 if out == 0 else out


def parse_viewbox(value: Optional[str]) -> Dict[str, Any]:
    """Grade a raw viewBox attribute value.

    Returns ``{state, min_x, min_y, width, height, reason}`` where state is one
    of ``missing`` / ``malformed`` / ``zero`` / ``negative`` / ``ok``. Numbers
    are present only for ``zero`` / ``negative`` / ``ok``.
    """
    if value is None:
        return {"state": "missing", "min_x": None, "min_y": None,
                "width": None, "height": None,
                "reason": "no viewBox attribute"}
    text = value.strip()
    tokens = _SEP_RE.split(text) if text else []
    if len(tokens) != 4 or any(tok == "" for tok in tokens):
        return {"state": "malformed", "min_x": None, "min_y": None,
                "width": None, "height": None,
                "reason": "expected 4 numbers, got %d in %r"
                          % (len([t for t in tokens if t]), value)}
    nums: List[float] = []
    for tok in tokens:
        if not _NUM_RE.match(tok):
            return {"state": "malformed", "min_x": None, "min_y": None,
                    "width": None, "height": None,
                    "reason": "not an SVG number: %r" % tok}
        num = float(tok)
        if math.isnan(num) or math.isinf(num):
            return {"state": "malformed", "min_x": None, "min_y": None,
                    "width": None, "height": None,
                    "reason": "non-finite number: %r" % tok}
        nums.append(num)
    if not _VIEWBOX_RE.match(text):
        return {"state": "malformed", "min_x": None, "min_y": None,
                "width": None, "height": None,
                "reason": "separators must be whitespace and/or one comma: %r"
                          % value}
    min_x, min_y, width, height = nums
    state = "ok"
    reason = ""
    if width < 0 or height < 0:
        state = "negative"
        reason = ("negative extent (width=%s height=%s): attribute invalid, "
                  "treated as absent" % (_r(width), _r(height)))
    elif width == 0 or height == 0:
        state = "zero"
        reason = ("zero extent (width=%s height=%s): rendering disabled"
                  % (_r(width), _r(height)))
    return {"state": state, "min_x": _r(min_x), "min_y": _r(min_y),
            "width": _r(width), "height": _r(height), "reason": reason}


def parse_par(value: Optional[str]) -> Dict[str, Any]:
    """Grade a raw preserveAspectRatio value and resolve the EFFECTIVE one.

    ``{present, valid, align, meet_or_slice, ignored_meet_or_slice,
    effective_align, effective_meet_or_slice, reason}``. Absent or invalid
    values resolve to the initial value ``xMidYMid meet`` (SVG 2).
    """
    base = {"present": value is not None, "valid": True, "align": None,
            "meet_or_slice": None, "ignored_meet_or_slice": False,
            "effective_align": "xMidYMid", "effective_meet_or_slice": "meet",
            "reason": ""}
    if value is None:
        return base
    tokens = value.split()
    if not tokens:
        base.update(valid=False, reason="empty value")
        return base
    if len(tokens) > 2:
        base.update(valid=False, reason="expected at most 2 keywords, got %d"
                                         % len(tokens))
        return base
    align = tokens[0]
    if align not in ALIGN_KEYWORDS:
        base.update(valid=False, reason="align keyword not in the spec set: %r"
                                         % align)
        return base
    mos = tokens[1] if len(tokens) == 2 else None
    if mos is not None and mos not in MEET_OR_SLICE:
        base.update(valid=False, reason="meetOrSlice must be meet or slice: %r"
                                         % mos)
        return base
    base.update(align=align, meet_or_slice=mos,
                effective_align=align,
                effective_meet_or_slice=mos or "meet")
    if align == "none" and mos is not None:
        base.update(ignored_meet_or_slice=True, effective_meet_or_slice=None)
    return base


def parse_length(value: Optional[str]) -> Dict[str, Any]:
    """Classify a width/height attribute value.

    ``{kind, px, fraction, reason}`` with kind ``missing`` / ``absolute`` /
    ``relative`` / ``invalid``. ``px`` is set for absolute, ``fraction`` (of
    the reference viewport) for a percentage.
    """
    if value is None:
        return {"kind": "missing", "px": None, "fraction": None, "reason": ""}
    text = value.strip()
    if not text:
        return {"kind": "invalid", "px": None, "fraction": None,
                "reason": "empty length"}
    if text.lower() in _RELATIVE_UNITS:
        return {"kind": "relative", "px": None, "fraction": None,
                "reason": "container-relative keyword: %r" % text}
    match = _LENGTH_RE.match(text)
    if not match:
        return {"kind": "invalid", "px": None, "fraction": None,
                "reason": "unparseable length: %r" % value}
    number = float(match.group(1))
    if math.isnan(number) or math.isinf(number):
        return {"kind": "invalid", "px": None, "fraction": None,
                "reason": "non-finite length: %r" % value}
    unit = match.group(2).lower()
    if unit == "%":
        return {"kind": "relative", "px": None, "fraction": _r(number / 100.0),
                "reason": ""}
    if unit in _RELATIVE_UNITS:
        return {"kind": "relative", "px": None, "fraction": None,
                "reason": "container-relative unit: %r" % unit}
    if unit not in _ABSOLUTE_PX:
        return {"kind": "invalid", "px": None, "fraction": None,
                "reason": "unknown unit: %r" % unit}
    return {"kind": "absolute", "px": _r(number * _ABSOLUTE_PX[unit]),
            "fraction": None, "reason": ""}


def user_space_viewport(viewbox: Dict[str, Any], par: Dict[str, Any],
                        box: Optional[Tuple[float, float]]
                        ) -> Optional[Tuple[float, float]]:
    """User-space viewport of an element, per SVG 2 "Computing the equivalent
    transform of an SVG viewport".

    ``box`` is the element box in its OUTER coordinate space. Returns None when
    the viewBox is not usable or the box is unknown.
    """
    if viewbox["state"] != "ok" or box is None:
        return None
    vbw, vbh = viewbox["width"], viewbox["height"]
    bw, bh = box
    if bw <= 0 or bh <= 0:
        return None
    align = par["effective_align"]
    if align == "none":
        return (vbw, vbh)
    sx, sy = bw / vbw, bh / vbh
    scale = min(sx, sy) if par["effective_meet_or_slice"] == "meet" else max(sx, sy)
    return (bw / scale, bh / scale)


class _Collector(HTMLParser):
    """Document-order records for every viewBox-bearing element."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.records: List[Dict[str, Any]] = []
        self._open: List[Tuple[str, Optional[int]]] = []

    def _nearest_svg(self) -> Optional[int]:
        for tag, index in reversed(self._open):
            if tag == "svg":
                return index
        return None

    def _record(self, tag: str, attrs: Sequence[Tuple[str, Optional[str]]],
                self_closing: bool) -> None:
        first: Dict[str, str] = {}
        dupes: Dict[str, List[str]] = {}
        for raw_name, raw_value in attrs:
            name = raw_name.lower()
            value = "" if raw_value is None else raw_value
            if name in first:
                dupes.setdefault(name, [first[name]]).append(value)
                continue
            first[name] = value
        index = len(self.records)
        parent = self._nearest_svg() if tag == "svg" else None
        self.records.append({
            "index": index, "tag": tag, "line": self.getpos()[0],
            "attrs": first, "duplicate_attrs": dupes,
            "parent": parent, "self_closing": self_closing,
        })
        if not self_closing:
            self._open.append((tag, index))

    def handle_starttag(self, tag: str,
                        attrs: Sequence[Tuple[str, Optional[str]]]) -> None:
        if tag in VIEWBOX_TAGS:
            self._record(tag, attrs, False)
        else:
            self._open.append((tag, None))

    def handle_startendtag(self, tag: str,
                           attrs: Sequence[Tuple[str, Optional[str]]]) -> None:
        if tag in VIEWBOX_TAGS:
            self._record(tag, attrs, True)

    def handle_endtag(self, tag: str) -> None:
        for pos in range(len(self._open) - 1, -1, -1):
            if self._open[pos][0] == tag:
                del self._open[pos:]
                return


def scan_svgs(markup: str) -> List[Dict[str, Any]]:
    """Records for every ``svg`` / ``symbol`` / ``marker`` / ``pattern`` /
    ``view`` element, in document order.

    Attribute names are lower-cased and FIRST-wins (HTML parsing law); every
    later declaration of the same name is kept under ``duplicate_attrs``.
    ``parent`` is the index of the nearest open ``<svg>`` ancestor, or None.
    Tags inside ``<script>`` / ``<style>`` bodies are never recorded.
    """
    collector = _Collector()
    collector.feed(markup)
    collector.close()
    return collector.records


def _resolve_box(record: Dict[str, Any], by_index: Dict[int, Dict[str, Any]]
                 ) -> Dict[str, Any]:
    """Box of one element in its OUTER space, plus how it was obtained."""
    attrs = record["attrs"]
    width = parse_length(attrs.get("width"))
    height = parse_length(attrs.get("height"))
    out = {"box": None, "box_kind": "unknown", "box_reason": "",
           "width": width, "height": height}
    if record["parent"] is None:
        if width["kind"] == "missing" or height["kind"] == "missing":
            out["box_reason"] = "no width/height attributes"
            return out
        if width["kind"] == "absolute" and height["kind"] == "absolute":
            bw, bh = width["px"], height["px"]
            if bw <= 0 or bh <= 0:
                out["box_kind"] = "nonpositive"
                out["box_reason"] = "non-positive absolute box"
                return out
            out["box"] = (bw, bh)
            out["box_kind"] = "absolute"
            return out
        out["box_kind"] = "relative"
        out["box_reason"] = "root box is not absolute"
        return out

    parent = by_index.get(record["parent"])
    parent_viewport = None if parent is None else parent.get("viewport")
    dims: List[Optional[float]] = []
    for length in (width, height):
        if length["kind"] == "absolute":
            dims.append(length["px"])
        elif length["kind"] == "missing":
            dims.append(None)  # default 100%
        elif length["kind"] == "relative" and length["fraction"] is not None:
            dims.append(length["fraction"])
        else:
            out["box_kind"] = "relative"
            out["box_reason"] = length["reason"] or "unresolvable nested length"
            return out
    if parent_viewport is None:
        out["box_kind"] = "unknown"
        out["box_reason"] = "ancestor user-space viewport unknown"
        return out
    pw, ph = parent_viewport
    bw = pw if dims[0] is None else (
        pw * dims[0] if width["kind"] == "relative" else dims[0])
    bh = ph if dims[1] is None else (
        ph * dims[1] if height["kind"] == "relative" else dims[1])
    if bw <= 0 or bh <= 0:
        out["box_kind"] = "nonpositive"
        out["box_reason"] = "non-positive nested box"
        return out
    out["box"] = (_r(bw), _r(bh))
    out["box_kind"] = "inherited"
    return out


def _finding(code: str, record: Dict[str, Any], message: str,
             **extra: Any) -> Dict[str, Any]:
    out = {
        "code": code,
        "severity": "error" if code in ERROR_CODES else "warning",
        "element_index": record["index"],
        "line": record["line"],
        "tag": record["tag"],
        "message": message,
    }
    out.update(extra)
    return out


def check_svgs(markup: str, *, source: str = "", tol: float = DEFAULT_TOL,
               require_viewbox: bool = True) -> Dict[str, Any]:
    """Grade every viewBox-bearing element in ``markup``.

    ``tol`` is the relative ratio disagreement allowed before a ratio finding
    fires (0.02 == 2%). ``require_viewbox=False`` downgrades a missing viewBox
    to census-only, for callers that only want the dimension/ratio laws.
    """
    if not isinstance(markup, str):
        raise TypeError("markup must be str")
    if not isinstance(tol, (int, float)) or isinstance(tol, bool) or tol < 0:
        raise ValueError("tol must be a non-negative number")

    records = scan_svgs(markup)
    by_index: Dict[int, Dict[str, Any]] = {}
    findings: List[Dict[str, Any]] = []
    census = {
        "elements": len(records), "svgs": 0, "viewbox_ok": 0,
        "viewbox_missing": 0, "viewbox_malformed": 0, "viewbox_zero": 0,
        "viewbox_negative": 0, "boxes_compared": 0, "boxes_relative": 0,
        "boxes_unknown": 0, "boxes_nonpositive": 0, "boxes_inherited": 0,
        "par_invalid": 0, "duplicates": 0,
    }

    for record in records:
        if record["tag"] == "svg":
            census["svgs"] += 1
        for name, values in sorted(record["duplicate_attrs"].items()):
            census["duplicates"] += 1
            findings.append(_finding(
                VB_DUPLICATE, record,
                "%s declared %d times; the parser keeps %r and drops %s"
                % (name, len(values), values[0],
                   ", ".join(repr(v) for v in values[1:])),
                attribute=name, kept=values[0], dropped=values[1:]))

        attrs = record["attrs"]
        viewbox = parse_viewbox(attrs.get("viewbox"))
        par = parse_par(attrs.get("preserveaspectratio"))
        record["viewbox"] = viewbox
        record["par"] = par
        census["viewbox_" + viewbox["state"]] += 1

        has_viewbox = viewbox["state"] != "missing"
        if not par["valid"]:
            census["par_invalid"] += 1
            findings.append(_finding(
                VB_BAD_PAR, record,
                "preserveAspectRatio=%r invalid (%s); falls back to "
                "xMidYMid meet" % (attrs.get("preserveaspectratio"),
                                   par["reason"]),
                attribute="preserveaspectratio"))
        elif par["ignored_meet_or_slice"]:
            findings.append(_finding(
                VB_MOS_IGNORED, record,
                "align none ignores the %r keyword (spec)"
                % par["meet_or_slice"],
                attribute="preserveaspectratio"))
        if not has_viewbox and par["present"]:
            findings.append(_finding(
                VB_PAR_NO_VIEWBOX, record,
                "preserveAspectRatio without viewBox is ignored by the spec",
                attribute="preserveaspectratio"))

        if viewbox["state"] == "missing":
            if record["tag"] in _RATIO_TAGS and require_viewbox:
                findings.append(_finding(
                    VB_MISSING, record,
                    "no viewBox: the drawing has no user-space ratio to "
                    "scale against"))
        elif viewbox["state"] == "malformed":
            findings.append(_finding(VB_MALFORMED, record, viewbox["reason"]))
        elif viewbox["state"] == "zero":
            findings.append(_finding(VB_ZERO, record, viewbox["reason"]))
        elif viewbox["state"] == "negative":
            findings.append(_finding(VB_NEGATIVE, record, viewbox["reason"]))

        box_info = _resolve_box(record, by_index)
        record.update(box_info)
        record["viewport"] = user_space_viewport(viewbox, par, box_info["box"])
        if record["tag"] not in _RATIO_TAGS:
            by_index[record["index"]] = record
            continue
        if box_info["box_kind"] == "relative":
            census["boxes_relative"] += 1
        elif box_info["box_kind"] == "unknown":
            census["boxes_unknown"] += 1
        elif box_info["box_kind"] == "nonpositive":
            census["boxes_nonpositive"] += 1
        elif box_info["box_kind"] == "inherited":
            census["boxes_inherited"] += 1
        by_index[record["index"]] = record

        box = box_info["box"]
        if viewbox["state"] != "ok" or box is None:
            continue
        census["boxes_compared"] += 1
        vbw, vbh = viewbox["width"], viewbox["height"]
        bw, bh = box
        ratio_vb = vbw / vbh
        ratio_box = bw / bh
        drift = abs(ratio_vb - ratio_box) / ratio_box
        record["ratio_viewbox"] = _r(ratio_vb)
        record["ratio_box"] = _r(ratio_box)
        record["ratio_drift"] = _r(drift)
        # Compare on the rounded value: 100x100 in a 100x102 box is exactly 2%
        # drift but lands at 0.020000000000000042 in binary floating point, so
        # an unrounded comparison would fire at the default tol=0.02.
        if _r(drift) <= _r(tol):
            continue
        sx, sy = bw / vbw, bh / vbh
        align = par["effective_align"]
        mos = par["effective_meet_or_slice"]
        if align == "none":
            findings.append(_finding(
                VB_DISTORTION, record,
                "viewBox ratio %s vs box ratio %s (drift %s%%) under "
                "preserveAspectRatio none: non-uniform scale %sx/%sy"
                % (_r(ratio_vb), _r(ratio_box), _r(drift * 100),
                   _r(sx), _r(sy)),
                ratio_viewbox=_r(ratio_vb), ratio_box=_r(ratio_box),
                drift=_r(drift), scale_x=_r(sx), scale_y=_r(sy),
                dead_fraction=0.0, cropped_fraction=0.0))
            continue
        if mos == "slice":
            scale = max(sx, sy)
            painted = (vbw * scale, vbh * scale)
            cropped = 1.0 - (bw * bh) / (painted[0] * painted[1])
            findings.append(_finding(
                VB_CROP, record,
                "viewBox ratio %s vs box ratio %s (drift %s%%) under slice: "
                "%s%% of the drawing is cropped away"
                % (_r(ratio_vb), _r(ratio_box), _r(drift * 100),
                   _r(cropped * 100)),
                ratio_viewbox=_r(ratio_vb), ratio_box=_r(ratio_box),
                drift=_r(drift), dead_fraction=0.0,
                cropped_fraction=_r(cropped)))
            continue
        scale = min(sx, sy)
        painted = (vbw * scale, vbh * scale)
        dead = 1.0 - (painted[0] * painted[1]) / (bw * bh)
        findings.append(_finding(
            VB_LETTERBOX, record,
            "viewBox ratio %s vs box ratio %s (drift %s%%) under meet: "
            "%s%% of the box is dead space"
            % (_r(ratio_vb), _r(ratio_box), _r(drift * 100), _r(dead * 100)),
            ratio_viewbox=_r(ratio_vb), ratio_box=_r(ratio_box),
            drift=_r(drift), dead_fraction=_r(dead), cropped_fraction=0.0))

    findings.sort(key=lambda f: (f["element_index"], f["code"]))
    errors = sum(1 for f in findings if f["severity"] == "error")
    warnings = len(findings) - errors
    return {
        "schema": SCHEMA, "source": source, "tol": _r(tol),
        "require_viewbox": require_viewbox,
        "census": census,
        "records": records,
        "findings": findings,
        "counts": {"elements": census["elements"], "svgs": census["svgs"],
                   "errors": errors, "warnings": warnings},
        "ok": errors == 0,
    }


def check_path(path: str, *, tol: float = DEFAULT_TOL,
               require_viewbox: bool = True) -> Dict[str, Any]:
    """``check_svgs`` over a UTF-8 file; undecodable bytes are replaced."""
    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        markup = handle.read()
    return check_svgs(markup, source=path, tol=tol,
                      require_viewbox=require_viewbox)


def format_findings(report: Dict[str, Any]) -> List[str]:
    """One stable line per finding: ``CODE severity line L <tag> message``."""
    lines = []
    for finding in report["findings"]:
        lines.append("%s %s line %d <%s> %s" % (
            finding["code"], finding["severity"], finding["line"],
            finding["tag"], finding["message"]))
    return lines
