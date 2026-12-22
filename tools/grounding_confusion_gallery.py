#!/usr/bin/env python3
"""grounding_confusion_gallery.py — grounding-pass confusion gallery CLI.

Reads a synthetic grounding dataset (cards with gt/pred boxes + an IoU
threshold) and renders ONE printable offline HTML gallery of bbox cards
(zero external CDN; inline SVG per card; @media print light flip), plus a
JSON receipt/envelope.

Schema: l3-portfolio/grounding-confusion-gallery/v1
{
  "title": str,
  "iou_threshold": number in [0, 1],
  "cards": [{"id": str, "caption": str,
             "boxes": [{"kind": "gt"|"pred",
                        "x": n, "y": n, "w": n>0, "h": n>0}]}]
}

Laws:
- Zero-CDN / offline: no <link>, no src=, no @import, no http(s) URL, no
  <img>, no url(); xmlns removed; every visual is inline SVG.
- VERDICT computed by the tool (never taken from input): a card with no
  pred box -> FN (IoU 0.0); else IoU >= threshold -> TP, else FP.
- IoU: axis-aligned intersection/union; rounded to 3 decimals in the
  envelope and in every displayed string (single source of truth).
- A11Y: every card SVG role=img with aria-label "Card <id>: <VERDICT>.
  IoU <v>. <caption>." (escaped); badges carry TEXT (color never alone);
  the page summary paragraph counts verdicts.
- PRINT: @media print flips body/card backgrounds to #fff and text dark.
- Determinism: card order = input order; no clock.
- Envelope: n_cards, counts {tp,fp,fn}, iou_threshold, per-card
  {id, iou, verdict, boxes}, html_bytes, html_sha256.
- CLI prefix gcf:; rc 0 ok / 2 load / 3 validation.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/grounding-confusion-gallery/v1"
PREFIX = "gcf"

SCENE_W, SCENE_H = 100, 70

BG = "#0d1117"
CARD_BG = "#161b22"
BORDER = "#30363d"
FG = "#c9d1d9"
MUTED = "#8b949e"
GT_COLOR = "#3fb950"
PRED_COLOR = "#58a6ff"

CSS = (
    "<style>"
    "body{background:" + BG + ";color:" + FG +
    ";font:13px/1.45 system-ui,sans-serif;margin:0;padding:16px}"
    "h1{font:600 16px system-ui,sans-serif;margin:0 0 4px}"
    ".gcf-sum{color:" + MUTED + ";margin:0 0 12px}"
    ".gcf-grid{display:flex;flex-wrap:wrap;gap:12px}"
    ".gcf-card{flex:1 1 220px;max-width:260px;margin:0;"
    "border:1px solid " + BORDER + ";border-radius:8px;"
    "padding:8px;background:" + CARD_BG + "}"
    ".gcf-card svg{width:100%;height:auto;display:block;"
    "background:" + BG + ";border-radius:6px}"
    ".gcf-gt{fill:none;stroke:" + GT_COLOR + ";stroke-width:1.6}"
    ".gcf-pred{fill:none;stroke:" + PRED_COLOR + ";stroke-width:1.6}"
    "figcaption{margin-top:6px}"
    ".gcf-badge{display:inline-block;color:#fff;font:600 10px system-ui,"
    "sans-serif;padding:1px 6px;border-radius:4px;margin-right:6px}"
    ".gcf-tp{background:#238636}.gcf-fp{background:#da3633}"
    ".gcf-fn{background:#9e6a03}"
    ".gcf-iou{font:10px system-ui,sans-serif;color:" + MUTED +
    ";margin-right:6px}"
    ".gcf-cap{font:11px system-ui,sans-serif;color:" + FG +
    ";display:block;margin-top:4px}"
    ".gcf-id{font:9px ui-monospace,monospace;color:" + MUTED +
    ";display:block;margin-top:2px}"
    "@media print{body{background:#fff;color:#111}"
    ".gcf-card{background:#fff;border-color:#999}"
    ".gcf-card svg{background:#fff}"
    ".gcf-cap,.gcf-sum{color:#111}.gcf-iou,.gcf-id{color:#333}}"
    "</style>"
)

FOOTER = ("grounding-confusion-gallery v1"
          " &middot; deterministic (no clock)"
          " &middot; zero-CDN &middot; offline-printable")


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def fnum(v):
    s = ("%.3f" % float(v)).rstrip("0").rstrip(".")
    return s if s else "0"


def num(v):
    f = float(v)
    if f == int(f):
        return str(int(f))
    return ("%.2f" % f).rstrip("0").rstrip(".")


def _boxes(card):
    gt = pred = None
    for b in card["boxes"]:
        if b["kind"] == "gt":
            gt = b
        else:
            pred = b
    return gt, pred


def iou(a, b):
    ix = max(0.0, min(a["x"] + a["w"], b["x"] + b["w"])
             - max(a["x"], b["x"]))
    iy = max(0.0, min(a["y"] + a["h"], b["y"] + b["h"])
             - max(a["y"], b["y"]))
    inter = ix * iy
    union = a["w"] * a["h"] + b["w"] * b["h"] - inter
    return inter / union if union > 0 else 0.0


def classify(card, thr):
    gt, pred = _boxes(card)
    if pred is None:
        return "FN", 0.0
    v = iou(gt, pred)
    return ("TP" if v >= thr else "FP"), v


def parse_doc(data):
    """Validate; return (doc, None) or (None, error_token)."""
    if not isinstance(data, dict):
        return None, "bad_schema"
    title = data.get("title")
    thr = data.get("iou_threshold")
    cards = data.get("cards")
    if not isinstance(title, str) or not isinstance(cards, list):
        return None, "bad_schema"
    if isinstance(thr, bool) or not isinstance(thr, (int, float)) \
            or not (0.0 <= float(thr) <= 1.0):
        return None, "bad_threshold"
    if not cards:
        return None, "no_cards"
    seen_ids = set()
    for c in cards:
        if not isinstance(c, dict) or not isinstance(c.get("id"), str) \
                or not isinstance(c.get("caption"), str) \
                or not isinstance(c.get("boxes"), list):
            return None, "bad_schema"
        if c["id"] in seen_ids:
            return None, "dup_id"
        seen_ids.add(c["id"])
        kinds = set()
        for b in c["boxes"]:
            if not isinstance(b, dict) or b.get("kind") not in ("gt", "pred"):
                return None, "bad_boxes"
            for k in ("x", "y", "w", "h"):
                v = b.get(k)
                if isinstance(v, bool) or not isinstance(v, (int, float)):
                    return None, "bad_coords"
            if b["w"] <= 0 or b["h"] <= 0 or b["x"] < 0 or b["y"] < 0:
                return None, "bad_coords"
            if b["kind"] in kinds:
                return None, "dup_kind"
            kinds.add(b["kind"])
        if "gt" not in kinds:
            return None, "no_gt"
    return {"title": title, "iou_threshold": float(thr), "cards": cards}, \
        None


def build_envelope(doc):
    thr = doc["iou_threshold"]
    counts = {"tp": 0, "fp": 0, "fn": 0}
    per = []
    for c in doc["cards"]:
        verdict, v = classify(c, thr)
        counts[verdict.lower()] += 1
        per.append({"id": c["id"], "iou": round(v, 3), "verdict": verdict,
                    "boxes": c["boxes"]})
    return {"schema": SCHEMA, "title": doc["title"],
            "n_cards": len(doc["cards"]), "iou_threshold": thr,
            "counts": counts, "cards": per}


def render_grid(doc):
    thr = doc["iou_threshold"]
    thr_s = fnum(thr)
    counts = {"TP": 0, "FP": 0, "FN": 0}
    for c in doc["cards"]:
        verdict, _ = classify(c, thr)
        counts[verdict] += 1
    out = []
    out.append('<h1>%s</h1>' % esc(doc["title"]))
    out.append('<p class="gcf-sum">%d cards: %d TP, %d FP, %d FN'
               ' @ IoU &ge; %s.</p>'
               % (len(doc["cards"]), counts["TP"], counts["FP"],
                  counts["FN"], thr_s))
    out.append('<div class="gcf-grid">')
    for k, c in enumerate(doc["cards"]):
        verdict, v = classify(c, thr)
        gt, pred = _boxes(c)
        vs = str(round(v, 3))
        label = "Card %s: %s. IoU %s. %s." % (c["id"], verdict, vs,
                                              c["caption"])
        out.append('<figure class="gcf-card" id="gcf-card-%d">' % k)
        out.append('<svg viewBox="0 0 %d %d" role="img" aria-label="%s">'
                   % (SCENE_W, SCENE_H, esc(label)))
        out.append('<rect class="gcf-gt" x="%s" y="%s" width="%s"'
                   ' height="%s"/>'
                   % (num(gt["x"]), num(gt["y"]), num(gt["w"]),
                      num(gt["h"])))
        if pred is not None:
            out.append('<rect class="gcf-pred" x="%s" y="%s" width="%s"'
                       ' height="%s"/>'
                       % (num(pred["x"]), num(pred["y"]), num(pred["w"]),
                          num(pred["h"])))
        out.append('</svg>')
        out.append('<figcaption>')
        out.append('<span class="gcf-badge gcf-%s">%s</span>'
                   % (verdict.lower(), verdict))
        if pred is not None:
            op = "&ge;" if verdict == "TP" else "&lt;"
            out.append('<span class="gcf-iou">IoU %s %s %s</span>'
                       % (vs, op, thr_s))
        else:
            out.append('<span class="gcf-iou">IoU %s (no prediction)</span>'
                       % vs)
        out.append('<span class="gcf-cap">%s</span>' % esc(c["caption"]))
        out.append('<span class="gcf-id">%s</span>' % esc(c["id"]))
        out.append('</figcaption>')
        out.append('</figure>')
    out.append('</div>')
    return "\n".join(out)


def render_page(doc):
    return ('<!doctype html>\n<html lang="en">\n<head>\n'
            '<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, '
            'initial-scale=1">\n'
            '<title>' + esc(doc["title"]) + '</title>\n' + CSS + '\n</head>'
            '\n<body>\n' + render_grid(doc) + '\n<footer>' + FOOTER
            + '</footer>\n</body>\n</html>\n')


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Grounding-pass confusion gallery CLI (JSON -> "
                    "printable offline HTML card gallery).")
    ap.add_argument("data", help="dataset JSON path")
    ap.add_argument("--out", help="output DIR (preview.html[, results.json])")
    ap.add_argument("--json", action="store_true",
                    help="print envelope JSON on stdout")
    ap.add_argument("--snippet", action="store_true",
                    help="print only the gallery markup on stdout")
    ap.add_argument("--quiet", action="store_true", help="no stdout")
    a = ap.parse_args(argv)
    try:
        data = json.loads(Path(a.data).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        print("gcf: load error: %s" % e, file=sys.stderr)
        return 2
    doc, err = parse_doc(data)
    if err:
        print("gcf: %s" % err, file=sys.stderr)
        return 3
    env = build_envelope(doc)
    page = render_page(doc)
    env["html_bytes"] = len(page.encode("utf-8"))
    env["html_sha256"] = hashlib.sha256(page.encode("utf-8")).hexdigest()
    if a.out:
        outdir = Path(a.out)
        outdir.mkdir(parents=True, exist_ok=True)
        p = outdir / "preview.html"
        p.write_text(page, encoding="utf-8")
        print("gcf: wrote %s (%d B)" % (p, env["html_bytes"]),
              file=sys.stderr)
        if a.json:
            jp = outdir / "results.json"
            jp.write_text(json.dumps(env, indent=2, sort_keys=True) + "\n",
                          encoding="utf-8")
            print("gcf: wrote %s" % jp, file=sys.stderr)
    if a.quiet:
        pass
    elif a.json:
        print(json.dumps(env, indent=2, sort_keys=True))
    elif a.snippet:
        print(render_grid(doc))
    else:
        sys.stdout.write(page)
    return 0


if __name__ == "__main__":
    sys.exit(main())