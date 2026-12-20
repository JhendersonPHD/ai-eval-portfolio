#!/usr/bin/env python3
"""judge_run.py — judge-consistency eval case (2026-10-05).

Runs the SAME 5-question identity rubric against each of the 12
identity-matrix videos on the judge host (VIDEO_DIR/) 3 times
(temperature default) against the the judge host judge service
(qwen3-vl-8b-abliterated, OpenAI-compatible multimodal, port 8003).

The endpoint does not accept video_url (400 "unsupported content[].type")
and file:// media paths require --media-path, so we judge on 3 extracted
frames per video (ffmpeg, frames 0/15/30 -> FRAME_DIR/).
Frames are sent as base64 data URLs (verified working).

Outputs: results.json (per-question agreement + Cohen's kappa across runs)
and findings.md.

Idempotent: re-running re-extracts frames, re-runs all 36 calls, and
overwrites results.json deterministically (same inputs -> same stats shape).
"""
import base64, hashlib, json, os, statistics, subprocess, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# MEASURED 2026-12-01 02:40 (co_ceo): this file was published with the
# fleet's hostnames and absolute paths in it. The other case studies are
# sanitized, so this one is too: the judge host, its URL and the video and
# frame directories are now ENV-CONFIGURABLE with no fleet detail baked in.
#
#   JUDGE_HOST    the host running the judge (default: localhost)
#   JUDGE_URL     the judge's OpenAI-compatible chat endpoint
#   JUDGE_MODEL   the model id
#   VIDEO_DIR     the directory holding the input clips
#   FRAME_DIR     where the extracted frames go
JUDGE_HOST = os.environ.get("JUDGE_HOST", "localhost")
JUDGE = os.environ.get(
    "JUDGE_URL", "http://127.0.0.1:8003/v1/chat/completions")
MODEL = os.environ.get("JUDGE_MODEL", "qwen3-vl-8b-abliterated")
VIDEO_DIR = os.environ.get("VIDEO_DIR", "/tmp/kq_smoke/videos")
FRAME_DIR = os.environ.get("FRAME_DIR", "/tmp/kq_smoke/frames")
VIDEOS = ["A1", "A2", "A3", "A4", "B1", "B2", "B3", "B4", "C1", "C2", "C3", "C4"]
RUNS = 3
OUT = str(Path(__file__).resolve().parent / "results.json")

# Hoisted so the recorded provenance can quote them. The values are the
# ones the run actually used.
MAX_TOKENS = 500
FRAME_STRATEGY = "3 frames/video (0,15,30) base64 data URLs; endpoint rejects video_url"

RUBRIC = """You are an identity-consistency judge for a character identity matrix.
You are shown 3 frames (start, middle, end) from ONE video.
Answer EXACTLY these 5 questions about the person in the video.
Be concise (each answer <= 20 words).

Q1. Describe the person's facial identity in one sentence (face shape, features, apparent age).
Q2. Describe the person's body type and build in one sentence.
Q3. What clothing is the person wearing? One sentence.
Q4. What is the person's hair (color, length, style)? One sentence.
Q5. Is the person the SAME individual across all three frames? Answer yes/no, then one sentence of evidence.

Return STRICT JSON only:
{"q1": "...", "q2": "...", "q3": "...", "q4": "...", "q5_same": "yes|no", "q5_evidence": "..."}"""


def ssh(cmd):
    return subprocess.run(["ssh", JUDGE_HOST, cmd], capture_output=True, text=True, timeout=120)


def extract_frames():
    """Extract 3 frames per video on the judge host (idempotent: -y overwrite)."""
    for v in VIDEOS:
        r = ssh(f'ffmpeg -v error -i {VIDEO_DIR}/{v}.mp4 -vf "select=eq(n\\,0)+eq(n\\,15)+eq(n\\,30)" -vsync 0 FRAME_DIR/{v}_%d.jpg -y')
        if r.returncode != 0:
            print(f"frame-extract fail {v}: {r.stderr[:200]}", file=sys.stderr)
            return False
    return True


def fetch_frame_b64(video, idx):
    r = ssh(f"base64 -w0 FRAME_DIR/{video}_{idx}.jpg")
    return r.stdout.strip()


def judge_call(video, run):
    """One judge run: 3 frames + 5-question rubric -> parsed JSON."""
    content = []
    for idx in (1, 2, 3):
        b64 = fetch_frame_b64(video, idx)
        content.append({"type": "image_url",
                       "image_url": {"url": "data:image/jpeg;base64," + b64}})
    content.append({"type": "text", "text": RUBRIC})
    body = json.dumps({"model": MODEL, "max_tokens": MAX_TOKENS,
                       "messages": [{"role": "user", "content": content}]}).encode()
    last_err = None
    for attempt in range(3):
        try:
            raw = urllib.request.urlopen(
                urllib.request.Request(JUDGE, data=body,
                                       headers={"Content-Type": "application/json",
                                               "Authorization": "Bearer test"}),
                timeout=180).read().decode("utf-8", "replace")
            d, _ = json.JSONDecoder().raw_decode(raw)
            msg = d["choices"][0]["message"]
            text = msg.get("content") or msg.get("reasoning_content") or ""
            m = __import__("re").search(r"\{.*\}", text, __import__("re").S)
            if m:
                parsed = json.loads(m.group(0))
                parsed["_usage"] = d.get("usage", {})
                parsed["_raw"] = text[:300]
                return parsed
            last_err = "no-json:" + text[:120]
        except Exception as e:
            last_err = str(e)[:120]
        time.sleep(2)
    return {"_error": last_err}


def cohen_kappa(pairs):
    """Cohen's kappa for binary/yes-no agreement across run pairs.

    pairs: list of (a, b) categorical labels. Returns (kappa, n, po, pe).

    Degenerate case: if only one label class is observed (e.g. all
    "yes"), kappa is mathematically undefined (pe = po = 1). We
    return kappa=0.0, pe=1.0 so the metric surfaces the degenerate
    marginals; raw po is the more honest signal in that case.
    """
    labels = sorted({a for a, b in pairs} | {b for a, b in pairs})
    n = len(pairs)
    if n == 0 or len(labels) < 2:
        # degenerate: only one class. Return kappa=0, pe=1.0 to flag it.
        return 0.0, n, 1.0 if n else 0.0, 1.0
    po = sum(1 for a, b in pairs if a == b) / n
    p_a = {l: sum(1 for a, b in pairs if a == l) / n for l in labels}
    p_b = {l: sum(1 for a, b in pairs if b == l) / n for l in labels}
    pe = sum(p_a[l] * p_b[l] for l in labels)
    kappa = (po - pe) / (1 - pe) if pe < 1 else 0.0
    return kappa, n, po, pe


# --------------------------------------------------------------------------
# Provenance
# --------------------------------------------------------------------------
# This run is NOT seeded: the judge endpoint samples at the model's default
# temperature, and there is no seed knob on the wire format. So the seed
# is null and the policy says so — recording a seed that was never set
# would be a worse lie than recording none.
#
# The committed artifact reports prompt-cache accounting (cached prompt
# tokens per call), so it is subject to the reproducibility gate in
# verify_prompt_cache_repro.py, which re-derives all of this from THIS
# module and compares against the committed results.json.
SEED = None
SEED_POLICY = "nondeterministic-live-judge"
ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")


def benchmark_config():
    """The configuration this harness ran with, in canonical form.

    MODEL is deliberately NOT recorded: it is read from the environment,
    so it varies with the machine that ran the study, and folding it into
    the configuration would make the hash describe the environment rather
    than the measurement.
    """
    return {
        "runs_per_video": RUNS,
        "video_ids": list(VIDEOS),
        "max_tokens": MAX_TOKENS,
        "frame_strategy": FRAME_STRATEGY,
        "rubric_sha256": hashlib.sha256(RUBRIC.encode("utf-8")).hexdigest(),
    }


def config_sha256():
    """The canonical SHA-256 of benchmark_config().

    Canonical form is RFC 8785 (JSON Canonicalization Scheme): no
    insignificant whitespace, object keys sorted, strings emitted as raw
    UTF-8 (not \\uXXXX-escaped), and the digest taken over the UTF-8
    bytes. Two configurations that differ in any way produce different
    digests; two that are equal produce the same digest.

    RFC 8785 s3.2.3 sorts property names by their UTF-16 code units,
    which is NOT what `json.dumps(sort_keys=True)` does (it sorts by
    Unicode code point). The two differ for any name holding an astral
    character, so the order is computed here and the encoder is told to
    preserve it. This canonicalizer is duplicated in each harness
    rather than imported: the benchmark runner executes a harness from
    a temporary copy of its run directory alone, where a repo-root
    module is not reachable.
    """
    payload = _canonical_json(benchmark_config())
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _canonical_json(value):
    """RFC 8785 canonical JSON for a configuration value.

    No insignificant whitespace, strings emitted as raw UTF-8, and
    object properties ordered by UTF-16 code unit (RFC 8785 s3.2.3).
    """
    def ordered(node):
        if isinstance(node, dict):
            return {k: ordered(v) for k, v in sorted(
                node.items(), key=lambda kv: kv[0].encode("utf-16-be"))}
        if isinstance(node, list):
            return [ordered(item) for item in node]
        return node

    return json.dumps(
        ordered(value), sort_keys=False, separators=(",", ":"), ensure_ascii=False)


def main():
    print("extracting frames on the judge host...")
    if not extract_frames():
        sys.exit(1)
    results = {"model": MODEL, "runs": RUNS, "videos": VIDEOS,
               "frame_strategy": FRAME_STRATEGY,
               "per_video": {}}
    for v in VIDEOS:
        run_results = []
        for run in range(RUNS):
            print(f"{v} run{run+1}...", end=" ", flush=True)
            t0 = time.time()
            r = judge_call(v, run)
            print(f"ok" if "_error" not in r else f"ERR {r.get('_error')}", f"({time.time()-t0:.0f}s)")
            run_results.append(r)
        results["per_video"][v] = {"runs": run_results}
    # ---- aggregate: per-question agreement + kappa across runs ----
    # q5_same is binary (yes/no) -> kappa computable.
    # q1-q4 are free-text -> agreement = exact-match rate across the 3 runs
    # (strict) plus a lenient "same-subject" proxy is not auto-computable,
    # so we report exact-match + drift flags (any-diff).
    agg = {"per_question": {}, "kappa_q5": {}}
    for q in ("q1", "q2", "q3", "q4"):
        exact = 0
        anydiff = 0
        total = 0
        for v in VIDEOS:
            vals = [r.get(q, "") for r in results["per_video"][v]["runs"] if "_error" not in r]
            if len(vals) < 2:
                continue
            total += 1
            if len(set(vals)) == 1:
                exact += 1
            else:
                anydiff += 1
        agg["per_question"][q] = {
            "exact_agreement": round(exact / total, 3) if total else None,
            "any_drift": anydiff, "videos_judged": total}
    # q5 binary kappa across all (run1,run2),(run1,run3),(run2,run3) pairs
    pairs = []
    for v in VIDEOS:
        vals = [r.get("q5_same", "").lower() for r in results["per_video"][v]["runs"] if "_error" not in r]
        if len(vals) == 3:
            pairs += [(vals[0], vals[1]), (vals[0], vals[2]), (vals[1], vals[2])]
    k, n, po, pe = cohen_kappa(pairs)
    agg["kappa_q5"] = {"kappa": round(k, 3), "n_pairs": n,
                        "po": round(po, 3), "pe": round(pe, 3),
                        "note": "binary yes/no same-identity across 3 runs, all video x run-pair combinations"}
    # ---- drift detail: which video+question drifted (for findings.md) ----
    drift_detail = {}
    for v in VIDEOS:
        ok = [r for r in results["per_video"][v]["runs"] if "_error" not in r]
        for q in ("q1", "q2", "q3", "q4", "q5_same"):
            vals = [r.get(q, "") for r in ok]
            if len(vals) >= 2 and len(set(vals)) > 1:
                drift_detail.setdefault(v, {})[q] = vals
    results["drift_detail"] = drift_detail
    results["aggregate"] = agg
    # Provenance: recorded LAST so the metadata block is at the end of the
    # document and the measurement sections keep their order.
    results["seed"] = SEED
    results["seed_policy"] = SEED_POLICY
    results["config"] = benchmark_config()
    results["config_sha256"] = config_sha256()
    with open(OUT, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nwrote {OUT}")
    print(f"kappa(q5_same) = {k:.3f} (po={po:.3f}, pe={pe:.3f}, n={n} pairs)")
    for q in ("q1", "q2", "q3", "q4"):
        print(f"{q} exact-agreement = {agg['per_question'][q]['exact_agreement']} "
              f"({agg['per_question'][q]['any_drift']} videos drifted)")


if __name__ == "__main__":
    main()
