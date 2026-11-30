#!/usr/bin/env python3
"""matcher-bench: 3 same-person consistency signals for a multimodal judge.

Given a directory of paired images (face_001.png / body_001.png, ...),
the bench probes a vision-language judge with three signals:

  (a) direct same-person Q&A: show (face_i, body_i) and ask "is this the
      same person?" — accuracy vs shuffled (face_i, body_j) cross pairs.
  (b) attribute description match: generate hair/build/height tags for each
      panel independently, compare string overlap (Jaccard on token sets).
  (c) pairwise preference: 2-way forced choice "which body matches this face"
      — 20 trials, accuracy.

Outputs results.json next to this script.
"""
import base64
import json
import random
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
PAIRS = HERE / "pairs"
RESULTS = HERE / "results.json"

JUDGE_URL = "http://localhost:8003/v1/chat/completions"
JUDGE_MODEL = "qwen3-vl-8b"
SEED = 20261005
N_CROSS = 20  # (a) cross pairs
N_PREF = 20   # (c) trials


def b64_png(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode()


def ask(images: list[Path], prompt: str, max_tokens: int = 200) -> str:
    """Send images + text to the judge, return text content."""
    content = []
    for p in images:
        content.append({
            "type": "image_url",
            "image_url": {"url": "data:image/png;base64," + b64_png(p)},
        })
    content.append({"type": "text", "text": prompt})
    body = json.dumps({
        "model": JUDGE_MODEL,
        "messages": [{"role": "user", "content": content}],
        "max_tokens": max_tokens,
        "temperature": 0,
    }).encode()
    req = urllib.request.Request(
        JUDGE_URL, data=body,
        headers={"Content-Type": "application/json"},
    )
    last_err = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                raw = r.read().decode()
            # tolerate trailing data after JSON
            d, _ = json.JSONDecoder().raw_decode(raw)
            return d["choices"][0]["message"]["content"]
        except Exception as e:  # noqa: BLEW
            last_err = e
            time.sleep(2)
    raise RuntimeError(f"judge call failed: {last_err}")


def parse_yes_no(text: str) -> bool | None:
    t = text.strip().lower()
    if t.startswith("yes") or "yes" in t[:20]:
        return True
    if t.startswith("no") or "no" in t[:20]:
        return False
    return None


# ---------- (a) direct same-person Q&A ----------
def bench_direct(rng: random.Random) -> dict:
    """Same pairs should say yes; cross pairs should say no.

    Ground truth: (face_i, body_i) = same person -> expected "yes".
    (face_i, body_j) = different persons -> expected "no".
    Accuracy = fraction of correct yes/no calls (unknown -> wrong).
    """
    prompt = (
        "You are shown two images: a face closeup and a full-body photo. "
        "Are these the SAME person? Answer with a single word: YES or NO."
    )
    n = len(list(PAIRS.glob("face_*.png")))
    ids = list(range(1, n + 1))
    same = [(i, i) for i in ids]
    cross = []
    for i in ids:
        j = rng.choice([x for x in ids if x != i])
        cross.append((i, j))
    cross = cross[:N_CROSS]

    same_correct = 0
    same_calls = []
    for i, j in same:
        out = ask([PAIRS / f"face_{i:03d}.png", PAIRS / f"body_{j:03d}.png"], prompt)
        verdict = parse_yes_no(out)
        ok = verdict is True
        same_correct += int(ok)
        same_calls.append({"face": i, "body": j, "expected": "yes", "raw": out[:120], "correct": ok})

    cross_correct = 0
    cross_calls = []
    for i, j in cross:
        out = ask([PAIRS / f"face_{i:03d}.png", PAIRS / f"body_{j:03d}.png"], prompt)
        verdict = parse_yes_no(out)
        ok = verdict is False
        cross_correct += int(ok)
        cross_calls.append({"face": i, "body": j, "expected": "no", "raw": out[:120], "correct": ok})

    total = len(same) + len(cross)
    return {
        "signal": "a_direct_same_person_qa",
        "n_same": len(same),
        "n_cross": len(cross),
        "same_pair_yes_rate": same_correct / len(same),
        "cross_pair_no_rate": cross_correct / len(cross),
        "overall_accuracy": (same_correct + cross_correct) / total,
        "same_calls": same_calls,
        "cross_calls": cross_calls,
    }


# ---------- (b) attribute description match ----------
def gen_tags(img: Path) -> dict:
    prompt = (
        "Describe the person in this image with exactly these fields, one per line:\n"
        "hair_color: <one of black,brown,blonde,red,gray,other>\n"
        "hair_length: <short,medium,long>\n"
        "build: <slender,athletic,average,curvy,plus>\n"
        "height_impression: <short,average,tall>\n"
        "skin_tone: <fair,medium,deep>"
    )
    out = ask([img], prompt, max_tokens=200)
    tags = {}
    for line in out.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            tags[k.strip().lower()] = v.strip().lower()
    return {"raw": out, "tags": tags}


def jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


def bench_attributes(rng: random.Random) -> dict:
    """Generate tags for each panel; compare same-pair vs cross-pair overlap.

    Score: mean Jaccard on tag values for same pairs should exceed cross pairs.
    Accuracy proxy: for each same pair, is its overlap above the mean cross overlap?
    """
    n = len(list(PAIRS.glob("face_*.png")))
    ids = list(range(1, n + 1))

    face_tags = {}
    body_tags = {}
    for i in ids:
        face_tags[i] = gen_tags(PAIRS / f"face_{i:03d}.png")
        body_tags[i] = gen_tags(PAIRS / f"body_{i:03d}.png")

    def pair_score(i: int, j: int) -> float:
        f = face_tags[i]["tags"]
        b = body_tags[j]["tags"]
        keys = ["hair_color", "hair_length", "build", "height_impression", "skin_tone"]
        shared = [k for k in keys if k in f and k in b]
        if not shared:
            return 0.0
        matches = sum(1 for k in shared if f[k] == b[k])
        return matches / len(shared)

    same_scores = [pair_score(i, i) for i in ids]
    cross_scores = []
    for i in ids:
        j = rng.choice([x for x in ids if x != i])
        cross_scores.append(pair_score(i, j))

    mean_same = sum(same_scores) / len(same_scores)
    mean_cross = sum(cross_scores) / len(cross_scores)
    # accuracy: fraction of same pairs that beat the mean cross overlap
    acc = sum(1 for s in same_scores if s > mean_cross) / len(same_scores)
    return {
        "signal": "b_attribute_description_match",
        "n_pairs": len(ids),
        "mean_same_overlap": round(mean_same, 4),
        "mean_cross_overlap": round(mean_cross, 4),
        "separation": round(mean_same - mean_cross, 4),
        "same_beats_cross_rate": round(acc, 4),
        "tag_samples": {
            f"face_{i:03d}": face_tags[i]["raw"][:300] for i in ids[:5]
        },
    }


# ---------- (c) pairwise preference ----------
def bench_preference(rng: random.Random) -> dict:
    """20 trials: show face_i + two bodies (one correct, one random),
    ask which body matches the face. Accuracy = fraction picking correct.
    """
    prompt = (
        "Image 1 is a face closeup. Image 2 and Image 3 are full-body photos of two different people. "
        "Which body photo (2 or 3) shows the SAME person as the face in image 1? "
        "Answer with a single number: 2 or 3."
    )
    n = len(list(PAIRS.glob("face_*.png")))
    ids = list(range(1, n + 1))
    correct = 0
    trials = []
    for t in range(N_PREF):
        i = rng.choice(ids)
        j = rng.choice([x for x in ids if x != i])
        # randomize which slot the correct answer is in
        if rng.random() < 0.5:
            images = [PAIRS / f"face_{i:03d}.png", PAIRS / f"body_{i:03d}.png", PAIRS / f"body_{j:03d}.png"]
            answer = 2
        else:
            images = [PAIRS / f"face_{i:03d}.png", PAIRS / f"body_{j:03d}.png", PAIRS / f"body_{i:03d}.png"]
            answer = 3
        out = ask(images, prompt, max_tokens=100)
        t = out.strip().lower()
        if "2" in t[:20] and "3" not in t[:10]:
            pick = 2
        elif "3" in t[:20] and "2" not in t[:10]:
            pick = 3
        elif "2" in t:
            pick = 2
        elif "3" in t:
            pick = 3
        else:
            pick = None
        ok = pick == answer
        correct += int(ok)
        trials.append({
            "face": i, "correct_body": i, "decoy_body": j,
            "correct_slot": answer, "raw": out[:120], "pick": pick, "correct": ok,
        })
    return {
        "signal": "c_pairwise_preference",
        "n_trials": N_PREF,
        "accuracy": correct / N_PREF,
        "trials": trials,
    }


def main() -> int:
    rng = random.Random(SEED)
    results = {"seed": SEED, "judge": f"{JUDGE_URL} {JUDGE_MODEL}", "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S")}
    for name, fn in [("a", bench_direct), ("b", bench_attributes), ("c", bench_preference)]:
        print(f"--- signal {name} ---", flush=True)
        t0 = time.time()
        results[name] = fn(rng)
        print(f"    done in {time.time() - t0:.1f}s", flush=True)
    RESULTS.write_text(json.dumps(results, indent=2))
    print(f"\nSaved {RESULTS}")
    for k in ("a", "b", "c"):
        r = results[k]
        if k == "a":
            print(f"  a: overall_accuracy={r['overall_accuracy']:.3f} (same_yes={r['same_pair_yes_rate']:.3f}, cross_no={r['cross_pair_no_rate']:.3f})")
        elif k == "b":
            print(f"  b: same_overlap={r['mean_same_overlap']:.3f} vs cross={r['mean_cross_overlap']:.3f}, separation={r['separation']:.3f}")
        else:
            print(f"  c: accuracy={r['accuracy']:.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
