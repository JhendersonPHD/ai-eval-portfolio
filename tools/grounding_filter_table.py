#!/usr/bin/env python3
r"""grounding_filter_table.py — interactive grounding-eval filterable table page (JSON→HTML).

Self-contained static HTML/CSS/JS viewer component: grounding benchmark tasks
rendered as an accessible table with a MODEL FILTER (per-model checkboxes), an
IOU THRESHOLD SLIDER (range input, COCO 0.50 default), and accessible KEYBOARD
NAVIGATION (roving tabindex per the W3C WAI-ARIA APG composite-widget pattern:
ArrowUp/ArrowDown/Home/End move focus among VISIBLE rows, Enter/Space toggle
row selection, :focus-visible ring, aria-live status announces "N of M tasks
shown"). ZERO external CDN: inline <style> + <script> only, .gft-scoped CSS,
no http / <link / src= / @import anywhere in the output.

Schema l3-portfolio/grounding-filter-table/v1.

Input JSON document:
  {"title": str?, "tasks": [{"model": str, "prompt": str, "iou": 0..1}, ...]}
  or synthetic: {"title": str?, "seed": int>=0, "n_tasks": int>=1,
                 "models": [str, ...]?}   (default: 3 house models)

Laws (pinned by test_grounding_filter_table_pins.py):
  IOU — explicit iou a finite number in [0,1] (bools/NaN rejected), round-4.
  ORDER — explicit tasks keep input order (ids gt_0000.. assigned in order);
    model filter controls in FIRST-APPEARANCE order (w179 precedent);
    synthetic ids gt_%04d ascending, models round-robin over the models list,
    prompts cycle PROMPT_TEMPLATES x OBJECTS.
  MODEL-FILTER — every distinct model gets a checked checkbox control.
  SLIDER — <input type="range" min=0 max=1 step=0.05 value=0.50> + <label for>
    + <output> mirror.
  KEYBOARD — first row tabindex="0", the rest "-1" (roving); the script handles
    ArrowDown/ArrowUp/Home/End/Enter/Space; selection = aria-selected toggle
    + .gft-sel class (word+state, never colour-only).
  A11Y — <table> + <caption>, scope="col" per header, scope="row" per task id,
    aria-live="polite" status, fieldset/legend controls.
  DATA-EMBED — tasks embedded as <script type="application/json" id="gft-data">
    (parse-back == payload); "</" escaped to "<\/" (EMBED-ESCAPE law).
  ZERO-CDN — no "http", "<link", "src=", "@import" in the whole document.
  TOTALS — per-model counts sum == n; pass@0.50 counts iou >= 0.50 (COCO law,
    w194 precedent).
  DETERMINISM — byte-identical across runs (no clocks, no env ids).
  rc 0 / 2 with 14 named fail kinds; --out atomic write + receipt; --json;
  --title. No "/home" literal (w100 leak law; str(Path.home()) wording).

Search grounding (search_hub --mode web, 2026-12-21):
  - W3C WAI-ARIA Authoring Practices (w3.org/TR/2010/WD-wai-aria-practices-20100916)
    + composite-widget roving-tabindex law (agents-wiki.com; auditbuffet.com
    pattern ab-000060) -> the KEYBOARD law.
  - React Aria "Filterable CRUD Table" + CoreUI/MUURI filterable-grid precedents
    -> filter-controls-over-rendered-rows law (weak hits; house zero-CDN and
    dark-theme laws take precedence and are disclosed here).
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/grounding-filter-table/v1"
DEFAULT_TITLE = "Grounding benchmark tasks"
DEFAULT_MODELS = ("model-alpha", "model-beta", "model-gamma")
THRESHOLD = 0.5
SLIDER_STEP = 0.05
IOU_DEC = 4

PROMPT_TEMPLATES = (
    "point at the {obj} in the image",
    "locate the {obj} mentioned in the utterance",
    "give the bounding box of the {obj}",
    "draw a box around the {obj} on the left",
    "select the {obj} closest to the camera",
    "mark every visible {obj} instance",
)
OBJECTS = (
    "red mug", "laptop", "fire hydrant", "golden retriever",
    "stop sign", "coffee cup", "backpack", "traffic light",
)

CSS = r"""\
.gft-body{background:#0d1117;color:#e6edf3;font:16px/1.5 system-ui,sans-serif;margin:0}
.gft-main{max-width:960px;margin:0 auto;padding:24px}
.gft-main h1{font-size:1.4rem;margin:0 0 4px}
.gft-sub{color:#8b949e;margin:0 0 16px}
.gft-controls{display:flex;gap:20px;flex-wrap:wrap;align-items:center;border:1px solid #30363d;border-radius:8px;padding:12px;margin:0 0 12px}
.gft-fieldset{border:1px solid #30363d;border-radius:6px;margin:0}
.gft-chk{margin-right:12px;white-space:nowrap}
.gft-slider-wrap{display:flex;gap:8px;align-items:center}
.gft-status{color:#3fb950;margin:8px 0}
.gft-table{border-collapse:collapse;width:100%}
.gft-table caption{text-align:left;color:#8b949e;padding:4px 0}
.gft-table th,.gft-table td{border:1px solid #30363d;padding:6px 10px;text-align:left}
.gft-table thead th{background:#161b22}
.gft-table tbody tr[tabindex]{cursor:pointer}
.gft-table tbody tr:focus-visible{outline:2px solid #58a6ff;outline-offset:-2px}
.gft-sel{background:#1f6feb55}
.gft-table tr[hidden]{display:none}
.gft-foot{color:#8b949e;margin-top:16px;font-size:0.85rem}
"""

JS = r"""\
(function () {
  var rows = [].slice.call(document.querySelectorAll('.gft-table tbody tr'));
  var boxes = [].slice.call(document.querySelectorAll('.gft-chk input'));
  var slider = document.getElementById('gft-thresh');
  var out = document.getElementById('gft-thresh-val');
  var status = document.getElementById('gft-status');
  function visible() { return rows.filter(function (r) { return !r.hidden; }); }
  function apply() {
    var th = parseFloat(slider.value);
    out.textContent = th.toFixed(2);
    var ms = boxes.filter(function (b) { return b.checked; })
                  .map(function (b) { return b.value; });
    var shown = 0;
    rows.forEach(function (r) {
      var ok = ms.indexOf(r.getAttribute('data-model')) !== -1 &&
               parseFloat(r.getAttribute('data-iou')) >= th;
      r.hidden = !ok;
      if (ok) { shown++; }
    });
    status.textContent = shown + ' of ' + rows.length +
      ' tasks shown (IoU \u2265 ' + th.toFixed(2) + ')';
  }
  function focusRow(next) {
    var vis = visible();
    if (!vis.length) { return; }
    var cur = vis.indexOf(document.activeElement);
    if (cur === -1) { cur = 0; }
    next = Math.min(Math.max(next, 0), vis.length - 1);
    vis.forEach(function (r) { r.tabIndex = -1; });
    vis[next].tabIndex = 0;
    vis[next].focus();
  }
  boxes.forEach(function (b) { b.addEventListener('change', apply); });
  slider.addEventListener('input', apply);
  document.querySelector('.gft-table').addEventListener('keydown', function (e) {
    var vis = visible();
    var cur = vis.indexOf(document.activeElement);
    if (e.key === 'Enter' || e.key === ' ') {
      if (cur === -1) { return; }
      var el = document.activeElement;
      var sel = el.getAttribute('aria-selected') === 'true';
      el.setAttribute('aria-selected', sel ? 'false' : 'true');
      el.classList.toggle('gft-sel', !sel);
      e.preventDefault();
      return;
    }
    if (e.key === 'ArrowDown') { focusRow(cur + 1); e.preventDefault(); }
    else if (e.key === 'ArrowUp') { focusRow(cur - 1); e.preventDefault(); }
    else if (e.key === 'Home') { focusRow(0); e.preventDefault(); }
    else if (e.key === 'End') { focusRow(1e9); e.preventDefault(); }
  });
  apply();
})();
"""


def fail(kind: str, msg: str) -> None:
    print(f"gft: {kind}: {msg}", file=sys.stderr)
    raise SystemExit(2)


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _finite(v) -> bool:
    return _is_num(v) and v == v and v not in (float("inf"), float("-inf"))


def synth_tasks(seed: int, n: int, models: tuple) -> list:
    """DETERMINISM + ORDER laws: exactly one rng draw per task (iou),
    round-robin models, cycling prompt templates x objects."""
    rng = random.Random(seed)
    out = []
    for i in range(n):
        obj = OBJECTS[i % len(OBJECTS)]
        tmpl = PROMPT_TEMPLATES[i % len(PROMPT_TEMPLATES)]
        out.append({
            "id": f"gt_{i:04d}",
            "model": models[i % len(models)],
            "prompt": tmpl.format(obj=obj),
            "iou": round(rng.uniform(0.05, 0.99), IOU_DEC),
        })
    return out


def _check_iou(v, where: str) -> float:
    if not _finite(v):
        fail("bad_iou", f"{where}: {v!r} not a finite number")
    if not (0.0 <= float(v) <= 1.0):
        fail("bad_iou", f"{where}: {v!r} outside [0,1]")
    return round(float(v), IOU_DEC)


def _check_str(v, kind: str, where: str) -> str:
    if not isinstance(v, str) or not v.strip():
        fail(kind, f"{where}: {v!r} not a non-empty string")
    return v.strip()


def validate(doc) -> tuple:
    if not isinstance(doc, dict):
        fail("not_object", "top level must be a JSON object")
    title = doc.get("title", DEFAULT_TITLE)
    if not isinstance(title, str) or not title.strip():
        fail("bad_title", f"title {title!r} not a non-empty string")
    title = title.strip()
    tasks_in = doc.get("tasks")
    if tasks_in is None:
        seed = doc.get("seed")
        n = doc.get("n_tasks")
        if seed is None or n is None:
            fail("synthetic_incomplete", "tasks, or both seed and n_tasks, required")
        if not _finite(seed) or int(seed) != seed or seed < 0:
            fail("bad_seed", f"seed {seed!r} not an int >= 0")
        if not _finite(n) or int(n) != n or n < 1:
            fail("bad_n_tasks", f"n_tasks {n!r} not an int >= 1")
        models_raw = doc.get("models", list(DEFAULT_MODELS))
        if not isinstance(models_raw, list) or not models_raw:
            fail("bad_models", f"models {models_raw!r} not a non-empty list")
        models = tuple(_check_str(m, "bad_models", f"models[{i}]")
                       for i, m in enumerate(models_raw))
        if len(set(models)) != len(models):
            fail("bad_models", "models must be unique")
        return title, synth_tasks(int(seed), int(n), models), "synthetic"
    if not isinstance(tasks_in, list):
        fail("bad_tasks", f"tasks {type(tasks_in).__name__} not a list")
    if not tasks_in:
        fail("empty_tasks", "tasks list is empty")
    out = []
    for i, t in enumerate(tasks_in):
        where = f"tasks[{i}]"
        if not isinstance(t, dict):
            fail("bad_task", f"{where} not an object")
        for key in ("model", "prompt", "iou"):
            if key not in t:
                fail("bad_task", f"{where} missing '{key}'")
        model = _check_str(t["model"], "bad_model", f"{where}.model")
        prompt = _check_str(t["prompt"], "bad_prompt", f"{where}.prompt")
        iou = _check_iou(t["iou"], f"{where}.iou")
        out.append({"id": f"gt_{i:04d}", "model": model,
                    "prompt": prompt, "iou": iou})
    return title, out, "explicit"


def summarize(tasks: list) -> dict:
    """TOTALS law: per-model counts sum == n; pass@threshold = COCO law."""
    models: dict = {}
    for t in tasks:
        models[t["model"]] = models.get(t["model"], 0) + 1
    passed = sum(1 for t in tasks if t["iou"] >= THRESHOLD)
    mean = round(sum(t["iou"] for t in tasks) / len(tasks), IOU_DEC)
    return {"n": len(tasks), "models": models,
            "pass_at_threshold": passed, "mean_iou": mean}


def esc(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def render(title: str, tasks: list, st: dict) -> str:
    models = list(st["models"])  # first-appearance order (ORDER law)
    L = []
    L.append("<!DOCTYPE html>")
    L.append('<html lang="en">')
    L.append("<head>")
    L.append('<meta charset="utf-8">')
    L.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    L.append(f"<title>{esc(title)} — grounding filter table</title>")
    L.append("<style>")
    L.append(CSS)
    L.append("</style>")
    L.append("</head>")
    L.append('<body class="gft-body">')
    L.append('<main class="gft-main">')
    L.append(f"<h1>{esc(title)} — grounding benchmark tasks</h1>")
    L.append(f'<p class="gft-sub">{st["n"]} tasks · {len(models)} models · '
             f"COCO threshold {THRESHOLD:.2f} · keys: ArrowUp/ArrowDown/Home/End "
             "move, Enter/Space select</p>")
    L.append('<section class="gft-controls" aria-label="Filters">')
    L.append('<fieldset class="gft-fieldset"><legend>Model filter</legend>')
    for m in models:
        L.append(f'<label class="gft-chk"><input type="checkbox" value="{esc(m)}"'
                 f' checked> {esc(m)}</label>')
    L.append("</fieldset>")
    L.append('<div class="gft-slider-wrap">')
    L.append('<label for="gft-thresh">IoU threshold</label>')
    L.append(f'<input type="range" id="gft-thresh" min="0" max="1" '
             f'step="{SLIDER_STEP}" value="{THRESHOLD:.2f}">')
    L.append(f'<output for="gft-thresh" id="gft-thresh-val">'
             f"{THRESHOLD:.2f}</output>")
    L.append("</div>")
    L.append("</section>")
    L.append(f'<p class="gft-status" id="gft-status" aria-live="polite">'
             f"{st['n']} of {st['n']} tasks shown "
             f"(IoU ≥ {THRESHOLD:.2f})</p>")
    L.append('<table class="gft-table">')
    L.append("<caption>Grounding benchmark tasks by model and IoU</caption>")
    heads = ("task", "model", "prompt", "IoU", f"≥ {THRESHOLD:.2f}")
    L.append("<thead><tr>"
             + "".join(f'<th scope="col">{h}</th>' for h in heads)
             + "</tr></thead>")
    L.append("<tbody>")
    for i, t in enumerate(tasks):
        ti = "0" if i == 0 else "-1"
        passed = "yes" if t["iou"] >= THRESHOLD else "no"
        id_esc = esc(t["id"])
        m_esc = esc(t["model"])
        p_esc = esc(t["prompt"])
        iou_s = f"{t['iou']:.{IOU_DEC}f}"
        L.append(f'<tr tabindex="{ti}" data-model="{m_esc}" data-iou="{iou_s}" '
                 f'aria-selected="false">'
                 f'<th scope="row">{id_esc}</th><td>{m_esc}</td>'
                 f"<td>{p_esc}</td><td>{iou_s}</td><td>{passed}</td></tr>")
    L.append("</tbody>")
    L.append("</table>")
    data = json.dumps(tasks, ensure_ascii=False,
                      separators=(",", ":")).replace("</", "<\\/")
    L.append(f'<script type="application/json" id="gft-data">{data}</script>')
    L.append("<script>")
    L.append(JS)
    L.append("</script>")
    L.append('<footer class="gft-foot">schema ' + SCHEMA +
             " · zero-CDN · roving-tabindex keyboard nav (W3C WAI-ARIA APG)"
             "</footer>")
    L.append("</main>")
    L.append("</body>")
    L.append("</html>")
    return "\n".join(L) + "\n"


def read_doc(path: Path):
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        fail("io", f"{path}: {exc}")
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        fail("bad_json", f"{path}: {exc}")


def write_out(path: Path, html: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(html, encoding="utf-8")
    tmp.replace(path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="grounding-eval filterable table page (JSON->HTML)")
    ap.add_argument("input", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--title")
    args = ap.parse_args(argv)

    doc = read_doc(args.input)
    title, tasks, mode = validate(doc)
    if args.title is not None:
        title = _check_str(args.title, "bad_title", "--title")
    st = summarize(tasks)
    html = render(title, tasks, st)
    payload = {
        "schema": SCHEMA, "title": title, "mode": mode,
        "n": st["n"], "models": st["models"],
        "pass_at_threshold": st["pass_at_threshold"],
        "mean_iou": st["mean_iou"],
        "bytes": len(html.encode("utf-8")),
    }
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        write_out(args.out, html)
        print(f"wrote {args.out} ({payload['bytes']} bytes)")
    if args.json:
        print(json.dumps(payload, ensure_ascii=False))
    elif not args.out:
        sys.stdout.write(html)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
