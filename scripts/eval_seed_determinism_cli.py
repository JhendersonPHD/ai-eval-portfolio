#!/usr/bin/env python3
"""eval_seed_determinism_cli.py — static seed/determinism field checker over YAML+JSON.

WHY THIS EXISTS
---------------
The repo already ships four seed tools, and every one of them is blind to the
three ways a seed claim actually breaks in practice. Measured 2026-12-28
(Wave 495) by reading all four in full:

  * `tools/check_benchmark_seed_fields.py` (326 L, schema
    `benchmark-seed-fields/v1`) asks "does this manifest DECLARE seed/model/n".
    It walks `*.json` under `runs/` only, per FILE, and never reads
    `temperature`. A manifest that declares `seed: 42` at top level AND
    `config.seed: 7` two keys down passes clean — it never compares two claims.
  * `scripts/validate_eval_runs.py` reads `data["seed"]` at TOP LEVEL ONLY
    (line 93), so a nested `config.seed` is invisible to it.
  * `scripts/check_benchmark_seed_repro.py` (W85, 431 L) EXECUTES the 16
    registered harnesses; it is not static, not YAML-aware, and covers nothing
    outside its BENCHMARKS registry.
  * `scripts/check_chart_seed_repro.py` / `check_notebook_repro.py` reproduce
    charts and notebooks, not eval configs.

`grep -rl '^import yaml' scripts tools` returns EMPTY: no checker in this repo
reads a YAML config at all. Yet `runs/lora-domain-eval/train_config.yaml`
carries the training seed, and its own header comment (lines 7-8) states a
machine contract that nothing enforces:

    # seed is kept NUMERIC (no date string) so the YAML regex
    # `^\\s*seed:\\s*(\\d+)\\s*$` in the sweep harness always matches. Do not
    # append an inline comment to the seed line.

One inline comment or one quoted key silently turns that regex into a
non-match: the sweep reports "no seed found", the run keeps its default RNG,
and the report still claims the seed. THAT is the gap this tool closes.

THE GAP, EXACTLY
----------------
Nothing here is about "is the field present" (that is incumbent #1) and nothing
here is about "does re-running reproduce" (that is #3). This tool grades
CONSISTENCY and SELF-CONTRADICTION of what a document already declares —
statically, offline, over both formats:

  S1 seed_type_invalid ............. a seed claim holds bool / float / str /
      collection / negative int. `bool` is the trap: Python's True == 1 passes
      a naive `isinstance(v, int)` range check, so `seed: true` silently seeds
      RNG 1.
  S2 seed_out_of_range_absolute .... int seed outside [0, 2**64-1]. No RNG
      named by any dependency accepts it: numpy legacy seeding takes
      0..2**32-1, and PyTorch's seed generation is uint64-bounded, so anything
      larger cannot be honoured by the code it documents.
  S3 seed_claim_contradiction ...... seed claims INSIDE one document contradict,
      in one of two precise shapes: a minority that breaks from a >=90% majority
      (live: 3 of 124 claims in `coding-rl-eval/results.json` are 1234/2024/777
      against 42 — one arm of a "same seed" table ran off-stream), or a `null`
      next to an int ("unseeded" and "seeded" at once).
      Boundary set by measurement, not taste: 124 claims is a multi-seed study, and
      calling every multi-seed document an error is overreach — that shape is A7.
  S4 seed_claim_split_in_directory . claims across files in the SAME run
      directory disagree. This is the cross-file check #1 structurally cannot
      make: it never holds two files' state at once.
  S5 stochastic_knob_unseeded ...... an open sampling knob (temperature > 0,
      top_p < 1, do_sample true, num_return_sequences > 1) with no int seed
      claim and no policy string in the document. LIVE, and the headline
      finding: all four `runs/text-judge-consistency/results*.json` artifacts
      record `temperature: 0.2`, and the string "seed" does not occur anywhere
      in any of them. The hosted LLM-judge numbers feeding the LLM-as-a-judge
      case study are, on the evidence in the repo, not pinned.
  S6 policy_contradicts_knobs ...... the prose asserts determinism while an OPEN
      sampling knob sits in the same document, and never admits the variance. A
      false reproducibility claim — the kind a reviewer repeats to a hiring
      manager. Polarity is decided by `policy_polarity()`, which finds each stem
      ("determinis", "stochastic", "random", "sampled", "variance") and looks BACK
      in the ORIGINAL text for a negator: "nondeterministic-live-judge" is
      stochastic, "no stochastic component: pure functions" is deterministic. The
      first draft here used `re.sub(DETERMINISM_ASSERT, "", text)`, which deletes
      the "non" that makes the word negative — so no stochastic policy ever read
      as stochastic and S6 could never fire. Traced and discarded 2026-12-28.
      Requiring the policy to be PURELY deterministic (no stochastic pole at all)
      is what keeps the 6 live "deterministic ... no stochastic RNG" documents from
      self-triggering, and lets a genuinely mixed disclosure pass.
  S7 yaml_seed_line_breaks_contract  a YAML `seed` key line fails the exact
      regex `^\\s*seed:\\s*(0|[1-9][0-9]*)\\s*$` the sweep harness documents.
      Quoted key, inline comment, hex/string value, trailing text.

ADVISORIES (disclose, never invent a break)
  A1 null_seed_with_policy ......... null seed + policy string is the live
      convention (11/11 null-seed files carry one); it is disclosure, not a
      defect. Promoted by --strict-advisories.
  A2 seed_exceeds_numpy_range ...... 2**32 < v <= 2**64-1 AND the document
      mentions numpy/np.random: valid uint64, invalid legacy seed.
  A3 date_literal_seed ............. v is a plausible YYYYMMDD. LIVE: 3 files
      seed with 20261218/19/21. Two runs created the same day collide, and the
      date leaks into the RNG stream instead of being independent entropy.
  A4 seed_key_alias_drift .......... a config keys `random_seed`/`torch_seed`
      but no canonical `seed` — exactly the shape the lora header warns
      readers not to introduce.
  A5 yaml_construct_unreadable ..... anchors/aliases/tags/block scalars/flow
      collections the line scanner does not interpret (reported, never guessed).
  A6 top_k_without_seed_claim ...... `top_k` opened with no seed claim. NOT an
      error: in this corpus every live `top_k` is retrieval-k, display-k or
      fixture payload (`tools/search_docs/properties/top_k: "integer"` is a
      TYPE STRING), never an LLM sampling knob, so calling it S5 would be a
      false positive.

NO --quiet FLAG, ON PURPOSE
---------------------------
Wave 494 shipped a `--quiet` that suppressed the markdown body; a report built
with `--json-out ... > file.md` captured only counts and the artefact lied
about the tool's output. This CLI has no flag that can empty stdout while
exiting 0: `--json-only` / `--md-only` pick a format, and a one-line summary
always prints.

CONTRACT
--------
Read-only. Never writes inside the scanned tree. `--root` must be a directory
and is refused when it resolves into ZWork/, Probate/, koopa:/mnt/backup or
`site/` (rc 3). Dot dirs, `__pycache__`, `node_modules`, `site`, `build` are
pruned; `--max-files` bounds the walk (default 4000). Zero network, zero
third-party imports.

Exit codes: 0 clean, 1 findings (errors, or advisories too under
--strict-advisories), 2 usage/input law, 3 banned tree.

Grounding
---------
* numpy seeding domain, 0..2**32-1 for the legacy `RandomState`/`SeedSequence`
  path — https://numpy.org/doc/stable/reference/random/generator.html and
  .../random/howto.html
* numpy's own docstring for what `seed` accepts —
  https://numpy.org/doc/stable/reference/random/generator.html (verbatim
  capture 2026-12-28: "seed{None, int, array_like[ints], SeedSequence,
  BitGenerator, Generator, RandomState}")
* PyTorch manual seeding / uint64 seed generation —
  https://docs.pytorch.org/docs/stable/generated/torch.manual_seed.html
  (the fetch returned a redirect stub, so the 2**64-1 bound is recorded as
  inference from the public uint64 API contract, NOT as a quoted doc line)
* GitHub renders fenced YAML blocks in README/case studies, so the same regex
  contract is what a reader can actually see —
  https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-and-highlighting-code-blocks
"""

from __future__ import annotations

import argparse
import collections
import json
import math
import os
import re
import sys
from pathlib import Path
from typing import Any

SCHEMA_ID = "l3-portfolio/eval-seed-determinism/v1"

# --------------------------------------------------------------------------- #
# vocabulary
# --------------------------------------------------------------------------- #

#: keys whose value IS a seed claim
SEED_KEYS = {
    "seed": True, "random_seed": False, "torch_seed": False,
    "numpy_seed": False, "np_random_seed": False, "tensorflow_seed": False,
    "manual_seed": False, "base_seed": False, "rng_seed": False,
    "generator_seed": False, "init_seed": False, "global_seed": False,
}
#: keys that merely MENTION seeding (drift signal, never a claim)
SEED_HINT_KEYS = re.compile(r"(^|_)(seed|rng)(_|$)|seed", re.I)
POLICY_KEYS = {"seed_policy", "determinism_policy", "reproducibility_policy",
               "seed_note", "determinism", "reproducibility"}

#: open sampling knob -> (comparator, threshold). `top_k` deliberately absent
#: (see module docstring A6).
KNOB_RULES = {
    "temperature": ("gt", 0.0),
    "top_p": ("lt", 1.0),
    "do_sample": ("true", None),
    "num_return_sequences": ("gt", 1),
    "n_positions": ("gt", 1),
}
ADVISORY_KNOBS = {"top_k": ("gt", 0)}

#: S3 vs A7 boundary: a document where >= this fraction of seed claims agree and
#: at most this many break away is an ANOMALY (S3, reproducible-by-accident arm);
#: a broader split is treated as a per-sub-experiment multi-seed study (A7).
MAJORITY_SHARE_MIN = 0.90
MINORITY_ANOMALY_MAX = 3

#: the contract published by runs/lora-domain-eval/train_config.yaml lines 7-8
YAML_SEED_LINE = re.compile(r"^\s*seed:\s*(0|[1-9][0-9]*)\s*$")
#: anything that LOOKS like a seed key but is not the contract form
YAML_SEED_NEAR_MISS = re.compile(r"""^\s*(?:"seed"|'seed'|Seed|SEED|seed\s*#\S*)\s*:""")
YAML_KEY_LINE = re.compile(
    r"""^(?P<indent> *)(?P<q>["']?)(?P<key>[A-Za-z0-9_.\-/]+)(?P=q)[ \t]*:(?P<rest>.*)$""")
YAML_CONSTRUCT = re.compile(r"&\w|\*\w|!!|\|\s*$|>[-+]?\s*$|^\s*[{-]|\{\{")
#: value-side variant of the construct test. A bare `-` here was the ORIGINAL
#: pattern's bug: `seed: -3` matched `[{-]` and was filed as an uninterpreted
#: construct (advisory) instead of the negative-seed ERROR it is. `-` counts only
#: when it does not start a number; `{` still counts, so flow maps stay disclosed.
YAML_VALUE_CONSTRUCT = re.compile(r"&\w|\*\w|!!|\|\s*$|>[-+]?\s*$|\{\{|^\s*\{|^\s*-(?!\d)")
NUM_RE = re.compile(r"^-?(?:0|[1-9][0-9]*)$")
FLOAT_RE = re.compile(r"^-?(?:\d+\.\d*|\.\d+)(?:[eE][-+]?\d+)?$")
DATEISH = re.compile(r"^(?P<y>19|20)\d{2}(?P<m>0[1-9]|1[0-2])(?P<d>0[1-9]|[12]\d|3[01])$")
#: Negation-aware prose polarity. A bare `determinis` matches INSIDE
#: "nondeterministic-live-judge", and my first attempt here "fixed" that with
#: `re.sub(DETERMINISM_ASSERT, "", text)` — which deletes the very prefix that
#: makes the word negative, so no stochastic policy ever read as stochastic and
#: S6 was self-defeating (proved by trace, 2026-12-28). Instead: find each stem,
#: then look BACK in the ORIGINAL text for a negator. Polarity flips when
#: negated, and both polarities come back so a policy that asserts both is
#: visible instead of resolved by whichever regex happened to win.
POLICY_STEM = re.compile(
    r"determinis|stochastic|randomi[sz]|randomness|random\b|sampled|variance", re.I)
TRAILING_NEG = re.compile(
    r"\b(?:no|not|never|without|zero|lacks?|free of)\b[ \t-]*$"
    r"|\bnon(?:[- ])?$|(?<=[a-z_-])non(?=[a-z])", re.I)
NEG_LOOKBEHIND = 16
#: Polarity words that assert byte-level reproducibility with no stem at all; two
#: live policies are "re-render byte-identical (cmp clean)" / "tool has NO clock".
DETERMINISM_PHRASE = re.compile(
    r"byte[- ]identical|cmp clean|bit[- ]for[- ]bit|pure function"
    r"|no wall[- ]clock|\bno clock\b|no temperature|no sampling|greedy"
    r"|fixed replay|offline replay", re.I)
STOCHASTIC_PHRASE = re.compile(
    r"variance across (?:runs|calls)|live[- ](?:api|judge|model)|undeterminable", re.I)


def policy_polarity(text: str) -> "tuple[bool, bool]":
    """Return (asserts_determinism, asserts_stochastic), negation respected.

    Each stem asserts one pole and negation FLIPS it, so exactly one pole is set
    per match: "deterministic" -> det, "nondeterministic" -> stochastic, "no
    stochastic RNG" -> det, "random draws" -> stochastic. A document that really
    mixes poles (deterministic retrieval, stochastic judge) returns both, and the
    caller must not treat that as a clean determinism claim.

    Live-verified against all 18 policy strings in runs/ on 2026-12-28, including
    the two that the earlier regex-subtraction version got wrong.
    """
    det = sto = False
    for m in POLICY_STEM.finditer(text):
        head = text[max(0, m.start() - NEG_LOOKBEHIND):m.start()]
        negated = bool(TRAILING_NEG.search(head))
        asserts_det = m.group(0).lower().startswith("determinis") != negated
        if asserts_det:
            det = True
        else:
            sto = True
    if DETERMINISM_PHRASE.search(text):
        det = True
    if STOCHASTIC_PHRASE.search(text):
        sto = True
    return det, sto


SEVERITY_ERROR = "error"
SEVERITY_ADVISORY = "advisory"

SEED_MAX_ABSOLUTE = 2**64 - 1      # uint64 — nothing larger can be honoured
SEED_MAX_LEGACY = 2**32 - 1        # numpy legacy RandomState / MT19937 window
NUMPY_HINT = re.compile(r"numpy|np\.random|SeedSequence|MT19937", re.I)

BANNED_MARKERS = ("ZWork", "Probate")


# --------------------------------------------------------------------------- #
# claim model
# --------------------------------------------------------------------------- #

class Claim:
    """One machine-readable seed claim: where it lives and what it says."""

    __slots__ = ("key", "path", "line", "kind", "value", "raw", "contract_violation")

    def __init__(self, key, path, line, kind, value, raw=None):
        self.key = key
        self.path = path          # JSON pointer-ish (json) or "line:N" (yaml)
        self.line = line          # physical line, when known
        self.kind = kind          # int | null | bool | float | str | seq | map | unparseable
        self.value = value
        self.raw = raw

    def as_dict(self):
        return {"key": self.key, "path": self.path, "line": self.line,
                "kind": self.kind, "value": None if self.kind != "int" else self.value,
                "raw": self.raw}


def classify_int(value: Any) -> str:
    """bool BEFORE int: Python's True == 1 defeats a naive range check."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "float"
    if isinstance(value, str):
        return "str"
    if isinstance(value, (list, tuple)):
        return "seq"
    return "map"


def int_from_str(text: str) -> "int | None":
    """Parse a YAML scalar as an integer ONLY if it is literally one."""
    t = text.strip()
    if NUM_RE.match(t):
        try:
            return int(t)
        except ValueError:
            return None
    return None


# --------------------------------------------------------------------------- #
# JSON reader
# --------------------------------------------------------------------------- #

def read_json(path: Path) -> dict:
    """Seed/knob/policy inventory of a JSON document. Raises on unparseable."""
    text = path.read_text(encoding="utf-8")
    data = json.loads(text)                # caller grades E-PARSE like the incumbent?
    claims: list[Claim] = []
    knobs: list[tuple[str, str, Any, float | None]] = []   # (key, kind, path, value)
    adv_knobs: list[tuple[str, str, Any]] = []
    policies: list[tuple[str, str]] = []
    hints: list[str] = []

    def walk(node: Any, path: str) -> None:
        if isinstance(node, dict):
            for key, val in node.items():
                sub = f"{path}/{key}"
                if key in SEED_KEYS:
                    if isinstance(val, (dict, list)):
                        # container under a seed key: hint first, then per-element
                        # claims ONLY for a homogeneous int list (`seeds: [1,2,3]`)
                        hints.append(sub)
                        if isinstance(val, list) and val and all(
                                classify_int(v) == "int" for v in val):
                            for i, v in enumerate(val):
                                claims.append(Claim(key, f"{sub}[{i}]", None, "int", v, str(v)))
                        continue
                    claims.append(Claim(key, sub, None, classify_int(val), val,
                                        "null" if val is None else repr(val)))
                elif SEED_HINT_KEYS.search(key) and not isinstance(val, (dict, list)):
                    hints.append(sub)
                if key in POLICY_KEYS and isinstance(val, str):
                    policies.append((sub, val))
                if key in KNOB_RULES and not isinstance(val, (dict, list)):
                    knobs.append((key, classify_int(val), sub, val))
                if key in ADVISORY_KNOBS and not isinstance(val, (dict, list)):
                    adv_knobs.append((key, classify_int(val), val))
                walk(val, sub)
        elif isinstance(node, list):
            for i, item in enumerate(node):
                walk(item, f"{path}[{i}]")

    walk(data, "")
    return {"format": "json", "claims": claims, "knobs": knobs,
            "advisory_knobs": adv_knobs, "policies": policies, "hints": hints,
            "text": text, "lines": text.count("\n") + 1, "constructs": []}


# --------------------------------------------------------------------------- #
# YAML reader — stdlib line scanner, deliberately not a parser
# --------------------------------------------------------------------------- #

def strip_trailing_comment(rest: str) -> "tuple[str, bool]":
    """Remove ` #...` only outside quotes. Returns (value, had_comment)."""
    out, quote, had = [], None, False
    i = 0
    while i < len(rest):
        ch = rest[i]
        if quote:
            if ch == quote:
                quote = None
            out.append(ch)
        elif ch in "\"'":
            quote = ch
            out.append(ch)
        elif ch == "#" and (i == 0 or rest[i - 1] in " \t"):
            had = True
            break
        else:
            out.append(ch)
        i += 1
    return "".join(out).strip(), had


def yaml_scalar_kind(val: str) -> "tuple[str, Any]":
    """Classify a raw YAML scalar the way a reader means it (no type coercion)."""
    v = val.strip()
    if v == "" or v.lower() in ("null", "~"):
        return ("null", None)
    if v.lower() in ("true", "false"):
        return ("bool", v.lower() == "true")
    if NUM_RE.match(v):
        return ("int", int(v))
    if FLOAT_RE.match(v):
        return ("float", float(v))
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return ("str", v[1:-1])
    if v.startswith("[") or v.startswith("{"):
        return ("flow", v)
    return ("str", v)


def read_yaml(path: Path) -> dict:
    """Seed claims + knob keys from a YAML document, line by line.

    Handles block mappings, block sequences and nested indentation. Does NOT
    interpret anchors, aliases, tags, block scalars or flow collections; every
    skipped construct is disclosed through advisory A5 instead of being guessed
    (Wave 487 lesson: the incident fixture used a double-quoted `"seed"` key,
    which a naive scanner reads as an empty mapping).
    """
    text = path.read_text(encoding="utf-8")
    claims: list[Claim] = []
    knobs: list[tuple[str, str, Any, float | None]] = []
    adv_knobs: list[tuple[str, str, Any]] = []
    policies: list[tuple[str, str]] = []
    hints: list[str] = []
    constructs: list[str] = []
    seq_depth: list[int] = []            # indents of open sequence items

    for lineno, rawline in enumerate(text.splitlines(), 1):
        if not rawline.strip() or rawline.lstrip().startswith("#"):
            continue
        body, _ = strip_trailing_comment(rawline)
        body = body.rstrip()
        if not body:
            continue
        stripped = body.lstrip(" ")
        indent = len(body) - len(stripped)

        if stripped.startswith("- "):
            item = stripped[2:].strip()
            seq_depth = [d for d in seq_depth if d <= indent]
            m = YAML_KEY_LINE.match(" " * indent + " " + item) if ":" in item else None
            if m:
                body, indent = item, indent + 2
            else:
                if YAML_CONSTRUCT.search(item):
                    constructs.append(f"line:{lineno} sequence item construct {item[:40]!r}")
                continue
        elif stripped.startswith("? "):
            constructs.append(f"line:{lineno} explicit key")
            continue

        m = YAML_KEY_LINE.match(body)
        if not m:
            if YAML_CONSTRUCT.search(body):
                constructs.append(f"line:{lineno} uninterpreted construct {body[:40]!r}")
            elif ":" in body:
                constructs.append(f"line:{lineno} key line not parsed {body[:40]!r}")
            continue

        key = m.group("key")
        rest = m.group("rest").strip()
        path = f"line:{lineno}:{key}"
        if YAML_VALUE_CONSTRUCT.search(rest):
            constructs.append(f"line:{lineno} {key}: construct {rest[:40]!r}")
            continue

        # the machine contract the lora header publishes
        if key == "seed":
            ok = YAML_SEED_LINE.match(rawline.rstrip())
            kind, val = yaml_scalar_kind(rest)
            claims.append(Claim(key, path, lineno, kind, val, rest or "null"))
            if not ok:
                claims[-1].contract_violation = rawline.rstrip()  # type: ignore[attr-defined]
        elif key in SEED_KEYS:
            kind, val = yaml_scalar_kind(rest)
            claims.append(Claim(key, path, lineno, kind, val, rest or "null"))
        elif SEED_HINT_KEYS.search(key) and rest:
            hints.append(path)
        if key in POLICY_KEYS and rest:
            kind, val = yaml_scalar_kind(rest)
            if isinstance(val, str) or kind == "str":
                policies.append((path, str(val)))
        if key in KNOB_RULES and rest:
            kind, val = yaml_scalar_kind(rest)
            knobs.append((key, kind, path, val))
        if key in ADVISORY_KNOBS and rest:
            kind, val = yaml_scalar_kind(rest)
            adv_knobs.append((key, kind, val))
        seq_depth = [d for d in seq_depth if d < indent]

    return {"format": "yaml", "claims": claims, "knobs": knobs,
            "advisory_knobs": adv_knobs, "policies": policies, "hints": hints,
            "text": text, "lines": text.count("\n") + 1, "constructs": constructs}


# --------------------------------------------------------------------------- #
# knob semantics
# --------------------------------------------------------------------------- #

def knob_open(rule: tuple[str, Any], kind: str, value: Any) -> "bool | None":
    """True/False when decidable, None when the value is not a number we trust."""
    op, thr = rule
    if kind == "bool":
        return bool(value) if op == "true" else None
    if kind not in ("int", "float") or not isinstance(value, (int, float)):
        return None
    if isinstance(value, bool):
        return None
    if math.isnan(value):
        return None
    if op == "gt":
        return value > thr
    if op == "lt":
        return float(value) < float(thr)
    return None


# --------------------------------------------------------------------------- #
# grading
# --------------------------------------------------------------------------- #

class Finding:
    __slots__ = ("law", "severity", "rel", "location", "detail", "evidence")

    def __init__(self, law, severity, rel, location, detail, evidence):
        self.law, self.severity = law, severity
        self.rel, self.location = rel, location
        self.detail, self.evidence = detail, evidence

    def as_dict(self):
        return {"law": self.law, "severity": self.severity, "file": self.rel,
                "location": self.location, "detail": self.detail,
                "evidence": self.evidence}


def pinned_int_claims(doc: dict) -> list[Claim]:
    return [c for c in doc["claims"] if c.kind == "int" and isinstance(c.value, int)
            and not isinstance(c.value, bool) and c.value >= 0]


def open_knobs(doc: dict) -> list[tuple[str, str, Any, float]]:
    out = []
    for key, kind, path, value in doc["knobs"]:
        if knob_open(KNOB_RULES[key], kind, value):
            out.append((key, kind, path, value))
    return out


def closed_but_present(doc: dict) -> int:
    n = 0
    for key, kind, path, value in doc["knobs"]:
        st = knob_open(KNOB_RULES[key], kind, value)
        if st is False:
            n += 1
    return n


def grade_document(rel: str, doc: dict) -> list[Finding]:
    f: list[Finding] = []
    claims = doc["claims"]
    knobs = open_knobs(doc)
    policies = doc["policies"]
    has_policy = bool(policies)
    policy_text = " ".join(t for _, t in policies)

    # --- S1 / S2: type + range ------------------------------------------------
    for c in claims:
        if c.kind in ("bool", "float", "str", "seq", "map", "flow", "unparseable"):
            f.append(Finding("S1", SEVERITY_ERROR, rel, c.path,
                             f"seed claim {c.key!r} is a {c.kind}, not a non-negative integer",
                             f"{c.key}: {c.raw}"))
        elif c.kind == "int" and isinstance(c.value, int):
            if c.value < 0:
                f.append(Finding("S1", SEVERITY_ERROR, rel, c.path,
                                 f"seed claim {c.key!r} is negative", f"{c.key}: {c.value}"))
            elif c.value > SEED_MAX_ABSOLUTE:
                f.append(Finding("S2", SEVERITY_ERROR, rel, c.path,
                                 f"seed {c.value} exceeds the uint64 ceiling "
                                 f"2**64-1 = {SEED_MAX_ABSOLUTE}; no named RNG accepts it",
                                 f"{c.key}: {c.value}"))

    # --- S3 / A7: claims disagree INSIDE one document -------------------------
    # A single document with MANY claims is usually a multi-seed study naming one
    # seed per sub-experiment — legitimate, and an ERROR would be overreach. The
    # live corpus proved this: runs/coding-rl-eval/results.json carries 124
    # claims, 121 of them 42, with 1234 / 2024 / 777 hiding in three sub-experiment
    # nodes. That outlier pattern IS a bug (one arm of a "same-seed" table breaks
    # reproducibility), so: a minority that is small against an overwhelming
    # majority is an anomaly (S3); anything else only gets disclosed (A7).
    comparable = [c for c in claims if c.kind in ("int", "null")]
    distinct = {("null" if c.kind == "null" else c.value) for c in comparable}
    if len(comparable) > 1 and len(distinct) > 1:
        ints = [c for c in comparable if c.kind == "int"]
        nulls = [c for c in comparable if c.kind == "null"]
        if ints and nulls:
            # the document claims both "unseeded" and "seeded" — a contradiction
            f.append(Finding("S3", SEVERITY_ERROR, rel, comparable[0].path,
                             f"{len(comparable)} seed claims mix null with integer "
                             f"seed(s) {sorted({c.value for c in ints})}: the document "
                             "asserts the run is unseeded and seeded at once",
                             ", ".join(f"{c.path}={c.raw}" for c in comparable[:6])))
        else:
            counts = collections.Counter(c.value for c in ints)
            top_val, top_n = counts.most_common(1)[0]
            minority = sorted((c for c in ints if c.value != top_val),
                              key=lambda c: (c.path, c.value))
            share = top_n / len(ints)
            if share >= MAJORITY_SHARE_MIN and len(minority) <= MINORITY_ANOMALY_MAX:
                f.append(Finding("S3", SEVERITY_ERROR, rel, minority[0].path,
                                 f"{len(minority)} of {len(ints)} seed claims in one "
                                 f"document break from the majority seed {top_val} "
                                 f"(held by {top_n}, {share:.1%}) — one sub-experiment "
                                 "ran off the pinned stream and its numbers are not "
                                 "reproducible with the documented seed",
                                 ", ".join(f"{c.path}={c.value}" for c in minority)))
            else:
                f.append(Finding("A7", SEVERITY_ADVISORY, rel, comparable[0].path,
                                 f"{len(ints)} seed claims, {len(counts)} distinct "
                                 f"values {sorted(counts)} — per-sub-experiment seeds, "
                                 "not a contradiction; each run must record which of "
                                 "them produced each reported metric",
                                 ", ".join(f"{v}x{n}" for v, n in
                                           counts.most_common(6))))

    # --- S5: stochastic knob with nothing pinning it --------------------------
    if knobs and not pinned_int_claims(doc) and not has_policy:
        where = ", ".join(f"{p or '/'}{k}={v!r}" for k, _knd, p, v in knobs)
        f.append(Finding("S5", SEVERITY_ERROR, rel, knobs[0][2] or f"/{knobs[0][0]}",
                         f"{len(knobs)} open sampling knob(s) and NO seed claim and NO "
                         "policy string — the run is stochastic and unpinned", where))

    det_claim, stoch_claim = (policy_polarity(policy_text) if has_policy
                              else (False, False))
    if knobs and det_claim and not stoch_claim:
        f.append(Finding("S6", SEVERITY_ERROR, rel, knobs[0][2] or f"/{knobs[0][0]}",
                         "seed policy asserts determinism but the document opens a "
                         "sampling knob and never admits the variance",
                         f"policy: {policy_text[:160]!r} vs "
                         f"{knobs[0][0]}={knobs[0][3]!r}"))

    # --- A8: seed pinned, policy denies determinism ---------------------------
    # The mirror of S6. Pinning an integer seed while the policy says the output
    # is non-deterministic means the seed buys nothing: re-running reproduces the
    # RNG stream, not the metric. Advisory, never an error — the author may know
    # the judge model is live and be disclosing exactly that.
    if stoch_claim and not det_claim and pinned_int_claims(doc) and not knobs:
        first = pinned_int_claims(doc)[0]
        f.append(Finding("A8", SEVERITY_ADVISORY, rel, first.path,
                         "an integer seed is recorded but the policy asserts "
                         "non-determinism — the seed replays the RNG, not the "
                         "reported numbers",
                         f"seed: {first.value}; policy: {policy_text[:120]!r}"))

    # --- S7: YAML machine contract on the seed line ---------------------------
    for c in claims:
        bad = getattr(c, "contract_violation", None)
        if bad is not None:
            f.append(Finding("S7", SEVERITY_ERROR, rel, c.path,
                             "YAML seed line does not match the contract "
                             r"`^\s*seed:\s*(0|[1-9][0-9]*)\s*$` published by "
                             "runs/lora-domain-eval/train_config.yaml — the sweep "
                             "regex silently stops matching", bad))

    # --- advisories -----------------------------------------------------------
    pinned = pinned_int_claims(doc)
    for c in claims:
        if c.kind == "null":
            f.append(Finding("A1", SEVERITY_ADVISORY, rel, c.path,
                             "null seed" + (", disclosed by a policy string" if has_policy
                                            else ", and NO policy string discloses why"),
                             f"{c.key}: null"))
        if c.kind == "int" and isinstance(c.value, int) and not isinstance(c.value, bool):
            v = c.value
            if SEED_MAX_LEGACY < v <= SEED_MAX_ABSOLUTE:
                why = ""
                if NUMPY_HINT.search(doc["text"]) or any(
                        NUMPY_HINT.search(h) for h in doc["hints"]):
                    why = ", but this document names numpy/np.random, whose legacy " \
                          "seeding window is 0..2**32-1"
                f.append(Finding("A2", SEVERITY_ADVISORY, rel, c.path,
                                 f"seed {v} exceeds numpy's legacy 2**32-1 window" + why,
                                 f"{c.key}: {v}"))
            if DATEISH.match(str(v)):
                f.append(Finding("A3", SEVERITY_ADVISORY, rel, c.path,
                                 f"seed {v} parses as a calendar date — same-day runs "
                                 "collide and the date leaks into the RNG stream",
                                 f"{c.key}: {v}"))
    if claims and not any(c.key == "seed" for c in claims):
        f.append(Finding("A4", SEVERITY_ADVISORY, rel, claims[0].path,
                         "no canonical `seed` key; aliases only: "
                         + ", ".join(sorted({c.key for c in claims})),
                         ", ".join(c.path for c in claims[:4])))
    elif not claims and any(SEED_HINT_KEYS.search(h) for h in doc["hints"]):
        f.append(Finding("A4", SEVERITY_ADVISORY, rel, doc["hints"][0],
                         "seed-adjacent keys present but no scalar seed claim",
                         ", ".join(doc["hints"][:4])))
    for key, kind, value in doc["advisory_knobs"]:
        st = knob_open(ADVISORY_KNOBS[key], kind, value)
        if st and not pinned:
            f.append(Finding("A6", SEVERITY_ADVISORY, rel, f"/{key}",
                             f"{key}={value!r} opened with no seed claim (retrieval/display k "
                             "here, not necessarily sampling — advisory by design)",
                             f"{key}: {value!r}"))
    for c in doc["constructs"]:
        f.append(Finding("A5", SEVERITY_ADVISORY, rel, c.split(" ")[0],
                         "YAML construct the line scanner does not interpret "
                         "(no anchor/alias/tag/flow resolution)", c))
    return f


def grade_directories(docs: "dict[str, dict]") -> list[Finding]:
    """S4 — claims across FILES in one run directory that disagree."""
    f: list[Finding] = []
    by_dir: dict[str, list[tuple[str, Claim]]] = {}
    for rel, doc in docs.items():
        for c in doc["claims"]:
            if c.kind in ("int", "null"):
                by_dir.setdefault(str(Path(rel).parent), []).append((rel, c))
    for d, items in sorted(by_dir.items()):
        if d in (".", ""):
            continue                      # root-level config soup: no run semantics
        vals = {("null" if c.kind == "null" else c.value) for _, c in items}
        files = {r for r, _ in items}
        if len(files) > 1 and len(vals) > 1:
            f.append(Finding("S4", SEVERITY_ERROR, d, d,
                             f"{len(items)} seed claims across {len(files)} files in one run "
                             f"directory disagree ({len(vals)} distinct values)",
                             ", ".join(f"{r}:{c.raw}" for r, c in items[:6])))
    return f


# --------------------------------------------------------------------------- #
# walk + main
# --------------------------------------------------------------------------- #

PRUNE_DIRS = {".git", ".github", "__pycache__", "node_modules", "site", "build",
              ".venv", "venv", ".pytest_cache", ".ruff_cache", "dist"}
SCAN_EXT = (".json", ".yaml", ".yml")


def iter_files(root: Path, max_files: int) -> "tuple[list[Path], bool]":
    """Bounded, deterministic walk. Returns (files, truncated)."""
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in PRUNE_DIRS)
        for name in sorted(filenames):
            if name.endswith(SCAN_EXT):
                if len(files) >= max_files:
                    return files, True
                files.append(Path(dirpath) / name)
    return files, False


def is_banned(path: Path) -> "str | None":
    s = str(path)
    for marker in BANNED_MARKERS:
        if f"/{marker}/" in s or s.startswith(f"{marker}/"):
            return marker
    if "koopa:/mnt/backup" in s or "/mnt/backup/" in s:
        return "mnt/backup"
    for part in path.parts:
        if part == "site":
            return "site"
    return None


def scan(root: Path, max_files: int) -> dict:
    docs: dict[str, dict] = {}
    parse_errors: list[tuple[str, str]] = []
    scanned = {"json": 0, "yaml": 0}
    paths, truncated = iter_files(root, max_files)
    for path in paths:
        rel = str(path.relative_to(root))
        try:
            doc = read_json(path) if path.suffix == ".json" else read_yaml(path)
        except (json.JSONDecodeError, UnicodeDecodeError, OSError, ValueError) as e:
            # an unparseable artifact is a disclosed limit, never a silent skip
            parse_errors.append((rel, f"{type(e).__name__}: {e}"))
            continue
        docs[rel] = doc
        scanned["yaml" if path.suffix != ".json" else "json"] += 1
    findings: list[Finding] = grade_directories(docs)
    for rel in sorted(docs):
        findings.extend(grade_document(rel, docs[rel]))
    findings.sort(key=lambda x: (x.severity != SEVERITY_ERROR, x.law, x.rel, x.location))
    return {"root": root, "docs": docs, "scanned": scanned,
            "parse_errors": parse_errors, "findings": findings,
            "truncated": truncated, "n_files": len(docs) + len(parse_errors)}


LAW_TEXT = {
    "S1": "seed claim is not a non-negative integer (bool/float/str/seq/negative)",
    "S2": "seed outside [0, 2**64-1] — no named RNG can honour it",
    "S3": "seed claims inside ONE document contradict: minority outlier against a "
          ">=90% majority, or null mixed with an integer seed",
    "S4": "seed claims across files in one run directory disagree",
    "S5": "open sampling knob with no seed claim and no policy string",
    "S6": "policy asserts determinism while the document opens a knob",
    "S7": r"YAML seed line breaks `^\s*seed:\s*(0|[1-9][0-9]*)\s*$`",
    "A1": "null seed claim (advisory; policy string disclosed when present)",
    "A2": "seed above numpy's legacy 2**32-1 window",
    "A3": "seed is a calendar-date literal (YYYYMMDD)",
    "A4": "no canonical `seed` key — alias drift",
    "A5": "YAML construct not interpreted by the line scanner",
    "A6": "top_k opened with no seed claim (retrieval/display k)",
    "A7": "one document legitimately carries several distinct seeds "
          "(per-sub-experiment) — disclose, do not fail",
    "A8": "integer seed recorded while the policy asserts non-determinism — the "
          "seed replays the RNG, not the reported numbers",
}


def to_json(rep: dict, max_examples: int) -> dict:
    errs = [f for f in rep["findings"] if f.severity == SEVERITY_ERROR]
    advs = [f for f in rep["findings"] if f.severity == SEVERITY_ADVISORY]
    by_law: dict[str, int] = {}
    for f in rep["findings"]:
        by_law[f.law] = by_law.get(f.law, 0) + 1
    seed_vals = {}
    docs_with_claims = 0
    for _rel, doc in rep["docs"].items():
        cs = doc["claims"]
        if cs:
            docs_with_claims += 1
        for c in cs:
            if c.kind == "int" and isinstance(c.value, int):
                seed_vals[str(c.value)] = seed_vals.get(str(c.value), 0) + 1
    out = {
        "schema": SCHEMA_ID,
        "tool": "scripts/eval_seed_determinism_cli.py",
        "root": str(rep["root"]),
        "verdict": "FINDINGS" if errs else ("ADVISORY" if advs else "CLEAN"),
        "errors": len(errs), "advisories": len(advs),
        "findings_total": len(rep["findings"]),
        "by_law": by_law,
        "files": {"scanned": rep["n_files"], "with_seed_claim": docs_with_claims,
                  "max_files": None, "truncated": rep["truncated"]},
        "scanned": rep["scanned"], "parse_errors": len(rep["parse_errors"]),
        "parse_error_files": [p for p, _ in rep["parse_errors"][:20]],
        "seed_values_seen": dict(sorted(seed_vals.items(), key=lambda kv: -kv[1])),
        "laws": LAW_TEXT,
        "grounding": [
            "https://numpy.org/doc/stable/reference/random/generator.html",
            "https://numpy.org/doc/stable/reference/random/howto.html",
            "https://docs.pytorch.org/docs/stable/generated/torch.manual_seed.html",
            "https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-and-highlighting-code-blocks",
        ],
        "examples": [f.as_dict() for f in rep["findings"][:max_examples]],
    }
    return out


def to_md(rep: dict, js: dict, max_examples: int) -> str:
    errs = [f for f in rep["findings"] if f.severity == SEVERITY_ERROR]
    advs = [f for f in rep["findings"] if f.severity == SEVERITY_ADVISORY]
    L = ["# Eval config seed + determinism field audit", "",
         f"- Schema: `{SCHEMA_ID}`",
         "- Tool: `scripts/eval_seed_determinism_cli.py`",
         f"- Root: `{rep['root']}`",
         f"- Files scanned: **{rep['n_files']}** "
         f"({rep['scanned']['json']} JSON, {rep['scanned']['yaml']} YAML)",
         f"- Documents with at least one seed claim: **{js['files']['with_seed_claim']}**",
         f"- Verdict: **{js['verdict']}** — {len(errs)} ERROR, {len(advs)} advisory",
         "",
         "## Why a fifth seed tool is warranted", "",
         "Four seed checkers already exist in this repo. All four are "
         "`*.json`-only, all four grade a document in isolation, and none read "
         "`temperature`. `tools/check_benchmark_seed_fields.py` answers \"is the "
         "field declared\"; `scripts/check_benchmark_seed_repro.py` answers "
         "\"does re-running reproduce\". Nothing answered \"do the seed claims "
         "this artifact already makes **agree with each other and with its "
         "prose**\", and nothing read the one YAML training config that carries "
         "a seed plus a published machine contract about how its seed line must "
         "be written.", "",
         "## Law table", "",
         "| law | severity | statement | hits |", "|---|---|---|---|"]
    for law in sorted(LAW_TEXT):
        sev = "ERROR" if law.startswith("S") else "advisory"
        L.append(f"| {law} | {sev} | {LAW_TEXT[law]} | {js['by_law'].get(law, 0)} |")
    L += ["", "Seed values seen across the tree: "
          + ", ".join(f"`{k}`×{v}" for k, v in list(js["seed_values_seen"].items())[:12]), ""]
    if errs:
        L += ["## Errors", "", "| law | file | location | detail |", "|---|---|---|---|"]
        for f in errs[:max_examples]:
            L.append(f"| {f.law} | `{f.rel}` | `{f.location}` | {_esc(f.detail)} |")
        L.append("")
    if advs:
        L += ["## Advisories", "", "| law | file | location | detail |", "|---|---|---|---|"]
        for f in advs[:max_examples]:
            L.append(f"| {f.law} | `{f.rel}` | `{f.location}` | {_esc(f.detail)} |")
        L.append("")
    if rep["parse_errors"]:
        L += ["## Unparseable files (counted, not graded — see incumbent E0)", ""]
        for rel, msg in rep["parse_errors"][:10]:
            L.append(f"- `{rel}` — {_esc(msg[:160])}")
        L.append("")
    L += ["## Limits of this audit", "",
          "- The YAML reader is a line scanner, not a parser: anchors, aliases, "
          "tags, block scalars and flow collections are DISCLOSED as A5 and never "
          "guessed. A seed hidden inside a flow map is therefore invisible here.",
          "- `top_k` is advisory-only: in this corpus every live `top_k` is "
          "retrieval-k, display-k or fixture payload (one is a JSON type *string*), "
          "so grading it as an unpinned sampling knob would have been a false "
          "positive.",
          "- A document can pass every law here and still not be reproducible: "
          "this is a declaration-consistency audit, not an execution replay. "
          "`scripts/check_benchmark_seed_repro.py` owns the execution half.",
          "- S5 is a static claim about recorded fields; it cannot see a seed that "
          "the harness injects from an environment variable or a CLI flag.", ""]
    return "\n".join(L) + "\n"


def _esc(s: str) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


def main(argv: "list[str] | None" = None) -> int:
    ap = argparse.ArgumentParser(
        prog="eval_seed_determinism_cli.py",
        description="Static seed/determinism field checker over eval configs (YAML+JSON).")
    ap.add_argument("--root", default="runs", help="directory to scan (default: runs)")
    ap.add_argument("--max-files", type=int, default=4000)
    ap.add_argument("--max-examples", type=int, default=60)
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories also set the exit code")
    ap.add_argument("--json-only", action="store_true")
    ap.add_argument("--md-only", action="store_true")
    ap.add_argument("--no-examples", action="store_true", help="omit the examples array")
    args = ap.parse_args(argv)

    if args.max_files < 1:
        print("InputLaw: --max-files must be >= 1", file=sys.stderr)
        return 2
    if args.max_examples < 1:
        print("InputLaw: --max-examples must be >= 1", file=sys.stderr)
        return 2
    if args.json_only and args.md_only:
        print("InputLaw: --json-only and --md-only are mutually exclusive", file=sys.stderr)
        return 2

    root = Path(args.root)
    if not root.exists():
        print(f"InputLaw: root does not exist: {root}", file=sys.stderr)
        return 2
    root = root.resolve()
    if not root.is_dir():
        print(f"InputLaw: --root must be a directory, got a file: {root}", file=sys.stderr)
        return 2
    banned = is_banned(root)
    if banned:
        print(f"BannedTree: refusing to scan {banned!r} — read-only historical record",
              file=sys.stderr)
        return 3

    rep = scan(root, args.max_files)
    if rep["n_files"] == 0:
        print(f"InputLaw: no .json/.yaml/.yml files under {root} — wrong root?",
              file=sys.stderr)
        return 2

    js = to_json(rep, args.max_examples)
    if args.no_examples:
        js = {k: v for k, v in js.items() if k != "examples"}
    if not args.md_only:
        print(json.dumps(js, indent=1, sort_keys=False))
    if not args.json_only:
        print(to_md(rep, js, args.max_examples))

    has_err = rep["findings"] and any(f.severity == SEVERITY_ERROR for f in rep["findings"])
    has_adv = any(f.severity == SEVERITY_ADVISORY for f in rep["findings"])
    print(f"SUMMARY {root}: {js['errors']} error, {js['advisories']} advisory across "
          f"{rep['n_files']} files ({rep['scanned']['json']} json, "
          f"{rep['scanned']['yaml']} yaml); {len(rep['parse_errors'])} unparseable",
          file=sys.stderr)
    if has_err:
        return 1
    if args.strict_advisories and has_adv:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
