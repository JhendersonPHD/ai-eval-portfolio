#!/usr/bin/env python3
"""Prompt-robustness perturb CLI: answer stability across prompt variants.

Scores how much a model's ANSWERS wobble when the prompt is perturbed along
the benign surface axes — whitespace, case, punctuation (the PromptBench /
PromptRobust adversarial-prompt family, arXiv:2306.04528, JMLR 25:24-0023):
same item, several perturbed prompts, one answer per variant. The question
answered is two-part: does accuracy drop under perturbation, and are the
answers even *the same answer* written differently?

Ten laws:

L1  INPUT SHAPES. Long JSONL/JSON-array rows {"item_id","variant","answer"}
    (+ optional "gold", "class", "slice") OR a bare JSON document starting
    with '[' read as one row-list (may be an object {"rows": [...]}).
    Aliases: item_id|item|id|query_id|prompt_id; variant|perturbation|attack|
    noise; answer|prediction|output|response|label; gold|expected|target|
    answer_key|reference. '-' reads stdin; .gz (by suffix) decompresses.
L2  ONE ANSWER PER (ITEM, VARIANT). Duplicate (item_id, variant) with a
    DIFFERENT answer is an input error (rc 2); identical duplicates collapse
    (idempotent ingest).
L3  A BASELINE IS REQUIRED. Every item needs the baseline variant
    (--baseline, default "original") to be scored; items without it are
    excluded and REPORTED (never silently re-baselined on first-seen).
L4  THE NORMALISATION LADDER IS MONOTONE BY CONSTRUCTION. Level 0 is the raw
    string; each deeper level applies ONE more deterministic text step:
    1 whitespace-fold (runs -> single space, strip), 2 casefold,
    3 punctuation-remove. agree_k(a,b) := norm_k(a) == norm_k(b); agreement
    at level k implies agreement at every level > k, because norm_{k+1} is a
    function of norm_k. Flip kinds are the first level that rescues a
    disagreement: whitespace / case / punctuation / semantic.
L5  PERTURBATION CLASS PER VARIANT. Explicit "class" field wins; else
    --class-map "variant=class,..." entries; else keyword inference from the
    variant name (case|upper|lower|title|swapcase -> case; ws|whitespace|
    spac|tab|newline|indent|collapse -> whitespace; punct|comma|period|
    exclam|quest|quote|dash|char -> punctuation; else other).
L6  ACCURACY VS GOLD AT THE DEEPEST LEVEL. correct := norm_3(answer) ==
    norm_3(gold); gold missing everywhere means accuracy metrics are None
    (never fabricated 0.0). Per-variant accuracy carries a Wilson score CI;
    the baseline is the reference for per-variant drops.
L7  ROBUST ACCURACY IS CONJUNCTIVE. An item is robust iff EVERY scored
    variant (baseline included) is correct. robust_acc = share of robust
    items; mean_drop / worst_drop summarise per-variant loss vs baseline.
L8  FLIPS ARE COUNTED AGAINST THE BASELINE ONLY. For each item, each
    non-baseline variant is compared to the baseline answer via L4; the
    semantic-flip rate is the headline instability metric — benign surface
    flips are NOT failures, they are what the ladder is for.
L9  GATES. --min-robust-acc F (rc 1 if robust_acc < F), --max-acc-drop D
    (rc 1 if worst non-baseline drop > D), --max-semantic-flips K (rc 1 if
    the semantic flip count > K). Gates run only after --check passes.
L10 DETERMINISM + DUAL AUDIT. No clock; RNG only via --generate (seeded).
    --check re-derives every flip kind through an independent char-scan
    path, re-enumerates all aggregates from raw rows a second time,
    re-derives each Wilson bound by root-solving the score statistic, and
    parses the SVG through ElementTree. Any drift prints findings, rc 2.

Exit codes: 0 success / gates met, 1 gate failure, 2 input or audit error,
3 no scoreable item (no item has the baseline variant or zero rows).

Collision map: mcnemar_paired_eval.py tests paired CORRECTNESS between two
models on identical prompts; this tool tests answer STABILITY of one model
across perturbed prompts of identical items. bootstrap_ci.py resamples
scores; this tool needs no resampling — the variant set is exhaustive by
construction. inter_rater_kappa.py pairs raters; this pairs prompts.
"""

import argparse
import gzip
import json
import math
import random
import re
import sys
from collections import Counter
from xml.etree import ElementTree

SCHEMA = "l3-portfolio/prompt-robustness-perturb/v1"
VERSION = "1.0.0"
DEFAULT_SEED = 20270101
Z95 = 1.959963984540054
# Boundary tolerance for the float gates: a metric that equals its threshold
# up to FP noise is a PASS (PromptBench robust-accuracy convention: RA is a
# >= comparison), so 0.15000000000000002 does not trip --max-acc-drop 0.15.
GATE_EPS = 1e-9

_ITEM_KEYS = ("item_id", "item", "id", "query_id", "prompt_id")
_VARIANT_KEYS = ("variant", "perturbation", "attack", "noise")
_ANSWER_KEYS = ("answer", "prediction", "output", "response", "label")
_GOLD_KEYS = ("gold", "expected", "target", "answer_key", "reference")
_CLASS_KEYS = ("class", "perturb_class", "category")
_SLICE_KEYS = ("slice", "dimension")

CLASSES = ("case", "whitespace", "punctuation", "other")

_WS_RE = re.compile(r"\s+")
_PUNCT_RE = re.compile(r"[^\w\s]+", re.UNICODE)

_CASE_WORDS = ("case", "upper", "lower", "title", "swapcase")
_WS_WORDS = ("ws", "whitespace", "spac", "tab", "newline", "indent",
             "collapse", "double")
_PUNCT_WORDS = ("punct", "comma", "period", "exclam", "quest", "quote",
                "dash", "char", "emoji")


class InputError(Exception):
    pass


# ---------------------------------------------------------------- ladder

def step_ws(s: str) -> str:
    return _WS_RE.sub(" ", s).strip()


def step_case(s: str) -> str:
    return s.casefold()


def step_punct(s: str) -> str:
    return _PUNCT_RE.sub("", s)


def norm_level(s: str, k: int) -> str:
    """Apply the first k ladder steps (0..3), L4 chain; monotone.

    Level 3 re-folds whitespace after stripping punctuation so the result is
    canonical: "a .b" and "a b" both land on "a b", and a token annihilated by
    punctuation-strip leaves no gap.
    """
    out = s
    if k >= 1:
        out = step_ws(out)
    if k >= 2:
        out = step_case(out)
    if k >= 3:
        out = step_ws(step_punct(out))
    return out


def agree_level(a: str, b: str) -> int:
    """Smallest ladder level at which a and b match, or 4 = semantic."""
    for k in range(4):
        if norm_level(a, k) == norm_level(b, k):
            return k
    return 4


FLIP_NAMES = {0: "none", 1: "whitespace", 2: "case", 3: "punctuation",
              4: "semantic"}


def agree_level_scan(a: str, b: str) -> int:
    """Independent (audit) path: char scan without norm_level()."""
    if a == b:
        return 0
    if _ws_eq(a, b):
        return 1
    if _cs_eq_tok(_ws_tok(a)) == _cs_eq_tok(_ws_tok(b)):
        return 2
    if _pj_eq(_cs_eq_tok(_ws_tok(a)), _cs_eq_tok(_ws_tok(b))):
        return 3
    return 4


def _ws_tok(s):  # split on whitespace runs, no empties
    return [t for t in s.split() if t]


def _ws_eq(a, b):
    return " ".join(_ws_tok(a)) == " ".join(_ws_tok(b))


def _cs_eq_tok(toks):
    return [t.casefold() for t in toks]


def _alnum_tok(t: str) -> str:
    # "_" survives the ladder's punct step ([^\w\s]+ keeps underscore).
    return "".join(c for c in t if c.isalnum() or c == "_")


def _pj_eq(ta, tb):
    return [_alnum_tok(t) for t in ta if _alnum_tok(t)] == \
           [_alnum_tok(t) for t in tb if _alnum_tok(t)]


# ---------------------------------------------------------------- ingest

def read_text(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    if path.endswith(".gz"):
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            return fh.read()
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


def parse_rows(text: str) -> list:
    text = text.strip()
    if not text:
        return []
    if text[0] in "[{":
        try:
            doc = json.loads(text)
        except json.JSONDecodeError:
            doc = None      # multi-line JSONL whose first line is an object
        if doc is not None:
            if isinstance(doc, list):
                for i, obj in enumerate(doc, 1):
                    if not isinstance(obj, dict):
                        raise InputError(f"row {i}: must be an object")
                return doc
            if isinstance(doc, dict):
                for key in ("rows", "records", "data", "items"):
                    if isinstance(doc.get(key), list):
                        return doc[key]
                if any(k in doc for k in _ITEM_KEYS) and \
                        any(k in doc for k in _VARIANT_KEYS):
                    return [doc]
                raise InputError("JSON document must be a row array, carry a "
                                 "rows/records/data list, or be one row object")
    rows = []
    for i, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise InputError(f"line {i}: not valid JSON ({exc})")
        if not isinstance(obj, dict):
            raise InputError(f"line {i}: row must be an object")
        rows.append(obj)
    return rows


def _pick(obj: dict, keys: tuple, what: str, where):
    for k in keys:
        if k in obj and obj[k] is not None:
            return obj[k]
    raise InputError(f"{where}: missing {what} (any of {list(keys)})")


def parse_class_map(spec: str) -> dict:
    out = {}
    for chunk in spec.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "=" not in chunk:
            raise InputError(f"--class-map entry {chunk!r} needs variant=class")
        name, cls = chunk.split("=", 1)
        cls = cls.strip()
        if cls not in CLASSES:
            raise InputError(f"--class-map class {cls!r} not in {list(CLASSES)}")
        out[name.strip()] = cls
    if not out:
        raise InputError("--class-map parsed to nothing")
    return out


def infer_class(variant: str) -> str:
    v = variant.lower()
    if any(w in v for w in _CASE_WORDS):
        return "case"
    if any(w in v for w in _WS_WORDS):
        return "whitespace"
    if any(w in v for w in _PUNCT_WORDS):
        return "punctuation"
    return "other"


def ingest(rows: list, class_map: dict, by: str):
    """-> answers {(item,variant): answer}, golds {item: gold},
    classes {variant: class}, slices {item: slice}, counts."""
    answers = {}
    golds = {}
    classes = dict(class_map)
    slices = {}
    seen_items = set()
    for i, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise InputError(f"row {i}: not an object")
        item = str(_pick(row, _ITEM_KEYS, "item id", f"row {i}"))
        variant = str(_pick(row, _VARIANT_KEYS, "variant", f"row {i}"))
        answer = str(_pick(row, _ANSWER_KEYS, "answer", f"row {i}"))
        key = (item, variant)
        if key in answers:
            if answers[key] != answer:
                raise InputError(f"row {i}: ({item},{variant}) has two "
                                 f"different answers (L2)")
        answers[key] = answer
        seen_items.add(item)
        if any(k in row and row[k] is not None for k in _GOLD_KEYS):
            g = str(_pick(row, _GOLD_KEYS, "gold", f"row {i}"))
            if item in golds and golds[item] != g:
                raise InputError(f"row {i}: item {item!r} carries two "
                                 f"different golds (L6)")
            golds[item] = g
        if any(k in row and row[k] for k in _CLASS_KEYS):
            cls = str(_pick(row, _CLASS_KEYS, "class", f"row {i}"))
            if cls not in CLASSES:
                raise InputError(f"row {i}: class {cls!r} not in "
                                 f"{list(CLASSES)}")
            prev = classes.get(variant)
            if prev is not None and prev != cls:
                raise InputError(f"variant {variant!r} declared both "
                                 f"{prev!r} and {cls!r}")
            classes[variant] = cls
        if by:
            sl = None
            for key in (by, *_SLICE_KEYS):
                if row.get(key) is not None:
                    sl = row[key]
                    break
            if sl is not None:
                prev = slices.get(item)
                if prev is not None and prev != str(sl):
                    raise InputError(f"row {i}: item {item!r} in two slices "
                                     f"({prev!r}, {sl!r})")
                slices[item] = str(sl)
    for (it, va) in answers:
        if va not in classes:
            classes[va] = infer_class(va)
    return answers, golds, classes, slices


# ---------------------------------------------------------------- stats

def wilson(k: int, n: int, z: float = Z95):
    """Wilson score interval; exact endpoints for k == 0 / k == n."""
    if n <= 0:
        return (None, None)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z / d * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    lo = 0.0 if k == 0 else c - h
    hi = 1.0 if k == n else c + h
    return (lo, hi)


def _score_stat(k, n, p):
    if p <= 0.0 or p >= 1.0:
        return float("inf")
    return abs(k / n - p) / math.sqrt(p * (1 - p) / n)


def wilson_solve(k, n, z=Z95):
    """Audit path: root-solve |score| == z by bisection.

    stat(p) = |p_hat - p| / sqrt(p(1-p)/n). On (0, p_hat) stat runs +inf -> 0
    (root sits where it falls to z, so a stat>z sample is too LOW); on
    (p_hat, 1) it runs 0 -> +inf (a stat>z sample is too HIGH).
    """
    if n <= 0:
        return (None, None)
    ph = k / n
    lo, hi = 0.0, ph
    for _ in range(60):
        m = (lo + hi) / 2
        if _score_stat(k, n, m) > z:
            lo = m
        else:
            hi = m
    left = 0.0 if k == 0 else (lo + hi) / 2
    lo2, hi2 = ph, 1.0
    for _ in range(60):
        m = (lo2 + hi2) / 2
        if _score_stat(k, n, m) > z:
            hi2 = m
        else:
            lo2 = m
    right = 1.0 if k == n else (lo2 + hi2) / 2
    return (left, right)


# ---------------------------------------------------------------- core

def score(answers, golds, classes, slices, baseline, by):
    items = sorted({it for it, _ in answers})
    variants = sorted({va for _, va in answers})
    scored, unbaselined = [], []
    for it in items:
        if (it, baseline) not in answers:
            unbaselined.append(it)
        else:
            scored.append(it)
    has_gold = bool(golds)
    gold_norm = {it: norm_level(g, 3) for it, g in golds.items()}

    per_variant = {}
    for va in variants:
        n = ok = graded = 0
        for it in scored:
            if (it, va) not in answers:
                continue
            n += 1
            if it in gold_norm:
                graded += 1
                ok += norm_level(answers[(it, va)], 3) == gold_norm[it]
        acc = (ok / graded) if graded else None
        ci = wilson(ok, graded) if acc is not None else (None, None)
        per_variant[va] = {"n": n, "graded": graded, "ok": ok,
                           "acc": acc, "ci_low": ci[0], "ci_high": ci[1]}

    base_acc = per_variant.get(baseline, {}).get("acc")
    for va, row in per_variant.items():
        if row["acc"] is None or base_acc is None:
            row["drop"] = None
        else:
            row["drop"] = base_acc - row["acc"]

    drops = [r["drop"] for va, r in per_variant.items()
             if va != baseline and r["drop"] is not None]
    mean_drop = sum(drops) / len(drops) if drops else None
    worst_drop = max(drops) if drops else None

    robust_n = robust_ok = 0
    flips = Counter()
    consistency = 0.0
    cons_items = 0
    semantic_items = 0
    for it in scored:
        base = answers[(it, baseline)]
        va_list = [va for va in variants if (it, va) in answers]
        if it in gold_norm:
            robust_n += 1
            if all(norm_level(answers[(it, va)], 3) == gold_norm[it]
                   for va in va_list):
                robust_ok += 1
        seen_sem = False
        for va in va_list:
            if va == baseline:
                continue
            lv = agree_level(base, answers[(it, va)])
            flips[FLIP_NAMES[lv]] += 1
            if lv == 4:
                seen_sem = True
        if seen_sem:
            semantic_items += 1
        if len(va_list) > 1:
            norms = [norm_level(answers[(it, va)], 3) for va in va_list]
            top = Counter(norms).most_common(1)[0][1]
            consistency += top / len(norms)
            cons_items += 1

    total_cmp = sum(flips.values())
    semantic_rate = (flips["semantic"] / total_cmp) if total_cmp else None
    robust_acc = (robust_ok / robust_n) if (has_gold and robust_n) else None
    overall = {"n_items": len(scored), "n_variants": len(variants),
               "comparisons": total_cmp,
               "flip_counts": {k: flips[k] for k in
                               ("none", "whitespace", "case", "punctuation",
                                "semantic")},
               "semantic_rate": semantic_rate,
               "semantic_items": semantic_items,
               "mean_consistency": (consistency / cons_items)
               if cons_items else None,
               "robust_acc": robust_acc,
               "mean_drop": mean_drop, "worst_drop": worst_drop,
               "has_gold": has_gold}

    class_rows = []
    for cls in CLASSES:
        vas = [va for va in variants if classes.get(va) == cls
               and va != baseline]
        if not vas:
            continue
        cl_flips = Counter()
        for it in scored:
            base = answers[(it, baseline)]
            for va in vas:
                if (it, va) in answers:
                    kind = FLIP_NAMES[agree_level(base, answers[(it, va)])]
                    cl_flips[kind] += 1
        cmp_n = sum(cl_flips.values())
        accs = [per_variant[va]["acc"] for va in vas
                if per_variant[va]["acc"] is not None]
        drops_c = [per_variant[va]["drop"] for va in vas
                   if per_variant[va]["drop"] is not None]
        class_rows.append({"class": cls, "variants": len(vas),
                           "comparisons": cmp_n,
                           "semantic_flips": cl_flips["semantic"],
                           "semantic_rate": (cl_flips["semantic"] / cmp_n)
                           if cmp_n else None,
                           "benign_rate": 1.0 - (cl_flips["none"] +
                                                 cl_flips["semantic"]) / cmp_n
                           if cmp_n else None,
                           "acc_mean": sum(accs) / len(accs) if accs else None,
                           "drop_mean": sum(drops_c) / len(drops_c)
                           if drops_c else None})

    slice_rows = []
    if by:
        groups = {}
        for it in scored:
            groups.setdefault(slices.get(it, "(unsliced)"), []).append(it)
        for sl in sorted(groups):
            its = groups[sl]
            r_n = r_ok = 0
            sem = cmp_n = 0
            for it in its:
                base = answers[(it, baseline)]
                va_list = [va for va in variants if (it, va) in answers]
                if has_gold and it in gold_norm:
                    r_n += 1
                    r_ok += all(norm_level(answers[(it, va)], 3)
                                == gold_norm[it] for va in va_list)
                for va in va_list:
                    if va == baseline:
                        continue
                    cmp_n += 1
                    if agree_level(base, answers[(it, va)]) == 4:
                        sem += 1
            slice_rows.append({"slice": sl, "items": len(its),
                               "robust_acc": (r_ok / r_n) if r_n else None,
                               "semantic_flips": sem, "comparisons": cmp_n,
                               "semantic_rate": sem / cmp_n if cmp_n else None})

    head = {"baseline": baseline, "variants": variants,
            "per_variant": per_variant, "overall": overall,
            "unbaselined_items": unbaselined, "has_gold": has_gold}
    return head, class_rows, slice_rows


# ---------------------------------------------------------------- audit

def audit_flips(answers, scored, variants, baseline) -> list:
    findings = []
    for it in scored:
        base = answers[(it, baseline)]
        for va in variants:
            if va == baseline or (it, va) not in answers:
                continue
            a, b = base, answers[(it, va)]
            ladder = agree_level(a, b)
            scan = agree_level_scan(a, b)
            if ladder != scan:
                findings.append(f"flip-kind path disagreement on "
                                f"({it},{va}): ladder {ladder} scan {scan}")
            if ladder == 0 and a != b:
                findings.append(f"level-0 agreement with unequal strings on "
                                f"({it},{va})")
    return findings


def audit_wilson(per_variant) -> list:
    findings = []
    for va, row in per_variant.items():
        if row["acc"] is None or row["graded"] <= 0:
            continue
        k, n = row["ok"], row["graded"]
        lo1, hi1 = wilson(k, n)
        lo2, hi2 = wilson_solve(k, n)
        if abs(lo1 - lo2) > 1e-9 or abs(hi1 - hi2) > 1e-9:
            findings.append(f"Wilson closed/solved drift on variant {va}: "
                            f"{lo1} {hi1} vs {lo2} {hi2}")
        if row.get("ci_low") is None or abs(row["ci_low"] - lo1) > 1e-9 or \
                abs(row["ci_high"] - hi1) > 1e-9:
            findings.append(f"stored Wilson bounds on variant {va} disagree "
                            f"with the recomputed {lo1} {hi1}")
        if not (0.0 <= lo1 <= row["acc"] <= hi1 <= 1.0):
            findings.append(f"Wilson bound outside [0,1] or not covering acc "
                            f"on {va}")
    return findings


def audit_aggregates(head, answers, golds, baseline) -> list:
    findings = []
    ov = head["overall"]
    scored = sorted({it for it, _ in answers} &
                    {it for (it, va) in answers if va == baseline})
    variants = head["variants"]
    cmp2 = 0
    sem2 = 0
    for it in scored:
        base = answers[(it, baseline)]
        for va in variants:
            if va == baseline or (it, va) not in answers:
                continue
            cmp2 += 1
            if norm_level(base, 3) != norm_level(answers[(it, va)], 3):
                sem2 += 1
    if cmp2 != ov["comparisons"]:
        findings.append(f"comparison recount {cmp2} != {ov['comparisons']}")
    if sem2 != ov["flip_counts"]["semantic"]:
        findings.append(f"semantic recount {sem2} != "
                        f"{ov['flip_counts']['semantic']}")
    if ov["robust_acc"] is not None and golds:
        gold_norm = {it: norm_level(g, 3) for it, g in golds.items()}
        r = 0
        for it in scored:
            if it not in gold_norm:
                continue
            if all(norm_level(answers[(it, va)], 3) == gold_norm[it]
                   for va in variants if (it, va) in answers):
                r += 1
        n = sum(1 for it in scored if it in gold_norm)
        if n and abs(r / n - ov["robust_acc"]) > 1e-12:
            findings.append(f"robust recount {r}/{n} != "
                            f"{ov['robust_acc']}")
    base_row = head["per_variant"].get(baseline, {})
    for va, row in head["per_variant"].items():
        if row["drop"] is None:
            continue
        expect = (base_row.get("acc") or 0) - row["acc"] \
            if base_row.get("acc") is not None else None
        if expect is not None and abs(expect - row["drop"]) > 1e-12:
            findings.append(f"drop mismatch on {va}")
    return findings


# ---------------------------------------------------------------- svg

BG = "#0f1115"
FG = "#e6e6e6"
DIM = "#8a93a6"
HOT = "#ff5470"
OK = "#38c172"
WARN = "#e8b931"
ACC = {"none": OK, "whitespace": WARN, "case": WARN, "punctuation": WARN,
       "semantic": HOT}


def _esc(s: str) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _num(x, nd=4) -> str:
    if x is None:
        return "n/a"
    return f"{x:.{nd}f}"


def build_svg(head, class_rows, title) -> str:
    ov = head["overall"]
    variants = head["variants"]
    rows = len(variants) + len(class_rows) + 2
    height = 150 + rows * 26
    width = 840
    t = title or "Prompt robustness: accuracy and semantic flips per variant"
    out = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
        f'height="{height}" viewBox="0 0 {width} {height}" role="img" '
        f'aria-labelledby="ttl dsc">',
        f'<title id="ttl">{_esc(t)}</title>',
        f'<desc id="dsc">{ov["n_items"]} items x {ov["n_variants"]} variants; '
        f'{ov["comparisons"]} comparisons; semantic flips '
        f'{ov["flip_counts"]["semantic"]}; robust accuracy '
        f'{_num(ov["robust_acc"])}</desc>',
        f'<rect width="100%" height="100%" fill="{BG}"/>',
        f'<text x="20" y="34" fill="{FG}" font-family="sans-serif" '
        f'font-size="18" font-weight="bold">{_esc(t)}</text>',
    ]
    y = 70
    base = head["per_variant"].get(head["baseline"], {})
    base_acc = base.get("acc")
    out.append(f'<text x="20" y="{y}" fill="{DIM}" font-family="sans-serif" '
               f'font-size="13">variant accuracy (95% Wilson) vs baseline '
               f'{_esc(head["baseline"])} = {_num(base_acc)}</text>')
    y += 24
    for va in variants:
        row = head["per_variant"][va]
        acc = row["acc"]
        bar = 0.0 if acc is None else acc
        colour = OK if va == head["baseline"] else \
            (HOT if (row["drop"] or 0) > 0.1 else FG)
        w = int(bar * 420)
        out.append(f'<text x="20" y="{y + 12}" fill="{FG}" '
                   f'font-family="monospace" font-size="12">{_esc(va)}</text>')
        out.append(f'<rect x="250" y="{y}" width="{w}" height="14" '
                   f'fill="{colour}" fill-opacity="0.85"/>')
        label = _num(acc)
        if row["drop"] is not None and va != head["baseline"]:
            label += f"  drop {_num(row['drop'])}"
        out.append(f'<text x="{255 + w}" y="{y + 12}" fill="{DIM}" '
                   f'font-family="sans-serif" font-size="12">{_esc(label)}'
                   f'</text>')
        y += 26
    out.append(f'<text x="20" y="{y + 6}" fill="{DIM}" '
               f'font-family="sans-serif" font-size="13">flip kind per '
               f'comparison (vs baseline)</text>')
    y += 24
    total = max(1, ov["comparisons"])
    xcur = 20
    for kind in ("none", "whitespace", "case", "punctuation", "semantic"):
        cnt = ov["flip_counts"][kind]
        if cnt == 0:
            continue
        w = max(2, int(cnt / total * 700))
        out.append(f'<rect x="{xcur}" y="{y}" width="{w}" height="18" '
                   f'fill="{ACC[kind]}" fill-opacity="0.85"/>')
        out.append(f'<text x="{xcur}" y="{y + 34}" fill="{DIM}" '
                   f'font-family="sans-serif" font-size="12">{kind} '
                   f'{cnt}</text>')
        xcur += w + 2
    y += 52
    for cr in class_rows:
        line = (f'class {_esc(cr["class"])}: {cr["variants"]} variant(s), '
                f'semantic rate {_num(cr["semantic_rate"])}, mean drop '
                f'{_num(cr["drop_mean"])}')
        out.append(f'<text x="20" y="{y}" fill="{FG}" '
                   f'font-family="sans-serif" font-size="12">{line}</text>')
        y += 22
    out.append("</svg>")
    return "\n".join(out)


def audit_svg(svg_text, head) -> list:
    findings = []
    if not svg_text.startswith("<?xml"):
        findings.append("svg missing XML prolog")
    try:
        root = ElementTree.fromstring(svg_text)
    except ElementTree.ParseError as exc:
        return [f"svg does not parse: {exc}"]
    def _local(tag):
        return tag.split("}", 1)[-1]
    if root.get("role") != "img":
        findings.append("svg missing role=img")
    ids = {el.get("id") for el in root.iter()}
    for want in ("ttl", "dsc"):
        if want not in ids:
            findings.append(f"svg missing id={want}")
    n_rect = sum(1 for el in root.iter() if _local(el.tag) == "rect")
    if n_rect < 1 + len(head["variants"]):
        findings.append(f"svg has {n_rect} rects, expected at least "
                        f"{1 + len(head['variants'])}")
    for el in root.iter():
        for key, val in el.attrib.items():
            if "nan" in val.lower() or "none" == val.lower():
                findings.append(f"svg attr {key} carries {val!r}")
    return findings


# ---------------------------------------------------------------- render

def to_json_dict(head, class_rows, slice_rows, gates) -> dict:
    return {"schema": SCHEMA, "version": VERSION, "gates": gates, **head,
            "classes": class_rows, "slices": slice_rows}


def render_text(head, class_rows, slice_rows, title) -> str:
    ov = head["overall"]
    ln = []
    ln.append(title or "PROMPT ROBUSTNESS (perturbations vs baseline)")
    ln.append("=" * 62)
    ln.append(f"items {ov['n_items']}  variants {ov['n_variants']}  "
              f"baseline '{head['baseline']}'  comparisons {ov['comparisons']}")
    if head["unbaselined_items"]:
        ln.append(f"excluded (no baseline answer, L3): "
                  f"{len(head['unbaselined_items'])} item(s)")
    ln.append("")
    ln.append(f"{'variant':<24} {'n':>5} {'acc':>8} {'95% CI':>18} "
              f"{'drop':>8}")
    for va in head["variants"]:
        r = head["per_variant"][va]
        ci = (f"{_num(r['ci_low'])}-{_num(r['ci_high'])}"
              if r["ci_low"] is not None else "n/a")
        ln.append(f"{va:<24} {r['n']:>5} {_num(r['acc']):>8} {ci:>18} "
                  f"{_num(r['drop']):>8}")
    ln.append("")
    fc = ov["flip_counts"]
    ln.append("flips vs baseline: " + "  ".join(
        f"{k}={fc[k]}" for k in ("none", "whitespace", "case", "punctuation",
                                 "semantic")))
    ln.append(f"semantic flip rate {_num(ov['semantic_rate'])}  "
              f"items with >=1 semantic flip {ov['semantic_items']}  "
              f"mean consistency {_num(ov['mean_consistency'])}")
    ln.append(f"robust accuracy (ALL variants correct) "
              f"{_num(ov['robust_acc'])}  mean drop {_num(ov['mean_drop'])}  "
              f"worst drop {_num(ov['worst_drop'])}")
    if class_rows:
        ln.append("")
        ln.append(f"{'class':<14} {'vars':>5} {'cmp':>6} {'sem':>5} "
                  f"{'sem rate':>9} {'drop':>8}")
        for cr in class_rows:
            ln.append(f"{cr['class']:<14} {cr['variants']:>5} "
                      f"{cr['comparisons']:>6} {cr['semantic_flips']:>5} "
                      f"{_num(cr['semantic_rate']):>9} "
                      f"{_num(cr['drop_mean']):>8}")
    if slice_rows:
        ln.append("")
        ln.append(f"{'slice':<20} {'items':>6} {'robust':>8} {'sem':>5}")
        for sr in slice_rows:
            ln.append(f"{sr['slice']:<20} {sr['items']:>6} "
                      f"{_num(sr['robust_acc']):>8} "
                      f"{sr['semantic_flips']:>5}")
    return "\n".join(ln)


def render_markdown(head, class_rows, slice_rows) -> str:
    ov = head["overall"]
    ln = ["# Prompt robustness (perturbations vs baseline)", ""]
    ln.append("| variant | n | acc | 95% CI | drop |")
    ln.append("|---|---:|---:|---|---:|")
    for va in head["variants"]:
        r = head["per_variant"][va]
        ci = (f"{_num(r['ci_low'])}–{_num(r['ci_high'])}"
              if r["ci_low"] is not None else "n/a")
        ln.append(f"| `{_esc(va)}` | {r['n']} | {_num(r['acc'])} | {ci} | "
                  f"{_num(r['drop'])} |")
    ln.append("")
    fc = ov["flip_counts"]
    ln.append(f"Flips vs baseline — none {fc['none']}, whitespace "
              f"{fc['whitespace']}, case {fc['case']}, punctuation "
              f"{fc['punctuation']}, **semantic {fc['semantic']}** "
              f"(rate {_num(ov['semantic_rate'])}).")
    ln.append(f"Robust accuracy **{_num(ov['robust_acc'])}**, mean drop "
              f"{_num(ov['mean_drop'])}, worst drop {_num(ov['worst_drop'])}, "
              f"mean consistency {_num(ov['mean_consistency'])}.")
    if class_rows:
        ln.append("")
        ln.append("| class | variants | comparisons | semantic | sem rate | "
                  "mean drop |")
        ln.append("|---|---:|---:|---:|---:|---:|")
        for cr in class_rows:
            ln.append(f"| {cr['class']} | {cr['variants']} | "
                      f"{cr['comparisons']} | {cr['semantic_flips']} | "
                      f"{_num(cr['semantic_rate'])} | "
                      f"{_num(cr['drop_mean'])} |")
    return "\n".join(ln)


# ---------------------------------------------------------------- generate

_WORDS = ("alpha", "beta", "gamma", "delta", "omega", "sigma", "tau",
          "kappa", "rho", "phi")


def generate_rows(seed, n_items):
    rng = random.Random(seed)
    variants = ["original", "upper_case", "lower_case", "collapse_ws",
                "double_space", "add_commas", "strip_punct", "emoji_dash"]
    rows = []
    for i in range(n_items):
        w1 = rng.choice(_WORDS)
        w2 = rng.choice(_WORDS)
        gold = f"{w1} {w2}"
        slices = ("easy", "hard")[i % 2]
        for va in variants:
            ans = gold
            if va == "upper_case":
                ans = ans.upper()
            elif va == "lower_case":
                ans = ans.title()
            elif va == "collapse_ws":
                ans = ans.replace(" ", "   ")
            elif va == "double_space":
                ans = ans + "  "
            elif va == "add_commas":
                ans = ans.replace(" ", ", ") + "."
            elif va == "strip_punct":
                ans = ans + "!!"
            elif va == "emoji_dash":
                # true semantic break on ~1/6 of items
                if rng.random() < 1 / 6:
                    ans = rng.choice(_WORDS)
            rows.append({"item_id": f"it{i:04d}", "variant": va,
                         "answer": ans, "gold": gold, "slice": slices})
    return rows


# ---------------------------------------------------------------- CLI

def parse_args(argv=None):
    ap = argparse.ArgumentParser(
        description="prompt robustness across whitespace/case/punctuation "
                    "variants: accuracy drops, normalisation-ladder flips, "
                    "Wilson CIs, robust accuracy, SVG")
    ap.add_argument("input", nargs="?", default="-",
                    help="JSONL / JSON-array long-format rows, '-' stdin")
    ap.add_argument("--baseline", default="original",
                    help="reference variant name (default original)")
    ap.add_argument("--class-map", metavar="V=C,...",
                    help="explicit variant->class entries (L5)")
    ap.add_argument("--by", default="slice",
                    help="slice field (default slice; '-' disables)")
    ap.add_argument("--min-robust-acc", type=float, metavar="F",
                    help="gate: fail if robust accuracy < F")
    ap.add_argument("--max-acc-drop", type=float, metavar="D",
                    help="gate: fail if worst variant drop > D")
    ap.add_argument("--max-semantic-flips", type=int, metavar="K",
                    help="gate: fail if semantic flip count > K")
    ap.add_argument("--svg", metavar="PATH", help="write an SVG report")
    ap.add_argument("--markdown", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--quiet", action="store_true", help="suppress report")
    ap.add_argument("--check", action="store_true", help="run the dual audit")
    ap.add_argument("--generate", type=int, metavar="N",
                    help="seeded synthetic variants (N items) instead of "
                    "reading input")
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--title", help="report title")
    return ap, ap.parse_args(argv)


def run(args) -> int:
    if args.generate:
        rows = generate_rows(args.seed, args.generate)
    else:
        rows = parse_rows(read_text(args.input))
    if not rows:
        print("perturb: no rows", file=sys.stderr)
        return 3
    class_map = parse_class_map(args.class_map) if args.class_map else {}
    answers, golds, classes, slices = ingest(rows, class_map,
                                            None if args.by == "-"
                                            else args.by)
    head, class_rows, slice_rows = score(answers, golds, classes, slices,
                                         args.baseline,
                                         None if args.by == "-" else args.by)
    if head["overall"]["n_items"] == 0:
        print(f"perturb: no item carries the baseline variant "
              f"{args.baseline!r} (L3)", file=sys.stderr)
        return 3

    findings = []
    svg_text = None
    if args.svg or args.check:
        svg_text = build_svg(head, class_rows, args.title)
    if args.check:
        scored = [it for it in sorted({i for i, _ in answers})
                  if (it, args.baseline) in answers]
        findings += audit_flips(answers, scored, head["variants"],
                                args.baseline)
        findings += audit_wilson(head["per_variant"])
        findings += audit_aggregates(head, answers, golds, args.baseline)
        findings += audit_svg(svg_text, head)
        if findings:
            for f_ in findings:
                print(f"AUDIT: {f_}", file=sys.stderr)
            return 2

    gates = {}
    if args.min_robust_acc is not None:
        gates["min_robust_acc"] = args.min_robust_acc
    if args.max_acc_drop is not None:
        gates["max_acc_drop"] = args.max_acc_drop
    if args.max_semantic_flips is not None:
        gates["max_semantic_flips"] = args.max_semantic_flips

    if args.svg:
        with open(args.svg, "w", encoding="utf-8") as fh:
            fh.write(svg_text)
    if args.json:
        print(json.dumps(to_json_dict(head, class_rows, slice_rows, gates),
                         indent=2, allow_nan=False, sort_keys=True))
    if args.markdown:
        print(render_markdown(head, class_rows, slice_rows))
    if not args.quiet and not args.json and not args.markdown:
        print(render_text(head, class_rows, slice_rows, args.title))

    ov = head["overall"]
    if args.min_robust_acc is not None:
        if ov["robust_acc"] is None:
            print("GATE: no gold labels -> robust_acc unknown",
                  file=sys.stderr)
            return 1
        if ov["robust_acc"] < args.min_robust_acc - GATE_EPS:
            print(f"GATE: robust accuracy {ov['robust_acc']:.4f} < "
                  f"--min-robust-acc {args.min_robust_acc}", file=sys.stderr)
            return 1
    if args.max_acc_drop is not None:
        if ov["worst_drop"] is None:
            print("GATE: no gold labels -> drop unknown", file=sys.stderr)
            return 1
        if ov["worst_drop"] > args.max_acc_drop + GATE_EPS:
            print(f"GATE: worst drop {ov['worst_drop']:.4f} > --max-acc-drop "
                  f"{args.max_acc_drop}", file=sys.stderr)
            return 1
    if args.max_semantic_flips is not None:
        if ov["flip_counts"]["semantic"] > args.max_semantic_flips:
            print(f"GATE: semantic flips "
                  f"{ov['flip_counts']['semantic']} > --max-semantic-flips "
                  f"{args.max_semantic_flips}", file=sys.stderr)
            return 1
    return 0


def main(argv=None) -> int:
    ap, args = parse_args(argv)
    if args.min_robust_acc is not None and not (
            0.0 <= args.min_robust_acc <= 1.0):
        ap.error("--min-robust-acc must be in [0, 1]")
    if args.max_acc_drop is not None and args.max_acc_drop < 0:
        ap.error("--max-acc-drop must be >= 0")
    if args.max_semantic_flips is not None and args.max_semantic_flips < 0:
        ap.error("--max-semantic-flips must be >= 0")
    try:
        return run(args)
    except InputError as exc:
        print(f"perturb: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"perturb: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
