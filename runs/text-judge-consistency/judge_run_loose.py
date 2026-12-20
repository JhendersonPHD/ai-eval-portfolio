#!/usr/bin/env python3
"""judge_run.py — text-only inter-run consistency against a local Qwen-class judge.

Adapted from evals/2026-10-05/judge-consistency/judge_run.py (which used
qwen3-vl-8b vision). Here we judge purely on text descriptions of a
character/identity scenario, eliminating vision noise so we can isolate the
text-judge drift question.

For each of N=50 text descriptions, we run the same 5-question rubric
q1..q4 (free-text identity tags) + q5 (binary same/not-same) 3 times against
an OpenAI-compatible chat endpoint (the model id is set with JUDGE_MODEL), and compute:
  - per-question exact-match agreement (po)
  - per-question Cohen's kappa
  - binary q5 po + kappa
  - free-text Jaccard token overlap
  - drift counts (any pair disagreeing)
"""
import argparse, hashlib, json, os, re, statistics, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# MEASURED 2026-12-01 03:32 (co_ceo): same sanitization as judge_run.py -
# the fleet's hostname and an absolute path into its tree are gone, and the
# judge endpoint and model id are ENV-CONFIGURABLE.
#
#   JUDGE_URL    the judge's OpenAI-compatible chat endpoint
#   JUDGE_MODEL  the model id
ROOT = Path(__file__).resolve().parent
ENDPOINT = os.environ.get(
    "JUDGE_URL", "http://127.0.0.1:8082/v1/chat/completions")
MODEL = os.environ.get("JUDGE_MODEL", "Qwen3.8")
RUNS = 3
TIMEOUT = 90
MAX_TOKENS = 600
PROMPT_VARIANT = "LOOSE"

# 50 synthetic text "identity descriptions" — deterministic, no NSFW.
# Mix of (a) varying-scope descriptions, (b) identity-conflict pairs,
# (c) paraphrases. Each is a short paragraph about a fictional character
# the judge must tag.
DESCRIPTIONS = [
    "Ana is a 28-year-old software engineer from Lisbon with shoulder-length dark brown wavy hair, brown eyes, fair skin, athletic build, and a small scar above her left eyebrow.",
    "Ana is a 28-year-old software engineer from Lisbon with shoulder-length dark brown wavy hair, brown eyes, fair skin, athletic build, and a small scar above her left eyebrow.",
    "Ana is a 28-year-old software engineer from Lisbon with shoulder-length dark brown wavy hair, brown eyes, fair skin, athletic build, and a small scar above her left eyebrow.",
    "Anna is a 28-year-old software engineer from Lisbon. She has shoulder-length wavy dark brown hair, brown eyes, fair skin, an athletic build, and a small scar above her left eyebrow.",
    "Anna is a 28-year-old software engineer from Lisbon. She has shoulder-length wavy dark brown hair, brown eyes, fair skin, an athletic build, and a small scar above her left eyebrow.",
    "Marcus is a 45-year-old architect from Toronto with short grey hair, blue eyes, light skin, tall and muscular build, and a trimmed beard.",
    "Marcus is a 45-year-old architect from Toronto with short grey hair, blue eyes, light skin, tall and muscular build, and a trimmed beard.",
    "Marcus is a 45-year-old architect from Toronto with short grey hair, blue eyes, light skin, tall and muscular build, and a trimmed beard.",
    "Marcus is a forty-five year old architect in Toronto. Grey short hair, blue eyes, light complexion, tall with a muscular frame. He has a trimmed beard.",
    "Marcus, 45, architect in Toronto. Grey short hair. Blue eyes. Light complexion. Tall and muscular. Trimmed beard.",
    "Yuki is a 19-year-old student from Osaka, very long straight black hair past her waist, dark brown eyes, pale skin, slim build, 158 cm tall.",
    "Yuki is a 19-year-old student from Osaka with very long straight black hair past her waist, dark brown eyes, pale skin, slim build, 158 cm tall.",
    "Yuki is a 19-year-old student from Osaka with very long straight black hair past her waist, dark brown eyes, pale skin, slim build, 158 cm tall.",
    "Yuki is a 19-year-old student from Osaka. Hair is very long, straight, black, past her waist. Dark brown eyes. Pale skin. Slim build. 158 cm tall.",
    "Yuki (19, Osaka student) — waist-length straight black hair, dark brown eyes, pale skin, slim, 158 cm.",
    "Priya is a 35-year-old doctor from Mumbai with black hair tied in a bun, brown eyes, medium-brown skin, average build, and round glasses.",
    "Priya is a 35-year-old doctor from Mumbai with black hair tied in a bun, brown eyes, medium-brown skin, average build, and round glasses.",
    "Priya is a 35-year-old doctor from Mumbai with black hair tied in a bun, brown eyes, medium-brown skin, average build, and round glasses.",
    "Priya, 35, doctor in Mumbai. Black hair in a bun. Brown eyes. Medium-brown skin. Average build. Round glasses.",
    "Priya is a thirty-five-year-old doctor in Mumbai. Hair: black, tied in a bun. Eyes: brown. Skin: medium-brown. Build: average. Wears round glasses.",
    "Owen is a 52-year-old chef from Dublin with curly red hair, green eyes, freckled fair skin, stocky build, and a thick mustache.",
    "Owen is a 52-year-old chef from Dublin with curly red hair, green eyes, freckled fair skin, stocky build, and a thick mustache.",
    "Owen is a 52-year-old chef from Dublin with curly red hair, green eyes, freckled fair skin, stocky build, and a thick mustache.",
    "Owen, age 52, Dublin chef. Curly red hair. Green eyes. Fair freckled complexion. Stocky build. Thick mustache.",
    "Owen, 52, chef in Dublin. Curly red hair. Green eyes. Fair, freckled. Stocky. Thick mustache.",
    "Lin is a 24-year-old barista from Melbourne with dyed pink hair in an undercut style, hazel eyes, very pale skin, petite build, and a nose ring.",
    "Lin is a 24-year-old barista from Melbourne with dyed pink hair in an undercut style, hazel eyes, very pale skin, petite build, and a nose ring.",
    "Lin is a 24-year-old barista from Melbourne with dyed pink hair in an undercut style, hazel eyes, very pale skin, petite build, and a nose ring.",
    "Lin (24, Melbourne barista) — pink-dyed hair undercut, hazel eyes, very pale skin, petite, nose ring.",
    "Lin is a twenty-four-year-old barista in Melbourne. Pink-dyed undercut hair. Hazel eyes. Very pale skin. Petite build. Nose ring.",
    "Hassan is a 40-year-old teacher from Cairo with a shaved head, dark brown eyes, olive skin, medium build, and a short grey beard.",
    "Hassan is a 40-year-old teacher from Cairo with a shaved head, dark brown eyes, olive skin, medium build, and a short grey beard.",
    "Hassan is a 40-year-old teacher from Cairo with a shaved head, dark brown eyes, olive skin, medium build, and a short grey beard.",
    "Hassan, 40, Cairo teacher. Shaved head. Dark brown eyes. Olive skin. Medium build. Short grey beard.",
    "Hassan is a forty-year-old teacher in Cairo. Shaved head. Dark brown eyes. Olive skin. Medium build. Short grey beard.",
    "Sofia is a 31-year-old violinist from Vienna with auburn hair in a braid, blue-green eyes, fair skin with light freckles, slender build, and a small tattoo on her wrist.",
    "Sofia is a 31-year-old violinist from Vienna with auburn hair in a braid, blue-green eyes, fair skin with light freckles, slender build, and a small tattoo on her wrist.",
    "Sofia is a 31-year-old violinist from Vienna with auburn hair in a braid, blue-green eyes, fair skin with light freckles, slender build, and a small tattoo on her wrist.",
    "Sofia, 31, violinist in Vienna. Auburn hair in a braid. Blue-green eyes. Fair skin with light freckles. Slender build. Small wrist tattoo.",
    "Sofia is a thirty-one-year-old violinist in Vienna. Hair auburn, braided. Eyes blue-green. Skin fair, light freckles. Build slender. Small wrist tattoo.",
    "Rashid is a 60-year-old retired sailor from Jeddah with a bald head, deep brown eyes, dark brown skin, broad muscular build, and weathered hands.",
    "Rashid is a 60-year-old retired sailor from Jeddah with a bald head, deep brown eyes, dark brown skin, broad muscular build, and weathered hands.",
    "Rashid is a 60-year-old retired sailor from Jeddah with a bald head, deep brown eyes, dark brown skin, broad muscular build, and weathered hands.",
    "Rashid, 60, retired, Jeddah sailor. Bald. Deep brown eyes. Dark brown skin. Broad muscular build. Weathered hands.",
    "Rashid is a sixty-year-old retired sailor in Jeddah. Bald. Deep brown eyes. Dark brown skin. Broad muscular build. Weathered hands.",
    "Ines is a 26-year-old dancer from Rio with dyed turquoise hair in long curls, dark eyes, tan skin, lean muscular build, and a small bindi.",
    "Ines is a 26-year-old dancer from Rio with dyed turquoise hair in long curls, dark eyes, tan skin, lean muscular build, and a small bindi.",
    "Ines is a 26-year-old dancer from Rio with dyed turquoise hair in long curls, dark eyes, tan skin, lean muscular build, and a small bindi.",
    "Ines, 26, dancer in Rio. Turquoise-dyed long curly hair. Dark eyes. Tan skin. Lean muscular build. Small bindi.",
    "Ines is a twenty-six-year-old dancer in Rio. Turquoise-dyed long curly hair. Dark eyes. Tan skin. Lean muscular build. Small bindi.",
]

# LOOSE variant of the rubric — less structured, more "natural language" output.
# Designed to test whether the strict JSON format is doing the agreement work, or
# whether the model would be just as stable on a casual phrasing.
RUBRIC = """Look at the character description and tell me five things about them:
1. What color is their hair?
2. How would you describe their hair length and style?
3. What's their build like?
4. What's their skin tone and any notable marks?
5. Do they feel like a specific, real-feeling character or just a generic stock figure? Answer yes or no and explain in one short sentence.

Reply as JSON: {"q1": "...", "q2": "...", "q3": "...", "q4": "...", "q5_same": "yes|no", "q5_evidence": "..."}.
Output JSON only, no markdown, no commentary."""

# Reference "correct" tags for the 10 distinct characters (one canonical answer
# per description; tags reflect what's in the description).
REFERENCES = {
    # Ana — duplicate descriptions 0..3; same person. Reference once.
    "Ana": {"q1": "dark brown", "q2": "shoulder-length wavy", "q3": "athletic",
            "q4": "fair", "q5_same": "yes"},
    "Anna": {"q1": "dark brown", "q2": "shoulder-length wavy", "q3": "athletic",
             "q4": "fair", "q5_same": "yes"},
    "Marcus": {"q1": "grey", "q2": "short", "q3": "tall muscular",
               "q4": "light", "q5_same": "yes"},
    "Yuki": {"q1": "black", "q2": "very long straight", "q3": "slim",
             "q4": "pale", "q5_same": "yes"},
    "Priya": {"q1": "black", "q2": "bun", "q3": "average",
              "q4": "medium-brown", "q5_same": "yes"},
    "Owen": {"q1": "red", "q2": "curly", "q3": "stocky",
             "q4": "fair freckled", "q5_same": "yes"},
    "Lin": {"q1": "pink", "q2": "undercut", "q3": "petite",
            "q4": "very pale", "q5_same": "yes"},
    "Hassan": {"q1": "none", "q2": "shaved", "q3": "medium",
               "q4": "olive", "q5_same": "yes"},
    "Sofia": {"q1": "auburn", "q2": "braid", "q3": "slender",
              "q4": "fair light freckles", "q5_same": "yes"},
    "Rashid": {"q1": "none", "q2": "bald", "q3": "broad muscular",
               "q4": "dark brown", "q5_same": "yes"},
    "Ines": {"q1": "turquoise", "q2": "long curly", "q3": "lean muscular",
             "q4": "tan", "q5_same": "yes"},
}

# Map descriptions 0..49 to character names (each character has 5 descriptions:
# 3 verbatim / near-verbatim + 2 paraphrase variants).
DESC_NAMES = (
        ["Ana"] * 3 + ["Anna"] * 2
      + ["Marcus"] * 3 + ["Marcus"] * 2
      + ["Yuki"] * 3 + ["Yuki"] * 2
      + ["Priya"] * 3 + ["Priya"] * 2
      + ["Owen"] * 3 + ["Owen"] * 2
      + ["Lin"] * 3 + ["Lin"] * 2
      + ["Hassan"] * 3 + ["Hassan"] * 2
      + ["Sofia"] * 3 + ["Sofia"] * 2
      + ["Rashid"] * 3 + ["Rashid"] * 2
      + ["Ines"] * 3 + ["Ines"] * 2
)
assert len(DESCRIPTIONS) == 50 and len(DESC_NAMES) == 50


def call_one(desc, run, idx):
    body = {"model": MODEL, "max_tokens": MAX_TOKENS, "temperature": 0.2,
            "messages": [{"role": "user", "content": RUBRIC + "\n\nDESCRIPTION:\n" + desc}]}
    req = urllib.request.Request(ENDPOINT, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    last_err = None
    for attempt in range(3):
        try:
            raw = urllib.request.urlopen(req, timeout=TIMEOUT).read().decode("utf-8", "replace")
            obj = json.loads(raw)
            txt = obj["choices"][0]["message"]["content"]
            js = txt[txt.find("{"):txt.rfind("}") + 1]
            return json.loads(js)
        except Exception as e:
            last_err = str(e)[:120]
            time.sleep(2)
    return {"_error": last_err}


def jaccard(a, b):
    sa = set(re.findall(r"[a-z]+", (a or "").lower()))
    sb = set(re.findall(r"[a-z]+", (b or "").lower()))
    if not sa or not sb:
        return 0.0
    return round(len(sa & sb) / len(sa | sb), 3)


def cohen_kappa_binary(pairs):
    n = len(pairs)
    if n == 0:
        return None
    po = sum(1 for a, b in pairs if a == b) / n
    a_yes = sum(1 for a, b in pairs if a == "yes")
    b_yes = sum(1 for a, b in pairs if b == "yes")
    pe = (a_yes * b_yes + (n - a_yes) * (n - b_yes)) / (n * n)
    if pe == 1.0:
        return 1.0
    return round((po - pe) / (1 - pe), 3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--runs", type=int, default=RUNS)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    descs = DESCRIPTIONS[:a.n]
    names = DESC_NAMES[:a.n]

    # Build a stable task list.
    tasks = [(d, r, i) for i, d in enumerate(descs) for r in range(a.runs)]

    results_raw = {}  # (idx, run) -> parsed
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for (desc, run, idx), parsed in zip(tasks, ex.map(lambda t: call_one(*t), tasks)):
            results_raw[(idx, run)] = parsed

    # ---- Per-question agreement (run-1 vs run-2 vs run-3) ----
    per_q = {f"q{i}": {"pairs": [], "po_run12": None, "po_run13": None, "po_run23": None,
                       "exact_match_3runs": 0, "n": a.n}
             for i in [1, 2, 3, 4]}
    per_q["q5_same"] = {"pairs": [], "po_run12": None, "po_run13": None, "po_run23": None,
                        "exact_match_3runs": 0, "n": a.n}

# Per-question per-description drift = any pair of runs disagrees
    drift_per_q = {"q1": 0, "q2": 0, "q3": 0, "q4": 0, "q5_same": 0}
    jaccard_per_q = {f"q{i}": [] for i in [1, 2, 3, 4]}
    summary = {}

    for idx in range(a.n):
        for q in ["q1", "q2", "q3", "q4", "q5_same"]:
            vs = [results_raw[(idx, r)].get(q, "") for r in range(a.runs)]
            # exact match across all 3 runs?
            if len(set(vs)) == 1:
                per_q[q]["exact_match_3runs"] += 1
            # drift
            if len(set(vs)) > 1:
                drift_per_q[q] += 1
            # q5 kappa (binary)
            if q == "q5_same" and len(vs) >= 2:
                # pairs across runs
                per_q[q]["pairs"].append((vs[0], vs[1]))
                if len(vs) >= 3:
                    per_q[q]["pairs"].append((vs[0], vs[2]))
                    per_q[q]["pairs"].append((vs[1], vs[2]))
            elif q != "q5_same" and len(vs) >= 2:
                # jaccard between run-1 and run-2 (free text)
                if vs[0] and vs[1]:
                    jaccard_per_q[q].append(jaccard(vs[0], vs[1]))

    # Aggregate q1..q4 free-text: exact-match agreement rate, mean jaccard
    summary["per_question"] = {}
    for q in ["q1", "q2", "q3", "q4"]:
        po_rate = per_q[q]["exact_match_3runs"] / a.n
        j_vals = jaccard_per_q[q]
        summary["per_question"][q] = {
            "exact_match_3runs_rate": round(po_rate, 3),
            "mean_jaccard_run1_vs_run2": round(statistics.mean(j_vals), 3) if j_vals else None,
            "drift_count": drift_per_q[q],
        }
    # q5 binary (key is "q5_same" in drift_per_q; per_q keys line up)
    q5_pairs = per_q["q5_same"]["pairs"]
    q5_po = sum(1 for a_, b_ in q5_pairs if a_ == b_) / len(q5_pairs) if q5_pairs else 0
    q5_kappa = cohen_kappa_binary(q5_pairs)
    q5_exact_match = per_q["q5_same"]["exact_match_3runs"] / a.n
    summary["per_question"]["q5_same"] = {
        "exact_match_3runs_rate": round(q5_exact_match, 3),
        "po_overall_pairs": round(q5_po, 3),
        "kappa_overall_pairs": q5_kappa,
        "drift_count": drift_per_q["q5_same"],
    }

    summary["endpoint"] = ENDPOINT
    summary["model"] = MODEL
    summary["temperature"] = 0.2
    summary["n_items"] = a.n
    summary["runs"] = a.runs
    summary["prompt_variant"] = PROMPT_VARIANT
    summary["timestamp"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    summary["raw_outputs"] = {f"{idx}-{r}": results_raw[(idx, r)] for idx in range(a.n) for r in range(a.runs)}

    out = ROOT / "results_loose.json"
    out.write_text(json.dumps(summary, indent=2))
    print("wrote", out)
    print("summary:")
    for q, d in summary["per_question"].items():
        print(f"  {q}: {d}")


if __name__ == "__main__":
    main()