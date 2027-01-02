#!/usr/bin/env python3
"""mm2_pst_fit_q38 — poster / hero-banner SVG headline fit checker (Wave 575).

Flags SVG text runs whose resolved size reads as a poster headline
(--min-size px or larger) but whose measured horizontal extent crosses
the safe band of the canvas: viewBox width inset by --margin each side.

The OG-card predecessor (og_card_bounds_cli.py) multiplied character
count by a flat 0.56em and ignored anchors, transforms and textLength.
This module measures real run boxes:

* Helvetica AFM advance widths per character (exact Fractions),
* font-size inheritance with px/pt/em/%/rem units and CSS keywords,
* letter-spacing (n-1 gaps) and a font-weight bold factor,
* text-anchor start/middle/end placement, tspan x re-anchoring and dx,
* textLength clamping (PT02 flags an aggressive squeeze),
* ancestor scale()/matrix() transforms; rotate/skew/textPath make a run
  ungradeable (PT05) instead of silently wrong.

Laws:
  PT01_headline_overflow    error    run box crosses the safe band
  PT02_textlength_squeeze   error    textLength < natural * --min-ratio
  PT03_default_font_size    warning  no font-size in the run's chain
  PT04_unknown_anchor       warning  text-anchor value not understood
  PT05_ungradeable_geometry warning  rotate/skew/textPath geometry
  PT06_no_canvas            warning  svg has no viewBox/width to bound it

Pure stdlib, deterministic, offline. CLI exit codes: 0 clean, 1 findings
(--strict counts warnings too), 2 bad invocation.
"""
import argparse
import json
import os
import re
import sys
from fractions import Fraction as F
from decimal import Decimal
from html.parser import HTMLParser

TOOL_NAME = "mm2_pst_fit_q38"
VERSION = "1.0.0"
SCHEMA = "l3-portfolio/mm2-pst-fit/v1"

PT01 = "PT01_headline_overflow"
PT02 = "PT02_textlength_squeeze"
PT03 = "PT03_default_font_size"
PT04 = "PT04_unknown_anchor"
PT05 = "PT05_ungradeable_geometry"
PT06 = "PT06_no_canvas"
ERROR_LAWS = frozenset({PT01, PT02})
ALL_LAWS = (PT01, PT02, PT03, PT04, PT05, PT06)

ANCHORS = ("start", "middle", "end")
DEFAULT_ROOT_FONT = F(16)          # CSS medium: what 1rem means here
_TRACKED = ("svg", "g", "a", "switch", "text", "tspan", "textpath", "defs")

# Adobe Helvetica.afm XWidths, thousandths of an em. Explicit table: a
# silent average width is what made the flat 0.56em model miss wide caps.
AFM = {
    " ": 278, "!": 278, '"': 355, "#": 556, "$": 556, "%": 889, "&": 667,
    "'": 191, "(": 333, ")": 333, "*": 389, "+": 584, ",": 278, "-": 333,
    ".": 278, "/": 278, "0": 556, "1": 556, "2": 556, "3": 556, "4": 556,
    "5": 556, "6": 556, "7": 556, "8": 556, "9": 556, ":": 278, ";": 278,
    "<": 584, "=": 584, ">": 584, "?": 556, "@": 1015, "[": 278, "\\": 278,
    "]": 278, "^": 469, "_": 556, "`": 333, "a": 556, "b": 556, "c": 500,
    "d": 556, "e": 556, "f": 278, "g": 556, "h": 556, "i": 222, "j": 222,
    "k": 500, "l": 222, "m": 833, "n": 556, "o": 556, "p": 556, "q": 556,
    "r": 333, "s": 500, "t": 278, "u": 556, "v": 500, "w": 722, "x": 500,
    "y": 500, "z": 500, "{": 334, "|": 260, "}": 334, "~": 584,
    "A": 667, "B": 667, "C": 722, "D": 722, "E": 667, "F": 611, "G": 778,
    "H": 722, "I": 278, "J": 500, "K": 667, "L": 556, "M": 833, "N": 722,
    "O": 778, "P": 667, "Q": 778, "R": 722, "S": 667, "T": 611, "U": 722,
    "V": 667, "W": 944, "X": 667, "Y": 667, "Z": 611,
}
_UNK_UPPER, _UNK_LOWER, _UNK_OTHER = F(667, 1000), F(600, 1000), F(600, 1000)


def char_width_em(ch):
    """Advance width of one character in ems (Helvetica AFM)."""
    w = AFM.get(ch)
    if w is not None:
        return F(w, 1000)
    if ch.isupper():
        return _UNK_UPPER
    if ch.islower():
        return _UNK_LOWER
    return _UNK_OTHER


def estimate_width_em(text):
    """Sum of per-character AFM advances in ems."""
    return sum((char_width_em(c) for c in text), F(0))
_ABS_FACTOR = {"": F(1), "px": F(1), "pt": F(4, 3), "pc": F(16),
               "in": F(96), "cm": F(4800, 127), "mm": F(480, 127),
               "q": F(240, 127)}
_NUM = re.compile(r"^[-+]?[0-9]*\.?[0-9]+(?:e[-+]?[0-9]+)?$")


def parse_num(value):
    """Exact Fraction for a coordinate/length in px, or None if not one.

    SVG coordinates accept relative units (% against the viewport, em
    against font size); resolving those needs context this function
    refuses to guess, so anything that is not a bare number or an
    explicit px length returns None and the caller falls back.
    """
    if value is None:
        return None
    text = value.strip()
    if _NUM.match(text):
        return _exact(text)
    if text.endswith("px"):
        core = text[:-2].strip()
        if _NUM.match(core):
            return _exact(core)
    return None


def _exact(text):
    """Fraction from a decimal/scientific string, no float round-trip."""
    return F(Decimal(text))


def parse_list(value):
    """List of coordinate Fractions, or None if anything is unparseable."""
    if value is None:
        return None
    out = []
    for part in value.replace(",", " ").split():
        n = parse_num(part)
        if n is None:
            return None
        out.append(n)
    return out or None


def first_num(value):
    """First coordinate of a possibly multi-value list (None if invalid)."""
    nums = parse_list(value)
    return nums[0] if nums else None


# ---------------------------------------------------------- css length ---
_LEN = re.compile(r"^([-+]?[0-9]*\.?[0-9]+(?:e[-+]?[0-9]+)?)\s*([a-zA-Z%]*)$")
_FONT_KEYWORDS = {"xx-small": F(9), "x-small": F(10), "small": F(13),
                  "medium": F(16), "large": F(18), "x-large": F(24),
                  "xx-large": F(32), "xxx-large": F(48)}


def _split_len(value):
    """(magnitude, unit) Fractions/str for a CSS length, or None."""
    if value is None:
        return None
    m = _LEN.match(value.strip())
    if not m:
        return None
    try:
        return F(Decimal(m.group(1))), m.group(2).lower()
    except Exception:
        return None


def resolve_font_size(value, parent, root=DEFAULT_ROOT_FONT):
    """font-size -> px Fraction. Unparseable/None inherit `parent`.

    Handles the absolute units, em/ex/rem/% (parent- and root-relative)
    and the seven CSS keywords plus larger/smaller (5/6, 6/5 steps).
    """
    if value is None:
        return parent
    text = value.strip().lower()
    if text in _FONT_KEYWORDS:
        return _FONT_KEYWORDS[text]
    if text == "larger":
        return parent * F(6, 5)
    if text == "smaller":
        return parent * F(5, 6)
    parts = _split_len(text)
    if parts is None:
        return parent
    n, unit = parts
    if unit in _ABS_FACTOR:
        return n * _ABS_FACTOR[unit]
    if unit == "em":
        return n * parent
    if unit == "ex":
        return n * parent / 2
    if unit == "rem":
        return n * root
    if unit == "%":
        return n * parent / 100
    if unit == "ch":
        return n * parent / 2
    return parent


def resolve_spacing(value, font):
    """letter-spacing -> px Fraction; `normal`/None/0 for unset."""
    if value is None:
        return F(0)
    text = value.strip().lower()
    if text in ("", "normal"):
        return F(0)
    parts = _split_len(text)
    if parts is None:
        return F(0)
    n, unit = parts
    if unit in ("", "px"):
        return n
    if unit == "em":
        return n * font
    if unit == "%":
        return n * font / 100
    if unit in _ABS_FACTOR:
        return n * _ABS_FACTOR[unit]
    return F(0)


# ---------------------------------------------------------- transforms ---
class _Scale:
    __slots__ = ("factor", "crooked")

    def __init__(self, factor=F(1), crooked=False):
        self.factor = factor
        self.crooked = crooked


_FN = re.compile(r"([a-zA-Z]+)\s*\(([^)]*)\)")


def parse_transform(value):
    """Horizontal scale factor + crooked flag for a transform list.

    scale/matrix contribute their horizontal factor (abs); translate is
    neutral for widths. rotate/skew/matrix-shear/unknown functions set
    `crooked`, which makes the run ungradeable (PT05): rotated text does
    not have an axis-aligned box we can measure honestly.
    """
    out = _Scale()
    if not value or not value.strip():
        return out
    for fn in _FN.finditer(value):
        name = fn.group(1).lower()
        nums = _nums(fn.group(2))
        if nums is None:
            out.crooked = True
            continue
        if name == "translate":
            continue
        if name == "scale":
            out.factor *= abs(nums[0])
        elif name == "matrix":
            if len(nums) != 6:
                out.crooked = True
            elif nums[1] != 0 or nums[2] != 0:
                out.crooked = True          # shear present
            else:
                out.factor *= abs(nums[0])
        else:                                # rotate / skew* / unknown
            out.crooked = True
    return out


def _nums(text):
    out = []
    for part in text.replace(",", " ").split():
        try:
            out.append(F(Decimal(part)))
        except Exception:
            return None
    return out or None


# ------------------------------------------------------------ style props ---
def prop(attrs, name):
    """Presentation attribute, with inline style: winning per CSS cascade."""
    style = attrs.get("style")
    if style:
        for decl in style.split(";"):
            key, _, val = decl.partition(":")
            if key.strip().lower() == name:
                return val.strip()
    return attrs.get(name)


class RunBuffer:
    """One measured text run: segments joined unless re-anchored."""

    def __init__(self, line, font, declared, anchor, bad_anchor,
                 spacing, bold, scale, crooked, textpath, preserve):
        self.line = line
        self.font = font
        self.declared = declared
        self.anchor = anchor
        self.bad_anchor = bad_anchor
        self.spacing = spacing
        self.bold = bold
        self.scale = scale
        self.crooked = crooked
        self.textpath = textpath
        self.preserve = preserve
        self.x = None          # anchor coordinate, None until declared
        self.dx = F(0)
        self.parts = []
        self.text_length = None

    def set_x(self, value):
        if value is not None:
            self.x = value

    def add(self, text):
        self.parts.append(text)

    def text(self):
        raw = "".join(self.parts)
        if self.preserve:
            return raw
        return " ".join(raw.split())


class HeadlineParser(HTMLParser):
    """Collect per-<svg> runs with their inherited typography state.

    HTMLParser is deliberate: it tolerates the unclosed tags and entity
    soup of real exported SVG, which xml.etree refuses to parse. It also
    lower-cases every tag and attribute name, so this class only ever
    matches lowercase spellings (textpath, viewbox, textlength).
    One <svg> element -> one entry in self.svgs: [canvas_w, canvas_h, runs].
    """

    _STATE = ("font", "declared", "root", "anchor", "bad_anchor", "spacing",
              "bold", "scale", "crooked", "textpath", "preserve")

    def __init__(self, default_canvas):
        super().__init__(convert_charrefs=True)
        self.default_canvas = default_canvas
        self.svgs = []
        self.stack = []            # (tag, state tuple, owns_buf) frames
        self.buf = None
        self.font = F(16)
        self.declared = False
        self.root = DEFAULT_ROOT_FONT
        self.anchor = "start"
        self.bad_anchor = False
        self.spacing = F(0)
        self.bold = False
        self.scale = F(1)
        self.crooked = False
        self.textpath = False
        self.preserve = False

    # -- inheritance frames --------------------------------------------
    def _snapshot(self):
        return tuple(getattr(self, name) for name in self._STATE)

    def _restore(self, st):
        for name, val in zip(self._STATE, st):
            setattr(self, name, val)

    def _push(self, tag, owns_buf=False):
        self.stack.append((tag, self._snapshot(), owns_buf))

    def _pop_one(self):
        """Pop one frame, restoring its state; flush if it owned a run."""
        if not self.stack:
            return None, False
        tag, st, owns = self.stack.pop()
        self._restore(st)
        if owns:
            self._flush()
        return tag, owns

    def _apply(self, attrs):
        size = prop(attrs, "font-size")
        if size is not None:
            self.font = resolve_font_size(size, self.font, self.root)
            self.declared = True
        anch = prop(attrs, "text-anchor")
        if anch is not None and anch.strip():
            key = anch.strip().lower()
            if key in ANCHORS:
                self.anchor = key
                self.bad_anchor = False
            else:
                self.bad_anchor = True
        sp = prop(attrs, "letter-spacing")
        if sp is not None:
            self.spacing = resolve_spacing(sp, self.font)
        w = prop(attrs, "font-weight")
        if w is not None and w.strip():
            key = w.strip().lower()
            if key in ("bold", "bolder"):
                self.bold = True
            elif key in ("normal", "lighter"):
                self.bold = False
            else:
                n = parse_num(key)
                if n is not None:
                    self.bold = n >= 700
        tr = prop(attrs, "transform")
        if tr is not None:
            s = parse_transform(tr)
            self.scale = self.scale * s.factor
            if s.crooked:
                self.crooked = True
        if prop(attrs, "xml:space") == "preserve":
            self.preserve = True

    def _in_svg(self):
        return self.svgs[-1] if self.svgs else None

    # -- run lifecycle --------------------------------------------------
    def _flush(self):
        if self.buf is not None and self.buf.text() and self.svgs:
            self.svgs[-1][2].append(self.buf)
        self.buf = None

    def _open_svg(self, attrs):
        self._flush()
        self._push("svg")
        self._apply(attrs)
        self.root = self.font
        cw, ch = _canvas_of(attrs, self.default_canvas)
        self.svgs.append([cw, ch, []])

    def _close_svg(self):
        self._flush()
        while self.stack:
            tag, _ = self._pop_one()
            if tag == "svg":
                break

    def _new_run(self, tag, attrs, x):
        self._flush()
        self._push(tag, owns_buf=True)
        self._apply(attrs)
        self.buf = RunBuffer(self.getpos()[0], self.font, self.declared,
                             self.anchor, self.bad_anchor, self.spacing,
                             self.bold, self.scale, self.crooked,
                             self.textpath, self.preserve)
        if x is None:
            x = first_num(prop(attrs, "x"))
        self.buf.set_x(x)
        d = first_num(prop(attrs, "dx"))
        if d is not None:
            self.buf.dx = d
        tl = parse_num(prop(attrs, "textlength"))
        if tl is not None:
            self.buf.text_length = tl

    # -- HTMLParser hooks -----------------------------------------------
    def handle_starttag(self, tag, attrs):
        self._start(tag, dict(attrs), closed=False)

    def handle_startendtag(self, tag, attrs):
        self._start(tag, dict(attrs), closed=True)

    def _start(self, tag, d, closed):
        if tag == "svg":
            self._open_svg(d)
            if closed:
                self._close_svg()
            return
        if tag not in _TRACKED or self._in_svg() is None:
            return
        if tag == "textpath":
            self._push("textpath")
            self._apply(d)
            self.textpath = True
            if self.buf is not None:
                self.buf.textpath = True
            if closed:
                self._pop_one()
            return
        if tag == "text":
            self._new_run("text", d, None)
            if closed:
                self._pop_one()
            return
        if tag == "tspan":
            nx = first_num(prop(d, "x"))
            if nx is not None or self.buf is None:
                self._new_run("tspan", d, nx)
                if closed:
                    self._pop_one()
            else:
                self._push("tspan")
                self._apply(d)
                dd = first_num(prop(d, "dx"))
                if dd is not None:
                    self.buf.dx += dd
                tl = parse_num(prop(d, "textlength"))
                if tl is not None:
                    self.buf.text_length = tl
                if closed:
                    self._pop_one()
            return
        self._push(tag)
        self._apply(d)
        if closed:
            self._pop_one()

    def handle_endtag(self, tag):
        if tag == "svg":
            self._close_svg()
            return
        if tag not in _TRACKED:
            return
        for i in range(len(self.stack) - 1, -1, -1):
            st_tag, st, owns = self.stack[i]
            if st_tag == tag:
                del self.stack[i:]
                self._restore(st)
                if owns:
                    self._flush()
                return

    def handle_data(self, data):
        if self.buf is not None and data:
            self.buf.add(data)

    def close(self):
        super().close()
        self._flush()



# ------------------------------------------------------------ geometry ---
def _canvas_of(attrs, default):
    """(w, h) Fractions/None: viewBox wins, then width/height, then default."""
    vb = parse_list(attrs.get("viewbox"))
    if vb and len(vb) == 4:
        return vb[2], vb[3]
    w = parse_num(prop(attrs, "width"))
    h = parse_num(prop(attrs, "height"))
    if w is not None:
        return w, h
    if default:
        return F(default[0]), F(default[1]) if default[1] else None
    return None, None


def _fmt(fr):
    """Exact decimal for a Fraction; 2-decimal fallback for repeating."""
    num, den = fr.numerator, fr.denominator
    d = den
    k = 0
    while d % 2 == 0:
        d //= 2
        k += 1
    while d % 5 == 0:
        d //= 5
        k += 1
    if d != 1:
        return f"{float(fr):.2f}"
    scaled = abs(num) * 10 ** k // den
    s = str(scaled).rjust(k + 1, "0")
    if k == 0:
        # an integer: stripping zeros would turn 300 into 3
        out = s
    else:
        out = (s[:-k] + "." + s[-k:]).rstrip("0").rstrip(".")
    return ("-" if fr < 0 else "") + (out or "0")


class Finding:
    __slots__ = ("code", "severity", "location", "message", "detail")

    def __init__(self, code, location, message, detail=None):
        self.code = code
        self.severity = "error" if code in ERROR_LAWS else "warning"
        self.location = location
        self.message = message
        self.detail = detail if detail is not None else {}

    def to_dict(self):
        return {"code": self.code, "severity": self.severity,
                "location": self.location, "message": self.message,
                "detail": self.detail}


class Result:
    __slots__ = ("name", "index", "findings", "census")

    def __init__(self, name, index, findings, census):
        self.name = name
        self.index = index
        self.findings = findings
        self.census = census

    def to_dict(self):
        return {"file": self.name, "svg": self.index,
                "findings": [f.to_dict() for f in self.findings],
                "census": dict(self.census)}


def measure(buf, canvas_w, margin, min_size, min_ratio, bold_factor):
    """(findings, info) for one run; info carries the census flags."""
    text = buf.text()
    out = []
    if buf.bad_anchor:
        out.append(Finding(PT04, None,
                           "text-anchor not understood; treated as start"))
    if not buf.declared:
        out.append(Finding(PT03, None,
                           "no font-size in the run's ancestor chain; "
                           "assumed 16px"))
    if buf.crooked or buf.textpath:
        out.append(Finding(PT05, None,
                           "rotated/skewed/textPath geometry: box cannot "
                           "be measured honestly, run skipped"))
        return out, _RunInfo(False, False, False)
    n = len(text)
    est = estimate_width_em(text) * buf.font
    if buf.bold:
        est *= bold_factor
    est += buf.spacing * max(n - 1, 0)
    eff_font = buf.font * buf.scale
    heading = eff_font >= min_size
    info = _RunInfo(True, heading, False)
    if canvas_w is None or not heading:
        return out, info
    info = _RunInfo(True, heading, True)
    if buf.text_length is not None:
        if buf.text_length < est * min_ratio:
            out.append(Finding(
                PT02, None,
                "textLength squeezes %s%% of natural width"
                % _fmt(buf.text_length * 100 / est),
                {"text_length": _fmt(buf.text_length),
                 "natural": _fmt(est)}))
    width = (buf.text_length if buf.text_length is not None
             else est) * buf.scale
    if buf.x is None:
        # No anchor coordinate anywhere in the run: its horizontal placement
        # is unknown (exported banners often inherit a position we cannot
        # see). Assuming x=0 would flag every one of them, so the box is
        # sized in the census but not judged against the band.
        return out, info
    x0 = (buf.x + buf.dx) * buf.scale
    anchor = "start" if buf.bad_anchor else buf.anchor
    if anchor == "middle":
        left, right = x0 - width / 2, x0 + width / 2
    elif anchor == "end":
        left, right = x0 - width, x0
    else:
        left, right = x0, x0 + width
    band_l, band_r = canvas_w * margin, canvas_w * (1 - margin)
    over_r, over_l = right - band_r, band_l - left
    if over_r > 0 or over_l > 0:
        side = "right" if over_r >= over_l else "left"
        over = over_r if over_r >= over_l else over_l
        out.append(Finding(PT01, None,
                           "headline extends %spx past the safe band on "
                           "the %s edge" % (_fmt(over), side),
                           {"side": side, "overrun_px": _fmt(over),
                            "width_px": _fmt(width),
                            "left_px": _fmt(left), "right_px": _fmt(right),
                            "band_left": _fmt(band_l),
                            "band_right": _fmt(band_r)}))
        info.overflow = True
    return out, info


class _RunInfo:
    __slots__ = ("gradeable", "heading", "checked", "overflow")

    def __init__(self, gradeable, heading, checked, overflow=False):
        self.gradeable = gradeable
        self.heading = heading
        self.checked = checked
        self.overflow = overflow


# -------------------------------------------------------------- audit ---
def audit_text(name, markup, canvas=None, margin=F(1, 20), min_size=F(24),
               min_ratio=F(17, 20), bold_factor=F(21, 20),
               canvas_default=None):
    """Parse one document; one Result per <svg> element, in order."""
    p = HeadlineParser(canvas_default or canvas)
    p.feed(markup)
    p.close()
    results = []
    for idx, (cw, ch, runs) in enumerate(p.svgs, 1):
        findings = []
        census = {"text_runs": len(runs), "headings": 0, "checked": 0,
                  "overflows": 0, "ungradeable": 0}
        if cw is None:
            findings.append(Finding(PT06, "%s#svg%d" % (name, idx),
                                    "svg has no viewBox/width: nothing to "
                                    "measure against"))
        for buf in runs:
            fs, info = measure(buf, cw, margin, min_size, min_ratio,
                               bold_factor)
            for f in fs:
                f.location = "%s#svg%d:%d" % (name, idx, buf.line)
            findings.extend(fs)
            if info.heading:
                census["headings"] += 1
            if info.checked:
                census["checked"] += 1
            if info.overflow:
                census["overflows"] += 1
            if not info.gradeable:
                census["ungradeable"] += 1
        results.append(Result(name, idx, findings, census))
    return results


def audit_file(path, **opts):
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return audit_text(path, fh.read(), **opts)


def to_json(results, strict=False):
    findings = [f.to_dict() for r in results for f in r.findings]
    errors = sum(1 for f in findings if f["severity"] == "error")
    warnings = len(findings) - errors
    census = {"text_runs": 0, "headings": 0, "checked": 0, "overflows": 0,
              "ungradeable": 0}
    for r in results:
        for k in census:
            census[k] += r.census[k]
    doc = {"schema": SCHEMA, "tool": TOOL_NAME, "version": VERSION,
           "strict": strict, "svgs": len(results),
           "summary": {"files": len({r.name for r in results}),
                       "errors": errors, "warnings": warnings,
                       "strict_errors": errors + (warnings if strict else 0)},
           "census": census,
           "findings": findings,
           "results": [r.to_dict() for r in results]}
    return json.dumps(doc, indent=2, sort_keys=True) + "\n"


# ----------------------------------------------------------------- cli ---
_EXTS = (".svg", ".html", ".htm")


def _iter_inputs(paths):
    """Expand files/directories to a sorted, de-duplicated file list."""
    out = []
    for p in paths:
        if os.path.isdir(p):
            for root, dirs, files in os.walk(p):
                dirs.sort()
                for f in sorted(files):
                    if f.lower().endswith(_EXTS):
                        out.append(os.path.join(root, f))
        else:
            out.append(p)
    return out


def _num_opt(text, flag):
    n = parse_num(text) if text is not None else None
    if n is None:
        raise ValueError("%s wants a number, got %r" % (flag, text))
    return n


def main(argv=None):
    ap = argparse.ArgumentParser(prog=TOOL_NAME, description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="+", help="svg/html files or directories")
    ap.add_argument("--canvas", default=None,
                    help='fallback canvas "WxH" for svg without viewBox/width')
    ap.add_argument("--margin", default="0.05",
                    help="safe-band inset as a fraction of canvas width")
    ap.add_argument("--min-size", default="24",
                    help="px at/above which a run counts as a headline")
    ap.add_argument("--min-ratio", default="0.85",
                    help="smallest textLength/natural ratio tolerated")
    ap.add_argument("--bold-factor", default="1.05",
                    help="width multiplier for bold headlines")
    ap.add_argument("--json", action="store_true", help="machine-readable report")
    ap.add_argument("--quiet", action="store_true", help="no banner line")
    ap.add_argument("--strict", action="store_true",
                    help="warnings also fail the run")
    args = ap.parse_args(argv)

    try:
        canvas = None
        if args.canvas is not None:
            nums = parse_list(args.canvas.lower().replace("x", " "))
            if not nums or len(nums) != 2 or nums[0] <= 0 or nums[1] <= 0:
                raise ValueError('--canvas wants "WxH", got %r' % args.canvas)
            canvas = (nums[0], nums[1])
        margin = _num_opt(args.margin, "--margin")
        if margin < 0 or margin >= F(1, 2):
            raise ValueError("--margin must be in [0, 0.5)")
        min_size = _num_opt(args.min_size, "--min-size")
        min_ratio = _num_opt(args.min_ratio, "--min-ratio")
        if min_ratio <= 0 or min_ratio > 1:
            raise ValueError("--min-ratio must be in (0, 1]")
        bold_factor = _num_opt(args.bold_factor, "--bold-factor")
    except ValueError as exc:
        sys.stderr.write("%s: error: %s\n" % (TOOL_NAME, exc))
        return 2

    opts = dict(margin=margin, min_size=min_size, min_ratio=min_ratio,
                bold_factor=bold_factor, canvas_default=canvas)
    files = []
    for path in _iter_inputs(args.paths):
        if not os.path.isfile(path):
            sys.stderr.write("%s: error: %s not found\n" % (TOOL_NAME, path))
            return 2
        files.extend(audit_file(path, **opts))

    if args.json:
        sys.stdout.write(to_json(files, strict=args.strict))
    else:
        if not args.quiet:
            sys.stdout.write("%s v%s  %s  %d svg(s) from %d file(s)\n"
                             % (TOOL_NAME, VERSION, SCHEMA, len(files),
                                len({r.name for r in files})))
        for r in files:
            for f in r.findings:
                sys.stdout.write("%s  %s  %-7s  %s\n"
                                 % (f.location or r.name, f.code,
                                    f.severity, f.message))
        errs = sum(1 for r in files for f in r.findings
                   if f.severity == "error")
        warns = sum(len(r.findings) for r in files) - errs
        sys.stdout.write("%d error(s), %d warning(s)\n" % (errs, warns))

    bad = any(f.severity == "error" for r in files for f in r.findings)
    if args.strict:
        bad = bad or any(r.findings for r in files)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
