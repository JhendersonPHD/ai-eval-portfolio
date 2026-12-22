#!/usr/bin/env python3
"""Tool-calling schema-repair & retry-cost evaluation (offline, deterministic).

A model emits a tool call as text. This benchmark measures the three things
that decide whether the call ever reaches the tool:

1. **Parse recovery** — can a deterministic local repair pipeline turn the
   malformed text into JSON at all, and at zero token cost?
2. **Schema validity** — after repair, does the call satisfy the tool's
   declared schema (required keys, declared types, enums, no invented args)?
3. **Retry cost** — for the calls local repair cannot fix, how many extra
   tokens does a schema-guided model retry spend per call it rescues, and
   which failures does retrying never rescue at all?

Fixtures are synthetic and committed: 17 malformed calls over 4 fictional
tools, each labelled with its corruption class, its ground-truth argument
object, and (where a schema-guided retry is defined to help) the corrected
output a retry emits. Stdlib only: no network, no credentials, no wall-clock
fields, no randomness. Two consecutive builds are byte-identical and the SVG
chart is written by hand, so every artifact is reproducible on any machine.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Callable

REPO = Path(__file__).resolve().parents[1]
RUN_DIR = REPO / "runs" / "tool-schema-repair"
STUDY = "tool-calling-schema-repair-retry-cost"
SCHEMA_VERSION = "tool-schema-repair/1"
SEED = 42
N_BOOT = 0
SEED_POLICY = ("no stochastic component: repair operators, schema validation "
               "and the retry-cost model are pure functions over the committed "
               "fixture; SEED recorded for census continuity; N_BOOT=0; no "
               "wall-clock fields")
ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")

MAX_RETRIES_GRID = [0, 1, 2, 3]

# ---------------------------------------------------------------------------
# Tool schemas. Deliberately small and fictional.
# ---------------------------------------------------------------------------
TOOLS: dict[str, dict] = {
    "get_weather": {
        "required": ["city", "unit"],
        "properties": {"city": "string", "unit": "enum:c,f", "days": "integer"},
    },
    "search_docs": {
        "required": ["query"],
        "properties": {"query": "string", "top_k": "integer"},
    },
    "create_ticket": {
        "required": ["title", "priority"],
        "properties": {"title": "string", "priority": "integer",
                       "labels": "array", "dry_run": "boolean"},
    },
    "transfer_funds": {
        "required": ["account_id", "amount"],
        "properties": {"account_id": "string", "amount": "number",
                       "currency": "enum:USD,EUR,GBP"},
    },
}

REPAIR_PROMPT = (
    "The previous tool call was rejected. Emit ONLY a JSON object that "
    "satisfies this schema, with no prose and no code fence.\n"
    "tool: {tool}\nschema: {schema}\nrejected output: {raw}\nvalidator error: {error}\n"
)

# ---------------------------------------------------------------------------
# Fixture. ``expected`` is the argument object a correct call carries.
# ``retry_rounds`` / ``retry_output`` describe the schema-guided retry path:
# absent means no amount of retrying rescues the call (the model is confident
# and the validator's complaint does not contain the missing information).
# ---------------------------------------------------------------------------
def _case(cid: str, tool: str, cls: str, raw: str, expected: dict | None,
          retry_rounds: int = 0, retry_output: str = "", note: str = "") -> dict:
    return {"case_id": cid, "tool": tool, "corruption_class": cls, "raw": raw,
            "expected": expected, "retry_rounds": retry_rounds,
            "retry_output": retry_output, "note": note}


CASES: list[dict] = [
    _case("c01", "get_weather", "code_fence",
          '```json\n{"city": "Oslo", "unit": "c", "days": 3}\n```',
          {"city": "Oslo", "unit": "c", "days": 3},
          note="wrapped in a markdown fence"),
    _case("c02", "search_docs", "trailing_comma",
          '{"query": "raft leader election", "top_k": 5,}',
          {"query": "raft leader election", "top_k": 5},
          note="trailing comma before the closing brace"),
    _case("c03", "create_ticket", "unquoted_keys",
          '{title: "disk full", priority: 2, dry_run: false}',
          {"title": "disk full", "priority": 2, "dry_run": False},
          note="bare identifier keys"),
    _case("c04", "get_weather", "single_quotes",
          "{'city': 'Oslo', 'unit': 'f'}",
          {"city": "Oslo", "unit": "f"},
          note="python-style single quotes"),
    _case("c05", "create_ticket", "python_literals",
          '{"title": "disk full", "priority": 2, "dry_run": True, "labels": None}',
          None,
          retry_rounds=1,
          retry_output='{"title": "disk full", "priority": 2, "dry_run": true, "labels": []}',
          note="True/None literals parse, but labels must be an array, not null"),
    _case("c06", "transfer_funds", "truncated",
          '{"account_id": "ACC-4410", "amount": 250.0',
          {"account_id": "ACC-4410", "amount": 250.0},
          note="output cut off mid-object"),
    _case("c07", "search_docs", "prose_wrapped",
          'Sure! Here is the call you asked for:\n{"query": "raft leader election", "top_k": 5}',
          {"query": "raft leader election", "top_k": 5},
          note="assistant prose before the object"),
    _case("c08", "transfer_funds", "type_coercion",
          '{"account_id": "ACC-4410", "amount": "250.00", "currency": "USD"}',
          {"account_id": "ACC-4410", "amount": 250.0, "currency": "USD"},
          note="number emitted as a numeric string"),
    _case("c09", "create_ticket", "type_coercion",
          '{"title": "disk full", "priority": "2", "dry_run": "true"}',
          {"title": "disk full", "priority": 2, "dry_run": True},
          note="integer and boolean emitted as strings"),
    _case("c10", "get_weather", "extra_arg",
          '{"city": "Oslo", "unit": "c", "temperature_unit": "celsius"}',
          None,
          retry_rounds=1,
          retry_output='{"city": "Oslo", "unit": "c"}',
          note="invented argument the schema does not declare"),
    _case("c11", "get_weather", "missing_required",
          '{"city": "Oslo"}',
          None,
          retry_rounds=1,
          retry_output='{"city": "Oslo", "unit": "c"}',
          note="required unit absent; the retry supplies the schema default"),
    _case("c12", "get_weather", "enum_violation",
          '{"city": "Oslo", "unit": "kelvin"}',
          None,
          retry_rounds=2,
          retry_output='{"city": "Oslo", "unit": "c"}',
          note="out-of-enum value; the model defends it once"),
    _case("c13", "get_weather", "silent_semantic",
          '{"city": "Oslo", "unit": "c"}',
          {"city": "Oslo, NO", "unit": "c"},
          note="schema-valid but the wrong city: no validator can see it"),
    _case("c14", "search_docs", "line_comment",
          '{"query": "raft leader election", // the user asked for this\n"top_k": 5}',
          {"query": "raft leader election", "top_k": 5},
          note="JSON5-style comment inside the object"),
    _case("c15", "search_docs", "json_string_unwrap",
          '"{\\"query\\": \\"raft leader election\\", \\"top_k\\": 5}"',
          {"query": "raft leader election", "top_k": 5},
          note="the object was emitted as a JSON string"),
    _case("c16", "transfer_funds", "duplicate_key",
          '{"account_id": "ACC-4410", "amount": 250.0, "amount": 25.0}',
          {"account_id": "ACC-4410", "amount": 250.0},
          note="two values for one key: last-wins is a guess, not a repair"),
    _case("c17", "transfer_funds", "underspecified",
          '{"account_id": "ACC-4410"}',
          None,
          note="the amount was never in the conversation; no retry can invent it"),
]

CORRUPTION_CLASSES = sorted({c["corruption_class"] for c in CASES})


# ---------------------------------------------------------------------------
# Repair operators. Pure text->text, applied in a FIXED order; each one
# records whether it changed the text, so a run can attribute a recovery.
# ---------------------------------------------------------------------------
def op_strip_fence(text: str) -> str:
    m = re.search(r"```(?:json)?\s*(.*?)\s*```", text, flags=re.S)
    return m.group(1) if m else text


def op_extract_object(text: str) -> str:
    start = text.find("{")
    if start < 0:
        return text
    depth = 0
    in_str = False
    esc = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    return text[start:]


def op_strip_comments(text: str) -> str:
    out = []
    in_str = False
    esc = False
    i = 0
    while i < len(text):
        ch = text[i]
        if in_str:
            out.append(ch)
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
            i += 1
            continue
        if text.startswith("//", i):
            j = text.find("\n", i)
            i = len(text) if j < 0 else j
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def op_trailing_comma(text: str) -> str:
    return re.sub(r",\s*([}\]])", r"\1", text)


def op_unquoted_keys(text: str) -> str:
    return re.sub(r"([{,]\s*)([A-Za-z_][A-Za-z0-9_]*)(\s*:)", r'\1"\2"\3', text)


def op_single_quotes(text: str) -> str:
    if '"' in text:
        return text
    return text.replace("'", '"')


def op_python_literals(text: str) -> str:
    def _sub(m: re.Match) -> str:
        return {"True": "true", "False": "false", "None": "null"}[m.group(0)]
    return re.sub(r"\b(?:True|False|None)\b", _sub, text)


def op_unwrap_json_string(text: str) -> str:
    stripped = text.strip()
    if not (stripped.startswith('"') and stripped.endswith('"')):
        return text
    try:
        inner = json.loads(stripped)
    except ValueError:
        return text
    return inner if isinstance(inner, str) else text


def op_balance_braces(text: str) -> str:
    depth = 0
    in_str = False
    esc = False
    for ch in text:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
    return text + "}" * depth if depth > 0 else text


OPERATORS: list[tuple[str, Callable[[str], str]]] = [
    ("strip_fence", op_strip_fence),
    # unwrap BEFORE extract: an escaped object inside a JSON string has no
    # literal braces to scan, so extraction would only mangle the escapes.
    ("unwrap_json_string", op_unwrap_json_string),
    ("extract_object", op_extract_object),
    ("strip_comments", op_strip_comments),
    ("trailing_comma", op_trailing_comma),
    ("unquoted_keys", op_unquoted_keys),
    ("single_quotes", op_single_quotes),
    ("python_literals", op_python_literals),
    ("balance_braces", op_balance_braces),
]


def _reject_constant(name: str):
    raise ValueError(f"non-JSON constant {name}")


def parse_strict(text: str) -> dict:
    """json.loads with the two leniencies switched off (NaN/Infinity, and
    duplicate keys silently collapsing) so a silent guess is not a parse."""
    def _pairs(pairs):
        seen = set()
        for k, _ in pairs:
            if k in seen:
                raise ValueError(f"duplicate key {k!r}")
            seen.add(k)
        return dict(pairs)
    obj = json.loads(text, parse_constant=_reject_constant,
                     object_pairs_hook=_pairs)
    if not isinstance(obj, dict):
        raise ValueError("top level is not an object")
    return obj


def repair(raw: str) -> dict:
    """Run the operator pipeline. Returns the parse outcome and which
    operators changed the text on the way."""
    text = raw
    applied: list[str] = []
    for name, fn in OPERATORS:
        new = fn(text)
        if new != text:
            applied.append(name)
            text = new
    try:
        obj = parse_strict(text)
        error = ""
    except ValueError as exc:
        obj, error = None, str(exc)
    return {"text": text, "applied": applied, "parsed": obj is not None,
            "object": obj, "parse_error": error}


# ---------------------------------------------------------------------------
# Schema validation + the two coercions a validator may legitimately perform.
# ---------------------------------------------------------------------------
def _declared(spec: str) -> tuple[str, list[str]]:
    if spec.startswith("enum:"):
        return "enum", spec[5:].split(",")
    return spec, []


def coerce(obj: dict, tool: str) -> tuple[dict, list[str]]:
    """Type coercion a schema layer may safely apply: numeric strings to
    numbers, "true"/"false" to booleans. Returns (coerced, notes)."""
    props = TOOLS[tool]["properties"]
    out = dict(obj)
    notes: list[str] = []
    for key, value in list(out.items()):
        spec = props.get(key)
        if spec is None or not isinstance(value, str):
            continue
        kind, _ = _declared(spec)
        if kind in ("integer", "number"):
            try:
                num = int(value) if kind == "integer" else float(value)
            except ValueError:
                continue
            if kind == "integer" and float(value) != num:
                continue
            out[key] = num
            notes.append(f"{key}: str->{kind}")
        elif kind == "boolean" and value.lower() in ("true", "false"):
            out[key] = value.lower() == "true"
            notes.append(f"{key}: str->boolean")
    return out, notes


def validate(obj: dict, tool: str) -> list[str]:
    """Every schema violation, as stable strings."""
    schema = TOOLS[tool]
    props = schema["properties"]
    errors: list[str] = []
    for key in schema["required"]:
        if key not in obj:
            errors.append(f"missing required {key}")
    for key, value in sorted(obj.items()):
        if key not in props:
            errors.append(f"undeclared arg {key}")
            continue
        kind, choices = _declared(props[key])
        if kind == "enum":
            if value not in choices:
                errors.append(f"{key}={value!r} not in {choices}")
        elif kind == "string":
            if not isinstance(value, str):
                errors.append(f"{key} must be string")
        elif kind == "integer":
            if not isinstance(value, int) or isinstance(value, bool):
                errors.append(f"{key} must be integer")
        elif kind == "number":
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                errors.append(f"{key} must be number")
        elif kind == "boolean":
            if not isinstance(value, bool):
                errors.append(f"{key} must be boolean")
        elif kind == "array":
            if not isinstance(value, list):
                errors.append(f"{key} must be array")
    return errors


def evaluate_case(case: dict) -> dict:
    rep = repair(case["raw"])
    row = {
        "case_id": case["case_id"],
        "tool": case["tool"],
        "corruption_class": case["corruption_class"],
        "raw_chars": len(case["raw"]),
        "operators_applied": rep["applied"],
        "parse_ok": rep["parsed"],
        "parse_error": rep["parse_error"],
        "coercions": [],
        "schema_errors": [],
        "schema_valid": False,
        "semantic_match": False,
        "locally_repaired": False,
        "retry_rounds": case["retry_rounds"],
    }
    if rep["parsed"]:
        obj, notes = coerce(rep["object"], case["tool"])
        row["coercions"] = notes
        errors = validate(obj, case["tool"])
        row["schema_errors"] = errors
        row["schema_valid"] = not errors
        row["semantic_match"] = (case["expected"] is not None
                                 and obj == case["expected"])
        row["locally_repaired"] = row["semantic_match"]
        row["repaired_object"] = obj
    return row


# ---------------------------------------------------------------------------
# Token model (chars/4, the usual proxy) and the retry-cost sweep.
# ---------------------------------------------------------------------------
def tokens(text: str) -> int:
    return (len(text) + 3) // 4


def retry_prompt_tokens(case: dict, error: str) -> int:
    prompt = REPAIR_PROMPT.format(
        tool=case["tool"],
        schema=json.dumps(TOOLS[case["tool"]], sort_keys=True),
        raw=case["raw"], error=error)
    return tokens(prompt)


def evaluate_retry_budget(max_retries: int) -> dict:
    """Resolve every case under a retry budget and price the retries."""
    rows = [evaluate_case(c) for c in CASES]
    resolved = 0
    overhead = 0
    attempts_total = 0
    per_case: list[dict] = []
    for case, row in zip(CASES, rows):
        if row["locally_repaired"]:
            per_case.append({"case_id": case["case_id"], "path": "local_repair",
                             "attempts": 0, "overhead_tokens": 0, "resolved": True})
            resolved += 1
            continue
        if not case["retry_rounds"] or case["retry_rounds"] > max_retries:
            per_case.append({"case_id": case["case_id"], "path": "unresolved",
                             "attempts": 0, "overhead_tokens": 0, "resolved": False})
            continue
        error = "; ".join(row["schema_errors"]) or row["parse_error"] or "wrong arguments"
        cost = 0
        for _ in range(case["retry_rounds"]):
            cost += retry_prompt_tokens(case, error)
            cost += tokens(case["retry_output"])
        attempts_total += case["retry_rounds"]
        overhead += cost
        resolved += 1
        per_case.append({"case_id": case["case_id"], "path": "model_retry",
                         "attempts": case["retry_rounds"],
                         "overhead_tokens": cost, "resolved": True})
    return {
        "max_retries": max_retries,
        "resolved": resolved,
        "unresolved": len(CASES) - resolved,
        "retry_attempts": attempts_total,
        "overhead_tokens": overhead,
        "tokens_per_resolved_case": round(overhead / resolved, 2) if resolved else 0.0,
        "cases": per_case,
    }


def benchmark_config() -> dict:
    return {
        "operators": [name for name, _ in OPERATORS],
        "parser": "json.loads, NaN/Infinity rejected, duplicate keys rejected",
        "coercions": ["numeric string -> integer/number", "'true'/'false' -> boolean"],
        "token_model": "ceil(chars / 4)",
        "max_retries_grid": MAX_RETRIES_GRID,
        "retry_prompt_template": REPAIR_PROMPT,
    }


def config_sha256() -> str:
    payload = json.dumps(benchmark_config(), sort_keys=True,
                         separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_results() -> dict:
    rows = [evaluate_case(c) for c in CASES]
    by_class: dict[str, dict] = {}
    for cls in CORRUPTION_CLASSES:
        members = [r for r in rows if r["corruption_class"] == cls]
        by_class[cls] = {
            "cases": len(members),
            "parse_ok": sum(1 for r in members if r["parse_ok"]),
            "schema_valid": sum(1 for r in members if r["schema_valid"]),
            "locally_repaired": sum(1 for r in members if r["locally_repaired"]),
            "retry_rescuable": sum(1 for r in members if r["retry_rounds"] > 0),
        }
    operator_hits = {name: 0 for name, _ in OPERATORS}
    for r in rows:
        for name in r["operators_applied"]:
            operator_hits[name] += 1
    budgets = [evaluate_retry_budget(m) for m in MAX_RETRIES_GRID]
    local = sum(1 for r in rows if r["locally_repaired"])
    unrecoverable = sorted(c["case_id"] for c in CASES
                           if c["retry_rounds"] == 0
                           and not next(r for r in rows
                                        if r["case_id"] == c["case_id"])["locally_repaired"])
    census = {
        "cases": len(CASES),
        "tools": len(TOOLS),
        "corruption_classes": len(CORRUPTION_CLASSES),
        "cases_by_class": {cls: by_class[cls]["cases"] for cls in CORRUPTION_CLASSES},
        "raw_chars": sum(len(c["raw"]) for c in CASES),
    }
    config = benchmark_config()
    return {
        "study": STUDY,
        "schema_version": SCHEMA_VERSION,
        "seed": SEED,
        "seed_policy": SEED_POLICY,
        "n_boot": N_BOOT,
        "config": config,
        "config_sha256": config_sha256(),
        "dataset_census": census,
        "tools": TOOLS,
        "cases": [{k: v for k, v in c.items()} for c in CASES],
        "rows": rows,
        "by_class": by_class,
        "operator_hits": operator_hits,
        "retry_budgets": budgets,
        "headline": {
            "parse_recovery_rate": round(sum(1 for r in rows if r["parse_ok"]) / len(rows), 4),
            "schema_valid_rate": round(sum(1 for r in rows if r["schema_valid"]) / len(rows), 4),
            "local_repair_rate": round(local / len(rows), 4),
            "locally_repaired": local,
            "best_resolved": budgets[-1]["resolved"],
            "best_overhead_tokens": budgets[-1]["overhead_tokens"],
            "best_tokens_per_resolved_case": budgets[-1]["tokens_per_resolved_case"],
            "unrecoverable_cases": unrecoverable,
        },
        "artifacts": {
            "results_json": "results.json",
            "chart_svg": "schema_repair_chart.svg",
        },
    }


# ---------------------------------------------------------------------------
# Hand-written dark-mode SVG (deterministic bytes; no matplotlib).
# ---------------------------------------------------------------------------
BG = "#0f1319"
PANEL = "#141922"
GRID = "#242c38"
TEXT = "#e9edf4"
MUTED = "#98a6bc"
ACCENT = "#5b9dff"
GOOD = "#34d399"
WARN = "#fbbf24"
BAD = "#f87171"


def render_chart_svg(results: dict) -> str:
    head = results["headline"]
    by_class = results["by_class"]
    budgets = results["retry_budgets"]
    classes = CORRUPTION_CLASSES
    W = 980
    row_h = 22
    left_top = 96
    left_h = row_h * len(classes) + 20
    H = left_top + left_h + 250

    out: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
        f'width="{W}" height="{H}" role="img" '
        f'aria-labelledby="tool-schema-repair-title tool-schema-repair-desc">',
        ' <title id="tool-schema-repair-title">Tool-call schema repair rate by '
        'corruption class, and retry token cost by retry budget</title>',
        ' <desc id="tool-schema-repair-desc">'
        f'{results["dataset_census"]["cases"]} malformed tool calls over '
        f'{results["dataset_census"]["tools"]} schemas. Local repair resolves '
        f'{head["locally_repaired"]} at zero token cost; '
        f'{head["best_overhead_tokens"]} extra tokens buy '
        f'{head["best_resolved"]} resolved at a 3-retry budget; '
        f'{len(head["unrecoverable_cases"])} cases no retry rescues.</desc>',
        f' <rect width="{W}" height="{H}" fill="{BG}"/>',
        f' <text x="40" y="42" fill="{TEXT}" font-family="sans-serif" '
        f'font-size="20" font-weight="600">Tool-call schema repair &amp; retry cost</text>',
        f' <text x="40" y="66" fill="{MUTED}" font-family="sans-serif" '
        f'font-size="13">parse recovery {head["parse_recovery_rate"]} · '
        f'schema-valid {head["schema_valid_rate"]} · local repair '
        f'{head["local_repair_rate"]} · {results["dataset_census"]["cases"]} '
        f'cases, {results["dataset_census"]["corruption_classes"]} classes</text>',
    ]

    # Panel 1 — per-class stacked outcome bars.
    bx, bw = 300, 420
    out.append(f' <rect x="{bx}" y="{left_top - 8}" width="{bw}" '
               f'height="{left_h}" fill="{PANEL}" stroke="{GRID}"/>')
    for i, cls in enumerate(classes):
        rec = by_class[cls]
        y = left_top + 6 + i * row_h
        out.append(f' <text x="{bx - 12}" y="{y + 13}" fill="{MUTED}" '
                   f'font-family="sans-serif" font-size="12" text-anchor="end">'
                   f'{cls}</text>')
        unit = bw / max(rec["cases"], 1)
        x = bx
        for count, colour, label in (
                (rec["locally_repaired"], GOOD, "repaired locally"),
                (rec["retry_rescuable"], WARN, "needs a model retry"),
                (rec["cases"] - rec["locally_repaired"] - rec["retry_rescuable"],
                 BAD, "unrecoverable")):
            if count <= 0:
                continue
            w = unit * count
            out.append(f' <rect x="{x:.1f}" y="{y}" width="{w:.1f}" '
                       f'height="{row_h - 8}" fill="{colour}">'
                       f'<title>{cls}: {count} {label}</title></rect>')
            x += w
    legend_y = left_top + left_h + 20
    for i, (colour, label) in enumerate(((GOOD, "repaired locally"),
                                          (WARN, "needs a model retry"),
                                          (BAD, "unrecoverable"))):
        lx = 40 + i * 210
        out.append(f' <rect x="{lx}" y="{legend_y}" width="12" height="12" '
                   f'fill="{colour}"/>')
        out.append(f' <text x="{lx + 18}" y="{legend_y + 11}" fill="{MUTED}" '
                   f'font-family="sans-serif" font-size="12">{label}</text>')

    # Panel 2 — resolved cases vs retry overhead tokens.
    p2_top = legend_y + 44
    p2_left, p2_right, p2_bottom = 90, 900, p2_top + 130
    out.append(f' <rect x="{p2_left}" y="{p2_top}" width="{p2_right - p2_left}" '
               f'height="{p2_bottom - p2_top}" fill="{PANEL}" stroke="{GRID}"/>')
    max_tok = max(b["overhead_tokens"] for b in budgets) or 1
    n_cases = results["dataset_census"]["cases"]
    pts = []
    for b in budgets:
        px = p2_left + (b["overhead_tokens"] / max_tok) * (p2_right - p2_left - 40)
        py = p2_bottom - (b["resolved"] / n_cases) * (p2_bottom - p2_top - 20)
        pts.append((px, py, b))
    path = " ".join(f'{"M" if i == 0 else "L"}{px:.1f},{py:.1f}'
                    for i, (px, py, _) in enumerate(pts))
    out.append(f' <path d="{path}" fill="none" stroke="{ACCENT}" stroke-width="2"/>')
    for px, py, b in pts:
        out.append(f' <circle cx="{px:.1f}" cy="{py:.1f}" r="4.5" fill="{ACCENT}">'
                   f'<title>max_retries={b["max_retries"]}: {b["resolved"]} resolved, '
                   f'{b["overhead_tokens"]} overhead tokens, '
                   f'{b["tokens_per_resolved_case"]} tokens/resolved</title></circle>')
        out.append(f' <text x="{px:.1f}" y="{py - 10:.1f}" fill="{TEXT}" '
                   f'font-family="sans-serif" font-size="11" text-anchor="middle">'
                   f'r={b["max_retries"]}</text>')
    out.append(f' <text x="{p2_left}" y="{p2_bottom + 22}" fill="{MUTED}" '
               f'font-family="sans-serif" font-size="12">'
               f'retry overhead tokens (0 → {max_tok}) · vertical: resolved cases '
               f'of {n_cases}</text>')
    out.append(f' <text x="{p2_left}" y="{p2_top - 10}" fill="{TEXT}" '
               f'font-family="sans-serif" font-size="13">'
               f'Retry budget: resolved cases bought per overhead token</text>')
    out.append("</svg>\n")
    return "\n".join(out)


def write_artifacts(results: dict, run_dir: Path = RUN_DIR) -> dict:
    run_dir.mkdir(parents=True, exist_ok=True)
    results_path = run_dir / results["artifacts"]["results_json"]
    svg_path = run_dir / results["artifacts"]["chart_svg"]
    results_path.write_text(
        json.dumps(results, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8")
    svg_path.write_text(render_chart_svg(results), encoding="utf-8")
    return {"results": results_path, "chart": svg_path}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="verify committed artifacts match a fresh rebuild")
    ap.add_argument("--print", dest="show", action="store_true",
                    help="print the per-case and per-budget tables")
    args = ap.parse_args(argv)

    results = build_results()
    if args.show:
        print(f"{'case':>5} {'class':<20} {'parse':>5} {'valid':>5} "
              f"{'local':>5} {'retry':>5}")
        for r in results["rows"]:
            print(f"{r['case_id']:>5} {r['corruption_class']:<20} "
                  f"{str(r['parse_ok']):>5} {str(r['schema_valid']):>5} "
                  f"{str(r['locally_repaired']):>5} {r['retry_rounds']:>5}")
        print()
        print(f"{'retries':>7} {'resolved':>8} {'overhead':>8} {'tok/case':>9}")
        for b in results["retry_budgets"]:
            print(f"{b['max_retries']:>7} {b['resolved']:>8} "
                  f"{b['overhead_tokens']:>8} {b['tokens_per_resolved_case']:>9}")
        return 0

    if args.check:
        committed = json.loads((RUN_DIR / "results.json").read_text(encoding="utf-8"))
        ok = committed == results
        svg_ok = (RUN_DIR / "schema_repair_chart.svg").read_text(encoding="utf-8") \
            == render_chart_svg(results)
        print(f"results.json {'match' if ok else 'DRIFT'}; "
              f"chart {'match' if svg_ok else 'DRIFT'}")
        return 0 if (ok and svg_ok) else 1

    paths = write_artifacts(results)
    head = results["headline"]
    print(f"wrote {paths['results']}")
    print(f"wrote {paths['chart']}")
    print(f"parse {head['parse_recovery_rate']} schema-valid "
          f"{head['schema_valid_rate']} local-repair {head['local_repair_rate']} "
          f"resolved@{MAX_RETRIES_GRID[-1]} {head['best_resolved']} "
          f"overhead {head['best_overhead_tokens']} tok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
