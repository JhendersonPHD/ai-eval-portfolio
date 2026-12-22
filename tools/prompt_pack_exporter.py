#!/usr/bin/env python3
"""prompt_pack_exporter.py — multimodal prompt-pack exporter CLI (JSON->MD/HTML).

Compiles a synthetic vision/text/multimodal eval prompt pack (cards with task
prompts, rubrics, and failure exemplars) into a browsable PRINTABLE workbook:
either pure Markdown, a zero-CDN self-contained HTML workbook, or both.
Stdlib-only. Zero external CDN: the HTML carries one inline `<style>` block
and no <link>/<script>/src=/@import/http refs.

Laws (pinned by test_prompt_pack_exporter_pins.py):
- SCHEMA l3-portfolio/prompt-pack-exporter/v1 (exact string, top-level object).
- MODES: EXPLICIT cards (non-empty list) OR SYNTHETIC (seed int + n_cards
  int>=1 via random.Random; exactly one of the two -> rc=2 synthetic_incomplete).
- CARD LAWS: id unique non-empty str (dup_id); title non-empty str; modality
  in {text, vision, multimodal}; task non-empty str; rubric = list of
  {criterion non-empty, weight finite number in [0,1] with bool rejected,
  anchors optional str->str}; failure_exemplars = list of {label, text
  non-empty, why optional}; tags optional list of non-empty str.
- CENSUS: modality counts in the envelope sum to n_cards (never off by one);
  per-card rubric weight_sum round4.
- MD LAW: pure Markdown - no raw `<` (escaped to &lt;), pipe-escape
  `|` -> `\\|`, ampersand escaped first; TOC entries are anchor links only
  (#card-N), no http refs in structure.
- HTML LAW: zero CDN (no <link>, no <script>, no src=, no @import; every
  href starts with #); TOC anchors <-> card section ids bijection
  (href="#card-N" iff id="card-N"); rubric tables carry <caption>,
  scope="col" headers and scope="row" criterion cells; @media print block
  with break-inside:avoid per card; footer = schema + determinism note,
  NO CLOCK; every interpolated string html-escaped EXACTLY once.
- DETERMINISM: byte-identical across runs (no timestamps, no /home literal
  - w100 leak law).
- rc: 0 success; 2 across named kinds (bad_json / not_object / bad_schema /
  empty_cards / synthetic_incomplete / bad_seed / bad_n_cards / bad_cards /
  bad_card / bad_id / dup_id / bad_title / bad_version / bad_task / bad_modality /
  bad_rubric / bad_criterion / bad_weight / bad_anchors / bad_exemplar /
  bad_tags / bad_model_targets / io).
- OUTPUT: bare mode prints the workbook (md, then html when format=both,
  separated by a blank line); --json prints the envelope JSON only; --out
  DIR writes DIR/workbook.md + DIR/workbook.html per --format atomically
  (tmp + os.replace) with a "wrote <path> (<n> bytes)" receipt on STDERR
  (stdout stays report/JSON-pure); --out and --json are combinable.

Search grounding (search_hub, 2026-12-21):
- qaskills.sh/blog/llm-eval-rubric-design-interrater-agreement - rubric
  anchors + criterion wording decide judge/human agreement; a mismatched
  anchor is an instruction defect, not a bad response -> rubric anchors are
  first-class workbook content, exported per criterion.
- developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/break-inside
  and /CSS/Guides/Media_queries/Printing - @media print + break-inside is the
  standard print workbook law; lunchboxhands.com/blog/css-page-break-inside-
  avoid-not-working - the fragmentation engine may DROP a break-inside:avoid
  request, so the export emits BOTH break-inside:avoid and the legacy
  page-break-inside:avoid per card (belt-and-braces, pinned).
- github.com/ai-boost/awesome-prompts - prompt packs are curated bundles of
  prompts + rubrics + failure modes for eval engineering -> one pack object
  exporting cards/rubrics/failure-exemplars together, not scattered files.
"""
from __future__ import annotations

import argparse
import html
import json
import math
import os
import random
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/prompt-pack-exporter/v1"
MODALITIES = ("text", "vision", "multimodal")

SYN_TITLES = (
    "Receipt grounding check",
    "Chart claim verification",
    "Form field extraction",
    "Scene caption audit",
    "Table row locator",
    "Diagram error hunt",
)
SYN_OBJECTS = (
    "a grocery receipt",
    "a bar chart of quarterly revenue",
    "a scanned intake form",
    "a street scene photograph",
    "a financial table",
    "a system architecture diagram",
)


class PPEError(Exception):
    def __init__(self, kind: str, detail: str = ""):
        super().__init__(f"{kind}: {detail}" if detail else kind)
        self.kind = kind
        self.detail = detail


def _req_str(card: dict, key: str, kind: str) -> str:
    v = card.get(key)
    if not isinstance(v, str) or not v.strip():
        raise PPEError(kind, f"{key}={v!r}")
    return v


def _opt_str(card: dict, key: str) -> str | None:
    v = card.get(key)
    if v is None:
        return None
    if not isinstance(v, str):
        raise PPEError("bad_card", f"{key} not a string: {v!r}")
    return v


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def validate_card(raw) -> dict:
    if not isinstance(raw, dict):
        raise PPEError("bad_card", repr(raw)[:60])
    card_id = _req_str(raw, "id", "bad_id")
    title = _req_str(raw, "title", "bad_title")
    modality = raw.get("modality")
    if modality not in MODALITIES:
        raise PPEError("bad_modality", repr(modality))
    task = _req_str(raw, "task", "bad_task")
    system_prompt = _opt_str(raw, "system_prompt")
    expected = _opt_str(raw, "expected")
    out = {
        "id": card_id,
        "title": title,
        "modality": modality,
        "task": task,
        "system_prompt": system_prompt,
        "expected": expected,
        "rubric": [],
        "failure_exemplars": [],
        "tags": [],
    }
    rubric = raw.get("rubric", [])
    if not isinstance(rubric, list):
        raise PPEError("bad_rubric", repr(rubric)[:60])
    for item in rubric:
        if not isinstance(item, dict):
            raise PPEError("bad_rubric", repr(item)[:60])
        criterion = _req_str(item, "criterion", "bad_criterion")
        weight = item.get("weight")
        if not _is_num(weight) or not math.isfinite(weight) or not (0.0 <= float(weight) <= 1.0):
            raise PPEError("bad_weight", repr(weight))
        anchors = item.get("anchors")
        if anchors is None:
            anchors = {}
        elif not isinstance(anchors, dict):
            raise PPEError("bad_anchors", repr(anchors)[:60])
        else:
            for k, v in anchors.items():
                if not isinstance(k, str) or not isinstance(v, str):
                    raise PPEError("bad_anchors", f"{k!r}->{v!r}")
        out["rubric"].append(
            {"criterion": criterion, "weight": float(weight), "anchors": dict(anchors)}
        )
    exemplars = raw.get("failure_exemplars", [])
    if not isinstance(exemplars, list):
        raise PPEError("bad_exemplar", repr(exemplars)[:60])
    for item in exemplars:
        if not isinstance(item, dict):
            raise PPEError("bad_exemplar", repr(item)[:60])
        label = _req_str(item, "label", "bad_exemplar")
        text = _req_str(item, "text", "bad_exemplar")
        why = _opt_str(item, "why")
        out["failure_exemplars"].append({"label": label, "text": text, "why": why})
    tags = raw.get("tags", [])
    if not isinstance(tags, list):
        raise PPEError("bad_tags", repr(tags)[:60])
    for t in tags:
        if not isinstance(t, str) or not t.strip():
            raise PPEError("bad_tags", repr(t))
    out["tags"] = list(tags)
    return out


def synth_cards(seed: int, n: int) -> list[dict]:
    rng = random.Random(seed)
    cards = []
    for i in range(1, n + 1):
        obj = rng.choice(SYN_OBJECTS)
        title = SYN_TITLES[(i - 1) % len(SYN_TITLES)]
        modality = MODALITIES[(i - 1) % len(MODALITIES)]
        cards.append(
            {
                "id": f"syn_{i:03d}",
                "title": title,
                "modality": modality,
                "task": f"Given {obj}, answer the evaluator question and justify "
                f"every claim with a visible cue from the stimulus.",
                "system_prompt": "You are a careful multimodal evaluator.",
                "expected": "A cue-grounded answer with at least one explicit "
                "reference to the stimulus.",
                "rubric": [
                    {
                        "criterion": "groundedness",
                        "weight": 0.6,
                        "anchors": {
                            "low": "claims with no visible cue",
                            "high": "every claim cites a visible cue",
                        },
                    },
                    {
                        "criterion": "completeness",
                        "weight": 0.4,
                        "anchors": {
                            "low": "answers only part of the question",
                            "high": "answers every part of the question",
                        },
                    },
                ],
                "failure_exemplars": [
                    {
                        "label": "ungrounded claim",
                        "text": f"Says the figure shows growth without quoting "
                        f"any axis label of {obj}.",
                        "why": "The claim is plausible but not cue-grounded.",
                    }
                ],
                "tags": ["synthetic", modality],
            }
        )
    return cards


def load_pack(path: Path) -> tuple[dict, list[dict], str]:
    """Return (meta, cards, mode). meta: title/version/model_targets."""
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise PPEError("io", str(exc)) from exc
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise PPEError("bad_json", str(exc)) from exc
    if not isinstance(data, dict):
        raise PPEError("not_object", type(data).__name__)
    if data.get("schema") != SCHEMA:
        raise PPEError("bad_schema", repr(data.get("schema")))
    title = data.get("title", "Prompt Pack")
    if not isinstance(title, str) or not title.strip():
        raise PPEError("bad_title", repr(title))
    version = data.get("version")
    if version is not None and (not isinstance(version, str) or not version.strip()):
        raise PPEError("bad_version", f"version={version!r}")
    model_targets = data.get("model_targets", [])
    if not isinstance(model_targets, list):
        raise PPEError("bad_model_targets", repr(model_targets)[:60])
    for mt in model_targets:
        if not isinstance(mt, str) or not mt.strip():
            raise PPEError("bad_model_targets", repr(mt))
    meta = {"title": title.strip(), "version": version, "model_targets": list(model_targets)}

    cards_raw = data.get("cards")
    seed = data.get("seed")
    n_cards = data.get("n_cards")
    if isinstance(cards_raw, list) and cards_raw:
        mode = "explicit"
    elif seed is not None or n_cards is not None:
        mode = "synthetic"
        if seed is None or n_cards is None:
            raise PPEError("synthetic_incomplete", f"seed={seed!r} n_cards={n_cards!r}")
    else:
        raise PPEError("empty_cards", "no cards and no seed/n_cards")
    if mode == "synthetic":
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise PPEError("bad_seed", repr(seed))
        if isinstance(n_cards, bool) or not isinstance(n_cards, int) or n_cards < 1:
            raise PPEError("bad_n_cards", repr(n_cards))
        cards = synth_cards(seed, n_cards)
    else:
        if not isinstance(cards_raw, list):
            raise PPEError("bad_cards", type(cards_raw).__name__)
        cards = [validate_card(c) for c in cards_raw]
        seen = set()
        for c in cards:
            if c["id"] in seen:
                raise PPEError("dup_id", c["id"])
            seen.add(c["id"])
    return meta, cards, mode


def _md_escape(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("|", "\\|")


def _h(s: str) -> str:
    return html.escape(s, quote=True)


def render_md(meta: dict, cards: list[dict]) -> str:
    lines = [f"# {_md_escape(meta['title'])}", ""]
    meta_bits = [f"Schema `{SCHEMA}`", f"{len(cards)} cards"]
    if meta["version"]:
        meta_bits.append(f"version {_md_escape(meta['version'])}")
    if meta["model_targets"]:
        meta_bits.append("targets: " + ", ".join(f"`{_md_escape(m)}`" for m in meta["model_targets"]))
    lines.append(" · ".join(meta_bits))
    lines += ["", "## Contents", ""]
    for i, c in enumerate(cards, 1):
        lines.append(f"{i}. [{_md_escape(c['id'])} — {_md_escape(c['title'])}](#card-{i}) "
                     f"(`{_md_escape(c['modality'])}`)")
    lines.append("")
    for i, c in enumerate(cards, 1):
        lines += [f"## Card {i}: {_md_escape(c['id'])} — {_md_escape(c['title'])}", ""]
        lines.append(f"- **Modality:** `{_md_escape(c['modality'])}`")
        if c["tags"]:
            lines.append("- **Tags:** " + ", ".join(f"`{_md_escape(t)}`" for t in c["tags"]))
        lines += ["", "### Task prompt", "", "```text", c["task"], "```", ""]
        if c["system_prompt"]:
            lines += ["### System prompt", "", "```text", c["system_prompt"], "```", ""]
        if c["expected"]:
            lines += ["### Expected behaviour", "", _md_escape(c["expected"]), ""]
        if c["rubric"]:
            lines += ["### Rubric", "",
                      "| Criterion | Weight | Low anchor | High anchor |",
                      "| --- | ---: | --- | --- |"]
            for r in c["rubric"]:
                lo = _md_escape(r["anchors"].get("low", "—"))
                hi = _md_escape(r["anchors"].get("high", "—"))
                lines.append(
                    f"| {_md_escape(r['criterion'])} | {r['weight']:.4g} | {lo} | {hi} |"
                )
            lines.append("")
        if c["failure_exemplars"]:
            lines += ["### Failure exemplars", ""]
            for ex in c["failure_exemplars"]:
                why = f" — {_md_escape(ex['why'])}" if ex["why"] else ""
                lines.append(f"- **{_md_escape(ex['label'])}**: {_md_escape(ex['text'])}{why}")
            lines.append("")
    lines += ["---", "",
              f"Schema `{SCHEMA}` · deterministic export · no external assets", ""]
    return "\n".join(lines)


_CSS = """
.ppe-body{font-family:ui-sans-serif,system-ui,sans-serif;color:#1a1a1a;background:#fff;margin:0}
.ppe-main{max-width:60rem;margin:0 auto;padding:1.5rem}
.ppe-h1{font-size:1.6rem;margin:0 0 .25rem}
.ppe-meta{color:#444;font-size:.9rem;margin:0 0 .5rem}
.ppe-toc{background:#f6f8fa;border:1px solid #d0d7de;border-radius:6px;padding:.75rem 1.5rem;margin:1rem 0}
.ppe-card{border:1px solid #d0d7de;border-radius:6px;padding:1rem 1.25rem;margin:1.25rem 0}
.ppe-h2{font-size:1.15rem;margin:0 0 .5rem}
.ppe-h3{font-size:.95rem;margin:.75rem 0 .25rem;text-transform:uppercase;letter-spacing:.04em;color:#444}
.ppe-badge{display:inline-block;font-size:.7rem;font-weight:700;text-transform:uppercase;
letter-spacing:.05em;border-radius:999px;padding:.1rem .55rem;margin-right:.5rem;vertical-align:middle}
.ppe-badge-text{background:#ddf4ff;color:#0969da}
.ppe-badge-vision{background:#dafbe1;color:#1a7f37}
.ppe-badge-multimodal{background:#fbefff;color:#8250df}
.ppe-pre{background:#f6f8fa;border:1px solid #d0d7de;border-radius:6px;padding:.6rem .8rem;
white-space:pre-wrap;font-size:.85rem;margin:.25rem 0}
.ppe-table{border-collapse:collapse;width:100%;font-size:.85rem;margin:.25rem 0}
.ppe-table caption{text-align:left;font-weight:600;padding:.25rem 0}
.ppe-table th,.ppe-table td{border:1px solid #d0d7de;padding:.35rem .55rem;text-align:left;vertical-align:top}
.ppe-table thead th{background:#f6f8fa}
.ppe-tags{font-size:.8rem;color:#444}
.ppe-foot{border-top:1px solid #d0d7de;margin-top:1.5rem;padding-top:.5rem;color:#666;font-size:.8rem}
@media print{
.ppe-card{break-inside:avoid;page-break-inside:avoid;border-color:#999}
.ppe-toc{break-inside:avoid}
.ppe-pre,.ppe-table{break-inside:avoid}
.ppe-body{color:#000}
.ppe-badge{-webkit-print-color-adjust:exact;print-color-adjust:exact}
}
"""


def render_html(meta: dict, cards: list[dict]) -> str:
    out = [
        "<!doctype html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{_h(meta['title'])} — Prompt Pack Workbook</title>",
        f"<style>{_CSS}</style>",
        "</head>",
        '<body class="ppe-body">',
        '<main class="ppe-main">',
        '<header class="ppe-head">',
        f'<h1 class="ppe-h1">{_h(meta["title"])}</h1>',
    ]
    bits = [f"Schema {SCHEMA}", f"{len(cards)} cards"]
    if meta["version"]:
        bits.append(f"version {_h(meta['version'])}")
    out.append(f'<p class="ppe-meta">{" · ".join(_h(b) for b in bits)}</p>')
    if meta["model_targets"]:
        out.append(
            '<p class="ppe-meta">Targets: '
            + ", ".join(_h(m) for m in meta["model_targets"])
            + "</p>"
        )
    out.append("</header>")
    out.append('<nav class="ppe-toc" aria-label="Contents"><ol>')
    for i, c in enumerate(cards, 1):
        out.append(
            f'<li><a href="#card-{i}">{_h(c["id"])} — {_h(c["title"])} '
            f'({_h(c["modality"])})</a></li>'
        )
    out.append("</ol></nav>")
    for i, c in enumerate(cards, 1):
        out.append(f'<section class="ppe-card" id="card-{i}">')
        out.append(
            f'<h2 class="ppe-h2"><span class="ppe-badge ppe-badge-{c["modality"]}">'
            f'{_h(c["modality"])}</span> {i}. {_h(c["id"])} — {_h(c["title"])}</h2>'
        )
        if c["tags"]:
            out.append(
                '<p class="ppe-tags">Tags: '
                + ", ".join(_h(t) for t in c["tags"])
                + "</p>"
            )
        out.append('<h3 class="ppe-h3">Task prompt</h3>')
        out.append(f'<pre class="ppe-pre">{_h(c["task"])}</pre>')
        if c["system_prompt"]:
            out.append('<h3 class="ppe-h3">System prompt</h3>')
            out.append(f'<pre class="ppe-pre">{_h(c["system_prompt"])}</pre>')
        if c["expected"]:
            out.append('<h3 class="ppe-h3">Expected behaviour</h3>')
            out.append(f"<p>{_h(c['expected'])}</p>")
        if c["rubric"]:
            out.append('<h3 class="ppe-h3">Rubric</h3>')
            out.append(
                f'<table class="ppe-table"><caption>Rubric for {_h(c["id"])} '
                f'({len(c["rubric"])} criteria)</caption><thead><tr>'
                '<th scope="col">Criterion</th><th scope="col">Weight</th>'
                '<th scope="col">Low anchor</th><th scope="col">High anchor</th>'
                "</tr></thead><tbody>"
            )
            for r in c["rubric"]:
                lo = _h(r["anchors"].get("low", "—"))
                hi = _h(r["anchors"].get("high", "—"))
                out.append(
                    f'<tr><th scope="row">{_h(r["criterion"])}</th>'
                    f"<td>{r['weight']:.4g}</td><td>{lo}</td><td>{hi}</td></tr>"
                )
            out.append("</tbody></table>")
        if c["failure_exemplars"]:
            out.append('<h3 class="ppe-h3">Failure exemplars</h3><ul>')
            for ex in c["failure_exemplars"]:
                why = f" — {_h(ex['why'])}" if ex["why"] else ""
                out.append(
                    f"<li><strong>{_h(ex['label'])}</strong>: {_h(ex['text'])}{why}</li>"
                )
            out.append("</ul>")
        out.append("</section>")
    out.append(
        '<footer class="ppe-foot"><p>Schema '
        f"{SCHEMA} · deterministic export · no external assets</p></footer>"
    )
    out.append("</main>")
    out.append("</body>")
    out.append("</html>")
    return "\n".join(out) + "\n"


def build_envelope(meta: dict, cards: list[dict], mode: str, fmt: str,
                   md: str | None, htm: str | None,
                   out_paths: dict[str, str]) -> dict:
    census = {m: 0 for m in MODALITIES}
    per_card = []
    n_rubric = 0
    n_exemplars = 0
    for c in cards:
        census[c["modality"]] += 1
        wsum = round(sum(r["weight"] for r in c["rubric"]), 4) if c["rubric"] else None
        n_rubric += len(c["rubric"])
        n_exemplars += len(c["failure_exemplars"])
        per_card.append(
            {
                "id": c["id"],
                "modality": c["modality"],
                "n_rubric": len(c["rubric"]),
                "rubric_weight_sum": wsum,
            }
        )
    return {
        "schema": SCHEMA,
        "title": meta["title"],
        "version": meta["version"],
        "mode": mode,
        "format": fmt,
        "n_cards": len(cards),
        "modality_census": census,
        "n_rubric_items": n_rubric,
        "n_failure_exemplars": n_exemplars,
        "cards": per_card,
        "md_bytes": len(md.encode("utf-8")) if md is not None else None,
        "html_bytes": len(htm.encode("utf-8")) if htm is not None else None,
        "out": out_paths,
    }


def _atomic_write(path: Path, text: str) -> int:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)
    return len(text.encode("utf-8"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", type=Path, help="prompt-pack JSON")
    ap.add_argument("--format", choices=("md", "html", "both"), default="both")
    ap.add_argument("--out", type=Path, default=None, help="directory for workbook.md / workbook.html")
    ap.add_argument("--json", action="store_true", help="print the envelope JSON only")
    args = ap.parse_args(argv)

    try:
        meta, cards, mode = load_pack(args.input)
        md = render_md(meta, cards) if args.format in ("md", "both") else None
        htm = render_html(meta, cards) if args.format in ("html", "both") else None
        out_paths: dict[str, str] = {}
        if args.out is not None:
            try:
                args.out.mkdir(parents=True, exist_ok=True)
                if md is not None:
                    p = args.out / "workbook.md"
                    n = _atomic_write(p, md)
                    out_paths["md"] = str(p)
                    print(f"wrote {p} ({n} bytes)", file=sys.stderr)
                if htm is not None:
                    p = args.out / "workbook.html"
                    n = _atomic_write(p, htm)
                    out_paths["html"] = str(p)
                    print(f"wrote {p} ({n} bytes)", file=sys.stderr)
            except OSError as exc:
                raise PPEError("io", str(exc)) from exc
        env = build_envelope(meta, cards, mode, args.format, md, htm, out_paths)
        if args.json:
            print(json.dumps(env, indent=1, sort_keys=True))
        else:
            parts = [md, htm]
            print("\n".join(p for p in parts if p is not None))
        return 0
    except PPEError as exc:
        print(f"ppe rc=2 {exc.kind}: {exc.detail}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())