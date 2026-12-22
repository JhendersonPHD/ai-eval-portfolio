"""Role-targeted AI Eval portfolio reading-order card generator (W320).

Pure-stdlib CLI: reads a reading-order spec (JSON), validates it against the
live site tree, and renders ONE dark-theme printable HTML deep-dive link card
per role (ai-eval / red-team / agent-infra). Every card is an ordered
reading list: rank, kind chip (index | case-study | video), title, the
one-line "why read it", and a resolvable href into ``site/``.

Schema: ``l3-portfolio/reading-order-card/v1`` (machine payload with
``--json``). Exit codes: 0 clean, 2 findings.

Finding kinds: ``broken_href`` (spec href does not resolve under the site
tree), ``rank_gap`` (ranks are not exactly 1..N per role), ``missing_field``
(role/title/tagline empty, or entry title/why empty), ``bad_kind`` (entry
kind outside {index, case-study, video}), ``air_gap`` (glassthorn/adult/nsfw
token in any rendered text), ``empty_role`` (role with zero entries).

Print law: every card carries an ``@media print`` block and
``print-color-adjust: exact`` so the dark theme survives paper (the site's
own check_print_css.py family pins @media print presence).

Usage:
    python3 scripts/reading_order_card.py --spec fixtures/reading-order-cards.json
    python3 scripts/reading_order_card.py --spec ... --out runs/reading-order-cards --role ai-eval
    python3 scripts/reading_order_card.py --spec ... --json
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

SCHEMA = "l3-portfolio/reading-order-card/v1"
SPEC_SCHEMA = "l3-portfolio/reading-order-card-spec/v1"
REPO = Path(__file__).resolve().parent.parent
DEFAULT_SPEC = REPO / "fixtures" / "reading-order-cards.json"
DEFAULT_OUT = REPO / "runs" / "reading-order-cards"
HREF_PREFIX = "../../site/"  # cards live in runs/reading-order-cards/
KINDS = ("index", "case-study", "video")
AIR_GAP_TOKENS = ("glassthorn", "adult", "nsfw")

DARK_BG = "#07090e"
DARK_FG = "#e6edf7"
ACCENT = "#7dd3fc"


def _load_spec(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text())


def validate(spec: Dict[str, Any]) -> List[Dict[str, str]]:
    """Return findings (kind + detail). Fail-closed: every rule fires."""
    findings: List[Dict[str, str]] = []
    if spec.get("schema") != SPEC_SCHEMA:
        findings.append({"kind": "missing_field", "detail": f"spec schema != {SPEC_SCHEMA}"})
    roles = spec.get("roles")
    if not isinstance(roles, list) or not roles:
        findings.append({"kind": "missing_field", "detail": "spec roles missing/empty"})
        return findings
    base = REPO / spec.get("site", "site")
    for role in roles:
        name = role.get("role", "?")
        if not role.get("title") or not role.get("tagline"):
            findings.append({"kind": "missing_field", "detail": f"{name}: title/tagline empty"})
        entries = role.get("entries") or []
        if not entries:
            findings.append({"kind": "empty_role", "detail": f"{name}: zero entries"})
            continue
        ranks = sorted(e.get("rank", 0) for e in entries)
        if ranks != list(range(1, len(entries) + 1)):
            findings.append({"kind": "rank_gap", "detail": f"{name}: ranks {ranks} != 1..{len(entries)}"})
        for e in entries:
            rank = e.get("rank", 0)
            if not e.get("title") or not e.get("why"):
                findings.append({"kind": "missing_field", "detail": f"{name}#{rank}: title/why empty"})
            kind = e.get("kind")
            if kind not in KINDS:
                findings.append({"kind": "bad_kind", "detail": f"{name}#{rank}: kind {kind!r}"})
            href = e.get("href", "")
            if not (base / href).is_file():
                findings.append({"kind": "broken_href", "detail": f"{name}#{rank}: {href}"})
            blob = f"{e.get('title','')} {e.get('why','')}".lower()
            for tok in AIR_GAP_TOKENS:
                if tok in blob:
                    findings.append({"kind": "air_gap", "detail": f"{name}#{rank}: {tok}"})
    return findings


def render_card(role: Dict[str, Any]) -> str:
    name = html.escape(role["role"])
    title = html.escape(role["title"])
    tagline = html.escape(role["tagline"])
    rows = []
    for e in sorted(role["entries"], key=lambda x: x["rank"]):
        rows.append(
            f'      <li class="ro-entry">\n'
            f'        <span class="ro-rank">{e["rank"]}</span>\n'
            f'        <span class="ro-kind" data-kind="{html.escape(e["kind"])}">{html.escape(e["kind"])}</span>\n'
            f'        <a class="ro-title" href="{HREF_PREFIX}{html.escape(e["href"])}">{html.escape(e["title"])}</a>\n'
            f'        <p class="ro-why">{html.escape(e["why"])}</p>\n'
            f"      </li>"
        )
    body = "\n".join(rows)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} — jonathonhendersonphd.com reading order</title>
<style>
:root {{ color-scheme: dark; }}
body {{
  margin: 0 auto; max-width: 860px; padding: 32px 24px 48px;
  background: {DARK_BG}; color: {DARK_FG};
  font-family: ui-sans-serif, system-ui, "Segoe UI", Roboto, sans-serif;
  line-height: 1.5; print-color-adjust: exact; -webkit-print-color-adjust: exact;
}}
.ro-head {{ border-bottom: 1px solid rgba(148,163,184,.25); padding-bottom: 16px; margin-bottom: 24px; }}
.ro-role {{ font-family: ui-monospace, Menlo, monospace; font-size: 12px; letter-spacing: .08em;
  text-transform: uppercase; color: {ACCENT}; }}
h1 {{ font-size: 26px; margin: 6px 0 4px; }}
.ro-tagline {{ color: #94a3b8; margin: 0; }}
.ro-list {{ list-style: none; margin: 0; padding: 0; counter-reset: none; }}
.ro-entry {{ display: grid; grid-template-columns: 34px 96px 1fr; gap: 4px 12px;
  align-items: baseline; padding: 14px 0; border-bottom: 1px dashed rgba(148,163,184,.18); }}
.ro-rank {{ font-family: ui-monospace, Menlo, monospace; font-size: 18px; font-weight: 700; color: {ACCENT}; }}
.ro-kind {{ font-family: ui-monospace, Menlo, monospace; font-size: 10px; letter-spacing: .06em;
  text-transform: uppercase; border: 1px solid rgba(148,163,184,.35); border-radius: 999px;
  padding: 2px 8px; justify-self: start; color: #94a3b8; }}
.ro-kind[data-kind="case-study"] {{ color: #a5b4fc; border-color: rgba(165,180,252,.45); }}
.ro-kind[data-kind="video"] {{ color: #86efac; border-color: rgba(134,239,172,.45); }}
.ro-title {{ font-size: 16px; font-weight: 600; color: {DARK_FG}; text-decoration: none; }}
.ro-title:hover {{ text-decoration: underline; }}
.ro-why {{ grid-column: 3; margin: 2px 0 0; font-size: 13px; color: #94a3b8; }}
.ro-foot {{ margin-top: 28px; font-size: 12px; color: #64748b;
  font-family: ui-monospace, Menlo, monospace; }}
@media print {{
  body {{ max-width: none; padding: 0; }}
  .ro-entry {{ break-inside: avoid; }}
  .ro-title:hover {{ text-decoration: none; }}
}}
</style>
</head>
<body>
  <header class="ro-head">
    <div class="ro-role">reading order · {name}</div>
    <h1>{title}</h1>
    <p class="ro-tagline">{tagline}</p>
  </header>
  <ol class="ro-list">
{body}
  </ol>
  <footer class="ro-foot">jonathonhendersonphd.com · generated by scripts/reading_order_card.py · {SCHEMA}</footer>
</body>
</html>
"""


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--spec", type=Path, default=DEFAULT_SPEC, help="reading-order spec JSON")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output directory for cards")
    ap.add_argument("--role", help="render only this role")
    ap.add_argument("--json", action="store_true", help="machine-readable payload")
    args = ap.parse_args(argv)

    spec = _load_spec(args.spec)
    findings = validate(spec)
    roles = [r for r in spec.get("roles", []) if not args.role or r.get("role") == args.role]
    rendered: List[Dict[str, Any]] = []
    args.out.mkdir(parents=True, exist_ok=True)
    for role in roles:
        out_path = args.out / f"reading-order-{role.get('role', 'unknown')}.html"
        out_path.write_text(render_card(role))
        rendered.append(
            {"role": role.get("role"), "entries": len(role.get("entries") or []), "out": str(out_path)}
        )
    payload = {"schema": SCHEMA, "clean": not findings, "findings": findings, "cards": rendered}
    if args.json:
        print(json.dumps(payload, indent=1))
    else:
        for r in rendered:
            print(f"card {r['role']}: {r['entries']} entries -> {r['out']}")
        for f in findings:
            print(f"FINDING {f['kind']}: {f['detail']}")
        print("CLEAN rc=0" if not findings else f"{len(findings)} findings rc=2")
    return 0 if not findings else 2


if __name__ == "__main__":
    sys.exit(main())
