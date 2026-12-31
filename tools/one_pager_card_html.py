#!/usr/bin/env python3
"""one_pager_card_html.py — printable portfolio one-pager case-study card (JSON -> HTML).

Schema: l3-portfolio/one-pager-card/v1

    {
      "schema": "l3-portfolio/one-pager-card/v1",
      "title": "Project title",
      "subtitle": "one-line hook",              # optional string
      "impact": [                                # 3..5 rows, input order
        {"label": "P95 latency", "value": "120 -> 69.6 ms", "note": "optional"}
      ],
      "summary": "plain-English paragraph",      # required
      "stack": ["python", "vllm"],               # optional list[str] chips
      "links": [{"label": "Repo", "href": "https://..."}]  # optional
    }

Emits ONE single-file obsidian-editorial HTML DOCUMENT: the house dark
palette (same hex family as site/eval-tier-cards.html — bg #070b13, card
#101828, obsidian accent #a882ff), inline <style> only, zero external CDN,
zero JavaScript, and @media print styles (print-color-adjust: exact,
one-page max-width) so a recruiter can print it as a crisp one-pager.

Laws (all fail-closed with rc 2 and a pinned kind on stderr):

  SCHEMA      spec must be a dict with schema == l3-portfolio/one-pager-card/v1.
  TITLE       non-empty string (or --title override). SUBTITLE optional string.
  IMPACT-COUNT 3..5 rows inclusive (boundary-exact: 2 and 6 fail).
  IMPACT-ORDER rows render in INPUT order, never sorted.
  IMPACT-ROW  label/value required non-empty strings; note optional string.
  SUMMARY     required non-empty string (the plain-English paragraph).
  STACK       optional list[str]; every entry non-empty -> chips.
  LINKS       optional list[{label, href}]; HREF law: must start with
              "http://", "https://", or "#"; external links get rel="noopener".
  ESCAPE      &, <, > (and " in attributes) escaped in every text node.
  ACCESSIBILITY  doctype + lang="en" + charset + <main> + <h1>; impact rows are
              a <table> with <caption> and <th scope="row"> headwords.
  PRINT       @media print block + print-color-adjust: exact + one-page
              max-width, all inside the single inline <style>.
  NO-JS       output contains zero "<script".
  DETERMINISM same input -> byte-identical output (no timestamps/randomness).
  rc          0 success; 2 usage / bad-spec-json / first fail-closed violation.

Printed-page note: the card is one viewport-width column (max 46rem on
screen; 100% on print) so a browser Print -> Save-as-PDF yields a single
clean page for 3..5 impact rows; long summaries may spill to page 2.
"""

from __future__ import annotations

import json
import sys

SCHEMA = "l3-portfolio/one-pager-card/v1"

MIN_IMPACT = 3
MAX_IMPACT = 5

# --- house palette (pinned, obsidian-editorial family) -----------------------
C_BG = "#070b13"
C_CARD = "#101828"
C_CARD_HI = "#142033"
C_LINE = "rgba(148, 163, 184, 0.16)"
C_TEXT = "#e6edf7"
C_MUTED = "#93a4bc"
C_DIM = "#64748b"
C_OBSIDIAN = "#a882ff"
C_OBSIDIAN_SOFT = "rgba(168, 130, 255, 0.13)"

STYLE = (
    ":root{--bg:%(bg)s;--card:%(card)s;--card-hi:%(card_hi)s;--line:%(line)s;"
    "--text:%(text)s;--muted:%(muted)s;--dim:%(dim)s;--obsidian:%(obsidian)s;"
    "--obsidian-soft:%(obsidian_soft)s}"
    "*{box-sizing:border-box}"
    "body{margin:0;background:var(--bg);color:var(--text);"
    "font-family:Georgia,'Times New Roman',serif;line-height:1.55}"
    ".opc{max-width:46rem;margin:0 auto;padding:2rem 1.25rem;"
    "background:var(--card);border:1px solid var(--line);border-radius:12px;"
    "margin-top:2rem;margin-bottom:2rem}"
    ".opc h1{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;"
    "font-size:1.45rem;letter-spacing:0.02em;color:var(--obsidian);margin:0 0 0.4rem}"
    ".opc-sub{color:var(--muted);font-size:1.02rem;margin:0 0 1.2rem;font-style:italic}"
    ".opc-impact{width:100%%;border-collapse:collapse;margin:0 0 1.2rem;"
    "font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:0.92rem}"
    ".opc-impact caption{text-align:left;color:var(--dim);text-transform:uppercase;"
    "letter-spacing:0.08em;font-size:0.72rem;padding-bottom:0.4rem}"
    ".opc-impact th{text-align:left;color:var(--obsidian);padding:0.45rem 0.6rem;"
    "border-bottom:1px solid var(--line);white-space:nowrap;font-weight:600}"
    ".opc-impact td{padding:0.45rem 0.6rem;border-bottom:1px solid var(--line);color:var(--text)}"
    ".opc-impact td.opc-note{color:var(--muted);font-size:0.82rem}"
    ".opc-summary{background:var(--obsidian-soft);border-left:3px solid var(--obsidian);"
    "padding:0.8rem 1rem;border-radius:0 8px 8px 0;margin:0 0 1.2rem}"
    ".opc-stack{list-style:none;display:flex;flex-wrap:wrap;gap:0.4rem;padding:0;margin:0 0 1.2rem}"
    ".opc-stack li{background:var(--card-hi);border:1px solid var(--line);color:var(--muted);"
    "border-radius:999px;padding:0.15rem 0.7rem;font-size:0.78rem;"
    "font-family:ui-monospace,SFMono-Regular,Menlo,monospace}"
    ".opc-links a{color:var(--obsidian);margin-right:1rem;font-size:0.92rem}"
    "@media print{body{background:#fff;color:#111}.opc{max-width:100%%;margin:0;"
    "border:none;background:#fff;-webkit-print-color-adjust:exact;print-color-adjust:exact}"
    ".opc h1{color:#4c1d95}.opc-sub,.opc-impact td.opc-note{color:#444}"
    ".opc-impact th{color:#4c1d95}.opc-impact td,.opc-impact th{border-color:#ccc}"
    ".opc-summary{background:#f3eefe;border-color:#4c1d95;color:#111}"
    ".opc-stack li{background:#f3eefe;border-color:#ccc;color:#333}"
    ".opc-links a{color:#4c1d95}}"
) % {
    "bg": C_BG, "card": C_CARD, "card_hi": C_CARD_HI, "line": C_LINE,
    "text": C_TEXT, "muted": C_MUTED, "dim": C_DIM,
    "obsidian": C_OBSIDIAN, "obsidian_soft": C_OBSIDIAN_SOFT,
}


class Fail(Exception):
    """Fail-closed validation error carrying a pinned kind name."""

    def __init__(self, kind: str) -> None:
        super().__init__(kind)
        self.kind = kind


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def esc_attr(s: str) -> str:
    return esc(s).replace('"', "&quot;")


def _nonempty_str(v: object, kind: str) -> str:
    if not isinstance(v, str) or not v.strip():
        raise Fail(kind)
    return v.strip()


def validate(spec: object, title_override: str | None) -> dict:
    """Return the validated document dict."""
    if not isinstance(spec, dict):
        raise Fail("bad-schema")
    if spec.get("schema") != SCHEMA:
        raise Fail("bad-schema")
    title = title_override if title_override is not None else spec.get("title")
    doc_title = _nonempty_str(title, "bad-title")
    subtitle = spec.get("subtitle")
    if subtitle is not None and not isinstance(subtitle, str):
        raise Fail("bad-subtitle")
    summary = _nonempty_str(spec.get("summary"), "bad-summary")
    impact = spec.get("impact")
    if not isinstance(impact, list):
        raise Fail("bad-impact")
    if not (MIN_IMPACT <= len(impact) <= MAX_IMPACT):
        raise Fail("impact-count")
    rows: list[dict] = []
    for m in impact:
        if not isinstance(m, dict):
            raise Fail("bad-entry")
        row = {
            "label": _nonempty_str(m.get("label"), "bad-label"),
            "value": _nonempty_str(m.get("value"), "bad-value"),
        }
        note = m.get("note")
        if note is not None:
            if not isinstance(note, str):
                raise Fail("bad-note")
            note = note.strip()
        row["note"] = note or ""
        rows.append(row)
    stack = spec.get("stack")
    if stack is not None:
        if not isinstance(stack, list) or not all(
            isinstance(x, str) and x.strip() for x in stack
        ):
            raise Fail("bad-stack")
        stack = [x.strip() for x in stack]
    links = spec.get("links")
    if links is not None:
        if not isinstance(links, list):
            raise Fail("bad-links")
        out_links: list[dict] = []
        for lk in links:
            if not isinstance(lk, dict):
                raise Fail("bad-link-entry")
            label = _nonempty_str(lk.get("label"), "bad-link-label")
            href = lk.get("href")
            if not isinstance(href, str) or not href.strip():
                raise Fail("bad-href")
            href = href.strip()
            if not (href.startswith("http://") or href.startswith("https://") or href.startswith("#")):
                raise Fail("bad-href")
            out_links.append({"label": label, "href": href})
        links = out_links
    return {
        "title": doc_title,
        "subtitle": (subtitle.strip() if subtitle else ""),
        "summary": summary,
        "impact": rows,
        "stack": stack or [],
        "links": links or [],
    }


def render(spec: object, title_override: str | None = None) -> tuple[str, dict]:
    """Return (html_text, payload). Raises Fail(kind) on the first violation."""
    doc = validate(spec, title_override)
    lines: list[str] = []
    lines.append("<!doctype html>")
    lines.append('<html lang="en">')
    lines.append("<head>")
    lines.append('<meta charset="utf-8">')
    lines.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    lines.append("<title>%s</title>" % esc(doc["title"]))
    lines.append("<style>%s</style>" % STYLE)
    lines.append("</head>")
    lines.append("<body>")
    lines.append('<main class="opc">')
    lines.append("<h1>%s</h1>" % esc(doc["title"]))
    if doc["subtitle"]:
        lines.append('<p class="opc-sub">%s</p>' % esc(doc["subtitle"]))
    lines.append('<table class="opc-impact">')
    lines.append("<caption>Impact</caption>")
    lines.append("<tbody>")
    for r in doc["impact"]:
        lines.append(
            "<tr><th scope=\"row\">%s</th><td>%s</td>"
            '<td class="opc-note">%s</td></tr>'
            % (esc(r["label"]), esc(r["value"]), esc(r["note"]))
        )
    lines.append("</tbody>")
    lines.append("</table>")
    lines.append('<p class="opc-summary">%s</p>' % esc(doc["summary"]))
    if doc["stack"]:
        lines.append('<ul class="opc-stack">')
        for s in doc["stack"]:
            lines.append("<li>%s</li>" % esc(s))
        lines.append("</ul>")
    if doc["links"]:
        lines.append('<nav class="opc-links">')
        for lk in doc["links"]:
            rel = ' rel="noopener"' if lk["href"].startswith("http") else ""
            lines.append('<a href="%s"%s>%s</a>' % (esc_attr(lk["href"]), rel, esc(lk["label"])))
        lines.append("</nav>")
    lines.append("</main>")
    lines.append("</body>")
    lines.append("</html>")
    out = "\n".join(lines) + "\n"

    payload = {
        "schema": SCHEMA,
        "title": doc["title"],
        "impact_rows": len(doc["impact"]),
        "stack": doc["stack"],
        "links": doc["links"],
        "bytes": len(out.encode("utf-8")),
    }
    return out, payload


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    title_override: str | None = None
    as_json = False
    pos: list[str] = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--json":
            as_json = True
            i += 1
        elif a == "--title" and i + 1 < len(argv):
            title_override = argv[i + 1]
            i += 2
        else:
            pos.append(a)
            i += 1
    if len(pos) != 1:
        print("usage: one_pager_card_html.py <spec.json> [--json] [--title T]", file=sys.stderr)
        return 2
    try:
        with open(pos[0], encoding="utf-8") as fh:
            spec = json.load(fh)
    except (OSError, json.JSONDecodeError):
        print("one_pager_card_html: bad-spec-json", file=sys.stderr)
        return 2
    try:
        out, payload = render(spec, title_override)
    except Fail as f:
        print("one_pager_card_html: %s" % f.kind, file=sys.stderr)
        return 2
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        sys.stdout.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())