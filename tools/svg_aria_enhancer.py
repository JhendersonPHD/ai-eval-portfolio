#!/usr/bin/env python3
"""svg_aria_enhancer.py — static SVG-to-ARIA accessibility enhancer for portfolio HTML.

Scans a static HTML file for inline <svg>...</svg> blocks (document order),
audits each against the accessibility triad role="img" + <title> + <desc>,
and (in patch mode) upgrades missing pieces in place, emitting a patched
HTML document plus a concise diff report. Stdlib-only, zero CDN: input and
output are both plain HTML files.

Laws (pinned by test_svg_aria_enhancer_pins.py):
- SCHEMA l3-portfolio/svg-aria-enhancer/v1.
- SCAN: `<svg ...>...</svg>` blocks, non-greedy, document order; the FIRST
  `</svg>` wins (nested svg unsupported, disclosed); zero svg blocks ->
  rc=2 empty_html.
- AUDIT per svg: missing_role / missing_title / missing_desc violations.
- PATCH: role="img" is ADDED when absent and NEVER overwrites an existing
  role; <title> is inserted as the svg's FIRST child; <desc> follows it.
- TITLE source priority: (1) the svg's own aria-label attribute,
  (2) an associated <figcaption> — a <figure> block containing exactly one
  <svg> and one <figcaption>, (3) fallback "Chart {i}" (1-based document
  index). Figcaption/aria text = tag-stripped, entity-unescaped,
  whitespace-collapsed; re-escaped exactly once at insertion.
- DESC source: the associated figcaption (truncated to 240 chars + "…"
  when longer) else "<title-text> (auto description)" where title-text is
  the resolved / synthesized / existing-title text.
- ORDER + TOTALS: report lines in document order; the TOTAL line counts
  role/title/desc violations; patched_svgs == svgs with >= 1 violation.
- IDEMPOTENCE: patching patched output yields zero violations and is
  byte-identical.
- CLEAN PASSES THROUGH: an input with zero violations patches to a
  byte-identical document.
- rc: 0 default; --check gate 3 when violations >= 1 (0 when clean);
  2 across kinds bad_input / empty_html / io.
- MODES: stdout = diff report; --json = JSON payload only; --out writes
  the patched file atomically with the "wrote" receipt on STDERR (stdout
  stays report/JSON-pure); --check overrides --out (audit-only, no write);
  bare mode prints the report, then "--- patched html ---", then the
  patched document.
- DETERMINISM: byte-identical across runs. No /home literal (w100 law).

Search grounding (search_hub, 2026-12-21):
- svgvectorlab.com/guides/svg-accessibility/ — informative inline SVG
  should carry <title>/<desc> (aria-labelledby pattern, unique ids);
  screen-reader behaviour varies by embedding, test the final page.
- w3.org/WAI/standards-guidelines/act/implementations/axe-core/ and
  deque.com/blog/axe-updates-deque-releases-axe-core-3-5/ — axe rule
  svg-img-alt: an svg with img/graphics-document/graphics-symbol role
  needs a non-empty accessible name; role without a name fails.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/svg-aria-enhancer/v1"
DESC_CAP = 240
AUTO_SUFFIX = " (auto description)"
MARKER = "--- patched html ---"

SVG_RE = re.compile(r"<svg\b[^>]*>.*?</svg>", re.DOTALL)
FIGURE_RE = re.compile(r"<figure\b[^>]*>(.*?)</figure>", re.DOTALL)
FIGCAP_RE = re.compile(r"<figcaption\b[^>]*>(.*?)</figcaption>", re.DOTALL)
TITLE_IN_RE = re.compile(r"<title\b[^>]*>(.*?)</title>", re.DOTALL)
ID_RE = re.compile(r'(?:^|\s)id="([^"]*)"')
ARIA_RE = re.compile(r'\saria-label="([^"]*)"')
ROLE_RE = re.compile(r'\srole="')


def esc(s: str) -> str:
    return html.escape(s, quote=False)


def plain(s: str) -> str:
    """Figcaption/aria text -> plain text: strip tags, unescape entities,
    collapse whitespace."""
    t = re.sub(r"<[^>]+>", "", s)
    t = html.unescape(t)
    return re.sub(r"\s+", " ", t).strip()


def figcaption_for(doc: str, s: int, e: int):
    """Associated figcaption text for the svg spanning [s, e), or None.
    Law: a <figure> block containing exactly one <svg> and one
    <figcaption> owns that caption for that svg."""
    for fm in FIGURE_RE.finditer(doc):
        if fm.start() <= s and e <= fm.end():
            body = fm.group(1)
            if len(re.findall(r"<svg\b", body)) == 1 and "<figcaption" in body:
                cm = FIGCAP_RE.search(body)
                if cm:
                    return plain(cm.group(1))
    return None


def audit_patch(doc: str, do_patch: bool):
    """Return (patched_html, per_svg_records). Single pass, document order."""
    per: list[dict] = []
    counter = [0]

    def repl(m: "re.Match[str]") -> str:
        counter[0] += 1
        i = counter[0]
        block = m.group(0)
        gt = block.index(">")
        open_tag = block[: gt + 1]
        inner = block[gt + 1 : -len("</svg>")]
        id_m = ID_RE.search(open_tag)
        svg_id = id_m.group(1) if id_m else None
        has_role = ROLE_RE.search(open_tag) is not None
        has_title = re.search(r"<title\b", inner) is not None
        has_desc = re.search(r"<desc\b", inner) is not None
        fig = figcaption_for(doc, m.start(), m.end())
        aria_m = ARIA_RE.search(open_tag)

        violations: list[str] = []
        title_src = None
        desc_src = None
        new_open = open_tag
        inserts = ""

        if not has_role:
            violations.append("role")
            new_open = open_tag[:-1] + ' role="img">'

        title_text = ""
        if not has_title:
            violations.append("title")
            if aria_m and aria_m.group(1).strip():
                title_text, title_src = plain(aria_m.group(1)), "aria-label"
            elif fig:
                title_text, title_src = fig, "figcaption"
            else:
                title_text, title_src = f"Chart {i}", "fallback"
            inserts += "<title>" + esc(title_text) + "</title>"
        else:
            tm = TITLE_IN_RE.search(inner)
            title_text = plain(tm.group(1)) if tm else ""

        if not has_desc:
            violations.append("desc")
            if fig:
                d = fig if len(fig) <= DESC_CAP else fig[:DESC_CAP].rstrip() + "\u2026"
                desc_src = "figcaption"
            else:
                d = title_text + AUTO_SUFFIX
                desc_src = "auto"
            inserts += "<desc>" + esc(d) + "</desc>"

        per.append({
            "index": i, "id": svg_id, "violations": violations,
            "title_source": title_src, "desc_source": desc_src,
        })
        if not do_patch or not violations:
            return block
        return new_open + inserts + inner + "</svg>"

    return SVG_RE.sub(repl, doc), per


def report_lines(per: list[dict]) -> list[str]:
    out = []
    for r in per:
        head = f"svg #{r['index']} id={r['id'] or '-'}:"
        if not r["violations"]:
            out.append(head + " clean")
        else:
            marks = []
            for v in r["violations"]:
                if v == "role":
                    marks.append("+role")
                elif v == "title":
                    marks.append(f"+title({r['title_source']})")
                else:
                    marks.append(f"+desc({r['desc_source']})")
            out.append(head + " " + " ".join(marks))
    return out


def totals(per: list[dict]) -> dict:
    v = {"role": 0, "title": 0, "desc": 0}
    for r in per:
        for x in r["violations"]:
            v[x] += 1
    return {
        "role": v["role"], "title": v["title"], "desc": v["desc"],
        "total": v["role"] + v["title"] + v["desc"],
        "n_svgs": len(per),
        "patched_svgs": sum(1 for r in per if r["violations"]),
    }


def total_line(t: dict) -> str:
    return (f"TOTAL: {t['n_svgs']} svgs, {t['total']} violations "
            f"(role={t['role']} title={t['title']} desc={t['desc']}), "
            f"{t['patched_svgs']} patched")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="static SVG-to-ARIA accessibility enhancer (HTML->HTML)")
    ap.add_argument("input", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)

    if not args.input.is_file():
        print("bad_input: no such file", file=sys.stderr)
        return 2
    try:
        doc = args.input.read_text(encoding="utf-8")
    except OSError as e:
        print(f"io: {e}", file=sys.stderr)
        return 2

    patched, per = audit_patch(doc, do_patch=not args.check)
    if not per:
        print("empty_html: no <svg> blocks found", file=sys.stderr)
        return 2
    t = totals(per)

    if args.json:
        payload = {
            "schema": SCHEMA,
            "n_svgs": t["n_svgs"],
            "violations": {"role": t["role"], "title": t["title"], "desc": t["desc"]},
            "total_violations": t["total"],
            "patched_svgs": t["patched_svgs"],
            "per_svg": per,
            "bytes": len(patched.encode("utf-8")),
        }
        print(json.dumps(payload, ensure_ascii=False))
    else:
        for line in report_lines(per):
            print(line)
        print(total_line(t))
        if args.out is None and not args.check:
            print(MARKER)
            sys.stdout.write(patched)

    if args.out is not None and not args.check:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        tmp = args.out.with_suffix(args.out.suffix + ".tmp")
        tmp.write_text(patched, encoding="utf-8")
        tmp.replace(args.out)
        print(f"wrote {args.out} ({len(patched.encode('utf-8'))} bytes)",
              file=sys.stderr)

    return 3 if (args.check and t["total"] > 0) else 0


if __name__ == "__main__":
    raise SystemExit(main())
