"""svg_aria_label_chk.py - inline-SVG accessible-triple gate.

Pure stdlib, offline, deterministic. Every non-decorative inline ``<svg>``
must ship the accessible TRIPLE the portfolio charts rely on:

  1. a graphics ROLE      - img / graphics-document / graphics-symbol
                            (SVG-AAM, https://www.w3.org/TR/svg-aam-1.0/);
  2. a valid VIEWBOX      - four numbers, positive w/h, so the chart scales
                            instead of clipping (SVG 2 coords,
                            https://www.w3.org/TR/SVG/coords.html#ViewBoxAttribute);
  3. an accessible NAME   - ``aria-labelledby`` (resolvable), non-empty
                            ``aria-label``, or a non-empty ``<title>``;
                            accname precedence labelledby > label > title
                            (https://www.w3.org/TR/accname-1.2/).

Decorative SVGs (``aria-hidden="true"`` or ``role="presentation"/"none"``)
are EXEMPT from the triple but flagged when they contradict themselves:
hidden-but-named, or hidden-with-img-role (MDN img-role: the AT layer
resolves these inconsistently across browsers).

Two more laws that only bite in real charts:

  * ``role="img"`` BLACK-BOXES its descendants - browsers auto-apply
    ``presentation`` to every child (MDN, ARIA img role). Links, buttons
    or tabindex'd nodes inside therefore become unreachable: SA07.
  * a name source that EXISTS but resolves empty - whitespace ``aria-label``,
    ``<title></title>``, or ``aria-labelledby`` pointing at a missing or
    empty id - is NOT a name (SA05).

Difference from the sibling modules (stated, not implied):
``svg_a11y_attrs.py`` is the per-element A1-A8 audit with viewBox optional
under explicit width+height; ``scripts/svg_aria_label_audit_cli.py`` owns
the per-page census rollup. THIS module owns the CI GATE triple
(role AND viewbox AND name) with name-source precedence, optional id->text
resolution for labelledby, and a JSON-serializable report shaped like the
other ``*_chk`` modules (``findings`` sorted by (svg_index, code),
``counts``, ``ok`` gates errors only).

Known limit (documented, shared by the siblings): a quoted attribute value
containing a raw ``>`` inside the ``<svg`` opening tag truncates the tag
regex; real markup escapes it as ``&gt;``.

Codes:
  SA01_missing_role          error   informative svg with no role
  SA02_missing_viewbox       error   informative svg with no viewBox
  SA03_missing_name          error   informative svg with no name source
  SA04_bad_viewbox           error   viewBox not four numbers / w|h <= 0
  SA05_empty_or_dangling_name error  name source present but resolves empty
  SA06_decorative_conflict   warning decorative svg advertising a name / img
  SA07_img_blindbox          warning role=img with focusable descendants
  SA08_invalid_role          error   role value not in the SVG-AAM set
"""
from __future__ import annotations

import html as _html
import re
from html.parser import HTMLParser

SCHEMA = "l3-portfolio/svg-aria-label-chk/v1"

__all__ = [
    "SCHEMA", "GRAPHIC_ROLES", "VALID_ROLES", "ERROR_CODES",
    "SA_MISSING_ROLE", "SA_MISSING_VIEWBOX", "SA_MISSING_NAME",
    "SA_BAD_VIEWBOX", "SA_EMPTY_NAME", "SA_DECOR_CONFLICT",
    "SA_IMG_BLINDBOX", "SA_INVALID_ROLE",
    "scan_svgs", "collect_id_texts", "check_svgs", "check_html",
    "format_findings",
]

GRAPHIC_ROLES = frozenset({"img", "graphics-document", "graphics-symbol"})
DECORATIVE_ROLES = frozenset({"presentation", "none"})
# SVG-AAM maps exactly these roles onto <svg>; marquee is valid-but-rare.
VALID_ROLES = GRAPHIC_ROLES | DECORATIVE_ROLES | frozenset({"marquee"})

SA_MISSING_ROLE = "SA01_missing_role"
SA_MISSING_VIEWBOX = "SA02_missing_viewbox"
SA_MISSING_NAME = "SA03_missing_name"
SA_BAD_VIEWBOX = "SA04_bad_viewbox"
SA_EMPTY_NAME = "SA05_empty_or_dangling_name"
SA_DECOR_CONFLICT = "SA06_decorative_conflict"
SA_IMG_BLINDBOX = "SA07_img_blindbox"
SA_INVALID_ROLE = "SA08_invalid_role"

SEVERITY = {
    SA_MISSING_ROLE: "error",
    SA_MISSING_VIEWBOX: "error",
    SA_MISSING_NAME: "error",
    SA_BAD_VIEWBOX: "error",
    SA_EMPTY_NAME: "error",
    SA_INVALID_ROLE: "error",
    SA_DECOR_CONFLICT: "warning",
    SA_IMG_BLINDBOX: "warning",
}
ERROR_CODES = frozenset(c for c, s in SEVERITY.items() if s == "error")

_TAG_RE = re.compile(r"<svg\b[^>]*>", re.IGNORECASE)
_SVG_SCAN_RE = re.compile(r"<svg\b[^>]*>|</svg\s*>", re.IGNORECASE)
_ATTR_RE = re.compile(r"""([A-Za-z_:][-A-Za-z0-9_:.]*)\s*=\s*"""
                      r"""("([^"]*)"|'([^']*)')""")
_NUM_RE = re.compile(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?", re.ASCII)
_TITLE_RE = re.compile(
    r"<title\b[^>]*>(.*?)</title\s*>", re.IGNORECASE | re.DOTALL)
_NESTED_SVG_RE = re.compile(
    r"<svg\b.*?</svg\s*>", re.IGNORECASE | re.DOTALL)
_INTERACTIVE_RES = (
    re.compile(r"<a\b[^>]*\bhref\s*=", re.IGNORECASE),
    re.compile(r"\btabindex\s*=", re.IGNORECASE),
    re.compile(r"\bon(?:click|keydown|keyup|focus)\s*=", re.IGNORECASE),
    re.compile(r"""focusable\s*=\s*["']?\s*true""", re.IGNORECASE),
)


def _split_tag(raw: str) -> dict[str, str]:
    """Attribute dict of one opening tag; names lower-cased."""
    attrs: dict[str, str] = {}
    for m in _ATTR_RE.finditer(raw):
        value = m.group(3) if m.group(3) is not None else (m.group(4) or "")
        attrs[m.group(1).lower()] = value
    return attrs


def scan_svgs(markup: str) -> list[dict]:
    """Every ``<svg>`` block in document order.

    Each record: ``{index, line, attrs, inner, self_closed}``. Nested
    ``<svg>`` roots are yielded as their own records as well; ``inner`` of
    the outer still contains the nested block (the accname ``<title>``
    lookup strips it, the blindbox scan does not).
    """
    records: list[dict] = []
    pos = 0
    index = 0
    while True:
        m = _TAG_RE.search(markup, pos)
        if m is None:
            return records
        raw = m.group(0)
        attrs = _split_tag(raw)
        line = markup.count("\n", 0, m.start()) + 1
        if raw.rstrip().endswith("/>"):
            records.append({"index": index, "line": line, "attrs": attrs,
                            "inner": "", "self_closed": True})
            pos = m.end()
            index += 1
            continue
        depth = 1
        inner_end = len(markup)
        for sm in _SVG_SCAN_RE.finditer(markup, m.end()):
            if sm.group(0).lstrip().lower().startswith("</"):
                depth -= 1
                if depth == 0:
                    inner_end = sm.start()
                    break
            elif not sm.group(0).rstrip().endswith("/>"):
                depth += 1
        records.append({"index": index, "line": line, "attrs": attrs,
                        "inner": markup[m.end():inner_end],
                        "self_closed": False})
        pos = m.end()  # nested svgs get picked up by the outer loop too
        index += 1


def _strip_nested(inner: str) -> str:
    """Remove nested ``<svg>...</svg>`` blocks (a child svg's <title>
    names the CHILD, never the outer element)."""
    prev = None
    while prev != inner:
        prev = inner
        inner = _NESTED_SVG_RE.sub("", inner)
    return inner


def _title_text(inner: str) -> tuple[bool, str]:
    """(a <title> element exists, its normalized text) - first title in
    document order, tags stripped, entities unescaped."""
    bare = _strip_nested(inner)
    m = _TITLE_RE.search(bare)
    if m is None:
        return False, ""
    text = re.sub(r"<[^>]+>", " ", m.group(1))
    return True, " ".join(_html.unescape(text).split())


def _viewbox_error(viewbox: str) -> str | None:
    tokens = [t for t in re.split(r"[,\s]+", viewbox.strip()) if t]
    if len(tokens) != 4:
        return f"viewBox is not four numbers: {viewbox!r}"
    nums = []
    for t in tokens:
        if _NUM_RE.fullmatch(t) is None:
            return f"viewBox is not four numbers: {viewbox!r}"
        nums.append(float(t))
    _min_x, _min_y, width, height = nums
    if width < 0 or height < 0:
        return f"viewBox has negative size: {viewbox!r}"
    if width == 0 or height == 0:
        return f"viewBox has zero size: {viewbox!r}"
    return None


def _resolve_name(attrs: dict[str, str], inner: str,
                  page_ids: dict[str, str] | None
                  ) -> tuple[str, str, str]:
    """Accname precedence: aria-labelledby > aria-label > <title>.

    Returns ``(source, detail, kind)`` where source is one of
    labelledby/label/title/none and kind one of
    ok/empty/dangling/unresolved/absent.
    """
    refs = (attrs.get("aria-labelledby") or "").split()
    if refs:
        if page_ids is None:
            return "labelledby", "trusted without page id map", "unresolved"
        missing = [r for r in refs if r not in page_ids]
        if missing:
            return "labelledby", "dangling id: " + ", ".join(missing), \
                "dangling"
        joined = " ".join(page_ids[r] for r in refs).strip()
        if not joined:
            return "labelledby", "referenced ids resolve to empty text", \
                "empty"
        return "labelledby", joined, "ok"
    if "aria-label" in attrs:
        text = " ".join(_html.unescape(attrs["aria-label"]).split())
        if text:
            return "label", text, "ok"
        return "label", "aria-label is empty/whitespace", "empty"
    present, text = _title_text(inner)
    if present:
        if text:
            return "title", text, "ok"
        return "title", "<title> element is empty", "empty"
    return "none", "no aria-labelledby/aria-label/<title>", "absent"


def _has_interactive(inner: str) -> str | None:
    for rx in _INTERACTIVE_RES:
        if rx.search(inner):
            return rx.pattern
    return None


def _classify(attrs: dict[str, str]) -> str:
    hidden = (attrs.get("aria-hidden") or "").strip().lower() == "true"
    role = (attrs.get("role") or "").strip().lower()
    return "decorative" if (hidden or role in DECORATIVE_ROLES) \
        else "informative"


def check_svgs(markup: str, *, page_ids: dict[str, str] | None = None,
               require_viewbox: bool = True,
               source: str = "<inline>") -> dict:
    """Gate every ``<svg>`` in ``markup``; JSON-serializable report.

    ``page_ids`` maps element id -> visible text for aria-labelledby
    resolution (None = trust any labelledby reference). ``ok`` is
    errors-only; warnings are recorded but never fail the gate.
    """
    findings: list[dict] = []
    census: list[dict] = []

    def add(rec, code, message):
        findings.append({
            "code": code,
            "severity": SEVERITY[code],
            "svg_index": rec["index"],
            "line": rec["line"],
            "classification": classification,
            "message": message,
            "source": source,
        })

    for rec in scan_svgs(markup):
        attrs = rec["attrs"]
        role_raw = (attrs.get("role") or "").strip()
        role = role_raw.lower()
        classification = _classify(attrs)
        vb_raw = attrs.get("viewbox")
        hidden = (attrs.get("aria-hidden") or "").strip().lower() == "true"
        name_source, name_detail, name_kind = _resolve_name(
            attrs, rec["inner"], page_ids)
        census.append({
            "index": rec["index"], "line": rec["line"],
            "classification": classification,
            "role": role or None,
            "viewbox": vb_raw,
            "name_source": name_source,
        })
        vb_problem = _viewbox_error(vb_raw) if vb_raw is not None else None
        if vb_problem:
            add(rec, SA_BAD_VIEWBOX, vb_problem)

        if classification == "decorative":
            if role and role not in VALID_ROLES:
                add(rec, SA_INVALID_ROLE,
                    f"role={role_raw!r} is not an SVG-AAM role "
                    "(img/graphics-document/graphics-symbol/"
                    "presentation/none/marquee)")
            advertises = (name_source != "none"
                          and name_kind in ("ok", "unresolved"))
            if advertises or (hidden and role in GRAPHIC_ROLES):
                add(rec, SA_DECOR_CONFLICT,
                    "decorative svg advertises a name/role: "
                    + (f"role={role_raw!r}" if role in GRAPHIC_ROLES
                       else f"{name_source} -> {name_detail!r}"))
            continue

        # informative: the triple
        if not role:
            add(rec, SA_MISSING_ROLE,
                "non-decorative svg has no role; add role=\"img\" (or "
                "graphics-document when children must stay reachable)")
        elif role not in VALID_ROLES:
            add(rec, SA_INVALID_ROLE,
                f"role={role_raw!r} is not an SVG-AAM role "
                "(img/graphics-document/graphics-symbol/"
                "presentation/none/marquee)")
        if require_viewbox and vb_raw is None:
            add(rec, SA_MISSING_VIEWBOX,
                "non-decorative svg has no viewBox; the chart cannot "
                "scale and clips instead")
        if name_kind == "absent":
            add(rec, SA_MISSING_NAME,
                "non-decorative svg has no accessible name "
                "(aria-labelledby / aria-label / non-empty <title>)")
        elif name_kind in ("empty", "dangling"):
            add(rec, SA_EMPTY_NAME,
                f"name source {name_source!r} announces nothing: "
                + name_detail)
        elif role == "img":
            hit = _has_interactive(rec["inner"])
            if hit:
                add(rec, SA_IMG_BLINDBOX,
                    "role=\"img\" forces descendants to presentation; "
                    "focusable/interactive child is unreachable "
                    "(use graphics-document or move the control out)")

    findings.sort(key=lambda f: (f["svg_index"], f["code"]))
    errors = sum(1 for f in findings if f["severity"] == "error")
    warnings = len(findings) - errors
    return {
        "schema": SCHEMA,
        "source": source,
        "svgs": len(census),
        "informative": sum(1 for c in census
                           if c["classification"] == "informative"),
        "decorative": sum(1 for c in census
                          if c["classification"] == "decorative"),
        "census": census,
        "findings": findings,
        "counts": {"svgs": len(census), "errors": errors,
                   "warnings": warnings},
        "ok": errors == 0,
    }


class _IdTextCollector(HTMLParser):
    """id -> concatenated descendant text, whitespace-normalized."""

    VOID = frozenset({"area", "base", "br", "col", "embed", "hr", "img",
                      "input", "link", "meta", "param", "source", "track",
                      "wbr"})

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.texts: dict[str, str] = {}
        self._stack: list[list] = []

    def _record(self, elem_id: str | None, chunks: list) -> None:
        if elem_id is None:
            return
        text = " ".join("".join(chunks).split())
        if elem_id in self.texts:
            self.texts[elem_id] = (self.texts[elem_id] + " " + text).strip()
        else:
            self.texts[elem_id] = text

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        eid = a.get("id")
        if tag in self.VOID:
            if eid is not None:
                self.texts.setdefault(eid, "")
            return
        self._stack.append([eid, []])

    def handle_startendtag(self, tag, attrs):
        eid = dict(attrs).get("id")
        if eid is not None:
            self.texts.setdefault(eid, "")

    def handle_endtag(self, tag):
        if self._stack:
            frame = self._stack.pop()
            self._record(frame[0], frame[1])
            # descendant text belongs to ancestor ids too (accname law)
            if self._stack:
                self._stack[-1][1].extend(frame[1])

    def handle_data(self, data):
        if self._stack:
            self._stack[-1][1].append(data)

    def close(self):
        super().close()
        while self._stack:
            frame = self._stack.pop()
            self._record(frame[0], frame[1])


def collect_id_texts(html: str) -> dict[str, str]:
    """Page-level id -> text map for aria-labelledby resolution."""
    collector = _IdTextCollector()
    collector.feed(html)
    collector.close()
    return collector.texts


def _blank(m: "re.Match[str]") -> str:
    return "\n" * m.group(0).count("\n")


_BLANK_BLOCK_RE = re.compile(
    r"<(script|style)\b[^>]*>.*?</\1\s*>", re.IGNORECASE | re.DOTALL)


def check_html(html: str, *, require_viewbox: bool = True,
               source: str = "<page>") -> dict:
    """check_svgs over a full HTML page with labelledby auto-resolution.

    ``<script>``/``<style>`` bodies are blanked (newlines preserved so
    line numbers stay true) first: an ``<svg ...>`` inside a JS template
    string is not an inline SVG until the script runs.
    """
    markup = _BLANK_BLOCK_RE.sub(_blank, html)
    return check_svgs(markup, page_ids=collect_id_texts(markup),
                      require_viewbox=require_viewbox, source=source)


def format_findings(report: dict) -> list[str]:
    """One line per finding, in report order (CI log shape)."""
    return [
        f"svg#{f['svg_index']} L{f['line']} {f['code']} [{f['severity']}] "
        f"{f['message']}"
        for f in report["findings"]
    ]
