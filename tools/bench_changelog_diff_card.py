#!/usr/bin/env python3
"""bench_changelog_diff_card.py — Wave 202 (wt4_cua_grounding_v2).

Benchmark changelog diff card: pure-stdlib JSON -> accessible
DARK-THEME HTML summary cards rendering per-version benchmark deltas
(score differences across a task axis). ZERO external CDN: no
<link>, no src=, no @import, no http refs; inline <style> only.

LAWS (pinned by test_bench_changelog_diff_card_pins.py):
- SCHEMA  l3-portfolio/bench-changelog-diff-card/v1 exact.
- MODES   explicit ``versions`` XOR synthetic (``seed`` +
  ``n_versions`` + ``n_tasks``); one-of-gate ``synthetic_incomplete``;
  synthetic version ids ``v{i}.0``; scores deterministic via
  random.Random(seed) with clamped drift.
- VALIDATION  dup_version / bad_version / bad_scores / bad_score
  (finite number in [0,1], bool-rejected) / bad_tasks / bad_seed /
  bad_n_versions (>= 2) / bad_n_tasks (>= 1) / empty_versions /
  single_version (fewer than 2 versions -> no diff pairs).
- TASK AXIS  explicit ``tasks`` (unique non-empty strings) else union
  of score keys in FIRST-APPEARANCE order (Wave 179 law); score keys
  outside ``tasks`` EXTEND the axis (appended first-appearance).
- DELTA     per-task delta = after - before round4, signed +0.1500 /
  -0.1000 / +0.0000 rendering, -0.0 normalized to +0.0; a score
  missing on either side -> "—" cells and n_missing (never counted
  in the mean).
- MEAN/VERDICT  mean_delta over non-null deltas round4; verdict law:
  > 0 IMPROVED, < 0 REGRESSED, == 0 NEUTRAL (EXACT boundary), no
  non-null deltas -> NO_DATA. Verdict is TEXT in the card heading
  (never color-only).
- TOTALS    per pair n_improved + n_worsened + n_unchanged +
  n_missing == n_tasks; envelope verdict census sums to n_pairs.
- A11Y      every card <section aria-labelledby> -> unique
  <h2 id>; per-pair table <caption> + scope="col" x4
  (Task/Before/After/Delta) + scope="row" per task cell.
- DARK THEME  color-scheme:dark #0d1117 with prefers-color-scheme
  light inversion; legend explains delta signs, verdict boundary and
  colors.
- ZERO-CDN  no <link / src= / @import / http anywhere in markup.
- SNIPPET  --snippet emits ONLY <style> + legend + cards.
- DETERMINISM  byte-identical; footer carries schema + determinism
  note; NO clock, NO /home path.
- CLI     rc 0 ok / 2 named failures; --out atomic .tmp-bcd write +
  stderr "wrote" receipt; --json envelope-only stdout; --out + --json
  combinable; --quiet kills the receipt.

Grounding: search_hub web + web_search 2026-12-21 — DiffDeck release
notes (accessibility-audited diff: github.com/ParthJadhav/DiffDeck)
and Chameleon changelog (WCAG 2.2 AA contrast in every theme:
chameleonui.io/reference/changelog) ground the accessible-diff-card
and every-theme-contrast laws; the first-appearance axis law is
Wave 179, the boundary-inclusive verdict style is Wave 197.

Usage:
  bench_changelog_diff_card.py INPUT.json [--snippet] [--out DIR]
                                 [--json] [--quiet]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/bench-changelog-diff-card/v1"

SYN_TASKS = ("accuracy", "f1", "exact_match", "rouge_l", "pass_at_k")

DEFAULT_TITLE = "Benchmark changelog"


class Fail(Exception):
    def __init__(self, kind: str, detail: str = "") -> None:
        super().__init__(f"{kind}: {detail}" if detail else kind)
        self.kind = kind


# --------------------------------------------------------------------------
# load + validate
# --------------------------------------------------------------------------

def _num(x: object) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _synth(seed: int, nv: int, nt: int) -> list[dict]:
    import random

    rng = random.Random(seed)
    names = [f"v{i}.0" for i in range(nv)]
    tasks = [SYN_TASKS[i % len(SYN_TASKS)] for i in range(nt)]
    base = {t: round(rng.uniform(0.3, 0.9), 4) for t in tasks}
    versions = [{"version": names[0], "scores": dict(base)}]
    cur = dict(base)
    for i in range(1, nv):
        cur = {t: round(min(1.0, max(0.0, cur[t] + rng.uniform(-0.08, 0.08))),
                        4) for t in tasks}
        versions.append({"version": names[i], "scores": dict(cur)})
    return versions


def _score(v: object, where: str) -> float:
    if not _num(v):
        raise Fail("bad_score", f"{where}: not a number")
    f = float(v)
    if not (0.0 <= f <= 1.0):
        raise Fail("bad_score", f"{where}: {v} outside [0,1]")
    return f


def load(doc: dict) -> tuple[str, list[dict], list[str]]:
    """Validate; return (mode, versions, axis). Versions: [{version,
    scores:{task:float}}]; axis: task names (first-appearance)."""
    if not isinstance(doc, dict):
        raise Fail("not_object")
    if doc.get("schema") != SCHEMA:
        raise Fail("bad_schema")

    explicit = "versions" in doc
    synth = "seed" in doc or "n_versions" in doc or "n_tasks" in doc
    if explicit:
        versions = doc["versions"]
        if not isinstance(versions, list) or not versions:
            raise Fail("empty_versions")
        mode = "explicit"
    elif synth:
        if "seed" not in doc or "n_versions" not in doc or "n_tasks" not in doc:
            raise Fail("synthetic_incomplete")
        seed = doc["seed"]
        if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
            raise Fail("bad_seed")
        nv = doc["n_versions"]
        if isinstance(nv, bool) or not isinstance(nv, int) or nv < 2:
            raise Fail("bad_n_versions")
        nt = doc["n_tasks"]
        if isinstance(nt, bool) or not isinstance(nt, int) or nt < 1:
            raise Fail("bad_n_tasks")
        versions = _synth(seed, nv, nt)
        mode = "synthetic"
    else:
        raise Fail("empty_versions")

    if len(versions) < 2:
        raise Fail("single_version")

    seen: set[str] = set()
    for vi, v in enumerate(versions):
        if not isinstance(v, dict):
            raise Fail("bad_version", f"versions[{vi}]")
        name = v.get("version")
        if not isinstance(name, str) or not name.strip():
            raise Fail("bad_version", f"versions[{vi}]")
        if name in seen:
            raise Fail("dup_version", name)
        seen.add(name)
        sc = v.get("scores")
        if not isinstance(sc, dict) or not sc:
            raise Fail("bad_scores", name)
        v["scores"] = {str(k): _score(val, f"{name}/{k}")
                       for k, val in sc.items()}

    tasks = doc.get("tasks")
    if tasks is None:
        axis: list[str] = []
        for v in versions:
            for k in v["scores"]:
                if k not in axis:
                    axis.append(k)
    else:
        if not isinstance(tasks, list) or not tasks:
            raise Fail("bad_tasks")
        axis = []
        for t in tasks:
            if not isinstance(t, str) or not t.strip() or t in axis:
                raise Fail("bad_tasks", repr(t))
            axis.append(t)
        for v in versions:  # extend with first-appearance order
            for k in v["scores"]:
                if k not in axis:
                    axis.append(k)

    if "title" in doc and (not isinstance(doc["title"], str)
                           or not doc["title"].strip()):
        raise Fail("bad_title")
    return mode, versions, axis


def _title(doc: dict) -> str:
    t = doc.get("title")
    return t if isinstance(t, str) and t.strip() else DEFAULT_TITLE


# --------------------------------------------------------------------------
# stats
# --------------------------------------------------------------------------

def _pairs(versions: list[dict], axis: list[str]) -> list[dict]:
    out = []
    for i in range(len(versions) - 1):
        a, b = versions[i]["scores"], versions[i + 1]["scores"]
        rows = []
        imp = wor = una = mis = 0
        for t in axis:
            ba, bb = a.get(t), b.get(t)
            if ba is None or bb is None:
                rows.append({"task": t, "before": ba, "after": bb,
                             "delta": None})
                mis += 1
                continue
            d = round(float(bb) - float(ba), 4)
            if d == 0:
                d = 0.0  # normalize -0.0
            rows.append({"task": t, "before": float(ba), "after": float(bb),
                         "delta": d})
            if d > 0:
                imp += 1
            elif d < 0:
                wor += 1
            else:
                una += 1
        ds = [r["delta"] for r in rows if r["delta"] is not None]
        mean = round(sum(ds) / len(ds), 4) if ds else None
        if mean is None:
            verdict = "NO_DATA"
        elif mean > 0:
            verdict = "IMPROVED"
        elif mean < 0:
            verdict = "REGRESSED"
        else:
            verdict = "NEUTRAL"
        out.append({"from": versions[i]["version"],
                    "to": versions[i + 1]["version"],
                    "rows": rows, "mean_delta": mean, "verdict": verdict,
                    "n_improved": imp, "n_worsened": wor,
                    "n_unchanged": una, "n_missing": mis})
    return out


def stats(versions: list[dict], axis: list[str]) -> dict:
    pairs = _pairs(versions, axis)
    census = {"improved_pairs": 0, "regressed_pairs": 0,
              "neutral_pairs": 0, "no_data_pairs": 0}
    key = {"IMPROVED": "improved_pairs", "REGRESSED": "regressed_pairs",
           "NEUTRAL": "neutral_pairs", "NO_DATA": "no_data_pairs"}
    for p in pairs:
        census[key[p["verdict"]]] += 1
    return {"pairs": pairs, "totals": census, "n_tasks": len(axis)}


def _fmt_delta(d: float | None) -> str:
    return "—" if d is None else f"{d:+.4f}"


def _fmt_score(v: float | None) -> str:
    return "—" if v is None else f"{v:.4f}"


# --------------------------------------------------------------------------
# render
# --------------------------------------------------------------------------

def _esc(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;")
             .replace(">", "&gt;"))


_CSS = """:root{color-scheme:dark}
body{background:#0d1117;color:#e6e8ea;font:16px/1.5 system-ui,sans-serif;
margin:0 auto;max-width:60em;padding:1.5rem}
h1{font-size:1.5rem}
.bcd-sub{color:#8b949e}
.bcd-legend{border:1px solid #30363d;border-radius:6px;padding:.6rem .8rem;
margin:1rem 0;font-size:.9rem;color:#8b949e}
.bcd-card{border:1px solid #30363d;border-radius:8px;padding:1rem;
margin:1rem 0}
.bcd-card h2{font-size:1.1rem;margin:.2rem 0 .4rem}
.bcd-up{color:#3fb950}
.bcd-down{color:#f78166}
.bcd-flat{color:#8b949e}
.bcd-none{color:#6e7681}
table{border-collapse:collapse;width:100%;font-size:.9rem}
caption{text-align:left;color:#8b949e;padding:.3rem 0}
th,td{border-bottom:1px solid #21262d;padding:.35rem .5rem;text-align:left}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
footer{color:#6e7681;font-size:.8rem;margin-top:1.5rem}
@media (prefers-color-scheme:light){
body{background:#ffffff;color:#1f2328}
.bcd-sub,.bcd-legend,caption{color:#59636e}
.bcd-card,.bcd-legend{border-color:#d1d9e0}
th,td{border-bottom-color:#d8dee4}
.bcd-up{color:#1a7f37}
.bcd-down{color:#bc4c00}
.bcd-flat{color:#59636e}
.bcd-none{color:#6e7781}
footer{color:#59636e}}
"""

_LEGEND = ('<div class="bcd-legend" role="note">Delta law: signed '
           '+0.1500 / -0.1000 / +0.0000, round4, -0.0 normalized; a '
           'missing score renders "&mdash;" and never joins the mean. '
           'Verdict law (EXACT boundary): mean &gt; 0 IMPROVED, '
           '&lt; 0 REGRESSED, == 0 NEUTRAL, no deltas NO_DATA. Colors: '
           '<span class="bcd-up">up</span>, <span class="bcd-down">'
           'down</span>, <span class="bcd-flat">flat</span> &mdash; '
           'verdict is always TEXT in the heading, never color-only.'
           '</div>')

_VCLS = {"IMPROVED": "bcd-up", "REGRESSED": "bcd-down",
         "NEUTRAL": "bcd-flat", "NO_DATA": "bcd-none"}


def _card(i: int, p: dict) -> str:
    vcls = _VCLS[p["verdict"]]
    rows = []
    for r in p["rows"]:
        if r["delta"] is None:
            dcell = '<td class="num">&mdash;</td>'
        else:
            cls = ("bcd-up" if r["delta"] > 0 else
                   "bcd-down" if r["delta"] < 0 else "bcd-flat")
            dcell = f'<td class="num"><span class="{cls}">' \
                    f'{_fmt_delta(r["delta"])}</span></td>'
        rows.append(f'<tr><th scope="row">{_esc(r["task"])}</th>'
                    f'<td class="num">{_fmt_score(r["before"])}</td>'
                    f'<td class="num">{_fmt_score(r["after"])}</td>'
                    f'{dcell}</tr>')
    return (f'<section class="bcd-card" aria-labelledby="bcd-h-{i}">'
            f'<h2 id="bcd-h-{i}">{_esc(p["from"])} &rarr; {_esc(p["to"])}: '
            f'<span class="{vcls}">{p["verdict"]}</span></h2>'
            f'<p class="bcd-sub">mean delta {_fmt_delta(p["mean_delta"])} '
            f'&middot; {p["n_improved"]} improved &middot; '
            f'{p["n_worsened"]} worsened &middot; {p["n_unchanged"]} '
            f'unchanged &middot; {p["n_missing"]} missing</p>'
            f'<table><caption>Per-task delta &mdash; {_esc(p["from"])} '
            f'&rarr; {_esc(p["to"])}</caption>'
            '<tr><th scope="col">Task</th>'
            '<th scope="col" class="num">Before</th>'
            '<th scope="col" class="num">After</th>'
            '<th scope="col" class="num">Delta</th></tr>'
            + "".join(rows) + "</table></section>")


def _cards(pairs: list[dict]) -> str:
    return "".join(_card(i, p) for i, p in enumerate(pairs))


def render_html(doc: dict, mode: str, versions: list[dict],
                axis: list[str], pairs: list[dict],
                snippet: bool = False) -> str:
    t = stats(versions, axis)["totals"]
    title = _esc(_title(doc))
    style = f"<style>{_CSS}</style>"
    if snippet:
        return style + _LEGEND + _cards(pairs)
    sub = (f'{len(versions)} versions &middot; {len(pairs)} diff pairs '
           f'&middot; mode {_esc(mode)} &middot; '
           f'{t["improved_pairs"]} improved / {t["regressed_pairs"]} '
           f'regressed / {t["neutral_pairs"]} neutral'
           f'{f" / {t["no_data_pairs"]} no-data" if t["no_data_pairs"] else ""}')
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
{style}
</head>
<body>
<h1>{title}</h1>
<p class="bcd-sub">{sub}</p>
{_LEGEND}
{_cards(pairs)}
<footer>schema {_esc(SCHEMA)} &middot; deterministic output (no clock, no
paths) &middot; zero-CDN single file</footer>
</body>
</html>
"""


def render(doc: dict, snippet: bool = False) -> tuple[str, str, list[dict], dict]:
    mode, versions, axis = load(doc)
    st = stats(versions, axis)
    pairs = st["pairs"]
    html = render_html(doc, mode, versions, axis, pairs, snippet)
    env = {
        "schema": SCHEMA,
        "title": _title(doc),
        "mode": mode,
        "n_versions": len(versions),
        "n_tasks": st["n_tasks"],
        "n_pairs": len(pairs),
        "pairs": [
            {"from": p["from"], "to": p["to"], "mean_delta": p["mean_delta"],
             "verdict": p["verdict"], "n_improved": p["n_improved"],
             "n_worsened": p["n_worsened"], "n_unchanged": p["n_unchanged"],
             "n_missing": p["n_missing"]}
            for p in pairs
        ],
        "totals": st["totals"],
        "html_bytes": len(html.encode("utf-8")),
    }
    return mode, html, pairs, env


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp-bcd")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="benchmark changelog JSON")
    ap.add_argument("--snippet", action="store_true",
                    help="emit only <style> + legend + cards")
    ap.add_argument("--out", metavar="DIR", help="write card.html here")
    ap.add_argument("--json", action="store_true",
                    help="print the stats envelope as JSON")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    try:
        src = Path(args.input)
        doc = json.loads(src.read_text(encoding="utf-8"))
        mode, html, pairs, env = render(doc, args.snippet)
    except FileNotFoundError:
        print(f"bcd: no such file: {args.input}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as e:
        print(f"bcd: bad_json: {e}", file=sys.stderr)
        return 2
    except Fail as e:
        print(f"bcd: {e}", file=sys.stderr)
        return 2

    if args.out:
        out = Path(args.out)
        try:
            out.mkdir(parents=True, exist_ok=True)
            _atomic_write(out / "card.html", html)
        except OSError as e:
            print(f"bcd: io: {e}", file=sys.stderr)
            return 2
        if not args.quiet:
            print(f"wrote {out / 'card.html'}", file=sys.stderr)
    elif not args.json:
        print(html, end="")

    if args.json:
        print(json.dumps(env, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
