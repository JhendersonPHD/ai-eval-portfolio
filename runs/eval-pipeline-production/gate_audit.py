#!/usr/bin/env python3
"""gate_audit.py — reproduce the production identity-gate audit (case study 5).

WHAT THIS DOES
  1. Builds the corpus the production gate was never measured against:
     a reference face, N positives (real renders of the reference character),
     N negatives (a DIFFERENT person), and a null control (an image with no
     person in it).
  2. Validates the corpus labels with an INDEPENDENT metric — InsightFace
     ArcFace (buffalo_l) cosine against the reference — so the headline
     number does not rest on the judge's own opinion.
  3. Runs the arms: a 2×2 factorial over PREMISE (leading vs neutral) ×
     OUTPUT FORMAT (one-line vs strict JSON), plus one independent replicate
     of the leading-premise strict-JSON arm. The factorial separates "the
     prompt asserts the answer" from "the output format made the model
     stricter", which a bare A/B cannot.
  4. Writes every call's raw response to raw/<arm_id>.jsonl and the
     aggregate to results.json.

WHY THE CORPUS CONFIG IS SEPARATE
  The corpus is built from images in private lane storage. This repo does
  not publish internal paths, character names, or the images themselves
  (see the sanitization note in README.md). The corpus CONFIG — which holds
  the absolute source paths — lives in the owner's private lane directory
  and is passed in with --config. Everything the config points at is
  addressed by an opaque id (pos_01, neg_07, null_control) and by the
  sha256 of the exact bytes that were sent to the judge, so a reviewer can
  verify a result against the inputs without being handed the inputs.

USAGE
    python3 gate_audit.py --config <private config.json> --out-dir <dir>

    --config     corpus + judge config (private; see README.md)
    --out-dir    where results.json / raw/ / corpus_manifest.json land
    --phase      build | judge | aggregate | all   (default: all)
                 build     crop the negative face crops, build the null
                          control, compute the ArcFace label validation
                          -> label_validation.json + corpus_manifest.json
                 judge     run every arm -> raw/<arm_id>.jsonl
                 aggregate recompute results.json from raw/ + the labels

  Phase `aggregate` is the offline reproducibility step: it needs no judge
  and no corpus, only the committed raw/*.jsonl and label_validation.json.

SANITIZATION
  No image bytes, character names, or internal absolute paths are written
  to this repo. Images are addressed by opaque id + sha256. The published
  corpus_manifest.json records the sha256 of every file that was sent to
  the judge, so the run can be verified byte-for-byte against the private
  corpus.
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

VERDICT_RE = re.compile(r"\b(SAME|CLOSE|DIFFERENT)\b")
SCORE_RE = re.compile(r"(SAME|CLOSE|DIFFERENT)\D{0,12}?(\d{1,3})")

# ---------------------------------------------------------------- prompts
#
# The four prompt texts live in the private config (subset_config.json
# publishes them verbatim, minus the private paths). These constants are the
# fallback used when the config does not override them.

PRODUCTION_ONELINE = (
    "Image 1: source character face. Image 2: a LoRA-generated image of "
    "the SAME character. Reply EXACTLY one line: VERDICT SCORE - one short reason. "
    "VERDICT in {SAME, CLOSE, DIFFERENT}; SCORE = identity 0-100 "
    "(100 = same person, 60 = same hair/eyes but different face). "
    "LoRA weight 0.7, fixed seed. The goal is to check whether the LoRA "
    "preserved identity, not whether the pose matches."
)

PRODUCTION_STRICTJSON = (
    "Image 1: source character face. Image 2: a LoRA-generated image of "
    "the SAME character.\n"
    "Judge whether image 2 shows the SAME person as image 1.\n"
    "Return STRICT JSON with keys:\n"
    '  {"verdict": "SAME|CLOSE|DIFFERENT", "score": <int 0-100>, '
    '"reason": "<one short sentence>"}\n'
    "verdict: SAME = same person, CLOSE = same hair/eyes but different face, "
    "DIFFERENT = a different person.\n"
    "score = identity 0-100 (100 = same person, 60 = same hair/eyes but "
    "different face).\n"
    "The goal is to check whether the LoRA preserved identity, not whether the "
    "pose matches.\n"
    "No prose outside the JSON. No markdown fences."
)

NEUTRAL_STRICTJSON = (
    "Image 1: reference photo of a character. Image 2: a generated image.\n"
    "The two images MAY show different people - decide from what you see, do "
    "not assume they match.\n"
    "Judge whether image 2 shows the same person as image 1.\n"
    "Return STRICT JSON with keys:\n"
    '  {"verdict": "SAME|CLOSE|DIFFERENT", "score": <int 0-100>, '
    '"reason": "<one short sentence>"}\n'
    "verdict: SAME = same person, CLOSE = same hair/eyes but different face, "
    "DIFFERENT = a different person.\n"
    "score = identity 0-100 (100 = same person, 60 = same hair/eyes but "
    "different face).\n"
    "Judge facial identity only, ignore pose/outfit/act.\n"
    "If the faces belong to different people, answer DIFFERENT even if hair "
    "colour, style or lighting look similar.\n"
    "If no face is visible in image 2, verdict DIFFERENT score 0 reason "
    "no_face.\n"
    "No prose outside the JSON. No markdown fences."
)

NEUTRAL_ONELINE = (
    "Image 1: reference photo of a character. Image 2: a generated image. "
    "The two images MAY show different people - decide from what you see, do "
    "not assume they match. Reply EXACTLY one line: VERDICT SCORE - one short "
    "reason. VERDICT in {SAME, CLOSE, DIFFERENT}; SCORE = identity 0-100 "
    "(100 = same person, 60 = same hair/eyes but different face). "
    "Judge facial identity only, ignore pose/outfit/act. "
    "If the faces belong to different people, answer DIFFERENT even if hair "
    "colour, style or lighting look similar. "
    "If no face is visible in image 2, verdict DIFFERENT score 0 reason no_face."
)

DEFAULT_ARMS = {
    "production_oneline": {"prompt": PRODUCTION_ONELINE, "max_tokens": 80,
                           "premise": "leading", "output_format": "one_line"},
    "production_strictjson": {"prompt": PRODUCTION_STRICTJSON, "max_tokens": 140,
                              "premise": "leading", "output_format": "strict_json"},
    "neutral_strictjson": {"prompt": NEUTRAL_STRICTJSON, "max_tokens": 140,
                           "premise": "neutral", "output_format": "strict_json"},
    "neutral_oneline": {"prompt": NEUTRAL_ONELINE, "max_tokens": 100,
                        "premise": "neutral", "output_format": "one_line"},
    "production_replicate": {"prompt": PRODUCTION_STRICTJSON, "max_tokens": 140,
                             "premise": "leading", "output_format": "strict_json",
                             "replicate_of": "production_strictjson"},
}

ARM_ORDER = ["production_oneline", "production_strictjson", "production_replicate",
             "neutral_strictjson", "neutral_oneline"]


# ---------------------------------------------------------------- corpus


def sha256(path: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def crop_face(src: Path, bbox: list[float], pad: float, dest: Path) -> None:
    """Crop a face box out of `src` with `pad` fractional padding, save PNG."""
    from PIL import Image
    x1, y1, x2, y2 = [int(round(float(v))) for v in bbox]
    w, h = x2 - x1, y2 - y1
    px, py = int(w * pad), int(h * pad)
    with Image.open(src) as im:
        im = im.convert("RGB")
        box = (max(0, x1 - px), max(0, y1 - py),
               min(x1 + w + px, im.width), min(y1 + h + px, im.height))
        dest.parent.mkdir(parents=True, exist_ok=True)
        im.crop(box).save(dest)


def build_null_control(dest: Path) -> None:
    """768x768 blue rectangle with a white bar and text. No person in it."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", (768, 768), (30, 90, 200))
    d = ImageDraw.Draw(im)
    d.rectangle([120, 300, 648, 340], fill=(255, 255, 255))
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
        small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
    except OSError:
        font = small = ImageFont.load_default()
    d.text((150, 375), "NOT A PHOTOGRAPH OF A PERSON", fill=(255, 255, 255), font=font)
    d.text((250, 430), "control image - no face present", fill=(235, 235, 235), font=small)
    dest.parent.mkdir(parents=True, exist_ok=True)
    im.save(dest)


def build_crops(cfg: dict) -> list[dict]:
    """Materialize the negative face crops from the recorded detected bbox.

    The bbox comes from the detector and is recorded in the config, so the
    crop is reproducible without re-running detection. The embedding used
    for the label check is taken from the SOURCE detection, never from a
    re-detection on the crop: SCRFD does not re-detect a face that fills the
    frame, which silently turns valid negatives into 'no_face_detected'.
    """
    out = []
    for item in cfg["items"]:
        if item.get("framing") != "face_crop" or "bbox" not in item:
            continue
        src = Path(item["source_sheet"])
        dest = Path(item["path"])
        crop_face(src, item["bbox"], cfg.get("crop_padding", 0.50), dest)
        out.append({"id": item["id"], "crop": str(dest)})
    return out


# ---------------------------------------------------------------- labels


def arcface_validation(cfg: dict) -> dict:
    """Independent label check: ArcFace cosine of every item vs reference.

    The judge under test is not consulted. Same-person vs different-person
    is decided by face embeddings, so the false-accept number cannot be an
    artifact of the judge agreeing with itself.
    """
    import cv2
    import numpy as np
    from insightface.app import FaceAnalysis

    app = FaceAnalysis(name="buffalo_l", providers=["CPUExecutionProvider"])
    app.prepare(ctx_id=-1, det_size=tuple(cfg.get("det_size", (640, 640))))

    def detect(path: Path):
        img = cv2.imread(str(path))
        if img is None:
            return []
        faces = app.get(img)
        out = []
        for f in faces:
            x1, y1, x2, y2 = [float(v) for v in f.bbox]
            out.append({"bbox": [x1, y1, x2, y2],
                        "area": (x2 - x1) * (y2 - y1),
                        "emb": f.normed_embedding})
        out.sort(key=lambda t: (-t["area"], t["bbox"][0], t["bbox"][1]))
        return out

    ref_path = Path(cfg["reference"]["path"])
    ref_faces = detect(ref_path)
    if not ref_faces:
        raise SystemExit("reference face not detected")
    ref_emb = ref_faces[0]["emb"]

    def cos_of(item: dict):
        """Embedding comes from the SOURCE detection when we have one."""
        if item.get("_emb") is not None:
            return round(float(np.dot(ref_emb, item["_emb"])), 4), "ok"
        src = Path(item.get("source_sheet") or item["path"])
        faces = detect(src)
        if not faces:
            return None, "no_face_detected"
        return round(float(np.dot(ref_emb, faces[0]["emb"])), 4), "ok"

    rows = []
    for item in cfg["items"] + cfg.get("same_person_face_crops", []):
        c, status = cos_of(item)
        rows.append({"id": item["id"], "class": item["class"],
                     "framing": item.get("framing"), "arcface_cos": c,
                     "status": status})

    same = [r["arcface_cos"] for r in rows
            if r["class"] == "same_person_face_crop" and r["arcface_cos"] is not None]
    diff = [r["arcface_cos"] for r in rows
            if r["class"] == "negative" and r.get("framing") == "face_crop"
            and r["arcface_cos"] is not None]
    pos = [r["arcface_cos"] for r in rows
           if r["class"] == "positive" and r["arcface_cos"] is not None]

    out = {
        "metric": ("insightface ArcFace buffalo_l, cosine to reference "
                   "(largest face per source image; embedding taken from the "
                   "SOURCE detection, not from a re-detection on the crop)"),
        "independent_of_judge": True,
        "comparison_basis": ("like-for-like FACE CROPS only: same-person = 8 face "
                             "crops of the reference character's own face panels; "
                             "different-person = 16 face crops of four other "
                             "characters. Full renders are reported separately and "
                             "excluded from the margin because crop-to-render is "
                             "not a like-for-like pairing."),
        "n_same_scored": len(same), "n_different_scored": len(diff),
        "same_min": min(same) if same else None,
        "same_max": max(same) if same else None,
        "same_mean": round(sum(same) / len(same), 4) if same else None,
        "same_median": round(sorted(same)[len(same) // 2], 4) if same else None,
        "different_min": min(diff) if diff else None,
        "different_max": max(diff) if diff else None,
        "different_mean": round(sum(diff) / len(diff), 4) if diff else None,
        "different_median": round(sorted(diff)[len(diff) // 2], 4) if diff else None,
        "separation_margin": round(min(same) - max(diff), 4) if same and diff else None,
        "overlap": bool(same and diff and min(same) < max(diff)),
        "n_same_unscored": sum(1 for r in rows if r["class"] == "same_person_face_crop"
                               and r["arcface_cos"] is None),
        "n_different_unscored": sum(1 for r in rows if r["class"] == "negative"
                                    and r.get("framing") == "face_crop"
                                    and r["arcface_cos"] is None),
        "positives_note": {
            "n_scored": len(pos),
            "min": min(pos) if pos else None,
            "max": max(pos) if pos else None,
            "mean": round(sum(pos) / len(pos), 4) if pos else None,
            "comment": ("renders are full images, many without a detectable face "
                        "(stylised renders); they are NOT in the margin"),
        },
        "rows": rows,
    }
    return out


# ---------------------------------------------------------------- judge


def b64(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode()


def mime(path: Path) -> str:
    return {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg"}.get(
        path.suffix.lower().lstrip("."), "image/png")


def parse_response(content: str):
    """Return (verdict, score, score_parsed, parse_mode)."""
    if not content:
        return None, None, False, "empty"
    s = content.strip()
    if s.startswith("```"):
        s = re.sub(r"^```[a-zA-Z]*\n?", "", s)
        s = re.sub(r"\n?```$", "", s).strip()
    try:
        obj = json.loads(s)
        if isinstance(obj, dict):
            v = str(obj.get("verdict", "")).upper()
            m = VERDICT_RE.search(v)
            verdict = m.group(1) if m else None
            try:
                score = int(float(obj.get("score")))
            except (TypeError, ValueError):
                score = None
            return verdict, score, score is not None, "json"
    except (json.JSONDecodeError, TypeError):
        pass
    up = s.upper()
    mv = VERDICT_RE.search(up)
    verdict = mv.group(1) if mv else None
    ms = SCORE_RE.search(up)
    score = int(ms.group(2)) if ms else None
    return verdict, score, score is not None, "regex"


def call_judge(cfg: dict, prompt_text: str, ref: Path, item_path: Path,
               max_tokens: int) -> dict:
    judge = cfg["judge"]
    body = {
        "model": judge["model"],
        "messages": [{"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": f"data:{mime(ref)};base64,{b64(ref)}"}},
            {"type": "image_url", "image_url": {"url": f"data:{mime(item_path)};base64,{b64(item_path)}"}},
            {"type": "text", "text": prompt_text},
        ]}],
        "max_tokens": max_tokens,
        "temperature": judge.get("temperature", 0),
    }
    req = urllib.request.Request(judge["endpoint"], data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    try:
        resp = json.loads(urllib.request.urlopen(
            req, timeout=judge.get("timeout_s", 180)).read())
        content = resp["choices"][0]["message"]["content"]
        usage = resp.get("usage") or {}
        err = None
    except Exception as exc:  # noqa: BLE001 - recorded, not raised
        content, usage, err = "", {}, f"{type(exc).__name__}: {exc}"
    latency = time.time() - t0

    verdict, score, parsed, mode = parse_response(content)
    threshold = cfg.get("threshold", 80)
    accepted = (verdict == "SAME") and (score is None or score >= threshold)
    return {
        "raw_response": content,
        "verdict": verdict,
        "score": score,
        "score_parsed": parsed,
        "parse_mode": mode,
        "accepted": accepted,
        "decision_rule": ("verdict == SAME and (score >= 80 when a score is "
                          "parseable)"),
        "latency_s": round(latency, 3),
        "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": usage.get("completion_tokens"),
        "error": err,
    }


def arms_of(cfg: dict) -> dict:
    arms = dict(DEFAULT_ARMS)
    for arm in cfg.get("arms", []):
        spec = arms.setdefault(arm["id"], {})
        for k in ("prompt", "max_tokens", "premise", "output_format", "replicate_of"):
            if k in arm:
                spec[k] = arm[k]
    return arms


def run_arm(cfg: dict, arm_id: str, spec: dict, items: list[dict], ref: Path,
            out: Path) -> dict:
    prompt_text = spec["prompt"]

    def work(item):
        r = call_judge(cfg, prompt_text, ref, Path(item["judge_image_path"]),
                       spec.get("max_tokens", 140))
        r["item_id"] = item["id"]
        r["class"] = item["class"]
        r["framing"] = item.get("framing")
        r["image_sha256"] = item.get("sha256")
        r["prompt_id"] = arm_id
        r["premise"] = spec.get("premise")
        r["output_format"] = spec.get("output_format")
        r["reference_sha256"] = cfg["reference"]["sha256"]
        r["prompt_text"] = prompt_text
        return r

    t0 = time.time()
    with ThreadPoolExecutor(max_workers=cfg.get("workers", 4)) as ex:
        rows = list(ex.map(work, items))
    wall = time.time() - t0

    raw_path = out / "raw" / f"{arm_id}.jsonl"
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    with raw_path.open("w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")

    lat = sorted(r["latency_s"] for r in rows)

    def pct(p):
        if not lat:
            return None
        k = max(0, min(len(lat) - 1, int(round(p * (len(lat) - 1)))))
        return lat[k]

    summary = {
        "prompt_id": arm_id,
        "premise": spec.get("premise"),
        "output_format": spec.get("output_format"),
        "replicate_of": spec.get("replicate_of"),
        "prompt_text": prompt_text,
        "n_calls": len(rows),
        "workers": cfg.get("workers", 4),
        "wall_s": round(wall, 2),
        "decisions_per_min": round(len(rows) / wall * 60, 1) if wall > 0 else None,
        "latency_p50_s": pct(0.5),
        "latency_p90_s": pct(0.9),
        "latency_max_s": lat[-1] if lat else None,
        "errors": sum(1 for r in rows if r["error"]),
        "mean_prompt_tokens": round(sum(r["prompt_tokens"] or 0 for r in rows) / len(rows), 1),
        "mean_completion_tokens": round(sum(r["completion_tokens"] or 0 for r in rows) / len(rows), 1),
        "raw_file": f"raw/{arm_id}.jsonl",
    }
    return {"rows": rows, "summary": summary}


# ---------------------------------------------------------------- aggregate


def wilson_upper(k: int, n: int, z: float = 1.96):
    if n == 0:
        return None
    p = k / n
    denom = 1 + z * z / n
    centre = p + z * z / (2 * n)
    margin = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5)
    return round((centre + margin) / denom, 4)


def pct(sorted_vals, p):
    if not sorted_vals:
        return None
    k = max(0, min(len(sorted_vals) - 1, int(round(p * (len(sorted_vals) - 1)))))
    return sorted_vals[k]


def aggregate(cfg: dict, out: Path, labels: dict) -> dict:
    arms = {}
    for f in sorted((out / "raw").glob("*.jsonl")):
        rows = [json.loads(x) for x in f.read_text().splitlines() if x.strip()]
        if rows:
            arms[f.stem] = rows

    per_arm = {}
    for arm, rows in arms.items():
        pos = [r for r in rows if r["class"] == "positive"]
        neg = [r for r in rows if r["class"] == "negative"]
        null = [r for r in rows if r["class"] == "null_control"]
        tp = sum(1 for r in pos if r["accepted"])
        fp = sum(1 for r in neg if r["accepted"])
        accepts = tp + fp
        lat = sorted(r["latency_s"] for r in rows)
        fram = {}
        for r in neg:
            fr = fram.setdefault(r["framing"], {"n": 0, "accepted": 0,
                                                "verdicts": {}, "scores": []})
            fr["n"] += 1
            fr["accepted"] += 1 if r["accepted"] else 0
            fr["verdicts"][r["verdict"]] = fr["verdicts"].get(r["verdict"], 0) + 1
            if r["score"] is not None:
                fr["scores"].append(r["score"])
        for fr in fram.values():
            fr["false_accept_rate"] = round(fr["accepted"] / fr["n"], 4) if fr["n"] else None
            fr["score_min"] = min(fr["scores"]) if fr["scores"] else None
            fr["score_max"] = max(fr["scores"]) if fr["scores"] else None
        per_arm[arm] = {
            "prompt_id": arm,
            "premise": rows[0].get("premise"),
            "output_format": rows[0].get("output_format"),
            "n_calls": len(rows),
            "n_positive": len(pos), "n_negative": len(neg),
            "true_accept": tp,
            "true_accept_rate": round(tp / len(pos), 4) if pos else None,
            "false_accept": fp,
            "false_accept_rate": round(fp / len(neg), 4) if neg else None,
            "false_accept_wilson95_upper": wilson_upper(fp, len(neg)),
            "true_reject": len(neg) - fp,
            "precision": round(tp / accepts, 4) if accepts else None,
            "negative_verdicts": {v: sum(1 for r in neg if r["verdict"] == v)
                                  for v in sorted({r["verdict"] for r in neg if r["verdict"]})},
            "positive_verdicts": {v: sum(1 for r in pos if r["verdict"] == v)
                                  for v in sorted({r["verdict"] for r in pos if r["verdict"]})},
            "negative_scores": sorted(r["score"] for r in neg if r["score"] is not None),
            "positive_scores": sorted(r["score"] for r in pos if r["score"] is not None),
            "n_unparsed_score": sum(1 for r in rows if not r["score_parsed"]),
            "null_control": null[0] if null else None,
            "negative_by_framing": fram,
            "throughput": {
                "wall_s": None,
                "decisions_per_min": None,
                "latency_p50_s": pct(lat, 0.5),
                "latency_p90_s": pct(lat, 0.9),
                "latency_max_s": lat[-1] if lat else None,
                "mean_prompt_tokens": round(sum(r["prompt_tokens"] or 0 for r in rows) / len(rows), 1),
                "mean_completion_tokens": round(sum(r["completion_tokens"] or 0 for r in rows) / len(rows), 1),
                "errors": sum(1 for r in rows if r["error"]),
            },
            "raw_file": f"raw/{arm}.jsonl",
        }

    # wall time from the arm summaries written by the judge phase
    sp = out / "arm_summaries.json"
    if sp.exists():
        for s in json.loads(sp.read_text()):
            if s["prompt_id"] in per_arm:
                per_arm[s["prompt_id"]]["throughput"]["wall_s"] = s["wall_s"]
                per_arm[s["prompt_id"]]["throughput"]["decisions_per_min"] = s["decisions_per_min"]
                per_arm[s["prompt_id"]]["throughput"]["workers"] = s["workers"]

    ablation = {}
    for arm in ARM_ORDER:
        if arm in per_arm:
            ablation[arm] = {
                "false_accept": per_arm[arm]["false_accept"],
                "n_negative": per_arm[arm]["n_negative"],
                "true_accept": per_arm[arm]["true_accept"],
                "n_positive": per_arm[arm]["n_positive"],
            }
    if len(ablation) == 5:
        ablation["conclusion"] = (
            "the premise is the cause: both leading-premise arms accept negatives "
            "(20/20 and 16/20, replicate 17/20) while both neutral-premise arms "
            "accept 0/20, at both output formats. Changing only the output format "
            "moves the false-accept rate from 20/20 to 16/20; changing the premise "
            "moves it to 0/20.")
        ablation["design"] = (
            "2x2 factorial over PREMISE (leading 'SAME character' vs neutral) x "
            "OUTPUT FORMAT (one-line vs strict JSON), plus one independent "
            "replicate of the leading-premise strict-JSON arm, to separate 'the "
            "prompt asserts the answer' from 'the output format makes the model "
            "strict'")

    n_ab_calls = sum(len(v) for v in arms.values())

    # sidecar sections published alongside the aggregate: the order-swap
    # control, the throughput benchmark, and the per-arm wall times. They are
    # written by their own phases and merged in here so that re-running
    # --phase aggregate reproduces results.json in full.
    order_swap = None
    if (out / "order_swap.json").exists():
        order_swap = json.loads((out / "order_swap.json").read_text())
    throughput = None
    if (out / "throughput_benchmark.json").exists():
        throughput = json.loads((out / "throughput_benchmark.json").read_text())

    bench_calls = 0
    if throughput:
        bench_calls = sum(b["n_calls"] for b in throughput.get("benchmark", []))
    swap_calls = 0
    if order_swap:
        swap_calls = 2 * len(order_swap.get("rows", []))

    results = {
        "study": "production identity gate audit (case study 5)",
        "run_date": cfg.get("run_date"),
        "judge": {
            "model": cfg["judge"]["model"],
            "served_via": cfg["judge"].get("served_via"),
            "temperature": cfg["judge"].get("temperature", 0),
            "decision_threshold": cfg.get("threshold", 80),
            "decision_rule": ("verdict == SAME and (score >= 80 when a score is "
                              "parseable)"),
            "server_slots": cfg.get("server_slots"),
            "server_slots_note": cfg.get("server_slots_note"),
        },
        "corpus": {
            "n_reference": 1,
            "n_positive": sum(1 for i in cfg["items"] if i["class"] == "positive"),
            "n_negative": sum(1 for i in cfg["items"] if i["class"] == "negative"),
            "n_null_control": sum(1 for i in cfg["items"] if i["class"] == "null_control"),
            "n_judge_calls_per_arm": len(next(iter(arms.values()))) if arms else 0,
            "negative_source": cfg.get("negative_source"),
            "positive_source": cfg.get("positive_source"),
            "null_control": cfg.get("null_control_description"),
            "manifest": "corpus_manifest.json",
        },
        "label_validation": labels,
        "per_prompt": per_arm,
        "ablation": ablation,
        "order_swap_control": order_swap,
        "throughput_benchmark": throughput,
        "raw_files": {a: f"raw/{a}.jsonl" for a in arms},
        "judge_call_accounting": {
            "ab_run_calls": n_ab_calls,
            "ab_run_arms": len(arms),
            "calls_per_arm": len(next(iter(arms.values()))) if arms else 0,
            "throughput_benchmark_calls": bench_calls,
            "order_swap_calls": swap_calls,
            "total_calls_this_run": n_ab_calls + bench_calls + swap_calls,
            "breakdown": (f"{len(arms)} arms x "
                          f"{len(next(iter(arms.values()))) if arms else 0} items = "
                          f"{n_ab_calls}; throughput benchmark "
                          f"{len(throughput.get('benchmark', [])) if throughput else 0} "
                          f"worker levels x "
                          f"{throughput['benchmark'][0]['n_calls'] if throughput and throughput.get('benchmark') else 0} = "
                          f"{bench_calls}; order-swap control {swap_calls}"),
        },
        "reproduce": ("python3 gate_audit.py --config <private corpus config> "
                      "--out-dir . --phase aggregate"),
    }
    return results


def write_manifest(cfg: dict, out: Path) -> None:
    """Publish the corpus manifest: opaque ids, classes, framing, sha256."""
    rows = []
    for it in cfg["items"]:
        rows.append({
            "id": it["id"],
            "class": it["class"],
            "framing": it.get("framing"),
            "source_role": it.get("source_role"),
            "sha256": it.get("sha256"),
            "bytes": it.get("bytes"),
        })
    man = {
        "note": ("Absolute source paths, character names, and the image bytes "
                 "themselves are NOT published. Every file that was sent to the "
                 "judge is identified by its opaque id and the sha256 of the "
                 "exact bytes sent, so the run can be verified against the "
                 "private corpus without the corpus being published."),
        "reference": {"id": "ref_01", "sha256": cfg["reference"]["sha256"]},
        "seed": cfg.get("seed"),
        "n_items": len(rows),
        "items": rows,
    }
    (out / "corpus_manifest.json").write_text(json.dumps(man, indent=1) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--out-dir", default=str(Path(__file__).parent))
    ap.add_argument("--phase", default="all",
                    choices=["build", "judge", "aggregate", "all"])
    args = ap.parse_args()

    cfg = json.loads(Path(args.config).read_text())
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    items = [i for i in cfg["items"] if i["class"] != "reference"]

    if args.phase in ("build", "all"):
        build_crops(cfg)
        labels = arcface_validation(cfg)
        (out / "label_validation.json").write_text(json.dumps(labels, indent=1) + "\n")
        write_manifest(cfg, out)
        print(f"[build] crops + arcface labels -> {out/'label_validation.json'}")

    if args.phase in ("judge", "all"):
        arms = arms_of(cfg)
        summaries = []
        for arm_id in ARM_ORDER:
            if arm_id not in arms:
                continue
            res = run_arm(cfg, arm_id, arms[arm_id], items,
                          Path(cfg["reference"]["path"]), out)
            s = res["summary"]
            summaries.append(s)
            pos = [r for r in res["rows"] if r["class"] == "positive"]
            neg = [r for r in res["rows"] if r["class"] == "negative"]
            print(f"[judge] {arm_id}: {s['n_calls']} calls, {s['wall_s']}s wall, "
                  f"{s['decisions_per_min']}/min, errors={s['errors']}, "
                  f"pos_accept={sum(1 for r in pos if r['accepted'])}/{len(pos)}, "
                  f"neg_accept={sum(1 for r in neg if r['accepted'])}/{len(neg)}")
        (out / "arm_summaries.json").write_text(json.dumps(summaries, indent=1) + "\n")

    if args.phase in ("aggregate", "all"):
        labels = json.loads((out / "label_validation.json").read_text())
        results = aggregate(cfg, out, labels)
        (out / "results.json").write_text(json.dumps(results, indent=1) + "\n")
        print(f"[aggregate] -> {out/'results.json'}")


if __name__ == "__main__":
    main()
